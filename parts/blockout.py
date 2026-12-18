"""Grey blockout of the 4x4 pickup, built entirely from contract.yaml.

Run from disk inside Blender (see CLAUDE.md). Rebuilds the `blockout` collection from
scratch on every run; touches nothing else in the scene. Sets REPORT (a dict) with the
measured dimensions next to the contract values.
"""
import importlib
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _contract  # noqa: E402

importlib.reload(_contract)

C = _contract.load()
D = C["dimensions"]
B = C["blockout"]
random.seed(C["meta"]["seed"])  # no randomness yet; seeded so later additions stay deterministic


# ---------------------------------------------------------------- layout (all derived)
L, W, H = D["overall_length"], D["overall_width"], D["overall_height"]
WB, TRACK = D["wheelbase"], D["track"]
R, WW = D["wheel_diameter"] / 2, D["wheel_width"]
FRONT_OVERHANG = L - WB - D["rear_overhang"]
Y_FRONT_AXLE, Y_REAR_AXLE = -WB / 2, WB / 2          # forward = -Y
Y_FRONT = Y_FRONT_AXLE - FRONT_OVERHANG
Y_REAR = Y_REAR_AXLE + D["rear_overhang"]

BED_OUTER_LEN = D["bed_inner_length"] + 2 * B["bed_wall_thickness"]
Y_BED_FRONT = Y_REAR - BED_OUTER_LEN
Y_CAB_REAR = Y_BED_FRONT - B["cab_bed_gap"]
Y_CAB_FRONT = Y_CAB_REAR - B["cab_length"]
Z_BED_FLOOR = B["beltline"] - D["bed_depth"]


# ---------------------------------------------------------------- helpers
def reset_collection(name):
    old = bpy.data.collections.get(name)
    if old:
        for ob in list(old.all_objects):
            data = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if data is not None and data.users == 0:
                bpy.data.meshes.remove(data)
        bpy.data.collections.remove(old)
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    return coll


def grey_material():
    mat = bpy.data.materials.get(B["material"]) or bpy.data.materials.new(B["material"])
    mat.diffuse_color = B["color"]
    if mat.node_tree is None:  # Blender < 5 creates materials without nodes
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = B["color"]
    return mat


def new_object(name, bm, location, coll, mat):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    if mat:
        me.materials.append(mat)
    coll.objects.link(ob)
    return ob


def box(name, x0, x1, y0, y1, z0, z1, coll, mat):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=bm.verts)
    centre = Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return new_object(name, bm, centre, coll, mat)


