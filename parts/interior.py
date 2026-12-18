"""Interior (left-hand drive), one mesh bolted to the cab floor:
  front seats   riser, cushion with side bolsters and a rolled front edge, reclined back with
                bolsters that fade towards its rounded top, headrest on two posts
  rear bench    one cushion and one back across the cab with three seat contours, two headrests
  dashboard     one profile lofted across the cab (its ends clear the door cards even when a
                door is crushed), centre stack, instrument cluster under a visor: dials with
                bezels, faces and needles
  steering      wheel (rim, hub, three spokes), column with its shroud into the dash
  console       centre console with gear lever (rod, boot, knob) and handbrake
  pedals        clutch and brake hanging from under the dash, floor-hinged accelerator
The door cards are part of the doors (they swing with them). Every number is in contract
interior; profiles are [x fraction of the half-width, height or forward offset] lists."""
import importlib
import math
import os
import sys

import bmesh
from mathutils import Matrix, Vector

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
import _contract  # noqa: E402
import _door  # noqa: E402
import _layout  # noqa: E402
import _mesh  # noqa: E402

for _m in (_contract, _layout, _mesh, _door):
    importlib.reload(_m)

PART = "interior"
C = _contract.load()
L = _layout.Layout(C)
I = C["interior"]
PLASTIC, FABRIC, DARK, AMBER, STEEL, LIGHT = range(6)
EMB = C["door"]["card_embed"]  # small pieces sink this far into what they sit on


def materials():
    F, X = C["front_end"], C["axles"]
    return [_mesh.material(I["material"], I["color"]),
            _mesh.material(I["material_fabric"], I["color_fabric"]),
            _mesh.material(F["material_dark"], F["color_dark"]),
            _mesh.material(F["material_amber"], F["color_amber"]),
            _mesh.material(X["material"], X["color"]),
            _mesh.material(F["material_lens"], F["color_lens"])]


def quarter(steps):
    """(along, drop) of a quarter-round of unit radius: from the full-height side to the edge."""
    return [(math.sin(math.pi / 2 * k / steps), 1 - math.cos(math.pi / 2 * k / steps)) for k in range(steps + 1)]


# ------------------------------------------------------------------ seats
def cushion(bm, xc, hw, y0, y1, z_base, z_top, profile):
    """Cushion lofted along Y: top chain from the profile, flat base; rolled front edge."""
    roll = I["cushion_roll"]

    def ring(y, drop):
        top = [(xc + fx * hw, y, z_top + dz - drop) for fx, dz in profile]
        base = [(xc + fx * hw, y, z_base) for fx, _ in reversed(profile)]
        return top + base

    rings = [ring(y0 + roll * (1 - a), roll * d) for a, d in reversed(quarter(I["roll_steps"]))]
    ys = _layout.breaks(y0 + roll, y1, (y1 - y0 - roll) / I["cushion_rows"])
    rings += [ring(y, 0.0) for y in ys[1:]]
    _mesh.loft(_mesh.Shell(bm, FABRIC), rings)


def back(bm, xc, hw, y0, y1, z0, z1, recline, profile, rows):
    """Seat back lofted along Z: front chain with bolsters (fading out towards the top), flat
    back; the top is rounded; the whole back leans back by `recline` at the top."""
    rnd = I["back_top_round"]
    fade = I["back_bolster_fade"]

    def ring(z, inset):
        f = (z - z0) / (z1 - z0)
        shift = recline * f
        b = 1.0 if f <= fade else max(0.0, 1 - (f - fade) / (1 - fade))
        w = hw - inset
        front = [(xc + fx * w, y0 + shift + inset - fwd * b, z) for fx, fwd in profile]
        rear = [(xc + fx * w, y1 + shift - inset, z) for fx, _ in reversed(profile)]
        return front + rear

    zs = _layout.breaks(z0, z1 - rnd, (z1 - rnd - z0) / rows)
    rings = [ring(z, 0.0) for z in zs]
    rings += [ring(z1 - rnd + rnd * a, rnd * d) for a, d in quarter(I["roll_steps"])[1:]]
    _mesh.loft(_mesh.Shell(bm, FABRIC), rings)


