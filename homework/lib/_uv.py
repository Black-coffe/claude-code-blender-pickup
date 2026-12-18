"""UV unwrap for every part mesh (called by _mesh.make_mesh). Not a part: builds nothing.

  1. Seams on hard lines: edges sharper than uv.seam_angle_deg (a 2-segment chamfer of a
     hard edge splits at its middle edge), material borders and open borders.
  2. Seams on hidden lines: an island that is still not a disc (a tube, a ring, a torus,
     a closed smooth shell) cannot be flattened without overlap. It is cut open with a
     minimal cut graph: a maximum spanning tree of its faces that prefers to keep visible
     edges whole, then every dangling cut is pruned. What is left runs through the least
     visible edges (facing down or in towards the truck's centreline).
  3. Unwrap: Blender's angle-based unwrap of the seamed mesh.
  4. Texel density: every island is scaled to exactly uv.texel_density px per metre.
  5. Pack: islands are turned to their smallest bounding box and laid out in shelves into
     the smallest square texture in uv.texture_sizes they fit, with uv.padding_px between
     islands and to the border. The mesh stores that size in its "uv_texture_px" property.
Everything is deterministic: ties are broken by vertex coordinates, never by element order.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

TEXTURE_PROP = "uv_texture_px"
DENSITY_PROP = "uv_density"
CHAMFER = "chamfer"  # face attribute written by _mesh.canonical_mesh (1 = chamfer face)


def _ekey(e):
    return tuple(sorted(tuple(round(c, 6) for c in v.co) for v in e.verts))


def islands(bm):
    """Face islands: faces joined across non-seam manifold edges (canonical face order)."""
    seen, out = set(), []
    for f in bm.faces:
        if f in seen:
            continue
        seen.add(f)
        stack, comp = [f], []
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                if e.seam or len(e.link_faces) != 2:
                    continue
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        out.append(comp)
    return out


def mark_hard_seams(bm, U):
    """Seams on hard lines. A chamfered hard edge (faces tagged by _mesh.bevel_hard) is seamed
    along its middle line: the edges whose two vertices touch chamfer faces only. That line runs
    on through the corner patches, so islands cannot leak round a box corner; the rungs across
    a strip touch the panel faces and stay whole. Other edges: sharper than uv.seam_angle_deg."""
    lim = math.radians(U["seam_angle_deg"])
    ch = bm.faces.layers.int.get(CHAMFER)
    mid = set()
    if ch is not None:
        mid = {v for v in bm.verts if v.link_faces and all(f[ch] for f in v.link_faces)}
    n = 0
    for e in bm.edges:
        lf = e.link_faces
        hard = (len(lf) != 2 or lf[0].material_index != lf[1].material_index
                or (e.verts[0] in mid and e.verts[1] in mid)
                or e.calc_face_angle(0.0) > lim)
        e.seam = hard
        n += hard
    return n


def face_tris(f):
    """Corner index triples a game exporter would make: a quad is split along the diagonal
    whose smaller triangle is larger (never a sliver when three corners line up); other
    faces are fanned."""
    co = [v.co for v in f.verts]
    if len(co) != 4:
        return [(0, k, k + 1) for k in range(1, len(co) - 1)]
    ar = lambda i, j, k: (co[j] - co[i]).cross(co[k] - co[i]).length
    if min(ar(0, 1, 2), ar(0, 2, 3)) >= min(ar(0, 1, 3), ar(1, 2, 3)):
        return [(0, 1, 2), (0, 2, 3)]
    return [(0, 1, 3), (1, 2, 3)]


def tri_area3(f):
    """Surface area as a game engine sees it: the face split into face_tris (twisted quads in
    chamfer corners are larger than their planar area)."""
    co = [v.co for v in f.verts]
    return sum((co[j] - co[i]).cross(co[k] - co[i]).length / 2 for i, j, k in face_tris(f))


def _visibility(e, M):
    """Higher = more visible. Faces looking down or in towards the centreline (x = 0) are hidden."""
    n = sum((f.normal for f in e.link_faces), Vector())
    n = (M.to_3x3() @ n).normalized() if n.length > 1e-12 else Vector((0, 0, 1))
    p = M @ ((e.verts[0].co + e.verts[1].co) / 2)
    hidden = -n.z
    if abs(p.x) > 1e-6:
        hidden -= n.x * math.copysign(1.0, p.x)
    return -hidden


def cut_to_disc(island, M):
    """Add the fewest hidden seams that turn the island into a topological disc."""
    fset = set(island)
    edges = {e for f in island for e in f.edges}
    inner = [e for e in edges if not e.seam and len(e.link_faces) == 2]
    fixed = [e for e in edges if e.seam or len(e.link_faces) != 2]
    if not fixed:  # closed shell without any seam: open it at its most hidden edge
        first = min(inner, key=lambda e: (_visibility(e, M), _ekey(e)))
        first.seam = True
        inner.remove(first)
        fixed = [first]
    parent = {f: f for f in fset}

    def find(f):
        while parent[f] is not f:
            parent[f] = parent[parent[f]]
            f = parent[f]
        return f

    cut = []
    for e in sorted(inner, key=lambda e: (-_visibility(e, M), _ekey(e))):  # keep visible edges first
        a, b = (find(f) for f in e.link_faces)
        if a is b:
            cut.append(e)
        else:
            parent[a] = b
    deg = {}
    for e in fixed + cut:
        for v in e.verts:
            deg[v] = deg.get(v, 0) + 1
    alive = set(cut)
    at = {}
    for e in cut:
        for v in e.verts:
            at.setdefault(v, []).append(e)
    stack = sorted((v for v, d in deg.items() if d == 1), key=lambda v: tuple(v.co))
    while stack:  # prune dangling cuts: what stays is the cut graph that opens the island
        v = stack.pop()
        if deg[v] != 1:
            continue
        live = [e for e in at.get(v, []) if e in alive]
        if not live:
            continue
        e = live[0]
        alive.discard(e)
        for w in e.verts:
            deg[w] -= 1
            if deg[w] == 1:
                stack.append(w)
    for e in alive:
        e.seam = True
    return len(alive)


def _sat_overlaps(T2):
    """Number of overlapping pairs among 2D triangles T2 (n, 3, 2) (numpy, grid broad phase)."""
    n = len(T2)
    if n < 2:
        return 0
    lo, hi = T2.min(axis=1), T2.max(axis=1)
    size = max(float(np.median((hi - lo).max(axis=1))) * 2.0, 1e-9)
    c0 = np.floor(lo / size).astype(np.int64)
    c1 = np.floor(hi / size).astype(np.int64)
    cells = {}
    for i in range(n):
        for cx in range(c0[i, 0], c1[i, 0] + 1):
            for cy in range(c0[i, 1], c1[i, 1] + 1):
                cells.setdefault((cx, cy), []).append(i)
    pa, pb = [], []
    for m in cells.values():
        if len(m) > 1:
            m = np.array(m)
            a, b = np.triu_indices(len(m), 1)
            pa.append(m[a])
            pb.append(m[b])
    if not pa:
        return 0
    code = np.unique(np.concatenate(pa) * n + np.concatenate(pb))
    pa, pb = code // n, code % n
    keep = np.all(lo[pa] < hi[pb], axis=1) & np.all(lo[pb] < hi[pa], axis=1)
    A, B = T2[pa[keep]], T2[pb[keep]]
    sep = np.zeros(len(A), bool)
    for X in (A, B):
        for k in range(3):
            d = X[:, (k + 1) % 3] - X[:, k]
            ax = np.stack([-d[:, 1], d[:, 0]], axis=1)
            pA, pB = np.einsum("nij,nj->ni", A, ax), np.einsum("nij,nj->ni", B, ax)
            sep |= (pA.max(1) <= pB.min(1)) | (pB.max(1) <= pA.min(1))
    return int((~sep).sum())


def bad_islands(bm, uv, density, tol):
    """Islands whose unwrap folds (a triangle wound against the island) or overlaps itself.
    Each island is measured at the texel density (px); tol: triangles are shrunk by this
    many px first, so neighbours that share an edge only touch."""
    bad = []
    for faces in islands(bm):
        tris = []
        for f in faces:
            ls = f.loops
            for t in face_tris(f):
                tris.append([tuple(ls[i][uv].uv) for i in t])
        T2 = np.array(tris)
        e1, e2 = T2[:, 1] - T2[:, 0], T2[:, 2] - T2[:, 0]
        a = 0.5 * (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
        a3 = sum(tri_area3(f) for f in faces)
        k_px = density * math.sqrt(a3 / max(abs(a.sum()), 1e-30))  # UV units -> px
        T2, e1, e2, a = T2 * k_px, e1 * k_px, e2 * k_px, a * k_px * k_px
        if np.any(a * (1.0 if a.sum() >= 0 else -1.0) <= 0):
            bad.append(faces)
            continue
        per = (np.linalg.norm(e1, axis=1) + np.linalg.norm(e2, axis=1)
               + np.linalg.norm(T2[:, 2] - T2[:, 1], axis=1))
        r_in = 2 * np.abs(a) / np.maximum(per, 1e-30)
        cen = T2.mean(axis=1, keepdims=True)
        shrink = np.clip(1 - tol / np.maximum(r_in, 1e-30), 0, 1)
        if _sat_overlaps(cen + (T2 - cen) * shrink[:, None, None]):
            bad.append(faces)
    return bad


def unfold_face(f, uv):
    """Lay one face flat triangle by triangle (face_tris), each triangle with its true edge
    lengths, hinged on the edge it shares with the triangles placed before it. A twisted
    quad on its own can then never flip or overlap itself."""
    co = [v.co for v in f.verts]
    pos = {}
    for n, (i, j, k) in enumerate(face_tris(f)):
        if n == 0:
            pos[i] = Vector((0.0, 0.0))
            pos[j] = Vector(((co[j] - co[i]).length, 0.0))
        known = [c for c in (i, j, k) if c in pos]
        new = [c for c in (i, j, k) if c not in pos]
        if not new:
            continue
        a, b = (c for c in (i, j, k) if c in known) if len(known) == 2 else (None, None)
        c = new[0]
        A, B = pos[a], pos[b]
        ab = (B - A).length
        ra, rb = (co[c] - co[a]).length, (co[c] - co[b]).length
        x = (ra * ra - rb * rb + ab * ab) / (2 * ab)
        y = math.sqrt(max(ra * ra - x * x, 0.0))
        ex = (B - A) / ab
        ey = Vector((-ex.y, ex.x))
        P = A + ex * x + ey * y
        tri = [pos.get(t, P) for t in (i, j, k)]  # the triangle must wind counter-clockwise
        if (tri[1] - tri[0]).cross(tri[2] - tri[0]) < 0:
            P = A + ex * x - ey * y
        pos[c] = P
    for idx, l in enumerate(f.loops):
        l[uv].uv = pos[idx]


def split_island(faces):
    """Seams that split an island the unwrap could not flatten. A strongly curved island
    (its faces look along and against one main direction and across it: a tyre's two
    sidewalls and tread) is split where the faces turn past 45 degrees from that direction;
    a flat one (a panel with a hole, which closes back onto its own cut) into two halves
    across its longest extent."""
    W = [tri_area3(f) for f in faces]
    N = np.array([tuple(f.normal) for f in faces])
    w = np.array(W)
    cov = (N * w[:, None]).T @ N
    vals, vecs = np.linalg.eigh(cov)
    a = vecs[:, -1]
    d = N @ a
    cls = np.where(d > math.cos(math.pi / 4), 1, np.where(d < -math.cos(math.pi / 4), -1, 0))
    shares = [w[cls == c].sum() / w.sum() for c in (-1, 0, 1)]
    if sum(s > 0.05 for s in shares) < 2:  # flat: halves across the longest extent
        P = np.array([tuple(f.calc_center_median()) for f in faces])
        c = (P * w[:, None]).sum(0) / w.sum()
        Q = P - c
        _, pv = np.linalg.eigh((Q * w[:, None]).T @ Q)
        cls = np.where(Q @ pv[:, -1] >= 0, 1, -1)
    side = {f: int(k) for f, k in zip(faces, cls)}
    n = 0
    for f in faces:
        for e in f.edges:
            if not e.seam and len(e.link_faces) == 2:
                g, h = e.link_faces
                if g in side and h in side and side[g] != side[h]:
                    e.seam = True
                    n += 1
    return n


def _run_unwrap(me, method):
    """Blender's unwrap on a temporary object (the operator needs edit mode)."""
    ob = bpy.data.objects.new("_uv_unwrap_tmp", me)
    bpy.context.scene.collection.objects.link(ob)
    vl = bpy.context.view_layer
    active = vl.objects.active
    selected = [o for o in vl.objects if o.select_get()]
    for o in selected:
        o.select_set(False)
    ob.select_set(True)
    vl.objects.active = ob
    try:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.unwrap(method=method, fill_holes=True, correct_aspect=False, margin=0.0)
        bpy.ops.object.mode_set(mode="OBJECT")
    finally:
        bpy.data.objects.remove(ob, do_unlink=True)
        for o in selected:
            if o.name in vl.objects:
                o.select_set(True)
        vl.objects.active = active


