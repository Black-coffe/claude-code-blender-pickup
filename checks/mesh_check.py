"""Mesh checks for part collections. Run from disk inside Blender.

Set PARTS (list of collection names) before exec to check a subset; default is
contract mesh_check.parts. Writes out/mesh_check.json and sets REPORT.

Per mesh object:
  non_manifold_edges  edges without exactly two faces (open boundaries, fins)
  non_manifold_verts  verts whose fan is not a single disc (bow-ties)
  ngons               faces with more than 4 sides
  tri_faces           3-sided faces (every part is meant to be all quads)
  flipped             edges whose two faces wind the same way + closed shells facing inward
                      (negative signed volume)
  loose_verts         verts without edges;  loose_edges: edges without faces
  degenerate          faces below min_face_area + edges below min_edge_length
  tris                game triangles = sum(sides - 2); summed per part against tri_budget
  poles_6plus         verts with 6+ edges (information only)
A part is green when every count above (except tris and poles) is zero and tris <= budget.
A full run (all parts) also needs the truck's total triangles inside mesh_check.lod0_total.
Instances (the four wheels share one mesh) are counted once per object.
Damage states (objects with a "state" property other than intact: dented and broken panels,
glass shards) are checked like every mesh, but their triangles count against
mesh_check.tri_budget_damaged per state, never against tri_budget or LOD0. In damage parts
every attach point must carry one mesh per state it lists in its "states" property.
"""
import json
import os
import sys

import bmesh
import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
MC = C["mesh_check"]
PARTS = globals().get("PARTS") or MC["parts"]
DAMAGE_PARTS = C["damage"]["parts"] + ["glass"]


def want_states(part):
    """States every attach point of a part must carry: panels all three, glass intact + shards."""
    return ["intact", "broken"] if part == "glass" else C["damage"]["states"]


FAIL_KEYS = ("non_manifold_edges", "non_manifold_verts", "ngons", "tri_faces", "flipped",
             "loose_verts", "loose_edges", "degenerate")


def shells(bm):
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
        out.append(comp)
    return out


def signed_volume(faces):
    vol = 0.0
    for f in faces:
        vs = [v.co for v in f.verts]
        for i in range(1, len(vs) - 1):
            vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
    return vol


def check_object(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    sides = [len(f.verts) for f in bm.faces]
    comps = shells(bm)
    closed = [c for c in comps if all(e.is_manifold for f in c for e in f.edges)]
    inward = sum(1 for c in closed if signed_volume(c) <= 0)
    r = {
        "verts": len(bm.verts), "faces": len(bm.faces), "shells": len(comps),
        "non_manifold_edges": sum(1 for e in bm.edges if not e.is_manifold),
        "non_manifold_verts": sum(1 for v in bm.verts if v.link_edges and not v.is_manifold),
        "ngons": sum(1 for s in sides if s > 4),
        "tri_faces": sum(1 for s in sides if s == 3),
        "flipped": sum(1 for e in bm.edges if e.is_manifold and not e.is_contiguous) + inward,
        "loose_verts": sum(1 for v in bm.verts if not v.link_edges),
        "loose_edges": sum(1 for e in bm.edges if not e.link_faces),
        "degenerate": (sum(1 for f in bm.faces if f.calc_area() < MC["min_face_area"])
                       + sum(1 for e in bm.edges if e.calc_length() < MC["min_edge_length"])),
        "tris": sum(s - 2 for s in sides),
        "poles_6plus": sum(1 for v in bm.verts if len(v.link_edges) >= 6),
    }
    bm.free()
    return r


def main():
    report, all_green = {}, True
    for part in PARTS:
        coll = bpy.data.collections.get(part)
        if coll is None:
            report[part] = {"green": False, "error": "collection missing"}
            all_green = False
            continue
        meshes = sorted((ob for ob in coll.objects if ob.type == "MESH"), key=lambda o: o.name)
        objs = {ob.name: check_object(ob) for ob in meshes}
        state_of = {ob.name: ob.get("state", "intact") for ob in meshes}
        empties = [ob for ob in coll.objects if ob.type == "EMPTY" and ob.get("kind") in ("hinge", "bolt")]
        unattached = [ob.name for ob in meshes
                      if not (ob.parent and ob.parent.type == "EMPTY" and ob.parent.get("kind"))]
        tris = sum(o["tris"] for n, o in objs.items() if state_of[n] == "intact")
        budget = MC["tri_budget"][part]
        fails = {k: sum(o[k] for o in objs.values()) for k in FAIL_KEYS}
        green = all(v == 0 for v in fails.values()) and tris <= budget and objs and not unattached
        entry = {}
        # damage states: every attach point carries one mesh per listed state; each damaged
        # state (all instances together) stays inside its own budget
        if part in DAMAGE_PARTS:
            missing = []
            for emp in sorted(empties, key=lambda o: o.name):
                want = (emp.get("states") or "").split(",")
                have = {c.get("state", "intact") for c in emp.children if c.type == "MESH"}
                if want != list(want_states(part)) or not set(want) <= have:
                    missing.append(emp.name)
            state_tris = {s: sum(o["tris"] for n, o in objs.items() if state_of[n] == s)
                          for s in want_states(part) if s != "intact"}
            dbudget = MC["tri_budget_damaged"][part]
            entry = {"states_missing": missing, "state_tris": state_tris, "tri_budget_damaged": dbudget}
            green = green and not missing and all(t <= dbudget for t in state_tris.values())
        all_green &= bool(green)
        report[part] = {"green": bool(green), "objects": len(objs), "attach_points": len(empties),
                        "unattached_meshes": unattached, "tris": tris, "tri_budget": budget, **entry,
                        **fails, "poles_6plus": sum(o["poles_6plus"] for o in objs.values()),
                        "per_object": objs}
    out = {"all_green": all_green, "parts": report}
    if PARTS == MC["parts"]:  # full run: the whole truck must land in the LOD0 range
        total = sum(r.get("tris", 0) for r in report.values())
        lo, hi = MC["lod0_total"]
        out["lod0_tris"] = total
        out["lod0_range"] = [lo, hi]
        out["lod0_ok"] = lo <= total <= hi
        out["all_green"] = all_green and out["lod0_ok"]
    os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    name = "mesh_check.json" if PARTS == MC["parts"] else f"mesh_check_{'_'.join(PARTS)}.json"
    with open(os.path.join(ROOT, "out", name), "w") as f:
        json.dump(out, f, indent=2)
    return out


if __name__ == "__main__":
    REPORT = main()
