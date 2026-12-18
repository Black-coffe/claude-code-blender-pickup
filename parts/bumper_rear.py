"""Rear bumper: box beam with rounded chamfered edges, under the bed's rear end. Bolt line on its front face (frame ends)."""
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

PART = "bumper_rear"
C = _contract.load()
L = _layout.Layout(C)
B = C["bumper"]


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(C["body"]["material"], C["body"]["color"])
    yb, zb, zt = L.y_bumper_rear_front, B["rear_bottom"], B["rear_top"]
    yo = L.y_rear
    box = (-L.side_x, L.side_x, min(yb, yo), max(yb, yo), zb, zt)

    def make_bm(state):  # chamfered inside damaged_box, so finished with bevel=False
        # base edge length in every state: the hollow broken beam already doubles its faces
        return _damage.damaged_box(_mesh.Shell(bmesh.new()), C, "bumper_rear_beam", state, box,
                                   L.edge, B["chamfer"], (0, 1, 0))

    _damage.build_states("bumper_rear_beam", make_bm, coll, mat, "bumper_rear_bolts", (0, yb, (zb + zt) / 2),
                         (1, 0, 0), "bolt", C, {"mounts_on": "frame"}, bevel=False)
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
