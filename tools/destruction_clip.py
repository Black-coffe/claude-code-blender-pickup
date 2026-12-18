"""The destruction clip (contract `clip`). Run from disk inside Blender (live session) after a full build.

MODE = "build"   builds the clip scene (own scene; the truck's scene is not touched), bakes the
                 rigid-body simulation, keys the prepared-state swaps at the contact frames the
                 simulation reports, checks the result, writes clip.report and saves the file with the
                 clip scene to clip.blend; then removes the clip scene (KEEP = True leaves it).
MODE = "render"  starts tools/clip_job.py in one background Blender process (shared GPU): Cycles
                 frames into clip.frames_dir, then the mp4 at clip.video. Returns at once.
MODE = "status"  progress of the background render.
Sets REPORT.

What moves, and why it is not keyframed:
  - the truck is free: one ACTIVE compound body (children: the parts' LOD meshes as MESH shapes) on four
    sprung wheels (ACTIVE convex bodies on GENERIC_SPRING joints); every visible part is a linked copy
    parented to it. The simulation starts clip.truck.settle_s before the first frame of the clip, so
    the body has settled onto its springs when the clip starts
  - the door that is torn off: one ACTIVE convex body (door + armour plate; its dented state, plate and
    pane parented to it) on one breakable FIXED joint (hinges + latch) to the truck
  - every pane is its pre-fractured shards: ACTIVE convex hulls (mass from volume x glass density),
    each held to its frame (the truck, or the torn door) by a breakable FIXED joint
  - projectiles: Blender has no initial velocity, so each is driven (kinematic) for launch_frames on
    its flight line, then released as an ACTIVE body (release point raised by the ballistic drop)
  - the heavy hit: a wrecking ball on a HINGE joint, held (kinematic) out to the side, let go
Only visibility is keyed: the prepared states (dented, broken, shards) are shown from the contact
frame on (a pane that is not shot: from the frame its first shard moves off its frame), and each
projectile from its launch on.
"""
import json
import math
import os
import subprocess
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
K = C["clip"]
P = C["physics_test"]
T = K["truck"]
MODE = globals().get("MODE", "build")
KEEP = globals().get("KEEP", False)
NS = bpy.app.driver_namespace
FPS = K["fps"]
NFRAMES = int(round(K["seconds"] * FPS))
PRE = int(round(T["settle_s"] * FPS))      # simulated frames before the clip's first frame
FIRST, LAST = 1 + PRE, NFRAMES + PRE        # the clip's frames; the simulation runs from frame 1
G = abs(P["gravity"])
PREFIX = "clip_"
LAYER_BODY, LAYER_DOOR, LAYER_NONE = 0, 1, 19


def path(rel):
    return os.path.join(ROOT, *rel.split("/"))


def frame_at(t):
    return int(round(t * FPS)) + FIRST       # the clip's first frame is t = 0


def world_matrix(ob):
    """From the parent chain (hidden states are not evaluated, their matrix_world can be stale)."""
    if ob.parent is None:
        return ob.matrix_basis.copy()
    return world_matrix(ob.parent) @ ob.matrix_parent_inverse @ ob.matrix_basis


def part_meshes():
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


def state_name(base, state):
    return base if state == "intact" else f"{base}_{state}"


def shards_of(src, pane):
    return sorted(n for n, o in src.items() if o.get("panel") == pane and "_shard_" in n)


def tilt_deg(M):
    up = Vector((M[0][2], M[1][2], M[2][2])).normalized()
    return math.degrees(math.acos(max(-1.0, min(1.0, up.z))))


# ---------------------------------------------------------------- scene and objects

def remove_scene(sc):
    made = list(sc.collection.all_objects)
    own = {o.data for o in made if o.data is not None and o.data.name.startswith(PREFIX)}
    rbw = sc.rigidbody_world
    colls = [c for c in ((rbw.collection, rbw.constraints) if rbw else ()) if c is not None]
    world = sc.world
    for ob in made:
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.scenes.remove(sc)
    for c in colls:
        if c.users == 0:
            bpy.data.collections.remove(c)
    for d in own:
        if d.users == 0:
            if isinstance(d, bpy.types.Mesh):
                bpy.data.meshes.remove(d)
            elif isinstance(d, bpy.types.Camera):
                bpy.data.cameras.remove(d)
            elif isinstance(d, bpy.types.Light):
                bpy.data.lights.remove(d)
    if world is not None and world.name.startswith(PREFIX) and world.users == 0:
        bpy.data.worlds.remove(world)
    for m in list(bpy.data.materials):
        if m.name.startswith(PREFIX) and m.users == 0:
            bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        if im.name.startswith(PREFIX) and im.users == 0:
            bpy.data.images.remove(im)
    for a in list(bpy.data.actions):
        if a.users == 0:
            bpy.data.actions.remove(a)


def new_scene():
    old = bpy.data.scenes.get(K["scene"])
    if old:
        remove_scene(old)
    sc = bpy.data.scenes.new(K["scene"])
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = FIRST, LAST
    sc.gravity = (0, 0, P["gravity"])
    return sc


