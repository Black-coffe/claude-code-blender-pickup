"""Shared helpers for the homework checks. Builds nothing."""
import hashlib
import json

import bmesh
from mathutils import Matrix


def world_matrix(ob):
    """matrix_world from the parent chain (hidden objects are not evaluated, so their stored
    matrix_world can be stale)."""
    if ob.parent is None:
        return ob.matrix_basis.copy()
    return world_matrix(ob.parent) @ ob.matrix_parent_inverse @ ob.matrix_basis


def bm_of(me, M=None):
    bm = bmesh.new()
    bm.from_mesh(me)
    if M is not None:
        bm.transform(M)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    return bm


def volume(me):
    """Signed volume of every closed shell together (outward normals = positive)."""
    bm = bm_of(me)
    v = bm.calc_volume(signed=True)
    bm.free()
    return v


def euler(me):
    return len(me.vertices) - len(me.edges) + len(me.polygons)


def fingerprint(objs):
    """sha256 over everything a build makes: names, parents, transforms, properties,
    visibility, geometry, UVs and materials (rounded, so float noise does not count)."""
    h = hashlib.sha256()
    for ob in sorted(objs, key=lambda o: o.name):
        r = lambda v, k=6: [round(x, k) + 0.0 for x in v]
        M = world_matrix(ob)
        props = {k: (v if isinstance(v, (int, float, str)) else str(v)) for k, v in ob.items()}
        head = [ob.name, ob.type, ob.parent.name if ob.parent else None, [r(row, 5) for row in M],
                json.dumps(props, sort_keys=True), ob.hide_render, ob.hide_viewport]
        h.update(json.dumps(head).encode())
        if ob.type == "MESH":
            me = ob.data
            h.update(json.dumps([r(v.co) for v in me.vertices]).encode())
            h.update(json.dumps([list(p.vertices) for p in me.polygons]).encode())
            h.update(json.dumps([p.material_index for p in me.polygons]).encode())
            for uv in me.uv_layers:
                h.update(json.dumps([r(d.uv, 5) for d in uv.data]).encode())
            h.update(json.dumps([m.name if m else None for m in me.materials]).encode())
    return h.hexdigest()


def identity(M):
    return all(abs(M[i][j] - Matrix.Identity(4)[i][j]) < 1e-9 for i in range(4) for j in range(4))