def _area2(pts):
    return 0.5 * sum(a.x * b.y - b.x * a.y for a, b in zip(pts, pts[1:] + pts[:1]))


def _hull(pts):
    P = sorted({(round(p.x, 9), round(p.y, 9)) for p in pts})
    if len(P) <= 2:
        return [Vector(p) for p in P]
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in P:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return [Vector(p) for p in lo[:-1] + hi[:-1]]


def _min_box_angle(pts):
    """Rotation that gives the island its smallest axis-aligned bounding box."""
    hull = _hull(pts)
    best = (float("inf"), 0.0)
    for a, b in zip(hull, hull[1:] + hull[:1]):
        d = b - a
        if d.length < 1e-12:
            continue
        ang = -math.atan2(d.y, d.x)
        c, s = math.cos(ang), math.sin(ang)
        xs = [c * p.x - s * p.y for p in hull]
        ys = [s * p.x + c * p.y for p in hull]
        area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        if area < best[0] - 1e-12:
            best = (area, ang)
    return best[1]


def skyline_pack(sizes, side, pad):
    """Bottom-left skyline packing of rectangles (w, h) into a side x side square, pad
    around each (each rectangle is grown by pad, the square shrunk by pad). Largest first;
    each goes where its top ends lowest (then leftmost), upright or turned a quarter.
    Returns (x, y, turned) per input rectangle, or None if they do not fit."""
    order = sorted(range(len(sizes)), key=lambda i: (-max(sizes[i]), -min(sizes[i]), i))
    W = side  # a rectangle plus its trailing pad must end inside the square
    sky = [(pad, pad, W - pad)]  # segments (x, y, width), left to right, covering [pad, W]
    pos = [None] * len(sizes)
    for i in order:
        best = None
        for turned in (False, True):
            w, h = sizes[i][::-1] if turned else sizes[i]
            w, h = w + pad, h + pad
            for k in range(len(sky)):
                x = sky[k][0]
                if x + w > W + 1e-12:
                    break
                y, j, reach = 0.0, k, x
                while reach < x + w - 1e-12:
                    y = max(y, sky[j][1])
                    reach = sky[j][0] + sky[j][2]
                    j += 1
                if y + h > W + 1e-12:
                    continue
                cand = (y + h, x, turned, k, y, w, h)
                if best is None or cand[:2] < best[:2]:
                    best = cand
        if best is None:
            return None
        top, x, turned, k, y, w, h = best
        pos[i] = (x, y, turned)
        new = []
        for sx, sy, sw in sky:  # cut the placed span out of the skyline, then add its top
            if sx + sw <= x + 1e-12 or sx >= x + w - 1e-12:
                new.append((sx, sy, sw))
                continue
            if sx < x:
                new.append((sx, sy, x - sx))
            if sx + sw > x + w:
                new.append((x + w, sy, sx + sw - x - w))
        new.append((x, top, w))
        new.sort()
        merged = [new[0]]
        for s in new[1:]:
            px, py, pw = merged[-1]
            if abs(py - s[1]) < 1e-12 and abs(px + pw - s[0]) < 1e-12:
                merged[-1] = (px, py, pw + s[2])
            else:
                merged.append(s)
        sky = merged
    return pos


