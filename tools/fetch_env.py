"""Host script: download the clip's CC0 environment (contract clip.env) into clip.env.dir.

    python tools/fetch_env.py

Every file is checked against the md5 the Poly Haven API lists (stored in the contract); files already
on disk with the right md5 are kept. Poly Haven assets are CC0 (https://polyhaven.com/license).
The files are not tracked (.gitignore): this script fetches them again.
"""
import hashlib
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

E = _contract.load()["clip"]["env"]


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def files():
    yield E["hdri"]["file"], E["hdri"]["url"], E["hdri"]["md5"]
    for m in E["ground"]["maps"].values():
        yield m["file"], m["url"], m["md5"]


def main():
    d = os.path.join(ROOT, *E["dir"].split("/"))
    os.makedirs(d, exist_ok=True)
    for name, url, want in files():
        p = os.path.join(d, name)
        if os.path.exists(p) and md5(p) == want:
            print(f"ok    {name}")
            continue
        req = urllib.request.Request(url, headers={"User-Agent": "pickup-4x4-fetch"})
        with urllib.request.urlopen(req, timeout=120) as r, open(p + ".part", "wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
        got = md5(p + ".part")
        if got != want:
            os.remove(p + ".part")
            raise SystemExit(f"md5 mismatch for {name}: {got} != {want}")
        os.replace(p + ".part", p)
        print(f"fetch {name} {os.path.getsize(p)} bytes")


if __name__ == "__main__":
    main()
