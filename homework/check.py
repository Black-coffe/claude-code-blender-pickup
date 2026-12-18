"""Homework check: one command, every check, on one object.

    blender --factory-startup --background --python check.py -- objects/<name>.py

<name> is the script's file name; contract.yaml must have objects.<name>. Runs on the CPU only
(no Cycles, no EEVEE, no GPU): Bullet physics and Python geometry checks.

  1 rules      the script's source: contract section, no typed-in numbers or vertex lists, seeded random
  2 build      runs the script in an empty scene, then again: replaces itself, same result, one object,
               the attach empty and the three states
  3 mesh       closed, all-quad, clean solids inside the triangle budgets
  4 uv         unwrapped at the texel density: no overlaps, flips, stretch, unseamed hard edges
  5 damage     dented is really dented, broken really torn, nothing grows outward
  6 fracture   our own Voronoi fracture: closed shards that keep the volume, deterministic
  7 physics    the shards on breakable joints: hold under gravity, break where hit, rest on the floor

Writes report/<name>.json and report/<name>.md next to this file (or --out DIR) and exits with 0
when everything is green, 1 otherwise. --save also writes report/<name>.blend (the built object).
"""
import json
import os
import platform
import sys
import time
import traceback

import bpy

KIT = os.path.dirname(os.path.abspath(__file__))
for sub in ("lib", "checks"):
    p = os.path.join(KIT, sub)
    if p not in sys.path:
        sys.path.insert(0, p)

import _contract  # noqa: E402
import build_check  # noqa: E402
import damage_check  # noqa: E402
import fracture_test  # noqa: E402
import mesh_check  # noqa: E402
import physics_test  # noqa: E402
import rules_check  # noqa: E402
import uv_check  # noqa: E402

ORDER = ("rules", "build", "mesh", "uv", "damage", "fracture", "physics")


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    script, out, save = None, os.path.join(KIT, "report"), False
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            out = argv[i + 1]
            i += 1
        elif argv[i] == "--save":
            save = True
        elif script is None:
            script = argv[i]
        i += 1
    if script is None:
        raise SystemExit("usage: blender --factory-startup --background --python check.py -- objects/<name>.py")
    return os.path.abspath(script), os.path.abspath(out), save


def line(key, r):
    """One summary line per check."""
    if r is None:
        return "not run (an earlier check failed)"
    if "error" in r:
        return "ERROR " + r["error"].strip().splitlines()[-1]
    if key == "rules":
        bad = r["literals"] + r["vertex_lists"] + r["global_random"]
        return f"{r['contract_section']}; {len(bad)} problems" + (f": {bad[:3]}" if bad else "")
    if key == "build":
        s = r["structure"]
        return (f"empty scene {r['empty_scene']}, rerun replaces {r['rerun_replaces']}, deterministic "
                f"{r['deterministic']}, one object {r['only_its_own']}, structure "
                f"{'ok' if s['green'] else s.get('problems')}")
    if key == "mesh":
        return ", ".join(f"{s} {m['tris']}/{m['tri_budget']} tris" + ("" if m["green"] else " FAIL")
                         for s, m in r["states"].items())
    if key == "uv":
        return ", ".join(f"{s} {m.get('texture_px')} px, {m.get('islands')} islands, stretch p99 "
                         f"{m.get('stretch_p99')}" + ("" if m.get("green") else " FAIL")
                         for s, m in r["states"].items())
    if key == "damage":
        dn, br = r["dented"], r["broken"]
        return (f"dented {dn['max_deviation']} m deep (mean {dn['mean_deviation']}); broken {br['max_deviation']} m "
                f"(mean {br['mean_deviation']}), torn {br.get('torn')}, volume {br['volume_change']:+.1%}")
    if key == "fracture":
        return (f"{r['shards']} shards, open edges {r['open_edges']}, volume error {r['volume_error']:.2%}, "
                f"deterministic {r['deterministic']}")
    if key == "physics":
        return (f"holds {r['holds']} ({r['hold_max_move']} m), came off {r['came_off']}/{r['shards']}, "
                f"lowest z {r['lowest_z']}, travel {r['max_travel']} m, end speed {r['end_speed_max']} m/s")
    return ""


def main():
    if not bpy.app.background:
        # the check empties the scene: never inside a Blender window with someone's work in it
        raise SystemExit("check.py runs in background Blender only (it empties the scene): "
                         "blender --factory-startup --background --python check.py -- objects/<name>.py")
    script, out_dir, save = parse_args()
    name = os.path.splitext(os.path.basename(script))[0]
    t0 = time.time()
    C = _contract.load()
    res = {}

    def step(key, fn):
        t = time.time()
        try:
            r = fn()
        except Exception:
            r = {"green": False, "error": traceback.format_exc()}
        r["seconds"] = round(time.time() - t, 2)
        res[key] = r
        return r

    step("rules", lambda: rules_check.run(script, name, C))
    if name in C.get("objects", {}):
        CO = _contract.for_object(C, name)
        states = CO["damage"]["states"]
        build = step("build", lambda: build_check.run(script, name, states))
        coll = bpy.data.collections.get(name)
        objs = {s: coll.objects.get(name if s == "intact" else f"{name}_{s}") for s in states} if coll else {}
        if objs and all(objs.values()):
            step("mesh", lambda: mesh_check.run(objs, CO))
            step("uv", lambda: uv_check.run(objs, CO))
            step("damage", lambda: damage_check.run(objs, CO))
            holder = {}

            def frac():
                r, data = fracture_test.run(objs["intact"], name, CO)
                holder["data"] = data
                return r
            step("fracture", frac)
            if "data" in holder and holder["data"]["shards"]:
                emp = objs["intact"].parent
                mounts_on = CO["object"].get("mounts_on", emp.get("mounts_on") if emp else None)

                def phys():
                    try:
                        return physics_test.run(name, CO, holder["data"], emp, mounts_on, coll)
                    finally:
                        physics_test.cleanup(coll)
                step("physics", phys)
                for _, bm in holder["data"]["shards"]:
                    bm.free()
        if save:
            os.makedirs(out_dir, exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, f"{name}.blend"), copy=True)

    green = all(res.get(k, {}).get("green") for k in ORDER)
    report = {"object": name, "script": script, "green": green, "blender": bpy.app.version_string,
              "factory_startup": bpy.app.factory_startup, "background": bpy.app.background,
              "python": platform.python_version(), "seconds": round(time.time() - t0, 1),
              "checks": {k: res.get(k) for k in ORDER}}
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, f"{name}.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)
    rows = [f"homework check: {name}  (Blender {bpy.app.version_string}, factory startup "
            f"{bpy.app.factory_startup}, background {bpy.app.background}, CPU only)", ""]
    for k in ORDER:
        r = res.get(k)
        mark = "GREEN" if r and r.get("green") else ("RED  " if r else "--   ")
        rows.append(f"  {k:<9} {mark}  {line(k, r)}")
    rows += ["", f"{'ALL GREEN' if green else 'NOT GREEN'}  ({report['seconds']} s)"]
    text = "\n".join(rows)
    with open(os.path.join(out_dir, f"{name}.md"), "w", encoding="utf-8") as f:
        f.write("```\n" + text + "\n```\n")
    print("\n" + text + "\n", flush=True)
    for k in ORDER:
        if res.get(k) and "error" in res[k]:
            print(f"--- {k} error ---\n{res[k]['error']}", flush=True)
    return green


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
