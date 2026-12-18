"""Blind panel review, host side (contract `review`). Runs on the host, not in Blender.

  python tools/review_panel.py blind    copy render/review/*.png (re-encoded, no metadata) under
                                        random ids into review.blind_dir/<id>/<id>.png; the key
                                        (id -> subject, view) goes to review.key, not to the screen
  python tools/review_panel.py trial    one judge call (first judge, first id): measured price
  python tools/review_panel.py run      every judge on every id that has no good reply yet
  python tools/review_panel.py report   opens the key, writes review.scores and review.report
  python tools/review_panel.py <mode> rerun   the same on review.rerun (its subjects, folders, key,
                                        budget and costs.md section; same views, rubric, prompt, judges)
  python tools/review_panel.py compare rerun  round one vs the rerun, per subject, view and judge
                                        (review.rerun.compare)

Each call is a fresh headless Claude Code session, started in the render's own folder (outside
the project: no CLAUDE.md, no memory, only that one file readable):
  claude -p <prompt> --model <id> --output-format json --restricted --tools Read ...
Its price is the reply's total_cost_usd; every call is logged in costs.md. A call starts only
while spent + the cost of the calls in flight (largest seen per judge, else max_usd_per_call)
stays inside review.budget_usd.
"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
R0 = C["review"]
ROUND = sys.argv[2] if len(sys.argv) > 2 else None
R = {**R0, **R0[ROUND]} if ROUND else R0   # a round overrides subjects, folders, budget, cost section
P = lambda rel: os.path.normpath(os.path.join(ROOT, rel))  # noqa: E731
BLIND, KEY, RAW = P(R["blind_dir"]), P(R["key"]), P(R["raw_dir"])
COSTS = os.path.join(ROOT, "costs.md")
STEP = str(R["step_label"])
SECTION = "## " + R["cost_section"]
CRIT = list(R["rubric"]["criteria"])
LO, HI = R["rubric"]["scale"]


def prompt(rid):
    lines = [
        "You are an independent reviewer judging 3D vehicle assets made for a video game.",
        f"The file {rid}.png in your working directory is one viewport render of one asset, from one camera angle.",
        "Open it with the Read tool and judge only what this image shows.",
        f"Score each criterion from {LO} to {HI} ({LO} = unacceptable for a game asset, {HI} = could ship as is):",
    ]
    lines += [f"- {k}: {v}" for k, v in R["rubric"]["criteria"].items()]
    lines += [f"- weakest: {R['rubric']['weakest']}",
              "Reply with only this JSON object, nothing before or after it:",
              json.dumps({"id": rid, "scores": {k: 0 for k in CRIT}, "weakest": "..."})]
    return "\n".join(lines)


def blind():
    from PIL import Image
    rnd = random.Random(C["meta"]["seed"] + R["seed_offset"])
    items = [(s, v) for s in R["subjects"] for v in R["views"]]
    rnd.shuffle(items)
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    ids = set()
    while len(ids) < len(items):
        ids.add("".join(rnd.choice(alphabet) for _ in range(R["id_length"])))
    ids = sorted(ids, key=lambda _: rnd.random())
    if os.path.isdir(BLIND):
        shutil.rmtree(BLIND)
    key = {}
    for rid, (s, v) in zip(ids, items):
        src = os.path.join(P(R["render_dir"]), f"{s}_{v}.png")
        os.makedirs(os.path.join(BLIND, rid))
        Image.open(src).convert("RGB").save(os.path.join(BLIND, rid, f"{rid}.png"))  # pixels only
        key[rid] = {"subject": s, "view": v}
    os.makedirs(os.path.dirname(KEY), exist_ok=True)
    with open(KEY, "w", encoding="utf-8") as f:
        json.dump({"order": ids, "key": key}, f, indent=1)
    return {"renders": len(ids), "blind_dir": R["blind_dir"]}


def judge_env():
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith("CLAUDE") and k != "CLAUDE_CONFIG_DIR") and k != "OPENAI_API_KEY"}
    return env


def raw_path(judge, rid):
    return os.path.join(RAW, f"{judge}_{rid}.json")


def parse(reply):
    """The judge's JSON object from the CLI reply's `result` text, checked against the rubric."""
    text = reply.get("result") or ""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in the reply")
    obj = json.loads(m.group(0))
    sc = obj["scores"]
    for k in CRIT:
        if not (isinstance(sc.get(k), (int, float)) and LO <= sc[k] <= HI):
            raise ValueError(f"bad score {k}={sc.get(k)!r}")
    if not isinstance(obj.get("weakest"), str) or not obj["weakest"].strip():
        raise ValueError("no weakest point")
    return {"scores": {k: sc[k] for k in CRIT}, "weakest": obj["weakest"].strip()}


LOCK = threading.Lock()


def log_cost(judge, rid, status, reply, cost):
    model = R["judges"][judge]
    u = (reply or {}).get("usage") or {}
    tin = sum(u.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    tout = u.get("output_tokens", 0) or 0
    with LOCK:
        text = open(COSTS, encoding="utf-8").read()
        if SECTION not in text:
            text = text.rstrip("\n") + (
                f"\n\n{SECTION}\n\n"
                f"Budget for step {STEP.split()[0]}: ${R['budget_usd']:.2f}. Judges run headless (`claude -p --output-format json`); "
                "cost = the reply's `total_cost_usd`. Tokens: input incl. cache, output.\n\n"
                "| # | UTC time | step | model | endpoint | output | status | input tokens | output tokens | cost_usd |\n"
                "|---|---|---|---|---|---|---|---|---|---|\n")
        head, body, tail = split_section(text)
        n = sum(1 for line in body.splitlines() if re.match(r"\| \d+ \|", line)) + 1
        t = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        body = body.rstrip("\n") + (f"\n| {n} | {t} | {STEP} | {model} | claude -p | "
                                    f"{os.path.relpath(raw_path(judge, rid), ROOT).replace(os.sep, '/')} | {status} | "
                                    f"{tin} | {tout} | ${cost:.4f} |\n")
        text = head + body + ("\n" + tail if tail else "")
        with open(COSTS, "w", encoding="utf-8") as f:
            f.write(text)


def split_section(text):
    """(before, this round's section up to the next '## ' heading, the rest)."""
    i = text.index(SECTION)
    j = text.find("\n## ", i + len(SECTION))
    return (text[:i], text[i:], "") if j < 0 else (text[:i], text[i:j + 1], text[j + 1:])


def spent():
    text = open(COSTS, encoding="utf-8").read()
    if SECTION not in text:
        return 0.0
    body = split_section(text)[1]
    return sum(float(m) for m in re.findall(r"\| \$([0-9.]+) \|\s*$", body, re.M))


def call(judge, rid):
    # the prompt goes in on stdin: as an argument, cmd.exe (claude.cmd) cuts it at its first newline
    cmd = [shutil.which("claude"), "-p", "--model", R["judges"][judge],
           "--output-format", "json", "--restricted", "--strict-mcp-config",
           "--tools", "Read", "--allowedTools", "Read", "--no-session-persistence",
           "--max-budget-usd", str(R["max_usd_per_call"])]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, input=prompt(rid), cwd=os.path.join(BLIND, rid), env=judge_env(), capture_output=True,
                           text=True, encoding="utf-8", timeout=R["timeout_s"])
        out = p.stdout
    except subprocess.TimeoutExpired as e:
        out = e.stdout or ""
    reply = None
    try:
        reply = json.loads(out[out.index("{"):]) if "{" in out else None
    except ValueError:
        reply = None
    cost = float((reply or {}).get("total_cost_usd") or 0.0)
    rec = {"judge": judge, "model": R["judges"][judge], "id": rid, "seconds": round(time.time() - t0, 1),
           "cost_usd": cost, "reply": reply, "stdout_tail": None if reply else out[-2000:]}
    try:
        if not reply or reply.get("is_error"):
            raise ValueError(f"CLI error: {(reply or {}).get('subtype') or 'no JSON reply'}")
        rec["parsed"] = parse(reply)
        status = "ok"
    except (ValueError, KeyError, TypeError) as e:
        rec["error"] = str(e)
        status = f"error: {e}"[:60].replace("|", "/")
    os.makedirs(RAW, exist_ok=True)
    with open(raw_path(judge, rid), "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1)
    log_cost(judge, rid, status, reply, cost)
    return rec


def done(judge, rid):
    p = raw_path(judge, rid)
    if not os.path.exists(p):
        return False
    return "parsed" in json.load(open(p, encoding="utf-8"))


def run(limit=None):
    order = json.load(open(KEY, encoding="utf-8"))["order"]
    jobs = [(j, rid) for rid in order for j in R["judges"] if not done(j, rid)]
    jobs = jobs[:limit] if limit else jobs
    seen = {}       # judge -> largest cost so far
    flight = {}     # (judge, rid) -> reserved cost
    cond = threading.Condition()
    results, stopped = [], []

    def reserve(judge):
        return seen.get(judge, R["max_usd_per_call"])

    def worker(job):
        judge, rid = job
        with cond:
            while True:
                if stopped:
                    return None
                if spent() + sum(flight.values()) + reserve(judge) <= R["budget_usd"]:
                    flight[job] = reserve(judge)
                    break
                if not flight:   # nothing running would free budget: stop here
                    stopped.append(job)
                    return None
                cond.wait()
        rec = call(judge, rid)
        with cond:
            del flight[job]
            seen[judge] = max(seen.get(judge, 0.0), rec["cost_usd"])
            results.append(rec)
            print(f"{len(results):3d}/{len(jobs)} {judge:6s} {rid} ${rec['cost_usd']:.4f} "
                  f"{'ok' if 'parsed' in rec else rec.get('error')}  spent ${spent():.2f}", flush=True)
            cond.notify_all()
        return rec

    with ThreadPoolExecutor(R["workers"] if not limit or limit > 1 else 1) as ex:
        list(ex.map(worker, jobs))
    return {"calls": len(results), "ok": sum("parsed" in r for r in results),
            "spent_usd": round(spent(), 4), "stopped_at_budget": bool(stopped),
            "left": len(jobs) - len(results)}


def report():
    K = json.load(open(KEY, encoding="utf-8"))
    key, order = K["key"], K["order"]
    judges = list(R["judges"])
    rows, missing = [], []
    for rid in order:
        row = {"id": rid, **key[rid], "judges": {}}
        for j in judges:
            p = raw_path(j, rid)
            rec = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
            if rec and "parsed" in rec:
                row["judges"][j] = {**rec["parsed"], "cost_usd": rec["cost_usd"]}
            else:
                missing.append(f"{j}/{rid}")
        rows.append(row)
    mean = lambda xs: sum(xs) / len(xs) if xs else float("nan")  # noqa: E731
    subj = {}
    for s in R["subjects"]:
        subj[s] = {}
        for j in judges:
            got = [r["judges"][j]["scores"] for r in rows if r["subject"] == s and j in r["judges"]]
            subj[s][j] = {k: round(mean([g[k] for g in got]), 2) for k in CRIT}
            subj[s][j]["overall"] = round(mean([mean(list(g.values())) for g in got]), 2)
    os.makedirs(os.path.dirname(P(R["scores"])), exist_ok=True)
    json.dump({"rows": rows, "per_subject": subj, "missing": missing}, open(P(R["scores"]), "w", encoding="utf-8"), indent=1)

    ab = {"up_close": "close", "silhouette": "silh", "materials": "mat", "damage": "dmg", "game_ready": "game"}
    L = [f"# {R['cost_section']}", "",
         f"Judges: " + ", ".join(f"{j} = `{m}`" for j, m in R["judges"].items()) +
         f". {len(order)} renders, one fresh `claude -p` call per judge per render. Spent ${spent():.2f} of ${R['budget_usd']:.2f}.",
         f"Reference (known-good): {R['reference']['source']}. {R['reference']['licence']}", "",
         "## Raw scores (render order as the judges got them)", "",
         "Scores per judge: " + " / ".join(f"{ab[k]}" for k in CRIT) + " (1-10), then the judge's mean.", "",
         "| id | subject | view | " + " | ".join(judges) + " |", "|---|---|---|" + "---|" * len(judges)]
    for r in rows:
        cells = []
        for j in judges:
            g = r["judges"].get(j)
            cells.append("missing" if g is None else
                         " ".join(str(g["scores"][k]) for k in CRIT) + f" = {mean(list(g['scores'].values())):.1f}")
        L.append(f"| {r['id']} | {r['subject']} | {r['view']} | " + " | ".join(cells) + " |")
    L += ["", "## Mean per subject (all views)", "",
          "| subject | judge | " + " | ".join(CRIT) + " | overall |", "|---|---|" + "---|" * (len(CRIT) + 1)]
    for s in R["subjects"]:
        for j in judges:
            d = subj[s][j]
            L.append(f"| {s} | {j} | " + " | ".join(f"{d[k]:.2f}" for k in CRIT) + f" | {d['overall']:.2f} |")
    L += ["", "## Weakest point, per render and judge", "", "| id | subject | view | judge | weakest |", "|---|---|---|---|---|"]
    for r in rows:
        for j in judges:
            if j in r["judges"]:
                L.append(f"| {r['id']} | {r['subject']} | {r['view']} | {j} | {r['judges'][j]['weakest'].replace('|', '/')} |")
    if missing:
        L += ["", "Missing replies: " + ", ".join(missing)]
    open(P(R["report"]), "w", encoding="utf-8").write("\n".join(L) + "\n")
    return {"report": R["report"], "scores": R["scores"], "missing": len(missing), "per_subject": subj}


def compare():
    """Round one (review.scores) vs this round (its scores), our subjects only: each judge's mean
    of the rubric per subject and view, before -> after, and per subject over all views."""
    before = json.load(open(P(R0["scores"]), encoding="utf-8"))
    after = json.load(open(P(R["scores"]), encoding="utf-8"))
    judges = list(R["judges"])
    mean = lambda xs: sum(xs) / len(xs) if xs else float("nan")  # noqa: E731

    def table(doc):
        t = {}
        for r in doc["rows"]:
            for j, g in r["judges"].items():
                t[(r["subject"], r["view"], j)] = mean(list(g["scores"].values()))
        return t

    tb, ta = table(before), table(after)
    out = {"per_view": [], "per_subject": {}}
    L = [f"# Panel before / after ({R['cost_section']})", "",
         "Each cell: the judge's mean of the five rubric scores (1-10), before -> after (change). "
         f"Before: {R0['report']}. After: {R['report']}. Same views, rubric, prompt and judges; "
         "fresh blind ids.", "",
         "| subject | view | " + " | ".join(judges) + " |", "|---|---|" + "---|" * len(judges)]
    for s in R["subjects"]:
        for v in R["views"]:
            cells, row = [], {"subject": s, "view": v}
            for j in judges:
                b, a = tb.get((s, v, j)), ta.get((s, v, j))
                row[j] = [b, a]
                cells.append("missing" if b is None or a is None else f"{b:.1f} -> {a:.1f} ({a - b:+.1f})")
            out["per_view"].append(row)
            L.append(f"| {s} | {v} | " + " | ".join(cells) + " |")
    L += ["", "## Per subject, all views", "", "| subject | judge | before | after | change |", "|---|---|---|---|---|"]
    for s in R["subjects"]:
        for j in judges:
            b = before["per_subject"][s][j]["overall"]
            a = after["per_subject"][s][j]["overall"]
            out["per_subject"][f"{s}/{j}"] = [b, a]
            L.append(f"| {s} | {j} | {b:.2f} | {a:.2f} | {a - b:+.2f} |")
    L += ["", "## Per criterion, our three states together", "", "| judge | criterion | before | after | change |",
          "|---|---|---|---|---|"]
    for j in judges:
        for k in CRIT:
            b = mean([before["per_subject"][s][j][k] for s in R["subjects"]])
            a = mean([after["per_subject"][s][j][k] for s in R["subjects"]])
            L.append(f"| {j} | {k} | {b:.2f} | {a:.2f} | {a - b:+.2f} |")
    # a hand-written section from NOTES on (what the panel still calls weak, the next pass) is kept
    NOTES = "## Still weak"
    old = open(P(R["compare"]), encoding="utf-8").read() if os.path.exists(P(R["compare"])) else ""
    keep = old[old.index(NOTES):] if NOTES in old else ""
    open(P(R["compare"]), "w", encoding="utf-8").write("\n".join(L) + "\n" + ("\n" + keep if keep else ""))
    out["compare"] = R["compare"]
    return out


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "report"
    if mode == "blind":
        out = blind()
    elif mode == "trial":
        out = run(limit=1)
    elif mode == "run":
        out = run()
    elif mode == "report":
        out = report()
    elif mode == "compare":
        out = compare()
        print(json.dumps(out["per_subject"], indent=1))
        raise SystemExit(0)
    else:
        raise SystemExit(f"unknown mode {mode}")
    print(json.dumps(out, indent=1) if mode != "report" else json.dumps({k: out[k] for k in ("report", "missing")}))
