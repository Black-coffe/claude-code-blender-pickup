"""Front end: fascia panel across the nose (between front bumper and hood) with openings for
the grille, headlights and indicators; grille surround and slats; radiator panel behind the
grille; headlight bezels and lenses; amber indicator lenses. Bolted to the body's radiator
support (bolt line along Y, through the fascia's back face)."""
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

PART = "front_end"
C = _contract.load()
L = _layout.Layout(C)
F = C["front_end"]
BODY, DARK, LENS, AMBER = 0, 1, 2, 3


def surround(bm, rect, y_f, size):
    """Square-section frame around a rectangular opening in the fascia face (plane y = y_f)."""
    x0, x1, z0, z1 = rect
    lip, proud = F["frame_lip"], F["frame_proud"]
    profile = [(-lip, -size), (size, -size), (size, proud), (-lip, proud)]
    path = [(x0, y_f, z0), (x1, y_f, z0), (x1, y_f, z1), (x0, y_f, z1)]
    _mesh.ring_sweep(_mesh.Shell(bm, DARK), path, profile, normal=(0, -1, 0))


def build():
    coll = _mesh.reset_collection(PART)
    mats = [_mesh.material(C["body"]["material"], C["body"]["color"]),
            _mesh.material(F["material_dark"], F["color_dark"]),
            _mesh.material(F["material_lens"], F["color_lens"]),
            _mesh.material(F["material_amber"], F["color_amber"])]
    g, e = L.gap, L.edge
    y_back = L.y_bumper_front_back              # radiator support front face (= this + gap), minus the gap
    y_f = y_back - F["depth"]
    z_bot, z_top = C["bumper"]["front_top"] + F["bottom_gap"], L.z_apron_top
    xw = L.side_x
    gx = F["grille_half_width"]
    gz0, gz1 = F["grille_z"]
    hx0, hx1 = F["headlight_x"]
    hz0, hz1 = F["headlight_z"]
    iz0, iz1 = F["indicator_z"]
    grille = (-gx, gx, gz0, gz1)
    lights = [(sg, (min(sg * hx0, sg * hx1), max(sg * hx0, sg * hx1))) for sg in (-1, 1)]
    heads = [(a, b, hz0, hz1) for _, (a, b) in lights]
    inds = [(a, b, iz0, iz1) for _, (a, b) in lights]
    holes = [grille] + heads + inds

    bm = bmesh.new()
    # fascia: grid on the front face with the openings cut out, thickened back to the support
    xs = _layout.stations([-xw, xw] + [v for r in holes for v in r[:2]], e)
    zs = _layout.stations([z_bot, z_top] + [v for r in holes for v in r[2:]], e)

    def hole(i, j):
        xc, zc = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
        return any(r[0] < xc < r[1] and r[2] < zc < r[3] for r in holes)

    sh = _mesh.Shell(bm, BODY)
    _mesh.grid(sh, [[(x, z) for x in xs] for z in zs], lambda x, z: Vector((x, y_f, z)), hole)
    sh.solidify(F["depth"], (0, -1, 0))

    # grille: surround, radiator panel at the back of the opening, slats in front of it
    surround(bm, grille, y_f, F["frame_size"])
    y_rad = y_back - F["radiator_depth"]
    _mesh.box(_mesh.Shell(bm, DARK), -gx + g, gx - g, y_rad, y_back - g, gz0 + g, gz1 - g, e)
    n, st = F["grille_slats"], F["slat_thickness"]
    for k in range(1, n + 1):
        zc = gz0 + (gz1 - gz0) * k / (n + 1)
        _mesh.box(_mesh.Shell(bm, DARK), -gx + g, gx - g, y_f + F["slat_setback"], y_rad + g,
                  zc - st / 2, zc + st / 2, e)

    # headlights: bezel and a lens recessed into the opening; indicators: recessed amber lens
    for r in heads:
        surround(bm, r, y_f, F["bezel_size"])
        _mesh.box(_mesh.Shell(bm, LENS), r[0] + g, r[1] - g, y_f + F["lens_recess"], y_back - g, r[2] + g, r[3] - g, e)
    for r in inds:
        _mesh.box(_mesh.Shell(bm, AMBER), r[0] + g, r[1] - g, y_f + F["lens_recess"], y_back - g, r[2] + g, r[3] - g, e)

    _mesh.finish("front_end", bm, coll, mats, "front_end_bolts", (0, y_back, (z_bot + z_top) / 2), (0, 1, 0),
                 "bolt", C, {"mounts_on": "body"})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
