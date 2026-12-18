"""Body shell: everything welded to the cab and bed (not detachable).

Closed quad solids in one object: floor, sills, A/B/C pillars, roof, cab back wall with the
rear-window opening, firewall, engine-bay aprons, radiator support, bed floor, bed front
wall, bed sides with the rear wheel arches, wheel tubs over all four tyres (the engine-bay
aprons are cut around the front ones, which are sized for the steered tyre). Attach point: body_mount (frame mount, origin).
Three damage states on that mount (body_shell, _dented, _broken): roof and bed sides take it.
"""
import importlib
import math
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

PART = "body"
C = _contract.load()
L = _layout.Layout(C)
Y = C["body"]


def pillar(sh, sg, zs, y_of, width):
    rings = []
    for z in zs:
        xo, xi = sg * L.x_side(z), sg * (L.x_side(z) - L.pd)
        yc = y_of(z)
        rings.append([(xo, yc - width / 2, z), (xo, yc + width / 2, z), (xi, yc + width / 2, z), (xi, yc - width / 2, z)])
    _mesh.loft(sh, rings)


def pillar_zs():
    e = L.edge
    return (_layout.breaks(L.z_sill, L.z_belt, e)[:-1] + [L.z_belt]
            + _layout.breaks(L.z_sh, L.z_roof_edge, e))


def roof(sh, state):
    e = _damage.edge(C, L.edge, state)
    rh = L.gh_x_top
    yf, yr = L.roof_y()
    xs, ys = _layout.breaks(-rh, rh, e), _layout.breaks(yf, yr, e)
    P = lambda x, y: Vector((x, y, L.roof_top_z(x)))
    _mesh.grid(sh, [[(x, y) for x in xs] for y in ys], P)
    dmg = _damage.skin(sh, C, "body_roof", state, (0, 0, 1), e, edge_band=True)  # door tops under its edges
    sh.solidify(Y["roof_thickness"], (0, 0, 1))
    dmg.tag_rims()


def back_wall(sh):
    e = L.edge
    side = Y["back_window_side"]
    z_wb, z_wt = L.rear_window_z()
    zs = (_layout.breaks(L.z0, L.z_belt, e)[:-1] + [L.z_belt, L.z_sh]
          + _layout.breaks(z_wb, z_wt, e) + [L.z_roof_edge])
    hw = L.back_wall_hw
    n_in = _layout.segs(2 * (hw(L.z_belt) - side), e)
    rows = []
    for z in zs:
        h = hw(z)
        inner = [-h + side + 2 * (h - side) * i / n_in for i in range(n_in + 1)]
        rows.append([(-h, z)] + [(x, z) for x in inner] + [(h, z)])
    jb, jt, last = zs.index(z_wb), zs.index(z_wt), len(rows[0]) - 2
    P = lambda x, z: Vector((x, L.back_wall_y(x, z), z))  # raked, crowned across
    _mesh.grid(sh, rows, P, lambda i, j: jb <= j < jt and 1 <= i < last)
    sh.solidify(Y["back_wall_thickness"], (0, 1, 0))
    # rear window frame with glass slot, centred in the wall
    _mesh.ring_sweep(_mesh.Shell(sh.bm, bevel=False), L.rear_window_path(), L.window_frame_profile())


def windshield_frame(sh):
    """U-channel frame with glass slot between the A pillars, the cowl and the roof."""
    _mesh.ring_sweep(sh, L.windshield_path(), L.window_frame_profile())


def bed_side(sh, sg, state):
    """Bed side skin from the bed front to the tail; behind the rear arch it reaches down past the
    bed floor (a skirt round the back of the tyre) and behind the rear bumper's front face it
    steps up over the bumper. The armour
    plates on it share their impacts (same sites, same band mask: dents and petals stay off the
    tailgate's swing between the bed sides' rear ends)."""
    e = _damage.edge(C, L.edge, state)
    side = "L" if sg < 0 else "R"
    P = lambda s, t: Vector((sg * L.bed_side_x(s, t), s, t))
    _mesh.arch(sh, L.y_bed_front, L.y_rear, (L.z_bed_side_bot, L.z_bed_skirt), L.z_belt, L.y_rear_axle, L.R,
               L.arch_r, e, Y["arch_rings"], Y["arch_block_margin"], P, Y["flare_lip"],
               notch=(L.y_bumper_rear_front - L.gap, L.z_bed_notch))
    shared = []
    for name, mounts_on, psg, _, y0, y1, z0, z1 in L.armour_plate_specs():
        if mounts_on == "body" and psg == sg:
            shared += _damage.shared_dents(C, _damage.impact_sites(C, name, (y0, y1, z0, z1), P), P)
    dmg = _damage.skin(sh, C, f"body_bed_side_{side}", state, (sg, 0, 0), e,
                       mask=_damage.band_mask(L.bed_side_edge_dist, C), shared=shared)
    sh.thicken_along((-sg * (L.side_x - L.bed_inner_hw), 0, 0))
    dmg.tag_rims()


