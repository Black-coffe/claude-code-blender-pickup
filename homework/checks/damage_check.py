"""Damage states really differ from the intact mesh, and in the right way.

All three states hang on one attach empty, so their meshes share one frame and compare directly.
  dented   some point lies at least checks.dent_min from the intact surface (real displacement,
           not paint)
  broken   deforms more than dented (mean distance of its vertices from the intact surface; the
           deepest point may be gone, torn out with a hole), and is torn: it opened a hole (lower Euler
           characteristic: a hole through a closed skin adds a handle) or lost at least
           checks.torn_volume_loss of the intact volume
  no swell no damaged state gains more than checks.volume_gain_max of the intact volume, and no
           point moves further than checks.deviation_max (damage pushes in; it does not inflate
           or explode the object)
  distinct neither damaged state is the intact mesh unchanged
"""
from mathutils.bvhtree import BVHTree

from common import bm_of, euler, volume


def deviations(me, tree):
    """Distance of every vertex from the intact surface: (max, mean)."""
    ds = [(v.co - tree.find_nearest(v.co)[0]).length for v in me.vertices]
    return (max(ds), sum(ds) / len(ds)) if ds else (0.0, 0.0)


def run(objs, C):
    K = C["checks"]
    intact = objs["intact"].data
    bm = bm_of(intact)
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    vol0, chi0 = volume(intact), euler(intact)
    out = {"intact": {"volume": round(vol0, 6), "euler": chi0}}
    green = True
    for state in ("dented", "broken"):
        me = objs[state].data
        dev, mean = deviations(me, tree)
        vol, chi = volume(me), euler(me)
        r = {"max_deviation": round(dev, 4), "mean_deviation": round(mean, 5), "volume": round(vol, 6),
             "volume_change": round(vol / vol0 - 1, 4) if vol0 else None, "euler": chi,
             "same_as_intact": bool(len(me.vertices) == len(intact.vertices)
                                    and all((a.co - b.co).length < 1e-9 for a, b in zip(me.vertices, intact.vertices)))}
        ok = (K["dent_min"] <= dev <= K["deviation_max"] and vol <= vol0 * (1 + K["volume_gain_max"])
              and not r["same_as_intact"])
        if state == "broken":
            r["torn"] = chi < chi0 or (vol0 > 0 and vol <= vol0 * (1 - K["torn_volume_loss"]))
            r["more_than_dented"] = mean > out["dented"]["mean_deviation"]
            ok = ok and r["torn"] and r["more_than_dented"]
        r["green"] = bool(ok)
        out[state] = r
        green &= r["green"]
    out["green"] = bool(green)
    return out
