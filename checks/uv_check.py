"""UV checks for every part mesh (intact, damage states and glass shards). Run from disk inside Blender.

Set PARTS (list of collection names) before exec to check a subset; default is
contract mesh_check.parts. Writes out/uv_check.json and sets REPORT (summary).
Every mesh datablock is checked once (the four wheels share one mesh).

Per mesh (texture size T = the mesh's "uv_texture_px", target density D = uv.texel_density):
  missing_uv          no UV layer named uv.layer, or T not one of uv.texture_sizes
  out_of_bounds       UV corners outside the 0..1 square;  border_px: closest corner to the edge
  flipped             UV triangles wound against their island (folds)
  overlaps            pairs of UV triangles that overlap (each shrunk by uv.overlap_tolerance_px,
                      so neighbours sharing an edge only touch); islands found from UV connectivity
  hard_not_seam       edges sharper than uv.seam_angle_deg that are not seams
  split_not_seam      edges where the UVs split but no seam is marked
  island_density      texel density per island, T * sqrt(UV area / surface area), px per metre;
                      every island must be within uv.density_tolerance of D
  face_density_p01/p99  area-weighted 1st / 99th percentile of per-face density / D
  stretch_mean/p99    area-weighted mean / 99th percentile of sigma_max / sigma_min of the
                      surface-to-UV map per triangle (1 = angles kept exactly)
A part is green when all its meshes are. The truck is green when every part is green.
"""
import importlib
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402
import _uv  # noqa: E402  (face_tris only: the exporter's triangulation)

importlib.reload(_uv)

C = _contract.load()
U = C["uv"]
PARTS = globals().get("PARTS") or C["mesh_check"]["parts"]
D = U["texel_density"]


def _weighted_pct(vals, weights, q):
    order = np.argsort(vals)
    v, w = vals[order], weights[order]
    c = np.cumsum(w)
    return float(v[min(np.searchsorted(c, q * c[-1]), len(v) - 1)])


