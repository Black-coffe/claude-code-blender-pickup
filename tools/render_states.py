"""Render the damage states side by side. Run from disk inside Blender after a full build.

STATES (default): the whole truck three times from one 3/4 camera - every panel intact, every
panel dented, every panel broken with every window as shards - joined into
render/damage_states.png (left to right: intact, dented, broken), each shot labelled.
PHYSICS = True: the kept physics_test scene (run checks/physics_test.py with KEEP = True first)
at render.physics_frames, joined into render/physics_frames.png.
The camera and labels live in a temporary collection that is removed afterwards; the part
visibility is put back (intact shown, damage states hidden). Numbers: contract.yaml `render`.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
RC = C["render"]
PHYSICS = globals().get("PHYSICS", False)
OUT = os.path.join(ROOT, "render")


def part_objects():
    out = []
    for part in C["assembly"]["parts"]:
        coll = bpy.data.collections.get(part)
        if coll and part != C["blockout"]["collection"]:
            out += [o for o in coll.objects if o.type == "MESH"]
    return out


def show(state):
    """Panels in `state`; glass: the intact pane unless state is broken (then its shards)."""
    for ob in part_objects():
        s = ob.get("state")
        if s is None:
            continue
        is_glass = ob.users_collection[0].name == "glass"
        want = (s == "broken") if (is_glass and state == "broken") else \
               (s == "intact") if is_glass else (s == state)
        ob.hide_viewport = ob.hide_render = not want


def setup(sc):
    sc.render.engine = RC["engine"]
    sc.render.resolution_x = round(RC["resolution_x"] * RC["states_scale"])
    sc.render.resolution_y = round(RC["resolution_y"] * RC["states_scale"])
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")
    sc.world.color = RC["background"]
    sc.view_settings.view_transform = "Standard"


def rig(sc, az_deg, el_deg, lo, hi):
    old = bpy.data.collections.get(RC["states_collection"])
    if old:
        remove_rig(old)
    coll = bpy.data.collections.new(RC["states_collection"])
    sc.collection.children.link(coll)
    centre, az, el = (lo + hi) / 2, math.radians(az_deg), math.radians(el_deg)
    direction = Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))
    cam = bpy.data.objects.new("states_cam", bpy.data.cameras.new("states_cam"))
    cam.data.lens = RC["three_quarter_lens_mm"]
    coll.objects.link(cam)
    sc.camera = cam
    from bpy_extras.object_utils import world_to_camera_view
    corners = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    dist = RC["camera_distance"]
    for _ in range(RC["fit_iterations"]):
        cam.location = centre + direction * dist
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        spread = max(max(abs(c - 0.5) for c in world_to_camera_view(sc, cam, p)[:2]) for p in corners) * 2
        dist *= spread * RC["margin"]
    return coll, cam, centre, direction


def label(coll, cam, text, anchor):
    cu = bpy.data.curves.new(f"label_{text}", "FONT")
    cu.body = text
    cu.size = RC["label_size"]
    ob = bpy.data.objects.new(f"label_{text}", cu)
    ob.location = anchor
    ob.rotation_euler = cam.rotation_euler
    coll.objects.link(ob)
    mat = bpy.data.materials.get("label_black") or bpy.data.materials.new("label_black")
    mat.diffuse_color = (0, 0, 0, 1)
    cu.materials.append(mat)
    return ob


def remove_rig(coll):
    for ob in list(coll.objects):
        data = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if isinstance(data, bpy.types.Camera):
            bpy.data.cameras.remove(data)
        elif isinstance(data, bpy.types.Curve):
            bpy.data.curves.remove(data)
    bpy.data.collections.remove(coll)


def shoot(sc, path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    return px


def join(shots, path):
    """Crop every shot to the union of their non-background pixels (plus a margin), then
    put them side by side."""
    bg = np.array(RC["background"], dtype=np.float32)
    mask = np.zeros(shots[0].shape[:2], dtype=bool)
    for s in shots:
        mask |= np.abs(s[..., :3] - bg).max(axis=2) > 0.02
    rows, cols = np.where(mask.any(axis=1))[0], np.where(mask.any(axis=0))[0]
    pad = round(RC["crop_pad"] * shots[0].shape[0])
    r0, r1 = max(0, rows[0] - pad), min(mask.shape[0], rows[-1] + pad + 1)
    c0, c1 = max(0, cols[0] - pad), min(mask.shape[1], cols[-1] + pad + 1)
    strip = np.concatenate([s[r0:r1, c0:c1] for s in shots], axis=1)
    h, w = strip.shape[:2]
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=True)
    img.pixels[:] = strip.ravel()
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    for p in shots_paths:
        if os.path.exists(p):
            os.remove(p)


shots_paths = []


def bounds(objs, dg=None):
    pts = []
    for o in objs:
        M = (o.evaluated_get(dg) if dg else o).matrix_world
        pts += [M @ v.co for v in o.data.vertices]
    return (Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)]))


def states():
    sc = bpy.context.scene
    setup(sc)
    bpy.context.view_layer.update()
    visible = [o for o in part_objects() if o.get("state", "intact") == "intact"]
    lo, hi = bounds(visible)
    coll, cam, centre, direction = rig(sc, RC["states_azimuth_deg"], RC["states_elevation_deg"], lo, hi)
    shots = []
    up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
    right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
    try:
        for state in C["damage"]["states"]:
            show(state)
            lab = label(coll, cam, state.upper(), centre - right * (hi - lo).length * 0.42 + up * (hi - lo).length * 0.3)
            p = os.path.join(OUT, f"_states_{state}.png")
            shots_paths.append(p)
            shots.append(shoot(sc, p))
            bpy.data.objects.remove(lab, do_unlink=True)
        join(shots, os.path.join(OUT, "damage_states.png"))
    finally:
        show("intact")
        remove_rig(coll)
    return {"file": "render/damage_states.png", "order": C["damage"]["states"]}


def physics():
    sc = bpy.data.scenes.get(C["physics_test"]["scene"])
    if sc is None:
        raise RuntimeError("no physics_test scene: run checks/physics_test.py with KEEP = True first")
    win = bpy.context.window
    old = win.scene
    win.scene = sc
    try:
        setup(sc)
        sc.frame_set(1)
        objs = [o for o in sc.collection.objects if o.type == "MESH" and not o.name.startswith("pt_ground")]
        for o in sc.collection.objects:
            if o.name.startswith("pt_ground"):
                o.hide_render = True  # a 30 m floor would fill the frame and defeat the crop
        lo, hi = bounds(objs, bpy.context.evaluated_depsgraph_get())
        coll, cam, centre, direction = rig(sc, RC["physics_azimuth_deg"], RC["physics_elevation_deg"], lo, hi)
        up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
        right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
        shots = []
        for f in range(1, max(RC["physics_frames"]) + 1):  # the cache fills in frame order
            sc.frame_set(f)
            if f in RC["physics_frames"]:
                lab = label(coll, cam, f"FRAME {f}", centre - right * (hi - lo).length * 0.42 + up * (hi - lo).length * 0.3)
                p = os.path.join(OUT, f"_physics_{f}.png")
                shots_paths.append(p)
                shots.append(shoot(sc, p))
                bpy.data.objects.remove(lab, do_unlink=True)
        join(shots, os.path.join(OUT, "physics_frames.png"))
        remove_rig(coll)
    finally:
        win.scene = old
    return {"file": "render/physics_frames.png", "frames": RC["physics_frames"]}


if __name__ == "__main__":
    REPORT = physics() if PHYSICS else states()
