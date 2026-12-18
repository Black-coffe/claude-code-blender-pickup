"""Prove a full rebuild from an empty scene matches the live scene. Run from disk inside Blender.

1. fingerprint the live scene -> out/signature_live.json
2. save a backup of the live file -> out/live_backup.blend
3. empty the session: delete every object, collection, mesh, material, camera, light and
   world, then purge orphans (Blender's background CLI is not usable here, so the empty
   scene is made in place)
4. run tools/build_all.py
5. fingerprint again -> out/signature_rebuild.json, compare object by object and action by action
Sets REPORT.
"""
import json
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out")


def _exec(rel, extra=None):
    p = os.path.join(ROOT, rel)
    g = {"__name__": "__main__", "__file__": p, **(extra or {})}
    exec(compile(open(p, encoding="utf-8").read(), p, "exec"), g)
    return g


def empty_session():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for store in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights,
                  bpy.data.curves, bpy.data.images, bpy.data.actions):
        for d in list(store):
            store.remove(d)
    for sc in bpy.data.scenes:
        sc.world = None
    for w in list(bpy.data.worlds):
        bpy.data.worlds.remove(w)
    for lib in list(bpy.data.libraries):
        bpy.data.libraries.remove(lib)
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    return {"objects": len(bpy.data.objects), "collections": len(bpy.data.collections),
            "meshes": len(bpy.data.meshes), "materials": len(bpy.data.materials)}


def diff(a, b):
    out = {"only_live": sorted(set(a) - set(b)), "only_rebuild": sorted(set(b) - set(a)), "different": {}}
    for k in sorted(set(a) & set(b)):
        if a[k] != b[k]:
            out["different"][k] = sorted(f for f in a[k] if a[k].get(f) != b[k].get(f))
    out["match"] = not (out["only_live"] or out["only_rebuild"] or out["different"])
    return out


def main():
    sig = _exec("tools/scene_signature.py")["signature"]
    live = sig()
    with open(os.path.join(OUT, "signature_live.json"), "w") as f:
        json.dump(live, f, indent=1)
    backup = os.path.join(OUT, "live_backup.blend")
    for lib in list(bpy.data.libraries):  # a loaded backup would block overwriting it
        bpy.data.libraries.remove(lib)
    bpy.ops.wm.save_as_mainfile(filepath=backup, copy=True)
    emptied = empty_session()
    built = _exec("tools/build_all.py")["REPORT"]
    rebuilt = _exec("tools/scene_signature.py")["signature"]()
    with open(os.path.join(OUT, "signature_rebuild.json"), "w") as f:
        json.dump(rebuilt, f, indent=1)
    d = diff(live["objects"], rebuilt["objects"])
    da = diff(live["actions"], rebuilt["actions"])
    d["match"] = d["match"] and da["match"]
    return {"live_objects": len(live["objects"]), "rebuild_objects": len(rebuilt["objects"]),
            "live_actions": len(live["actions"]), "actions_match": da["match"],
            "actions_diff": {k: v for k, v in da.items() if k != "match" and v},
            "live_outside_parts": live["outside_part_collections"],
            "empty_scene_before_rebuild": emptied, "built": built["built"],
            "backup": os.path.relpath(backup, ROOT), **d}


if __name__ == "__main__":
    REPORT = main()