def tub_arc(r, n, yc, zc, zb):
    """Polygon of n segments around the circle (yc, zc, r), from front to rear, ends on the
    floor bottom zb. Inner corners sit on a circumscribed radius, so the chords never sag
    into the tyre clearance."""
    rc = r
    for _ in range(4):  # circumscribed radius for the span where it meets the floor bottom
        step = (math.pi - 2 * math.asin((zb - zc) / rc)) / n
        rc = r / math.cos(step / 2)
    th = math.asin((zb - zc) / rc)
    step = (math.pi - 2 * th) / n
    pts = [(yc + rc * math.cos(math.pi - th - step * k), zc + rc * math.sin(math.pi - th - step * k))
           for k in range(n + 1)]
    pts[0], pts[-1] = (pts[0][0], zb), (pts[-1][0], zb)
    return pts


def tub_geometry(front=False):
    """Wheel tub (positive side): roof arcs, x span, plate and floor-notch stations.
    Rear: over the rear tyre in the bed, ends on the bed floor bottom, roof into the bed side.
    Front: over the front tyre in the engine bay, ends on the body bottom, roof out to the
    apron's outer face (the apron is cut around it). The front tub keeps tub_clearance from the
    tyre swept over the whole steering range (_layout.steer_sweep): roof radius = largest
    side-view reach of the swept tyre under the tub, plate = its smallest x above the body bottom."""
    t, cl, e = Y["tub_thickness"], Y["tub_clearance"], L.edge
    yc, zc = (L.y_front_axle, L.R) if front else (L.y_rear_axle, L.R)
    zb = L.z0 if front else L.z_bed_floor_bot
    if front:
        x_reach, r_reach = L.steer_sweep(zb, L.apron_out)
    else:
        x_reach, r_reach = L.tyre_inner_x, L.R
    ri, ro = r_reach + cl, r_reach + cl + t
    n = _layout.segs(ro * (math.pi - 2 * math.asin((zb - zc) / ro)), e)
    inner, outer = tub_arc(ri, n, yc, zc, zb), tub_arc(ro, n, yc, zc, zb)
    x_plate = x_reach - cl  # plate face towards the tyre
    x1 = L.apron_out if front else L.bed_inner_hw + Y["tub_embed"]
    return dict(yc=yc, zc=zc, zb=zb, inner=inner, outer=outer, rm=(ri + ro) / 2,
                y_lo=inner[0][0], y_hi=inner[-1][0],  # inner arc ends on the floor bottom
                x0=x_plate - t, x_plate=x_plate, x1=x1,
                x_notch=x_plate - t / 2)


def apron(S, sg, y0, y1):
    """Engine-bay side wall from the radiator support to the firewall, cut around the front
    wheel tub: a full-height box before and after the tub, and a filler from the tub roof's
    outer arc up to the apron top."""
    g, e, z_top = tub_geometry(front=True), L.edge, L.z_apron_top
    x_in, x_out = sorted((sg * (L.apron_out - Y["apron_thickness"]), sg * L.apron_out))
    outer = g["outer"]
    _mesh.box(S(), x_in, x_out, y0, outer[0][0], L.z0, z_top, e)
    _mesh.box(S(), x_in, x_out, outer[-1][0], y1, L.z0, z_top, e)
    prof = [(y, z_top) for y, _ in outer] + outer[::-1]
    _mesh.loft(S(), [[(x, y, z) for y, z in prof] for x in (x_in, x_out)])


