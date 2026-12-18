"""Glass: a pane in the slot of every window frame, and the same pane pre-fractured into shards.

Windows: windshield and rear window (mounted on the body), four door windows (mounted on their
doors). Each window has one bolt empty at the pane centre (local Z = pane normal) carrying:
  glass_<window>              intact pane (visible): closed quad prism of the window outline
                              moved into the frame's glass slot
  glass_<window>_shard_NN     the broken state (hidden): one object per shard, so each can be
                              a rigid body; origin at the shard's centroid
Fracture is our own 2D Voronoi (Blender's Cell Fracture add-on is not used): seeds are drawn
from a seeded RNG, half of them clustered around an impact point; every cell is the pane
outline clipped by the perpendicular bisectors to all other seeds, shrunk by half the crack
gap, and extruded to the glass thickness. Cells are convex, so their caps split into a fan of
quads (an odd outline gets one extra point on its longest edge): every shard is a closed,
quad-only solid.
"""
import importlib
import math
import os
import random
import sys
import zlib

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

PART = "glass"
C = _contract.load()
L = _layout.Layout(C)
G, Y = C["glass"], C["body"]


def windows():
    """(window name, frame path, mounts_on, shard count) in a fixed order."""
    out = [("windshield", L.windshield_path(), "body", G["shards"]["windshield"]),
           ("rear_window", L.rear_window_path(), "body", G["shards"]["rear_window"])]
    for which in ("front", "rear"):
        for sg, side in ((-1, "L"), (1, "R")):
            door = f"door_{which}_{side}"
            out.append((door, L.door_window_path(which, sg), door, G["shards"]["door"]))
    return out


# ------------------------------------------------------------------ 2D helpers (pane plane)
def area(poly):
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))


def inside(poly, p):
    """Point in a convex counter-clockwise polygon."""
    return all((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0
               for a, b in zip(poly, poly[1:] + poly[:1]))


def clip(poly, d, k):
    """Keep the part of a convex polygon where dot(p, d) <= k (Sutherland-Hodgman, one plane)."""
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        fa, fb = a[0] * d[0] + a[1] * d[1] - k, b[0] * d[0] + b[1] * d[1] - k
        if fa <= 0:
            out.append(a)
        if fa * fb < 0:
            t = fa / (fa - fb)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def tidy(poly, min_edge):
    """Merge outline points closer than min_edge; drop points on a straight line."""
    out = []
    for p in poly:
        if not out or math.dist(p, out[-1]) >= min_edge:
            out.append(p)
    while len(out) > 1 and math.dist(out[0], out[-1]) < min_edge:
        out.pop()
    return out


def even(poly):
    """Split the longest edge of an odd outline, so its cap splits into quads."""
    if len(poly) % 2 == 0:
        return poly
    i = max(range(len(poly)), key=lambda k: math.dist(poly[k], poly[(k + 1) % len(poly)]))
    a, b = poly[i], poly[(i + 1) % len(poly)]
    return poly[:i + 1] + [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)] + poly[i + 1:]