def uv_islands(bm, uv):
    """Face islands joined across edges whose UVs agree on both sides."""
    parent = list(range(len(bm.faces)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    split_not_seam = 0
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        f, g = e.link_faces
        same = True
        for v in e.verts:
            a = next(l for l in f.loops if l.vert is v)[uv].uv
            b = next(l for l in g.loops if l.vert is v)[uv].uv
            if (a - b).length > 1e-6:
                same = False
        if same:
            parent[find(f.index)] = find(g.index)
        elif not e.seam:
            split_not_seam += 1
    return [find(i) for i in range(len(bm.faces))], split_not_seam


def overlap_pairs(T2):
    """Count overlapping pairs among UV triangles T2 (n, 3, 2): grid broad phase, then a
    separating-axis test on the six edge normals of each pair (numpy)."""
    n = len(T2)
    if n < 2:
        return 0
    lo, hi = T2.min(axis=1), T2.max(axis=1)
    size = max(float(np.median((hi - lo).max(axis=1))) * 2.0, 1e-4)
    c0 = np.floor(lo / size).astype(np.int64)
    c1 = np.floor(hi / size).astype(np.int64)
    cells = {}
    for i in range(n):
        for cx in range(c0[i, 0], c1[i, 0] + 1):
            for cy in range(c0[i, 1], c1[i, 1] + 1):
                cells.setdefault((cx, cy), []).append(i)
    pa, pb = [], []
    for members in cells.values():
        if len(members) < 2:
            continue
        m = np.array(members)
        a, b = np.triu_indices(len(m), 1)
        pa.append(m[a])
        pb.append(m[b])
    if not pa:
        return 0
    pa, pb = np.concatenate(pa), np.concatenate(pb)
    code = np.unique(pa * n + pb)
    pa, pb = code // n, code % n
    # bounding boxes first
    keep = np.all(lo[pa] < hi[pb], axis=1) & np.all(lo[pb] < hi[pa], axis=1)
    pa, pb = pa[keep], pb[keep]
    A, B = T2[pa], T2[pb]
    separated = np.zeros(len(pa), bool)
    for X in (A, B):
        for k in range(3):
            d = X[:, (k + 1) % 3] - X[:, k]
            ax = np.stack([-d[:, 1], d[:, 0]], axis=1)
            pA = np.einsum("nij,nj->ni", A, ax)
            pB = np.einsum("nij,nj->ni", B, ax)
            separated |= (pA.max(1) <= pB.min(1)) | (pB.max(1) <= pA.min(1))
    return int((~separated).sum())


def check_mesh(me):
    r = {"texture_px": me.get("uv_texture_px")}
    layer = me.uv_layers.get(U["layer"])
    T = r["texture_px"]
    if layer is None or T not in U["texture_sizes"]:
        r["missing_uv"] = 1
        return r
    r["missing_uv"] = 0
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uv = bm.loops.layers.uv[U["layer"]]
    lim = math.radians(U["seam_angle_deg"])
    r["hard_not_seam"] = sum(1 for e in bm.edges
                             if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > lim and not e.seam)
    island_of, r["split_not_seam"] = uv_islands(bm, uv)

    # triangles as exported (no slivers), UV in px, surface in metres
    tri_uv, tri_co, tri_face = [], [], []
    for f in bm.faces:
        ls = f.loops
        for t in _uv.face_tris(f):
            tri = [ls[i] for i in t]
            tri_uv.append([tuple(l[uv].uv) for l in tri])
            tri_co.append([tuple(l.vert.co) for l in tri])
            tri_face.append(f.index)
    UVt = np.array(tri_uv) * T
    P = np.array(tri_co)
    tf = np.array(tri_face)
    isl = np.array(island_of)[tf]
    all_uv = np.array([tuple(l[uv].uv) for f in bm.faces for l in f.loops])
    bm.free()

    r["out_of_bounds"] = int(np.sum((all_uv < 0) | (all_uv > 1)))
    r["border_px"] = round(float(min(all_uv.min(), (1 - all_uv).min()) * T), 2)

    e1, e2 = UVt[:, 1] - UVt[:, 0], UVt[:, 2] - UVt[:, 0]
    a_uv = 0.5 * (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])       # px^2, signed
    a3 = 0.5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)  # m^2
    # flips: a triangle wound against the bulk of its island
    sign_isl = {}
    for i_, a_ in zip(isl, a_uv):
        sign_isl[i_] = sign_isl.get(i_, 0.0) + a_
    major = np.array([1.0 if sign_isl[i_] >= 0 else -1.0 for i_ in isl])
    r["flipped"] = int(np.sum(a_uv * major <= 0))

    # overlaps: every triangle shrunk towards its centre so shared edges only touch
    cen = UVt.mean(axis=1, keepdims=True)
    per = (np.linalg.norm(e1, axis=1) + np.linalg.norm(e2, axis=1)
           + np.linalg.norm(UVt[:, 2] - UVt[:, 1], axis=1))
    r_in = 2 * np.abs(a_uv) / np.maximum(per, 1e-12)
    f_shrink = np.clip(1 - U["overlap_tolerance_px"] / np.maximum(r_in, 1e-12), 0, 1)
    r["overlaps"] = overlap_pairs(cen + (UVt - cen) * f_shrink[:, None, None])

    # texel density per island and per face (px per metre)
    dens_isl = {}
    for i_ in np.unique(isl):
        m = isl == i_
        dens_isl[int(i_)] = math.sqrt(abs(a_uv[m].sum()) / max(a3[m].sum(), 1e-18))
    di = np.array(list(dens_isl.values()))
    r["islands"] = len(di)
    r["island_density_min"] = round(float(di.min()), 2)
    r["island_density_max"] = round(float(di.max()), 2)
    tol = U["density_tolerance"]
    r["islands_off_density"] = int(np.sum(np.abs(di / D - 1) > tol))
    ok = a3 > 1e-12
    fd = np.sqrt(np.abs(a_uv[ok]) / a3[ok]) / D
    r["face_density_p01"] = round(_weighted_pct(fd, a3[ok], 0.01), 3)
    r["face_density_p99"] = round(_weighted_pct(fd, a3[ok], 0.99), 3)

    # stretch: singular values of the surface-to-UV map per triangle
    q1 = P[:, 1] - P[:, 0]
    q2 = P[:, 2] - P[:, 0]
    L1 = np.linalg.norm(q1, axis=1)
    xh = q1 / np.maximum(L1, 1e-12)[:, None]
    x2 = np.einsum("ni,ni->n", q2, xh)
    y2 = np.linalg.norm(q2 - xh * x2[:, None], axis=1)
    good = ok & (L1 > 1e-9) & (y2 > 1e-9)
    # J maps the triangle's 2D frame (L1,0),(x2,y2) onto the UV edges e1, e2 (px)
    j11 = e1[:, 0] / np.maximum(L1, 1e-12)
    j21 = e1[:, 1] / np.maximum(L1, 1e-12)
    j12 = (e2[:, 0] - j11 * x2) / np.maximum(y2, 1e-12)
    j22 = (e2[:, 1] - j21 * x2) / np.maximum(y2, 1e-12)
    a = j11 ** 2 + j21 ** 2
    b = j11 * j12 + j21 * j22
    c = j12 ** 2 + j22 ** 2
    root = np.sqrt(np.maximum(((a - c) / 2) ** 2 + b ** 2, 0))
    s1 = np.sqrt(np.maximum((a + c) / 2 + root, 0))
    s2 = np.sqrt(np.maximum((a + c) / 2 - root, 1e-30))
    st = (s1 / s2)[good]
    w = a3[good]
    r["stretch_mean"] = round(float((st * w).sum() / w.sum()), 4)
    r["stretch_p99"] = round(_weighted_pct(st, w, 0.99), 4)
    r["stretch_max"] = round(float(st.max()), 3)
    lo_, hi_ = U["face_density_range"]
    r["green"] = bool(r["out_of_bounds"] == 0 and r["flipped"] == 0 and r["overlaps"] == 0
                      and r["hard_not_seam"] == 0 and r["split_not_seam"] == 0
                      and r["islands_off_density"] == 0
                      and lo_ <= r["face_density_p01"] and r["face_density_p99"] <= hi_
                      and r["stretch_mean"] <= U["stretch_mean_max"]
                      and r["stretch_p99"] <= U["stretch_p99_max"])
    return r