def wheel_tub(sh, sg, front=False):
    """Wheel housing over a tyre: a curved roof (annular sector from the plate out to the bed
    side wall or apron, both ends on the floor / body bottom) and an inner plate that closes it
    towards the bed or engine bay. The plate's top runs inside the roof, so the two solids
    leave no gap."""
    g, e = tub_geometry(front), L.edge
    yc, zc, zb, rm = g["yc"], g["zc"], g["zb"], g["rm"]
    prof = g["outer"] + g["inner"][::-1]
    _mesh.loft(sh, [[(sg * x, y, z) for y, z in prof] for x in _layout.breaks(g["x0"], g["x1"], e)])
    ys = _layout.breaks(g["y_lo"], g["y_hi"], e)
    prof = [(y, zc + math.sqrt(rm * rm - (y - yc) ** 2)) for y in ys] + [(y, zb) for y in reversed(ys)]
    _mesh.loft(_mesh.Shell(sh.bm), [[(sg * x, y, z) for y, z in prof] for x in (g["x0"], g["x_plate"])])


def bed_floor(S):
    """Bed floor slab, notched at both wheel tubs (the tyre top rises above the floor bottom)."""
    g, hw, e = tub_geometry(), L.bed_inner_hw, L.edge
    y0, y1, z0, z1 = L.y_bed_front + L.bed_wall, L.y_rear, L.z_bed_floor_bot, L.z_bed_floor_top
    xn = g["x_notch"]
    _mesh.box(S(), -xn, xn, y0, y1, z0, z1, e)
    for sg in (-1, 1):
        xa, xb = sorted((sg * xn, sg * hw))
        _mesh.box(S(), xa, xb, y0, g["y_lo"], z0, z1, e)
        _mesh.box(S(), xa, xb, g["y_hi"], y1, z0, z1, e)


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(Y["material"], Y["color"])
    _damage.build_states("body_shell", make_bm, coll, mat, "body_mount", (0, 0, L.z0), (0, 0, 1), "bolt", C,
                         {"mounts_on": "frame"})
    return coll


def make_bm(state):
    """The whole shell for one damage state: the roof and the bed sides (the body's outer
    panels) take the damage; pillars, sills, walls and floors stay as built."""
    bm = bmesh.new()
    S = lambda: _mesh.Shell(bm)
    e, sx, pd = L.edge, L.side_x, L.pd
    fw, bw = Y["firewall_thickness"], Y["back_wall_thickness"]

    # cab
    _mesh.box(S(), -(sx - pd), sx - pd, L.y_cab_front + fw, L.y_cab_rear - bw, L.z0, L.z0 + Y["floor_thickness"], e)
    _mesh.box(S(), -(sx - pd), sx - pd, L.y_cab_front, L.y_cab_front + fw, L.z0, L.z_belt, e)  # firewall
    for sg in (-1, 1):
        x_in, x_out = sorted((sg * (sx - pd), sg * sx))
        _mesh.box(S(), x_in, x_out, L.y_cab_front, L.y_cab_rear, L.z_rocker, L.z_sill, e)  # sill / rocker
        zs = pillar_zs()
        pillar(S(), sg, zs, L.a_y, L.pw)
        pillar(S(), sg, zs, lambda z: L.b_y, L.bpw)
        pillar(S(), sg, zs, L.c_y, L.pw)
    roof(S(), state)
    back_wall(S())
    windshield_frame(_mesh.Shell(bm, bevel=False))

    # engine bay
    y_rad_front = L.y_bumper_front_back + L.gap
    y_rad_back = y_rad_front + Y["radiator_support_depth"]
    _mesh.box(S(), -L.apron_out, L.apron_out, y_rad_front, y_rad_back, L.z0, L.z_apron_top, e)
    for sg in (-1, 1):
        apron(S, sg, y_rad_back, L.y_cab_front)
        wheel_tub(S(), sg, front=True)

    # bed
    hw = L.bed_inner_hw
    bed_floor(S)
    _mesh.box(S(), -hw, hw, L.y_bed_front, L.y_bed_front + L.bed_wall, L.z_bed_floor_bot, L.z_belt, e)
    for sg in (-1, 1):
        bed_side(S(), sg, state)
        wheel_tub(S(), sg)  # same in every damage state: the bed sides take the damage
    return bm


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
