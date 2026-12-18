"""Tailgate: panel between the bed sides at the rear, with a latch (bezel, pull-up lever, lock
cylinder) at the top of its outer face. Hinge on its outer bottom edge, axis X."""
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

PART = "tailgate"
C = _contract.load()
L = _layout.Layout(C)


def build():
    coll = _mesh.reset_collection(PART)
    A, X = C["addons"], C["axles"]
    mats = [_mesh.material(C["body"]["material"], C["body"]["color"]),
            _mesh.material(A["material"], A["color"]), _mesh.material(X["material"], X["color"])]
    T = C["tailgate"]
    t = C["tailgate"]["thickness"]
    # the bed sides' inner skins bow in by the panel crown: keep the panel gap from their crowned faces
    hw = L.bed_inner_hw - C["body"]["panel_crown"] - L.gap
    z0, z1 = L.z_bed_floor_top + L.gap, L.z_belt  # a panel gap above the bed floor
    P = lambda x, z: Vector((x, L.y_rear + L.crown((z - z0) / (z1 - z0)), z))  # crowned, peak at y_rear

    def make_bm(state):
        e = _damage.edge(C, L.edge, state)
        xs, zs = _layout.breaks(-hw, hw, e), _layout.breaks(z0, z1, e)
        bm = bmesh.new()
        sh = _mesh.Shell(bm)
        _mesh.grid(sh, [[(x, z) for x in xs] for z in zs], P)
        where, mask = _damage.keepout(lc, T["latch_keepout"], T["latch_fade"])
        dmg = _damage.skin(sh, C, "tailgate_panel", state, (0, 1, 0), e, where=where, mask=mask, edge_band=True)
        sh.solidify(t, (0, 1, 0))
        dmg.tag_rims()
        latch(bm)
        return bm

    lc = L.tailgate_latch_centre()

    def latch(bm):
        """Bezel on the outer face, a pull-up lever in front of its lower half, a lock cylinder beside it."""
        yf, zl = lc[1], lc[2]
        emb = T["latch_embed"]
        bl, bh, bd = T["latch_bezel"]
        _mesh.box(_mesh.Shell(bm, 1, bevel=False), -bl / 2, bl / 2, yf - emb, yf + bd, zl - bh / 2, zl + bh / 2, bl)
        ll, lh, lt = T["latch_lever"]
        zv = zl - T["latch_lever_drop"]
        _mesh.box(_mesh.Shell(bm, 2, bevel=False), -ll / 2, ll / 2, yf + bd - emb, yf + bd + lt,
                  zv - lh / 2, zv + lh / 2, ll)
        kx, kr, kl, ks = T["latch_key"]
        _mesh.tube(_mesh.Shell(bm, 2, bevel=False), [Vector((kx, yf - emb, zl)), Vector((kx, yf + kl, zl))], kr, int(ks))

    # hinge on the outer bottom edge: the whole panel is forward of and above it, so it opens
    # rearward without dipping into the bed floor
    _damage.build_states("tailgate_panel", make_bm, coll, mats, "tailgate_hinge", (0, L.y_rear, z0),
                         (1, 0, 0), "hinge", C, {"mounts_on": "body"})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
