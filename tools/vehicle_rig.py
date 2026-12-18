"""Vehicle rig and animation actions (contract `motion`, `steering`). Run from disk inside
Blender after the parts are built (tools/build_all.py runs it); rerun it after rebuilding a
single part. Sets REPORT.

Hierarchy: every attach-point empty is parented to the empty of what its `mounts_on` names
(motion.mount_alias maps body / frame / ground). truck_root (ground origin) carries the drive
motion; truck_sprung (pitch axis along X through motion.pitch_centre) carries the frame, body
and everything bolted to them; the axles (motion.unsprung), the steering kingpins and the wheel
hubs hang under truck_root. Children are parented without a parent inverse (local = true
local transform, as game engines expect); each rigged empty keeps its rest world matrix in
`rest_world`, so a rerun is idempotent and survives a part rebuild.

Actions (slotted, one per motion, every frame keyed, linear, frame 1 = start):
  <door>_open / <door>_close  hinge empty turns about its local Z to motion.hinge_limit_deg
  drive        root moves forward at drive_speed, every wheel spins by distance / tyre radius
  brake        from drive_speed at brake_decel to a stop, wheels follow the distance; the sprung
               body pitches nose-down (damped second-order response) and settles
  steer_left / steer_right  front kingpins turn (Ackermann, inner wheel to steering.lock_deg)
               while the root follows the bicycle-model curve
Rolling (all driving actions): each wheel's spin = travel of its own centre along its own heading
/ tyre radius (no sliding), integrated along the motion a game engine plays between the keys
(linear interpolation), so the playback itself does not slide.
"left" = towards the _L side (-X), the project's naming.

Rotations: rigged empties use rotation mode ZYX, so rotation_euler.z is the innermost rotation
= about the empty's own local Z (hinge axis, spin axis, kingpin axis).

MODE = "build" (hierarchy + actions, rest pose) | "rest" (unassign actions, rest pose)
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402
import _layout  # noqa: E402

C = _contract.load()
L = _layout.Layout(C)
M = C["motion"]
S = C["steering"]
FPS = bpy.context.scene.render.fps
MODE = globals().get("MODE", "build")


# ------------------------------------------------------------------ hierarchy
def _flat(m):
    return [float(c) for row in m for c in row]


def _mat(flat):
    return Matrix([flat[0:4], flat[4:8], flat[8:12], flat[12:16]])


def chain_world(ob):
    if ob.parent is None:
        return ob.matrix_basis.copy()
    return chain_world(ob.parent) @ ob.matrix_parent_inverse @ ob.matrix_basis


def rest_world(ob):
    if "rest_world" not in ob:
        ob["rest_world"] = _flat(chain_world(ob))
    return _mat(list(ob["rest_world"]))


def attach_empties():
    return sorted((o for o in bpy.data.objects if o.type == "EMPTY" and o.get("kind") and o.get("mounts_on")),
                  key=lambda o: o.name)


def rig_empties():
    coll = bpy.data.collections.get(M["collection"])
    if coll is None:
        coll = bpy.data.collections.new(M["collection"])
        bpy.context.scene.collection.children.link(coll)
    made = []
    for name, loc, parent in ((M["root"], (0, 0, 0), None), (M["sprung"], M["pitch_centre"], M["root"])):
        ob = bpy.data.objects.get(name)
        if ob is None:
            ob = bpy.data.objects.new(name, None)
            coll.objects.link(ob)
        ob.empty_display_type = "PLAIN_AXES"
        ob.empty_display_size = M["display_size"]
        ob.rotation_mode = "XYZ"
        ob["rest_world"] = _flat(Matrix.Translation(Vector(loc)))
        ob["rig"] = "root" if parent is None else "sprung"
        made.append((ob, bpy.data.objects[parent] if parent else None))
    return made


def mount_target(emp):
    if emp.name in M["unsprung"]:
        return bpy.data.objects[M["root"]]
    name = M["mount_alias"].get(emp["mounts_on"], emp["mounts_on"])
    ob = bpy.data.objects.get(name)
    if ob is None:
        raise KeyError(f"{emp.name}: mounts_on {emp['mounts_on']!r} not found")
    return ob if ob.type == "EMPTY" else ob.parent


def set_parent(ob, parent):
    """Parent without inverse; basis = true local rest transform."""
    rw = rest_world(ob)
    ob.parent = parent
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.matrix_basis = (rest_world(parent).inverted() @ rw) if parent else rw


def build_hierarchy():
    for ob in rigged_objects():
        if ob.animation_data:
            ob.animation_data.action = None
    pairs = rig_empties()
    for emp in attach_empties():
        rest_world(emp)  # record every rest pose before any parent changes
        pairs.append((emp, mount_target(emp)))
    for ob, parent in pairs:
        if ob.get("kind") == "hinge":
            ob.rotation_mode = "ZYX"
    # parents before children: depth in the target graph
    depth = {}

    def d(ob):
        if ob.name not in depth:
            p = dict(pairs).get(ob)
            depth[ob.name] = 0 if p is None else d(p) + 1
        return depth[ob.name]
    for ob, parent in sorted(pairs, key=lambda t: (d(t[0]), t[0].name)):
        set_parent(ob, parent)
    bpy.context.view_layer.update()
    return {ob.name: (parent.name if parent else None) for ob, parent in pairs}


def rigged_objects():
    return [o for o in bpy.data.objects if "rest_world" in o]


def rest_pose():
    """Unassign every action and put every rigged empty back on its rest transform."""
    for ob in rigged_objects():
        if ob.animation_data:
            ob.animation_data.action = None
    for ob in sorted(rigged_objects(), key=lambda o: o.name):
        ob.matrix_basis = ((rest_world(ob.parent).inverted() if ob.parent else Matrix.Identity(4))
                           @ rest_world(ob))
    bpy.context.view_layer.update()


# ------------------------------------------------------------------ actions
def make_action(name, tracks, n):
    """tracks: [(object, data_path, index, [value per frame])]; frames 1..n."""
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    act.use_frame_range = True
    act.frame_start, act.frame_end = 1, n
    for ob, path, idx, vals in tracks:
        ad = ob.animation_data or ob.animation_data_create()
        if ad.action is not act:
            ad.action = act
        fc = act.fcurve_ensure_for_datablock(ob, path, index=idx)
        fc.keyframe_points.add(len(vals))
        fc.keyframe_points.foreach_set("co", [c for f, v in enumerate(vals) for c in (f + 1.0, float(v))])
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.update()
    for ob in {t[0] for t in tracks}:
        ob.animation_data.action = None
    return act


def smooth(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def door_sign(hinge):
    """+1 or -1: the hinge rotation that moves the panel away from the truck (opens it)."""
    panel = next(c for c in hinge.children if c.type == "MESH" and c.get("state") == "intact")
    E = rest_world(hinge)
    local = [E.inverted() @ chain_world(panel) @ v.co for v in panel.data.vertices]  # rest pose
    cen = sum(local, Vector()) / len(local)

    def dist(a):
        return (E @ Matrix.Rotation(a, 4, "Z") @ cen).xy.length
    return 1 if dist(math.radians(10)) > dist(0.0) else -1


def door_actions():
    out = {}
    for hname in M["hinges"]:
        h = bpy.data.objects[hname]
        part = h.users_collection[0].name
        lim = math.radians(M["hinge_limit_deg"][part]) * door_sign(h)
        z0 = h.rotation_euler.z
        base = hname[: -len("_hinge")]
        for verb, n, f in (("open", M["open_frames"][part], lambda u: smooth(u)),
                           ("close", M["close_frames"][part], lambda u: 1 - smooth(u))):
            vals = [z0 + lim * f(k / n) for k in range(n + 1)]
            name = f"{base.replace('_panel', '')}_{verb}"
            make_action(name, [(h, "rotation_euler", 2, vals)], n + 1)
            out[name] = {"frames": n + 1, "moves": f"{hname} (the panel's states and what is mounted on it)",
                         "limit_deg": round(math.degrees(abs(lim)), 2)}
    return out


class Wheels:
    """Hub empties with their rest data in the root frame (root rest = world identity)."""

    def __init__(self):
        self.hubs = []
        for ob in sorted((o for o in bpy.data.objects if o.name.startswith("road_wheel_") and o.name.endswith("_hub")),
                         key=lambda o: o.name):
            c = rest_world(ob).translation.copy()
            front = ob.parent and ob.parent.name.startswith("kingpin_")
            self.hubs.append({"ob": ob, "c": c, "sg": 1 if c.x > 0 else -1, "front": front,
                              "king": ob.parent if front else None,
                              "kc": rest_world(ob.parent).translation.copy() if front else None,
                              "z0": ob.rotation_euler.z, "dist": 0.0, "vals": [], "steer": []})

    def centre(self, h, pos, yaw, delta):
        """Hub centre (world, xy) for root position pos (xy), root yaw and steer angle delta."""
        R = Matrix.Rotation(yaw, 3, "Z")
        if h["front"]:
            local = h["kc"] + Matrix.Rotation(delta, 3, "Z") @ (h["c"] - h["kc"])
        else:
            local = h["c"]
        return (Vector((pos.x, pos.y, 0)) + R @ local).xy

    def roll(self, pos0, yaw0, d0, pos1, yaw1, d1):
        """Advance every wheel's rolled distance from one root/steer state to the next."""
        for h in self.hubs:
            da, db = (d0[h["sg"]], d1[h["sg"]]) if h["front"] else (0.0, 0.0)
            ca, cb = self.centre(h, pos0, yaw0, da), self.centre(h, pos1, yaw1, db)
            hd = 0.5 * (yaw0 + da + yaw1 + db)
            fwd = Vector((math.sin(hd), -math.cos(hd)))
            h["dist"] += (cb - ca).dot(fwd)

    def key(self, d):
        for h in self.hubs:
            h["vals"].append(h["z0"] + h["sg"] * h["dist"] / L.R)
            if h["front"]:
                h["steer"].append(h["king"].rotation_euler.z + d[h["sg"]])

    def roll_poses(self, poses):
        """Key every wheel for per-frame poses [(root xy, yaw, {sg: steer})]. The rolled distance
        is integrated along the motion a game engine plays: linear interpolation between keys."""
        sub = int(M["substeps"])
        lerp = lambda a, b, u: a + (b - a) * u
        for k, (pos, yaw, d) in enumerate(poses):
            if k:
                p0, y0, d0 = poses[k - 1]
                for i in range(sub):
                    ua, ub = i / sub, (i + 1) / sub
                    self.roll(p0.lerp(pos, ua), lerp(y0, yaw, ua), {s: lerp(d0[s], d[s], ua) for s in d},
                              p0.lerp(pos, ub), lerp(y0, yaw, ub), {s: lerp(d0[s], d[s], ub) for s in d})
            self.key(d)

    def tracks(self):
        t = [(h["ob"], "rotation_euler", 2, h["vals"]) for h in self.hubs]
        t += [(h["king"], "rotation_euler", 2, h["steer"]) for h in self.hubs if h["front"] and h["steer"]]
        return t