def main():
    report, seen = {}, {}
    all_green = True
    dens = []
    for part in PARTS:
        coll = bpy.data.collections.get(part)
        if coll is None:
            report[part] = {"green": False, "error": "collection missing"}
            all_green = False
            continue
        meshes = {}
        for ob in sorted((o for o in coll.objects if o.type == "MESH"), key=lambda o: o.name):
            me = ob.data
            if me.name not in seen:
                seen[me.name] = check_mesh(me)
            meshes[ob.name] = seen[me.name]
        rs = list(meshes.values())
        green = bool(rs) and all(m.get("green") and not m["missing_uv"] for m in rs)
        keys = ("missing_uv", "out_of_bounds", "flipped", "overlaps", "hard_not_seam", "split_not_seam",
                "islands_off_density")
        summ = {k: sum(m.get(k, 0) for m in rs) for k in keys}
        have = [m for m in rs if not m["missing_uv"]]
        if have:
            summ.update(
                meshes=len(rs), islands=sum(m["islands"] for m in have),
                textures=sorted({m["texture_px"] for m in have}),
                island_density=[min(m["island_density_min"] for m in have), max(m["island_density_max"] for m in have)],
                face_density_p01_min=min(m["face_density_p01"] for m in have),
                face_density_p99_max=max(m["face_density_p99"] for m in have),
                stretch_mean_max=max(m["stretch_mean"] for m in have),
                stretch_p99_max=max(m["stretch_p99"] for m in have),
                border_px_min=min(m["border_px"] for m in have))
            dens += [m["island_density_min"] for m in have] + [m["island_density_max"] for m in have]
        report[part] = {"green": green, **summ, "per_object": meshes}
        all_green &= green
    out = {"all_green": all_green, "texel_density_target": D,
           "texel_density_truck": [min(dens), max(dens)] if dens else None,
           "density_spread": round(max(dens) / min(dens), 4) if dens else None,
           "meshes_checked": len(seen), "parts": report}
    os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    name = "uv_check.json" if PARTS == C["mesh_check"]["parts"] else f"uv_check_{'_'.join(PARTS)}.json"
    with open(os.path.join(ROOT, "out", name), "w") as f:
        json.dump(out, f, indent=2)
    return out


if __name__ == "__main__":
    REPORT = main()
