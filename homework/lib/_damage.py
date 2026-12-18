"""Damage states: intact, dented, broken (a copy of pickup-4x4 parts/_damage.py). Builds nothing.

Damage is applied to a part's open skin (a _mesh.Shell before it is thickened):
  dents  skin points move along the panel's inward normal: elliptical sites (glancing hits are
         long creases) with a sharp impact centre and a smooth rim (damage.dent_peak)
  holes  (broken) skin faces inside a jagged outline are dropped; the torn edge is jittered
         in-plane, the area around the hole is dished in and a band of metal along the outline
         curls inward about a hinge line (petals, damage.lip_*). Thickening then closes the torn
         rim; tag_rims() thins that rim to damage.lip_thickness (sheet metal, not a cut through
         a thick slab). Every state is a closed, quad-only solid. Torn rims are tagged no-bevel:
         their short, jagged edges cannot take the chamfer.
Closed beams (bumpers) have no open skin: their broken state drops faces from the closed,
already chamfered box and thickens what is left into a thin sheet shell (damaged_box).
Sites come from random.Random(seed + damage.seed_offset + crc32(name)); dented and broken use
the same sites, so the broken state is the dented one hit harder (plus damage.broken_dents more).
A skin under an armour plate and the plate take the same impacts (impact_sites, keyed by the
plate), with the same mask, so they dent together and the plate never sinks into the skin.
"""
import json
import math
import random
import zlib

import bmesh
from mathutils import Vector, kdtree

import _mesh


RECORD = []  # damage sites of the state being built; build_states stores them on its mesh


def _sites_json(M):
    """RECORD in the mesh's frame (M = attach matrix), as the mesh's damage_sites property:
    [{n, dents: [x, y, z, radius, depth], holes: [x, y, z, radius]}], read by the texture
    tools for the dent and tear masks."""
    Mi = M.inverted()
    R = Mi.to_3x3()
    out = []
    for s in RECORD:
        loc = lambda p: [round(c, 6) for c in Mi @ Vector(p[:3])] + [round(c, 6) for c in p[3:]]
        out.append({"n": [round(c, 6) for c in (R @ Vector(s["n"])).normalized()],
                    "dents": [loc(d) for d in s["dents"]], "holes": [loc(h) for h in s["holes"]]})
    return json.dumps(out, separators=(",", ":"))


def rng(C, name):
    return random.Random(C["meta"]["seed"] + C["damage"]["seed_offset"] + zlib.crc32(name.encode()))


def edge(C, base, state):
    """Skin edge length for a state: damaged skins are meshed finer so dents and tears read."""
    return base if state == "intact" else base * C["damage"]["edge_scale"]


def _frame(n):
    n = Vector(n).normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    u = (ref - n * ref.dot(n)).normalized()
    return n, u, n.cross(u)


def _bump(x):
    return (1.0 - x * x) ** 2 if x < 1.0 else 0.0


def _dent_shape(x, peak):
    """Dent profile 0..1 over x = elliptical distance / radius: a smooth bell blended with an
    impact cone (sharp centre, smooth rim) by `peak`."""
    if x >= 1.0:
        return 0.0
    return (1.0 - peak) * (1.0 - x * x) ** 2 + peak * (1.0 - x) ** 2


class Dent:
    """One dent site: centre, radius, depth, aspect (long axis / short axis) and the angle of
    its long axis in the panel plane (from the frame's u axis)."""

    def __init__(self, c, r, depth, aspect=1.0, angle=0.0):
        self.c, self.r, self.depth, self.aspect, self.angle = Vector(c), r, depth, aspect, angle

    def x(self, co, n, u, w):
        """Elliptical distance of co from the centre, in radii (1 = dent edge)."""
        rel = co - self.c
        a, b, h = rel.dot(u), rel.dot(w), rel.dot(n)
        ca, sa = math.cos(self.angle), math.sin(self.angle)
        p, q = a * ca + b * sa, -a * sa + b * ca
        s = math.sqrt(self.aspect)
        return math.sqrt((p / (self.r * s)) ** 2 + (q * s / self.r) ** 2 + (h / self.r) ** 2)