def voronoi(poly, count, rnd):
    """Seeds (clustered around an impact point) and their clipped, gap-shrunk convex cells."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    (x0, x1), (y0, y1) = (min(xs), max(xs)), (min(ys), max(ys))
    zl, zh = G["impact_zone"]
    impact = (x0 + (x1 - x0) * rnd.uniform(zl, zh), y0 + (y1 - y0) * rnd.uniform(zl, zh))
    spacing = G["seed_spacing"] * math.sqrt(area(poly) / count)
    n_imp = round(count * G["impact_share"])
    seeds = []
    for attempt in range(200 * count):
        if len(seeds) == count:
            break
        if len(seeds) < n_imp:
            p = (rnd.gauss(impact[0], G["impact_spread"]), rnd.gauss(impact[1], G["impact_spread"]))
        else:
            p = (rnd.uniform(x0, x1), rnd.uniform(y0, y1))
        if inside(poly, p) and all(math.dist(p, s) >= spacing for s in seeds):
            seeds.append(p)
    half_gap = G["shard_gap"] / 2
    cells = []
    for i, s in enumerate(seeds):
        cell = list(poly)
        for j, t in enumerate(seeds):
            if i == j or len(cell) < 3:
                continue
            d = (t[0] - s[0], t[1] - s[1])
            ln = math.hypot(*d)
            d = (d[0] / ln, d[1] / ln)
            mid = ((s[0] + t[0]) / 2, (s[1] + t[1]) / 2)
            cell = clip(cell, d, mid[0] * d[0] + mid[1] * d[1] - half_gap)
        cell = tidy(cell, G["min_edge"])
        if len(cell) >= 3 and area(cell) > G["min_edge"] ** 2:
            cells.append(cell)
    return impact, seeds, cells


# ------------------------------------------------------------------ solids
def prism(sh, poly, to3d, half):
    """Closed quad prism over a convex 2D outline (even point count), +-half across the pane."""
    poly = even(poly)
    n = len(poly)
    top = [sh.vert(("t", k), to3d(p, half)) for k, p in enumerate(poly)]
    bot = [sh.vert(("b", k), to3d(p, -half)) for k, p in enumerate(poly)]
    for ring in (top, bot):
        for k in range(1, n - 2, 2):
            sh.face([ring[0], ring[k], ring[k + 1], ring[k + 2]])
    for k in range(n):
        sh.face([top[k], top[(k + 1) % n], bot[(k + 1) % n], bot[k]])
    bmesh.ops.recalc_face_normals(sh.bm, faces=sh.faces)


def pane_frame(path):
    """Pane outline in the slot: 3D loop, its plane frame (centre, e1, e2, normal) and 2D outline."""
    fw, sd = Y["window_frame_width"], Y["glass_slot_depth"]
    loop, N = _mesh.offset_loop(path, fw - sd + G["edge_clearance"])
    c = sum(loop, Vector()) / len(loop)
    e1 = loop[1] - loop[0]
    e1 = (e1 - N * e1.dot(N)).normalized()
    e2 = N.cross(e1)
    poly = [((p - c).dot(e1), (p - c).dot(e2)) for p in loop]
    if area(poly) < 0:
        poly.reverse()
    return c, e1, e2, N, poly


def build():
    coll = _mesh.reset_collection(PART)
    mat = _mesh.material(G["material"], G["color"])
    half = G["thickness"] / 2
    report = {}
    for win, path, mounts_on, count in windows():
        c, e1, e2, N, poly = pane_frame(path)
        to3d = lambda p, h: c + e1 * p[0] + e2 * p[1] + N * h
        name = f"glass_{win}"
        bm = bmesh.new()
        prism(_mesh.Shell(bm), poly, to3d, half)
        me = _mesh.make_mesh(name, bm, C, [mat], _mesh.attach_matrix(c, N), bevel=False)
        pane = _mesh.attach_object(name, me, coll, f"{name}_mount", c, N, "bolt",
                                   Y["attach_display_size"], {"mounts_on": mounts_on})
        pane["state"] = "intact"
        emp = pane.parent
        emp["states"] = "intact,broken"
        rnd = random.Random(C["meta"]["seed"] + G["seed_offset"] + zlib.crc32(name.encode()))
        impact, seeds, cells = voronoi(poly, count, rnd)
        emp["impact"] = list(to3d(impact, 0.0))
        inv = emp.matrix_world.inverted()
        for k, cell in enumerate(cells):
            cx = sum(p[0] for p in cell) / len(cell)
            cy = sum(p[1] for p in cell) / len(cell)
            sc = to3d((cx, cy), 0.0)
            sname = f"{name}_shard_{k:02d}"
            bm = bmesh.new()
            prism(_mesh.Shell(bm), cell, to3d, half)
            M = _mesh.attach_matrix(sc, N)
            me = _mesh.make_mesh(sname, bm, C, [mat], M, bevel=False)
            ob = _mesh.child_object(sname, me, coll, emp)
            ob.matrix_basis = inv @ M
            ob["state"] = "broken"
            ob["panel"] = name
            ob.hide_viewport = ob.hide_render = True
        report[name] = {"seeds": len(seeds), "shards": len(cells), "asked": count,
                        "pane_area": round(area(poly), 4),
                        "shard_area": round(sum(area(cl) for cl in cells), 4)}
    return coll, report


if __name__ == "__main__":
    _coll, REPORT = build()
