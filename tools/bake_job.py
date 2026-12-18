"""Background bake worker. Runs in its own Blender process, never in the live session:

  blender -b --factory-startup --python tools/bake_job.py -- --jobs body:0,body:3
  blender -b --factory-startup --python tools/bake_job.py -- --preview intact

Each job "<set>:<tile index>" opens out/bake/scene.blend (the live scene, saved by
tools/bake_textures.py), keeps the set's meshes that sit in that UDIM tile, gives them the
damage mask, BakeUV and the procedural materials (tools/texsets.py), bakes the channels with
Cycles and writes out/bake/textures/<set>/<set>_<map>.<udim>.png (maps: contract textures.maps),
a coverage mask in out/bake/coverage/ and a status file in out/bake/jobs/.
--preview <state> renders the whole truck with the procedural materials to out/bake/preview_<state>.png.
"""
import json
import math
import os
import sys
import time

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import texsets as X  # noqa: E402

T = X.T
BAKE = os.path.join(ROOT, T["bake_dir"])
SCENE = os.path.join(BAKE, "scene.blend")


def log(*a):
    print("[bake_job]", *a, flush=True)


def setup_cycles(samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device = "CPU"
    if T["device"] == "CPU":
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = False
        return device
    try:
        prefs.compute_device_type = T["device"]
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == T["device"]]
        for d in prefs.devices:
            d.use = d in gpus
        if gpus:
            device = "GPU"
    except (TypeError, ValueError):
        pass
    sc.cycles.device = device
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    return device


def world_rebind():
    """All kept objects visible and evaluated (damage states and shards are hidden live)."""
    for o in bpy.data.objects:
        o.hide_viewport = False
        o.hide_render = False
    for lc in bpy.context.view_layer.layer_collection.children:
        lc.exclude = False
    bpy.context.view_layer.update()


def prepare(set_name, ti):
    lay = X.atlas(set_name)
    objs = [o for o in X.set_objects(set_name) if lay["slots"][o.data.name][0] == ti]
    first = {}
    for o in objs:
        first.setdefault(o.data.name, o)  # one object per mesh (the four wheels share one)
    keep = list(first.values())
    X.assign_decals()
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o not in keep:
            bpy.data.objects.remove(o)
    world_rebind()
    masks = {}
    for o in keep:
        X.write_bake_uv(o.data, lay["slots"][o.data.name])
        # this job bakes one tile into a plain image: move the tile's UDIM square back to 0..1
        uvl = o.data.uv_layers[X.LAYER]
        uv = np.empty(2 * len(uvl.data))
        uvl.data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2) - (ti % 10, ti // 10)
        uvl.data.foreach_set("uv", uv.ravel())
        uvl.active_render = True
        masks[o.name] = X.damage_mask(o.data)
    X.procedural_materials(keep)
    sheet = lay["slots"].get(X.SHEET)
    if sheet and sheet[0] == ti:
        keep += X.make_sheet_planes(sheet, bpy.context.scene.collection)
    bpy.context.view_layer.update()
    return keep, masks


def wire(mat, channel):
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial")
    if channel is None:
        bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    else:
        em = nt.nodes["TX_EMIT"]
        src = nt.nodes.get("CH_" + channel)
        if src is None:  # the decal sheet has no edge / occlusion mask: edge 0, occlusion 1
            for lk in list(em.inputs["Color"].links):
                nt.links.remove(lk)
            em.inputs["Color"].default_value = (0, 1, 0, 1)
        else:
            nt.links.new(src.outputs[0], em.inputs["Color"])
        em.inputs["Strength"].default_value = 1.0
        nt.links.new(em.outputs[0], out.inputs["Surface"])


def use_mask_image(mats, img):
    """Feed the edge and occlusion reroutes from the baked mask image (no more rays)."""
    for m in mats:
        nt = m.node_tree
        if "SRC_edge" not in nt.nodes:
            continue
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn.uv_map = X.LAYER
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.extension = "EXTEND"
        nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex.outputs["Color"], sep.inputs[0])
        nt.links.new(sep.outputs[0], nt.nodes["SRC_edge"].inputs[0])
        nt.links.new(sep.outputs[1], nt.nodes["SRC_ao"].inputs[0])
        nt.nodes.active = nt.nodes["TX_BAKE"]


