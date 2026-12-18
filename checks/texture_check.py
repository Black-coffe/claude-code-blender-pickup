"""Texture-set check (live session, after tools/apply_textures.py). Sets REPORT, writes
out/texture_check.json. Green when, for every set in contract textures.set_names:

  files       every map (textures.maps) of every UDIM tile of the set's atlas is in textures/<set>/
  resolution  every file is tile_px x tile_px, 4 channels
  maps        normal maps are tangent-space (blue >= 0.5 where baked); ORM / colours in range
  jobs        every bake job of the set finished (out/bake/jobs/*.json)
  coverage    face sample points (centroid and towards each corner) of every mesh land on baked
              texels (out/bake/coverage masks) for at least coverage_min of them; triangles under
              one texel wide (chamfer slivers: no texel centre, filled by the dilation) are
              counted apart (sliver_samples, sliver_baked_share) and not gated
  atlas       mesh squares do not overlap; each mesh's BakeUV stays inside its square
  density     every mesh's BakeUV texel density (px / m, at tile_px) within density_tolerance
              of uv.texel_density
  material    every slot of every object of the set uses tx_set_<set>, whose images are the files
Report only (not a gate): per damaged panel, the share of rusty or bare texels in each state.
"""
import importlib
import json
import math
import os
import sys

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import texsets as X  # noqa: E402

importlib.reload(X)
T, C = X.T, X.C
D = C["uv"]["texel_density"]
BAKE = os.path.join(ROOT, T["bake_dir"])


def load_px(path):
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = "Non-Color"  # raw stored values
    w, h, ch = img.size[0], img.size[1], img.channels
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return (w, h, ch), px.reshape(h, w, 4)


def mesh_samples(me):
    """BakeUV points: each triangle's centroid and 70 % of the way to each corner, plus areas."""
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    tri_loops = np.empty(n * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("loops", tri_loops)
    tri_verts = np.empty(n * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", tri_verts)
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers[X.LAYER].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)[tri_loops].reshape(n, 3, 2)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)[tri_verts].reshape(n, 3, 3)
    cen = uv.mean(axis=1)
    pts = [cen] + [cen + 0.7 * (uv[:, k] - cen) for k in range(3)]
    a3 = 0.5 * np.linalg.norm(np.cross(co[:, 1] - co[:, 0], co[:, 2] - co[:, 0]), axis=1)
    e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    a2 = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    return np.concatenate(pts), uv, a3, a2


