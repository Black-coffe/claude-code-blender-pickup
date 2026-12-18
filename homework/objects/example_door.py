"""Example object: a car door with three damage states (intact, dented, broken) on one hinge.

Built the same way as the doors of the pickup-4x4 truck, without the truck around it:
  skin    a quad grid over the door outline (hinge edge at y = 0, latch edge at y = width,
          bottom at z = 0) with the window opening left out; the panel below the beltline
          bows outward by `crown`; the skin is damaged (lib/_damage.py) while it is still an
          open surface, then thickened inward along -X (outward = +X)
  handle  a round bar bent into a U near the latch edge; its posts sink into the skin
The hinge empty sits on the hinge line (local Z = the hinge axis). Every number comes from
contract.yaml, section objects.example_door (plus the shared damage / finish / uv sections).

Run it inside Blender from disk:
  exec(compile(open(p).read(), p, "exec"), {"__name__": "__main__", "__file__": p})
or check it with the kit:  blender --factory-startup --background --python check.py -- objects/example_door.py
"""
import importlib
import math
import os
import sys

import bmesh
from mathutils import Vector

LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)
import _contract  # noqa: E402
import _damage  # noqa: E402
import _mesh  # noqa: E402

for _m in (_contract, _mesh, _damage):
    importlib.reload(_m)

NAME = os.path.splitext(os.path.basename(__file__))[0]   # "example_door": collection, object, contract key
C = _contract.for_object(_contract.load(), NAME)
O = C["object"]


def stations(a, b, edge):
    """a .. b split into equal steps no longer than edge (both ends included)."""
    n = max(1, math.ceil((b - a) / edge))
    return [a + (b - a) * k / n for k in range(n + 1)]


def smooth(t):
    """Smoothstep 0..1 (t clamped)."""
    t = max(0.0, min(1.0, t))
    return t * t * (1 + 2 * (1 - t))


def build():
    W, H, T = O["width"], O["height"], O["thickness"]
    z_belt = O["beltline"]
    z_wb, z_wt = z_belt + O["window_bottom_gap"], H - O["window_top_frame"]
    fr = O["window_side_frame"]
    crown = O["crown"]
    y_h, z_h = W - O["handle_from_latch"], O["handle_z"]
    D = C["damage"]
    band, ramp = O["damage_edge"]

    def skin_x(y, z):
        """Outer skin: bowed outward below the beltline, flat window frame above it."""
        u = 2 * y / W - 1
        return crown * (1 - u * u) if z <= z_belt else 0.0

    def where(co):
        """Damage sites: below the beltline (less the site margin)."""
        return co.z < z_belt - D["site_margin"]

    def lower(co):
        """Displacement fades out towards the beltline and near the hinge, latch and bottom
        edges (the shut faces stay put, so the door still closes)."""
        f = smooth((z_belt - co.z) / D["dent_radius"][1])
        e = smooth((min(co.z, co.y, W - co.y) - band) / ramp)
        return f * e

    where, mask = _damage.keepout((skin_x(y_h, z_h), y_h, z_h), O["handle_keepout"], O["handle_fade"],
                                  where=where, mask=lower)

    def handle(bm):
        half = O["handle_length"] / 2
        x0 = skin_x(y_h, z_h) - O["handle_embed"]
        x1 = skin_x(y_h, z_h) + O["handle_standoff"]
        path = [Vector((x0, y_h - half, z_h)), Vector((x1, y_h - half, z_h)),
                Vector((x1, y_h + half, z_h)), Vector((x0, y_h + half, z_h))]
        _mesh.tube(_mesh.Shell(bm, 1, bevel=False), _mesh.fillet(path, O["handle_bend_radius"], O["handle_bend_steps"]),
                   O["handle_radius"], O["handle_sides"])

    def make_bm(state):
        e = _damage.edge(C, O["edge_length"], state)
        zs = stations(0.0, z_belt, e)[:-1] + stations(z_belt, z_wb, e)[:-1] + stations(z_wb, z_wt, e) + [H]
        ys = [0.0] + stations(fr, W - fr, e) + [W]
        jb, jt = zs.index(z_wb), zs.index(z_wt)
        last = len(ys) - 2
        bm = bmesh.new()
        sh = _mesh.Shell(bm, 0)
        _mesh.grid(sh, [[(y, z) for y in ys] for z in zs], lambda y, z: Vector((skin_x(y, z), y, z)),
                   hole=lambda i, j: jb <= j < jt and 1 <= i < last)
        dmg = _damage.skin(sh, C, NAME, state, (1, 0, 0), e, where=where, mask=mask, depth_max=O["crush_max"])
        sh.thicken_along((-T, 0, 0))   # a pure translation: the inner skin is an exact copy
        dmg.tag_rims()                 # torn rims thin down to damage.lip_thickness
        handle(bm)
        return bm

    coll = _mesh.reset_collection(NAME)
    mats = [_mesh.material(O["paint_material"], O["paint_color"]),
            _mesh.material(O["handle_material"], O["handle_color"])]
    hinge = (0.0, 0.0, H / 2)
    _damage.build_states(NAME, make_bm, coll, mats, f"{NAME}_hinge", hinge, (0, 0, 1), "hinge", C,
                         {"mounts_on": O["mounts_on"]})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