def height_to_normal(h, covered):
    """Tangent-space normal (OpenGL, +Y up) from the baked height. Tangents follow BakeUV, so
    the height's gradient in texel space is the tangent-space slope. A texel = 1 / texel_density m,
    height 1 = bump_distance m. Across an island border (a neighbour not baked) the slope is 0."""
    n = X.TILE
    h = h.reshape(n, n).astype(np.float64)
    cov = covered.reshape(n, n)
    k = T["bump_distance"] * X.C["uv"]["texel_density"] / 2.0  # central difference over 2 texels
    gx = np.zeros_like(h)
    gy = np.zeros_like(h)
    okx = cov[:, 2:] & cov[:, :-2] & cov[:, 1:-1]
    oky = cov[2:, :] & cov[:-2, :] & cov[1:-1, :]
    gx[:, 1:-1] = np.where(okx, (h[:, 2:] - h[:, :-2]) * k, 0.0)
    gy[1:-1, :] = np.where(oky, (h[2:, :] - h[:-2, :]) * k, 0.0)
    v = np.stack([-gx, -gy, np.ones_like(h)], axis=-1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    out = np.ones((n * n, 4), dtype=np.float32)
    out[:, :3] = (v.reshape(-1, 3) * 0.5 + 0.5).astype(np.float32)
    return out


def dilate(px, covered, steps):
    """Fill unbaked texels from their baked 4-neighbours (mean), one ring per step: sub-texel
    slivers and the padding then sample a neighbouring colour, not the tile fill."""
    n = X.TILE
    img = px.reshape(n, n, 4).copy()
    have = covered.reshape(n, n).copy()
    for _ in range(steps):
        acc = np.zeros_like(img)
        cnt = np.zeros((n, n), dtype=np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh_h = np.roll(have, (dy, dx), axis=(0, 1))
            acc += np.where(sh_h[..., None], np.roll(img, (dy, dx), axis=(0, 1)), 0.0)
            cnt += sh_h
        new = (~have) & (cnt > 0)
        img[new] = acc[new] / cnt[new][:, None]
        have |= new
    return img.reshape(-1, 4)


def dilate_files(set_name, ti):
    """Dilate the saved maps of one tile in place (out/bake/textures), using its coverage mask."""
    udim = X.udim(ti)
    cov_img = bpy.data.images.load(os.path.join(BAKE, "coverage", f"{set_name}.{udim}.png"))
    cov_img.colorspace_settings.name = "Non-Color"
    c = np.empty(X.TILE * X.TILE * 4, dtype=np.float32)
    cov_img.pixels.foreach_get(c)
    covered = c.reshape(-1, 4)[:, 0] > 0.5
    for mp in T["maps"]:
        path = os.path.join(BAKE, "textures", set_name, f"{set_name}_{mp}.{udim}.png")
        img = bpy.data.images.load(path)
        img.colorspace_settings.name = "Non-Color"  # raw stored values in, raw out
        px = np.empty(X.TILE * X.TILE * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        out = dilate(px.reshape(-1, 4), covered, T["dilate_px"])
        img.pixels.foreach_set(out.ravel())
        img.save()
    return udim


def bake_pass(objs, mats, name, kind, channel, srgb, fill, float_buffer=False):
    size = X.TILE
    img = bpy.data.images.new(name, size, size, alpha=True, float_buffer=float_buffer)
    img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    img.pixels.foreach_set(np.tile(np.array(fill, dtype=np.float32), size * size))
    for m in mats:
        node = m.node_tree.nodes["TX_BAKE"]
        node.image = img
        m.node_tree.nodes.active = node
        wire(m, channel)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    t = time.time()
    bpy.ops.object.bake(type=kind, use_clear=False, margin=T["margin_px"], margin_type="EXTEND",
                        normal_space="TANGENT", uv_layer=X.LAYER, target="IMAGE_TEXTURES")
    px = np.empty(size * size * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    log(f"  {name}: {time.time() - t:.1f} s")
    return img, px.reshape(-1, 4)


def save(img, px, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


def bake_tile(set_name, ti):
    t0 = time.time()
    udim = X.udim(ti)
    objs, masks = prepare(set_name, ti)
    mats = sorted({s.material for o in objs for s in o.material_slots if s.material}, key=lambda m: m.name)
    key = T["key_color"]
    sc = bpy.context.scene
    sc.cycles.samples = T["mask_samples"]
    mask_img, _ = bake_pass(objs, mats, "mask", "EMIT", "mask", False, (0, 1, 0, 1))
    use_mask_image(mats, mask_img)
    sc.cycles.samples = T["samples"]
    base_img, base = bake_pass(objs, mats, "base", "EMIT", "base", True, key)
    covered = ~((base[:, 0] > 0.99) & (base[:, 1] < 0.01) & (base[:, 2] > 0.99))
    orm_img, orm = bake_pass(objs, mats, "orm", "EMIT", "orm", False, (1, 0.5, 0, 1))
    nrm_img, hgt = bake_pass(objs, mats, "height", "EMIT", "height", False, (0, 0, 0, 1), float_buffer=True)
    nrm = height_to_normal(hgt[:, 0], covered)
    # raw height (float EXR) kept, so normal maps can be rebuilt without a rebake
    hgt_img = bpy.data.images.new("height", X.TILE, X.TILE, alpha=True, float_buffer=True)
    hgt_img.colorspace_settings.name = "Non-Color"
    hp = np.repeat(hgt[:, :1], 4, axis=1)
    hp[:, 3] = covered
    path = os.path.join(BAKE, "height", f"{set_name}.{udim}.exr")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    hgt_img.pixels.foreach_set(hp.ravel())
    hgt_img.filepath_raw = path
    hgt_img.file_format = "OPEN_EXR"
    hgt_img.save()
    alpha = None
    if set_name == T["decal_sheet_set"]:
        _, alpha = bake_pass(objs, mats, "alpha", "EMIT", "alpha", False, (0, 0, 0, 1))

    # basecolor: unbaked texels take the tile's mean colour (no key colour bleeding into mips)
    mean = base[covered, :3].mean(axis=0) if covered.any() else np.array([0.5, 0.5, 0.5])
    base[~covered, :3] = mean
    base[:, 3] = 1.0 if alpha is None else np.where(covered, alpha[:, 0], 0.0)
    out = lambda mp: os.path.join(BAKE, "textures", set_name, f"{set_name}_{mp}.{udim}.png")
    save(base_img, base, out("basecolor"))
    orm[:, 3] = 1.0
    save(orm_img, orm, out("orm"))
    nrm_img = bpy.data.images.new("normal", X.TILE, X.TILE, alpha=True)
    nrm_img.colorspace_settings.name = "Non-Color"
    save(nrm_img, nrm, out("normal"))
    cov = np.repeat(covered.astype(np.float32)[:, None], 4, axis=1)
    cov[:, 3] = 1
    cov_img = bpy.data.images.new("coverage", X.TILE, X.TILE, alpha=True)
    cov_img.colorspace_settings.name = "Non-Color"
    save(cov_img, cov, os.path.join(BAKE, "coverage", f"{set_name}.{udim}.png"))
    dilate_files(set_name, ti)
    return {"set": set_name, "tile": udim, "objects": [o.name for o in objs],
            "materials": [m.name for m in mats], "covered_px": int(covered.sum()),
            "mask_max": {k: v for k, v in masks.items() if v[0] or v[1]},
            "seconds": round(time.time() - t0, 1)}


def preview(state):
    """Whole truck, procedural materials, one damage state, Cycles render (look tuning)."""
    X.assign_decals()
    objs = [o for s in T["set_names"] for o in X.set_objects(s)]
    world_rebind()
    for o in objs:
        X.damage_mask(o.data)
    X.procedural_materials(objs)
    for o in bpy.data.objects:
        st = o.get("state")
        hide = (st is not None and st != state) or "_shard_" in o.name or o.users_collection[0].name == "blockout"
        o.hide_render = hide
    sc = bpy.context.scene
    setup_cycles(T["preview_samples"])
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = T["preview_size"]
    rad = lambda v: [math.radians(a) for a in v]
    cam = bpy.data.objects.new("tx_cam", bpy.data.cameras.new("tx_cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = T["preview_camera"]
    cam.rotation_euler = rad(T["preview_rotation_deg"])
    cam.data.lens = T["preview_lens"]
    world = bpy.data.worlds.new("tx_world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = T["preview_sky"] + [1]
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = T["preview_sky_strength"]
    sc.world = world
    sun = bpy.data.objects.new("tx_sun", bpy.data.lights.new("tx_sun", "SUN"))
    sun.data.energy = T["preview_sun"]
    sun.rotation_euler = rad(T["preview_sun_rotation_deg"])
    sc.collection.objects.link(sun)
    sc.render.filepath = os.path.join(BAKE, f"preview_{state}.png")
    bpy.ops.render.render(write_still=True)
    return sc.render.filepath


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(os.path.join(BAKE, "jobs"), exist_ok=True)
    if argv and argv[0] == "--dilate":  # post-process tiles baked before dilation existed
        for job in argv[1].split(","):
            s, ti = job.split(":")
            log("dilated", s, dilate_files(s, int(ti)))
        return
    if argv and argv[0] == "--preview":
        bpy.ops.wm.open_mainfile(filepath=SCENE)
        log("preview", preview(argv[1]))
        return
    jobs = argv[argv.index("--jobs") + 1].split(",")
    for job in jobs:
        set_name, ti = job.split(":")
        ti = int(ti)
        status = os.path.join(BAKE, "jobs", f"{set_name}.{X.udim(ti)}.json")
        with open(status, "w") as f:
            json.dump({"state": "running", "started": time.time()}, f)
        try:
            bpy.ops.wm.open_mainfile(filepath=SCENE)
            device = setup_cycles(T["samples"])
            log(f"{set_name} {X.udim(ti)} on {device}")
            res = bake_tile(set_name, ti)
            res.update(state="done", device=device)
        except Exception as e:  # noqa: BLE001 - reported in the status file, the next job still runs
            import traceback
            res = {"state": "failed", "error": repr(e), "trace": traceback.format_exc()}
            log(res["trace"])
        with open(status, "w") as f:
            json.dump(res, f, indent=1)
        log(job, res["state"], res.get("seconds"))


main()
