"""Chassis: ladder frame (two rails, crossmembers), fuel tank outboard of the left rail,
exhaust (bent tube from the engine bay, muffler, rises over the rear axle) on the right.
The frame is the truck's root: the body, bumpers and axles mount on it. Its bolt empty sits
on the ground origin (bolt line = up)."""
import importlib
import os
import sys

import bmesh
from mathutils import Vector

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
import _contract  # noqa: E402
import _layout  # noqa: E402
import _mesh  # noqa: E402

for _m in (_contract, _layout, _mesh):
    importlib.reload(_m)

PART = "chassis"
C = _contract.load()
L = _layout.Layout(C)
K, B = C["chassis"], C["blockout"]


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(K["material"], K["color"])
    bm = bmesh.new()
    S = lambda **kw: _mesh.Shell(bm, **kw)
    e, g = L.edge, L.gap

    # rails: under the body floor, from the front bumper's back face to the rear bumper's front face
    rx, rw = B["frame_rail_spacing"] / 2, B["frame_rail_width"] / 2
    zt = L.z0 - g
    zb = zt - K["rail_height"]
    y0, y1 = L.y_bumper_front_back, L.y_bumper_rear_front
    for sg in (-1, 1):
        _mesh.box(S(), sg * rx - rw, sg * rx + rw, y0, y1, zb, zt, e)
    cw, ch = K["crossmember_width"] / 2, K["crossmember_height"]
    for y in K["crossmember_y"]:  # ends sink a gap into the rails (no coincident faces)
        _mesh.box(S(), -rx + rw - g, rx - rw + g, y - cw, y + cw, zt - ch, zt - g, e)

    # fuel tank
    (tx0, tx1), (ty0, ty1), (tz0, tz1) = K["tank_x"], K["tank_y"], K["tank_z"]
    _mesh.box(S(), tx0, tx1, ty0, ty1, tz0, tz1, e)

    # exhaust: bent pipe through the muffler, rounded ends
    x, r = K["exhaust_x"], K["exhaust_radius"]
    path = [(x, y, z) for y, z in zip(K["exhaust_path_y"], K["exhaust_path_z"])]
    path = _mesh.fillet(path, K["bend_radius"], K["bend_steps"])
    _mesh.tube(S(), path, r, K["tube_sides"], chamfer=K["exhaust_end_chamfer"])
    my0, my1 = K["muffler_y"]
    zm = K["exhaust_path_z"][1]  # muffler sits on the low run
    _mesh.tube(S(), [(x, my0, zm), (x, my1, zm)], K["muffler_radius"], K["muffler_sides"],
               chamfer=K["muffler_end_chamfer"])

    _mesh.finish("chassis_frame", bm, coll, mat, "chassis_root", (0, 0, 0), (0, 0, 1), "bolt", C,
                 {"mounts_on": "ground"})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
