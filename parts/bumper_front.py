"""Front bumper: box beam with rounded chamfered edges, narrower than the body (its ends stop
inboard of the front tyres) and high off the ground (approach angle), so the truck reads as a
4x4 from the front. Bolt line on its back face (frame horns)."""
import importlib
import os
import sys

import bmesh

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
import _contract  # noqa: E402
import _damage  # noqa: E402
import _layout  # noqa: E402
import _mesh  # noqa: E402

for _m in (_contract, _layout, _mesh, _damage):
    importlib.reload(_m)

PART = "bumper_front"
C = _contract.load()
L = _layout.Layout(C)
B = C["bumper"]


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(C["body"]["material"], C["body"]["color"])
    yb, zb, zt = L.y_bumper_front_back, B["front_bottom"], B["front_top"]
    yo = L.y_front
    hw = B["front_half_width"]  # ends inboard of the tyres: the wheels show beside it from the front
    box = (-hw, hw, min(yb, yo), max(yb, yo), zb, zt)

    def make_bm(state):  # chamfered inside damaged_box, so finished with bevel=False
        # base edge length in every state: the hollow broken beam already doubles its faces
        return _damage.damaged_box(_mesh.Shell(bmesh.new()), C, "bumper_front_beam", state, box,
                                   L.edge, B["chamfer"], (0, -1, 0))

    _damage.build_states("bumper_front_beam", make_bm, coll, mat, "bumper_front_bolts", (0, yb, (zb + zt) / 2),
                         (1, 0, 0), "bolt", C, {"mounts_on": "frame"}, bevel=False)
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
