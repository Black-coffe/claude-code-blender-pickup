"""Fingerprint of everything the part scripts build, for live-vs-rebuild comparison.

signature() covers every object in the collections listed in contract assembly.parts:
type, collection, parent, world matrix, custom properties, and for meshes the vertex
count, face count, material names, a SHA-256 of all coordinates (6 decimals) and
face vertex indices, and a SHA-256 of the UV layout, seams and texture size. The rig
collection (contract motion.collection) and the LOD level collections (contract lod.levels) are
covered the same way, and every action by a SHA-256
of its slots, F-curves and keys. Objects outside those collections are listed separately.
"""
import hashlib
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()


def _r(v):
    return round(float(v), 6) + 0.0  # +0.0 folds -0.0 into 0.0


def mesh_hash(me):
    h = hashlib.sha256()
    for v in me.vertices:
        h.update(("%.6f,%.6f,%.6f;" % tuple(_r(c) for c in v.co)).encode())
    for p in me.polygons:
        h.update((",".join(map(str, p.vertices)) + ";").encode())
    return h.hexdigest()


def uv_hash(me):
    """UV layout and seams (6 decimals), plus the texture size the unwrap chose."""
    h = hashlib.sha256()
    for layer in me.uv_layers:
        h.update(layer.name.encode())
        for d in layer.data:
            h.update(("%.6f,%.6f;" % (_r(d.uv[0]), _r(d.uv[1]))).encode())
    h.update(",".join(str(i) for i, e in enumerate(me.edges) if e.use_seam).encode())
    h.update(str(me.get("uv_texture_px")).encode())
    return h.hexdigest()


def world_matrix(ob):
    """matrix_world from the parent chain: hidden objects (damage states, glass shards) are
    not evaluated, so their stored matrix_world can be stale."""
    if ob.parent is None:
        return ob.matrix_basis
    return world_matrix(ob.parent) @ ob.matrix_parent_inverse @ ob.matrix_basis


def action_hash(act):
    """Every slot, F-curve path and key (frame, value; 6 decimals) of an action."""
    h = hashlib.sha256()
    h.update(",".join(s.identifier for s in act.slots).encode())
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                h.update(bag.slot.identifier.encode())
                for fc in bag.fcurves:
                    h.update(f"{fc.data_path}[{fc.array_index}]".encode())
                    for kp in fc.keyframe_points:
                        h.update(("%.6f,%.6f;" % (_r(kp.co[0]), _r(kp.co[1]))).encode())
    return h.hexdigest()


def signature():
    bpy.context.view_layer.update()  # evaluate parent/child matrices before reading them
    parts = C["assembly"]["parts"] + [C["motion"]["collection"]] + C["lod"]["levels"]
    sig, extra = {}, []
    for ob in sorted(bpy.data.objects, key=lambda o: o.name):
        colls = sorted(c.name for c in ob.users_collection)
        if not any(c in parts for c in colls):
            extra.append(ob.name)
            continue
        entry = {
            "type": ob.type, "collections": colls, "parent": ob.parent.name if ob.parent else None,
            "matrix_world": [[_r(c) for c in row] for row in world_matrix(ob)],
            "props": {k: (list(v) if hasattr(v, "__len__") and not isinstance(v, str) else v)
                      for k, v in sorted(ob.items())},
            "hidden": ob.hide_viewport,
        }
        if ob.type == "MESH":
            me = ob.data
            entry.update(verts=len(me.vertices), faces=len(me.polygons),
                         materials=[m.name if m else None for m in me.materials], hash=mesh_hash(me),
                         uv_hash=uv_hash(me))
        sig[ob.name] = entry
    acts = {a.name: {"frames": [_r(a.frame_start), _r(a.frame_end)], "hash": action_hash(a)}
            for a in sorted(bpy.data.actions, key=lambda a: a.name)}
    return {"objects": sig, "actions": acts, "outside_part_collections": extra}
