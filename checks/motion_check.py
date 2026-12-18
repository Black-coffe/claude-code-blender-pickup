"""Swept-clearance and rolling proof of every action built by tools/vehicle_rig.py
(contract motion_check). Run from disk inside Blender. Sets REPORT, writes out/motion_check.json,
leaves the rest pose.

Every frame of every action is evaluated (action assigned, frame_set) and posed geometry is
compared in the rest frame of the sprung body (body-fixed parts never move there):
  doors   <door>_open / _close: the moving set (every damage state of the panel, the armour
          plate and glass pane bolted to it; not the pre-broken shards, which are swapped in
          whole) against every other mesh of the truck (all damage states): no triangle overlap,
          clearance >= door_clearance_min.
  wheels  steer_left / steer_right / brake: each tyre (tyre material faces) against the body
          shell (wheel tubs, all states) >= body.tub_clearance, and against every other mesh
          >= wheel_clearance_min; no overlap. The hidden hub parts (rim, disc, brake disc) are
          measured against the axles too (reported, not gated: they sit inside the wheel).
  rolling drive / brake / steer_*: per frame and wheel, |spin change x tyre radius - travel of
          the hub centre along the wheel's heading| <= roll_tolerance, from Blender's evaluated
          transforms (not the rig's own integration).
Clearance = smallest vertex-to-surface distance, both ways (distances above a search radius
are reported as that radius).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
M, K = C["motion"], C["motion_check"]
SEARCH = 0.1  # reporting cap of the nearest-surface search (m)
R_TYRE = C["dimensions"]["wheel_diameter"] / 2
ACTIONS = globals().get("ACTIONS")  # None = all


def chain(ob):
    if ob.parent is None:
        return ob.matrix_basis.copy()
    return chain(ob.parent) @ ob.matrix_parent_inverse @ ob.matrix_basis


def part_meshes():
    parts = set(C["assembly"]["parts"]) - {"blockout"}
    return [o for o in bpy.data.objects if o.type == "MESH" and "shard" not in o.name
            and any(c.name in parts for c in o.users_collection)]


def under(ob, anc):
    p = ob.parent
    while p is not None:
        if p == anc:
            return True
        p = p.parent
    return False


class Geo:
    """Merged triangles of several objects in one frame, with face -> object lookup."""

    def __init__(self, items):
        self.verts, self.polys, self.owner, self.vowner = [], [], [], []
        for name, mat, me, faces in items:
            base = len(self.verts)
            used = sorted({i for f in faces for i in me.polygons[f].vertices})
            remap = {i: base + k for k, i in enumerate(used)}
            self.verts += [mat @ me.vertices[i].co for i in used]
            self.vowner += [name] * len(used)
            for f in faces:
                self.polys.append([remap[i] for i in me.polygons[f].vertices])
                self.owner.append(name)
        self.tree = BVHTree.FromPolygons(self.verts, self.polys) if self.polys else None

    def bbox(self, pad):
        lo = Vector((min(v[i] for v in self.verts) - pad for i in range(3)))
        hi = Vector((max(v[i] for v in self.verts) + pad for i in range(3)))
        return lo, hi


def compare(mov, stat):
    """(overlap pairs as 'moving>static' names, min distance, static owner at min)."""
    hits = sorted({f"{mov.owner[a]}>{stat.owner[b]}" for a, b in mov.tree.overlap(stat.tree)})
    best, who = SEARCH, None
    for v in mov.verts:
        r = stat.tree.find_nearest(v, best)
        if r[0] is not None and r[3] < best:
            best, who = r[3], stat.owner[r[2]]
    lo, hi = mov.bbox(best)
    for v, name in zip(stat.verts, stat.vowner):
        if all(lo[i] <= v[i] <= hi[i] for i in range(3)):
            r = mov.tree.find_nearest(v, best)
            if r[0] is not None and r[3] < best:
                best, who = r[3], name
    return hits, best, who


def all_faces(ob):
    return range(len(ob.data.polygons))


def play(act):
    """Assign `act` to every object it has a slot for; return those objects."""
    obs = []
    for slot in act.slots:
        ob = bpy.data.objects.get(slot.name_display)
        if ob is None:
            continue
        ad = ob.animation_data or ob.animation_data_create()
        ad.action = act
        ad.action_slot = slot
        obs.append(ob)
    return obs


def frames(act):
    return range(int(act.frame_start), int(act.frame_end) + 1)


def rest():
    p = os.path.join(ROOT, "tools", "vehicle_rig.py")
    g = {"__name__": "__main__", "__file__": p, "MODE": "rest"}
    exec(compile(open(p, encoding="utf-8").read(), p, "exec"), g)


def body_frame():
    """Matrix taking a posed world point into the sprung body's rest frame."""
    sp = bpy.data.objects[M["sprung"]]
    rw = Matrix([list(sp["rest_world"])[i:i + 4] for i in (0, 4, 8, 12)])
    return rw @ chain(sp).inverted()


