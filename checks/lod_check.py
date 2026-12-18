"""LOD check (contract lod, lod_check, mesh_check). Run from disk inside Blender after
tools/build_lods.py. Writes out/lod_check.json and out/lod_budget.md, sets REPORT.

Green when:
  * the whole truck lands in mesh_check.lod0_total at LOD0 in every damage state (a dented or
    broken truck replaces the intact one in the same scene, so the range holds for each),
    and every part stays inside its mesh_check.tri_budget / tri_budget_damaged in every state;
  * every level, in every damage state, holds lod.ratio x LOD0 triangles within lod.tolerance;
  * every LOD0 mesh has exactly one object per level, named <name>_LOD<k>, on the same parent
    with the same transform, state and hide flags, the same materials and UV layers, at most as
    many triangles as the level above it; instances (the wheels) still share one mesh;
  * every LOD mesh is closed (no non-manifold edges), with no degenerate faces, no loose
    geometry, consistent winding and outward-facing shells, and no shell squashed flat (fewer
    than 4 faces, or two faces on the same vertices);
  * its BakeUV stays inside its LOD0 mesh's square in the texture atlas (tools/texsets.py), so
    it never samples another mesh's texture (the collapse may carry a UV a few pixels past the
    LOD0 island, into the slot's dilated padding).
Information only: the largest distance between each LOD surface and its LOD0 (both ways).
"""
import importlib
import json
import os
import sys

import bmesh
import bpy
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "checks"))
import lodsets as S  # noqa: E402
import texsets as X  # noqa: E402

importlib.reload(S)
importlib.reload(X)
B = importlib.import_module("build_lods")  # flat_shells: the same test the build uses
importlib.reload(B)
C, L = S.C, S.L
MC = C["mesh_check"]


def topology(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bad = {
        "non_manifold_edges": sum(1 for e in bm.edges if not e.is_manifold),
        "degenerate": (sum(1 for f in bm.faces if f.calc_area() < MC["min_face_area"])
                       + sum(1 for e in bm.edges if e.calc_length() < MC["min_edge_length"])),
        "loose": sum(1 for v in bm.verts if not v.link_edges) + sum(1 for e in bm.edges if not e.link_faces),
        "flipped": sum(1 for e in bm.edges if e.is_manifold and not e.is_contiguous),
    }
    vol = 0.0
    for f in bm.faces:
        vs = [v.co for v in f.verts]
        for i in range(1, len(vs) - 1):
            vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
    bad["flipped"] += vol <= 0
    bad["flat_shells"] = len(B.flat_shells(bm))
    bm.free()
    return bad


def uv_bounds(me, name="BakeUV"):
    lay = me.uv_layers.get(name)
    if lay is None or not len(lay.data):
        return None
    us = [d.uv[0] for d in lay.data]
    vs = [d.uv[1] for d in lay.data]
    return min(us), min(vs), max(us), max(vs)


def atlas_slots():
    """{LOD0 mesh name: (u0, v0, u1, v1)}: its square in the texture atlas, in UDIM units."""
    out = {}
    for s in X.T["set_names"]:
        for key, (ti, x, y, size) in X.atlas(s)["slots"].items():
            u0, v0 = ti % 10 + x / X.TILE, ti // 10 + y / X.TILE
            out[key] = (u0, v0, u0 + size / X.TILE, v0 + size / X.TILE)
    return out


def bvh(me):
    return BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])


def deviation(a, b):
    """Largest distance from a's vertices to b's surface and back (mesh space, m)."""
    ta, tb = bvh(a), bvh(b)
    d1 = max((tb.find_nearest(v.co)[3] for v in a.vertices), default=0.0)
    d2 = max((ta.find_nearest(v.co)[3] for v in b.vertices), default=0.0)
    return max(d1, d2)


def part_table(objs_by_level):
    """{state: {part: [tris at LOD0, LOD1, ...]}} plus a TOTAL row."""
    out = {}
    for s in S.STATES:
        rows = {}
        for k, objs in enumerate(objs_by_level):
            for o in S.shown_in_states(objs)[s]:
                src = o if k == 0 else bpy.data.objects[o["lod0"]]
                rows.setdefault(S.part_of(src), [0] * len(objs_by_level))[k] += S.tris(o.data)
        rows["TOTAL"] = [sum(r[k] for r in rows.values()) for k in range(len(objs_by_level))]
        out[s] = rows
    return out


def markdown(table, budgets):
    lv = ["LOD0"] + [f"LOD{S.level_index(x)}" for x in L["levels"]]
    lines = []
    for s, rows in table.items():
        lines += [f"### {s}", "", "| part | budget | " + " | ".join(lv) + " |",
                  "|---|---:|" + "---:|" * len(lv)]
        for part, r in rows.items():
            b = budgets[s].get(part)
            if b is not None:
                b = f"{b:,}"
            else:  # TOTAL: the LOD0 range holds for every state
                b = f"{MC['lod0_total'][0]:,}-{MC['lod0_total'][1]:,}"
            lines.append(f"| {part} | {b} | " + " | ".join(f"{t:,}" for t in r) + " |")
        tot = rows["TOTAL"]
        lines.append("| share of LOD0 | | " + " | ".join(f"{t / tot[0]:.1%}" for t in tot) + " |")
        lines.append("")
    return "\n".join(lines)