def _dent_params(rnd, D):
    """Depth, aspect and angle of one dent (drawn in this order)."""
    return rnd.uniform(*D["dent_depth"]), rnd.uniform(*D["dent_aspect"]), rnd.uniform(0.0, math.pi)


def impact_sites(C, key, rect, P, where=None):
    """Dents shared by a skin and the armour plate over it: [(s, t, r, depth, aspect, angle)] in
    the panel's (s, t) parameters, inside rect = (s0, s1, t0, t1) (the plate's outline). P(s, t)
    is the skin surface point both callers judge `where` on, so they pick the same sites; each
    caller puts the centre on its own surface. Same draws for every damage state."""
    D = C["damage"]
    rnd = rng(C, key + "_impact")
    s0, s1, t0, t1 = rect
    out = []
    for _ in range(40 * D["plate_dents"]):
        if len(out) == D["plate_dents"]:
            break
        r = rnd.uniform(*D["dent_radius"])
        s, t = rnd.uniform(s0, s1), rnd.uniform(t0, t1)
        depth, asp, ang = _dent_params(rnd, D)
        if where is not None and not where(P(s, t)):
            continue
        if any(math.hypot(s - a, t - b) < D["dent_spacing"] * (r + q) for a, b, q, _, _, _ in out):
            continue
        out.append((s, t, r, depth, asp, ang))
    return out


def _vkey(v):
    return tuple(round(c, 7) for c in v.co)


def _boundary_verts(faces):
    fs = set(faces)
    out = set()
    for f in faces:
        for e in f.edges:
            if sum(1 for g in e.link_faces if g in fs) == 1:
                out.update(e.verts)
    return sorted(out, key=_vkey)


def _sites(rnd, faces, count, rad, margin, spacing, where, inside):
    """Up to `count` (centre, radius) sites at face centres. inside=True keeps the whole
    site (radius included) inside the skin outline; otherwise only its centre."""
    bverts = [v.co.copy() for v in _boundary_verts(faces)]
    cands = []
    for f in faces:
        c = f.calc_center_median()
        if where is None or where(c):
            cands.append((c, min(((c - b).length for b in bverts), default=1e9)))
    sites = []
    if not cands:
        return sites
    for _ in range(40 * count):
        if len(sites) == count:
            break
        r = rnd.uniform(*rad)
        c, dmin = cands[rnd.randrange(len(cands))]
        if dmin < margin + (r if inside else 0.0):
            continue
        if any((c - s).length < spacing * (r + sr) for s, sr in sites):
            continue
        sites.append((c.copy(), r))
    if not sites:  # small skin: one site as large as fits at the deepest point
        c, dmin = max(cands, key=lambda cd: cd[1])
        r = min(rad[1], dmin - margin) if inside else rad[0]
        if r >= rad[0] * 0.5:
            sites.append((c.copy(), r))
    return sites


def _outline(rnd, r, C):
    """Jagged hole outline: radius as a function of angle."""
    D = C["damage"]
    terms = [(rnd.uniform(0.5, 1.0), rnd.uniform(0.0, 2 * math.pi), k) for k in D["hole_lobes"]]
    norm = sum(a for a, _, _ in terms)
    jag = D["hole_jag"]
    return lambda th: r * (1.0 + jag * sum(a * math.sin(k * th + ph) for a, ph, k in terms) / norm)


def _corners_ok(f, lim, fold=None):
    """Every corner of face f turns the same way about its (Newell) normal, by at least lim
    (sine of the corner angle): no bow-tie, no concave or collapsed corner. With fold (cosine),
    a quad also bends no further than that across either diagonal (its triangles unwrap without
    stretch)."""
    vs = [v.co for v in f.verts]
    k = len(vs)
    if fold is not None and k == 4:
        for i in (0, 1):
            a, b, c, d = vs[i], vs[i + 1], vs[i + 2], vs[(i + 3) % 4]
            n1, n2 = (b - a).cross(c - a), (c - a).cross(d - a)
            if n1.length < 1e-12 or n2.length < 1e-12 or n1.normalized().dot(n2.normalized()) < fold:
                return False
    nrm = Vector((0.0, 0.0, 0.0))
    for i in range(k):
        a, b = vs[i], vs[(i + 1) % k]
        nrm += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
    if nrm.length < 1e-12:
        return False
    nrm.normalize()
    for i in range(k):
        e0, e1 = vs[i] - vs[i - 1], vs[(i + 1) % k] - vs[i]
        if e0.length < 1e-9 or e1.length < 1e-9 or e0.cross(e1).dot(nrm) < lim * e0.length * e1.length:
            return False
    return True


