"""Shared door builder for parts/door_front.py and parts/door_rear.py. Not a part."""
import math

import bmesh
from mathutils import Vector, kdtree

import _damage
import _layout
import _mesh

BODY, TRIM, BAR, STEEL = 0, 1, 2, 3  # material slots (door_materials)


def door_materials(C):
    """Paint, door card (interior), exterior handle (black bar), inner lever (bare steel)."""
    I, A, X = C["interior"], C["addons"], C["axles"]
    return [_mesh.material(C["body"]["material"], C["body"]["color"]),
            _mesh.material(I["material"], I["color"]),
            _mesh.material(A["material"], A["color"]),
            _mesh.material(X["material"], X["color"])]


def card_reach(C):
    """How far the door card (with its armrest) reaches into the cab from the inner skin."""
    D = C["door"]
    return D["card_gap"] + D["card_thickness"] + D["armrest_depth"]


def damage_filters(L, which, sg):
    """(where, mask) for a door's damage: sites below the beltline (less site_margin) and off
    the exterior handle; displacement fades out towards the beltline over a full dent radius (a
    short fade folds the skin), around the handle and at the front, rear and bottom edges
    (door.damage_edge). The door's armour plate masks the impacts it shares with the door skin
    the same way."""
    C = L.C
    D = C["door"]
    margin = C["damage"]["site_margin"]
    ramp = C["damage"]["dent_radius"][1]
    z_bot = L.door_z()[0]
    band, edge_ramp = D["damage_edge"]

    def lower(co):
        f = max(0.0, min(1.0, (L.z_belt - co.z) / ramp))
        # the front, rear and bottom edges stay put (shut faces, swing clearance, chamfer)
        yf, yr = L.door_span(which, co.z)
        e = max(0.0, min(1.0, (min(co.z - z_bot, co.y - yf, yr - co.y) - band) / edge_ramp))
        return f * f * (3 - 2 * f) * e * e * (3 - 2 * e)

    return _damage.keepout(L.door_handle_centre(which, sg), D["handle_keepout"], D["handle_fade"],
                           where=lambda co: co.z < L.z_belt - margin, mask=lower)


def plate_impacts(L, which, sg):
    """Impact sites of the armour plate on this door (shared by the door skin and the plate),
    judged on the door's outer skin surface; returns (sites, that surface's P(y, z))."""
    name = f"door_{which}_{'L' if sg < 0 else 'R'}"
    P = lambda y, z: Vector((sg * L.x_door(z), y, z))
    where, _ = damage_filters(L, which, sg)
    for pname, mounts_on, _, _, y0, y1, z0, z1 in L.armour_plate_specs():
        if mounts_on == name:
            return _damage.impact_sites(L.C, pname, (y0, y1, z0, z1), P, where), P
    return [], P


