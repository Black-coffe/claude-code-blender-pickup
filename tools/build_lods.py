"""Build LOD1-LOD3 of every part mesh (contract `lod`). Run from disk inside Blender after the
parts, the rig and the textures (build_all runs it last; rerun it after rebuilding a part).

Per level, one edge-collapse ratio per damage state is solved so the whole truck lands on
lod.ratio x its LOD0 triangles in each state: the intact state fixes the ratio of every mesh it
shows, the dented and broken states then solve one ratio for their own panels and shards; no mesh
goes below lod.min_tris. Meshes with at most lod.keep_below triangles (the glass panes) are reused
unchanged. Each mesh is decimated once
(the four wheels keep sharing one mesh) by a Decimate (collapse) modifier on a temporary object;
the result keeps every UV layer, the materials and the seams; its BakeUV is clamped to the LOD0
mesh's BakeUV bounds (the collapse can extrapolate UVs past an island edge). Shells the collapse squashed flat
(fewer than 4 faces, or two faces on the same vertices: thin bars at LOD3) are deleted.

Each LOD object <name>_LOD<k> sits on the same attach empty with the same transform as its LOD0,
carries its `state`, its `panel` (suffixed, so the levels never mix) and `lod`/`lod0`, and lives in
the level's collection under lod.collection, which is excluded from the view layer
(tools/lod_show.py shows the levels beside LOD0). LEVELS = ["lod1"] rebuilds only those levels.
Sets REPORT.
"""
import importlib
import os
import sys

import bmesh
import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import lodsets as S  # noqa: E402

importlib.reload(S)
L = S.L
LEVELS = globals().get("LEVELS") or L["levels"]
TMP = "lod_tmp"


def collections():
    sc = bpy.context.scene
    top = bpy.data.collections.get(L["collection"])
    if top is None:
        top = bpy.data.collections.new(L["collection"])
    if top.name not in sc.collection.children:
        sc.collection.children.link(top)
    for lv in L["levels"]:
        c = bpy.data.collections.get(lv) or bpy.data.collections.new(lv)
        if c.name not in top.children:
            top.children.link(c)
    bpy.context.view_layer.layer_collection.children[top.name].exclude = True
    return top


def clear(level):
    coll = bpy.data.collections[level]
    for o in list(coll.objects):
        bpy.data.objects.remove(o)
    for me in list(bpy.data.meshes):
        if (me.get("lod_level") == level or me.name.endswith("~replaced")) and me.users == 0:
            bpy.data.meshes.remove(me)  # ~replaced: an old LOD0 mesh a part rebuild left to its LOD copies


def floored(q, t):
    """Collapse ratio for a mesh of t triangles at state ratio q: never below lod.min_tris."""
    return min(1.0, max(q, L["min_tris"] / t))


def mesh_ratios(ratio, objs):
    """{LOD0 mesh name: collapse ratio} so every state's total is ratio x its LOD0 total.
    One ratio q per state (bisection; the min_tris floor makes the total non-linear in q)."""
    keep = L["keep_below"]
    r = {}
    for s, shown in S.shown_in_states(objs).items():
        target = ratio * sum(S.tris(o.data) for o in shown)
        fixed, free = 0.0, []
        for o in shown:
            t = S.tris(o.data)
            if t <= keep:
                fixed += t
            elif o.data.name in r:
                fixed += r[o.data.name] * t
            else:
                free.append((o.data.name, t))
        if not free:
            continue
        lo, hi = 0.0, 1.0
        for _ in range(60):
            q = (lo + hi) / 2
            if fixed + sum(floored(q, t) * t for _, t in free) > target:
                hi = q
            else:
                lo = q
        if hi >= 1.0:
            raise ValueError(f"lod ratio {ratio}: state {s} cannot reach its target")
        for name, t in free:
            r.setdefault(name, floored(q, t))
    return r


def decimate(me, ratio, tmp_coll):
    ob = bpy.data.objects.new("lod_src", me)
    tmp_coll.objects.link(ob)
    mod = ob.modifiers.new("lod", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    bpy.data.objects.remove(ob)
    clamp_bake_uv(out, me)
    drop_flat_shells(out)
    return out


def clamp_bake_uv(lod, src):
    """The collapse can place a merged vertex off the edge it removed and extrapolate its UVs a few
    pixels past the island; keep the atlas UVs inside the LOD0 mesh's own bounds (inside its slot)."""
    name = S.C["textures"]["layer"]
    a, b = src.uv_layers.get(name), lod.uv_layers.get(name)
    if a is None or b is None or not len(a.data):
        return
    ua = np.empty(len(a.data) * 2)
    a.data.foreach_get("uv", ua)
    ua = ua.reshape(-1, 2)
    ub = np.empty(len(b.data) * 2)
    b.data.foreach_get("uv", ub)
    ub = np.clip(ub.reshape(-1, 2), ua.min(axis=0), ua.max(axis=0))
    b.data.foreach_set("uv", ub.ravel())


def flat_shells(bm):
    """Shells the collapse flattened: fewer than 4 faces, or two faces on the same vertices (a thin
    bar squashed into a zero-volume 'pillow'). FBX importers drop such duplicate faces."""
    bm.faces.ensure_lookup_table()
    seen, out = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, comp = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        keys = [frozenset(v.index for v in g.verts) for g in comp]
        if len(comp) < 4 or len(set(keys)) < len(keys):
            out.append(comp)
    return out


def drop_flat_shells(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    flat = flat_shells(bm)
    if flat:
        verts = {v for comp in flat for f in comp for v in f.verts}
        bmesh.ops.delete(bm, geom=sorted(verts, key=lambda v: v.index), context="VERTS")
        bm.to_mesh(me)
    bm.free()
    return len(flat)


def build_level(level, objs, tmp_coll):
    k = S.level_index(level)
    clear(level)
    ratios = mesh_ratios(L["ratio"][k - 1], objs)
    coll = bpy.data.collections[level]
    made = {}
    for o in objs:
        src = o.data
        if src.name not in made:
            if src.name in ratios:
                me = decimate(src, ratios[src.name], tmp_coll)
                me.name = S.lod_name(src.name, k)
                me["lod_level"] = level
                me["lod_of"] = src.name
            else:
                me = src  # too small to simplify: reused unchanged
            made[src.name] = me
        lo = bpy.data.objects.new(S.lod_name(o.name, k), made[src.name])
        coll.objects.link(lo)
        lo.parent = o.parent
        lo.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        lo.matrix_basis = o.matrix_basis.copy()
        for key, v in o.items():
            lo[key] = v
        if o.get("state"):
            lo["panel"] = S.lod_name(o.get("panel", o.name), k)
        lo["lod"] = k
        lo["lod0"] = o.name
        lo.hide_viewport, lo.hide_render = o.hide_viewport, o.hide_render
    return {"ratio": L["ratio"][k - 1], "collapse_ratio": {"min": round(min(ratios.values()), 4),
                                                          "max": round(max(ratios.values()), 4)},
            "objects": len(coll.objects), "state_tris": S.state_totals(list(coll.objects))}


def main():
    collections()
    tmp = bpy.data.collections.new(TMP)
    bpy.context.scene.collection.children.link(tmp)
    try:
        objs = S.lod0_meshes()
        rep = {"lod0_state_tris": S.state_totals(objs)}
        for lv in LEVELS:
            rep[lv] = build_level(lv, objs, tmp)
    finally:
        bpy.data.collections.remove(tmp)
    return rep


if __name__ == "__main__":
    REPORT = main()