def headrest(bm, xc, yc, z_bottom, posts=True):
    wd, dp, ht = I["headrest"]
    _mesh.box(_mesh.Shell(bm, FABRIC), xc - wd / 2, xc + wd / 2, yc - dp / 2, yc + dp / 2, z_bottom, z_bottom + ht, wd)
    if posts:
        r, dx, sides = I["headrest_post"]
        for sx in (-1, 1):
            p = Vector((xc + sx * dx, yc, z_bottom - I["headrest_gap"] - EMB))
            _mesh.tube(_mesh.Shell(bm, STEEL, bevel=False), [p, p + Vector((0, 0, I["headrest_gap"] + ht / 2))],
                       r, int(sides))


def seats(bm, z_floor):
    hw = I["seat_width"] / 2
    zb, zc = I["cushion_z"]
    cy0, cy1 = I["front_cushion_y"]
    by0, by1 = I["front_back_y"]
    ins = I["riser_inset"]
    for sg in (-1, 1):
        xc = sg * I["seat_x"]
        _mesh.box(_mesh.Shell(bm, PLASTIC), xc - hw + ins, xc + hw - ins, cy0 + ins, cy1 - ins, z_floor, zb + EMB, L.edge)
        cushion(bm, xc, hw, cy0, cy1, zb, zc, I["cushion_profile"])
        back(bm, xc, hw, by0, by1, zb, I["back_top"], I["back_recline"], I["back_profile"], I["back_rows"])
        headrest(bm, xc, (by0 + by1) / 2 + I["back_recline"], I["back_top"] + I["headrest_gap"])
    # rear bench: base box, cushion, upright back, two headrests on the back
    xr = I["rear_half_width"]
    ry0, ry1 = I["rear_cushion_y"]
    _mesh.box(_mesh.Shell(bm, PLASTIC), -xr + ins, xr - ins, ry0 + ins, ry1 - ins, z_floor, zb + EMB, L.edge)
    cushion(bm, 0.0, xr, ry0, ry1, zb, zc, I["rear_cushion_profile"])
    rb0, rb1 = I["rear_back_y"]
    back(bm, 0.0, xr, rb0, rb1, zb, I["rear_back_top"], 0.0, I["rear_back_profile"], I["back_rows"])
    for sg in (-1, 1):
        headrest(bm, sg * I["rear_headrest_x"], (rb0 + rb1) / 2, I["rear_back_top"] - EMB, posts=False)


# ------------------------------------------------------------------ dashboard
def dash_half_width():
    """Dash ends: inside the pillars and inside the front door cards over the dash height (the
    door skin bows, so the innermost point in the range is at one end), less the deepest inward
    damage a door state can have (door.crush_max caps every inward move of the door skin), so
    no state reaches it."""
    door_in = min(L.x_door(z) for z in I["dash_z"]) - C["door"]["thickness"] - _door.card_reach(C)
    return min(L.side_x - L.pd - L.gap, door_in - C["door"]["crush_max"] - I["door_clearance"])


def profile_loft(bm, mat, profile, x0, x1, edge):
    xs = _layout.breaks(x0, x1, edge)
    _mesh.loft(_mesh.Shell(bm, mat), [[(x, y, z) for y, z in profile] for x in xs])


def placed(bm, M, build):
    """Run build() and move only the verts it made by M (pieces built in a local frame)."""
    before = set(bm.verts)
    build()
    bmesh.ops.transform(bm, matrix=M, verts=[v for v in bm.verts if v not in before])