def _untangle(faces, pre, lim, rounds, fold=None):
    """The tear and the lip move vertices in-plane; where that crosses a vertex over its
    neighbour (a bow-tie or concave quad), every vertex of the face is pulled halfway back
    towards `pre` (its place before the tear), until all kept faces pass or `rounds` run out."""
    t = {}
    for _ in range(rounds):
        bad = sorted((f for f in faces if not _corners_ok(f, lim, fold)), key=lambda f: _vkey(f.verts[0]))
        if not bad:
            return
        for f in bad:
            for v in f.verts:
                if v not in pre:
                    continue
                full = t.get(v, 1.0)
                cur = pre[v].lerp(v.co, 1.0 / full) if full > 0 else pre[v]  # the vertex's full move
                t[v] = full * 0.5
                v.co = pre[v].lerp(cur, t[v])


def _fans(v, keep):
    """Edge-connected groups of kept faces around v (more than one = bow-tie vertex)."""
    faces = [f for f in v.link_faces if f in keep]
    groups = []
    while faces:
        grp, stack = [faces.pop(0)], None
        stack = list(grp)
        while stack:
            g = stack.pop()
            for e in g.edges:
                if v not in e.verts:
                    continue
                for h in e.link_faces:
                    if h in faces:
                        faces.remove(h)
                        grp.append(h)
                        stack.append(h)
        groups.append(grp)
    return groups


def _islands(keep):
    seen, out = set(), []
    for f in keep:
        if f in seen:
            continue
        comp, stack = [], [f]
        seen.add(f)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h in keep and h not in seen:
                        seen.add(h)
                        stack.append(h)
        out.append(comp)
    return out


