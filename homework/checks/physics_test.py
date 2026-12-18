"""Physics test (Bullet rigid bodies, CPU): the fractured object holds, then breaks where it is hit.

Set-up (a collection of its own in the current scene; the object itself is excluded meanwhile):
  - the shards of fracture_test as ACTIVE convex hulls, origin at their centre, mass = volume x
    physics.density; the whole object lifted so its lowest point is physics.lift above the ground
    (mounts_on ground) or physics.hang_clearance (hung on a hinge or bolt: it must not lean on the
    ground, or the contact fights the joints)
  - neighbouring shards (3+ shared vertices within physics.neighbour_eps) joined by breakable
    FIXED joints; a joint breaks at an impulse of physics.joint_break_dv x the mean shard mass
  - anchors: shards within physics.anchor_reach of the mount are fixed (unbreakable) to a static
    mount: the attach line (the empty's local Z through its origin) for a hinge or bolt mount, or
    the ground when objects.<name>.mounts_on is "ground"
  - a PASSIVE ground box with its top at z = 0
  - a projectile (sphere, physics.projectile_mass_share of the object's mass, so a heavy crate
    takes a heavier hit than a door) flying along physics.projectile_dir at the fracture's impact point;
    Blender has no initial velocity, so it is driven (kinematic) for physics.launch_frames from
    physics.launch_frame and released physics.launch_distance before the hit
Checks, over physics.frames frames:
  holds    before the projectile starts (physics.launch_frame) no shard moves further than
           physics.hold_tolerance: the joints and anchors carry the object's own weight
  breaks   at least physics.break_share_min of the shards end physics.moved_min from their start
  floor    no vertex of any body below -physics.floor_tolerance in any frame (a landing shard may
           sink a few mm for a frame: solver contact slop), and none below -physics.rest_floor_tolerance
           in the last frame (a body that fell through would end far below)
  travel   no shard further than physics.max_travel from its start (the projectile may fly on)
  finite   no NaN or inf in any transform
  rests    every shard slower than physics.rest_speed over the last physics.rest_frames
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector, kdtree

from common import world_matrix

COLL = "hw_physics"


def mesh_from_bm(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    return me


def link(coll, name, me):
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def box_bm(size):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    return bm


def add_bodies(sc, objs, kind):
    vl = bpy.context.view_layer
    for ob in vl.objects:
        ob.select_set(False)
    for ob in objs:
        ob.select_set(True)
    vl.objects.active = objs[0]
    with bpy.context.temp_override(active_object=objs[0], object=objs[0], selected_objects=objs,
                                   selected_editable_objects=objs):
        bpy.ops.rigidbody.objects_add(type=kind)
    for ob in objs:
        ob.select_set(False)


def joint(coll, a, b, at, breakable, threshold):
    e = bpy.data.objects.new(f"hw_joint_{a.name}_{b.name}", None)
    e.location = at
    coll.objects.link(e)
    vl = bpy.context.view_layer
    vl.objects.active = e
    with bpy.context.temp_override(object=e, active_object=e, selected_objects=[e]):
        bpy.ops.rigidbody.constraint_add(type="FIXED")
    c = e.rigid_body_constraint
    c.object1, c.object2 = a, b
    c.use_breaking = breakable
    if breakable:
        c.breaking_threshold = threshold
    c.disable_collisions = True
    return e


def neighbours(shards, eps):
    pts = [(k, Vector(co)) for k, (_, bm) in enumerate(shards) for co in {tuple(v.co) for v in bm.verts}]
    kd = kdtree.KDTree(len(pts))
    for i, (_, co) in enumerate(pts):
        kd.insert(co, i)
    kd.balance()
    shared = {}
    for i, (k, co) in enumerate(pts):
        for _, j, _ in kd.find_range(co, eps):
            m = pts[j][0]
            if m > k:
                shared.setdefault((k, m), []).append(co)
    return {p: sum(cs, Vector()) / len(cs) for p, cs in shared.items() if len(cs) >= 3}


def run(name, C, frac, emp, mounts_on, obj_coll):
    P = C["physics"]
    sc = bpy.context.scene
    lc = bpy.context.view_layer.layer_collection.children.get(obj_coll.name)
    if lc:
        lc.exclude = True
    coll = bpy.data.collections.new(COLL)
    sc.collection.children.link(coll)
    sc.render.fps = P["fps"]
    sc.frame_start, sc.frame_end = 1, P["frames"]
    sc.gravity = (0, 0, P["gravity"])

    shards = frac["shards"]
    pairs = neighbours(shards, P["neighbour_eps"])       # before the shards move to their centres
    min_z = min(v.co.z for _, bm in shards for v in bm.verts)
    # a hung object (hinge, bolt) hangs clear of the ground; a ground object stands on it
    clearance = P["lift"] if mounts_on == "ground" else P["hang_clearance"]
    lift = Vector((0, 0, clearance - min_z))
    bodies, starts = [], []
    for k, (cell, bm) in enumerate(shards):
        c = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
        bm.transform(Matrix.Translation(-c))
        ob = link(coll, f"hw_shard_{k:02d}", mesh_from_bm(f"hw_shard_{k:02d}", bm))
        ob.location = c + lift
        ob["volume"] = bm.calc_volume(signed=True)
        bodies.append(ob)
    ground = link(coll, "hw_ground", mesh_from_bm("hw_ground", box_bm(
        (P["ground_size"], P["ground_size"], P["ground_thickness"]))))
    ground.location = (0, 0, -P["ground_thickness"] / 2)
    mount = link(coll, "hw_mount", mesh_from_bm("hw_mount", box_bm((P["margin"],) * 3)))
    Me = world_matrix(emp)
    a0, ax = Me.translation + lift, (Me.to_3x3() @ Vector((0, 0, 1))).normalized()
    mount.location = a0

    d = Vector(P["projectile_dir"]).normalized()
    hit = frac["impact"] + lift
    sph = bmesh.new()
    bmesh.ops.create_uvsphere(sph, u_segments=16, v_segments=8, radius=P["projectile_radius"])
    ball = link(coll, "hw_projectile", mesh_from_bm("hw_projectile", sph))
    sph.free()

    with bpy.context.temp_override(scene=sc):
        bpy.ops.rigidbody.world_add()
    w = sc.rigidbody_world
    w.substeps_per_frame = P["substeps"]
    w.solver_iterations = P["solver_iterations"]
    w.point_cache.frame_start, w.point_cache.frame_end = 1, P["frames"]
    add_bodies(sc, [ground, mount], "PASSIVE")
    add_bodies(sc, bodies + [ball], "ACTIVE")
    lin, ang = P["damping"]
    for ob in bodies + [ball, ground, mount]:
        rb = ob.rigid_body
        rb.friction, rb.restitution = P["friction"], P["restitution"]
        rb.use_margin, rb.collision_margin = True, P["margin"]
        rb.linear_damping, rb.angular_damping = lin, ang
    ground.rigid_body.collision_shape = "BOX"
    mount.rigid_body.collision_shape = "BOX"
    mount.rigid_body.collision_collections = [i == 19 for i in range(20)]   # touches nothing
    for ob in bodies:
        ob.rigid_body.collision_shape = "CONVEX_HULL"
        ob.rigid_body.mass = max(ob["volume"], 1e-9) * P["density"]
    ball.rigid_body.collision_shape = "SPHERE"
    ball.rigid_body.mass = P["projectile_mass_share"] * sum(ob.rigid_body.mass for ob in bodies)

    # joints between neighbours, anchors to the mount
    joints, links = 0, [0] * len(bodies)
    # the break impulse scales with the mean shard mass (the object's weight is what the joints
    # carry): one setting holds a 3 kg-a-shard door and a solid crate alike
    m_mean = sum(ob.rigid_body.mass for ob in bodies) / len(bodies)
    for (i, j), at in sorted(pairs.items()):
        joint(coll, bodies[i], bodies[j], at + lift, True, P["joint_break_dv"] * m_mean)
        joints += 1
        links[i] += 1
        links[j] += 1
    anchored = []
    for k, ob in enumerate(bodies):
        pts = [ob.location + v.co for v in ob.data.vertices]
        if mounts_on == "ground":
            near = min(p.z for p in pts) <= clearance + P["anchor_reach"]
        else:
            near = min(((p - a0) - ax * (p - a0).dot(ax)).length for p in pts) <= P["anchor_reach"]
        if near:
            joint(coll, mount, ob, ob.location.copy(), False, 0.0)
            anchored.append(ob.name)

    # projectile: parked, then driven along its flight line, then free
    fps, nl, lf = P["fps"], P["launch_frames"], P["launch_frame"]
    step = d * (P["projectile_speed"] / fps)
    free_at = hit - d * (P["launch_distance"] + P["projectile_radius"])
    release = lf + nl
    rb = ball.rigid_body
    # linear keys: Blender's default Bezier overshoots between the parked key (frame 1) and the
    # first flight key, swinging the parked ball into the object before the launch
    edit = bpy.context.preferences.edit
    interp = edit.keyframe_new_interpolation_type
    edit.keyframe_new_interpolation_type = "LINEAR"
    try:
        for f in [1] + list(range(lf, release + 1)):
            ball.location = free_at - step * (release - max(f, lf))
            ball.keyframe_insert("location", frame=f)
            rb.kinematic = True
            ball.keyframe_insert("rigid_body.kinematic", frame=f)
        rb.kinematic = False
        ball.keyframe_insert("rigid_body.kinematic", frame=release + 1)
    finally:
        edit.keyframe_new_interpolation_type = interp

    # simulate and measure
    dyn = bodies + [ball]
    start = {ob.name: None for ob in dyn}
    track = {ob.name: {"min_z": 1e9, "travel": 0.0, "finite": True, "pos": []} for ob in dyn}
    held, held_by = 0.0, None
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
            if start[ob.name] is None or (ob is ball and f == release):
                start[ob.name] = pos
            t["pos"].append(pos)
            t["last_z"] = min((M @ v.co).z for v in ob.data.vertices)
            t["min_z"] = min(t["min_z"], t["last_z"])
            t["travel"] = max(t["travel"], (pos - start[ob.name]).length)
            if ob is not ball and f < lf and (pos - start[ob.name]).length > held:
                held, held_by = (pos - start[ob.name]).length, (ob.name, f)
    moved = [ob.name for ob in bodies if track[ob.name]["finite"]
             and (track[ob.name]["pos"][-1] - start[ob.name]).length >= P["moved_min"]]
    n = P["rest_frames"]
    speeds = {ob.name: max((a - b).length * fps for a, b in zip(track[ob.name]["pos"][-n:], track[ob.name]["pos"][-n - 1:-1]))
              for ob in bodies if track[ob.name]["finite"]}
    r = {
        "shards": len(bodies), "joints": joints, "anchored": len(anchored), "frames": P["frames"],
        "release_frame": release,
        "hold_max_move": round(held, 4), "hold_worst": held_by,
        "joints_per_shard": {ob.name: n for ob, n in zip(bodies, links)},
        "came_off": len(moved), "came_off_share": round(len(moved) / len(bodies), 3),
        "lowest_z": round(min(t["min_z"] for t in track.values()), 4),
        "lowest_body": min(track, key=lambda k: track[k]["min_z"]),
        "lowest_z_end": round(min(t.get("last_z", 0.0) for t in track.values()), 4),
        "max_travel": round(max(track[ob.name]["travel"] for ob in bodies), 3),
        "finite": all(t["finite"] for t in track.values()),
        "end_speed_max": round(max(speeds.values()), 3) if speeds else None,
    }
    bp = track[ball.name]["pos"]
    if len(bp) > release + 1:
        r["projectile"] = {
            "speed_at_release": round((bp[release] - bp[release - 1]).length * fps, 2),
            "closest_to_hit": round(min((p - hit).length for p in bp), 3),
            "speed_after_hit": round(min((a - b).length * fps for a, b in zip(bp[release + 1:], bp[release:])), 2),
            "end": [round(c, 3) for c in bp[-1]]}
    r["holds"] = held <= P["hold_tolerance"]
    r["breaks"] = r["came_off_share"] >= P["break_share_min"]
    r["floor"] = r["lowest_z"] >= -P["floor_tolerance"] and r["lowest_z_end"] >= -P["rest_floor_tolerance"]
    r["travel"] = r["max_travel"] <= P["max_travel"]
    r["rests"] = r["end_speed_max"] is not None and r["end_speed_max"] <= P["rest_speed"]
    r["green"] = all(r[k] for k in ("holds", "breaks", "floor", "travel", "finite", "rests"))
    return r


def cleanup(obj_coll):
    """Show the object again. The physics set-up stays (the test runs last; with --save the
    .blend keeps it, so the simulation can be scrubbed). Deleting jointed rigid bodies right
    after a bake crashed Blender 5.1.1 now and then (access violation), so nothing is deleted."""
    lc = bpy.context.view_layer.layer_collection.children.get(obj_coll.name)
    if lc:
        lc.exclude = False
