"""Start the texture bakes in background Blender processes and return at once (live session).

MODE = "start"   saves the live scene to out/bake/scene.blend, plans one job per (set, UDIM tile)
                 and starts textures.processes workers (tools/bake_job.py), longest jobs first,
                 each job to the least-loaded worker. The live window stays free meanwhile.
                 JOBS = [["body:0", ...]] rebakes only those (set:tile index) jobs.
MODE = "status"  job states from out/bake/jobs/*.json and whether the workers still run.
MODE = "preview" one worker renders out/bake/preview_<STATE>.png (procedural look, Cycles).
Sets REPORT. Blender writes only below out/; copy out/bake/textures to textures/ from the host.
"""
import glob
import json
import os
import subprocess
import sys
import time

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import importlib  # noqa: E402

import texsets as X  # noqa: E402

importlib.reload(X)
T = X.T
BAKE = os.path.join(ROOT, T["bake_dir"])
JOB = os.path.join(ROOT, "tools", "bake_job.py")
MODE = globals().get("MODE", "start")
STATE = globals().get("STATE", "intact")
NS = bpy.app.driver_namespace  # keeps the worker handles between MCP calls


def plan():
    jobs = []
    for s in T["set_names"]:
        lay = X.atlas(s)
        cost = [0] * lay["tiles"]
        for ti, _, _, size in lay["slots"].values():
            cost[ti] += size * size
        jobs += [(c, f"{s}:{ti}") for ti, c in enumerate(cost)]
    jobs.sort(key=lambda j: (-j[0], j[1]))
    workers = [[0, []] for _ in range(T["processes"])]
    for c, j in jobs:
        w = min(workers, key=lambda w: w[0])
        w[0] += c
        w[1].append(j)
    return [w[1] for w in workers if w[1]]


def launch(args, tag):
    os.makedirs(os.path.join(BAKE, "logs"), exist_ok=True)
    logf = open(os.path.join(BAKE, "logs", f"{tag}.log"), "w")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    p = subprocess.Popen([bpy.app.binary_path, "-b", "--factory-startup", "--python", JOB, "--"] + args,
                         stdout=logf, stderr=subprocess.STDOUT, creationflags=flags)
    NS.setdefault("tx_workers", {})[tag] = p
    return p.pid


def save_scene():
    os.makedirs(BAKE, exist_ok=True)
    bpy.context.view_layer.material_override = None  # never bake the UV checker
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BAKE, "scene.blend"), copy=True, compress=False)


def start():
    running = [t for t, p in NS.get("tx_workers", {}).items() if p.poll() is None]
    if running:
        return {"error": "workers still running", "running": running}
    # JOBS: explicit worker lists (partial rebake of the tiles whose meshes changed, timing tests);
    # only those tiles' job records are cleared, the other tiles keep theirs
    workers = globals().get("JOBS") or plan()
    redo = {j for w in workers for j in w}
    for f in glob.glob(os.path.join(BAKE, "jobs", "*.json")):
        s, u = os.path.basename(f)[:-5].rsplit(".", 1)
        if f"{s}:{int(u) - 1001}" in redo:  # texsets.udim(i) = 1001 + i
            os.remove(f)
    save_scene()
    pids = {f"worker_{i}": launch(["--jobs", ",".join(w)], f"worker_{i}") for i, w in enumerate(workers)}
    NS["tx_started"] = time.time()
    with open(os.path.join(BAKE, "plan.json"), "w") as f:
        json.dump({"workers": workers, "started": NS["tx_started"]}, f, indent=1)
    return {"workers": workers, "pids": pids}


def status():
    jobs = {}
    for f in sorted(glob.glob(os.path.join(BAKE, "jobs", "*.json"))):
        with open(f) as fh:
            d = json.load(fh)
        jobs[os.path.basename(f)[:-5]] = {k: d.get(k) for k in ("state", "seconds", "device", "error")}
    procs = {t: (p.poll() is None) for t, p in NS.get("tx_workers", {}).items()}
    states = [j["state"] for j in jobs.values()]
    total = sum(len(w) for w in json.load(open(os.path.join(BAKE, "plan.json")))["workers"]) \
        if os.path.exists(os.path.join(BAKE, "plan.json")) else None
    return {"running_workers": [t for t, r in procs.items() if r], "jobs_total": total,
            "done": states.count("done"), "failed": states.count("failed"), "running": states.count("running"),
            "elapsed_s": round(time.time() - NS.get("tx_started", time.time()), 1), "jobs": jobs}


if MODE == "start":
    REPORT = start()
elif MODE == "dilate":  # one worker dilates every tile already baked (no rebake)
    NS["tx_started"] = time.time()
    tiles = [f"{s}:{t}" for s in T["set_names"] for t in range(X.atlas(s)["tiles"])]
    REPORT = {"pid": launch(["--dilate", ",".join(tiles)], "dilate"), "tiles": tiles}
elif MODE == "preview":  # STATE: one state or a list (one process each)
    save_scene()
    NS["tx_started"] = time.time()
    REPORT = {st: launch(["--preview", st], f"preview_{st}") for st in ([STATE] if isinstance(STATE, str) else STATE)}
else:
    REPORT = status()