class _Damage:
    """Damage applied to a set of faces; call tag_rims() after the faces are thickened."""

    def __init__(self, sh, C, name, state, outward, edge_len, faces, where=None, mask=None,
                 depth_max=None, face_ok=None, shared=(), shared_mask=None, shared_cap=None):
        """shared: Dents of impact_sites (centres on this surface). Without shared_mask they join
        this skin's own dents under one cap; with it (an armour plate) they move the skin by
        min(shared_cap, depth) x shared_mask, on top of its own capped damage."""
        self.sh, self.bm, self.C = sh, sh.bm, C
        self.rim_edges = []
        self.lip_t = C["damage"]["lip_thickness"]
        self.taper = C["damage"]["lip_taper"]
        if state == "intact":
            return
        D = C["damage"]
        rnd = rng(C, name)
        n, u, w = _frame(outward)
        cand = [f for f in faces if face_ok is None or face_ok(f)]
        verts = sorted({v for f in faces for v in f.verts}, key=_vkey)
        mask = mask or (lambda co: 1.0)
        self.mask = mask
        cap = depth_max if depth_max is not None else 1e9
        scap = shared_cap if shared_cap is not None else cap

        # remember which skin edges are soft and which are hard in the undamaged design (see
        # _mesh.SOFT, _mesh.HARD): damage and the tapered back skin keep every crease chamfered
        # (or not) along its whole length, so no chamfer stops mid-line
        soft = self.bm.edges.layers.int.get(_mesh.SOFT) or self.bm.edges.layers.int.new(_mesh.SOFT)
        hard = self.bm.edges.layers.int.get(_mesh.HARD) or self.bm.edges.layers.int.new(_mesh.HARD)
        fs = set(faces)
        self.bm.normal_update()
        lim = math.radians(C["finish"]["hard_angle_deg"])
        for f in faces:
            for e in f.edges:
                if sum(1 for g in e.link_faces if g in fs) == 2:
                    if e.calc_face_angle(0.0) <= lim:
                        e[soft] = 1
                    else:
                        e[hard] = 1
                else:  # the outline: thickening turns it into a corner, chamfered all along
                    e[hard] = 1

        # dents (same sites, depths and shapes in both damaged states; broken adds a few more)
        sites = _sites(rnd, cand, D["dents"], D["dent_radius"], D["site_margin"], D["dent_spacing"], where, False)
        dents = [Dent(c, r, *_dent_params(rnd, D)) for c, r in sites]
        # whole jagged outline (radius up to (1 + jag) r, plus the edge snap) stays inside
        reach = 1.0 + D["hole_jag"]
        hrad = [r * reach for r in D["hole_radius"]]
        holes = _sites(rnd, cand, D["holes"], hrad, D["site_margin"] + D["tear_snap"] * edge_len, 1.0, where, True)
        holes = [(c, r / reach) for c, r in holes]
        outlines = [_outline(rnd, r, C) for _, r in holes]
        jit = [(rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0.5, 1.0)) for _ in range(4096)]
        extra = _sites(rnd, cand, D["broken_dents"], D["dent_radius"], D["site_margin"], D["dent_spacing"], where, False)
        extra = [Dent(c, r, *_dent_params(rnd, D)) for c, r in extra]
        petals = [(rnd.randint(*D["lip_petals"]), rnd.uniform(0.0, 2 * math.pi)) for _ in holes]
        broken = state == "broken"
        scale = D["broken_dent_scale"] if broken else 1.0
        own = dents + (extra if broken else [])
        shared = list(shared)
        if shared_mask is None:  # the skin under a plate: its impacts are this skin's dents too
            own, shared = own + shared, []
        self.dents, self.holes = own + shared, holes
        RECORD.append({"n": list(n),
                       "dents": [list(d.c) + [d.r * math.sqrt(d.aspect), d.depth * scale] for d in own + shared],
                       "holes": [list(c) + [r] for c, r in holes] if broken else []})
        peak = D["dent_peak"]
        field = lambda ds, co: sum(d.depth * scale * _dent_shape(d.x(co, n, u, w), peak) for d in ds)
        used = {}  # inward move so far (before the mask), against cap
        for v in verts:
            co = v.co.copy()
            used[v] = min(cap, field(own, co))
            move = used[v] * mask(co)
            if shared:
                move += min(scap, field(shared, co)) * shared_mask(co)
            v.co -= n * move
        if not broken:
            return

        # holes: drop faces inside the jagged outlines
        keep = set(faces)
        removed = set()
        for (c, r), R in zip(holes, outlines):
            for f in faces:
                if f not in keep or (face_ok and not face_ok(f)):
                    continue
                rel = f.calc_center_median() - c
                x, y, h = rel.dot(u), rel.dot(w), rel.dot(n)
                if abs(h) < r and math.hypot(x, y) < R(math.atan2(y, x)):
                    keep.discard(f)
                    removed.add(f)
        # no bow-tie vertices, no slivers hanging by a corner, no crumbs
        changed = True
        while changed:
            changed = False
            for v in sorted({v for f in removed for v in f.verts}, key=_vkey):
                groups = _fans(v, keep)
                if len(groups) > 1:
                    groups.sort(key=len, reverse=True)
                    for grp in groups[1:]:
                        for f in grp:
                            keep.discard(f)
                            removed.add(f)
                    changed = True
            for isl in _islands(keep):
                if len(isl) < D["min_part_faces"]:
                    for f in isl:
                        keep.discard(f)
                        removed.add(f)
                    changed = True
        torn = sorted({v for f in removed for v in f.verts if any(g in keep for g in v.link_faces)}, key=_vkey)
        torn_set = set(torn)

        # tear: torn edge points slide towards the jagged outline (not the cell staircase),
        # jitter in-plane and bend inward; the bend fades with distance from the hole
        j, snap = D["tear_jitter"] * edge_len, D["tear_snap"] * edge_len
        pre = {v: v.co.copy() for v in verts}  # after the dents, before the tear and the lip
        for k, v in enumerate(torn):
            best =min(range(len(holes)), key=lambda i: (v.co - holes[i][0]).length / holes[i][1])
            c = holes[best][0]
            rel = v.co - c
            x, y = rel.dot(u), rel.dot(w)
            rho, th = math.hypot(x, y), math.atan2(y, x)
            if rho > 1e-9:
                move = max(-snap, min(snap, outlines[best](th) - rho))
                v.co += (u * x + w * y) * (move / rho)
            a, b, _ = jit[k % len(jit)]
            v.co += u * (a * j) + w * (b * j)
        # dish around the hole, then the lip: the band within lip_width of the outline curls
        # inward about a hinge line lip_width out (constant curvature, the angle varies petal by
        # petal), so the torn edge stands as a bent sheet, not a flat cut-out
        hw = D["lip_width"]
        lo, hi = (math.radians(a) for a in D["lip_curl_deg"])
        for k, v in enumerate(verts):
            if not v.link_faces or not any(g in keep for g in v.link_faces):
                continue
            co = v.co.copy()
            bend = max((_bump((co - c).length / (D["tear_reach"] * r)) for c, r in holes), default=0.0)
            want = D["tear_depth"] * bend * (jit[k % len(jit)][2] if v in torn_set else 1.0)
            if not holes:  # no hole fitted this skin: dents only
                continue
            best = min(range(len(holes)), key=lambda i: (co - holes[i][0]).length / holes[i][1])
            rel = co - holes[best][0]
            x, y = rel.dot(u), rel.dot(w)
            rho, th = math.hypot(x, y), math.atan2(y, x)
            d = min(hw, hw - (rho - outlines[best](th))) if rho > 1e-9 else 0.0
            radial = 0.0
            if d > 0.0:
                p, ph = petals[best]
                phi = lo + (hi - lo) * (0.5 + 0.5 * math.sin(p * th + ph))
                kap = phi / hw
                radial = d - math.sin(kap * d) / kap
                want += (1.0 - math.cos(kap * d)) / kap
            got = min(max(0.0, cap - used[v]), want)
            m = mask(co)
            v.co -= n * got * m
            if radial > 0.0 and want > 1e-12:  # the lip folds back as far as it may sink
                v.co += (u * x + w * y) * (radial * got / want * m / rho)
        _untangle({f for f in faces if f in keep}, pre, D["tear_min_corner_sin"], D["tear_untangle_rounds"],
                  math.cos(math.radians(D["tear_max_fold_deg"])))

        bmesh.ops.delete(self.bm, geom=sorted(removed, key=lambda f: _vkey(f.verts[0])), context="FACES")
        sh.faces = [f for f in sh.faces if f.is_valid]
        self.rim_edges = [e for v in torn for e in v.link_edges
                          if e.is_valid and e.is_boundary and all(x in torn_set for x in e.verts)]
        self.skin_faces = set(sh.faces)

    def _taper(self, rim):
        """Slabs thickened by a pure translation (doors, bed sides): the back skin comes out to
        the torn rim gradually, lip_thickness at the rim to full thickness lip_taper away, so a
        thick slab ends in a sheet at the hole without a back face folding past the hard angle.
        Every back point is its front point plus the translation, so the pairs are exact."""
        vec = self.sh.thick_vec
        full = vec.length
        step = vec / full
        key = lambda co: tuple(round(c, 6) for c in co)
        pos = {key(v.co): v for v in self.bm.verts}
        rim_pts = sorted(rim, key=_vkey)
        kd = kdtree.KDTree(len(rim_pts))
        for i, v in enumerate(rim_pts):
            kd.insert(v.co, i)
        kd.balance()
        for a in sorted({v for f in self.skin_faces for v in f.verts}, key=_vkey):
            dist = kd.find(a.co)[2]
            if dist >= self.taper:
                continue
            b = pos.get(key(a.co + vec))
            if b is None or b is a:
                continue
            u = dist / self.taper
            # the skin's damage mask scales the thinning too: where the skin may not deform
            # (near the beltline crease, the shut lines) the slab keeps its thickness
            thin = (full - self.lip_t) * (1.0 - u * u * (3 - 2 * u)) * self.mask(a.co)
            b.co = a.co + step * (full - thin)

    def tag_rims(self):
        """After thickening: thin each torn rim to damage.lip_thickness (the back copy of every
        rim point slides along the rim face towards it), so a hole shows the edge of a sheet, and
        mark the rim faces no-bevel (not the skin faces next to them: a large skin cell would
        carry the tag to the panel's outline)."""
        layer = self.bm.faces.layers.int[_mesh.NOBEVEL]
        rim = {v for e in self.rim_edges for v in e.verts}
        tapered = bool(self.rim_edges) and getattr(self.sh, "thick_vec", None) is not None
        if tapered:
            self._taper(rim)
        moved = set()
        pre = {}
        for e in self.rim_edges:
            for f in e.link_faces:
                if f in self.skin_faces:
                    continue
                f[layer] = 1
                if tapered:
                    continue
                loop = list(f.verts)
                for a in e.verts:
                    i = loop.index(a)
                    for b in (loop[i - 1], loop[(i + 1) % len(loop)]):
                        if b in rim or b in moved:
                            continue
                        span = b.co - a.co
                        pre[b] = b.co.copy()
                        if span.length > self.lip_t:
                            b.co = a.co + span.normalized() * self.lip_t
                        moved.add(b)
        if pre:
            # on a steep lip the slide runs along the panel: no back face may bow-tie over it
            D = self.C["damage"]
            back = {f for v in pre for f in v.link_faces if not f[layer]}
            _untangle(back, pre, D["tear_min_corner_sin"], D["tear_untangle_rounds"],
                      math.cos(math.radians(D["tear_max_fold_deg"])))


