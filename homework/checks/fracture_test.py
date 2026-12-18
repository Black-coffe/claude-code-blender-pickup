"""Fracture test: our own 3D Voronoi fracture of the intact mesh (no Cell Fracture add-on).

Seeds: fracture.cells points inside the object, drawn from random.Random(meta.seed +
fracture.seed_offset + crc32(name)); fracture.impact_share of them cluster (Gaussian,
fracture.impact_spread) around the point the physics projectile will hit, so the object
breaks finer where it is hit. Each Voronoi cell is the object cut by the bisecting plane to
every other seed (bmesh bisect_plane, the outer side cleared) with each cut closed by a filled
cap. Every connected shell of the object (a handle sunk into a skin is its own shell) is cut on
its own, so overlapping shells never confuse a cap; a cell's pieces form one shard.
Shard caps are triangulated: shards are physics pieces, not game meshes.

Checks:
  shards       at least fracture.min_shards shards (pieces below fracture.min_shard_volume dropped)
  closed       every shard is a closed solid (each edge has two faces) with positive volume
  volume       the shards together keep the object's volume within fracture.volume_tolerance
  deterministic fracturing twice gives the same shards
"""
import hashlib
import json
import random
import zlib

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from common import bm_of, world_matrix


def split_shells(bm):
    """One bmesh per connected shell."""
    seen, comps = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, comp = [f], set()
        seen.add(f.index)
        while stack:
            g = stack.pop()
            comp.add(g.index)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        comps.append(comp)
    out = []
    for comp in comps:
        b = bm.copy()
        b.faces.ensure_lookup_table()
        bmesh.ops.delete(b, geom=[f for f in b.faces if f.index not in comp], context="FACES")
        bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context="VERTS")
        out.append(b)
    return out


def inside_test(tree):
    def inside(p):
        loc, nrm, _, _ = tree.find_nearest(p)
        return loc is not None and (p - loc).dot(nrm) < 0
    return inside


def impact_point(tree, lo, hi, d):
    """Where a projectile flying along d at the bounding-box centre first meets the object."""
    c = (lo + hi) / 2
    far = (hi - lo).length + 1.0
    loc, _, _, _ = tree.ray_cast(c - d * far, d, 2 * far)
    return loc if loc is not None else c


def seeds_for(name, C, inside, lo, hi, impact):
    F = C["fracture"]
    rnd = random.Random(C["meta"]["seed"] + F["seed_offset"] + zlib.crc32(name.encode()))
    n, n_imp = F["cells"], round(F["cells"] * F["impact_share"])
    out = []
    for _ in range(400 * n):
        if len(out) == n:
            break
        if len(out) < n_imp:
            p = Vector([rnd.gauss(impact[i], F["impact_spread"]) for i in range(3)])
        else:
            p = Vector([rnd.uniform(lo[i], hi[i]) for i in range(3)])
        if inside(p) and all((p - q).length > 1e-3 for q in out):
            out.append(p)
    return out


def cut_cell(shell, seeds, i):
    bm = shell.copy()
    si = seeds[i]
    for j, sj in enumerate(seeds):
        if j == i or not bm.verts:
            continue
        n = (sj - si).normalized()
        mid = (si + sj) / 2
        if all((v.co - mid).dot(n) <= 0 for v in bm.verts):
            continue                                    # the plane misses what is left
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-7, plane_co=mid, plane_no=n, clear_outer=True)
        # the shell was closed before this cut, so every open edge now lies on the cut
        edges = [e for e in bm.edges if e.is_boundary]
        if edges:
            bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges, normal=n)
            left = [e for e in bm.edges if e.is_boundary]
            if left:  # a loop the triangle fill could not take (it gives up on some outlines)
                bmesh.ops.holes_fill(bm, edges=left, sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    outward(bm)
    return bm


def outward(bm):
    """Every connected piece faces outward: recalc_face_normals can leave a piece inside out."""
    bm.faces.ensure_lookup_table()
    seen = set()
    for f in bm.faces:
        if f in seen:
            continue
        comp, stack = [], [f]
        seen.add(f)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        vol = 0.0
        for g in comp:
            vs = [v.co for v in g.verts]
            for i in range(1, len(vs) - 1):
                vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
        if vol < 0:
            bmesh.ops.reverse_faces(bm, faces=comp)


def fracture(ob, name, C, direction):
    M = world_matrix(ob)
    src = bm_of(ob.data, M)
    tree = BVHTree.FromBMesh(src)
    lo = Vector([min(v.co[i] for v in src.verts) for i in range(3)])
    hi = Vector([max(v.co[i] for v in src.verts) for i in range(3)])
    impact = impact_point(tree, lo, hi, direction)
    seeds = seeds_for(name, C, inside_test(tree), lo, hi, impact)
    shells = split_shells(src)
    vol0 = sum(abs(s.calc_volume(signed=True)) for s in shells)
    shards = []
    for i in range(len(seeds)):
        merged = bmesh.new()
        tmp_me = None
        for sh in shells:
            piece = cut_cell(sh, seeds, i)
            if piece.verts and abs(piece.calc_volume(signed=True)) >= C["fracture"]["min_shard_volume"]:
                tmp_me = tmp_me or bpy.data.meshes.new("_hw_tmp")
                piece.to_mesh(tmp_me)
                merged.from_mesh(tmp_me)
            piece.free()
        if tmp_me is not None:
            bpy.data.meshes.remove(tmp_me)
        if merged.verts:
            shards.append((i, merged))
        else:
            merged.free()
    for s in shells:
        s.free()
    src.free()
    return {"impact": impact, "seeds": seeds, "shards": shards, "volume": vol0}


def shard_digest(shards):
    h = hashlib.sha256()
    for i, bm in shards:
        h.update(json.dumps([i, sorted([round(c, 6) + 0.0 for c in v.co] for v in bm.verts)]).encode())
    return h.hexdigest()


def run(ob, name, C):
    F = C["fracture"]
    d = Vector(C["physics"]["projectile_dir"]).normalized()
    a = fracture(ob, name, C, d)
    b = fracture(ob, name, C, d)
    same = shard_digest(a["shards"]) == shard_digest(b["shards"])
    for _, bm in b["shards"]:
        bm.free()
    open_edges, bad_volume, vols = 0, 0, []
    for _, bm in a["shards"]:
        oe = sum(1 for e in bm.edges if len(e.link_faces) != 2)
        v = bm.calc_volume(signed=True)
        open_edges += oe
        bad_volume += v <= 0
        vols.append(v)
    total = sum(vols)
    share = abs(total / a["volume"] - 1) if a["volume"] else 1.0
    r = {"seeds": len(a["seeds"]), "shards": len(a["shards"]), "open_edges": open_edges,
         "non_positive_volume": int(bad_volume), "object_volume": round(a["volume"], 6),
         "shard_volume": round(total, 6), "volume_error": round(share, 5),
         "smallest_shard": round(min(vols), 7) if vols else None,
         "impact": [round(c, 4) for c in a["impact"]], "deterministic": same}
    r["green"] = bool(len(a["shards"]) >= F["min_shards"] and open_edges == 0 and bad_volume == 0
                      and share <= F["volume_tolerance"] and same)
    return r, a