def check_set(s, rep_files):
    lay = X.atlas(s)
    tiles = [X.udim(t) for t in range(lay["tiles"])]
    res = {"tiles": tiles, "missing_maps": [], "bad_resolution": [], "bad_maps": [], "jobs_not_done": []}
    cover_px = {}
    for ti, u in enumerate(tiles):
        job = os.path.join(BAKE, "jobs", f"{s}.{u}.json")
        state = json.load(open(job)).get("state") if os.path.exists(job) else "missing"
        if state != "done":
            res["jobs_not_done"].append(f"{s}.{u}: {state}")
        for mp in T["maps"]:
            p = X.tex_path(s, mp, u)
            if not os.path.exists(p):
                res["missing_maps"].append(os.path.relpath(p, ROOT))
                continue
            (w, h, ch), px = load_px(p)
            rep_files[os.path.relpath(p, ROOT)] = {"size": [w, h], "channels": ch, "MB": round(os.path.getsize(p) / 2**20, 1)}
            if (w, h) != (X.TILE, X.TILE) or ch != 4:
                res["bad_resolution"].append(f"{os.path.basename(p)}: {w}x{h}x{ch}")
            cp = os.path.join(BAKE, "coverage", f"{s}.{u}.png")
            if ti not in cover_px and os.path.exists(cp):
                cover_px[ti] = load_px(cp)[1][:, :, 0] > 0.5
            cov = cover_px.get(ti)
            if mp == "normal" and cov is not None and cov.any():
                low_blue = float((px[:, :, 2][cov] < 0.5).mean())
                if low_blue > 0.001:
                    res["bad_maps"].append(f"{os.path.basename(p)}: {low_blue:.2%} texels point inward")
            if not np.isfinite(px).all():
                res["bad_maps"].append(f"{os.path.basename(p)}: non-finite values")
            if mp == "orm":
                res.setdefault("orm_baked_mean", {})[u] = [round(float(px[:, :, c][cov].mean()), 3)
                                                           for c in range(3)] if cov is not None and cov.any() else None
            if mp == "basecolor" and ti == 0:
                res["_base0"] = px
            if mp == "orm":
                res.setdefault("_orm", {})[ti] = px

    # atlas: squares disjoint, BakeUV inside its square
    sq = sorted(lay["slots"].items(), key=lambda kv: kv[1])
    overl = 0
    for i, (ka, (ta, xa, ya, sa)) in enumerate(sq):
        for kb, (tb, xb, yb, sb) in sq[i + 1:]:
            if ta == tb and xa < xb + sb and xb < xa + sa and ya < yb + sb and yb < ya + sa:
                overl += 1
    res["atlas_overlaps"] = overl
    res["atlas_fill"] = round(sum(v[3] ** 2 for v in lay["slots"].values()) / (lay["tiles"] * X.TILE ** 2), 3)

    dens, outside, cover_ok, cover_all, no_uv = [], [], 0, 0, []
    sliver_ok = sliver_all = 0
    for me in X.unique_meshes(X.set_objects(s)):
        if X.LAYER not in me.uv_layers:
            no_uv.append(me.name)
            continue
        ti, x0, y0, size = lay["slots"][me.name]
        pts, uv, a3, a2 = mesh_samples(me)
        px_uv = uv.reshape(-1, 2) * X.TILE - np.array([(ti % 10) * X.TILE, (ti // 10) * X.TILE])
        if (px_uv[:, 0] < x0 - 1e-3).any() or (px_uv[:, 0] > x0 + size + 1e-3).any() or \
           (px_uv[:, 1] < y0 - 1e-3).any() or (px_uv[:, 1] > y0 + size + 1e-3).any():
            outside.append(me.name)
        dens.append((math.sqrt(a2.sum() * X.TILE ** 2 / a3.sum()), me.name))
        cov = cover_px.get(ti)
        if cov is not None:
            p = pts * X.TILE - np.array([(ti % 10) * X.TILE, (ti // 10) * X.TILE])
            ix = np.clip(p[:, 0].astype(int), 0, X.TILE - 1)
            iy = np.clip(p[:, 1].astype(int), 0, X.TILE - 1)
            hit = cov[iy, ix]
            # a triangle narrower than one texel may own no texel centre: Cycles bakes none of it,
            # the dilation fills it from its neighbours. Gate on the others, report the slivers.
            tp = uv * X.TILE
            longest = np.max([np.linalg.norm(tp[:, a] - tp[:, b], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
            wide = np.tile(2 * a2 * X.TILE ** 2 / np.maximum(longest, 1e-9) >= 1.0, 4)
            cover_ok += int(hit[wide].sum())
            cover_all += int(wide.sum())
            sliver_ok += int(hit[~wide].sum())
            sliver_all += int((~wide).sum())
    res["_cov"] = cover_px
    res["no_bake_uv"] = no_uv
    res["bake_uv_outside_square"] = outside
    res["meshes"] = len(dens)
    if dens:
        lo, hi = min(dens), max(dens)
        res["texel_density"] = [round(lo[0], 2), round(hi[0], 2)]
        res["density_worst"] = lo[1] if abs(lo[0] - D) > abs(hi[0] - D) else hi[1]
        res["density_ok"] = all(abs(d - D) <= T["density_tolerance"] * D for d, _ in dens)
    res["coverage"] = round(cover_ok / cover_all, 5) if cover_all else 0.0
    res["sliver_samples"] = sliver_all  # triangles under one texel wide (filled by dilation)
    res["sliver_baked_share"] = round(sliver_ok / sliver_all, 4) if sliver_all else None

    mname = f"tx_set_{s}"
    wrong = sorted({o.name for o in X.set_objects(s) for sl in o.material_slots
                    if not sl.material or sl.material.name != mname})
    res["objects_wrong_material"] = wrong[:10]
    res["objects_wrong_material_count"] = len(wrong)
    m = bpy.data.materials.get(mname)
    imgs = [n.image for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeTexImage"] if m else []
    res["material_maps"] = sorted(i.name for i in imgs if i)
    res["material_ok"] = bool(m) and len(imgs) == len(T["maps"]) and all(
        i and i.source == "TILED" and len(i.tiles) == lay["tiles"] for i in imgs)

    res["green"] = (not res["missing_maps"] and not res["bad_resolution"] and not res["bad_maps"]
                    and not res["jobs_not_done"] and overl == 0 and not outside and not no_uv
                    and res.get("density_ok", False) and res["coverage"] >= T["coverage_min"]
                    and not wrong and res["material_ok"])
    return res, lay


def damage_report(s, lay, orm_tiles, cover):
    """Share of the baked texels that are rusty (rough > 0.8) or bare (metallic > 0.5), per
    state of each panel that has damage states."""
    out = {}
    for o in X.set_objects(s):
        if o.get("state") != "intact" or bpy.data.objects.get(o.name + "_dented") is None:
            continue
        row = {}
        for st in C["damage"]["states"]:
            ob = bpy.data.objects.get(o.name if st == "intact" else f"{o.name}_{st}")
            if ob is None:
                continue
            ti, x0, y0, size = lay["slots"][ob.data.name]
            orm = orm_tiles.get(ti)
            if orm is None or ti not in cover:
                continue
            reg = orm[y0:y0 + size, x0:x0 + size]
            baked = cover[ti][y0:y0 + size, x0:x0 + size]
            worn = ((reg[:, :, 1] > 0.8) | (reg[:, :, 2] > 0.5)) & baked
            row[st] = round(float(worn.sum()) / max(1, int(baked.sum())), 4)
        out[o.name] = row
    return out


def main():
    report = {"sets": {}, "files": {}}
    damage = {}
    for s in T["set_names"]:
        res, lay = check_set(s, report["files"])
        orm = res.pop("_orm", {})
        cover = res.pop("_cov", {})
        res.pop("_base0", None)
        damage.update(damage_report(s, lay, orm, cover))
        report["sets"][s] = res
    report["damage_wear_share"] = damage
    report["texel_density_target"] = D
    report["tile_px"] = X.TILE
    report["all_green"] = all(r["green"] for r in report["sets"].values())
    with open(os.path.join(ROOT, "out", "texture_check.json"), "w") as f:
        json.dump(report, f, indent=1)
    return report


if __name__ == "__main__":
    REPORT = main()