# ------------------------------------------------------------------ doors
def door_check(act_name, hinge):
    act = bpy.data.actions[act_name]
    meshes = part_meshes()
    moving = [o for o in meshes if under(o, hinge)]
    mset = {o.name for o in moving}
    stat = Geo([(o.name, chain(o), o.data, all_faces(o)) for o in meshes if o.name not in mset
                and (chain(o).translation - chain(hinge).translation).length < 3.0])
    play(act)
    sc = bpy.context.scene
    rows, worst, overl = [], SEARCH, []
    for f in frames(act):
        sc.frame_set(f)
        B = body_frame()
        mov = Geo([(o.name, B @ chain(o), o.data, all_faces(o)) for o in moving])
        hits, d, who = compare(mov, stat)
        ang = math.degrees(hinge.rotation_euler.z)
        rows.append((f, round(ang, 2), round(d * 1000, 2), who, len(hits)))
        if hits:
            overl.append((f, hits[:4]))
        worst = min(worst, d)
    rest()
    lim = K["door_clearance_min"]
    return {"frames": len(rows), "min_clearance_mm": round(worst * 1000, 2),
            "closest": min(rows, key=lambda r: r[2])[3], "at_frame": min(rows, key=lambda r: r[2])[0],
            "overlap_frames": overl[:5], "green": not overl and worst >= lim,
            "angle_range_deg": [rows[0][1], rows[-1][1]]}


# ------------------------------------------------------------------ wheels
def wheel_parts():
    hubs = sorted((o for o in bpy.data.objects if o.name.startswith("road_wheel_") and o.name.endswith("_hub")),
                  key=lambda o: o.name)
    out = []
    for h in hubs:
        w = next(c for c in h.children if c.type == "MESH")
        tyre = [p.index for p in w.data.polygons if p.material_index == 0]
        steel = [p.index for p in w.data.polygons if p.material_index != 0]
        out.append((h, w, tyre, steel))
    return out


def wheel_check(act_name):
    act = bpy.data.actions[act_name]
    root = bpy.data.objects[M["root"]]
    meshes = part_meshes()
    wheels = wheel_parts()
    wnames = {w.name for _, w, _, _ in wheels}
    unsprung = [o for o in meshes if under(o, root) and not under(o, bpy.data.objects[M["sprung"]])
                and o.name not in wnames]
    sprung = [o for o in meshes if o.name not in wnames and o not in unsprung]
    near = lambda o: any((chain(o).translation - chain(h).translation).length < 3.5 for h, _, _, _ in wheels)
    tub = Geo([(o.name, chain(o), o.data, all_faces(o)) for o in sprung if o.name.startswith("body_shell")])
    other = Geo([(o.name, chain(o), o.data, all_faces(o)) for o in sprung
                 if not o.name.startswith("body_shell") and near(o)])
    axles = Geo([(o.name, chain(o), o.data, all_faces(o)) for o in unsprung])
    play(act)
    sc = bpy.context.scene
    res = {w.name: {"tub_mm": SEARCH * 1000, "other_mm": SEARCH * 1000, "other_closest": None, "overlaps": [],
                    "hub_to_axle_mm": SEARCH * 1000, "hub_axle_overlap_frames": 0, "tub_at_lock_mm": None}
           for _, w, _, _ in wheels}
    lock_frames = set()
    if act_name.startswith("steer"):
        up, hold, _ = M["steer_frames"]
        lock_frames = set(range(1 + up, 2 + up + hold))
    for f in frames(act):
        sc.frame_set(f)
        B = body_frame()
        Rinv = chain(root).inverted()
        for h, w, tyre, steel in wheels:
            r = res[w.name]
            ty = Geo([(w.name, B @ chain(w), w.data, tyre)])
            hits, d_tub, _ = compare(ty, tub)
            hits2, d_oth, who = compare(ty, other)
            r["tub_mm"] = min(r["tub_mm"], round(d_tub * 1000, 2))
            if f in lock_frames:
                r["tub_at_lock_mm"] = round(min(r["tub_at_lock_mm"] or 1e9, d_tub * 1000), 2)
            if d_oth * 1000 < r["other_mm"]:
                r["other_mm"], r["other_closest"] = round(d_oth * 1000, 2), who
            if hits or hits2:
                r["overlaps"].append((f, (hits + hits2)[:3]))
            hub = Geo([(w.name, Rinv @ chain(w), w.data, steel)])
            hh, d_ax, _ = compare(hub, axles)
            r["hub_to_axle_mm"] = min(r["hub_to_axle_mm"], round(d_ax * 1000, 2))
            r["hub_axle_overlap_frames"] += bool(hh)
    rest()
    oth_min = K["wheel_clearance_min"]
    tub_min = C["body"]["tub_clearance"] if act_name.startswith("steer") else oth_min
    for r in res.values():
        r["overlaps"] = r["overlaps"][:3]
        r["green"] = (not r["overlaps"] and r["tub_mm"] >= tub_min * 1000 - 1e-6
                      and r["other_mm"] >= oth_min * 1000)
    return {"wheels": res, "tub_gate_mm": round(tub_min * 1000, 2), "other_gate_mm": round(oth_min * 1000, 2),
            "green": all(r["green"] for r in res.values())}


