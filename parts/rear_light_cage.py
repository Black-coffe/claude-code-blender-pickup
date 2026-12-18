"""Rear light cages (add-on), left and right: a tail lamp on the rear face of each bed side and a
tube guard around it with vertical bars across the lens. The guard's rear surface sits exactly
addons.rear_light_cage.protrusion behind the body. Bolt line along Y into the bed side."""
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

PART = "rear_light_cage"
C = _contract.load()
L = _layout.Layout(C)
AD = C["addons"]
R = AD["rear_light_cage"]
BAR, LAMP = 0, 1


def build():
    coll = _mesh.reset_collection(PART)
    mats = [_mesh.material(AD["material"], AD["color"]), _mesh.material(R["material_lamp"], R["color_lamp"])]
    r, sides, m = R["tube_radius"], R["tube_sides"], R["margin"]
    y_b = L.y_rear - AD["embed"]
    y_c = L.y_rear + R["protrusion"] - r
    (lx0, lx1), (lz0, lz1) = R["lamp_x"], R["lamp_z"]
    for side, sg in (("L", -1), ("R", 1)):
        bm = bmesh.new()
        tube = lambda pts: _mesh.tube(_mesh.Shell(bm, BAR), _mesh.fillet(pts, R["bend_radius"], R["bend_steps"]), r, sides)
        xi, xo = sg * (lx0 - m), sg * (lx1 + m)
        zb, zt = lz0 - m, lz1 + m
        # guard: body -> back -> outboard -> down -> inboard -> forward into the body
        tube([(xi, y_b, zt), (xi, y_c, zt), (xo, y_c, zt), (xo, y_c, zb), (xi, y_c, zb), (xi, y_b, zb)])
        n = R["bars"]
        for k in range(1, n + 1):
            x = xi + (xo - xi) * k / (n + 1)
            tube([(x, y_c, zt), (x, y_c, zb)])
        x0, x1 = sorted((sg * lx0, sg * lx1))
        _mesh.box(_mesh.Shell(bm, LAMP), x0, x1, y_b, L.y_rear + R["lamp_depth"], lz0, lz1, L.edge)
        name = f"rear_light_cage_{side}"
        _mesh.finish(name, bm, coll, mats, f"{name}_bolts", (sg * (lx0 + lx1) / 2, L.y_rear, (lz0 + lz1) / 2),
                     (0, 1, 0), "bolt", C, {"mounts_on": "body"})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
