"""Shared LOD helpers (contract `lod`): which meshes the truck shows in each damage state,
triangle counts, level names. Builds nothing."""
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
L = C["lod"]
PARTS = C["mesh_check"]["parts"]
STATES = C["damage"]["states"]


def tris(me):
    return sum(p.loop_total - 2 for p in me.polygons)


def level_index(level):
    """lod1 -> 1."""
    return L["levels"].index(level) + 1


def lod_name(name, k):
    return f"{name}{L['suffix']}{k}"


def part_of(ob):
    """Part collection of a LOD0 mesh."""
    return next(c.name for c in ob.users_collection if c.name in PARTS)


def lod0_meshes():
    """Every mesh object of every part (all damage states, shards included), by name."""
    out = []
    for part in PARTS:
        coll = bpy.data.collections.get(part)
        if coll:
            out += [o for o in coll.objects if o.type == "MESH"]
    return sorted(out, key=lambda o: o.name)


def level_meshes(level):
    coll = bpy.data.collections.get(level)
    return sorted((o for o in coll.objects if o.type == "MESH"), key=lambda o: o.name) if coll else []


def shown_in_states(objs):
    """{state: [objects the truck shows in that state]}: the rule of apply_textures.show_state
    (a panel without the state, like glass without `dented`, shows its intact object)."""
    have = {}
    for o in objs:
        if o.get("state"):
            have.setdefault(o.get("panel", o.name), set()).add(o["state"])
    out = {}
    for s in STATES:
        out[s] = [o for o in objs if o.get("state") is None
                  or o["state"] == (s if s in have[o.get("panel", o.name)] else "intact")]
    return out


def state_totals(objs):
    """{state: triangles of the whole truck in that state} (instances count once per object)."""
    return {s: sum(tris(o.data) for o in os_) for s, os_ in shown_in_states(objs).items()}