# ------------------------------------------------------------------ rolling
def roll_check(act_name):
    act = bpy.data.actions[act_name]
    wheels = wheel_parts()
    play(act)
    sc = bpy.context.scene
    n_sub = int(K["roll_subframes"])
    prev, err, travel = {}, 0.0, {}
    seg = {}  # travel since the last whole frame, per hub
    fr = list(frames(act))
    for f in fr:
        for k in range(n_sub if f != fr[-1] else 1):
            sc.frame_set(f, subframe=k / n_sub)
            for h, w, _, _ in wheels:
                Mw = chain(h)
                c = Mw.translation.copy()
                axis = Mw.to_3x3() @ Vector((0, 0, 1))
                fwd = axis.cross(Vector((0, 0, 1))) if axis.x > 0 else Vector((0, 0, 1)).cross(axis)
                fwd = Vector((fwd.x, fwd.y, 0)).normalized()
                if h.name in prev:
                    c0, f0 = prev[h.name]
                    seg[h.name] = seg.get(h.name, 0.0) + (c - c0).dot((f0 + fwd).normalized())
                prev[h.name] = (c, fwd)
                if k == 0:  # whole frame: compare the spin change with the summed travel
                    spin = h.rotation_euler.z * (1 if axis.x > 0 else -1)
                    key = h.name + "#spin"
                    if key in prev:
                        d = seg.get(h.name, 0.0)
                        err = max(err, abs((spin - prev[key]) * R_TYRE - d))
                        travel[h.name] = travel.get(h.name, 0.0) + d
                    prev[key] = spin
                    seg[h.name] = 0.0
    rest()
    return {"max_slip_m_per_frame": float("%.3g" % err), "green": err <= K["roll_tolerance"],
            "travel_m": {k[len("road_wheel_"):-len("_hub")]: round(v, 4) for k, v in sorted(travel.items())}}


def main():
    rest()
    acts = {a.name for a in bpy.data.actions}
    want = lambda n: n in acts and (ACTIONS is None or n in ACTIONS)
    rep = {"doors": {}, "wheels": {}, "rolling": {}}
    for hname in M["hinges"]:
        base = hname[: -len("_hinge")].replace("_panel", "")
        for verb in ("open", "close"):
            n = f"{base}_{verb}"
            if want(n):
                rep["doors"][n] = door_check(n, bpy.data.objects[hname])
    for n in ("steer_left", "steer_right", "brake"):
        if want(n):
            rep["wheels"][n] = wheel_check(n)
    for n in ("drive", "brake", "steer_left", "steer_right"):
        if want(n):
            rep["rolling"][n] = roll_check(n)
    rep["green"] = all(v["green"] for g in ("doors", "wheels", "rolling") for v in rep[g].values())
    with open(os.path.join(ROOT, "out", "motion_check.json"), "w") as fh:
        json.dump(rep, fh, indent=1)
    return rep


if __name__ == "__main__":
    REPORT = main()
