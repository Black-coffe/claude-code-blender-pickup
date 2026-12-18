"""Playblasts of the rig's actions (contract `playblast`). Run from disk inside the live Blender
session after tools/vehicle_rig.py. Sets REPORT.

Each action gets one static camera (playblast.views: azimuth / elevation per action family),
fitted exactly to the world bounding-box corners of every visible truck mesh, sampled over the
action; families in playblast.follow get a camera fitted at the first frame and carried by
truck_root instead. The 3D view is put in that camera's view, Solid shading with Texture colour, overlays
reduced to the floor grid (no empties, origins or outlines).

MODE = "render": offscreen viewport render of each action to render/motion_<action>.mp4
                 (the live window capture comes back black, so nothing is grabbed from screen)
MODE = "live":   plays the same shots one after the other in the live window (timer-driven,
                 the call returns at once); REPORT lists the queue. Ends on the rest pose.
ACTIONS = list of action names (default: every rig action, doors first).
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
P, M = C["playblast"], C["motion"]
MODE = globals().get("MODE", "render")
ORDER = ["door_front_L", "door_front_R", "door_rear_L", "door_rear_R", "tailgate"]


def default_actions():
    names = [f"{d}_{v}" for d in ORDER for v in ("open", "close")]
    names += ["drive", "brake", "steer_left", "steer_right"]
    return [n for n in names if n in bpy.data.actions]


def family(name):
    for d in ORDER:
        if name.startswith(d + "_"):
            return d
    return "steer" if name.startswith("steer") else name


def chain(ob):
    if ob.parent is None:
        return ob.matrix_basis.copy()
    return chain(ob.parent) @ ob.matrix_parent_inverse @ ob.matrix_basis


def rig_tool(mode):
    p = os.path.join(ROOT, "tools", "vehicle_rig.py")
    g = {"__name__": "__main__", "__file__": p, "MODE": mode}
    exec(compile(open(p, encoding="utf-8").read(), p, "exec"), g)


def assign(act):
    for slot in act.slots:
        ob = bpy.data.objects.get(slot.name_display)
        if ob is not None:
            ad = ob.animation_data or ob.animation_data_create()
            ad.action, ad.action_slot = act, slot


def visible_meshes():
    parts = set(C["assembly"]["parts"]) - {"blockout"}
    return [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_viewport
            and any(c.name in parts for c in o.users_collection)]


def camera_for(act):
    """Static camera fitted to the truck over the whole action."""
    sc = bpy.context.scene
    obs = visible_meshes()
    pts = []
    f0, f1 = int(act.frame_start), int(act.frame_end)
    follow = family(act.name) in P["follow"]
    root = bpy.data.objects[M["root"]]
    samples = [f0] if follow else sorted(set(list(range(f0, f1 + 1, int(P["sample_step"]))) + [f1]))
    for f in samples:
        sc.frame_set(f)
        for o in obs:
            mw = chain(o)
            pts += [mw @ Vector(c) for c in o.bound_box]
    lo = Vector((min(p[i] for p in pts) for i in range(3)))
    hi = Vector((max(p[i] for p in pts) for i in range(3)))
    centre = (lo + hi) / 2
    az, el = (math.radians(a) for a in P["views"][family(act.name)])
    back = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))  # centre -> camera
    right = Vector((0, 0, 1)).cross(back).normalized()
    up = back.cross(right)
    w, h = P["resolution"]
    sensor = 36.0
    tx = sensor / 2 / P["lens"] / P["margin"]       # sensor fit horizontal
    ty = tx * h / w
    d = 0.0
    for p in pts:  # camera at centre + back * d: |x| <= tx * depth, |y| <= ty * depth
        r = p - centre
        depth_off = r.dot(back)
        d = max(d, abs(r.dot(right)) / tx + depth_off, abs(r.dot(up)) / ty + depth_off)
    coll = bpy.data.collections.get(P["collection"])
    if coll is None:
        coll = bpy.data.collections.new(P["collection"])
        sc.collection.children.link(coll)
    cam = bpy.data.objects.get("playblast_cam")
    if cam is None:
        cam = bpy.data.objects.new("playblast_cam", bpy.data.cameras.new("playblast_cam"))
        coll.objects.link(cam)
    cam.data.lens, cam.data.sensor_width, cam.data.sensor_fit = P["lens"], sensor, "HORIZONTAL"
    cam.data.clip_end = 10 * d
    world = Matrix.Translation(centre + back * d) @ Matrix((right, up, back)).transposed().to_4x4()
    if follow:  # fitted at the first frame (root at rest), then carried by the root
        cam.parent = root
        cam.matrix_parent_inverse = Matrix.Identity(4)
        cam.matrix_basis = chain(root).inverted() @ world
    else:
        cam.parent = None
        cam.matrix_basis = world
    sc.camera = cam
    return cam


def view3d():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                return w, a, next(r for r in a.regions if r.type == "WINDOW")
    return None


OVERLAY = {"show_extras": False, "show_floor": True, "show_axis_x": True, "show_axis_y": True,
           "show_object_origins": False, "show_relationship_lines": False, "show_outline_selected": False,
           "show_cursor": False, "show_text": False, "show_stats": False, "show_bones": False,
           "show_overlays": True}


def setup_view(space):
    """Solid / Texture, reduced overlays, camera view; returns the old settings."""
    old = {"overlay": {k: getattr(space.overlay, k) for k in OVERLAY},
           "shading": (space.shading.type, space.shading.color_type),
           "persp": space.region_3d.view_perspective}
    for k, v in OVERLAY.items():
        setattr(space.overlay, k, v)
    space.shading.type, space.shading.color_type = "SOLID", "TEXTURE"
    space.region_3d.view_perspective = "CAMERA"
    space.region_3d.view_camera_zoom = 0.0
    space.region_3d.view_camera_offset = (0.0, 0.0)
    return old


def restore_view(space, old):
    for k, v in old["overlay"].items():
        setattr(space.overlay, k, v)
    space.shading.type, space.shading.color_type = old["shading"]
    space.region_3d.view_perspective = old["persp"]


def remove_camera():
    cam = bpy.data.objects.get("playblast_cam")
    if cam:
        data = cam.data
        bpy.data.objects.remove(cam)
        bpy.data.cameras.remove(data)
    coll = bpy.data.collections.get(P["collection"])
    if coll and not coll.objects:
        bpy.data.collections.remove(coll)


def render(actions):
    sc = bpy.context.scene
    r = sc.render
    win, area, reg = view3d()
    space = area.spaces.active
    keep = {"fs": sc.frame_start, "fe": sc.frame_end, "fc": sc.frame_current, "path": r.filepath,
            "res": (r.resolution_x, r.resolution_y, r.resolution_percentage), "cam": sc.camera,
            "fmt": r.image_settings.file_format,
            "media": getattr(r.image_settings, "media_type", None)}
    old = setup_view(space)
    r.resolution_x, r.resolution_y = P["resolution"]
    r.resolution_percentage = 100
    if keep["media"] is not None:
        r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"
    r.ffmpeg.constant_rate_factor = "HIGH"
    out = {}
    try:
        for name in actions:
            act = bpy.data.actions[name]
            rig_tool("rest")
            assign(act)
            camera_for(act)
            sc.frame_start, sc.frame_end = int(act.frame_start), int(act.frame_end)
            path = os.path.join(ROOT, "render", f"motion_{name}.mp4")
            if os.path.exists(path):
                os.remove(path)
            r.filepath = path
            with bpy.context.temp_override(window=win, area=area, region=reg):
                bpy.ops.render.opengl(animation=True, view_context=True)
            out[name] = {"file": os.path.relpath(path, ROOT), "frames": sc.frame_end - sc.frame_start + 1,
                         "bytes": os.path.getsize(path) if os.path.exists(path) else 0}
    finally:
        rig_tool("rest")
        if keep["media"] is not None:
            r.image_settings.media_type = keep["media"]
        r.image_settings.file_format = keep["fmt"]
        sc.frame_start, sc.frame_end = keep["fs"], keep["fe"]
        r.filepath = keep["path"]
        r.resolution_x, r.resolution_y, r.resolution_percentage = keep["res"]
        sc.camera = keep["cam"]
        restore_view(space, old)
        remove_camera()
        sc.frame_set(keep["fc"])
    return out


def live(actions):
    """Timer-driven playback in the live window: action after action, real time."""
    sc = bpy.context.scene
    win, area, reg = view3d()
    space = area.spaces.active
    fps = sc.render.fps
    queue = list(actions)
    st = {"i": -1, "f": 0, "hold": 0, "old": setup_view(space), "cam": sc.camera, "log": []}
    hold_frames = int(round(P["hold_s"] * fps))

    def start_next():
        st["i"] += 1
        if st["i"] >= len(queue):
            return False
        act = bpy.data.actions[queue[st["i"]]]
        rig_tool("rest")
        assign(act)
        camera_for(act)
        space.region_3d.view_perspective = "CAMERA"
        sc.frame_start, sc.frame_end = int(act.frame_start), int(act.frame_end)
        st["f"], st["hold"] = int(act.frame_start), 0
        sc.frame_set(st["f"])
        st["log"].append(act.name)
        return True

    def tick():
        try:
            act = bpy.data.actions[queue[st["i"]]]
            if st["f"] < int(act.frame_end):
                st["f"] += 1
                sc.frame_set(st["f"])
            elif st["hold"] < hold_frames:
                st["hold"] += 1
            elif not start_next():
                rig_tool("rest")
                sc.camera = st["cam"]
                restore_view(space, st["old"])
                remove_camera()
                bpy.app.driver_namespace["playblast_live"] = {"done": True, "played": st["log"]}
                return None
            area.tag_redraw()
            return 1.0 / fps
        except Exception as e:  # never leave a timer running on an error
            bpy.app.driver_namespace["playblast_live"] = {"error": repr(e), "played": st["log"]}
            return None

    bpy.app.driver_namespace["playblast_live"] = {"done": False}
    start_next()
    bpy.app.timers.register(tick, first_interval=1.0 / fps)
    total = sum(int(bpy.data.actions[n].frame_end - bpy.data.actions[n].frame_start + 1) + hold_frames
                for n in queue)
    return {"queue": queue, "seconds": round(total / fps, 1)}


if __name__ == "__main__":
    acts = globals().get("ACTIONS") or default_actions()
    REPORT = render(acts) if MODE == "render" else live(acts)
