"""Bull bar (add-on): hoop with two uprights, crossbar, headlight guard wings, bolt plates on
the front bumper face. Its front tube surface sits exactly addons.bull_bar.protrusion ahead
of the body. Bolt line along X across the bumper face."""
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

PART = "bull_bar"
C = _contract.load()
L = _layout.Layout(C)
AD = C["addons"]
B = AD["bull_bar"]


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(AD["material"], AD["color"])
    bm = bmesh.new()
    r, sides = B["tube_radius"], B["tube_sides"]
    tube = lambda pts: _mesh.tube(_mesh.Shell(bm), _mesh.fillet(pts, B["bend_radius"], B["bend_steps"]), r, sides)
    y_b = L.y_front + AD["embed"]                 # tube ends inside the bumper
    y_c = L.y_front - B["protrusion"] + r         # centre plane of the bar
    ux, wx, zm, zt = B["upright_x"], B["wing_x"], B["mount_z"], B["top_z"] - r

    # main hoop: bumper -> forward -> up -> across -> down -> back to the bumper
    tube([(-ux, y_b, zm), (-ux, y_c, zm), (-ux, y_c, zt), (ux, y_c, zt), (ux, y_c, zm), (ux, y_b, zm)])
    tube([(-ux, y_c, B["crossbar_z"]), (ux, y_c, B["crossbar_z"])])
    for sg in (-1, 1):  # headlight guards: out from the upright, down, back to the bumper
        tube([(sg * ux, y_c, B["wing_z"]), (sg * wx, y_c, B["wing_z"]), (sg * wx, y_c, zm), (sg * wx, y_b, zm)])

    # bolt plates where the legs meet the bumper
    h, t = B["mount_plate_size"] / 2, B["mount_plate_thickness"]
    for x in (-wx, -ux, ux, wx):
        _mesh.box(_mesh.Shell(bm), x - h, x + h, L.y_front - t, L.y_front + AD["embed"], zm - h, zm + h, L.edge)

    _mesh.finish("bull_bar", bm, coll, mat, "bull_bar_bolts", (0, L.y_front, zm), (1, 0, 0), "bolt", C,
                 {"mounts_on": "bumper_front_beam"})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
