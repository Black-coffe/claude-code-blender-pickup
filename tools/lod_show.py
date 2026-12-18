"""Show the LOD levels in a row beside LOD0 in the live window (contract lod.show_*).

LEVELS (default: every built level) are placed as collection instances of their level collection,
lod.show_spacing apart along +X; a label over each truck gives its level and its triangles in the
damage state the truck shows. Every 3D view is pointed at the row (lod.show_view) and kept in
Solid view, Color: Texture. SNAPSHOT = True also writes render/lod_show.png (offscreen viewport
render). APPLY = False removes the row. Sets REPORT.
"""
import importlib
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import lodsets as S  # noqa: E402

importlib.reload(S)
L = S.L
APPLY = globals().get("APPLY", True)
SNAPSHOT = globals().get("SNAPSHOT", False)
LEVELS = globals().get("LEVELS") or [lv for lv in L["levels"] if S.level_meshes(lv)]


def remove():
    coll = bpy.data.collections.get(L["show_collection"])
    if coll is None:
        return
    for o in list(coll.objects):
        data = o.data
        bpy.data.objects.remove(o)
        if data is not None and data.users == 0:
            bpy.data.curves.remove(data)
    bpy.data.collections.remove(coll)


def shown_tris(objs):
    """Triangles of the objects the truck shows now (visible damage state)."""
    return sum(S.tris(o.data) for o in objs if not o.hide_viewport)


def label(coll, text, x, rot):
    cu = bpy.data.curves.new(f"lod_label_{x:.1f}", "FONT")
    cu.body = text
    cu.size = L["label_size"]
    cu.align_x = "CENTER"
    ob = bpy.data.objects.new(cu.name, cu)
    coll.objects.link(ob)
    ob.location = (x, 0.0, L["label_z"])
    ob.rotation_euler = rot
    return ob


def point_views(n):
    az, el = (math.radians(a) for a in L["show_view"])
    rot = Euler((math.pi / 2 - el, 0.0, az), "XYZ")
    centre = Vector((n * L["show_spacing"] / 2, 0.0, 1.2))
    # corners of the row: every truck's box (from the LOD0 bounds) and the labels above them
    lo = Vector((min(c[i] for o in S.lod0_meshes() if not o.hide_viewport
                     for c in (o.matrix_world @ Vector(b) for b in o.bound_box)) for i in range(3)))
    hi = Vector((max(c[i] for o in S.lod0_meshes() if not o.hide_viewport
                     for c in (o.matrix_world @ Vector(b) for b in o.bound_box)) for i in range(3)))
    hi.z = max(hi.z, L["label_z"] + 2.2 * L["label_size"])
    pts = [Vector((x + k * L["show_spacing"], y, z)) for k in range(n + 1)
           for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    views = 0
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type != "VIEW_3D":
                continue
            sp = a.spaces.active
            sp.shading.type = "SOLID"
            sp.shading.color_type = "TEXTURE"
            r3 = sp.region_3d
            r3.view_perspective = "PERSP"
            r3.view_rotation = rot.to_quaternion()
            r3.view_location = centre
            fit_distance(a, r3, pts)
            views += 1
    return views, rot


def fit_distance(area, r3, pts):
    """Move the view in or out until the points fill the region (margin lod.show_margin)."""
    reg = next(r for r in area.regions if r.type == "WINDOW")
    tx = 36.0 / area.spaces.active.lens  # the 3D view's lens is on a 72 mm sensor width
    ty = tx * reg.height / reg.width
    inv = r3.view_rotation.to_matrix().inverted()
    rel = [inv @ (p - r3.view_location) for p in pts]  # view space, camera looking down -Z
    d = 20.0
    for _ in range(40):
        fill = max(max(abs(v.x) / ((d - v.z) * tx), abs(v.y) / ((d - v.z) * ty)) for v in rel)
        fill *= L["show_margin"]
        if abs(fill - 1.0) < 1e-4:
            break
        d *= fill
    r3.view_distance = d
    return d


def snapshot():
    sc = bpy.context.scene
    path = os.path.join(ROOT, "render", "lod_show.png")
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                reg = next(r for r in a.regions if r.type == "WINDOW")
                with bpy.context.temp_override(window=w, area=a, region=reg):
                    old = sc.render.filepath
                    sc.render.filepath = path
                    bpy.ops.render.opengl(write_still=True, view_context=True)
                    sc.render.filepath = old
                return path
    return None


def main():
    remove()
    if not APPLY:
        return {"removed": True}
    coll = bpy.data.collections.new(L["show_collection"])
    bpy.context.scene.collection.children.link(coll)
    n = len(LEVELS)
    views, rot = point_views(n)
    rows = [("LOD0", 0.0, shown_tris(S.lod0_meshes()))]
    for i, lv in enumerate(LEVELS, 1):
        x = i * L["show_spacing"]
        inst = bpy.data.objects.new(f"show_{lv}", None)
        inst.instance_type = "COLLECTION"
        inst.instance_collection = bpy.data.collections[lv]
        inst.location = (x, 0.0, 0.0)
        coll.objects.link(inst)
        rows.append((f"LOD{S.level_index(lv)}", x, shown_tris(S.level_meshes(lv))))
    for name, x, t in rows:
        label(coll, f"{name}\n{t:,} tris", x, rot)
    rep = {"levels": [r[0] for r in rows], "tris": {r[0]: r[2] for r in rows}, "views": views}
    if SNAPSHOT:
        rep["snapshot"] = snapshot()
    return rep


if __name__ == "__main__":
    REPORT = main()