def material(name, color, rough=0.5, metal=0.0):
    m = bpy.data.materials.get(PREFIX + name) or bpy.data.materials.new(PREFIX + name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color[:3], 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    m.diffuse_color = (*color[:3], 1.0)
    return m


def env_image(rel_file, non_color=False):
    p = os.path.join(path(K["env"]["dir"]), rel_file)
    if not os.path.exists(p):
        raise RuntimeError(f"{p} is missing: run tools/fetch_env.py on the host")
    im = bpy.data.images.load(p, check_existing=True)
    im.name = PREFIX + rel_file
    if non_color:
        im.colorspace_settings.name = "Non-Color"
    return im


def prim(name, kind, size, mat=None):
    bm = bmesh.new()
    if kind == "sphere":
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=size)
    elif kind == "cylinder":      # size = (radius, length), along +Z from 0
        bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=size[0], radius2=size[0], depth=size[1])
        bmesh.ops.translate(bm, vec=Vector((0, 0, size[1] / 2)), verts=bm.verts)
    elif kind == "tetra":
        for co in ((size, 0, -size), (-size, size, -size), (-size, -size, -size), (0, 0, size)):
            bm.verts.new(co)
        bmesh.ops.convex_hull(bm, input=bm.verts)
    else:
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    for f in bm.faces:
        f.smooth = kind not in ("box", "tetra")
    me = bpy.data.meshes.new(PREFIX + name)
    bm.to_mesh(me)
    bm.free()
    if mat:
        me.materials.append(mat)
    return me


def site_points(ob):
    """World positions of every dent and hole centre stored on a damaged mesh."""
    M = world_matrix(ob)
    out = []
    for skin in json.loads(ob.data["damage_sites"]):
        for key in ("dents", "holes"):
            out += [M @ Vector(s[:3]) for s in skin.get(key, [])]
    return out