def outline_mask(faces, C):
    """mask(co): 0 within damage.edge_band of the skin's outline (its boundary edges, before
    damage), rising smoothly to 1 over damage.edge_ramp further in. For skins next to a moving
    panel, so a dent or a torn petal never crosses the shut gap into it."""
    D = C["damage"]
    fs = set(faces)
    pts = []
    for f in faces:
        for e in f.edges:
            if sum(1 for g in e.link_faces if g in fs) == 1:
                a, b = e.verts[0].co.copy(), e.verts[1].co.copy()
                n = max(1, math.ceil((b - a).length / D["edge_sample"]))
                pts += [a.lerp(b, k / n) for k in range(n + 1)]
    kd = kdtree.KDTree(len(pts))
    for i, p in enumerate(pts):
        kd.insert(p, i)
    kd.balance()
    band, ramp = D["edge_band"], D["edge_ramp"]

    def mask(co):
        t = max(0.0, min(1.0, (kd.find(co)[2] - band) / ramp))
        return t * t * (3 - 2 * t)
    return mask


def keepout(centre, radius, fade, where=None, mask=None):
    """(where, mask) that keep damage off a fitting (handle, latch) at `centre`: no site centre
    within `radius`, and displacement faded in from fade[0] to fade[1] away from it. Combines
    with an existing where / mask."""
    c = Vector(centre)
    f0, f1 = fade

    def w(co):
        return (co - c).length >= radius and (where is None or where(co))

    def m(co):
        t = max(0.0, min(1.0, ((co - c).length - f0) / (f1 - f0)))
        return t * t * (3 - 2 * t) * (mask(co) if mask else 1.0)
    return w, m


