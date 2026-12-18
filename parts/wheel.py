"""Wheel: tyre (sidewall profile, staggered tread blocks), steel rim with holed disc, lug nuts,
hub and brake disc. One mesh, built in a local frame (spin axis = local Z, +Z = outward face),
shared by four instances road_wheel_FL/FR/RL/RR, each parented to a hinge empty on its spin axis
(the front hubs mount on the steering kingpins of parts/axles.py, the rear ones on the axle).

Edges: the tyre's shoulders, the rim flanges and the nut tops are rounded in their profiles;
the rim and the holed disc get a small chamfer (wheel.bevel_offset); nuts and hub carry
their own chamfer rings, the brake disc sits out of sight. The tread keeps sloped
block walls (draft) instead of chamfers."""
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
import _layout  # noqa: E402
import _mesh  # noqa: E402

for _m in (_contract, _layout, _mesh):
    importlib.reload(_m)

PART = "wheel"
C = _contract.load()
L = _layout.Layout(C)
W = C["wheel"]
TYRE, STEEL = 0, 1


def tyre(bm):
    """Mud-terrain tyre: the envelope (tread at wheel_diameter, shoulder rounding, bulged sidewall,
    bead) is revolved, and the pattern is carved into it per vertex (no point leaves the envelope).
    Ring positions sit exactly on block edges and wall feet, so every block wall is one quad row."""
    R, Wt = L.R, C["dimensions"]["wheel_width"] / 2
    Rr, Wb = W["rim_diameter"] / 2, W["bead_width"] / 2
    sh_r, td, rec = W["shoulder_radius"], W["tread_depth"], W["sidewall_recess"]
    te = Wt - sh_r                      # tread edge, where the shoulder rounding starts
    i0, i1 = W["tread_inner_row"]
    o0 = W["tread_outer_row"]
    rib0, rib1 = W["rim_rib"]
    eps = 1e-9

    def side(s):
        """(w, r, carve direction (dw, dr), role) from the centre line out to the bead."""
        pts = [(s * i0, R, (0, -1), "inner"), (s * i1, R, (0, -1), "inner"),
               (s * (i1 + o0) / 2, R, (0, -1), "groove"),
               (s * o0, R, (0, -1), "outer"), (s * te, R, (0, -1), "outer")]
        ns = W["shoulder_steps"]
        for k in range(1, ns + 1):
            a = math.pi / 2 * k / ns
            pts.append((s * (te + sh_r * math.sin(a)), R - sh_r + sh_r * math.cos(a),
                        (-s * math.sin(a), -math.cos(a)), "outer"))
        r_top, r_bot = R - sh_r, Rr + W["rim_flange_height"]
        for f in W["sidewall_points"]:
            bulge = (Wt - Wb) * math.sin(math.pi * f) * W["sidewall_bulge"]
            role = ("lug" if f <= W["lug_long"] + eps else
                    "rib" if rib0 - eps <= f <= rib1 + eps else "wall")
            pts.append((s * (Wt + (Wb - Wt) * f + bulge), r_top + (r_bot - r_top) * f, (-s, 0), role))
        pts.append((s * Wb, Rr + W["bead_gap"], (-s, 0), "bead"))
        return [p + (s,) for p in pts]

    # closed (w, r) walk: centre line -> left half out to the bead -> right half back to the centre
    prof = [(0.0, R, (0, -1), "groove", 0)] + side(-1) + list(reversed(side(1)))

    n = W["tread_periods"]
    blk, wall = W["tread_block"], W["tread_wall"]
    phase = {("inner", -1): 0.0, ("outer", -1): 0.5, ("inner", 1): 0.5, ("outer", 1): 0.0}
    marks = sorted({round(m % 1.0, 9) for ph in (0.0, 0.5) for m in (ph - wall, ph, ph + blk, ph + blk + wall)})
    upos = [p + m for p in range(n) for m in marks]           # ring position in periods
    angles = [2 * math.pi * u / n for u in upos]

    def on_block(u, ph):
        return (u - ph) % 1.0 <= blk + eps

    def carve(u, role, s):
        if role in ("inner", "outer"):
            return 0.0 if on_block(u, phase[(role, s)]) else td
        if role == "groove":
            return td
        if role == "lug":  # every other outer block runs down the sidewall
            ph = phase[("outer", s)]
            long_lug = on_block(u, ph) and math.floor(u - ph + eps) % 2 == 0
            return 0.0 if long_lug else rec
        return rec if role == "wall" else 0.0               # rib and bead stay at the envelope

    def point_fn(k, j, w, r):
        _, _, (dw, dr), role, s = prof[j]
        c = carve(upos[k], role, s)
        lean = W["tread_chevron"] * min(abs(w), te) / te    # chevron: blocks lean back towards the edges
        return w + dw * c, r + dr * c, 2 * math.pi * lean / n

    _mesh.revolve(_mesh.Shell(bm, TYRE, bevel=False), [(p[0], p[1]) for p in prof], angles, point_fn=point_fn)


def rim(bm):
    Rr, rw = W["rim_diameter"] / 2, W["rim_width"] / 2
    fh, fw, t = W["rim_flange_height"], W["rim_flange_width"], W["rim_barrel_thickness"]
    kw, kh = W["rim_flange_knee"]
    outer = [(-rw - fw, Rr + fh), (-rw - fw * kw, Rr + fh * kh), (-rw, Rr), (rw, Rr),
             (rw + fw * kw, Rr + fh * kh), (rw + fw, Rr + fh)]
    inner = [(w, r - t) for w, r in reversed(outer)]
    n = W["circle_segments"]
    _mesh.revolve(_mesh.Shell(bm, STEEL), outer + inner, [2 * math.pi * k / n for k in range(n)])


