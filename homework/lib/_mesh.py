"""Shared mesh helpers for object scripts (a copy of pickup-4x4 parts/_mesh.py). Builds nothing by itself.

Every solid is built procedurally from parameters (no hand-placed vertices):
  grid        quad grid over parameter rows, optional hole (a ring of quads frames it)
  arch        side panel with a wheel-arch cut; quad rings follow the arch
  loft        closed solid through rings (pillars, sills, boxes, beams); quad end caps
  ring_sweep  closed loop of a closed profile (window frames with glass slot, rack rail)
  tube        round tube along a filleted path, quad end caps (bull bar, cage, exhaust)
  revolve     closed profile spun around local Z (tyre, rim barrel, brake disc)
  solidify    thickens an open quad surface into a closed shell (thickness goes inward)
Finishing (make_mesh): hard edges get a 2-segment chamfer (all-quad corners), faces are
shaded smooth with sharp edges by angle, elements are written in canonical order, and the
mesh is UV-unwrapped at the contract texel density (parts/_uv.py).
Each part object hangs from an attach-point empty at its hinge or bolt line; the mesh is
stored in the empty's frame, so the object's origin is the attach point.
"""
import importlib
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _uv  # noqa: E402

importlib.reload(_uv)  # parts reload _mesh; keep the unwrap in step with it


def _key(*vals):
    return tuple(round(v, 9) for v in vals)


# ------------------------------------------------------------------ scene helpers
def reset_collection(name):
    old = bpy.data.collections.get(name)
    if old:
        meshes = set()
        for ob in list(old.all_objects):
            if isinstance(ob.data, bpy.types.Mesh):
                meshes.add(ob.data)
            bpy.data.objects.remove(ob, do_unlink=True)
        for me in meshes:
            if me.users == 0:
                bpy.data.meshes.remove(me)
            else:  # still shown by a LOD copy (tools/build_lods.py reuses tiny meshes): free the
                # name for the new mesh; the next LOD build drops it
                me.name = f"{me.name}~replaced"
        bpy.data.collections.remove(old)
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    return coll


def material(name, color):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = color
    if mat.node_tree is None:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
    return mat


# ------------------------------------------------------------------ shells
NOBEVEL = "nobevel"  # int face layer: 1 = keep this shell's edges sharp (thin trims, slots)
SOFT = "soft"        # int edge layer: 1 = soft in the undamaged design; a dent or tear that folds
                     # it past the hard angle must not chamfer it (copies made by solidify keep it)
HARD = "hard"        # int edge layer: 1 = hard in the undamaged design; a push that flattens it
                     # below the hard angle still chamfers it (a chamfer stopping mid-line leaves n-gons)
CHAMFER = "chamfer"  # int face layer: 1 = made by bevel_hard; canonical_mesh writes it as a face
                     # attribute so _uv can seam chamfers along their middle (corners included)


