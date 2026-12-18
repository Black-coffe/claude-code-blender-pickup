"""Renders for the blind panel review (contract `review`). Run from disk inside Blender after a full build.

Every subject in review.subjects is rendered from every view in review.views (detail_views
cameras, offscreen viewport render, Solid / Color: Texture: the same lights for all) to
render/review/<subject>_<view>.png:
  ours       the truck with every panel in `state` (glass: shards when broken)
  blockout   the hidden blockout part alone (known-bad)
  reference  review.reference.file (a CC0 glTF) alone, imported into its own collection, scaled
             uniformly to our truck's length, nose to -Y, wheels on the ground, centred on ours
SUBJECTS = [...] / VIEWS = [...] limit the run. KEEP_REFERENCE = True leaves the reference in
the scene (to check its fit). ROUND = "rerun" renders review.rerun's subjects to its render_dir;
OUT_DIR = "out/..." writes a preview elsewhere. Afterwards the truck is back in the intact state, rest pose, the
blockout hidden, the reference removed, the live window at the first detail view. Sets REPORT.
"""
import importlib
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

importlib.reload(_contract)
C = _contract.load()
R = C["review"]
ROUND = globals().get("ROUND")  # None: round one; "rerun": review.rerun overrides (its own subjects and folder)
RR = {**R, **R[ROUND]} if ROUND else R
SUBJECTS = globals().get("SUBJECTS") or list(RR["subjects"])
VIEWS = globals().get("VIEWS") or R["views"]
KEEP_REFERENCE = globals().get("KEEP_REFERENCE", False)
OUT = os.path.join(ROOT, globals().get("OUT_DIR") or RR["render_dir"])  # OUT_DIR: a preview folder (out/...)
PARTS = [p for p in C["assembly"]["parts"] if p != C["blockout"]["collection"]]

_dv = os.path.join(ROOT, "tools", "detail_views.py")
DV = {"__name__": "detail_views_lib", "__file__": _dv}
# borrows areas / set_view / rest; its body also puts the live window at its first view (we end there anyway)
exec(compile(open(_dv, encoding="utf-8").read(), _dv, "exec"), DV)


def layer(name):
    return bpy.context.view_layer.layer_collection.children.get(name)


def show_parts(on):
    for p in PARTS:
        lc = layer(p)
        if lc:
            lc.hide_viewport = not on


def show_state(state):
    """Every panel in `state`; a panel without it (glass has no dented state) shows intact."""
    have = {}
    for o in bpy.data.objects:
        if o.get("state") and not o.get("lod"):
            have.setdefault(o.get("panel", o.name), set()).add(o["state"])
    for o in bpy.data.objects:
        st = o.get("state")
        if st is None or o.get("lod"):
            continue
        want = state if state in have[o.get("panel", o.name)] else "intact"
        o.hide_viewport = o.hide_render = st != want


def show_blockout(on):
    for o in bpy.data.collections[C["blockout"]["collection"]].all_objects:
        o.hide_viewport = not on


def our_bounds():
    pts = []
    for p in PARTS:
        for o in bpy.data.collections[p].all_objects:
            if o.type == "MESH" and o.get("state", "intact") == "intact" and not o.get("lod"):
                pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    return (Vector([min(q[i] for q in pts) for i in range(3)]), Vector([max(q[i] for q in pts) for i in range(3)]))


def remove_reference():
    coll = bpy.data.collections.get(R["reference"]["collection"])
    if coll is None:
        return
    for o in list(coll.all_objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(coll)
    for blocks in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for b in list(blocks):
            if b.users == 0:
                blocks.remove(b)


def import_reference():
    """The reference glTF in its own collection: uniform scale to our length (Y), its nose to
    -Y (yaw_deg), lowest point on the ground, centred on our truck in X and Y."""
    remove_reference()
    ref = R["reference"]
    coll = bpy.data.collections.new(ref["collection"])
    bpy.context.scene.collection.children.link(coll)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, ref["file"]))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
    roots = [o for o in new if o.parent is None]
    piv = bpy.data.objects.new("review_reference_root", None)
    coll.objects.link(piv)
    for o in roots:
        o.parent = piv
    piv.rotation_euler = (0.0, 0.0, math.radians(ref["yaw_deg"]))
    bpy.context.view_layer.update()
    meshes = [o for o in new if o.type == "MESH"]
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector([min(q[i] for q in pts) for i in range(3)])
    hi = Vector([max(q[i] for q in pts) for i in range(3)])
    olo, ohi = our_bounds()
    s = (ohi.y - olo.y) / (hi.y - lo.y)
    centre = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    goal = Vector(((olo.x + ohi.x) / 2, (olo.y + ohi.y) / 2, 0.0))
    piv.matrix_world = Matrix.Translation(goal) @ Matrix.Scale(s, 4) @ Matrix.Translation(-centre) @ piv.matrix_world
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    size = [round(max(q[i] for q in pts) - min(q[i] for q in pts), 3) for i in range(3)]
    return {"objects": len(new), "scale": round(s, 4), "size_xyz": size,
            "ours_xyz": [round(v, 3) for v in (ohi - olo)]}


def subject(name):
    spec = R["subjects"][name]
    kind = spec["kind"]
    remove_reference()
    info = None
    if kind == "ours":
        show_parts(True)
        show_blockout(False)
        show_state(spec["state"])
    elif kind == "blockout":
        show_parts(False)
        show_blockout(True)
    elif kind == "reference":
        show_parts(False)
        show_blockout(False)
        info = import_reference()
    else:
        raise ValueError(f"unknown subject kind {kind!r}")
    return info


def render(subj, view):
    sc = bpy.context.scene
    w, a = next(DV["areas"]())
    reg = next(r for r in a.regions if r.type == "WINDOW")
    DV["set_view"](view)
    path = os.path.join(OUT, f"{subj}_{view}.png")
    with bpy.context.temp_override(window=w, area=a, region=reg):
        sc.render.filepath = path
        bpy.ops.render.opengl(write_still=True, view_context=True)
    return os.path.relpath(path, ROOT)


def restore():
    if not KEEP_REFERENCE:
        remove_reference()
    show_parts(True)
    show_blockout(False)
    show_state("intact")
    DV["rest"]()
    DV["set_view"](next(iter(C["detail_views"]["views"])))


def main():
    os.makedirs(OUT, exist_ok=True)
    sc = bpy.context.scene
    old = sc.render.filepath
    out, ref = {}, None
    try:
        for s in SUBJECTS:
            info = subject(s)
            ref = info or ref
            out[s] = [render(s, v) for v in VIEWS]
    finally:
        sc.render.filepath = old
        restore()
    return {"renders": sum(len(v) for v in out.values()), "subjects": list(out), "views": VIEWS, "reference_fit": ref}


if __name__ == "__main__":
    REPORT = main()
