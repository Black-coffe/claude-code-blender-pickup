"""Front fenders, left and right (mirror instances). Side skin with the front wheel arch, down
to fender.bottom (below the body boxes, so the arch wraps the tyre); quad rings follow the arch
and its lip flares out to overall_width/2. Bolt line on the top edge."""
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

PART = "fender_front"
C = _contract.load()
L = _layout.Layout(C)
F, Y = C["fender"], C["body"]


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(Y["material"], Y["color"])
    s0, s1 = L.y_bumper_front_back + L.gap, L.y_cab_front - L.gap
    for sg in (-1, 1):
        P = lambda s, t, sg=sg: Vector((sg * L.fender_x(s, t), s, t))
        name = f"fender_front_{'L' if sg < 0 else 'R'}"

        def make_bm(state, P=P, sg=sg, name=name):
            e = _damage.edge(C, L.edge, state)
            bm = bmesh.new()
            sh = _mesh.Shell(bm)
            _mesh.arch(sh, s0, s1, L.z_fender_bot, L.z_hood, L.y_front_axle, L.R, L.arch_r, e,
                       Y["arch_rings"], Y["arch_block_margin"], P, Y["flare_lip"])
            dmg = _damage.skin(sh, C, name, state, (sg, 0, 0), e, edge_band=True)  # arch edge stays off the tyre
            sh.solidify(F["thickness"], (sg, 0, 0))
            dmg.tag_rims()
            return bm

        _damage.build_states(name, make_bm, coll, mat, f"{name}_bolts",
                             (sg * (L.side_x - F["thickness"] / 2), (s0 + s1) / 2, L.z_hood),
                             (0, 1, 0), "bolt", C, {"mounts_on": "body"})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