class Shell:
    """One connected surface or solid inside a bmesh, with its own vertex pool and material slot.
    bevel=False marks a shell whose edges must not be chamfered (features thinner than 2 chamfers)."""

    def __init__(self, bm, mat=0, bevel=True):
        self.bm = bm
        self.mat = mat
        self.bevel = bevel
        self.pool = {}
        self.faces = []
        if bm.faces.layers.int.get(NOBEVEL) is None:
            bm.faces.layers.int.new(NOBEVEL)  # default 0 = bevel

    def vert(self, key, co):
        v = self.pool.get(key)
        if v is None:
            v = self.bm.verts.new(co)
            self.pool[key] = v
        return v

    def _tag(self, f):
        f.material_index = self.mat
        f[self.bm.faces.layers.int[NOBEVEL]] = 0 if self.bevel else 1

    def face(self, verts):
        f = self.bm.faces.new(verts)
        self._tag(f)
        self.faces.append(f)
        return f

    def orient(self, outward):
        """Make an open surface's normals consistent and pointing along `outward`."""
        bmesh.ops.recalc_face_normals(self.bm, faces=self.faces)
        self.bm.normal_update()
        avg = sum((f.normal * f.calc_area() for f in self.faces), Vector())
        if avg.dot(Vector(outward)) < 0:
            bmesh.ops.reverse_faces(self.bm, faces=self.faces)
            self.bm.normal_update()

    def solidify(self, thickness, outward):
        """Thicken an open surface into a closed shell; the surface stays, thickness goes inward."""
        self.orient(outward)
        before = set(self.bm.faces)
        bmesh.ops.solidify(self.bm, geom=self.faces, thickness=thickness)
        new = [f for f in self.bm.faces if f not in before]
        for f in new:
            self._tag(f)
        self.faces += new


    def thicken_along(self, vec):
        """Thicken an open surface into a closed solid by a pure translation `vec` (the back
        skin is an exact copy of the front). Unlike solidify, thick skins cannot fold at creases."""
        self.thick_vec = Vector(vec)  # _damage tapers torn rims along it
        # the copy gets the front skin's soft / hard edge flags (extrude does not carry them), so
        # a crease is chamfered alike on both skins
        key = lambda co: tuple(round(c, 6) for c in co)
        flags = {}
        for name in (SOFT, HARD):
            layer = self.bm.edges.layers.int.get(name)
            if layer is not None:
                for f in self.faces:
                    for e in f.edges:
                        if e[layer]:
                            flags.setdefault(frozenset(key(v.co + Vector(vec)) for v in e.verts), []).append(name)
        before = set(self.bm.faces)
        res = bmesh.ops.extrude_face_region(self.bm, geom=self.faces, use_keep_orig=True)
        verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(self.bm, vec=Vector(vec), verts=verts)
        if flags:
            for v in verts:
                for e in v.link_edges:
                    for name in flags.get(frozenset(key(w.co) for w in e.verts), ()):
                        e[self.bm.edges.layers.int[name]] = 1
        new = [f for f in self.bm.faces if f not in before]
        for f in new:
            self._tag(f)
        self.faces += new
        bmesh.ops.recalc_face_normals(self.bm, faces=self.faces)


def grid(sh, rows, P, hole=None):
    """Quad grid. rows[j][i] = (s, t) parameters; P(s, t) -> 3D point. hole(i, j) skips a cell.
    Equal parameters give the same vertex, so a row that repeats its first value closes a loop."""
    for j in range(len(rows) - 1):
        for i in range(len(rows[j]) - 1):
            if hole and hole(i, j):
                continue
            cell = (rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i])
            sh.face([sh.vert(_key(*st), P(*st)) for st in cell])


def lerp_pt(p, q, f):
    return (p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f)


