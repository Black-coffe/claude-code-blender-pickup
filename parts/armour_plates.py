"""Armour plates: bolt-on scrap plates over the four doors and the bed sides.

Each plate follows the curvature of the skin under it, keeps a standoff, and is jittered in
size and in-plane rotation by a seeded RNG (contract: armour.seed_offset). Each plate has a
bolt-line empty on its top edge; `mounts_on` names the panel it is bolted to.
Damaged states: a plate takes the impacts it shares with the skin under it (it moves with the
skin, same depth and mask) plus its own tears, which can only sink as far as its standoff.
"""
import importlib
import math
import os
import random
import sys

import bmesh
from mathutils import Vector

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
import _contract  # noqa: E402
import _damage  # noqa: E402
import _door  # noqa: E402
import _layout  # noqa: E402
import _mesh  # noqa: E402

for _m in (_contract, _layout, _mesh, _damage, _door):
    importlib.reload(_m)

PART = "armour_plates"
C = _contract.load()
L = _layout.Layout(C)
A = C["armour"]


def impacts(name, mounts_on, sg, y0, y1, z0, z1):
    """(sites, skin surface P, mask, cap) of the impacts this plate shares with the skin under
    it: the door skin (its damage filters, the door's crush cap) or the bed side (its band mask,
    no cap). The plate moves with the skin, so it never sinks into it."""
    if mounts_on.startswith("door_"):
        _, which, _ = mounts_on.split("_")
        sites, P = _door.plate_impacts(L, which, sg)
        return sites, P, _door.damage_filters(L, which, sg)[1], C["door"]["crush_max"]
    P = lambda y, z: Vector((sg * L.bed_side_x(y, z), y, z))
    sites = _damage.impact_sites(C, name, (y0, y1, z0, z1), P)
    return sites, P, _damage.band_mask(L.bed_side_edge_dist, C), None


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(C["body"]["material"], C["body"]["color"])
    rnd = random.Random(C["meta"]["seed"] + A["seed_offset"])
    t, off, j = A["thickness"], A["standoff"], A["jitter_size"]
    for name, mounts_on, sg, surf_x, y0, y1, z0, z1 in L.armour_plate_specs():
        sites, P_skin, smask, scap = impacts(name, mounts_on, sg, y0, y1, z0, z1)
        w = (y1 - y0) - rnd.uniform(0, j)          # jitter only shrinks, so plates stay on their panel
        h = (z1 - z0) - rnd.uniform(0, j)
        ang = math.radians(rnd.uniform(-A["jitter_angle_deg"], A["jitter_angle_deg"]))
        yc, zc = (y0 + y1) / 2, (z0 + z1) / 2
        ca, sa = math.cos(ang), math.sin(ang)

        def P(a, b, sg=sg, surf_x=surf_x, yc=yc, zc=zc, ca=ca, sa=sa):
            y, z = yc + a * ca - b * sa, zc + a * sa + b * ca
            return Vector((sg * (surf_x(y, z) + off + t), y, z))

        def make_bm(state, P=P, sg=sg, name=name, w=w, h=h, mounts_on=mounts_on, sites=sites,
                    P_skin=P_skin, smask=smask, scap=scap, surf_x=surf_x):
            e = _damage.edge(C, L.edge, state)
            As = _layout.breaks(-w / 2, w / 2, e)
            Bs = _layout.breaks(-h / 2, h / 2, e)
            bm = bmesh.new()
            sh = _mesh.Shell(bm)
            _mesh.grid(sh, [[(a, b) for a in As] for b in Bs], P)
            # a plate can only be pushed in as far as its standoff (then it meets the skin); door
            # plates keep damage off the door's exterior handle, which stands through them
            where = mask = None
            if mounts_on.startswith("door_"):
                _, which, _ = mounts_on.split("_")
                D = C["door"]
                where, mask = _damage.keepout(L.door_handle_centre(which, sg), D["handle_keepout"], D["handle_fade"])
            # shared impacts: centred on the plate face over the skin's site, same depth and mask
            Pp = lambda y, z: P_skin(y, z) + Vector((sg * (off + t), 0, 0))
            dmg = _damage.skin(sh, C, name, state, (sg, 0, 0), e, where=where, mask=mask, depth_max=off,
                               shared=_damage.shared_dents(C, sites, Pp), shared_mask=smask,
                               shared_cap=scap if scap is not None else float("inf"))
            sh.solidify(t, (sg, 0, 0))
            dmg.tag_rims()
            return bm

        top = P(0, h / 2)
        bolt = (sg * (abs(top.x) - t), top.y, top.z)
        _damage.build_states(name, make_bm, coll, mat, f"{name}_bolts", bolt, (0, ca, sa), "bolt", C,
                             {"mounts_on": mounts_on}, bevel=A["bevel_offset"])
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
