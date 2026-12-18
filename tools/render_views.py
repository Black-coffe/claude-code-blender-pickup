"""Render a part's collection from the side, front and 3/4 into render/.

Run from disk inside Blender. Writes render/<collection>_{side,front,3q}.png and, for the
side view, render/<collection>_side.json with the exact pixel positions of the contract
features (wheel centres, wheel diameter, silhouette extents) for measurement.
Settings come from contract.yaml `render:`. Set PART before exec to pick the collection.
"""
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
RC = C["render"]
PART = globals().get("PART", C["blockout"]["collection"])
OUT_DIR = os.path.join(ROOT, "render")


def reset_rig():
    old = bpy.data.collections.get(RC["collection"])
    if old:
        for ob in list(old.all_objects):
            data = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if data is not None and data.users == 0:
                bpy.data.cameras.remove(data)
        bpy.data.collections.remove(old)
    coll = bpy.data.collections.new(RC["collection"])
    bpy.context.scene.collection.children.link(coll)
    return coll


def bounds(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = [o.evaluated_get(dg).matrix_world @ v.co for o in objs for v in o.evaluated_get(dg).data.vertices]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


def camera(name, coll, location, target, ortho_scale=None, lens=None):
    cam = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho_scale
    else:
        cam.lens = lens
    ob = bpy.data.objects.new(name, cam)
    ob.location = location
    ob.rotation_euler = (target - location).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(ob)
    return ob


def setup_scene():
    sc = bpy.context.scene
    sc.render.engine = RC["engine"]
    sc.render.resolution_x, sc.render.resolution_y = RC["resolution_x"], RC["resolution_y"]
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.background_type = "VIEWPORT"
    sh.background_color = RC["background"]
    if sc.world is None:  # final Workbench renders take the background from the World colour
        sc.world = bpy.data.worlds.new("World")
    sc.world.color = RC["background"]
    sc.view_settings.view_transform = "Standard"  # keep the white background exactly white
    return sc


def render(sc, cam, name):
    sc.camera = cam
    path = os.path.join(OUT_DIR, f"{PART}_{name}.png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def px(sc, cam, p):
    v = world_to_camera_view(sc, cam, Vector(p))
    return [v.x * sc.render.resolution_x, (1 - v.y) * sc.render.resolution_y]  # image coords, y down


def main():
    sc = setup_scene()
    rig = reset_rig()
    objs = list(bpy.data.collections[PART].objects)
    lo, hi = bounds(objs)
    centre = (lo + hi) / 2
    size = hi - lo
    aspect = RC["resolution_x"] / RC["resolution_y"]
    d, m = RC["camera_distance"], RC["margin"]

    side_scale = max(size.y, size.z * aspect) * m
    side = camera("cam_side", rig, centre + Vector((d, 0, 0)), centre, ortho_scale=side_scale)
    front_scale = max(size.x, size.z * aspect) * m
    front = camera("cam_front", rig, centre + Vector((0, -d, 0)), centre, ortho_scale=front_scale)

    az, el = math.radians(RC["three_quarter_azimuth_deg"]), math.radians(RC["three_quarter_elevation_deg"])
    lens = RC["three_quarter_lens_mm"]
    direction = Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))
    q3 = camera("cam_3q", rig, centre + direction * d, centre, lens=lens)
    corners = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    dist = d
    for _ in range(RC["fit_iterations"]):  # pull/push the camera until the box fills frame/margin
        q3.location = centre + direction * dist
        bpy.context.view_layer.update()
        spread = max(max(abs(c - 0.5) for c in world_to_camera_view(sc, q3, p)[:2]) for p in corners) * 2
        dist *= spread * m

    files = {n: render(sc, c, n) for n, c in (("side", side), ("front", front), ("3q", q3))}

    # exact pixel positions of contract features in the side view
    wheels = {o.name: o for o in objs if o.name.startswith("wheel_")}
    D = C["dimensions"]
    r = D["wheel_diameter"] / 2
    # the side camera sees the +X wheels
    wf, wr = wheels["wheel_FR"].matrix_world.translation, wheels["wheel_RR"].matrix_world.translation
    truth = {
        "ortho_scale": side_scale,
        "px_per_m": RC["resolution_x"] / side_scale,
        "wheel_front_centre_px": px(sc, side, wf),
        "wheel_rear_centre_px": px(sc, side, wr),
        "wheel_front_top_px": px(sc, side, wf + Vector((0, 0, r))),
        "wheel_front_bottom_px": px(sc, side, wf - Vector((0, 0, r))),
        "silhouette_front_px": px(sc, side, Vector((hi.x, lo.y, centre.z))),
        "silhouette_rear_px": px(sc, side, Vector((hi.x, hi.y, centre.z))),
        "silhouette_top_px": px(sc, side, Vector((hi.x, centre.y, hi.z))),
        "silhouette_bottom_px": px(sc, side, Vector((hi.x, centre.y, lo.z))),
        "contract": {k: D[k] for k in ("wheelbase", "wheel_diameter", "overall_length", "overall_height")},
    }
    with open(os.path.join(OUT_DIR, f"{PART}_side.json"), "w") as f:
        json.dump(truth, f, indent=2)
    return {"files": files, "side_truth": truth}


if __name__ == "__main__":
    REPORT = main()