class Clip:
    def __init__(self):
        self.sc = new_scene()
        self.coll = self.sc.collection
        self.src = part_meshes()
        self.copies = {}            # source name -> clip object
        self.proxies, self.wheels, self.shards, self.driven = [], [], {}, []
        self.vis = []               # (object, frame, visible): keyed after the bake
        self.events = {}

    def copy(self, name, parent=None, lift=True):
        """A linked copy where the build put it; parented: kept relative to its parent's rest pose; not
        parented: raised by the springs' sag with the body (lift = False: the wheels)."""
        if name in self.copies:
            return self.copies[name]
        ob = self.src[name]
        c = bpy.data.objects.new(PREFIX + name, ob.data)
        M = world_matrix(ob)
        if parent is not None:
            c.parent = parent
            c.matrix_basis = self.rest[parent.name].inverted() @ M
        else:
            c.matrix_world = (self.lift @ M) if lift else M
        c.hide_render = False
        self.coll.objects.link(c)
        self.copies[name] = c
        return c

    def link(self, ob):
        self.coll.objects.link(ob)
        return ob

    # ---- what changes, and when (planned; the contact frames replace the plan after the bake)
    def plan(self):
        shots = sorted(K["shots"].items(), key=lambda kv: kv[1]["time"])
        swaps = {}
        for key, s in shots:
            for name, st in (s.get("swap") or {}).items():
                swaps[name] = (st, key)
        self.shots, self.swaps = shots, swaps
        self.panes = sorted({o["panel"] for n, o in self.src.items() if "_shard_" in n})
        self.heavy_panes = {n for n, st in K["heavy"]["swap"].items() if st == "shards"}
        # the parts the wrecking ball may reach: their damage sites near the aim point
        H, D = K["heavy"], K["door"]
        door_group = {D["target"], D["plate"], D["glass"]}       # torn off before the heavy hit
        aim = self.site_point(H["target"], "broken", H["site"])
        cands = {}
        for n, o in self.src.items():
            if not n.endswith("_dented") or self.src.get(n[:-7] + "_broken") is None or n[:-7] in door_group:
                continue
            base = n[:-7]
            pts = site_points(o) + site_points(self.src[base + "_broken"])
            if pts and min((p - aim).length for p in pts) <= H["reach"]["plan"]:
                cands[base] = pts
        self.heavy_cands = cands

    def build_truck(self):
        D = K["door"]
        door_group = {D["target"], D["plate"], D["glass"]}
        wheels = set(T["wheels"])
        vl = self.sc.view_layers[0]
        # the springs rest where they were built: the body starts raised by their static sag and
        # settles back onto the built height before the clip starts
        sag = G / (2 * math.pi * T["spring_hz"]) ** 2
        self.lift = Matrix.Translation((0, 0, sag))
        # the truck body: compound parent at the centre of mass
        truck = self.link(bpy.data.objects.new(PREFIX + "truck", prim("truck", "tetra", 0.05)))
        truck.location = Vector(T["com"]) + Vector((0, 0, sag))
        truck.hide_render = True
        truck.display_type = "WIRE"
        self.truck = truck
        self.rest = {truck.name: Matrix.Translation(Vector(T["com"]))}   # matrix_world follows the bake
        # the door body: one convex hull of the door and its plate, origin at its centre of mass
        pts = []
        for name in (D["target"], D["plate"]):
            M = world_matrix(self.src[name])
            pts += [M @ v.co for v in self.src[name].data.vertices]
        centre = sum(pts, Vector()) / len(pts)
        me = bpy.data.meshes.new(PREFIX + "door_body")
        me.from_pydata([p - centre for p in pts], [], [])
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bm.to_mesh(me)
        bm.free()
        door = self.link(bpy.data.objects.new(PREFIX + "door_body", me))
        door.location = centre + Vector((0, 0, sag))
        door.hide_render = True
        door.display_type = "WIRE"
        self.door = door
        self.rest[door.name] = Matrix.Translation(centre)
        self.door_rest = self.rest[door.name]
        vl.update()
        k = T["collision_lod"]
        for name, ob in sorted(self.src.items()):
            if ob.get("state", "intact") != "intact" or "_shard_" in name:
                continue
            if name in door_group:
                self.copy(name, parent=door)
                continue
            if name in wheels:
                self.wheels.append(self.copy(name, lift=False))
                continue
            self.copy(name, parent=truck)
            if name in self.panes or name in T["collision_skip"]:
                continue
            lod = bpy.data.objects.get(f"{name}_LOD{k}")
            p = self.link(bpy.data.objects.new(PREFIX + "col_" + name, (lod or ob).data))
            p.parent = truck
            p.matrix_basis = self.rest[truck.name].inverted() @ world_matrix(ob)
            p.hide_render = True
            p.display_type = "BOUNDS"
            self.proxies.append(p)
        # prepared states, hidden until their contact frame
        states = {(n, st) for n, (st, _) in self.swaps.items() if st != "shards"}
        states |= {(n, st) for n in self.heavy_cands for st in ("dented", "broken")}
        for name, st in sorted(states):
            c = self.copy(state_name(name, st), parent=door if name in door_group else truck)
            c.hide_render = True
        # every pane: its shards, on its frame
        self.anchor = {}
        for pane in self.panes:
            self.anchor[pane] = door if pane == D["glass"] else truck
            self.shards[pane] = [self.copy(n) for n in shards_of(self.src, pane)]
            for s in self.shards[pane]:
                s.hide_render = True

    def ground(self):
        n = K["ground_size"]
        g = self.link(bpy.data.objects.new(PREFIX + "ground", prim("ground", "box", (n, n, P["ground_thickness"]))))
        g.location = (0, 0, -P["ground_thickness"] / 2)
        g.hide_render = True
        self.ground_ob = g
        r = K["ground_render_m"]
        me = bpy.data.meshes.new(PREFIX + "floor")
        me.from_pydata([(-r / 2, -r / 2, 0), (r / 2, -r / 2, 0), (r / 2, r / 2, 0), (-r / 2, r / 2, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(self.ground_material())
        self.link(bpy.data.objects.new(PREFIX + "floor", me))

    def ground_material(self):
        E, L = K["env"]["ground"], K["light"]
        m = bpy.data.materials.new(PREFIX + "ground")
        m.use_nodes = True
        nt = m.node_tree
        N, link = nt.nodes, nt.links.new
        bsdf = N.get("Principled BSDF")
        tc = N.new("ShaderNodeTexCoord")
        mp = N.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / E["tile_m"],) * 3
        link(tc.outputs["Object"], mp.inputs["Vector"])
        tex = {}
        for key, nc in (("diff", False), ("rough", True), ("nor", True)):
            t = N.new("ShaderNodeTexImage")
            t.image = env_image(E["maps"][key]["file"], non_color=nc)
            link(mp.outputs["Vector"], t.inputs["Vector"])
            tex[key] = t
        # large-scale brightness variation, so the tiling does not read
        noise = N.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1 / L["ground_variation_m"]
        link(tc.outputs["Object"], noise.inputs["Vector"])
        rng = N.new("ShaderNodeMapRange")
        rng.inputs["To Min"].default_value = 1 - L["ground_variation"]
        rng.inputs["To Max"].default_value = 1 + L["ground_variation"]
        link(noise.outputs["Fac"], rng.inputs["Value"])
        mul = N.new("ShaderNodeVectorMath")
        mul.operation = "SCALE"
        link(tex["diff"].outputs["Color"], mul.inputs[0])
        link(rng.outputs["Result"], mul.inputs["Scale"])
        link(mul.outputs["Vector"], bsdf.inputs["Base Color"])
        link(tex["rough"].outputs["Color"], bsdf.inputs["Roughness"])
        nm = N.new("ShaderNodeNormalMap")
        link(tex["nor"].outputs["Color"], nm.inputs["Color"])
        link(nm.outputs["Normal"], bsdf.inputs["Normal"])
        m.diffuse_color = (0.35, 0.31, 0.26, 1.0)
        return m

    # ---- shots
    def aim_point(self, s):
        t = s["target"]
        if "site" not in s:                       # a pane: its mount's impact point
            return Vector(self.src[t].parent["impact"])
        return self.site_point(t, "dented", s["site"])

    def site_point(self, base, state, site):
        ob = self.src[state_name(base, state)]
        sites = json.loads(ob.data["damage_sites"])
        skin, k = site
        return world_matrix(ob) @ Vector(sites[skin]["dents"][k][:3])

    def shots_setup(self):
        steel = material("steel", K["steel_color"], rough=0.35, metal=1.0)
        nl = K["launch_frames"]
        for key, s in self.shots:
            aim = self.aim_point(s)
            d = Vector(s["dir"]).normalized()
            t = s["launch"] / s["speed"]
            free_at = aim - d * s["launch"] + Vector((0, 0, 0.5 * G * t * t))
            contact = frame_at(s["time"])
            release = contact - int(round(t * FPS))
            start = release - nl
            if start < FIRST + 1:
                raise ValueError(f"shot {key} launches before the clip starts")
            ob = self.link(bpy.data.objects.new(PREFIX + "shot_" + key, prim("shot_" + key, "sphere", s["radius"], steel)))
            ob.location = free_at - d * (s["speed"] / FPS) * nl
            self.driven.append({"key": key, "ob": ob, "aim": aim, "dir": d, "speed": s["speed"], "mass": s["mass"],
                                "shape": "SPHERE", "free_at": free_at, "start": start, "release": release,
                                "planned": contact, "shot": s})
            self.vis += [(ob, 1, False), (ob, start, True)]

    def heavy_setup(self):
        H = K["heavy"]
        hit = self.site_point(H["target"], "broken", H["site"])
        c, L = H["rest_clearance"], H["cable"]
        touch = hit + Vector((-H["radius"], 0, 0))      # ball centre when it meets the panel
        pivot = touch + Vector((-c, 0, math.sqrt(L * L - c * c)))
        a = math.radians(H["release_deg"])
        start = pivot + H["cable"] * Vector((-math.sin(a), 0, -math.cos(a)))
        steel = material("steel", K["steel_color"], rough=0.35, metal=1.0)
        ball = self.link(bpy.data.objects.new(PREFIX + "wrecking_ball", prim("wrecking_ball", "sphere", H["radius"], steel)))
        ball.location = start
        cable = self.link(bpy.data.objects.new(PREFIX + "cable", prim("cable", "cylinder", (H["cable_radius"], H["cable"]), steel)))
        cable.parent = ball
        cable.matrix_basis = Vector((0, 0, 1)).rotation_difference(pivot - start).to_matrix().to_4x4()
        for ob in (ball, cable):                  # no shadow while it waits out of frame
            self.vis += [(ob, 1, False), (ob, frame_at(H["release_time"]), True)]
        hook = self.link(bpy.data.objects.new(PREFIX + "hook", prim("hook", "box", (0.2, 0.2, 0.2))))
        hook.location = pivot
        hook.hide_render = True
        self.heavy = {"ball": ball, "hook": hook, "pivot": pivot, "hit": hit, "start": start,
                      "release": frame_at(H["release_time"])}

    # ---- rigid bodies
    def add_bodies(self, objs, kind):
        vl = self.sc.view_layers[0]
        for ob in vl.objects:
            ob.select_set(False, view_layer=vl)
        for ob in objs:
            ob.select_set(True, view_layer=vl)
        vl.objects.active = objs[0]
        with bpy.context.temp_override(scene=self.sc, view_layer=vl, active_object=objs[0], object=objs[0],
                                       selected_objects=objs, selected_editable_objects=objs):
            bpy.ops.rigidbody.objects_add(type=kind)
        for ob in objs:
            ob.select_set(False, view_layer=vl)

    def joint(self, name, a, b, kind, at, threshold=None, rot=None, collide=False):
        e = self.link(bpy.data.objects.new(PREFIX + "joint_" + name, None))
        e.location = at
        if rot is not None:
            e.rotation_euler = rot
        vl = self.sc.view_layers[0]
        vl.objects.active = e
        with bpy.context.temp_override(scene=self.sc, view_layer=vl, active_object=e, object=e):
            bpy.ops.rigidbody.constraint_add(type=kind)
        c = e.rigid_body_constraint
        c.object1, c.object2 = a, b
        c.disable_collisions = not collide
        if threshold is not None:
            c.use_breaking, c.breaking_threshold = True, threshold
        return e

    @staticmethod
    def layers(ob, on):
        ob.rigid_body.collision_collections = [i in on for i in range(20)]

    def physics(self):
        sc = self.sc
        with bpy.context.temp_override(scene=sc):
            bpy.ops.rigidbody.world_add()
        w = sc.rigidbody_world
        w.substeps_per_frame = K["substeps"]
        w.solver_iterations = K["solver_iterations"]
        w.point_cache.frame_start, w.point_cache.frame_end = 1, LAST
        lin, ang = P["damping"]
        shard_list = [s for v in self.shards.values() for s in v]
        self.add_bodies([self.ground_ob, self.heavy["hook"]], "PASSIVE")
        self.add_bodies([self.truck] + self.proxies + self.wheels + shard_list + [self.door, self.heavy["ball"]]
                        + [d["ob"] for d in self.driven], "ACTIVE")

        def common(rb, margin):
            rb.friction, rb.restitution = P["friction"], P["restitution"]
            rb.use_margin, rb.collision_margin = True, margin
        g = self.ground_ob.rigid_body
        g.collision_shape = "BOX"
        common(g, P["margin_static"])
        self.layers(self.ground_ob, {LAYER_BODY, LAYER_DOOR})
        self.heavy["hook"].rigid_body.collision_shape = "BOX"
        self.layers(self.heavy["hook"], {LAYER_NONE})
        # the truck: compound of its parts' LOD meshes
        rb = self.truck.rigid_body
        rb.collision_shape = "COMPOUND"
        rb.mass = T["mass"]
        common(rb, P["margin_static"])
        rb.linear_damping, rb.angular_damping = lin, ang
        self.layers(self.truck, {LAYER_BODY})
        for ob in self.proxies:
            rb = ob.rigid_body
            rb.collision_shape = "MESH"
            common(rb, P["margin_static"])
            self.layers(ob, {LAYER_BODY})
        # sprung wheels
        k_spring = T["mass"] / 4 * (2 * math.pi * T["spring_hz"]) ** 2
        c_damp = T["damping_ratio"] * 2 * math.sqrt(k_spring * T["mass"] / 4)
        self.spring = {"stiffness": round(k_spring), "damping": round(c_damp)}
        for wob in self.wheels:
            rb = wob.rigid_body
            rb.collision_shape = "CONVEX_HULL"
            rb.mass = T["wheel_mass"]
            common(rb, P["margin_dynamic"])
            rb.linear_damping, rb.angular_damping = lin, ang
            self.layers(wob, {LAYER_BODY})
            e = self.joint(wob.name[len(PREFIX):], self.truck, wob, "GENERIC_SPRING", wob.matrix_world.translation)
            c = e.rigid_body_constraint
            for ax in "xyz":
                setattr(c, f"use_limit_lin_{ax}", True)
                setattr(c, f"limit_lin_{ax}_lower", -T["travel"] if ax == "z" else 0.0)
                setattr(c, f"limit_lin_{ax}_upper", T["travel"] if ax == "z" else 0.0)
                setattr(c, f"use_limit_ang_{ax}", True)
                setattr(c, f"limit_ang_{ax}_lower", 0.0)
                setattr(c, f"limit_ang_{ax}_upper", 0.0)
            c.spring_type = "SPRING2"
            c.use_spring_z = True
            c.spring_stiffness_z = k_spring
            c.spring_damping_z = c_damp
            self.spring["damping_set"] = round(c.spring_damping_z)
        for ob in shard_list:
            rb = ob.rigid_body
            rb.collision_shape = "CONVEX_HULL"
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            rb.mass = abs(bm.calc_volume(signed=False)) * P["shard_density"]
            bm.free()
            common(rb, P["margin_dynamic"])
            rb.linear_damping, rb.angular_damping = lin, ang
            self.layers(ob, {LAYER_BODY})
        D = K["door"]
        rb = self.door.rigid_body
        rb.collision_shape = "CONVEX_HULL"
        rb.mass = D["mass"]
        common(rb, P["margin_dynamic"])
        rb.linear_damping, rb.angular_damping = lin, ang
        self.layers(self.door, {LAYER_DOOR})
        hinge = self.src[D["target"]].parent
        self.joint("door", self.truck, self.door, "FIXED", world_matrix(hinge).translation, D["break_impulse"])
        for pane, obs in self.shards.items():
            for s in obs:
                # on the truck they keep colliding with it (a loose shard lands on the sill, the seats,
                # the bed); the door body never meets them (other collision layer)
                self.joint(s.name[len(PREFIX):], self.anchor[pane], s, "FIXED", s.matrix_world.translation,
                           K["glass_break_impulse"], collide=self.anchor[pane] is self.truck)
        # projectiles: kinematic on their flight line, then free
        nl = K["launch_frames"]
        for d in self.driven:
            ob, rb = d["ob"], d["ob"].rigid_body
            rb.collision_shape = d["shape"]
            rb.mass = d["mass"]
            common(rb, P["margin_dynamic"])
            rb.linear_damping, rb.angular_damping = lin, ang
            # never the door body: its convex hull spans the window the glass shots go through
            self.layers(ob, {LAYER_BODY})
            step = d["dir"] * (d["speed"] / FPS)
            for f in range(d["start"], d["release"] + 1):
                ob.location = d["free_at"] - step * (d["release"] - f)
                ob.keyframe_insert("location", frame=f)
                rb.kinematic = True
                ob.keyframe_insert("rigid_body.kinematic", frame=f)
            ob.keyframe_insert("rigid_body.kinematic", frame=1)
            ob.location = d["free_at"] - step * (d["release"] - d["start"])
            ob.keyframe_insert("location", frame=1)
            rb.kinematic = False
            ob.keyframe_insert("rigid_body.kinematic", frame=d["release"] + 1)
        # the wrecking ball: held, then let go; hinge about +Y at the pivot
        H, ball = K["heavy"], self.heavy["ball"]
        rb = ball.rigid_body
        rb.collision_shape = "SPHERE"
        rb.mass = H["mass"]
        common(rb, P["margin_dynamic"])
        rb.linear_damping, rb.angular_damping = 0.0, 0.0
        self.layers(ball, {LAYER_BODY})
        rb.kinematic = True
        ball.keyframe_insert("rigid_body.kinematic", frame=1)
        ball.keyframe_insert("rigid_body.kinematic", frame=self.heavy["release"])
        rb.kinematic = False
        ball.keyframe_insert("rigid_body.kinematic", frame=self.heavy["release"] + 1)
        self.joint("cable", self.heavy["hook"], ball, "HINGE", self.heavy["pivot"], rot=(-math.pi / 2, 0, 0))
        for fc in self._fcurves(ball) + [f for d in self.driven for f in self._fcurves(d["ob"])]:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR" if fc.data_path == "location" else "CONSTANT"

    @staticmethod
    def _fcurves(ob):
        ad = ob.animation_data
        if not ad or not ad.action:
            return []
        try:
            return list(ad.action.fcurves)
        except AttributeError:        # slotted actions (Blender 4.4+)
            out = []
            for layer in ad.action.layers:
                for strip in layer.strips:
                    cb = strip.channelbag(ad.action_slot)
                    if cb:
                        out += list(cb.fcurves)
            return out

    # ---- look
    def world(self):
        """The HDRI, turned so its sun stands at light.sun_azimuth."""
        L = K["light"]
        im = env_image(K["env"]["hdri"]["file"])
        w_, h_ = im.size
        a = np.empty(w_ * h_ * 4, np.float32)
        im.pixels.foreach_get(a)
        lum = a.reshape(h_, w_, 4)[..., :3].sum(-1)
        y, x = np.unravel_index(int(np.argmax(lum)), lum.shape)
        u, v = (x + 0.5) / w_, (y + 0.5) / h_
        # equirectangular lookup (Cycles): u = (pi - atan2(d.y, d.x)) / 2pi, v = 0.5 + elevation / pi
        theta0 = math.pi - 2 * math.pi * u
        az = math.radians(L["sun_azimuth"])
        theta = math.atan2(-math.cos(az), math.sin(az))
        rz = theta0 - theta                        # the lookup turns the direction by rz before it reads
        w = bpy.data.worlds.new(PREFIX + "world")
        w.use_nodes = True
        nt = w.node_tree
        N, link = nt.nodes, nt.links.new
        tc = N.new("ShaderNodeTexCoord")
        mp = N.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, rz)
        env = N.new("ShaderNodeTexEnvironment")
        env.image = im
        link(tc.outputs["Generated"], mp.inputs["Vector"])
        link(mp.outputs["Vector"], env.inputs["Vector"])
        bg = N.get("Background")
        link(env.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = L["strength"]
        self.sc.world = w
        self.sun = {"elevation_deg": round((v - 0.5) * 180, 1), "azimuth_deg": L["sun_azimuth"],
                    "hdri_turn_deg": round(math.degrees(rz), 1)}

    def look(self):
        sc = self.sc
        r = sc.render
        r.engine = "CYCLES"
        r.resolution_x, r.resolution_y = K["resolution"]
        r.resolution_percentage = 100
        r.use_motion_blur = True
        r.motion_blur_shutter = K["motion_blur_shutter"]
        sc.cycles.samples = K["samples"]
        sc.cycles.use_denoising = True
        sc.cycles.device = "GPU"
        r.image_settings.file_format = "PNG"
        sc.view_settings.view_transform = "AgX"
        self.world()
        cam_d = bpy.data.cameras.new(PREFIX + "camera")
        Q = K["camera"]
        cam_d.lens = Q["lens"]
        cam = self.link(bpy.data.objects.new(PREFIX + "camera", cam_d))
        focus = self.link(bpy.data.objects.new(PREFIX + "focus", None))
        cam_d.dof.use_dof = True
        cam_d.dof.focus_object = focus
        cam_d.dof.aperture_fstop = Q["fstop"]
        for i, f in enumerate((FIRST, LAST)):
            az, el, dist = math.radians(Q["azimuth"][i]), math.radians(Q["elevation"][i]), Q["distance"][i]
            tgt = Vector(Q["target"][i])
            focus.location = tgt
            focus.keyframe_insert("location", frame=f)
            eye = tgt + dist * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            cam.location = eye
            cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_euler", frame=f)
        for fc in self._fcurves(cam) + self._fcurves(focus):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.easing = "EASE_IN_OUT"
        sc.camera = cam

    # ---- bake and read back
    def bake(self):
        win = bpy.context.window
        old = win.scene
        win.scene = self.sc
        t0 = time.time()
        try:
            self.sc.frame_set(1)
            with bpy.context.temp_override(scene=self.sc):
                bpy.ops.ptcache.free_bake_all()
                bpy.ops.ptcache.bake_all(bake=True)
            self.bake_s = round(time.time() - t0, 1)
            self.track()
        finally:
            win.scene = old

    def track(self):
        dyn = ([s for v in self.shards.values() for s in v] + [self.door, self.heavy["ball"]] + self.wheels
               + [d["ob"] for d in self.driven])
        verts = {}
        for ob in dyn:
            n = len(ob.data.vertices)
            a = np.empty(n * 3, np.float32)
            ob.data.vertices.foreach_get("co", a)
            verts[ob.name] = np.c_[a.reshape(-1, 3), np.ones(n)].T
        pos = {ob.name: [] for ob in dyn}
        mats = {self.truck.name: [], self.door.name: []}
        low = {ob.name: 1e9 for ob in dyn}
        finite = {ob.name: True for ob in dyn + [self.truck]}
        for f in range(1, LAST + 1):
            self.sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            for name in mats:
                M = bpy.data.objects[name].evaluated_get(dg).matrix_world.copy()
                mats[name].append(M)
                if not all(math.isfinite(x) for row in M for x in row):
                    finite[name] = False
            for ob in dyn:
                M = np.array(ob.evaluated_get(dg).matrix_world)
                if not np.isfinite(M).all():
                    finite[ob.name] = False
                    pos[ob.name].append(None)
                    continue
                pos[ob.name].append(Vector(M[:3, 3]))
                low[ob.name] = min(low[ob.name], float((M[2] @ verts[ob.name]).min()))
        self.pos, self.mats, self.low, self.finite = pos, mats, low, finite

    def blast(self):
        """Put the blast pulse at the blast round's contact (from the first bake); bake again."""
        B = K["blast"]
        rounds = [d for d in self.driven if d["shot"]["effect"] == "blast"]
        self.blasts = {}
        for d in rounds:
            f = self.contact(d["ob"].name, d["release"])
            if f is None:
                self.blasts[d["key"]] = None
                continue
            at = self.pos[d["ob"].name][f - 1]
            # the blast front: a thin plate inside the door's inner face (where the door is at that
            # frame: the truck is free), pushed outwards
            M = self.mats[self.door.name][f - 2]
            pts = [M @ v.co for v in self.door.data.vertices]
            com = M.translation
            out = Vector((math.copysign(1.0, com.x), 0, 0))
            inner = min(p.dot(out) for p in pts)              # the face towards the cab
            ys, zs = [p.y for p in pts], [p.z for p in pts]
            size = (B["push_thickness"], B["push_area"][0] * (max(ys) - min(ys)), B["push_area"][1] * (max(zs) - min(zs)))
            plate = self.link(bpy.data.objects.new(PREFIX + "blast_front_" + d["key"], prim("blast_front", "box", size)))
            x0 = (inner - B["gap"] - size[0] / 2) * out.x
            plate.location = (x0, com.y, com.z)
            plate.hide_render = True
            plate.display_type = "WIRE"
            self.add_bodies([plate], "ACTIVE")
            rb = plate.rigid_body
            rb.collision_shape = "BOX"
            rb.mass = 1.0
            rb.friction, rb.restitution = P["friction"], P["restitution"]
            self.layers(plate, {LAYER_DOOR})
            rb.kinematic = True
            step = B["push_speed"] / FPS
            for k in range(B["push_frames"] + 1):
                plate.location.x = x0 + out.x * step * k
                plate.keyframe_insert("location", frame=f - 1 + k)
            plate.keyframe_insert("rigid_body.kinematic", frame=1)
            rb.enabled = True
            plate.keyframe_insert("rigid_body.enabled", frame=f + B["push_frames"] - 1)
            rb.enabled = False
            plate.keyframe_insert("rigid_body.enabled", frame=f + B["push_frames"])
            for fc in self._fcurves(plate):
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR" if fc.data_path == "location" else "CONSTANT"
            lt = bpy.data.lights.new(PREFIX + "flash_" + d["key"], "POINT")
            lt.color = B["flash_color"]
            lt.shadow_soft_size = 0.15
            light = self.link(bpy.data.objects.new(PREFIX + "flash_" + d["key"], lt))
            light.location = at
            for fr, w in ((1, 0.0), (f - 1, 0.0), (f, B["flash_w"]), (f + B["flash_frames"], 0.0)):
                lt.energy = w
                lt.keyframe_insert("energy", frame=fr)
            for fc in self._fcurves(lt):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
            self.vis.append((d["ob"], f, False))      # the round is gone when it goes off
            rb = d["ob"].rigid_body
            rb.enabled = True
            d["ob"].keyframe_insert("rigid_body.enabled", frame=f - 1)
            rb.enabled = False
            d["ob"].keyframe_insert("rigid_body.enabled", frame=f)
            self.blasts[d["key"]] = {"frame": f, "at": [round(c, 3) for c in at],
                                     "front_x": round(x0, 3), "push_m_s": B["push_speed"]}
        if rounds:
            self.bake()

    def contact(self, name, after):
        p = self.pos[name]
        for f in range(after + 2, LAST):          # p index = frame - 1
            if None in (p[f - 2], p[f - 1], p[f]):
                return None
            v0, v1 = p[f - 1] - p[f - 2], p[f] - p[f - 1]
            grav = G / FPS / FPS
            if (v1 - v0).length - grav > K["contact_dv"] * v0.length and v0.length > 1e-6:
                return f + 1                     # frame number of p[f]
        return None

    def crack_frame(self, pane):
        """First frame one of the pane's shards has moved crack_shift off its frame."""
        A = self.mats[self.anchor[pane].name]
        best = None
        for s in self.shards[pane]:
            p = self.pos[s.name]
            if p[0] is None:
                continue
            r0 = A[0].inverted() @ p[0]
            for f in range(1, LAST + 1):
                if p[f - 1] is None or (A[f - 1].inverted() @ p[f - 1] - r0).length > K["crack_shift"]:
                    if best is None or f < best:
                        best = f
                    break
        return best

    def swaps_and_checks(self):
        Kc, H = K["checks"], K["heavy"]
        win = Kc["contact_window_s"] * FPS
        fails, shots = [], {}
        hit = {}
        for d in self.driven:
            f = self.contact(d["ob"].name, d["release"])
            ok = f is not None and abs(f - d["planned"]) <= win
            shots[d["key"]] = {"target": d["shot"]["target"], "effect": d["shot"]["effect"], "planned_frame": d["planned"],
                               "contact_frame": f, "release_frame": d["release"], "ok": ok}
            hit[d["key"]] = f
            if not ok:
                fails.append(f"shot {d['key']}: contact {f}, planned {d['planned']}")
        ball = self.heavy["ball"].name
        bf = self.contact(ball, self.heavy["release"])
        hit["heavy"] = bf
        shots["heavy"] = {"target": H["target"], "effect": "heavy", "release_frame": self.heavy["release"],
                          "contact_frame": bf, "ok": bf is not None,
                          "ball_speed_at_contact": None if bf is None else
                          round((self.pos[ball][bf - 2] - self.pos[ball][bf - 3]).length * FPS, 2)}
        if bf is None:
            fails.append("heavy: the wrecking ball never hit")
        # prepared states: (frame, state) per part
        events = {}
        for name, (st, key) in self.swaps.items():
            if st != "shards" and hit.get(key) is not None:
                events.setdefault(name, []).append((hit[key], st))
        heavy_parts = {}
        if bf is not None:
            Mt = self.mats[self.truck.name][bf - 1]
            c = self.rest[self.truck.name] @ Mt.inverted() @ self.pos[ball][bf - 1]   # in the truck's rest frame
            for base, pts in sorted(self.heavy_cands.items()):
                dist = min((p - c).length for p in pts) - H["radius"]
                st = "broken" if dist <= H["reach"]["broken"] else "dented" if dist <= H["reach"]["dented"] else None
                heavy_parts[base] = {"distance_m": round(dist, 3), "state": st}
                if st:
                    events.setdefault(base, []).append((bf, st))
        rank = {"intact": 0, "dented": 1, "broken": 2}
        for name, ev in events.items():
            seq, cur = [], "intact"
            for f, st in sorted(ev):
                if rank[st] > rank[cur]:
                    seq.append((f, st))
                    cur = st
            shown = [(1, "intact")] + seq
            for i, (f, st) in enumerate(shown):
                ob = self.copies[state_name(name, st)]
                self.vis.append((ob, 1, i == 0))
                if i > 0:
                    self.vis.append((ob, f, True))
                if i + 1 < len(shown):
                    self.vis.append((ob, shown[i + 1][0], False))
            self.events[name] = shown
        broken_n = sum(1 for v in heavy_parts.values() if v["state"] == "broken")
        if bf is not None and broken_n < Kc["heavy_broken_min"]:
            fails.append(f"heavy: {broken_n} parts broken")
        # panes: shards from the contact of a shot at them (or the heavy hit), else from the first crack
        panes = {}
        drop = P["shard_min_drop"]
        for pane, obs in self.shards.items():
            fs = [hit[d["key"]] for d in self.driven if d["shot"]["target"] == pane and hit[d["key"]] is not None]
            if pane in self.heavy_panes and bf is not None:
                fs.append(bf)
            crack = self.crack_frame(pane)
            if crack is not None:
                fs.append(crack)
            f = min(fs) if fs else None
            if f is not None:
                self.vis += [(self.copies[pane], 1, True), (self.copies[pane], f, False)]
                self.vis += [(s, 1, False) for s in obs] + [(s, f, True) for s in obs]
            fell = sum(1 for s in obs if self.pos[s.name][-1] is not None
                       and self.pos[s.name][FIRST - 1].z - self.pos[s.name][-1].z >= drop)
            share = fell / len(obs)
            shot = any(d["shot"]["target"] == pane for d in self.driven)
            ok = (share >= Kc["shards_fell_min"]) if shot else True
            if crack is not None and crack < FIRST:
                ok = False
                fails.append(f"pane {pane}: cracked at frame {crack}, while the truck settled")
            panes[pane] = {"shards": len(obs), "fell": fell, "share": round(share, 3), "shot_at": shot,
                           "crack_frame": crack, "shown_from": f, "ok": ok}
            if shot and share < Kc["shards_fell_min"]:
                fails.append(f"pane {pane}: {fell}/{len(obs)} shards fell")
        dp = self.pos[self.door.name]
        away = (dp[-1] - dp[0]).length if dp[-1] is not None else None
        door = {"moved_m": None if away is None else round(away, 3), "end_z": None if away is None else round(dp[-1].z, 3),
                "lowest_z": round(self.low[self.door.name], 4), "ok": away is not None and away >= Kc["door_away_min"]}
        if not door["ok"]:
            fails.append(f"door: moved {away}")
        # the truck: settled, then moved and rocked by the heavy hit, not turned over
        Mt = self.mats[self.truck.name]
        tilts = [tilt_deg(M) for M in Mt]
        p0, p1 = Mt[FIRST - 1].translation, Mt[-1].translation
        slide = math.hypot(p1.x - p0.x, p1.y - p0.y)
        after = tilts[bf - 1:] if bf is not None else []
        rock = (max(after) - tilts[bf - 2]) if after else 0.0
        settle = (Mt[FIRST - 1].translation - Mt[0].translation).length
        still = max((Mt[f - 1].translation - Mt[FIRST - 1].translation).length
                    for f in range(FIRST, (bf or LAST) - 1))
        truck = {"settle_drop_m": round(settle, 3), "start_height_error_m": round(p0.z - T["com"][2], 4),
"moved_before_heavy_m": round(still, 4), "slide_m": round(slide, 3),
                 "yaw_deg": round(math.degrees((Mt[-1].to_euler().z - Mt[FIRST - 1].to_euler().z)), 1),
                 "rock_deg": round(rock, 2), "end_tilt_deg": round(tilts[-1], 2), "max_tilt_deg": round(max(tilts), 2),
                 "spring": self.spring}
        truck["ok"] = slide >= Kc["truck_slide_min"] and rock >= Kc["truck_rock_min_deg"] and max(tilts) <= Kc["truck_tip_max_deg"]
        if not truck["ok"]:
            fails.append(f"truck: slide {slide:.2f} m, rock {rock:.1f} deg, max tilt {max(tilts):.1f} deg")
        for key, b in self.blasts.items():
            if b is None:
                fails.append(f"blast {key}: the round never hit")
        tol = Kc["floor_tolerance"]
        under = {n: round(z, 4) for n, z in self.low.items() if z < -tol}
        bad = [n for n, ok in self.finite.items() if not ok]
        if under:
            fails.append(f"below the floor: {under}")
        if bad:
            fails.append(f"non-finite: {bad}")
        return {"green": not fails, "failures": fails, "shots": shots, "panes": panes, "door": door, "truck": truck,
                "heavy_parts": heavy_parts, "swaps": {n: [[f, st] for f, st in v] for n, v in self.events.items()},
                "lowest_z": round(min(self.low.values()), 4), "dynamic_bodies": len(self.low) + 1}

    def key_visibility(self):
        for ob, f, visible in sorted(self.vis, key=lambda v: v[1]):
            ob.hide_render = not visible
            ob.keyframe_insert("hide_render", frame=f)
        self.sc.frame_set(FIRST)


def build():
    t0 = time.time()
    clip = Clip()
    clip.plan()
    clip.build_truck()
    clip.ground()
    clip.shots_setup()
    clip.heavy_setup()
    clip.physics()
    clip.look()
    clip.bake()
    clip.blast()
    rep = clip.swaps_and_checks()
    clip.key_visibility()
    rep.update({"frames": NFRAMES, "first_frame": FIRST, "last_frame": LAST, "fps": FPS, "seconds": K["seconds"],
                "bake_s": clip.bake_s, "blasts": clip.blasts, "sun": clip.sun,
                "collision_meshes": len(clip.proxies), "build_s": round(time.time() - t0, 1)})
    os.makedirs(os.path.dirname(path(K["blend"])), exist_ok=True)
    with open(path(K["report"]), "w") as f:
        json.dump(rep, f, indent=2)
    for lib in list(bpy.data.libraries):
        bpy.data.libraries.remove(lib)
    bpy.ops.wm.save_as_mainfile(filepath=path(K["blend"]), copy=True, compress=False)
    rep["blend"] = K["blend"]
    if not KEEP:
        remove_scene(clip.sc)
    return rep


# ---------------------------------------------------------------- background render

JOB = os.path.join(ROOT, "tools", "clip_job.py")
LOG = os.path.join(ROOT, "out", "clip", "render.log")
STATUS = os.path.join(ROOT, "out", "clip", "job.json")


def render():
    p = NS.get("clip_job")
    if p is not None and p.poll() is None:
        return {"error": "the clip render is still running", "pid": p.pid}
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    logf = open(LOG, "a")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    args = [bpy.app.binary_path, "-b", "--factory-startup", path(K["blend"]), "--scene", K["scene"],
            "--python", JOB, "--"] + list(globals().get("JOB_ARGS", []))
    p = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, creationflags=flags)
    NS["clip_job"] = p
    NS["clip_started"] = time.time()
    return {"pid": p.pid, "log": os.path.relpath(LOG, ROOT)}


def status():
    p = NS.get("clip_job")
    st = json.load(open(STATUS)) if os.path.exists(STATUS) else None
    return {"running": p is not None and p.poll() is None, "exit": None if p is None else p.poll(),
            "elapsed_s": round(time.time() - NS.get("clip_started", time.time()), 1), "job": st}


if __name__ == "__main__":
    REPORT = {"build": build, "render": render, "status": status}[MODE]()