def arch(sh, s0, s1, t0, t1, sc, tc, r, edge, rings, block_margin, P, lip=0.0, notch=None):
    """Rectangular panel [s0,s1]x[t0,t1] with a circular arch (centre sc,tc, radius r) cut
    from its bottom edge. Left/right blocks are plain grids; the middle block is `rings`
    rings of quads that run from the arch edge out to the block boundary. lip > 0 adds one
    narrow ring of that width along the arch edge (a flat lip band for the chamfer to sit on).
    notch = (s_cut, t_cut): the rear block leaves out its cells behind s_cut below t_cut (the
    panel's bottom edge steps up there). t0 may be a pair (bottom ahead of the arch, bottom
    behind it): the arch then ends lower on one side (a skirt behind the wheel)."""
    tL, tR = t0 if isinstance(t0, (tuple, list)) else (t0, t0)
    abL, abR = min(r + block_margin, sc - s0), min(r + block_margin, s1 - sc)
    sL, sR = sc - abL, sc + abR
    for t, ab in ((tL, abL), (tR, abR)):
        if math.sqrt(max(0.0, r * r - (t - tc) ** 2)) >= ab - 1e-9:
            raise ValueError("arch bottom too low: the arch would cut the panel's end")
    rows_of = lambda tb: [tb + (t1 - tb) * k / max(2, math.ceil((t1 - tb) / edge))
                          for k in range(max(2, math.ceil((t1 - tb) / edge)))] + [t1]
    tsL, tsR = rows_of(tL), rows_of(tR)
    nS = max(2, math.ceil((sR - sL) / edge))
    ss = [sL + (sR - sL) * k / nS for k in range(nS)] + [sR]
    outer = [(sL, t) for t in tsL] + [(s, t1) for s in ss[1:]] + [(sR, t) for t in reversed(tsR[:-1])]
    cum = [0.0]
    for a, b in zip(outer, outer[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    a0, a1 = math.pi - math.asin((tL - tc) / r), math.asin((tR - tc) / r)
    inner = [(sc + r * math.cos(a0 + (a1 - a0) * c / cum[-1]), tc + r * math.sin(a0 + (a1 - a0) * c / cum[-1]))
             for c in cum]
    dxL, dxR = math.sqrt(r * r - (tL - tc) ** 2), math.sqrt(r * r - (tR - tc) ** 2)
    inner[0], inner[-1] = (sc - dxL, tL), (sc + dxR, tR)  # exact on the panel's bottom edge
    rows = [[lerp_pt(inner[k], outer[k], j / rings) for k in range(len(outer))] for j in range(rings + 1)]
    rows[-1] = outer  # exact outer boundary, shared with the side blocks
    if lip > 0:
        lip_row = []
        for a, b in zip(inner, outer):
            span = math.hypot(b[0] - a[0], b[1] - a[1])
            lip_row.append(lerp_pt(a, b, min(lip / span, 0.5 / rings)))
        rows.insert(1, lip_row)
    grid(sh, rows, P)
    for a, b, ts in ((s0, sL, tsL), (sR, s1, tsR)):
        if b - a > 1e-6:
            n = max(1, math.ceil((b - a) / edge))
            cols = [a + (b - a) * i / n for i in range(n)] + [b]
            hole = None
            if notch and b == s1:
                # cells behind s_cut and below t_cut stay empty; both snap to grid lines
                s_cut, t_cut = notch
                if not sR < s_cut < s1:
                    raise ValueError("arch notch must start behind the arch block")
                cols = sorted(set(cols[:-1]) | {s_cut}) + [b]
                cols = [c for c in cols if c == s_cut or abs(c - s_cut) > edge / 3]
                tn = min(t for t in ts if t >= t_cut - 1e-9)
                hole = lambda i, j, cols=cols, tn=tn, sc=s_cut, ts=ts: cols[i] >= sc - 1e-9 and ts[j + 1] <= tn + 1e-9
            grid(sh, [[(s, t) for s in cols] for t in ts], P, hole)


def loft(sh, rings):
    """Closed solid through rings of 2n points (upper chain, then lower chain reversed).
    Side walls are quads; each end cap is a strip of quads pairing point i with point 2n-1-i.
    bmesh.ops.bevel breaks caps made of more than one quad (non-manifold result), so lofts with
    more than 4 points per ring are never chamfered: round them with extra rings instead."""
    m = len(rings[0])
    V = [[sh.vert(("loft", a, b), Vector(co)) for b, co in enumerate(ring)] for a, ring in enumerate(rings)]
    made = []
    for a in range(len(V) - 1):
        for b in range(m):
            made.append(sh.face([V[a][b], V[a][(b + 1) % m], V[a + 1][(b + 1) % m], V[a + 1][b]]))
    for ring in (V[0], V[-1]):
        for i in range(m // 2 - 1):
            made.append(sh.face([ring[i], ring[i + 1], ring[m - 2 - i], ring[m - 1 - i]]))
    if m > 4:
        layer = sh.bm.faces.layers.int[NOBEVEL]
        for f in made:
            f[layer] = 1


def box(sh, x0, x1, y0, y1, z0, z1, edge):
    """Axis-aligned box, subdivided along its longest axis into quads near edge size."""
    ext = {"x": x1 - x0, "y": y1 - y0, "z": z1 - z0}
    ax = max(ext, key=ext.get)
    n = max(1, math.ceil(ext[ax] / edge))
    rings = []
    for i in range(n + 1):
        f = i / n
        if ax == "x":
            x = x0 + (x1 - x0) * f
            rings.append([(x, y0, z1), (x, y1, z1), (x, y1, z0), (x, y0, z0)])
        elif ax == "y":
            y = y0 + (y1 - y0) * f
            rings.append([(x0, y, z1), (x1, y, z1), (x1, y, z0), (x0, y, z0)])
        else:
            z = z0 + (z1 - z0) * f
            rings.append([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)])
    loft(sh, rings)


def obox(sh, centre, u, v, w, half, edge):
    """Oriented box: centre, unit axes u, v, w and half-sizes (hu, hv, hw); split along w into
    quads near edge size. 4-point rings, so it takes the chamfer like box()."""
    c, u, v, w = Vector(centre), Vector(u), Vector(v), Vector(w)
    hu, hv, hw = half
    n = max(1, math.ceil(2 * hw / edge))
    rings = []
    for i in range(n + 1):
        p = c + w * (-hw + 2 * hw * i / n)
        rings.append([p - u * hu + v * hv, p + u * hu + v * hv, p + u * hu - v * hv, p - u * hu - v * hv])
    loft(sh, rings)
    bmesh.ops.recalc_face_normals(sh.bm, faces=sh.faces)


def disc_prism(sh, centre, axis, radius, sides, w0, w1):
    """Closed n-gon prism (sides even) along `axis` from w0 to w1 off `centre`; each cap is a fan of
    quads (dials, speaker grilles, hubs). Not chamfered (n-gon caps break the bevel)."""
    c, a = Vector(centre), Vector(axis).normalized()
    ref = Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))
    e1 = (ref - a * ref.dot(a)).normalized()
    e2 = a.cross(e1)
    ring = lambda w: [sh.vert(("dp", _key(*c), round(w, 9), k), c + a * w + radius * (math.cos(2 * math.pi * k / sides) * e1
                                                                        + math.sin(2 * math.pi * k / sides) * e2))
                      for k in range(sides)]
    top, bot = ring(w1), ring(w0)
    made = []
    for r in (top, bot):
        for k in range(1, sides - 2, 2):
            made.append(sh.face([r[0], r[k], r[k + 1], r[k + 2]]))
    for k in range(sides):
        made.append(sh.face([top[k], top[(k + 1) % sides], bot[(k + 1) % sides], bot[k]]))
    layer = sh.bm.faces.layers.int[NOBEVEL]
    for f in made:
        f[layer] = 1
    bmesh.ops.recalc_face_normals(sh.bm, faces=sh.faces)