def dashboard(bm):
    xd = dash_half_width()
    profile_loft(bm, PLASTIC, I["dash_profile"], -xd, xd, L.edge)
    xs = I["steering_x"]
    vw = I["visor_half_width"]
    profile_loft(bm, PLASTIC, I["visor_profile"], xs - vw, xs + vw, 2 * vw)
    # dial face: the dash face between profile points 2 and 3
    (ya, za), (yb, zb) = I["dash_profile"][2], I["dash_profile"][3]
    V = Vector((0, ya - yb, za - zb)).normalized()       # up the face
    N = Vector((0, V.z, -V.y))                          # out of the face, towards the driver
    if N.y < 0:
        N = -N
    U = Vector((1, 0, 0))
    mid = Vector((0, (ya + yb) / 2, (za + zb) / 2))
    bw, bh = I["dial_bezel"]
    fh, ft = I["dial_face"]
    sides = int(I["dial_sides"])
    nl, nw, nt, na = I["needle"]
    w0 = fh - ft
    frame = Matrix((U, V, N)).transposed().to_4x4()
    for dx, r in I["dials"]:
        c = mid + U * (xs + dx)
        placed(bm, Matrix.Translation(c) @ frame, lambda r=r: _mesh.revolve(
            _mesh.Shell(bm, STEEL, bevel=False), [(w0, r), (bh, r), (bh, r + bw), (w0, r + bw)],
            [2 * math.pi * k / sides for k in range(sides)]))
        _mesh.disc_prism(_mesh.Shell(bm, DARK), c, N, r, sides, w0, fh)
        tn, sweep, tl, tw, th = I["dial_ticks"]
        for q in range(int(tn)):  # scale ticks standing on the dial face, inside the bezel
            b = math.radians(sweep) * (q / (tn - 1) - 0.5)
            dr = V * math.cos(b) + U * math.sin(b)
            _mesh.obox(_mesh.Shell(bm, LIGHT, bevel=False), c + N * (fh + th / 2) + dr * (r * (1 - tl / 2) - tw),
                       dr.cross(N), N, dr, (tw / 2, th / 2, tl * r / 2), tl * r)
        a = math.radians(na)
        d = V * math.cos(a) + U * math.sin(a)
        _mesh.obox(_mesh.Shell(bm, AMBER, bevel=False), c + N * fh + d * (nl * r / 2), d.cross(N),
                   N, d, (nw / 2, nt / 2, nl * r / 2), nl * r)
    hx, sz0, sz1, depth = I["centre_stack"]
    y_face = max(y for y, _ in I["dash_profile"])        # rearmost point of the dash face
    _mesh.box(_mesh.Shell(bm, DARK), -hx, hx, y_face - depth, y_face + depth, sz0, sz1, 2 * hx)


# ------------------------------------------------------------------ steering
def steering(bm):
    t = math.radians(I["steering_tilt_deg"])
    n = Vector((0, math.cos(t), math.sin(t)))          # towards the driver and up
    up = Vector((0, -math.sin(t), math.cos(t)))
    side = Vector((1, 0, 0))
    c = Vector((I["steering_x"], *I["steering_centre_yz"]))
    m, rr = I["steering_ring_sides"], I["steering_radius"]
    path = [c + rr * (math.cos(2 * math.pi * k / m) * side + math.sin(2 * math.pi * k / m) * up) for k in range(m)]
    k, rt = I["steering_tube_sides"], I["steering_tube_radius"]
    prof = [(rt * math.cos(2 * math.pi * q / k), rt * math.sin(2 * math.pi * q / k)) for q in range(k)]
    _mesh.ring_sweep(_mesh.Shell(bm, DARK, bevel=False), path, prof, normal=tuple(n))
    hr, ht, hs = I["steering_hub"]
    _mesh.disc_prism(_mesh.Shell(bm, DARK), c, n, hr, int(hs), -ht / 2, ht / 2)
    for a in I["steering_spokes"]:
        d = math.cos(math.radians(a)) * side + math.sin(math.radians(a)) * up
        _mesh.tube(_mesh.Shell(bm, DARK, bevel=False), [c + d * (hr - I["spoke_radius"]), c + d * rr],
                   I["spoke_radius"], int(I["spoke_sides"]))
    _mesh.tube(_mesh.Shell(bm, PLASTIC), [c, c - n * I["column_length"]], I["column_radius"], k)
    s0, s1, sw, sh = I["column_shroud"]
    _mesh.obox(_mesh.Shell(bm, PLASTIC), c - n * ((s0 + s1) / 2), side, up, -n, (sw / 2, sh / 2, (s1 - s0) / 2), L.edge)


