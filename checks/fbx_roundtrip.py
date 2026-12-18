"""FBX round trip (contract `fbx`). Run from disk inside Blender after tools/export_fbx.py.
Imports every file of out/<fbx.dir>/manifest.json into a temporary scene (the same axis and scale
settings as the export), compares it with the live scene, then removes everything the import
made. Writes out/fbx_roundtrip.json and sets REPORT.

Model file, per object (imported names lose Blender's .001 suffixes; <object>_LOD0 maps to the
LOD0 object):
  * every exported object comes back once, same type, same parent;
  * world matrix within fbx.matrix_tol;
  * meshes: same vertex, face and triangle counts, same UV layer names and per-corner UVs within
    fbx.uv_tol, same materials (by name), world-space vertex positions within fbx.vertex_tol;
  * custom properties (kind, mounts_on, state, panel, lod, lod0, ...) equal; array properties
    (rest_world) are not written by Blender's FBX exporter and are listed, not compared.
Action files, per action:
  * one take, named after the action, on exactly the objects the action moves (one imported
    action per object, "<object>|<action>"), over the same number of frames;
  * at every frame, the world matrix of every empty within fbx.matrix_tol of the live rig
    playing the action (both sides evaluated from their F-curves and parent chains).
"""
import contextlib
import importlib
import io
import json
import os
import re
import sys

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import lodsets as S  # noqa: E402

importlib.reload(S)
C = S.C
F = C["fbx"]
DIR = os.path.join(ROOT, "out", F["dir"])
SUFFIX = re.compile(r"\.\d{3}$")
KINDS = ("objects", "meshes", "materials", "images", "actions", "collections", "textures", "node_groups")


def base(name):
    return SUFFIX.sub("", name)


# ------------------------------------------------------------------ evaluation from F-curves
def curves(act, slot=None):
    """{(data_path, index): fcurve} of one slot (or the only slot) of an action."""
    out = {}
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                if slot is None or bag.slot == slot:
                    for fc in bag.fcurves:
                        out[(fc.data_path, fc.array_index)] = fc
    return out


def basis(ob, fcs, frame):
    def ch(path, n, default):
        return [fcs[(path, i)].evaluate(frame) if (path, i) in fcs else default[i] for i in range(n)]

    loc = Vector(ch("location", 3, ob.location))
    scale = Vector(ch("scale", 3, ob.scale))
    if ob.rotation_mode == "QUATERNION":
        rot = Quaternion(ch("rotation_quaternion", 4, ob.rotation_quaternion))
    elif ob.rotation_mode == "AXIS_ANGLE":
        a = ch("rotation_axis_angle", 4, ob.rotation_axis_angle)
        rot = Quaternion(Vector(a[1:]), a[0])
    else:
        rot = Euler(ch("rotation_euler", 3, ob.rotation_euler), ob.rotation_mode)
    return Matrix.LocRotScale(loc, rot, scale)


def world(ob, anim, frame, cache):
    """World matrix from the parent chain; anim: {object: fcurves} for the animated ones."""
    if ob.name in cache:
        return cache[ob.name]
    b = basis(ob, anim[ob], frame) if ob in anim else ob.matrix_basis
    m = b if ob.parent is None else world(ob.parent, anim, frame, cache) @ ob.matrix_parent_inverse @ b
    cache[ob.name] = m
    return m


def mat_err(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4))


# ------------------------------------------------------------------ import
def snapshot_ids():
    return {k: set(getattr(bpy.data, k)) for k in KINDS}


def import_file(path):
    before = snapshot_ids()
    sc = bpy.data.scenes.new("fbx_roundtrip")
    with contextlib.redirect_stdout(io.StringIO()), \
            bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
        bpy.ops.import_scene.fbx(filepath=path, axis_forward=F["axis_forward"], axis_up=F["axis_up"],
                                 global_scale=F["global_scale"], use_custom_props=True, use_anim=True,
                                 use_image_search=False, ignore_leaf_bones=False)
    new = {k: [x for x in getattr(bpy.data, k) if x not in before[k]] for k in KINDS}
    return sc, new


def cleanup(sc, new):
    bpy.data.scenes.remove(sc)
    for k in KINDS:
        coll = getattr(bpy.data, k)
        for x in new[k]:
            try:
                coll.remove(x)
            except (ReferenceError, RuntimeError):
                pass


# ------------------------------------------------------------------ model file
def source_of(name):
    """Live object an exported name stands for (LOD0 copies were named <object>_LOD0)."""
    tail = S.L["suffix"] + "0"
    if name.endswith(tail) and bpy.data.objects.get(name[: -len(tail)]) is not None:
        return bpy.data.objects[name[: -len(tail)]], True
    return bpy.data.objects.get(name), False