def box_grid(sh, x0, x1, y0, y1, z0, z1, edge):
    """Closed axis-aligned box with every side gridded into quads near edge size
    (damaged beams need a fine skin on all sides; box() only splits the longest axis)."""
    def cuts(a, b):
        n = max(1, math.ceil((b - a) / edge - 1e-9))
        return [a + (b - a) * i / n for i in range(n)] + [b]

    X, Y, Z = cuts(x0, x1), cuts(y0, y1), cuts(z0, z1)
    V = lambda p: sh.vert(("bg",) + _key(*p), Vector(p))
    sides = (((x0, x1), Y, Z, lambda c, a, b: (c, a, b)),   # x = const
             ((y0, y1), X, Z, lambda c, a, b: (a, c, b)),   # y = const
             ((z0, z1), X, Y, lambda c, a, b: (a, b, c)))   # z = const
    for ends, A, B, mk in sides:
        for c in ends:
            for i in range(len(A) - 1):
                for j in range(len(B) - 1):
                    sh.face([V(mk(c, A[i], B[j])), V(mk(c, A[i + 1], B[j])),
                             V(mk(c, A[i + 1], B[j + 1])), V(mk(c, A[i], B[j + 1]))])
    bmesh.ops.recalc_face_normals(sh.bm, faces=sh.faces)


def newell_normal(pts):
    n = Vector()
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
    return n.normalized()


def _loop_mitres(P, normal=None):
    """Normal of a closed planar loop and, per point, the mitre vector that moves the loop's
    edges inward by exactly 1 (scaled for the corner angle)."""
    n = len(P)
    N = Vector(normal).normalized() if normal else newell_normal(P)
    c = sum(P, Vector()) / n
    segn = [N.cross((P[(i + 1) % n] - P[i]).normalized()).normalized() for i in range(n)]
    if segn[0].dot(c - (P[0] + P[1]) / 2) < 0:
        segn = [-m for m in segn]
    mit = []
    for i in range(n):
        a, b = segn[i - 1], segn[i]
        m = (a + b).normalized()
        mit.append(m / max(m.dot(b), 0.3))
    return N, mit


def offset_loop(path, d, normal=None):
    """Closed planar loop moved inward by d (the same offset ring_sweep uses), and its normal."""
    P = [Vector(p) for p in path]
    N, mit = _loop_mitres(P, normal)
    return [p + m * d for p, m in zip(P, mit)], N


