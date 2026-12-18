"""Axles: front and rear solid axles (a set of two like pieces). Each: axle tube from brake
disc to brake disc, hub flanges at the ends, chamfered diff housing whose bottom sits at the
ground clearance, and a pinion snout pointing to the middle of the truck. Bolt line = the
axle's own line (local Z = +X); mounts on the chassis frame. The front axle also carries the
two steering kingpins (hinge empties kingpin_FL / kingpin_FR, vertical axis at
steering.kingpin_x) that the front wheel hubs mount on."""
import importlib
import os
import sys

import bmesh

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
import _contract  # noqa: E402
import _layout  # noqa: E402
import _mesh  # noqa: E402

for _m in (_contract, _layout, _mesh):
    importlib.reload(_m)

PART = "axles"
C = _contract.load()
L = _layout.Layout(C)
A, W, D = C["axles"], C["wheel"], C["dimensions"]


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(A["material"], A["color"])
    g, n, z = L.gap, A["tube_sides"], L.R
    # tube ends just short of the brake disc's inner face
    xe = D["track"] / 2 + W["brake_disc_offset"] - W["brake_disc_thickness"] - g
    for tag, y, toward in (("front", L.y_front_axle, 1), ("rear", L.y_rear_axle, -1)):
        bm = bmesh.new()
        _mesh.tube(_mesh.Shell(bm), [(-xe, y, z), (xe, y, z)], A["tube_radius"], n)
        for sg in (-1, 1):
            x1 = sg * xe
            x0 = x1 - sg * A["flange_length"]
            _mesh.tube(_mesh.Shell(bm), [(x0, y, z), (x1, y, z)], A["flange_radius"], n, chamfer=A["end_chamfer"])
        dl, dw = A["diff_length"] / 2, A["diff_width"] / 2
        z0 = D["ground_clearance"]
        _mesh.box(_mesh.Shell(bm), -dw, dw, y - dl, y + dl, z0, z0 + A["diff_height"], L.edge)
        y_p = y + toward * (dl + A["pinion_length"])
        _mesh.tube(_mesh.Shell(bm), [(0, y, z), (0, y_p, z)], A["pinion_radius"], n, chamfer=A["end_chamfer"])
        name = f"axle_{tag}"
        _mesh.finish(name, bm, coll, mat, f"{name}_bolts", (0, y, z), (1, 0, 0), "bolt", C,
                     {"mounts_on": "chassis_frame"}, bevel=A["diff_bevel"])
    # steering kingpins at the front axle ends: vertical hinges the front wheel hubs mount on
    kx = C["steering"]["kingpin_x"]
    for side, sg in (("L", -1), ("R", 1)):
        _mesh.attach_empty(f"kingpin_F{side}", "axle_front", coll, (sg * kx, L.y_front_axle, z), (0, 0, 1),
                           "hinge", C["body"]["attach_display_size"], {"mounts_on": "axle_front"})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