def simple_props(ob, renamed):
    out, skipped = {}, []
    for k, v in ob.items():
        if isinstance(v, (int, float, str)):
            out[k] = v
        else:
            skipped.append(k)
    if renamed:  # the export gave the LOD0 copies these
        out["lod"] = 0
        out["lod0"] = ob.name
        if ob.get("state"):
            out["panel"] = S.lod_name(ob.get("panel", ob.name), 0)
    return out, skipped


def face_materials(me):
    """Material name per face (FBX merges slots that hold the same material, so compare these)."""
    names = [base(m.name) if m else None for m in me.materials]
    return [names[p.material_index] if names else None for p in me.polygons]


def uv_err(a, b):
    err = 0.0
    for la, lb in zip(a.uv_layers, b.uv_layers):
        n = len(la.data)
        ua, ub = [0.0] * (2 * n), [0.0] * (2 * n)
        la.data.foreach_get("uv", ua)
        lb.data.foreach_get("uv", ub)
        err = max(err, max((abs(x - y) for x, y in zip(ua, ub)), default=0.0))
    return err


def vert_err(a, wa, b, wb):
    n = len(a.vertices)
    ca, cb = [0.0] * (3 * n), [0.0] * (3 * n)
    a.vertices.foreach_get("co", ca)
    b.vertices.foreach_get("co", cb)
    err = 0.0
    for i in range(n):
        pa = wa @ Vector(ca[3 * i:3 * i + 3])
        pb = wb @ Vector(cb[3 * i:3 * i + 3])
        err = max(err, (pa - pb).length)
    return err


def check_model(path, expect):
    sc, new = import_file(path)
    problems, worst = [], {"matrix": 0.0, "vertex": 0.0, "uv": 0.0}
    skipped_props = set()
    try:
        imported = {}
        for o in new["objects"]:
            imported.setdefault(base(o.name), []).append(o)
        dup = [n for n, os_ in imported.items() if len(os_) > 1]
        missing = sorted(set(expect) - set(imported))
        extra = sorted(set(imported) - set(expect))
        problems += [f"duplicate {n}" for n in dup] + [f"missing {n}" for n in missing[:20]]
        problems += [f"unexpected {n}" for n in extra[:20]]
        for name in sorted(set(expect) & set(imported)):
            src, renamed = source_of(name)
            imp = imported[name][0]
            if imp.type != src.type:
                problems.append(f"{name}: type {imp.type} != {src.type}")
                continue
            want_parent = src.parent.name if src.parent else None
            got_parent = base(imp.parent.name) if imp.parent else None
            if got_parent != want_parent:
                problems.append(f"{name}: parent {got_parent} != {want_parent}")
            ws = world(src, {}, 0, {})
            wi = world(imp, {}, 0, {})
            e = mat_err(ws, wi)
            worst["matrix"] = max(worst["matrix"], e)
            if e > F["matrix_tol"]:
                problems.append(f"{name}: world matrix off by {e:.2e}")
            props, skipped = simple_props(src, renamed)
            skipped_props.update(skipped)
            got = {k: v for k, v in imp.items() if isinstance(v, (int, float, str))}
            for k, v in props.items():
                g = got.get(k)
                if g is None or (g != v and not (isinstance(v, float) and abs(g - v) < 1e-6)):
                    problems.append(f"{name}: property {k} {g!r} != {v!r}")
            if src.type != "MESH":
                continue
            a, b = src.data, imp.data
            if (len(a.vertices), len(a.polygons), S.tris(a)) != (len(b.vertices), len(b.polygons), S.tris(b)):
                problems.append(f"{name}: verts/faces/tris {len(b.vertices)}/{len(b.polygons)}/{S.tris(b)} "
                                f"!= {len(a.vertices)}/{len(a.polygons)}/{S.tris(a)}")
                continue
            if [u.name for u in a.uv_layers] != [u.name for u in b.uv_layers]:
                problems.append(f"{name}: UV layers {[u.name for u in b.uv_layers]}")
            else:
                e = uv_err(a, b)
                worst["uv"] = max(worst["uv"], e)
                if e > F["uv_tol"]:
                    problems.append(f"{name}: UVs off by {e:.2e}")
            if face_materials(a) != face_materials(b):
                problems.append(f"{name}: face materials differ")
            e = vert_err(a, ws, b, wi)
            worst["vertex"] = max(worst["vertex"], e)
            if e > F["vertex_tol"]:
                problems.append(f"{name}: vertices off by {e:.2e}")
        counts = {"objects": len(new["objects"]), "meshes": len(new["meshes"]),
                  "materials": sorted({base(m.name) for m in new["materials"]}),
                  "tris": sum(S.tris(o.data) for o in new["objects"] if o.type == "MESH")}
    finally:
        cleanup(sc, new)
    return {"green": not problems, "problems": problems[:40], "problem_count": len(problems),
            "worst": worst, "imported": counts, "array_props_not_in_fbx": sorted(skipped_props)}