def ring_sweep(sh, path, profile, normal=None):
    """Closed profile (v, u) swept around a closed planar path. v points into the loop
    (mitred at corners), u along the loop's normal. Result: a closed torus of quads."""
    P = [Vector(p) for p in path]
    n = len(P)
    N, mit = _loop_mitres(P, normal)
    V = []
    for i in range(n):
        V.append([sh.vert(("ring", i, j), P[i] + mit[i] * v + N * u) for j, (v, u) in enumerate(profile)])
    k = len(profile)
    for i in range(n):
        for j in range(k):
            sh.face([V[i][j], V[i][(j + 1) % k], V[(i + 1) % n][(j + 1) % k], V[(i + 1) % n][j]])


def fillet(path, radius, steps):
    """Round every interior corner of a polyline with a `steps`-point bend (quadratic Bezier)."""
    P = [Vector(p) for p in path]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        d1, d2 = P[i] - P[i - 1], P[i + 1] - P[i]
        l1, l2 = d1.length, d2.length
        d1n, d2n = d1 / l1, d2 / l2
        ang = math.acos(max(-1.0, min(1.0, d1n.dot(d2n))))
        if ang < 1e-3:
            out.append(P[i])
            continue
        L = min(radius * math.tan(ang / 2), 0.45 * l1, 0.45 * l2)
        A, B = P[i] - d1n * L, P[i] + d2n * L
        for k in range(steps + 1):
            t = k / steps
            out.append(A * (1 - t) ** 2 + P[i] * 2 * (1 - t) * t + B * t * t)
    out.append(P[-1])
    return out


def fillet_closed(path, radius, steps):
    """fillet() for a closed loop: every corner is rounded, the loop is not repeated at the end."""
    return fillet([path[-1]] + list(path) + [path[0]], radius, steps)[1:-1]


def circle_profile(radius, sides):
    """(v, u) circle for ring_sweep: a round tube along a closed loop."""
    return [(radius * math.cos(2 * math.pi * q / sides), radius * math.sin(2 * math.pi * q / sides))
            for q in range(sides)]


def circle_ring(centre, t, u, radius, sides):
    w = t.cross(u)
    return [centre + radius * (math.cos(a) * u + math.sin(a) * w)
            for a in (2 * math.pi * (k + 0.5) / sides for k in range(sides))]


