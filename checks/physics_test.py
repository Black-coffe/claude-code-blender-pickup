"""Rigid-body destruction test. Run from disk inside Blender after a full build; sets REPORT
and writes out/physics_test.json. All numbers: contract.yaml, section physics_test.

The test builds its own scene (physics_test.scene), so the truck's scene is never touched:
  - every visible part mesh is copied in (linked mesh data, world transform baked) as a
    PASSIVE mesh collider; panels in broken_panels use their broken-state mesh instead
  - every window a projectile is aimed at is swapped for its shards: ACTIVE convex hulls,
    mass from their volume and the glass density
  - projectiles (spheres) fly at each target window's impact point; one heavy ram flies at
    heavy_target. Blender has no initial velocity for rigid bodies, so each is driven
    (kinematic) along its flight line for launch_frames and then released as an ACTIVE body
    launch_distance before its target, moving at its speed
  - a PASSIVE ground box with its top at z = 0
After `frames` frames, every dynamic body must pass:
  floor    its lowest vertex never goes below -floor_tolerance (nothing falls through the floor)
  travel   it never gets further than max_travel from where it was set free
  finite   no NaN or inf in any transform, any frame
and in every hit window at least shard_fall_share of the shards must drop by shard_min_drop.
Set KEEP = True before exec to leave the test scene for inspection (the default removes it).
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
P = C["physics_test"]
KEEP = globals().get("KEEP", False)


def world_matrix(ob):
    """matrix_world from the parent chain (hidden states are not evaluated, so their stored
    matrix_world can be stale)."""
    if ob.parent is None:
        return ob.matrix_basis.copy()
    return world_matrix(ob.parent) @ ob.matrix_parent_inverse @ ob.matrix_basis


def source_objects():
    """Mesh objects of every built part, by name."""
    out = {}
    for part in C["assembly"]["parts"]:
        if part == "blockout":
            continue
        coll = bpy.data.collections.get(part)
        if coll is None:
            raise RuntimeError(f"part {part!r} is not built: run tools/build_all.py first")
        for ob in coll.objects:
            if ob.type == "MESH":
                out[ob.name] = ob
    return out


def prim_mesh(name, kind, size):
    bm = bmesh.new()
    if kind == "sphere":
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=size)
    else:
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def mesh_volume(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    v = abs(bm.calc_volume(signed=False))
    bm.free()
    return v


def build_scene():
    src = source_objects()
    old = bpy.data.scenes.get(P["scene"])
    if old:  # a scene kept by an earlier run (KEEP): remove it with everything it made
        cleanup(old, keep=False)
    sc = bpy.data.scenes.new(P["scene"])
    sc.render.fps = P["fps"]
    sc.frame_start, sc.frame_end = 1, P["frames"]
    sc.gravity = (0, 0, P["gravity"])
    coll = sc.collection

    hit_windows = list(P["projectile_targets"])
    broken = set(P["broken_panels"])
    passive, shards, driven = [], {}, []

    def copy(ob, name=None):
        c = bpy.data.objects.new(name or f"pt_{ob.name}", ob.data)
        c.matrix_world = world_matrix(ob)
        coll.objects.link(c)
        return c

    for name, ob in sorted(src.items()):
        state = ob.get("state", "intact")
        panel = ob.get("panel", name)
        if name in hit_windows:
            continue                                   # replaced by its shards
        if panel in hit_windows and state == "broken":
            shards.setdefault(panel, []).append(copy(ob))
            continue
        if state == "intact" and name in broken:
            continue                                   # replaced by its broken state
        if state == "broken" and panel in broken or state == "intact":
            passive.append(copy(ob))

    ground = bpy.data.objects.new("pt_ground", prim_mesh("pt_ground", "box",
                                  (P["ground_size"], P["ground_size"], P["ground_thickness"])))
    ground.location = (0, 0, -P["ground_thickness"] / 2)
    coll.objects.link(ground)

    # projectiles and the ram: start, release point, flight direction
    fps, nl = P["fps"], P["launch_frames"]
    for k, target in enumerate(P["projectile_targets"]):
        emp = src[target].parent
        aim = Vector(emp["impact"])
        d = Vector((P["projectile_dirs_x"][k], P["projectile_dirs_y"][k], P["projectile_dirs_z"][k])).normalized()
        ob = bpy.data.objects.new(f"pt_projectile_{k}", prim_mesh(f"pt_projectile_{k}", "sphere", P["projectile_radius"]))
        coll.objects.link(ob)
        driven.append((ob, aim, d, P["projectile_speed"], P["projectile_mass"], "SPHERE"))
    tgt = src[f"{P['heavy_target']}_broken"]
    M = world_matrix(tgt)
    pts = [M @ v.co for v in tgt.data.vertices]
    aim = sum(pts, Vector()) / len(pts)
    d = Vector(P["heavy_dir"]).normalized()
    ram = bpy.data.objects.new("pt_heavy_ram", prim_mesh("pt_heavy_ram", "box", P["heavy_size"]))
    coll.objects.link(ram)
    half = 0.5 * abs(Vector(P["heavy_size"]).dot(Vector([abs(c) for c in d])))
    driven.append((ram, aim - d * half, d, P["heavy_speed"], P["heavy_mass"], "BOX"))
    return sc, src, passive, ground, shards, driven


def add_bodies(sc, objs, kind):
    vl = sc.view_layers[0]
    for ob in vl.objects:
        ob.select_set(False)
    for ob in objs:
        ob.select_set(True, view_layer=vl)
    vl.objects.active = objs[0]
    with bpy.context.temp_override(scene=sc, view_layer=vl, active_object=objs[0], object=objs[0],
                                   selected_objects=objs, selected_editable_objects=objs):
        bpy.ops.rigidbody.objects_add(type=kind)
    for ob in objs:
        ob.select_set(False, view_layer=vl)


def setup_physics(sc, passive, ground, shards, driven):
    with bpy.context.temp_override(scene=sc):
        bpy.ops.rigidbody.world_add()
    w = sc.rigidbody_world
    w.substeps_per_frame = P["substeps"]
    w.solver_iterations = P["solver_iterations"]
    w.point_cache.frame_start, w.point_cache.frame_end = 1, P["frames"]
    shard_list = [s for v in shards.values() for s in v]
    add_bodies(sc, passive + [ground], "PASSIVE")
    add_bodies(sc, shard_list + [d[0] for d in driven], "ACTIVE")
    lin, ang = P["damping"]
    for ob in passive + [ground]:
        rb = ob.rigid_body
        rb.collision_shape = "BOX" if ob is ground else "MESH"
        rb.friction, rb.restitution = P["friction"], P["restitution"]
        rb.use_margin, rb.collision_margin = True, P["margin_static"]
    for ob in shard_list:
        rb = ob.rigid_body
        rb.collision_shape = "CONVEX_HULL"
        rb.mass = mesh_volume(ob.data) * P["shard_density"]
        rb.friction, rb.restitution = P["friction"], P["restitution"]
        rb.use_margin, rb.collision_margin = True, P["margin_dynamic"]
        rb.linear_damping, rb.angular_damping = lin, ang
    fps, nl = P["fps"], P["launch_frames"]
    release = {}
    for ob, aim, d, speed, mass, shape in driven:
        rb = ob.rigid_body
        rb.collision_shape = shape
        rb.mass = mass
        rb.friction, rb.restitution = P["friction"], P["restitution"]
        rb.use_margin, rb.collision_margin = True, P["margin_dynamic"]
        rb.linear_damping, rb.angular_damping = lin, ang
        step = d * (speed / fps)
        free_at = aim - d * P["launch_distance"]         # released here, at frame nl + 1
        for f in range(1, nl + 2):
            ob.location = free_at - step * (nl + 1 - f)
            ob.keyframe_insert("location", frame=f)
            rb.kinematic = True
            ob.keyframe_insert("rigid_body.kinematic", frame=f)
        rb.kinematic = False
        ob.keyframe_insert("rigid_body.kinematic", frame=nl + 2)
        release[ob.name] = nl + 1
    return shard_list, release


def lowest_z(ob, M):
    return min((M @ v.co).z for v in ob.data.vertices)


def simulate(sc, shard_list, driven, release):
    dyn = shard_list + [d[0] for d in driven]
    win = bpy.context.window
    old_scene = win.scene
    win.scene = sc
    track = {ob.name: {"start": None, "start_z": None, "min_z": 1e9, "max_travel": 0.0, "finite": True,
                       "end": None} for ob in dyn}
    speeds = {}
    try:
        for f in range(1, P["frames"] + 1):
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            for ob in dyn:
                M = ob.evaluated_get(dg).matrix_world.copy()
                t = track[ob.name]
                if not all(math.isfinite(x) for row in M for x in row):
                    t["finite"] = False
                    continue
                pos = M.translation.copy()
                free = release.get(ob.name, 1)
                if f == free:
                    t["start"], t["start_z"] = pos, pos.z
                if f == free + 1 and ob.name in release:
                    speeds[ob.name] = round((pos - t["start"]).length * P["fps"], 2)
                t["min_z"] = min(t["min_z"], lowest_z(ob, M))
                if t["start"] is not None:
                    t["max_travel"] = max(t["max_travel"], (pos - t["start"]).length)
                t["end"] = pos
    finally:
        win.scene = old_scene
    return track, speeds


def evaluate(track, shards, speeds):
    fails, bodies = [], {}
    for name, t in sorted(track.items()):
        ok_floor = t["min_z"] >= -P["floor_tolerance"]
        ok_travel = t["max_travel"] <= P["max_travel"]
        ok = ok_floor and ok_travel and t["finite"]
        bodies[name] = {"min_z": round(t["min_z"], 4), "max_travel": round(t["max_travel"], 3),
                        "finite": t["finite"], "ok": ok}
        if not ok:
            fails.append({"body": name, **bodies[name],
                          "why": [w for w, bad in (("floor", not ok_floor), ("travel", not ok_travel),
                                                   ("nan", not t["finite"])) if bad]})
    windows = {}
    for win, obs in sorted(shards.items()):
        drops = [track[o.name]["start_z"] - track[o.name]["end"].z for o in obs if track[o.name]["finite"]]
        fell = sum(1 for d in drops if d >= P["shard_min_drop"])
        share = fell / len(obs)
        windows[win] = {"shards": len(obs), "fell": fell, "share": round(share, 3),
                        "ok": share >= P["shard_fall_share"]}
        if not windows[win]["ok"]:
            fails.append({"window": win, **windows[win], "why": ["shards_did_not_fall"]})
    summary = {
        "dynamic_bodies": len(track),
        "floor_ok": all(b["min_z"] >= -P["floor_tolerance"] for b in bodies.values()),
        "travel_ok": all(b["max_travel"] <= P["max_travel"] for b in bodies.values()),
        "finite_ok": all(b["finite"] for b in bodies.values()),
        "shards_fall_ok": all(w["ok"] for w in windows.values()),
        "lowest_z": round(min(b["min_z"] for b in bodies.values()), 4),
        "max_travel": round(max(b["max_travel"] for b in bodies.values()), 3),
        "release_speeds": speeds,
    }
    return {"green": not fails, "summary": summary, "windows": windows, "failures": fails,
            "bodies": bodies}


def cleanup(sc, keep):
    if keep:
        return
    made = [ob for ob in sc.collection.objects]
    own_meshes = [ob.data for ob in made if ob.name.startswith(("pt_ground", "pt_projectile", "pt_heavy"))]
    rbc = sc.rigidbody_world.collection if sc.rigidbody_world else None
    for ob in made:
        bpy.data.objects.remove(ob, do_unlink=True)
    for me in own_meshes:
        if me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.scenes.remove(sc)
    if rbc is not None and rbc.users == 0:
        bpy.data.collections.remove(rbc)
    for a in list(bpy.data.actions):
        if a.users == 0:
            bpy.data.actions.remove(a)


def main():
    bpy.context.view_layer.update()
    sc, src, passive, ground, shards, driven = build_scene()
    shard_list, release = setup_physics(sc, passive, ground, shards, driven)
    track, speeds = simulate(sc, shard_list, driven, release)
    report = evaluate(track, shards, speeds)
    report["frames"] = P["frames"]
    report["passive_colliders"] = len(passive) + 1
    os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    with open(os.path.join(ROOT, "out", "physics_test.json"), "w") as f:
        json.dump(report, f, indent=2)
    cleanup(sc, KEEP)
    return report


if __name__ == "__main__":
    REPORT = main()