def drive_action():
    root = bpy.data.objects[M["root"]]
    v, n = M["drive_speed"], M["drive_frames"]
    W = Wheels()
    zero = {-1: 0.0, 1: 0.0}
    ys = [-v * k / FPS for k in range(n + 1)]
    W.roll_poses([(Vector((0.0, y)), 0.0, zero) for y in ys])
    make_action("drive", [(root, "location", 1, ys)] + W.tracks(), n + 1)
    return {"frames": n + 1, "moves": "truck_root (forward -Y), 4 wheel hubs (spin)",
            "distance_m": round(v * n / FPS, 3), "speed_mps": v}


def brake_action():
    root, sprung = bpy.data.objects[M["root"]], bpy.data.objects[M["sprung"]]
    v0, a = M["drive_speed"], M["brake_decel"]
    t_stop = v0 / a
    n = math.ceil(t_stop * FPS) + M["brake_settle_frames"]
    w = 2 * math.pi * M["pitch_freq"]
    z, k_p = M["pitch_damping"], math.radians(M["pitch_per_decel_deg"])
    sub = int(M["substeps"])
    dt = 1.0 / FPS / sub
    W = Wheels()
    zero = {-1: 0.0, 1: 0.0}
    s, th, om, t = 0.0, 0.0, 0.0, 0.0
    ys, pitch, peak = [], [], 0.0
    p0 = sprung.rotation_euler.x
    for k in range(n + 1):
        if k:
            for _ in range(sub):
                s = v0 * min(t + dt, t_stop) - 0.5 * a * min(t + dt, t_stop) ** 2
                target = k_p * a if t + dt / 2 < t_stop else 0.0
                # semi-implicit Euler on th'' = -w^2 (th - target) - 2 z w th'
                om += (-w * w * (th - target) - 2 * z * w * om) * dt
                th += om * dt
                t += dt
        ys.append(-s)
        pitch.append(p0 + th)
        peak = max(peak, abs(th))
    W.roll_poses([(Vector((0.0, y)), 0.0, zero) for y in ys])
    make_action("brake", [(root, "location", 1, ys), (sprung, "rotation_euler", 0, pitch)] + W.tracks(), n + 1)
    return {"frames": n + 1, "moves": "truck_root (forward, stops), truck_sprung (pitch), 4 wheel hubs (spin)",
            "stop_distance_m": round(s, 3), "stop_frame": 1 + math.ceil(t_stop * FPS),
            "peak_pitch_deg": round(math.degrees(peak), 3), "end_pitch_deg": round(math.degrees(th), 4)}