def tube(sh, path, radius, sides, chamfer=0.0):
    """Round tube along an open path (fillet it first for bent tubes); quad end caps.
    chamfer > 0 adds a rounded-off ring at each end (tubes cannot take the bevel pass)."""
    P = [Vector(p) for p in path]
    radii = [radius] * len(P)
    if chamfer > 0:
        a, b = (P[1] - P[0]).normalized(), (P[-2] - P[-1]).normalized()
        P = [P[0], P[0] + a * chamfer] + P[1:-1] + [P[-1] + b * chamfer, P[-1]]
        radii = [radius - chamfer] + [radius] * (len(P) - 2) + [radius - chamfer]
    n = len(P)
    tans = [(P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized() for i in range(n)]
    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.9 else Vector((1, 0, 0))
    u = (ref - tans[0] * ref.dot(tans[0])).normalized()
    rings = []
    for i in range(n):
        t = tans[i]
        u = (u - t * u.dot(t)).normalized()  # parallel transport: no twist
        rings.append(circle_ring(P[i], t, u, radii[i], sides))
    loft(sh, rings)


def revolve(sh, profile, angles, radius_fn=None, point_fn=None):
    """Closed profile of (w, r) spun around local Z through the given ring angles (a full
    turn, last ring joins the first). radius_fn(k, j, r) may move points radially;
    point_fn(k, j, w, r) -> (w, r, angle offset) may move them anywhere in their ring's
    neighbourhood (carved tread, leaning blocks). The topology stays a quad torus."""
    nk, nj = len(angles), len(profile)
    V = []
    for k, a in enumerate(angles):
        row = []
        for j, (w, r) in enumerate(profile):
            rr, ww, da = (radius_fn(k, j, r) if radius_fn else r), w, 0.0
            if point_fn:
                ww, rr, da = point_fn(k, j, w, r)
            ca, sa = math.cos(a + da), math.sin(a + da)
            row.append(sh.vert(("rev", k, j), Vector((rr * ca, rr * sa, ww))))
        V.append(row)
    for k in range(nk):
        for j in range(nj):
            sh.face([V[k][j], V[k][(j + 1) % nj], V[(k + 1) % nk][(j + 1) % nj], V[(k + 1) % nk][j]])


# ------------------------------------------------------------------ finishing
def canonicalize(bm):
    """Rebuild bm in place in canonical form: verts sorted by position, every face starting
    at its lowest vertex, faces sorted; material, no-bevel and soft tags kept.
    extrude / solidify create elements and face loop starts in a run-dependent order, and
    bmesh.ops.bevel's floats depend on that order (last-digit noise that flips a rounded hash)."""
    nb, soft = bm.faces.layers.int.get(NOBEVEL), bm.edges.layers.int.get(SOFT)
    ch = bm.faces.layers.int.get(CHAMFER)
    order = sorted(bm.verts, key=lambda v: tuple(round(c, 7) for c in v.co))
    idx = {v: i for i, v in enumerate(order)}
    cos = [v.co.copy() for v in order]
    faces = []
    for f in bm.faces:
        ii = [idx[v] for v in f.verts]
        k = ii.index(min(ii))
        faces.append((tuple(ii[k:] + ii[:k]), f.material_index, f[nb] if nb else 0, f[ch] if ch else 0))
    faces.sort()
    softs = {tuple(sorted(idx[v] for v in e.verts)) for e in bm.edges if soft and e[soft]}
    bm.clear()
    nb = bm.faces.layers.int.get(NOBEVEL) or bm.faces.layers.int.new(NOBEVEL)
    soft = bm.edges.layers.int.get(SOFT) or bm.edges.layers.int.new(SOFT)
    ch = bm.faces.layers.int.get(CHAMFER) or bm.faces.layers.int.new(CHAMFER)
    vs = [bm.verts.new(c) for c in cos]
    bm.verts.index_update()
    for ii, m, t, c in faces:
        f = bm.faces.new([vs[i] for i in ii])
        f.material_index = m
        f[nb] = t
        f[ch] = c
    for e in bm.edges:
        e[soft] = 1 if tuple(sorted(v.index for v in e.verts)) in softs else 0
    bm.normal_update()


def bevel_hard(bm, C, offset=None):
    """2-segment chamfer on every edge sharper than finish.hard_angle_deg, except on shells
    tagged bevel=False. offset overrides finish.bevel_offset (thin parts)."""
    F = C["finish"]
    lim = math.radians(F["hard_angle_deg"])
    canonicalize(bm)
    # bevel offsets along the face normals: inward-facing faces would make the solid GROW
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    layer = bm.faces.layers.int.get(NOBEVEL)
    soft = bm.edges.layers.int.get(SOFT)
    hard = bm.edges.layers.int.get(HARD)
    # an edge that merely touches a no-bevel face at one end would leave n-gons there
    edges = [e for e in bm.edges if e.is_manifold
             and (e.calc_face_angle(0.0) > lim or (hard and e[hard]))
             and not (soft and e[soft])
             and not (layer and any(f[layer] for v in e.verts for f in v.link_faces))]
    if edges:
        res = bmesh.ops.bevel(bm, geom=edges, offset=offset or F["bevel_offset"], offset_type="OFFSET",
                              segments=F["bevel_segments"], profile=0.5, affect="EDGES", clamp_overlap=True)
        ch = bm.faces.layers.int.get(CHAMFER) or bm.faces.layers.int.new(CHAMFER)
        new = set(res["faces"])
        for f in res["faces"]:
            f[ch] = 1
        # bevel puts its faces on slot 0: give each chamfer its shell's material (the most common
        # one among the original faces next to it, spreading along chamfer rings and corners)
        todo = sorted(new, key=lambda f: tuple(round(c, 7) for c in f.calc_center_median()))
        for _ in range(8):
            left = []
            for f in todo:
                votes = {}
                for e in f.edges:
                    for g in e.link_faces:
                        if g is not f and g not in new:
                            votes[g.material_index] = votes.get(g.material_index, 0) + 1
                if votes:
                    f.material_index = max(sorted(votes), key=lambda m: votes[m])
                    new.discard(f)
                else:
                    left.append(f)
            if not left:
                break
            todo = left
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def canonical_mesh(bm, name):
    """Mesh with a run-independent element order: verts sorted by position, each face
    rotated to start at its lowest vertex (winding kept), faces sorted.
    bmesh.ops.solidify / bevel do not keep a stable element order between runs."""
    bm.verts.index_update()
    ch = bm.faces.layers.int.get(CHAMFER)
    order = sorted(bm.verts, key=lambda v: tuple(round(c, 7) for c in v.co))
    new_index = {v.index: i for i, v in enumerate(order)}
    faces = []
    for f in bm.faces:
        idx = [new_index[v.index] for v in f.verts]
        k = idx.index(min(idx))
        faces.append((tuple(idx[k:] + idx[:k]), f.material_index, f[ch] if ch else 0))
    faces.sort()
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v.co) for v in order], [], [f for f, _, _ in faces])
    me.validate(clean_customdata=False)
    me.polygons.foreach_set("material_index", [m for _, m, _ in faces])
    me.attributes.new(CHAMFER, "INT", "FACE").data.foreach_set("value", [c for _, _, c in faces])
    me.update()
    return me


