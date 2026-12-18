"""Shared body layout: every station of the truck, derived from contract.yaml.

Not a part: builds nothing. Part scripts read positions from here so neighbouring parts
(doors and pillars, hood and fenders, ...) always agree. Forward = -Y, up = +Z.
"""
import math


def lerp(a, b, f):
    return a + (b - a) * f


def segs(length, edge):
    """Segment count for a length at the target edge size (at least 1)."""
    return max(1, math.ceil(abs(length) / edge - 1e-9))


def breaks(a, b, edge, minimum=1):
    n = max(minimum, segs(b - a, edge))
    return [a + (b - a) * i / n for i in range(n)] + [b]


def stations(stops, edge):
    """Sorted breaks that hit every stop exactly, each gap split to about edge size."""
    s = sorted({round(v, 9) for v in stops})
    out = [s[0]]
    for a, b in zip(s, s[1:]):
        out += breaks(a, b, edge)[1:]
    return out


class Layout:
    def __init__(self, C):
        D, B, Y = C["dimensions"], C["blockout"], C["body"]
        self.C, self.D, self.B, self.Y = C, D, B, Y
        self.edge = Y["edge_length"]
        self.gap = Y["panel_gap"]

        # --- overall stations (same derivation as parts/blockout.py)
        self.W2 = D["overall_width"] / 2
        self.H = D["overall_height"]
        self.R = D["wheel_diameter"] / 2
        self.arch_r = self.R + B["arch_clearance"]
        wb = D["wheelbase"]
        self.y_front_axle, self.y_rear_axle = -wb / 2, wb / 2
        self.y_front = self.y_front_axle - (D["overall_length"] - wb - D["rear_overhang"])
        self.y_rear = self.y_rear_axle + D["rear_overhang"]
        self.bed_wall = B["bed_wall_thickness"]
        self.y_bed_front = self.y_rear - (D["bed_inner_length"] + 2 * self.bed_wall)
        self.y_cab_rear = self.y_bed_front - B["cab_bed_gap"]
        self.y_cab_front = self.y_cab_rear - B["cab_length"]

        # --- heights
        self.z0 = B["body_bottom"]
        self.z_sill = Y["sill_top"]
        self.z_belt = B["beltline"]
        self.z_sh = self.z_belt + Y["belt_shoulder"]
        self.z_roof_edge = self.H - Y["roof_crown"] - Y["roof_thickness"]  # roof underside at its edge
        self.z_hood = B["hood_top"]
        self.z_bed_floor_top = self.z_belt - D["bed_depth"]
        self.z_bed_floor_bot = self.z_bed_floor_top - Y["bed_floor_thickness"]
        # side skins reach below the body boxes, so the wheel arches wrap the tyres
        self.z_fender_bot = C["fender"]["bottom"]
        self.z_rocker = Y["rocker_bottom"]
        self.z_bed_side_bot = Y["bed_side_bottom"]   # ahead of the rear arch
        self.z_bed_skirt = Y["bed_skirt_bottom"]     # behind it
        # bed sides clear the rear bumper: above its top behind its front face
        self.z_bed_notch = C["bumper"]["rear_top"] + self.gap

        # --- side surface (outer skin) and greenhouse tumblehome
        self.side_x = self.W2 - Y["side_inset"]
        self.gh_x_belt = self.side_x - B["greenhouse_inset"]
        self.gh_x_top = self.gh_x_belt - B["greenhouse_top_inset"]
        self.pd = Y["pillar_depth"]
        self.pw = Y["pillar_width"]
        self.bpw = Y["b_pillar_width"]

        # --- front end
        self.y_bumper_front_back = self.y_front + C["bumper"]["depth"]
        self.y_bumper_rear_front = self.y_rear - C["bumper"]["depth"]
        self.fender_t = C["fender"]["thickness"]
        self.apron_out = self.side_x - self.fender_t - self.gap
        self.hood_hw = self.apron_out  # hood sits between the fenders' inner faces
        self.z_apron_top = (self.z_hood - C["hood"]["crown"] - C["hood"]["front_drop"]
                            - C["hood"]["thickness"] - self.gap)

        # --- B pillar: splits the side opening at the beltline
        open_f = self.a_y(self.z_belt) + self.pw / 2
        open_r = self.c_y(self.z_belt) - self.pw / 2
        self.b_y = lerp(open_f, open_r, Y["door_split"])

        # --- bed side arch region and armour band above it
        self.bed_inner_hw = D["bed_inner_width"] / 2

        # --- tyres: inner sidewall x (wheel centre at track / 2) at the sidewall's widest point
        self.tyre_inner_x = D["track"] / 2 - self.tyre_half_width()

    def steer_sweep(self, z_min, x_max):
        """Front tyre (positive side) swept over +-steering.lock_deg about its kingpin (vertical
        axis at x = steering.kingpin_x through the wheel centre), as a cylinder of radius R and
        the tyre's widest half-width. Returns (smallest x of the swept tyre above z_min,
        largest side-view distance from the wheel centre of the swept tyre at x <= x_max)."""
        import numpy as np
        S = self.C["steering"]
        step, n_w, n_c = S["sweep_samples"]
        kx, hw, R = S["kingpin_x"], self.tyre_half_width(), self.R
        n_d = int(round(S["lock_deg"] / step))
        d = np.radians(np.linspace(-S["lock_deg"], S["lock_deg"], 2 * n_d + 1))[:, None, None]
        w = np.linspace(-hw, hw, int(n_w) + 1)[None, :, None]
        a = np.linspace(0.0, 2 * math.pi, int(n_c), endpoint=False)[None, None, :]
        dx = self.D["track"] / 2 + w - kx
        yl, zl = R * np.cos(a), R * np.sin(a)
        x = kx + dx * np.cos(d) - yl * np.sin(d)
        y = dx * np.sin(d) + yl * np.cos(d)
        x, y, z = np.broadcast_arrays(x, y, R + zl)
        x_min = float(x[z >= z_min].min())
        r_max = float(np.hypot(y, z - R)[x <= x_max].max())
        return x_min, r_max

    def tyre_half_width(self):
        """Widest half-width of the tyre: parts/wheel.py bows the sidewall out between the
        tread edge (wheel_width / 2) and the bead, Wt + (Wb - Wt) f + (Wt - Wb) b sin(pi f)."""
        W = self.C["wheel"]
        Wt, Wb, b = self.D["wheel_width"] / 2, W["bead_width"] / 2, W["sidewall_bulge"]
        c = 1 / (math.pi * b) if b > 0 else 2.0
        f = math.acos(c) / math.pi if c < 1 else 0.0
        return Wt + (Wb - Wt) * f + (Wt - Wb) * b * math.sin(math.pi * f)

    # outer x of the body side at height z (no door bulge)
    def x_side(self, z):
        if z <= self.z_belt:
            return self.side_x
        if z <= self.z_sh:
            return lerp(self.side_x, self.gh_x_belt, (z - self.z_belt) / (self.z_sh - self.z_belt))
        return lerp(self.gh_x_belt, self.gh_x_top, (z - self.z_sh) / (self.z_roof_edge - self.z_sh))

    def _rake(self, z, amount):
        if z <= self.z_belt:
            return 0.0
        return amount * (z - self.z_belt) / (self.H - self.z_belt)

    # pillar centre lines (y) at height z
    def a_y(self, z):
        return self.y_cab_front + self.pw / 2 + self._rake(z, self.B["windshield_rake"])

    def c_y(self, z):
        return self.y_cab_rear - self.pw / 2 - self._rake(z, self.B["backlight_rake"])

    # door outlines: (front y, rear y) at height z
    def door_span(self, which, z):
        g = self.gap
        if which == "front":
            return self.a_y(z) + self.pw / 2 + g, self.b_y - self.bpw / 2 - g
        return self.b_y + self.bpw / 2 + g, self.c_y(z) - self.pw / 2 - g

    def door_z(self):
        return self.z_sill + self.gap, self.z_roof_edge - self.gap

    # outer x of a door skin at height z: bulged below the belt, tumblehome above
    def x_door(self, z):
        bulge = self.C["door"]["bulge"]
        z_bot = self.door_z()[0]
        if z <= self.z_belt:
            f = (z - z_bot) / (self.z_belt - z_bot)
            return self.side_x - bulge + bulge * math.sin(math.pi * f)
        return self.x_side(z) - bulge

    # roof outline
    def roof_y(self):
        return self.a_y(self.z_roof_edge) - self.pw / 2, self.c_y(self.z_roof_edge) + self.pw / 2

    def roof_top_z(self, x):
        """Top surface of the crowned roof at x (peak = overall_height on the centreline)."""
        rh = self.gh_x_top
        return self.z_roof_edge + self.Y["roof_thickness"] + self.Y["roof_crown"] * (1 - (x / rh) ** 2)

    def crown(self, f, amount=None):
        """Panel crown along a 0..1 parameter: 0 at the middle, -amount at both edges, so the
        crowned skin never sticks out past the flat surface it replaces."""
        c = self.Y["panel_crown"] if amount is None else amount
        return -c + c * math.sin(math.pi * min(1.0, max(0.0, f)))

    def bed_side_x(self, s, t):
        """Outer x (positive side) of a bed side skin: crowned, flared at the rear arch."""
        f = (t - self.z_bed_side_bot) / (self.z_belt - self.z_bed_side_bot)
        return self._flared(self.crown(f), self.arch_flare(s, t, self.y_rear_axle))

    def bed_side_edge_dist(self, co):
        """Distance of a point (either side) from the bed side's top, front and rear edges: the
        damage band keeps dents and petals off the tailgate's swing and the cab gap. Analytic,
        so the bed side and the armour plates on it mask their shared impacts the same way."""
        return min(self.z_belt - co.z, co.y - self.y_bed_front, self.y_rear - co.y)

    def armour_plate_specs(self):
        """(name, mounts_on, side sign, surface_x(y, z), y0, y1, z0, z1) for every armour plate,
        in fixed order (parts/armour_plates.py; the door and bed-side skins under the plates
        share their impacts)."""
        A = self.C["armour"]
        m = A["margin"]
        specs = []
        for which in ("front", "rear"):
            for sg, side in ((-1, "L"), (1, "R")):
                yf, yr = self.door_span(which, self.z_belt)
                z_bot = self.door_z()[0]
                specs.append((f"armour_door_{which}_{side}", f"door_{which}_{side}", sg,
                              lambda y, z: self.x_door(z), yf + m, yr - m, z_bot + m, self.z_belt - m))
        z_lo = self.R + self.arch_r + self.Y["flare_width"] + m  # above the flared arch lip
        n = A["bed_plates_per_side"]
        span = (self.y_rear - self.y_bed_front - (n + 1) * m) / n
        for sg, side in ((-1, "L"), (1, "R")):
            for k in range(n):
                y0 = self.y_bed_front + m + k * (span + m)
                specs.append((f"armour_bed_{side}_{k + 1}", "body", sg, self.bed_side_x,
                              y0, y0 + span, z_lo, self.z_belt - m))
        return specs

    def fender_x(self, s, t):
        """Outer x (positive side) of a front fender skin: crowned, flared at the front arch."""
        f = (t - self.z_fender_bot) / (self.z_hood - self.z_fender_bot)
        return self._flared(self.crown(f), self.arch_flare(s, t, self.y_front_axle))

    def _flared(self, crown, g):
        """Skin x: crown blended out where the flare takes over, so the lip is exactly flare out."""
        return self.side_x + crown * (1 - g) + self.C["fender"]["flare"] * g

    def window_frame_profile(self):
        """Closed (v, u) profile of a U-channel window frame: v into the opening, u across the
        panel; the glass slot opens towards the middle of the window."""
        Y = self.Y
        fw, fh = Y["window_frame_width"], Y["window_frame_half_depth"]
        sw, sd = Y["glass_slot_width"], Y["glass_slot_depth"]
        return [(0, -fh), (fw, -fh), (fw, -sw / 2), (fw - sd, -sw / 2),
                (fw - sd, sw / 2), (fw, sw / 2), (fw, fh), (0, fh)]

    # ---- window outlines: closed planar loops at the middle of each frame's U-channel.
    # Frames sweep window_frame_profile() along them; glass panes sit in their slots.
    def windshield_path(self):
        m = self.Y["windshield_margin"]
        zb, zt = self.z_belt + m, self.z_roof_edge - m
        corner = lambda sx, z: (sx * (self.x_side(z) - self.pd), self.a_y(z), z)
        return [corner(-1, zb), corner(1, zb), corner(1, zt), corner(-1, zt)]

    def back_wall_hw(self, z):
        return self.x_side(z) - self.pd

    def back_wall_y(self, x, z):
        """Rear face of the cab back wall: raked like the C pillars, crowned across."""
        hw = self.back_wall_hw(z)
        rake = self.y_cab_rear - self.pw / 2 - self.c_y(z)
        return self.y_cab_rear - rake + self.crown((x + hw) / (2 * hw))

    def rear_window_z(self):
        Y = self.Y
        return self.z_belt + Y["back_window_bottom"], self.z_roof_edge - Y["back_window_top"]

    def rear_window_path(self):
        Y = self.Y
        z_wb, z_wt = self.rear_window_z()
        mid = lambda x, z: (x, self.back_wall_y(x, z) - Y["back_wall_thickness"] / 2, z)
        xb, xt = self.back_wall_hw(z_wb) - Y["back_window_side"], self.back_wall_hw(z_wt) - Y["back_window_side"]
        return [mid(-xb, z_wb), mid(xb, z_wb), mid(xt, z_wt), mid(-xt, z_wt)]

    def door_window_z(self):
        D = self.C["door"]
        return self.z_belt + D["window_bottom_gap"], self.door_z()[1] - D["window_frame"]

    def door_window_path(self, which, sg):
        D = self.C["door"]
        fr = D["window_frame"]
        z_wb, z_wt = self.door_window_z()
        mid = lambda y, z: (sg * (self.x_door(z) - D["thickness"] / 2), y, z)
        (yfb, yrb), (yft, yrt) = self.door_span(which, z_wb), self.door_span(which, z_wt)
        return [mid(yfb + fr, z_wb), mid(yrb - fr, z_wb), mid(yrt - fr, z_wt), mid(yft + fr, z_wt)]

    def door_handle_centre(self, which, sg):
        """Exterior handle centre on the door's outer skin (the door and its armour plate keep
        damage away from it)."""
        D = self.C["door"]
        z = D["handle_z"]
        return (sg * self.x_door(z), self.door_span(which, z)[1] - D["handle_from_rear"], z)

    def tailgate_latch_centre(self):
        """Latch centre on the tailgate's crowned outer face (centre line)."""
        T = self.C["tailgate"]
        z0, z1 = self.z_bed_floor_top + self.gap, self.z_belt
        z = T["latch_z"]
        return (0.0, self.y_rear + self.crown((z - z0) / (z1 - z0)), z)

    def arch_flare(self, s, t, sc):
        """Flare weight 0..1 of an arch lip: 1 on the flat lip band (flare_lip from the arch
        edge), easing to 0 at flare_width from the edge."""
        d = math.hypot(s - sc, t - self.R) - self.arch_r
        lip, w = self.Y["flare_lip"], self.Y["flare_width"]
        if d <= lip + 1e-9:
            return 1.0
        u = min(1.0, (d - lip) / (w - lip))
        return 1.0 - u * u * (3.0 - 2.0 * u)  # smoothstep: no crease at the lip (thick
                                              # solidified skins would fold behind a crease)