# ------------------------------------------------------------------ console, levers, pedals
def console(bm, z_floor):
    hw, y0, y1, top = I["console"]
    _mesh.box(_mesh.Shell(bm, PLASTIC), -hw, hw, y0, y1, z_floor, top, L.edge)
    yb, yt, zt, rr = I["gear_lever"]
    base, tip = Vector((0, yb, top - EMB)), Vector((0, yt, zt))
    axis = (tip - base).normalized()
    sides = int(I["round_sides"])
    _mesh.tube(_mesh.Shell(bm, STEEL, bevel=False), [base, tip], rr, sides)
    radii = I["gear_knob"]
    kh = I["gear_knob_height"]
    u = (Vector((1, 0, 0)) - axis * axis.x).normalized()
    rings = [_mesh.circle_ring(tip + axis * (kh * (i / (len(radii) - 1) - 0.5)), axis, u, r, sides)
             for i, r in enumerate(radii)]
    _mesh.loft(_mesh.Shell(bm, DARK), rings)
    b0, b1, bh = I["gear_boot"]
    sq = lambda c, h: [c + Vector((-h, -h, 0)), c + Vector((h, -h, 0)), c + Vector((h, h, 0)), c + Vector((-h, h, 0))]
    _mesh.loft(_mesh.Shell(bm, DARK, bevel=False), [sq(base, b0), sq(base + axis * (bh / axis.z), b1)])
    hy0, hy1, rise, hhw, hhh = I["handbrake"]
    p0, p1 = Vector((0, hy0, top)), Vector((0, hy1, top + rise))
    w = (p1 - p0).normalized()
    _mesh.obox(_mesh.Shell(bm, DARK, bevel=False), (p0 + p1) / 2, Vector((1, 0, 0)), w.cross(Vector((1, 0, 0))), w,
               (hhw, hhh, (p1 - p0).length / 2), L.edge)


def pedals(bm):
    py, pz = I["pedal_pivot"]
    ay, az = I["pedal_pad_yz"]
    ar, asides = I["pedal_arm"]
    phw, phh, pt = I["pedal_pad"]
    X = Vector((1, 0, 0))
    for x in I["pedal_x"][:2]:  # clutch, brake: hanging pedals
        a, b = Vector((x, py, pz)), Vector((x, ay, az))
        _mesh.tube(_mesh.Shell(bm, STEEL, bevel=False), [a, b], ar, int(asides))
        w = (b - a).normalized()
        _mesh.obox(_mesh.Shell(bm, DARK, bevel=False), b, X, w.cross(X), w, (phw, pt / 2, phh), 2 * phh)  # rubber pad
    gy, gz, ghw, ghh, gt, lean = I["accelerator"]
    ln = math.radians(lean)
    w = Vector((0, math.sin(ln), math.cos(ln)))
    _mesh.obox(_mesh.Shell(bm, DARK, bevel=False), Vector((I["pedal_x"][2], gy, gz)), X, w.cross(X), w,
               (ghw, gt / 2, ghh), 2 * ghh)


def build():
    coll = _mesh.reset_collection(PART)
    bm = bmesh.new()
    z_floor = L.z0 + C["body"]["floor_thickness"]
    seats(bm, z_floor)
    dashboard(bm)
    steering(bm)
    console(bm, z_floor)
    pedals(bm)
    _mesh.finish("interior", bm, coll, materials(), "interior_bolts",
                 (0, (L.y_cab_front + L.y_cab_rear) / 2, z_floor), (0, 0, 1), "bolt", C, {"mounts_on": "body"},
                 bevel=I["bevel"])
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
