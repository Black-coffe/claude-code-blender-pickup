"""What every baked texture tile was baked from, so a rebake can be limited to the tiles that changed.

MODE = "save"  writes contract detail_views.tile_state: per set and UDIM tile, the atlas slot and a
               fingerprint of every mesh in it (geometry, UVMap, source materials and their contract
               surfaces, damage sites, the
               world matrix and decal properties of the object the bake samples). Run it when the
               scene matches the baked textures (after a full bake, or before editing parts).
MODE = "diff"  compares the live scene with the saved state and returns JOBS for
               tools/bake_textures.py ([["set:tile", ...]]): a tile is dirty when a slot in it moved,
               appeared, disappeared or its mesh's fingerprint changed. EXTRA = ["set", ...] marks
               every tile of those sets dirty (a set whose procedural material changed).
Sets REPORT.
"""
import hashlib
import importlib
import json
import os
import sys

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import texsets as X  # noqa: E402

importlib.reload(X)
C, T = X.C, X.T
STATE_FILE = os.path.join(ROOT, C["detail_views"]["tile_state"])
MODE = globals().get("MODE", "diff")
EXTRA = globals().get("EXTRA") or []


def fingerprint(me, ob):
    h = hashlib.sha1()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    h.update(np.round(co, 6).tobytes())
    lv = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    h.update(lv.tobytes())
    uvl = me.uv_layers.get(C["uv"]["layer"])
    if uvl:
        uv = np.empty(len(uvl.data) * 2)
        uvl.data.foreach_get("uv", uv)
        h.update(np.round(uv, 6).tobytes())
    mi = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("material_index", mi)
    h.update(mi.tobytes())
    src = list(me["tx_src_materials"]) if "tx_src_materials" in me else [m.name for m in me.materials if m]
    h.update(json.dumps(src).encode())
    part = ob.users_collection[0].name  # the contract surface each material bakes with
    surf = {n: T["surfaces"][X.surface_for(part, n)] for n in src if n}
    h.update(json.dumps(surf, sort_keys=True, default=str).encode())
    h.update(str(me.get("damage_sites", "")).encode())
    h.update(np.round(np.array(X.world_matrix(ob)), 6).tobytes())
    deco = {k: (list(ob[k]) if hasattr(ob[k], "__len__") else ob[k]) for k in sorted(ob.keys()) if k.startswith("tx_decal")}
    h.update(json.dumps(deco, sort_keys=True, default=str).encode())
    return h.hexdigest()


def state():
    out = {}
    for s in T["set_names"]:
        lay = X.atlas(s)
        first = {}
        for o in X.set_objects(s):
            first.setdefault(o.data.name, o)
        tiles = {}
        for key, (ti, x, y, size) in lay["slots"].items():
            fp = "sheet" if key == X.SHEET else fingerprint(bpy.data.meshes[key], first[key])
            tiles.setdefault(str(ti), {})[key] = [x, y, size, fp]
        out[s] = tiles
    return out


def diff(old, new):
    jobs, why = [], {}
    for s in T["set_names"]:
        tiles = sorted(set(old.get(s, {})) | set(new.get(s, {})), key=int)
        for ti in tiles:
            a, b = old.get(s, {}).get(ti, {}), new.get(s, {}).get(ti, {})
            if ti not in new.get(s, {}):
                continue  # tile no longer used
            changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
            if changed or s in EXTRA:
                jobs.append(f"{s}:{ti}")
                why[f"{s}:{ti}"] = {"meshes_changed": len(changed), "slots": len(b),
                                    "examples": changed[:6], "material_changed": s in EXTRA}
    return jobs, why


if MODE == "save":
    st = state()
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(st, f)
    REPORT = {s: {"tiles": len(t), "meshes": sum(len(v) for v in t.values())} for s, t in st.items()}
else:
    with open(STATE_FILE) as f:
        old = json.load(f)
    new = state()
    jobs, why = diff(old, new)
    total = sum(len(t) for t in new.values())
    REPORT = {"JOBS": [jobs], "dirty": len(jobs), "tiles_total": total, "why": why}