def make_mesh(name, bm, C, mats, M=None, bevel=True):
    """Finish a bmesh into a mesh datablock: chamfer, normals, frame change, canonical order, shading.
    bevel: True (contract offset), False (none) or a number (chamfer width for thin parts)."""
    if bevel:
        bevel_hard(bm, C, None if bevel is True else bevel)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if M is not None:
        bmesh.ops.transform(bm, matrix=M.inverted(), verts=bm.verts)
    me = canonical_mesh(bm, name)
    bm.free()
    _uv.unwrap(me, C, M)  # seams, unwrap, texel density, packing (parts/_uv.py)
    for m in mats:
        me.materials.append(m)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(C["finish"]["smooth_angle_deg"]))
    return me


def attach_matrix(location, axis):
    """Frame with local Z = axis; local X = world X (or world Y if the axis is along X)."""
    z = Vector(axis).normalized()
    ref = Vector((1, 0, 0)) if abs(z.x) < 0.9 else Vector((0, 1, 0))
    x = (ref - ref.dot(z) * z).normalized()
    y = z.cross(x)
    return Matrix.Translation(Vector(location)) @ Matrix((x, y, z)).transposed().to_4x4()


def attach_empty(attach_name, part, coll, location, axis, kind, display_size, props=None):
    """Attach-point empty at (location, axis): local Z = axis."""
    emp = bpy.data.objects.new(attach_name, None)
    emp.empty_display_type = "ARROWS"
    emp.empty_display_size = display_size
    emp.matrix_world = attach_matrix(location, axis)
    emp["kind"] = kind          # "hinge" (rotates about local Z) or "bolt" (bolt line along local Z)
    emp["part"] = part
    for k, v in (props or {}).items():
        emp[k] = v
    coll.objects.link(emp)
    return emp


def attach_object(name, me, coll, attach_name, location, axis, kind, display_size, props=None):
    """Object for `me`, parented to a new attach-point empty at (location, axis)."""
    emp = attach_empty(attach_name, name, coll, location, axis, kind, display_size, props)
    ob = bpy.data.objects.new(name, me)
    ob.parent = emp
    ob.matrix_parent_inverse = Matrix.Identity(4)
    coll.objects.link(ob)
    return ob


def child_object(name, me, coll, parent):
    """Object for `me` on an existing attach-point empty (another state of the same part)."""
    ob = bpy.data.objects.new(name, me)
    ob.parent = parent
    ob.matrix_parent_inverse = Matrix.Identity(4)
    coll.objects.link(ob)
    return ob


def finish(name, bm, coll, mats, attach_name, location, axis, kind, C, props=None, bevel=True):
    """Finish a bmesh into a part object parented to its attach-point empty.
    mats: one material or a list (face material_index picks the slot)."""
    mats = mats if isinstance(mats, (list, tuple)) else [mats]
    me = make_mesh(name, bm, C, mats, attach_matrix(location, axis), bevel)
    return attach_object(name, me, coll, attach_name, location, axis, kind,
                         C["attach"]["display_size"], props)


def summary(coll):
    out = {}
    for ob in sorted(coll.objects, key=lambda o: o.name):
        if ob.type == "MESH":
            out[ob.name] = {"verts": len(ob.data.vertices), "faces": len(ob.data.polygons),
                            "parent": ob.parent.name if ob.parent else None}
        else:
            out[ob.name] = {"type": ob.type, "kind": ob.get("kind"),
                            "location": [round(c, 4) for c in ob.matrix_world.translation]}
    return out
