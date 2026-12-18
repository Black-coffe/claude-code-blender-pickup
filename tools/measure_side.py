"""Measure side-view proportions of a concept image against the blockout side render.

Usage: python tools/measure_side.py <concept.png> [<blockout_side.png> <blockout_side.json>]
Prints a JSON table and writes <concept>_measured.png with the measurements drawn on it.

What is measured (pixels; both images share the 1536x1024 canvas and the side framing):
  wheel_diameter  mean diameter of the two road wheels (Hough circles on the concept;
                  exact projection from render/blockout_side.json on the blockout)
  wheelbase       distance between the wheel centres
  overall_length  horizontal extent of the vehicle silhouette (bull bar included)
  cab_height      ground (wheel bottoms) to roof, roof rack excluded: the top of the
                  silhouette run that contains the body, median over the roof span
  rack_top        ground to the highest silhouette pixel (information only)
Ratios are scale-free, so they hold even if the model reframed the picture.
"""
import json
import os
import sys

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

CC = _contract.load()["concept"]


def silhouette(gray):
    mask = (gray < CC["silhouette_threshold"]).astype(np.uint8)
    k = np.ones((CC["close_kernel"], CC["close_kernel"]), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask)
    biggest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return (lab == biggest).astype(np.uint8), stats[biggest]


def windows(sil, diameter):
    """Enclosed see-through holes at least window-tall: returns (filled mask, list of hole bboxes)."""
    n, lab, stats, _ = cv2.connectedComponentsWithStats((1 - sil).astype(np.uint8), connectivity=4)
    h, w = sil.shape
    out, boxes = sil.copy(), []
    for i in range(1, n):
        x, y, bw, bh = stats[i, :4]
        touches_border = x == 0 or y == 0 or x + bw == w or y + bh == h
        if not touches_border and bh >= CC["window_min_height"] * diameter:
            out[lab == i] = 1
            boxes.append((int(x), int(y), int(bw), int(bh)))
    return out, boxes


def roof_and_extents(gray, wheels, ground_y, diameter):
    """Roof line, with any roof rack excluded.

    No windows (blockout): roof = top of the silhouette run that contains the body.
    Windows (concept): a rack may sit directly on the roof with no gap, so the roof is the
    strongest dark-to-light edge (dark rack above, lit roof panel below) in a band above the
    window tops. Either way the median over the roof span is taken.
    """
    sil, st = silhouette(gray)
    sil, holes = windows(sil, diameter)
    x0, y0, w, h = st[cv2.CC_STAT_LEFT], st[cv2.CC_STAT_TOP], st[cv2.CC_STAT_WIDTH], st[cv2.CC_STAT_HEIGHT]
    (xa, _), (xb, _) = sorted(c[:2] for c in wheels)
    body_row = int(round(ground_y - CC["body_row_factor"] * diameter))  # a row inside the doors
    lo, hi = CC["roof_span"]
    cols = range(int(xa + lo * (xb - xa)), int(xa + hi * (xb - xa)))
    # side windows: holes that overlap the roof span and sit above the body row
    wins = [b for b in holes if b[0] < cols[-1] and b[0] + b[2] > cols[0] and b[1] + b[3] <= body_row]
    tops, method = [], "silhouette"
    if wins:
        method = "edge above windows"
        win_top = min(b[1] for b in wins)
        band0 = max(0, int(win_top - CC["roof_search_factor"] * diameter))
        band1 = int(win_top - CC["roof_band_margin"] * diameter)  # skip the window's own top edge
        k = CC["roof_edge_step"]
        sm = cv2.GaussianBlur(gray, (0, 0), CC["roof_edge_blur"]).astype(float)
        for x in cols:
            seg = sm[band0 - k:band1 + k, x]
            dy = seg[2 * k:] - seg[:-2 * k]  # brighter below = positive
            tops.append(band0 + int(np.argmax(dy)))
    else:
        for x in cols:
            col = sil[:, x]
            if not col[body_row]:
                continue
            y = body_row
            while y > 0 and col[y - 1]:  # walk up the run that contains the body
                y -= 1
            tops.append(y)
    roof_y = float(np.median(tops))
    return {"x_front": int(x0), "x_rear": int(x0 + w - 1), "top_y": int(y0), "roof_y": roof_y,
            "roof_method": method, "windows": wins}


def kasa_fit(pts):
    x, y = pts[:, 0], pts[:, 1]
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]
    (cx, cy, c), *_ = np.linalg.lstsq(A, x * x + y * y, rcond=None)
    return cx, cy, float(np.sqrt(c + cx * cx + cy * cy))


def fit_tyre(sil, centre, r_expect):
    """Circle fit to the tyre outline where the tyre stands alone against the background.

    In a window around the expected wheel, every row whose silhouette is one run that does
    not touch the window edge contributes its two end points (body, bumper and sliders
    touch the edge or split the run, so those rows drop out). Outliers are trimmed.
    """
    h, w = sil.shape
    half = int(CC["tyre_roi_factor"] * r_expect)
    x0, x1 = max(0, int(centre[0]) - half), min(w, int(centre[0]) + half)
    y0, y1 = max(0, int(centre[1]) - half), min(h, int(centre[1]) + half)
    pts = []
    for y in range(y0, y1):
        row = sil[y, x0:x1].astype(np.int8)
        edges = np.flatnonzero(np.diff(np.r_[0, row, 0]))
        if len(edges) == 2 and edges[0] > 0 and edges[1] < x1 - x0:
            pts += [(x0 + edges[0], y), (x0 + edges[1] - 1, y)]
    pts = np.array(pts, float)
    if len(pts) < CC["fit_min_points"]:
        raise RuntimeError(f"tyre near {centre}: only {len(pts)} outline points")
    for _ in range(CC["fit_iterations"]):
        cx, cy, r = kasa_fit(pts)
        res = np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r)
        pts = pts[res <= CC["fit_outlier_px"]]
    cx, cy, r = kasa_fit(pts)
    return (cx, cy, r), len(pts)