def door(L, which, sg, coll, mats):
    """One door, three damage states on one hinge: a skin with a window opening (a ring of
    quads frames it), thickened inward along X, the window frame with its glass slot, the door
    card on the inside (armrest, map pocket, speaker grille, inner release lever) and the
    exterior pull handle near the rear edge (it stands through the armour plate).
    which: "front" | "rear"; sg: -1 left, +1 right. Hinge empty on the front edge, axis Z.
    Damage stays on the lower door (below the beltline) and away from the handle."""
    C = L.C
    D = C["door"]
    A = C["armour"]
    fr = D["window_frame"]
    z_bot, z_top = L.door_z()
    z_wb, z_wt = L.door_window_z()
    yf0, yr0 = L.door_span(which, L.z_belt)
    side = "L" if sg < 0 else "R"
    name = f"door_{which}_{side}"
    hc = L.door_handle_centre(which, sg)
    where, mask = damage_filters(L, which, sg)
    x_in = lambda z: L.x_door(z) - D["thickness"]          # inner skin (undamaged), positive side
    X = lambda x: Vector((sg * x, 0, 0))

    def skin_push(sh):
        """push(y, z): the deepest inward move of any damaged skin vertex (torn rims included)
        within card_probe of (y, z) in the door plane. card_probe spans a whole card cell
        diagonally, so every corner of a cell is pushed at least as far as the skin anywhere
        over that cell, and the bilinear card face stays behind it (0 when intact)."""
        verts = sorted({v for f in sh.faces for v in f.verts}, key=lambda v: tuple(v.co))
        kd = kdtree.KDTree(len(verts))
        depth = []
        for i, v in enumerate(verts):
            kd.insert(Vector((0.0, v.co.y, v.co.z)), i)
            depth.append(L.x_door(v.co.z) - sg * v.co.x)
        kd.balance()
        r = D["card_probe"]

        def push(y, z):
            return max([0.0] + [depth[i] for _, i, _ in kd.find_range(Vector((0.0, y, z)), r)])
        return push

    def card(bm, e, bend):
        """Door card and everything on it; returns the shells (their verts get pushed). bend: the
        pieces on the card are split at e so they can follow a dent (damaged states); intact they
        are single boxes that only take the chamfer."""
        yc0, yc1 = yf0 + D["card_margin"], yr0 - D["card_margin"]
        zc0, zc1 = z_bot + D["card_margin"], L.z_belt - D["card_top_gap"]
        at = lambda f: yc0 + (yc1 - yc0) * f
        back = lambda z: x_in(z) - D["card_gap"]
        face = lambda z: back(z) - D["card_thickness"]          # cab-side face of the card
        emb = D["card_embed"]
        shells = []
        sh = _mesh.Shell(bm, TRIM)
        ys, zs = _layout.breaks(yc0, yc1, e), _layout.breaks(zc0, zc1, e)
        _mesh.grid(sh, [[(y, z) for y in ys] for z in zs], lambda y, z: Vector((sg * back(z), y, z)))
        sh.thicken_along((-sg * D["card_thickness"], 0, 0))
        shells.append(sh)

        def slab(y0, y1, z0, z1, depth, mat=TRIM, bevel=True):
            """Box on the card face from y0..y1, z0..z1, standing `depth` into the cab."""
            zm = (z0 + z1) / 2
            xa, xb = face(zm) + emb, face(zm) - depth
            s = _mesh.Shell(bm, mat, bevel=bevel)
            _mesh.box(s, min(sg * xa, sg * xb), max(sg * xa, sg * xb), y0, y1, z0, z1, e if bend else y1 - y0)
            shells.append(s)
            return xb

        a0, a1 = D["armrest_span"]
        slab(at(a0), at(a1), *D["armrest_z"], D["armrest_depth"])
        p0, p1 = D["pocket_span"]
        slab(at(p0), at(p1), zc0, zc0 + D["pocket_height"], D["pocket_depth"])
        sf, sz = D["speaker_at"]
        s = _mesh.Shell(bm, BAR, bevel=False)
        _mesh.disc_prism(s, Vector((sg * face(sz), at(sf), sz)), X(-1), D["speaker_radius"], D["speaker_sides"],
                         -emb, D["speaker_depth"])
        shells.append(s)
        hf, hz = D["inner_handle_at"]
        bl, bh, bd = D["inner_bezel"]
        yh = at(hf)
        out = slab(yh - bl / 2, yh + bl / 2, hz - bh / 2, hz + bh / 2, bd, bevel=False)
        ll, lh, lt = D["inner_lever"]
        x0 = out - D["inner_lever_standoff"]
        s = _mesh.Shell(bm, STEEL, bevel=False)
        # lever: its front (hinge-side) end sinks back into the bezel as the pivot
        _mesh.box(s, min(sg * (x0 - lt), sg * (out + emb)), max(sg * (x0 - lt), sg * (out + emb)),
                  yh - ll / 2, yh - ll / 2 + lt, hz - lh / 2, hz + lh / 2, e)
        shells.append(s)
        s = _mesh.Shell(bm, STEEL, bevel=False)
        _mesh.box(s, min(sg * (x0 - lt), sg * x0), max(sg * (x0 - lt), sg * x0),
                  yh - ll / 2, yh + ll / 2, hz - lh / 2, hz + lh / 2, e)
        shells.append(s)
        return shells

    def handle(bm):
        """Pull handle: a round bar bent into a U, posts through the armour plate into the skin,
        square bolt pads on the plate face."""
        x_skin, yh, zh = abs(hc[0]), hc[1], hc[2]
        x_plate = x_skin + A["standoff"] + A["thickness"]
        x_grip = x_plate + D["handle_standoff"]
        half = D["handle_length"] / 2
        emb = D["card_embed"]
        P = lambda x, y: Vector((sg * x, y, zh))
        path = [P(x_skin - emb, yh - half), P(x_grip, yh - half), P(x_grip, yh + half), P(x_skin - emb, yh + half)]
        rad, steps = D["handle_bend"]
        _mesh.tube(_mesh.Shell(bm, BAR, bevel=False), _mesh.fillet(path, rad, int(steps)),
                   D["handle_radius"], int(D["handle_sides"]))
        pl, ph, pt = D["handle_pad"]
        for y in (yh - half, yh + half):
            s = _mesh.Shell(bm, BAR, bevel=False)
            xa, xb = x_plate - emb, x_plate + pt
            _mesh.box(s, min(sg * xa, sg * xb), max(sg * xa, sg * xb), y - pl / 2, y + pl / 2, zh - ph / 2, zh + ph / 2, pl)

    def make_bm(state):
        e = _damage.edge(C, D["edge_length"], state)
        zs = _layout.breaks(z_bot, L.z_belt, e)[:-1] + [L.z_belt, L.z_sh] + _layout.breaks(z_wb, z_wt, e) + [z_top]
        n_in = _layout.segs(yr0 - yf0 - 2 * fr, e)
        rows = []
        for z in zs:
            yf, yr = L.door_span(which, z)
            inner = [yf + fr + (yr - yf - 2 * fr) * i / n_in for i in range(n_in + 1)]
            rows.append([(yf, z)] + [(y, z) for y in inner] + [(yr, z)])
        jb, jt = zs.index(z_wb), zs.index(z_wt)
        last = len(rows[0]) - 2
        bm = bmesh.new()
        sh = _mesh.Shell(bm, BODY)
        _mesh.grid(sh, rows, lambda y, z: Vector((sg * L.x_door(z), y, z)),
                   lambda i, j: jb <= j < jt and 1 <= i < last)
        sites, P = plate_impacts(L, which, sg)
        # the plate's impacts are this skin's dents too; the whole inward move is capped, so the
        # card (pushed behind the skin) never reaches the dash and seats (interior.dash_half_width)
        dmg = _damage.skin(sh, C, name, state, (sg, 0, 0), e, where=where, mask=mask,
                           depth_max=D["crush_max"], shared=_damage.shared_dents(C, sites, P))
        push = skin_push(sh) if state != "intact" else None
        # pure translation inward: solidify's normal offset folds the inner skin under the
        # beltline shoulder once the rows get finer (damaged states)
        sh.thicken_along((-sg * D["thickness"], 0, 0))
        dmg.tag_rims()
        # window frame with glass slot, centred in the door's thickness, around the opening
        _mesh.ring_sweep(_mesh.Shell(bm, BODY, bevel=False), L.door_window_path(which, sg), L.window_frame_profile())
        # the card keeps its intact grid in every state (a finer one doubled the damaged doors'
        # triangles); the push probes card_probe around each point, so it still clears dent peaks
        shells = card(bm, D["card_edge"], state != "intact")
        if push:  # the card follows the dented inner skin behind it
            # a pushed card is not chamfered: the push (deepest skin point within card_probe) steps
            # from row to row, and bevel clamps its chamfer to nothing on the zigzag edges
            nob = bm.faces.layers.int[_mesh.NOBEVEL]
            for s in shells:
                for f in s.faces:
                    f[nob] = 1
            for v in sorted({v for s in shells for f in s.faces for v in f.verts}, key=lambda v: tuple(v.co)):
                v.co.x -= sg * push(v.co.y, v.co.z)
        handle(bm)
        shut_face(bm)
        return bm

    hinge = (sg * L.side_x, yf0, (z_bot + L.z_belt) / 2)

    def shut_face(bm):
        """Rear (shut) face as an arc about the hinge axis: no point of the door lies farther from
        the axis than the outer skin's rear corner at its height, so the door turns away from the
        pillar behind it. Inboard points of the rear edge (door thickness, tumblehome) move
        forward by at most a few millimetres; the pillar keeps its face, the gap opens inward."""
        hx, hy = hinge[0], hinge[1]
        for v in bm.verts:
            z = min(max(v.co.z, z_bot), z_top)
            dx_skin = L.side_x - L.x_door(z)  # inboard distance of the outer skin from the axis
            r2 = (L.door_span(which, z)[1] - hy) ** 2 + dx_skin ** 2
            dx, dy = sg * (hx - v.co.x), v.co.y - hy
            if dy > 0 and dx * dx + dy * dy > r2 and dx * dx < r2:
                v.co.y = hy + (r2 - dx * dx) ** 0.5
    return _damage.build_states(name, make_bm, coll, mats, f"{name}_hinge", hinge, (0, 0, 1), "hinge", C,
                                {"mounts_on": "body"})
