"""Mesh checks on every state of the object (same rules as the truck's checks/mesh_check.py).

Per mesh:
  non_manifold_edges  edges without exactly two faces (open boundaries, fins)
  non_manifold_verts  verts whose fan is not a single disc (bow-ties)
  ngons, tri_faces    faces with more than 4 / exactly 3 sides (every mesh is all quads)
  flipped             edges whose two faces wind the same way + closed shells facing inward
  loose_verts, loose_edges
  degenerate          faces below checks.min_face_area + edges below checks.min_edge_length
  tris                game triangles; intact <= objects.<name>.tri_budget, each damaged state
                      <= objects.<name>.tri_budget_damaged
"""
import bmesh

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


def check_mesh(me, K):
    bm = bmesh.new()
    bm.from_mesh(me)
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
        "degenerate": (sum(1 for f in bm.faces if f.calc_area() < K["min_face_area"])
                       + sum(1 for e in bm.edges if e.calc_length() < K["min_edge_length"])),
        "tris": sum(s - 2 for s in sides),
    }
    bm.free()
    return r


def run(objs, C):
    """objs: {state: object}"""
    K, O = C["checks"], C["object"]
    per, green = {}, True
    for state, ob in objs.items():
        r = check_mesh(ob.data, K)
        r["tri_budget"] = O["tri_budget"] if state == "intact" else O["tri_budget_damaged"]
        r["green"] = (bool(r["faces"]) and all(r[k] == 0 for k in FAIL_KEYS) and r["tris"] <= r["tri_budget"])
        green &= r["green"]
        per[state] = r
    return {"green": green, "states": per}
