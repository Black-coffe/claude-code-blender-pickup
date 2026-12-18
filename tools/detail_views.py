"""Fixed live-window views for before/after comparisons (contract detail_views).

VIEW = "<name>"   puts every 3D view at that view (Solid, Color: Texture). A view with an `action`
                   poses the truck at that action's `frame` (a number, or "end"); any other view
                   (and MODE = "rest") puts the rig back in its rest pose (tools/vehicle_rig.py).
SNAPSHOT = "<tag>" renders every view (offscreen viewport render, the live window capture comes
                   back black) to render/detail_<view>_<tag>.png, then leaves the live window at
                   VIEW (default: the first view).
MODE = "compare"   joins render/detail_<view>_before.png and _after.png side by side (before left)
                   into render/detail_<view>.png.
Sets REPORT.
"""
import importlib
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

importlib.reload(_contract)
C = _contract.load()
D = C["detail_views"]
VIEWS = D["views"]
VIEW = globals().get("VIEW") or next(iter(VIEWS))
SNAPSHOT = globals().get("SNAPSHOT")
MODE = globals().get("MODE", "view")


def areas():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                yield w, a


def rest():
    p = os.path.join(ROOT, "tools", "vehicle_rig.py")
    g = {"__name__": "__main__", "__file__": p, "MODE": "rest"}
    exec(compile(open(p, encoding="utf-8").read(), p, "exec"), g)


def pose(v):
    """Pose the truck for a view: its action at its frame, or the rest pose."""
    rest()
    act = bpy.data.actions.get(v.get("action") or "")
    if act is None:
        return None
    for slot in act.slots:
        ob = bpy.data.objects.get(slot.name_display)
        if ob is not None:
            ad = ob.animation_data or ob.animation_data_create()
            ad.action = act
            ad.action_slot = slot
    f = v.get("frame", "end")
    frame = int(act.frame_end) if f == "end" else int(f)
    bpy.context.scene.frame_set(frame)
    return [act.name, frame]


def set_view(name):
    v = VIEWS[name]
    pose(v)
    az, el = math.radians(v["azimuth"]), math.radians(v["elevation"])
    n = 0
    for _, a in areas():
        sp = a.spaces.active
        sp.shading.type = "SOLID"
        sp.shading.color_type = "TEXTURE"
        sp.lens = v["lens"]
        r3 = sp.region_3d
        r3.view_perspective = "PERSP"
        r3.view_rotation = Euler((math.pi / 2 - el, 0.0, az), "XYZ").to_quaternion()
        r3.view_location = Vector(v["target"])
        r3.view_distance = v["distance"]
        n += 1
    return n


def path(view, tag=None):
    return os.path.join(ROOT, "render", f"detail_{view}" + (f"_{tag}" if tag else "") + ".png")


def snapshot(tag):
    sc = bpy.context.scene
    out = {}
    w, a = next(areas())
    reg = next(r for r in a.regions if r.type == "WINDOW")
    old = sc.render.filepath
    for name in VIEWS:
        set_view(name)
        with bpy.context.temp_override(window=w, area=a, region=reg):
            sc.render.filepath = path(name, tag)
            bpy.ops.render.opengl(write_still=True, view_context=True)
        out[name] = sc.render.filepath
    sc.render.filepath = old
    rest()
    return out


def load(p):
    img = bpy.data.images.load(p, check_existing=False)
    px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    arr = px.reshape(img.size[1], img.size[0], 4)
    bpy.data.images.remove(img)
    return arr


def compare():
    out = {}
    for name in VIEWS:
        a, b = path(name, "before"), path(name, "after")
        if not (os.path.exists(a) and os.path.exists(b)):
            out[name] = "missing"
            continue
        A, B = load(a), load(b)
        h = max(A.shape[0], B.shape[0])
        gap = np.empty((h, D["gap_px"], 4), dtype=np.float32)
        gap[:] = D["gap_color"]
        pad = lambda X: np.concatenate([X, np.zeros((h - X.shape[0], X.shape[1], 4), np.float32)]) if X.shape[0] < h else X
        J = np.concatenate([pad(A), gap, pad(B)], axis=1)
        img = bpy.data.images.new(f"detail_{name}", J.shape[1], J.shape[0], alpha=True)
        img.pixels.foreach_set(J.ravel())
        img.filepath_raw = path(name)
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        out[name] = path(name)
    return out


if MODE == "compare":
    REPORT = compare()
elif MODE == "rest":
    rest()
    REPORT = {"rest": True}
else:
    REPORT = {}
    if SNAPSHOT:
        REPORT["snapshots"] = snapshot(SNAPSHOT)
    REPORT["views"] = set_view(VIEW)
    REPORT["view"] = VIEW
