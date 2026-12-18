"""Background render of the destruction clip. Started by tools/destruction_clip.py MODE render:

  blender -b --factory-startup out/clip/clip.blend --scene destruction_clip --python tools/clip_job.py -- [args]

args: --frames 1,50,330   only these frames (test stills), else every frame of the scene
      --scale 50          resolution percentage (test stills)
      --samples 16        Cycles samples (test stills)
      --out out/clip/test frames directory (default clip.frames_dir)
      --no-video          do not encode the mp4
Renders each missing frame (Cycles, GPU = clip.device; resumable: frames on disk are kept) to
<frames>/f_####.png, then encodes clip.video (H.264) from the frames. Progress: out/clip/job.json.
"""
import json
import os
import sys
import time

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

K = _contract.load()["clip"]
STATUS = os.path.join(ROOT, "out", "clip", "job.json")


def path(rel):
    return os.path.join(ROOT, *rel.split("/"))


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"frames": None, "scale": 100, "samples": None, "out": K["frames_dir"], "video": True}
    i = 0
    while i < len(a):
        k = a[i]
        if k == "--no-video":
            out["video"] = False
            i += 1
            continue
        v = a[i + 1]
        if k == "--frames":
            out["frames"] = [int(x) for x in v.split(",")]
        elif k == "--scale":
            out["scale"] = int(v)
        elif k == "--samples":
            out["samples"] = int(v)
        elif k == "--out":
            out["out"] = v
        i += 2
    return out


def gpu(sc):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device = "CPU"
    try:
        prefs.compute_device_type = K["device"]
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == K["device"]]
        for d in prefs.devices:
            d.use = d in gpus
        if gpus:
            device = "GPU"
    except (TypeError, ValueError):
        pass
    sc.cycles.device = device
    return device


def write_status(st):
    with open(STATUS, "w") as f:
        json.dump(st, f, indent=1)


def encode(sc, frames_dir, frames):
    """H.264 from the PNG frames, through a sequencer scene (no ffmpeg on the host needed)."""
    enc = bpy.data.scenes.new("clip_encode")
    enc.render.fps = sc.render.fps
    enc.render.resolution_x, enc.render.resolution_y = sc.render.resolution_x, sc.render.resolution_y
    enc.render.resolution_percentage = 100
    ed = enc.sequence_editor_create()
    names = [f"f_{f:04d}.png" for f in frames]
    strips = ed.strips if hasattr(ed, "strips") else ed.sequences   # an empty collection is falsy
    s = strips.new_image("frames", os.path.join(frames_dir, names[0]), 1, 1)
    for n in names[1:]:
        s.elements.append(n)
    enc.frame_start, enc.frame_end = 1, len(names)
    r = enc.render
    if hasattr(r.image_settings, "media_type"):
        r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"
    r.ffmpeg.constant_rate_factor = "HIGH"
    r.ffmpeg.ffmpeg_preset = "GOOD"
    enc.view_settings.view_transform = "Standard"   # the frames are already display images
    video = path(K["video"])
    if os.path.exists(video):
        os.remove(video)
    r.filepath = video
    bpy.ops.render.render(animation=True, scene=enc.name)
    return video


def main():
    a = args()
    sc = bpy.data.scenes[K["scene"]]
    device = gpu(sc)
    sc.render.resolution_percentage = a["scale"]
    if a["samples"]:
        sc.cycles.samples = a["samples"]
    out = path(a["out"])
    os.makedirs(out, exist_ok=True)
    frames = a["frames"] or list(range(sc.frame_start, sc.frame_end + 1))
    st = {"device": device, "frames": len(frames), "done": 0, "skipped": 0, "seconds": {}, "started": time.time(),
          "state": "rendering", "out": a["out"]}
    write_status(st)
    for f in frames:
        fp = os.path.join(out, f"f_{f:04d}.png")
        if os.path.exists(fp) and os.path.getsize(fp) > 0:
            st["skipped"] += 1
            continue
        t0 = time.time()
        sc.frame_set(f)
        sc.render.filepath = fp
        bpy.ops.render.render(write_still=True, scene=sc.name)
        st["seconds"][f] = round(time.time() - t0, 2)
        st["done"] += 1
        st["last_frame"] = f
        write_status(st)
        print(f"[clip_job] frame {f} {st['seconds'][f]} s", flush=True)
    if a["video"] and a["frames"] is None:
        st["state"] = "encoding"
        write_status(st)
        t0 = time.time()
        v = encode(sc, out, frames)
        st["encode_s"] = round(time.time() - t0, 1)
        st["video"] = os.path.relpath(v, ROOT)
        st["video_bytes"] = os.path.getsize(v) if os.path.exists(v) else 0
    st["state"] = "done"
    st["total_s"] = round(time.time() - st["started"], 1)
    write_status(st)
    print("[clip_job] done", flush=True)


try:
    main()
except Exception as e:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    try:
        st = json.load(open(STATUS)) if os.path.exists(STATUS) else {}
    except ValueError:
        st = {}
    st.update({"state": "failed", "error": repr(e)})
    write_status(st)
    sys.stdout.flush()
    os._exit(1)