def find_wheels(gray, guesses, r_expect):
    sil, _ = silhouette(gray)
    found = [fit_tyre(sil, g, r_expect) for g in guesses]
    return [f[0] for f in found], [f[1] for f in found]


def metrics(wheels, ext, ground_y):
    d = float(np.mean([2 * c[2] for c in wheels]))
    wb = float(abs(wheels[1][0] - wheels[0][0]))
    length = float(ext["x_rear"] - ext["x_front"] + 1)
    cab = float(ground_y - ext["roof_y"])
    return {
        "wheel_diameter_px": d, "wheelbase_px": wb, "overall_length_px": length,
        "cab_height_px": cab, "rack_top_px": float(ground_y - ext["top_y"]),
        "wheel_diameter / wheelbase": d / wb,
        "wheelbase / overall_length": wb / length,
        "cab_height / overall_length": cab / length,
    }


def main(concept, blk_png=None, blk_json=None):
    blk_png = blk_png or os.path.join(ROOT, "render", "blockout_side.png")
    blk_json = blk_json or os.path.join(ROOT, "render", "blockout_side.json")
    truth = json.load(open(blk_json))

    # blockout: wheels from exact projection, roof/length measured with the same code as the concept
    r_b = (truth["wheel_front_bottom_px"][1] - truth["wheel_front_top_px"][1]) / 2
    wb_wheels = [(*truth["wheel_front_centre_px"], r_b), (*truth["wheel_rear_centre_px"], r_b)]
    ground_b = truth["wheel_front_bottom_px"][1]
    g_b = cv2.imread(blk_png, cv2.IMREAD_GRAYSCALE)
    ext_b = roof_and_extents(g_b, wb_wheels, ground_b, 2 * r_b)
    m_b = metrics(wb_wheels, ext_b, ground_b)
    method_check = {  # pixel measurement on the blockout vs exact projection
        "overall_length_px": [m_b["overall_length_px"], truth["silhouette_rear_px"][0] - truth["silhouette_front_px"][0]],
        "cab_height_px": [m_b["cab_height_px"], truth["silhouette_bottom_px"][1] - truth["silhouette_top_px"][1]],
    }

    guesses = [truth["wheel_front_centre_px"], truth["wheel_rear_centre_px"]]
    fitted_b, _ = find_wheels(g_b, guesses, r_b)
    method_check["wheel_diameter_px"] = [float(np.mean([2 * c[2] for c in fitted_b])), 2 * r_b]
    method_check["wheelbase_px"] = [float(abs(fitted_b[1][0] - fitted_b[0][0])), guesses[1][0] - guesses[0][0]]

    img = cv2.imread(concept)
    g_c = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    wheels, n_pts = find_wheels(g_c, guesses, r_b)
    ground_c = float(np.mean([c[1] + c[2] for c in wheels]))
    ext_c = roof_and_extents(g_c, wheels, ground_c, float(np.mean([2 * c[2] for c in wheels])))
    m_c = metrics(wheels, ext_c, ground_c)

    rows = {}
    for k in m_b:
        drift = (m_c[k] - m_b[k]) / m_b[k] * 100
        rows[k] = {"blockout": round(m_b[k], 4), "concept": round(m_c[k], 4), "drift_pct": round(drift, 2),
                   "over_limit": k != "rack_top_px" and abs(drift) > CC["drift_limit_pct"]}

    # overlay for visual verification
    ov = img.copy()
    for (x, y, r) in wheels:
        cv2.circle(ov, (int(x), int(y)), int(r), (0, 0, 255), 3)
        cv2.circle(ov, (int(x), int(y)), 4, (0, 0, 255), -1)
    for (x, y, r) in wb_wheels:
        cv2.circle(ov, (int(x), int(y)), int(r), (255, 160, 0), 2)
    W = ov.shape[1]
    cv2.line(ov, (0, int(ground_c)), (W, int(ground_c)), (0, 160, 0), 2)
    cv2.line(ov, (0, int(ext_c["roof_y"])), (W, int(ext_c["roof_y"])), (0, 160, 0), 2)
    cv2.line(ov, (0, int(ext_c["top_y"])), (W, int(ext_c["top_y"])), (0, 200, 200), 1)
    for (x, y, bw, bh) in ext_c["windows"]:
        cv2.rectangle(ov, (x, y), (x + bw, y + bh), (200, 0, 200), 1)
    for x in (ext_c["x_front"], ext_c["x_rear"]):
        cv2.line(ov, (x, 0), (x, ov.shape[0]), (0, 160, 0), 2)
    cv2.putText(ov, "red: concept wheels  blue: blockout wheels  green: ground/roof/length  yellow: rack top",
                (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (40, 40, 40), 2)
    out = os.path.splitext(concept)[0] + "_measured.png"
    cv2.imwrite(out, ov)

    print(json.dumps({"concept": os.path.relpath(concept, ROOT), "overlay": os.path.relpath(out, ROOT),
                      "wheels_px_[x,y,r]": [[round(float(v), 1) for v in c] for c in wheels],
                      "wheel_fit_points": n_pts,
                      "roof_method": ext_c["roof_method"], "roof_y_px": ext_c["roof_y"],
                      "method_check_blockout_[measured,exact]": method_check,
                      "table": rows,
                      "any_over_limit": any(r["over_limit"] for r in rows.values())}, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:4])
