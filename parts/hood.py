"""Hood: crowned panel between the front fenders, dropping towards the nose.
Hinge on its rear edge at the cowl, axis X. Three states (intact, dented, broken) on the hinge."""
import importlib
import os
import sys

import bmesh
from mathutils import Vector

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
import _contract  # noqa: E402
import _damage  # noqa: E402
import _layout  # noqa: E402
import _mesh  # noqa: E402

for _m in (_contract, _layout, _mesh, _damage):
    importlib.reload(_m)

PART = "hood"
C = _contract.load()
L = _layout.Layout(C)
H = C["hood"]


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(C["body"]["material"], C["body"]["color"])
    hw = L.hood_hw - L.gap
    yf, yr = L.y_bumper_front_back + L.gap, L.y_cab_front - L.gap

    def P(x, y):
        return Vector((x, y, L.z_hood - H["crown"] * (x / hw) ** 2 - H["front_drop"] * ((yr - y) / (yr - yf)) ** 2))

    def make_bm(state):
        e = _damage.edge(C, H["edge_length"], state)
        xs, ys = _layout.breaks(-hw, hw, e), _layout.breaks(yf, yr, e)
        bm = bmesh.new()
        sh = _mesh.Shell(bm)
        _mesh.grid(sh, [[(x, y) for x in xs] for y in ys], P)
        dmg = _damage.skin(sh, C, "hood_panel", state, (0, 0, 1), e)
        sh.solidify(H["thickness"], (0, 0, 1))
        dmg.tag_rims()
        return bm

    _damage.build_states("hood_panel", make_bm, coll, mat, "hood_hinge", (0, yr, L.z_hood - H["thickness"]),
                         (1, 0, 0), "hinge", C, {"mounts_on": "body"})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