def main():
    lod0 = S.lod0_meshes()
    levels = [S.level_meshes(lv) for lv in L["levels"]]
    problems = []
    # ---- LOD0 budgets (mesh_check's rules: intact meshes against tri_budget, states separately)
    table = part_table([lod0] + levels)
    part_tris = {s: {} for s in S.STATES}  # per part, its own meshes of that state
    for o in lod0:
        st = o.get("state", "intact")
        if st in part_tris:
            part_tris[st][S.part_of(o)] = part_tris[st].get(S.part_of(o), 0) + S.tris(o.data)
    budgets = {s: {} for s in S.STATES}  # a part without the state shows (and budgets) its intact mesh
    for part in S.PARTS:
        for s in S.STATES:
            damaged = s != "intact" and part in part_tris[s]
            budgets[s][part] = MC["tri_budget_damaged"][part] if damaged else MC["tri_budget"][part]
    for s in S.STATES:
        for part, t in part_tris[s].items():
            if t > budgets[s][part]:
                problems.append(f"{part} {s}: {t} tris over budget {budgets[s][part]}")
    lo, hi = MC["lod0_total"]
    lod0_total = table["intact"]["TOTAL"][0]
    for s in S.STATES:
        t = table[s]["TOTAL"][0]
        if not lo <= t <= hi:
            problems.append(f"LOD0 {s}: {t} tris outside {lo}-{hi}")
    # ---- level ratios per state
    ratios = {}
    for k, lv in enumerate(L["levels"]):
        ratios[lv] = {}
        for s in S.STATES:
            tot = table[s]["TOTAL"]
            q = tot[k + 1] / tot[0]
            ratios[lv][s] = round(q, 4)
            if abs(q - L["ratio"][k]) > L["tolerance"]:
                problems.append(f"{lv} {s}: {q:.4f} of LOD0, want {L['ratio'][k]}")
    # ---- per object
    slots = atlas_slots()
    by_name = {o.name: o for objs in levels for o in objs}
    users = {}  # objects per mesh, per level: the LODs of instanced meshes stay instanced
    for lv, objs in zip(["lod0"] + L["levels"], [lod0] + levels):
        users[lv] = {}
        for o in objs:
            users[lv][o.data.name] = users[lv].get(o.data.name, 0) + 1
    dev = {lv: {} for lv in L["levels"]}
    topo_bad, checked = {}, set()
    for o in lod0:
        prev = o
        for k, lv in enumerate(L["levels"], 1):
            lo_ = by_name.get(S.lod_name(o.name, k))
            if lo_ is None:
                problems.append(f"{o.name}: no {lv} object")
                break
            if lo_.users_collection[0].name != lv:
                problems.append(f"{lo_.name}: not in collection {lv}")
            if lo_.parent != o.parent or lo_.matrix_parent_inverse != o.matrix_parent_inverse \
                    or lo_.matrix_basis != o.matrix_basis:
                problems.append(f"{lo_.name}: parent or transform differs from {o.name}")
            if lo_.get("state") != o.get("state") or lo_.hide_viewport != o.hide_viewport \
                    or lo_.hide_render != o.hide_render:
                problems.append(f"{lo_.name}: state or visibility differs from {o.name}")
            if [m.name if m else None for m in lo_.data.materials] != \
                    [m.name if m else None for m in o.data.materials]:
                problems.append(f"{lo_.name}: materials differ")
            if [u.name for u in lo_.data.uv_layers] != [u.name for u in o.data.uv_layers]:
                problems.append(f"{lo_.name}: UV layers differ")
            if S.tris(lo_.data) > S.tris(prev.data):
                problems.append(f"{lo_.name}: more triangles than {prev.name}")
            if lo_.data is not o.data and users[lv].get(lo_.data.name) != users["lod0"][o.data.name]:
                problems.append(f"{lo_.name}: instancing differs from {o.name}")
            me = lo_.data
            if me.name not in checked and me is not o.data:
                checked.add(me.name)
                t = topology(me)
                if any(t.values()):
                    topo_bad[me.name] = t
                b, slot = uv_bounds(me), slots.get(o.data.name)
                if b and slot and (b[0] < slot[0] or b[1] < slot[1] or b[2] > slot[2] or b[3] > slot[3]):
                    problems.append(f"{me.name}: BakeUV leaves the atlas slot of {o.data.name}")
                part = S.part_of(o)
                dev[lv][part] = max(dev[lv].get(part, 0.0), deviation(me, o.data))
            prev = lo_
    if topo_bad:
        problems.append(f"{len(topo_bad)} LOD meshes not clean")
    rep = {
        "all_green": not problems, "problems": problems[:40], "problem_count": len(problems),
        "lod0_tris": lod0_total, "lod0_range": [lo, hi], "ratio_of_lod0": ratios,
        "state_totals": {s: dict(zip(["LOD0"] + L["levels"], table[s]["TOTAL"])) for s in S.STATES},
        "max_deviation_m": {lv: {p: round(d, 4) for p, d in sorted(v.items())} for lv, v in dev.items()},
        "topology_bad": topo_bad, "lod_meshes_checked": len(checked), "parts": table,
    }
    os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    with open(os.path.join(ROOT, "out", "lod_check.json"), "w") as f:
        json.dump(rep, f, indent=2)
    with open(os.path.join(ROOT, "out", "lod_budget.md"), "w", encoding="utf-8") as f:
        f.write(markdown(table, budgets))
    return rep


if __name__ == "__main__":
    REPORT = main()