def cylinder_x(name, radius, length, centre, coll, mat):
    """Cylinder whose axis runs along X (wheels, axle tubes, arch cutters)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=B["wheel_segments"],
                          radius1=radius, radius2=radius, depth=length)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(1.5707963267948966, 3, "Y"))
    return new_object(name, bm, centre, coll, mat)


def apply_booleans(ob, cutters):
    for i, cutter in enumerate(cutters):
        mod = ob.modifiers.new(f"cut{i}", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cutter
    dg = bpy.context.evaluated_depsgraph_get()
    baked = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = baked
    baked.name = ob.name
    bpy.data.meshes.remove(old)


# ---------------------------------------------------------------- build
def build():
    coll = reset_collection(B["collection"])
    mat = grey_material()
    hx = W / 2

    hood = box("hood", -hx, hx, Y_FRONT, Y_CAB_FRONT, B["body_bottom"], B["hood_top"], coll, mat)
    box("cab_lower", -hx, hx, Y_CAB_FRONT, Y_CAB_REAR, B["body_bottom"], B["beltline"], coll, mat)

    # greenhouse: box whose roof is pulled in for windshield/backlight rake and tumblehome
    gx = hx - B["greenhouse_inset"]
    gh = box("greenhouse", -gx, gx, Y_CAB_FRONT, Y_CAB_REAR, B["beltline"], H, coll, mat)
    bm = bmesh.new()
    bm.from_mesh(gh.data)
    for v in bm.verts:
        if v.co.z > 0:  # roof verts (mesh is centred on the object)
            v.co.y += B["windshield_rake"] if v.co.y < 0 else -B["backlight_rake"]
            v.co.x -= B["greenhouse_top_inset"] if v.co.x > 0 else -B["greenhouse_top_inset"]
    bm.to_mesh(gh.data)
    bm.free()

    bed = box("bed", -hx, hx, Y_BED_FRONT, Y_REAR, B["body_bottom"], B["beltline"], coll, mat)
    ix, wt = D["bed_inner_width"] / 2, B["bed_wall_thickness"]
    tub = box("_cut_bed_tub", -ix, ix, Y_BED_FRONT + wt, Y_REAR - wt, Z_BED_FLOOR, H, coll, None)

    arch_r = R + B["arch_clearance"]
    arches = [cylinder_x(f"_cut_arch_{tag}", arch_r, 2 * W, (0, y, R), coll, None)
              for tag, y in (("front", Y_FRONT_AXLE), ("rear", Y_REAR_AXLE))]
    body = {"hood": hood, "bed": bed}
    for part in B["arch_parts"]:
        apply_booleans(body[part], arches)
    apply_booleans(bed, [tub])
    for cutter in arches + [tub]:
        data = cutter.data
        bpy.data.objects.remove(cutter, do_unlink=True)
        bpy.data.meshes.remove(data)

    for tag, y in (("F", Y_FRONT_AXLE), ("R", Y_REAR_AXLE)):
        for side, x in (("L", -TRACK / 2), ("R", TRACK / 2)):
            cylinder_x(f"wheel_{tag}{side}", R, WW, (x, y, R), coll, mat)
        cylinder_x(f"axle_{tag}", B["axle_tube_radius"], TRACK, (0, y, R), coll, mat)
        dl, dw = B["diff_length"] / 2, B["diff_width"] / 2
        box(f"diff_{tag}", -dw, dw, y - dl, y + dl,
            D["ground_clearance"], D["ground_clearance"] + B["diff_height"], coll, mat)

    rx, rw = B["frame_rail_spacing"] / 2, B["frame_rail_width"] / 2
    z0 = B["frame_rail_bottom"]
    for side, x in (("L", -rx), ("R", rx)):
        box(f"frame_rail_{side}", x - rw, x + rw, Y_FRONT, Y_REAR, z0, z0 + B["frame_rail_height"], coll, mat)
    return coll


# ---------------------------------------------------------------- measure
def world_bounds(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for ob in objs:
        ev = ob.evaluated_get(dg)
        pts += [ev.matrix_world @ v.co for v in ev.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def measure(coll):
    objs = list(coll.objects)
    wheels = {o.name: o for o in objs if o.name.startswith("wheel_")}
    lo, hi = world_bounds(objs)
    wlo, whi = world_bounds([wheels["wheel_FL"]])
    non_wheel_lo, _ = world_bounds([o for o in objs if not o.name.startswith("wheel_")])
    measured = {
        "overall_length": hi.y - lo.y,
        "overall_width": hi.x - lo.x,
        "overall_height": hi.z - lo.z,
        "wheelbase": wheels["wheel_RL"].location.y - wheels["wheel_FL"].location.y,
        "track": wheels["wheel_FR"].location.x - wheels["wheel_FL"].location.x,
        "wheel_diameter": whi.z - wlo.z,
        "wheel_width": whi.x - wlo.x,
        "ground_clearance": non_wheel_lo.z - lo.z,
    }
    tol = C["meta"]["tolerance"]
    rows = {k: {"contract": D[k], "measured": round(v, 4), "ok": abs(v - D[k]) <= tol}
            for k, v in measured.items()}
    return {
        "bbox_min": [round(c, 4) for c in lo], "bbox_max": [round(c, 4) for c in hi],
        "objects": sorted(o.name for o in objs),
        "checks": rows, "all_ok": all(r["ok"] for r in rows.values()),
    }


if __name__ == "__main__":
    REPORT = measure(build())
