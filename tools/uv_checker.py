"""Checker view of the UV unwrap on the whole truck. Run from disk inside Blender.

Puts a checker material on the view layer's material override (no part material or mesh
is touched) and switches the 3D viewport to Material Preview (scene engine set to uv.checker_engine;
APPLY = False puts render.engine back). One checker square is
uv.checker_px texels of the mesh's own texture (the mesh's "uv_texture_px" property, read
by an Attribute node), so equal-sized squares everywhere = one texel density on every part.
A tint changes every uv.checker_tint_squares squares and shows each island's orientation.
APPLY = False removes the override again. SNAPSHOT = True also writes render/uv_checker.png
(viewport render). Sets REPORT.
"""
import math
import os
import sys

import bpy
from mathutils import Euler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
U, R = C["uv"], C["render"]
APPLY = globals().get("APPLY", True)
SNAPSHOT = globals().get("SNAPSHOT", False)
NAME = "uv_checker"


def checker_material():
    mat = bpy.data.materials.get(NAME) or bpy.data.materials.new(NAME)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    L = nt.links.new
    uvn = N("ShaderNodeUVMap")
    uvn.uv_map = U["layer"]
    px = N("ShaderNodeAttribute")
    px.attribute_type = "OBJECT"
    px.attribute_name = "uv_texture_px"  # on the mesh data; the node falls back to it
    per = N("ShaderNodeMath")
    per.operation = "DIVIDE"
    per.inputs[1].default_value = U["checker_px"]
    L(px.outputs["Fac"], per.inputs[0])
    sq = N("ShaderNodeVectorMath")
    sq.operation = "SCALE"  # UV -> squares
    L(uvn.outputs["UV"], sq.inputs[0])
    L(per.outputs[0], sq.inputs["Scale"])
    fl = N("ShaderNodeVectorMath")
    fl.operation = "FLOOR"
    L(sq.outputs[0], fl.inputs[0])
    sep = N("ShaderNodeSeparateXYZ")
    L(fl.outputs[0], sep.inputs[0])
    add = N("ShaderNodeMath")
    add.operation = "ADD"
    L(sep.outputs["X"], add.inputs[0])
    L(sep.outputs["Y"], add.inputs[1])
    par = N("ShaderNodeMath")
    par.operation = "MODULO"
    par.inputs[1].default_value = 2.0
    L(add.outputs[0], par.inputs[0])
    mix = N("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = U["checker_dark"]
    mix.inputs["B"].default_value = U["checker_light"]
    L(par.outputs[0], mix.inputs["Factor"])
    # orientation tint: red grows along U, green along V, every checker_tint_squares squares
    big = N("ShaderNodeVectorMath")
    big.operation = "SCALE"
    big.inputs["Scale"].default_value = 1.0 / U["checker_tint_squares"]
    L(fl.outputs[0], big.inputs[0])
    frac = N("ShaderNodeVectorMath")
    frac.operation = "FRACTION"
    L(big.outputs[0], frac.inputs[0])
    sep2 = N("ShaderNodeSeparateXYZ")
    L(frac.outputs[0], sep2.inputs[0])
    tint = N("ShaderNodeCombineXYZ")
    for ch, src in (("X", "X"), ("Y", "Y")):
        m = N("ShaderNodeMapRange")
        m.inputs["To Min"].default_value = 0.55
        m.inputs["To Max"].default_value = 1.0
        L(sep2.outputs[src], m.inputs["Value"])
        L(m.outputs["Result"], tint.inputs[ch])
    tint.inputs["Z"].default_value = 0.75
    mul = N("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    L(mix.outputs["Result"], mul.inputs["A"])
    L(tint.outputs[0], mul.inputs["B"])
    bsdf = N("ShaderNodeBsdfDiffuse")
    L(mul.outputs["Result"], bsdf.inputs["Color"])
    out = N("ShaderNodeOutputMaterial")
    L(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def view3d():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                return win, area
    return None, None


def frame_truck(space):
    """3/4 view on the truck (render.states_* angles), whole body in frame."""
    r3d = space.region_3d
    az, el = math.radians(R["states_azimuth_deg"]), math.radians(R["states_elevation_deg"])
    # view looks from (sin az, -cos az) at elevation el towards the truck centre
    r3d.view_rotation = Euler((math.pi / 2 - el, 0.0, az), "XYZ").to_quaternion()
    r3d.view_perspective = "PERSP"
    r3d.view_location = (0.0, 0.0, C["dimensions"]["overall_height"] / 2)
    r3d.view_distance = C["dimensions"]["overall_length"] * U["checker_view_distance"]


def main():
    vl = bpy.context.view_layer
    win, area = view3d()
    scn = bpy.context.scene
    if not APPLY:
        vl.material_override = None
        scn.render.engine = R["engine"]
        if area:
            area.spaces.active.shading.type = "SOLID"
            area.spaces.active.overlay.show_overlays = True
        return {"override": None, "engine": scn.render.engine}
    vl.material_override = checker_material()
    scn.render.engine = U["checker_engine"]  # the contract's Workbench engine has no node materials
    rep = {"override": NAME, "viewport": bool(area)}
    if area:
        sp = area.spaces.active
        sp.shading.type = "MATERIAL"
        sp.overlay.show_overlays = False
        frame_truck(sp)
        if SNAPSHOT:
            path = os.path.join(ROOT, "render", "uv_checker.png")
            old = scn.render.filepath
            scn.render.filepath = path
            region = next(r for r in area.regions if r.type == "WINDOW")
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.render.opengl(write_still=True, view_context=True)
            scn.render.filepath = old
            rep["snapshot"] = os.path.relpath(path, ROOT)
    return rep


if __name__ == "__main__":
    REPORT = main()