def band_mask(dist, C):
    """0 within damage.edge_band of an outline, rising smoothly to 1 over damage.edge_ramp;
    dist(co) is the distance from the outline (an analytic outline_mask: a skin and the plate
    over it can share it)."""
    D = C["damage"]
    band, ramp = D["edge_band"], D["edge_ramp"]

    def mask(co):
        t = max(0.0, min(1.0, (dist(co) - band) / ramp))
        return t * t * (3 - 2 * t)
    return mask


def shared_dents(C, sites, P):
    """Dent objects for impact_sites on a surface: P(s, t) -> the centre on that surface."""
    return [Dent(P(s, t), r, depth, asp, ang) for s, t, r, depth, asp, ang in sites]


def skin(sh, C, name, state, outward, edge_len, where=None, mask=None, depth_max=None, edge_band=False,
         shared=(), shared_mask=None, shared_cap=None):
    """Damage an open skin (all of sh.faces) for `state`. where(centre) limits the sites;
    mask(co) -> 0..1 scales the displacement; depth_max caps how far any point moves inward;
    edge_band: no displacement near the skin's outline (outline_mask); shared: impact dents
    (see _Damage). Returns an object whose tag_rims() must be called after the skin is thickened."""
    if edge_band and state != "intact":
        em, inner = outline_mask(list(sh.faces), C), mask
        mask = (lambda co: em(co) * inner(co)) if inner else em
    return _Damage(sh, C, name, state, outward, edge_len, list(sh.faces), where, mask, depth_max,
                   shared=shared, shared_mask=shared_mask, shared_cap=shared_cap)