# ------------------------------------------------------------------ action files
def curve_range(fc):
    vals = [k.co[1] for k in fc.keyframe_points]
    return max(vals) - min(vals) if vals else 0.0


def check_action(path, act, entry):
    src_anim = {bpy.data.objects[s.name_display]: curves(act, s) for s in act.slots}
    f0, f1 = (int(round(f)) for f in act.frame_range)
    sc, new = import_file(path)
    problems, worst = [], 0.0
    try:
        objs = {base(o.name): o for o in new["objects"]}
        if sorted(objs) != sorted(entry["objects"]):
            problems.append(f"objects {sorted(objs)} != {entry['objects']}")
        takes = sorted({a.name.split("|", 1)[1] for a in new["actions"] if "|" in a.name})
        if takes != [act.name]:
            problems.append(f"takes {takes} != [{act.name}]")
        imp_anim = {o: curves(o.animation_data.action) for o in new["objects"]
                    if o.animation_data and o.animation_data.action}
        keyed = {base(o.name): fcs for o, fcs in imp_anim.items()}
        moving = set(entry["moving"])
        if not moving <= set(keyed):
            problems.append(f"moving objects without keys: {sorted(moving - set(keyed))}")
        # anything else keyed is a static ancestor carrying exporter float noise: bounded
        noise = {n: max((curve_range(fc) for fc in fcs.values()), default=0.0)
                 for n, fcs in keyed.items() if n not in moving}
        for n, r in noise.items():
            if r > F["noise_tol"]:
                problems.append(f"{n}: keyed although static, range {r:.2e}")
        moved = sorted(moving & set(keyed))
        keys = [kp.co[0] for fcs in imp_anim.values() for fc in fcs.values() for kp in fc.keyframe_points]
        g0, g1 = (min(keys), max(keys)) if keys else (0.0, 0.0)
        if round(g1 - g0) != f1 - f0:
            problems.append(f"imported frames {g0}-{g1}, live {f0}-{f1}")
        off = g0 - f0
        for f in range(f0, f1 + 1):
            cs, ci = {}, {}
            for name, imp in objs.items():
                src = bpy.data.objects[name]
                e = mat_err(world(src, src_anim, f, cs), world(imp, imp_anim, f + off, ci))
                worst = max(worst, e)
                if e > F["matrix_tol"]:
                    problems.append(f"frame {f} {name}: off by {e:.2e}")
        info = {"take": takes, "objects_moved": moved, "frames": [f0, f1], "imported_frames": [g0, g1],
                "empties": len(objs), "static_keyed": {n: r for n, r in sorted(noise.items())},
                "max_static_noise": max(noise.values(), default=0.0)}
    finally:
        cleanup(sc, new)
    return {"green": not problems, "problems": problems[:20], "problem_count": len(problems),
            "worst_matrix": worst, **info}


def main():
    with open(os.path.join(DIR, "manifest.json")) as f:
        man = json.load(f)
    # what the model file must hold: every empty, LOD0 copies and LOD objects
    expect = [o.name for o in bpy.data.objects if o.type == "EMPTY" and ("rest_world" in o or o.get("kind"))]
    expect += [S.lod_name(o.name, 0) for o in S.lod0_meshes()]
    expect += [o.name for lv in S.L["levels"] for o in S.level_meshes(lv)]
    rep = {"model": check_model(os.path.join(DIR, man["model"]["file"]), set(expect)), "actions": {}}
    missing = sorted(a.name for a in bpy.data.actions if a.name not in man["actions"] and a.slots
                     and all("rest_world" in bpy.data.objects.get(s.name_display, {}) for s in a.slots))
    for name, entry in sorted(man["actions"].items()):
        rep["actions"][name] = check_action(os.path.join(DIR, entry["file"]), bpy.data.actions[name], entry)
    rep["actions_not_exported"] = missing
    rep["all_green"] = (rep["model"]["green"] and not missing
                        and all(a["green"] for a in rep["actions"].values()))
    with open(os.path.join(ROOT, "out", "fbx_roundtrip.json"), "w") as f:
        json.dump(rep, f, indent=2)
    return rep


if __name__ == "__main__":
    REPORT = main()
