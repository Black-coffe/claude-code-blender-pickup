"""Send a render to the OpenAI image edit endpoint; log every call with its cost in costs.md.

Host-side only (needs OPENAI_API_KEY from the environment; the key is never printed or saved).
Usage: python tools/concept_edit.py <source.png> <prompt.txt> <out_name>
Refuses to call if spent-so-far + concept.max_call_estimate_usd would exceed concept.budget_usd.
"""
import base64
import datetime as dt
import json
import os
import re
import sys

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

CC = _contract.load()["concept"]
COSTS = os.path.join(ROOT, "costs.md")
HEADER = (
    "# API costs\n\n"
    f"Budget for step 3 (concept art): ${CC['budget_usd']:.2f}. Prices per 1M tokens for {CC['model']}: "
    f"text in ${CC['price_text_input']:.2f}, image in ${CC['price_image_input']:.2f}, "
    f"image out ${CC['price_image_output']:.2f} (https://developers.openai.com/api/docs/pricing).\n"
    "Cost = tokens from the API's `usage` field x those prices.\n\n"
    "| # | UTC time | step | model | endpoint | output | status | text in | image in | image out | cost_usd |\n"
    "|---|---|---|---|---|---|---|---|---|---|---|\n"
)


def mask(text):
    return re.sub(r"sk-[A-Za-z0-9_\-*]{4,}", "sk-***", str(text))


def ledger():
    if not os.path.exists(COSTS):
        with open(COSTS, "w", encoding="utf-8") as f:
            f.write(HEADER)
    rows = [l for l in open(COSTS, encoding="utf-8") if re.match(r"\|\s*\d+\s*\|", l)]
    spent = sum(float(r.rstrip().rstrip("|").split("|")[-1].strip().lstrip("$")) for r in rows)
    return len(rows), spent


def log(n, step, out, status, usage, cost):
    det = usage.get("input_tokens_details", {}) if usage else {}
    row = (f"| {n} | {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M:%S} | {step} | {CC['model']} | images/edits | "
           f"{out} | {status} | {det.get('text_tokens', 0)} | {det.get('image_tokens', 0)} | "
           f"{usage.get('output_tokens', 0) if usage else 0} | ${cost:.4f} |\n")
    with open(COSTS, "a", encoding="utf-8") as f:
        f.write(row)


def cost_of(usage):
    det = usage.get("input_tokens_details", {})
    return (det.get("text_tokens", 0) * CC["price_text_input"]
            + det.get("image_tokens", 0) * CC["price_image_input"]
            + usage.get("output_tokens", 0) * CC["price_image_output"]) / 1e6


def main(src, prompt_file, name):
    n, spent = ledger()
    if spent + CC["max_call_estimate_usd"] > CC["budget_usd"]:
        sys.exit(f"REFUSED: spent ${spent:.4f}; one more call could pass the ${CC['budget_usd']:.2f} budget. Ask the user.")
    prompt = open(prompt_file, encoding="utf-8").read().strip()
    with open(src, "rb") as img:
        r = requests.post(
            "https://api.openai.com/v1/images/edits",
            headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
            data={"model": CC["model"], "prompt": prompt, "size": CC["size"], "quality": CC["quality"], "n": "1"},
            files={"image": (os.path.basename(src), img, "image/png")},
            timeout=600,
        )
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    usage = body.get("usage") or {}
    cost = cost_of(usage) if r.ok else 0.0
    out_png = os.path.join(ROOT, "concept", f"{name}.png")
    if r.ok:
        with open(out_png, "wb") as f:
            f.write(base64.b64decode(body["data"][0]["b64_json"]))
        meta = {k: v for k, v in body.items() if k != "data"}
        meta.update(source=os.path.relpath(src, ROOT), prompt=prompt, cost_usd=cost,
                    revised_prompt=body["data"][0].get("revised_prompt"))
        with open(os.path.join(ROOT, "concept", f"{name}.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
    status = "ok" if r.ok else f"HTTP {r.status_code}"
    log(n + 1, "3 concept", f"concept/{name}.png" if r.ok else "-", status, usage, cost)
    print(json.dumps({"status": status, "usage": usage, "cost_usd": round(cost, 4),
                      "spent_total_usd": round(spent + cost, 4),
                      "error": mask(body.get("error", {}).get("message", "")) if not r.ok else None}, indent=2))
    if not r.ok:
        sys.exit(1)


if __name__ == "__main__":
    main(*sys.argv[1:4])