def damaged_box(sh, C, name, state, box, edge_len, chamfer, outward):
    """Closed beam for a state. intact: the plain box; damaged: a gridded box, chamfered first,
    then dented on its outward-facing side; broken also tears holes there and hollows the beam
    into a damage.hollow_wall sheet shell. The caller finishes it with bevel=False."""
    x0, x1, y0, y1, z0, z1 = box
    bm = sh.bm
    if state == "intact":
        _mesh.box(sh, x0, x1, y0, y1, z0, z1, edge_len)
    else:
        _mesh.box_grid(sh, x0, x1, y0, y1, z0, z1, edge_len)
    _mesh.bevel_hard(bm, C, chamfer)
    _mesh.canonicalize(bm)  # bevel's output order is run-dependent; sites are drawn over faces
    faces = list(bm.faces)
    sh.faces = faces
    n = Vector(outward).normalized()
    front = lambda f: f.normal.dot(n) > 0.5
    dmg = _Damage(sh, C, name, state, outward, edge_len, faces, face_ok=front)
    if state == "broken":
        rim_keys = [tuple(sorted(tuple(round(c, 7) for c in v.co) for v in e.verts)) for e in dmg.rim_edges]
        _mesh.canonicalize(bm)  # solidify's floats depend on element and loop order too
        by_key = {tuple(sorted(tuple(round(c, 7) for c in v.co) for v in e.verts)): e for e in bm.edges}
        dmg.rim_edges = [by_key[k] for k in rim_keys]
        dmg.skin_faces = set(bm.faces)
        sh.faces = list(bm.faces)
        bmesh.ops.recalc_face_normals(bm, faces=sh.faces)
        before = set(bm.faces)
        bmesh.ops.solidify(bm, geom=sh.faces, thickness=C["damage"]["hollow_wall"])
        new = [f for f in bm.faces if f not in before]
        for f in new:
            sh._tag(f)
        dmg.tag_rims()
    return bm


def build_states(name, make_bm, coll, mats, attach_name, location, axis, kind, C, props=None, bevel=True):
    """One attach point, one object per damage state: `name` (intact, visible),
    `name_dented`, `name_broken` (hidden). make_bm(state) returns the state's bmesh."""
    mats = mats if isinstance(mats, (list, tuple)) else [mats]
    M = _mesh.attach_matrix(location, axis)
    emp, obs = None, []
    for state in C["damage"]["states"]:
        oname = name if state == "intact" else f"{name}_{state}"
        RECORD.clear()
        me = _mesh.make_mesh(oname, make_bm(state), C, mats, M, bevel)
        me["damage_sites"] = _sites_json(M)
        if emp is None:
            ob = _mesh.attach_object(oname, me, coll, attach_name, location, axis, kind,
                                     C["attach"]["display_size"], props)
            emp = ob.parent
            emp["states"] = ",".join(C["damage"]["states"])
        else:
            ob = _mesh.child_object(oname, me, coll, emp)
        ob["state"] = state
        ob["panel"] = name
        if state != "intact":
            ob.hide_viewport = ob.hide_render = True
        obs.append(ob)
    return obs