def steer_angles(kappa, side):
    """Front wheel steer angles {sg: delta} for path curvature kappa (>= 0) turning to `side`
    (-1 = towards -X, +1 = towards +X); Ackermann about the rear-axle line."""
    wb, kx = C["dimensions"]["wheelbase"], S["kingpin_x"]
    return {sg: side * math.atan(wb * kappa / (1 - side * sg * kx * kappa)) for sg in (-1, 1)}


def steer_action(side):
    root = bpy.data.objects[M["root"]]
    wb, kx = C["dimensions"]["wheelbase"], S["kingpin_x"]
    lock = math.radians(S["lock_deg"])
    k_max = 1.0 / (wb / math.tan(lock) + kx)  # inner wheel exactly at lock
    up, hold, down = M["steer_frames"]
    n = up + hold + down
    v, sub = M["steer_speed"], int(M["substeps"])
    dt = 1.0 / FPS / sub

    def kappa(fr):  # fr: frame offset from the start (float)
        if fr <= up:
            return k_max * smooth(fr / up)
        if fr <= up + hold:
            return k_max
        return k_max * (1 - smooth((fr - up - hold) / down))
    W = Wheels()
    p = Vector((0.0, wb / 2))       # rear-axle centre
    yaw = 0.0
    off = Vector((0.0, -wb / 2))     # root (mid-wheelbase) from the rear-axle centre, vehicle frame

    def root_pos(p, yaw):
        return p + Matrix.Rotation(yaw, 2) @ off
    poses, max_delta = [], 0.0
    fr = 0.0
    for k in range(n + 1):
        if k:  # exact bicycle-model path of the rear-axle centre
            for _ in range(sub):
                km = 0.5 * (kappa(fr) + kappa(fr + 1.0 / sub))
                y1 = yaw + side * v * km * dt
                hd = 0.5 * (yaw + y1)
                p = p + v * dt * Vector((math.sin(hd), -math.cos(hd)))
                yaw = y1
                fr += 1.0 / sub
        d = steer_angles(kappa(k), side)
        max_delta = max(max_delta, *(abs(x) for x in d.values()))
        poses.append((root_pos(p, yaw), yaw, d))
    W.roll_poses(poses)
    xs, ys, yaws = [q[0].x for q in poses], [q[0].y for q in poses], [q[1] for q in poses]
    name = "steer_left" if side < 0 else "steer_right"
    make_action(name, [(root, "location", 0, xs), (root, "location", 1, ys), (root, "rotation_euler", 2, yaws)]
                + W.tracks(), n + 1)
    d_lock = steer_angles(k_max, side)
    return {"frames": n + 1, "moves": "truck_root (curve + yaw), kingpin_FL/FR (steer), 4 wheel hubs (spin)",
            "lock_inner_deg": round(math.degrees(max(abs(x) for x in d_lock.values())), 3),
            "lock_outer_deg": round(math.degrees(min(abs(x) for x in d_lock.values())), 3),
            "turn_radius_rear_axle_m": round(1 / k_max, 3), "heading_change_deg": round(math.degrees(yaw), 2),
            "max_steer_deg": round(math.degrees(max_delta), 3)}


def build():
    parents = build_hierarchy()
    rest_pose()
    acts = door_actions()
    acts["drive"] = drive_action()
    acts["brake"] = brake_action()
    acts["steer_left"] = steer_action(-1)
    acts["steer_right"] = steer_action(1)
    rest_pose()
    return {"parents": len(parents), "actions": acts}


if __name__ == "__main__":
    REPORT = build() if MODE == "build" else (rest_pose() or {"rest": True})