def layout(bm, uv, U):
    """Scale every island to the texel density, turn it to its smallest box, pack. -> (px, scale)"""
    D, pad_px = U["texel_density"], U["padding_px"]
    isl = islands(bm)
    shapes = []
    for faces in isl:
        loops = [l for f in faces for l in f.loops]
        a2 = sum(abs(_area2([l[uv].uv.copy() for l in f.loops])) for f in faces)
        a3 = sum(tri_area3(f) for f in faces)
        s = math.sqrt(a3 / a2) if a2 > 1e-18 else 1.0
        signed = sum(_area2([l[uv].uv.copy() for l in f.loops]) for f in faces)
        flip = -1.0 if signed < 0 else 1.0  # mirrored islands are turned face up
        pts = [Vector((flip * l[uv].uv.x * s, l[uv].uv.y * s)) for l in loops]
        ang = _min_box_angle(pts)
        c, sn = math.cos(ang), math.sin(ang)
        pts = [Vector((c * p.x - sn * p.y, sn * p.x + c * p.y)) for p in pts]
        x0, y0 = min(p.x for p in pts), min(p.y for p in pts)
        pts = [Vector((p.x - x0, p.y - y0)) for p in pts]
        w, h = max(p.x for p in pts), max(p.y for p in pts)
        shapes.append((loops, pts, w, h))
    sizes = [(w, h) for _, _, w, h in shapes]
    area = sum(w * h for w, h in sizes) * D * D
    pos = None
    for px in U["texture_sizes"]:
        if px * px < area:  # cannot fit: skip the packing attempt
            continue
        side, pad = px / D, pad_px / D
        pos = skyline_pack(sizes, side, pad)
        if pos is not None:
            scale = 1.0
            break
    if pos is None:  # does not fit the largest texture at full density: shrink every island alike
        px = U["texture_sizes"][-1]
        side, pad = px / D, pad_px / D
        lo, hi = 0.0, 1.0
        for _ in range(12):
            k = (lo + hi) / 2
            if skyline_pack([(w * k, h * k) for w, h in sizes], side, pad):
                lo = k
            else:
                hi = k
        scale = lo
        pos = skyline_pack([(w * scale, h * scale) for w, h in sizes], side, pad)
    for (loops, pts, w, h), (x, y, turned) in zip(shapes, pos):
        for l, p in zip(loops, pts):
            q = Vector((p.y, w - p.x)) if turned else p  # quarter turn inside its box
            l[uv].uv = ((x + q.x * scale) / side, (y + q.y * scale) / side)
    return px, scale, len(isl)


