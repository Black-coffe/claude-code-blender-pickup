"""Export the truck to FBX (contract `fbx`). Run from disk inside Blender after build_all
(parts, rig, textures, LODs). Writes into out/<fbx.dir>/ and sets REPORT:

  <name>.fbx           every rig and attach empty, and every mesh of every damage state at every
                       level: LOD0 as <object>_LOD0 (temporary copies sharing the LOD0 meshes),
                       LOD1-LOD3 as the LOD objects; no animation.
  <name>@<action>.fbx  one per action: the empties the action moves and their ancestors (the same
                       names and hierarchy paths as the model file) and one take named after the
                       action, baked every frame of its range. Curves that stay constant over the
                       take are dropped (fbx.simplify).
  manifest.json        what went into each file.

Why one file per action: Blender's FBX exporter writes the scene's current animation as one take
named after the scene, or one take per object and action (all-actions mode, which needs every
object to have animation data and picks one slot of a multi-slot action), or one per NLA strip
of one object. None of these keeps an action that moves several objects (drive, brake, steer) as
one named take. So each action is assigned (every slot to its object) in a temporary scene named
after the action, and that scene is exported. Temporary scenes and copies are removed and the rig
is put back on its rest pose afterwards. Textures are referenced by file name only (path_mode
STRIP): the texture sets ship from textures/.
"""
import contextlib
import importlib
import io
import json
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import lodsets as S  # noqa: E402

importlib.reload(S)
C = S.C
F = C["fbx"]
OUT = os.path.join(ROOT, "out", F["dir"])


def rig_empties():
    """Every empty of the hierarchy: rig empties (rest_world) and attach points (kind)."""
    return sorted((o for o in bpy.data.objects if o.type == "EMPTY" and ("rest_world" in o or o.get("kind"))),
                  key=lambda o: o.name)


def temp_scene(name, objs):
    main = bpy.context.scene
    sc = bpy.data.scenes.new(name)
    sc.render.fps, sc.render.fps_base = main.render.fps, main.render.fps_base
    sc.unit_settings.system = main.unit_settings.system
    sc.unit_settings.scale_length = main.unit_settings.scale_length
    for o in objs:
        sc.collection.objects.link(o)
    return sc


def export(sc, path, anim):
    kw = dict(filepath=path, use_selection=False, use_visible=False, use_active_collection=False,
              object_types={"EMPTY", "MESH"} if not anim else {"EMPTY"},
              use_custom_props=True, axis_forward=F["axis_forward"], axis_up=F["axis_up"],
              global_scale=F["global_scale"], apply_unit_scale=True,
              apply_scale_options=F["apply_scale_options"], bake_space_transform=False,
              use_mesh_modifiers=False, mesh_smooth_type="FACE", use_triangles=False, use_tspace=False,
              add_leaf_bones=False, path_mode="STRIP", embed_textures=False, bake_anim=anim)
    if anim:
        kw.update(bake_anim_use_all_bones=False, bake_anim_use_nla_strips=False,
                  bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
                  bake_anim_step=1.0, bake_anim_simplify_factor=F["simplify"])
    # the exporter's console output goes to <file>.log (it prints a "material index" warning for
    # every further object sharing a mesh, the LOD-reused glass panes and the four wheels, even
    # though their slots are identical; that much output breaks the connector's stdout capture)
    # hidden objects (damage states) are not evaluated, so their matrix_world can be stale: show
    # everything while exporting (FBX keeps no per-object visibility; the `state` property says
    # which state a mesh belongs to)
    hidden = [o for o in sc.collection.objects if o.hide_viewport]
    log = io.StringIO()
    try:
        for o in hidden:
            o.hide_viewport = False
        with contextlib.redirect_stdout(log), bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
            bpy.ops.export_scene.fbx(**kw)
    finally:
        for o in hidden:
            o.hide_viewport = True
    with open(os.path.splitext(path)[0] + ".log", "w", encoding="utf-8") as f:
        f.write(log.getvalue())
    return os.path.getsize(path)


def export_model():
    path = os.path.join(OUT, f"{F['name']}.fbx")
    copies = []
    for o in S.lod0_meshes():
        c = o.copy()  # shares the mesh, the parent and the transform
        c.name = S.lod_name(o.name, 0)
        c["lod"] = 0
        c["lod0"] = o.name
        if o.get("state"):
            c["panel"] = S.lod_name(o.get("panel", o.name), 0)
        copies.append(c)
    lods = [o for lv in S.L["levels"] for o in S.level_meshes(lv)]
    sc = temp_scene(F["name"], rig_empties() + copies + lods)
    try:
        size = export(sc, path, anim=False)
    finally:
        bpy.data.scenes.remove(sc)
        for c in copies:
            bpy.data.objects.remove(c)
    return {"file": os.path.basename(path), "bytes": size, "empties": len(rig_empties()),
            "meshes": len(copies) + len(lods)}


def rig_actions():
    return sorted((a for a in bpy.data.actions if a.slots and all(
        bpy.data.objects.get(s.name_display) is not None and "rest_world" in bpy.data.objects[s.name_display]
        for s in a.slots)), key=lambda a: a.name)


def moving_slots(act):
    """Slots of an action with at least one F-curve that changes (kingpins hold 0 while driving)."""
    out = []
    for slot in act.slots:
        for layer in act.layers:
            for strip in layer.strips:
                bag = strip.channelbag(slot)
                if bag and any(len({round(k.co[1], 9) for k in fc.keyframe_points}) > 1 for fc in bag.fcurves):
                    out.append(slot)
                    break
            else:
                continue
            break
    return out


def ancestors(ob):
    out = []
    while ob.parent is not None:
        ob = ob.parent
        out.append(ob)
    return out


def export_action(act):
    """The moving objects and their ancestors (the same hierarchy paths as the model file); their
    other children stay out, so the take keys nothing the action does not move. Static ancestors
    under a moving parent may still carry float-noise keys (the exporter derives local transforms
    from world matrices); checks/fbx_roundtrip.py bounds them."""
    path = os.path.join(OUT, f"{F['name']}@{act.name}.fbx")
    slots = moving_slots(act)
    moving = [bpy.data.objects[s.name_display] for s in slots]
    objs = sorted({o for m in moving for o in [m] + ancestors(m)}, key=lambda o: o.name)
    sc = temp_scene(act.name, objs)
    try:
        for slot, ob in zip(slots, moving):
            ad = ob.animation_data or ob.animation_data_create()
            ad.action = act
            ad.action_slot = slot
        sc.frame_start, sc.frame_end = (int(round(f)) for f in act.frame_range)
        size = export(sc, path, anim=True)
    finally:
        for ob in moving:
            ob.animation_data.action = None
        bpy.data.scenes.remove(sc)
    return {"file": os.path.basename(path), "bytes": size, "take": act.name,
            "frames": [int(round(f)) for f in act.frame_range],
            "moving": sorted(o.name for o in moving), "objects": [o.name for o in objs]}


def rest_pose():
    p = os.path.join(ROOT, "tools", "vehicle_rig.py")
    exec(compile(open(p, encoding="utf-8").read(), p, "exec"), {"__name__": "__main__", "__file__": p, "MODE": "rest"})


def main():
    os.makedirs(OUT, exist_ok=True)
    rest_pose()
    rep = {"model": export_model(), "actions": {}}
    try:
        for act in rig_actions():
            rep["actions"][act.name] = export_action(act)
    finally:
        rest_pose()
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump(rep, f, indent=2)
    return rep


if __name__ == "__main__":
    REPORT = main()
