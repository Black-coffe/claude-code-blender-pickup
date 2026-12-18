"""Run every part script in contract assembly.parts order, then hide the blockout boxes
that the real body replaces, then build the rig and its actions (tools/vehicle_rig.py),
then (textures.apply_on_build) put the baked texture sets on
(tools/apply_textures.py; skipped with a note while textures/ is incomplete), then build
LOD1-LOD3 (tools/build_lods.py). Run from disk inside Blender. Sets REPORT."""
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()


def run_part(part):
    p = os.path.join(ROOT, "parts", f"{part}.py")
    g = {"__name__": "__main__", "__file__": p}
    exec(compile(open(p, encoding="utf-8").read(), p, "exec"), g)
    return g.get("REPORT")


def hide_blockout():
    hidden = C["assembly"]["blockout_hidden"]
    coll = bpy.data.collections.get(C["blockout"]["collection"])
    if coll is None:
        return
    for ob in coll.objects:
        if hidden == "all" or ob.name in hidden:
            ob.hide_viewport = True
            ob.hide_render = True


def main():
    built = []
    for part in C["assembly"]["parts"]:
        run_part(part)
        built.append(part)
    hide_blockout()
    rig = run_tool("vehicle_rig")
    rep = {"built": built, "objects": len(bpy.context.scene.objects), "actions": sorted(rig["actions"])}
    if C["textures"]["apply_on_build"]:
        rep["textures"] = run_tool("apply_textures").get("error", "applied")
    lods = run_tool("build_lods")  # last: the LOD meshes copy the textured materials and BakeUV
    rep["lods"] = {lv: lods[lv]["state_tris"] for lv in C["lod"]["levels"]}
    return rep


def run_tool(name):
    p = os.path.join(ROOT, "tools", f"{name}.py")
    g = {"__name__": "__main__", "__file__": p}
    exec(compile(open(p, encoding="utf-8").read(), p, "exec"), g)
    return g["REPORT"]


if __name__ == "__main__":
    REPORT = main()