def unwrap(me, C, M=None):
    """Seam, unwrap, scale and pack `me` in place. M: the mesh's frame in the world (for
    what is visible); None = the mesh frame is the world frame."""
    U = C["uv"]
    M = M if M is not None else Matrix.Identity(4)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    hard = mark_hard_seams(bm, U)
    hidden = sum(cut_to_disc(faces, M) for faces in islands(bm))
    bm.to_mesh(me)
    bm.free()
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name=U["layer"])
    splits = 0
    for rnd in range(U["split_rounds"] + 1):
        _run_unwrap(me, U["method"])
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.normal_update()
        uv = bm.loops.layers.uv.active
        bad = bad_islands(bm, uv, U["texel_density"], U["split_tolerance_px"])
        for faces in [b for b in bad if len(b) == 1]:  # one twisted face: unfold it exactly
            unfold_face(faces[0], uv)
        bad = [b for b in bad if len(b) > 1]
        if not bad or rnd == U["split_rounds"]:
            break
        for faces in bad:
            splits += split_island(faces)
        for faces in islands(bm):
            hidden += cut_to_disc(faces, M)
        bm.to_mesh(me)
        bm.free()
    px, scale, n_isl = layout(bm, uv, U)
    bm.to_mesh(me)
    bm.free()
    if CHAMFER in me.attributes:  # only needed for the seams
        me.attributes.remove(me.attributes[CHAMFER])
    me[TEXTURE_PROP] = px
    me[DENSITY_PROP] = U["texel_density"] * scale
    return {"islands": n_isl, "hard_seams": hard, "hidden_seams": hidden, "split_seams": splits,
            "texture_px": px, "scale": scale, "bad_left": len(bad)}