def disc_w(r):
    """Outer face of the wheel disc: dished outward towards the centre."""
    r_out = W["rim_diameter"] / 2 - W["rim_barrel_thickness"]
    return W["disc_offset"] + W["disc_dish"] * (r_out - r) / (r_out - W["bore_radius"])


def disc(bm):
    n_sec, cols = W["hole_count"], W["sector_columns"]
    n = n_sec * cols
    r_out = W["rim_diameter"] / 2 - W["rim_barrel_thickness"]
    h0, h1 = W["hole_radii"]
    radii = [W["bore_radius"], W["lug_circle_radius"] + 2 * W["lug_nut_radius"], h0, h1, r_out]
    jh = radii.index(h0)
    c0, c1 = W["hole_columns"]
    rows = [[(i % n, r) for i in range(n + 1)] for r in radii]
    P = lambda c, r: Vector((r * math.cos(2 * math.pi * c / n), r * math.sin(2 * math.pi * c / n), disc_w(r)))
    sh = _mesh.Shell(bm, STEEL)
    _mesh.grid(sh, rows, P, lambda i, j: j == jh and c0 <= i % cols < c1)
    sh.solidify(W["disc_thickness"], (0, 0, 1))


def lugs_and_hub(bm):
    rn, h = W["lug_nut_radius"], W["lug_nut_height"]
    rc = W["lug_circle_radius"]
    for k in range(W["lug_count"]):
        a = 2 * math.pi * (k + 0.5) / W["lug_count"]
        c = Vector((rc * math.cos(a), rc * math.sin(a), 0))
        w0 = disc_w(rc) - W["disc_thickness"] / 2
        hexa = lambda w, s: [(c.x + s * rn * math.cos(math.pi * q / 3), c.y + s * rn * math.sin(math.pi * q / 3), w)
                             for q in range(6)]
        ch_h, ch_r = W["nut_chamfer"]
        _mesh.loft(_mesh.Shell(bm, STEEL, bevel=False), [hexa(w0, 1), hexa(w0 + h * ch_h, 1), hexa(w0 + h, ch_r)])
    # hub through the bore: cylinder from the brake disc to a chamfered cap in front of the disc
    sides, rb = W["circle_segments"] // 3, W["hub_radius"]
    ring = lambda w, r: [(r * math.cos(2 * math.pi * (q + 0.5) / sides), r * math.sin(2 * math.pi * (q + 0.5) / sides), w)
                         for q in range(sides)]
    wb, wf = W["brake_disc_offset"], disc_w(W["bore_radius"]) + W["hub_protrusion"]
    ch_h, ch_r = W["nut_chamfer"]
    w_ch = wf - (1 - ch_h) * W["lug_nut_height"]
    _mesh.loft(_mesh.Shell(bm, STEEL, bevel=False), [ring(wb, rb), ring(w_ch, rb), ring(wf, rb * ch_r)])


def valve(bm):
    """Valve stem through the rim well, leaning out past the outer flange, with a wider cap."""
    th, tilt = math.radians(W["valve_angle_deg"]), math.radians(W["valve_tilt_deg"])
    w0, sink = W["valve_base"]
    r0 = W["rim_diameter"] / 2 - W["rim_barrel_thickness"] + sink
    radial = Vector((math.cos(th), math.sin(th), 0.0))
    P = lambda w, r: radial * r + Vector((0.0, 0.0, w))
    d = Vector((0.0, 0.0, math.cos(tilt))) - radial * math.sin(tilt)
    a = P(w0, r0)
    b = a + d * W["valve_length"]
    cl, cr = W["valve_cap"]
    k = W["valve_sides"]
    _mesh.tube(_mesh.Shell(bm, STEEL, bevel=False), [a, b - d * (cl / 2)], W["valve_radius"], k)  # ends inside the cap
    _mesh.tube(_mesh.Shell(bm, STEEL, bevel=False), [b - d * cl, b], cr, k)


def brake_disc(bm):
    r0, r1 = W["brake_disc_radii"]
    w1 = W["brake_disc_offset"]
    w0 = w1 - W["brake_disc_thickness"]
    n = W["circle_segments"]
    _mesh.revolve(_mesh.Shell(bm, STEEL, bevel=False), [(w1, r0), (w1, r1), (w0, r1), (w0, r0)],
                  [2 * math.pi * k / n for k in range(n)])


def build():
    coll = _mesh.reset_collection(PART)
    mats = [_mesh.material(W["material_tyre"], W["color_tyre"]),
            _mesh.material(W["material_steel"], W["color_steel"])]
    bm = bmesh.new()
    tyre(bm)
    rim(bm)
    disc(bm)
    lugs_and_hub(bm)
    valve(bm)
    brake_disc(bm)
    me = _mesh.make_mesh("wheel", bm, C, mats, None, bevel=W["bevel_offset"])
    half = C["dimensions"]["track"] / 2
    for axle, y in (("F", L.y_front_axle), ("R", L.y_rear_axle)):
        for side, sg in (("L", -1), ("R", 1)):
            name = f"road_wheel_{axle}{side}"  # blockout keeps the plain wheel_* names
            _mesh.attach_object(name, me, coll, f"{name}_hub", (sg * half, y, L.R), (sg, 0, 0), "hinge",
                                C["body"]["attach_display_size"],
                                {"mounts_on": f"kingpin_F{side}" if axle == "F" else "axle_rear"})
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
