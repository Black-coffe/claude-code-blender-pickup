"""Roof rack (add-on): rounded rectangular rail loop over the cab roof, crossbars, feet on the
roof. The top of the rail sits exactly addons.roof_rack.height above the roof crown.
Bolt line = up, at the roof centre."""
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

PART = "roof_rack"
C = _contract.load()
L = _layout.Layout(C)
AD = C["addons"]
K = AD["roof_rack"]


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(AD["material"], AD["color"])
    bm = bmesh.new()
    r, sides = K["tube_radius"], K["tube_sides"]
    z = L.H + K["height"] - r
    xr = L.gh_x_top - K["edge_margin"]
    ry0, ry1 = L.roof_y()
    y0, y1 = ry0 + K["edge_margin"], ry1 - K["edge_margin"]

    loop = _mesh.fillet_closed([(-xr, y0, z), (xr, y0, z), (xr, y1, z), (-xr, y1, z)],
                               K["corner_radius"], K["bend_steps"])
    _mesh.ring_sweep(_mesh.Shell(bm), loop, _mesh.circle_profile(r, sides), normal=(0, 0, 1))
    n = K["crossbars"]
    for k in range(1, n + 1):
        y = y0 + (y1 - y0) * k / (n + 1)
        _mesh.tube(_mesh.Shell(bm), [(-xr, y, z), (xr, y, z)], r, sides)
    nf = K["feet_per_side"]
    for sg in (-1, 1):
        x = sg * xr
        zr = L.roof_top_z(x) - AD["embed"]
        for k in range(nf):
            y = y0 + (y1 - y0) * k / (nf - 1)
            y = min(max(y, y0 + K["corner_radius"]), y1 - K["corner_radius"])  # feet on the straight run
            _mesh.tube(_mesh.Shell(bm), [(x, y, zr), (x, y, z)], K["foot_radius"], sides)

    _mesh.finish("roof_rack", bm, coll, mat, "roof_rack_bolts", (0, (ry0 + ry1) / 2, L.H), (0, 0, 1), "bolt", C,
                 {"mounts_on": "body"})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
