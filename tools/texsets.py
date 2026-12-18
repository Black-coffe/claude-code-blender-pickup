"""Texture sets: membership, atlas UVs, damage masks, procedural and baked materials.

Library for tools/bake_textures.py (live: starts the background bakes), tools/bake_job.py
(background Blender: bakes tiles), tools/apply_textures.py (live: baked materials) and
checks/texture_check.py. Builds nothing on import. All numbers: contract.yaml `textures`.

Atlas: each set is a row of 4096 px UDIM tiles. Every mesh keeps the square texture its unwrap
chose (mesh["uv_texture_px"], uv.texel_density); atlas() places those squares in the tiles with a
buddy allocator (power-of-two squares pack without waste), largest first, then by name. The
BakeUV layer is the UVMap layout moved into the mesh's square, so the baked density stays exact.

Masks: damaged meshes carry damage_sites (parts/_damage.py); damage_mask() turns them into a
point colour attribute `damage` (R dent depth, G closeness to a torn hole). Edge wear comes from
the Cycles Bevel node, grime from local ambient occlusion, both in the shader at bake time.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.join(ROOT, "parts") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "parts"))
import _contract  # noqa: E402

C = _contract.load()
T = C["textures"]
TILE = T["tile_px"]
LAYER = T["layer"]
SHEET = "__decal_sheet__"


# ------------------------------------------------------------------ membership
def set_of_part():
    return {p: s for s in T["set_names"] for p in T["sets"][s]}


def set_objects(name):
    """Mesh objects of a set (every damage state, shards included), by name."""
    out = []
    for part in T["sets"][name]:
        coll = bpy.data.collections.get(part)
        if coll:
            out += [o for o in coll.all_objects if o.type == "MESH"]
    return sorted(out, key=lambda o: o.name)


def unique_meshes(objs):
    seen, out = set(), []
    for o in objs:
        if o.data.name not in seen:
            seen.add(o.data.name)
            out.append(o.data)
    return out


def udim(i):
    return 1001 + (i % 10) + 10 * (i // 10)


# ------------------------------------------------------------------ atlas
def atlas(name):
    """{'tiles': n, 'slots': {mesh name or SHEET: (tile index, x px, y px, size px)}}."""
    items = [(me.get("uv_texture_px"), me.name) for me in unique_meshes(set_objects(name))]
    if name == T["decal_sheet_set"]:
        items.append((T["decal_sheet_px"], SHEET))
    items.sort(key=lambda it: (-it[0], it[1]))
    free, slots = [], {}  # free: per tile, a list of (x, y, s)
    for s, key in items:
        best = None
        for ti, squares in enumerate(free):
            for q in squares:
                if q[2] >= s and (best is None or q[2] < best[2][2]):
                    best = (ti, squares, q)
        if best is None:
            free.append([(0, 0, TILE)])
            best = (len(free) - 1, free[-1], free[-1][0])
        ti, squares, (x, y, q) = best
        squares.remove((x, y, q))
        while q > s:  # split: keep the lower-left quarter, free the other three
            q //= 2
            squares += [(x + q, y, q), (x, y + q, q), (x + q, y + q, q)]
        squares.sort(key=lambda t: (t[1], t[0], t[2]))
        slots[key] = (ti, x, y, s)
    return {"tiles": len(free), "slots": slots}


def write_bake_uv(me, slot):
    """BakeUV = UVMap moved into the mesh's square of the atlas."""
    ti, x, y, s = slot
    src = me.uv_layers[C["uv"]["layer"]]
    n = len(src.data)
    uv = np.empty(2 * n)
    src.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    uv[:, 0] = (ti % 10) + (x + uv[:, 0] * s) / TILE
    uv[:, 1] = (ti // 10) + (y + uv[:, 1] * s) / TILE
    dst = me.uv_layers.get(LAYER) or me.uv_layers.new(name=LAYER)
    dst.data.foreach_set("uv", uv.ravel())
    me.uv_layers.active = dst      # Solid view (Color: Texture) shows the active layer
    me.uv_layers[C["uv"]["layer"]].active_render = True


def apply_bake_uv(name, lay=None):
    lay = lay or atlas(name)
    for me in unique_meshes(set_objects(name)):
        write_bake_uv(me, lay["slots"][me.name])
    return lay


# ------------------------------------------------------------------ damage masks
def damage_mask(me):
    """Point colour attribute `damage`: R = dent depth / dent_ref, G = tear (1 at a hole's
    outline, fading to 0 at tear_reach x its radius). Zero on intact meshes."""
    sites = json.loads(me.get("damage_sites") or "[]")
    co = np.empty(3 * len(me.vertices))
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    dent = np.zeros(len(co))
    tear = np.zeros(len(co))
    reach = T["tear_reach"]
    inner = 1.0 - C["damage"]["hole_jag"]  # the jagged outline comes this close to the centre
    for s in sites:
        n = np.array(s["n"])
        for x, y, z, r, d in s["dents"]:
            q = np.linalg.norm(co - (x, y, z), axis=1) / r
            dent = np.maximum(dent, d * np.where(q < 1, (1 - q * q) ** 2, 0.0) / T["dent_ref"])
        for x, y, z, r in s["holes"]:
            rel = co - (x, y, z)
            inplane = np.linalg.norm(rel - np.outer(rel @ n, n), axis=1)
            t = 1 - np.clip((inplane - r * inner) / (r * (reach - inner)), 0, 1)
            tear = np.maximum(tear, t * t)
    col = np.zeros((len(co), 4))
    col[:, 0] = np.clip(dent, 0, 1)
    col[:, 1] = np.clip(tear, 0, 1)
    col[:, 3] = 1
    if "damage" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["damage"])
    attr = me.color_attributes.new("damage", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", col.ravel())
    return float(col[:, 0].max()), float(col[:, 1].max())


# ------------------------------------------------------------------ node helper
def _sock(node, ident, out=False):
    for s in (node.outputs if out else node.inputs):
        if s.identifier == ident or s.name == ident:
            if s.enabled or out:
                return s
    raise KeyError(f"{node.bl_idname}: {ident}")


class G:
    """Small builder: every call returns an output socket; inputs take sockets or constants."""

    def __init__(self, nt):
        self.nt = nt

    def node(self, kind, **props):
        n = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
        elif v is not None:
            if hasattr(sock.default_value, "__len__") and not isinstance(v, (list, tuple)):
                v = [v] * len(sock.default_value)
            if hasattr(sock.default_value, "__len__") and len(v) != len(sock.default_value):
                v = list(v) + [1.0] * (len(sock.default_value) - len(v))
            sock.default_value = v

    def math(self, op, a, b=0.0, c=0.0, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def add(self, *vals):
        acc = vals[0]
        for v in vals[1:]:
            acc = self.math("ADD", acc, v)
        return acc

    def mul(self, a, b, clamp=False):
        return self.math("MULTIPLY", a, b, clamp=clamp)

    def inv(self, a):
        return self.math("SUBTRACT", 1.0, a)

    def vmath(self, op, a, b=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs["Vector"]

    def smooth(self, x, lo, hi):
        n = self.node("ShaderNodeMapRange", data_type="FLOAT", interpolation_type="SMOOTHSTEP", clamp=True)
        for i, v in enumerate((x, lo, hi, 0.0, 1.0)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def mixf(self, f, a, b):
        n = self.node("ShaderNodeMix", data_type="FLOAT", clamp_factor=True)
        self.put(_sock(n, "Factor_Float"), f)
        self.put(_sock(n, "A_Float"), a)
        self.put(_sock(n, "B_Float"), b)
        return _sock(n, "Result_Float", True)

    def mixc(self, f, a, b):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MIX", clamp_factor=True)
        self.put(_sock(n, "Factor_Float"), f)
        self.put(_sock(n, "A_Color"), a)
        self.put(_sock(n, "B_Color"), b)
        return _sock(n, "Result_Color", True)

    def noise(self, vec, scale, detail, rough):
        n = self.node("ShaderNodeTexNoise", noise_dimensions="3D")
        self.put(n.inputs["Vector"], vec)
        self.put(n.inputs["Scale"], scale)
        self.put(n.inputs["Detail"], detail)
        self.put(n.inputs["Roughness"], rough)
        return n.outputs["Fac"]

    def xyz(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def sep(self, v):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0], v)
        return n.outputs

    def attr(self, name, kind="GEOMETRY"):
        return self.node("ShaderNodeAttribute", attribute_type=kind, attribute_name=name).outputs

    def box(self, x, y, x0, x1, y0, y1):
        a = self.mul(self.math("GREATER_THAN", x, x0), self.math("LESS_THAN", x, x1))
        b = self.mul(self.math("GREATER_THAN", y, y0), self.math("LESS_THAN", y, y1))
        return self.mul(a, b)

    def channel(self, name, sock, prefix="CH_"):
        """A named reroute that bake_job.py wires into the emission for one channel."""
        r = self.nt.nodes.new("NodeReroute")
        r.name = r.label = prefix + name
        self.nt.links.new(sock, r.inputs[0])
        return r


# ------------------------------------------------------------------ decal art
SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
            "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def decal_group():
    """Node group TX_DecalArt(U, V, Cell, Aspect) -> Alpha, Color, Height, Rough, Metal.
    U, V in 0..1 across the decal; Aspect = width / height; Cell = index in decal_cells."""
    name = "TX_DecalArt"
    old = bpy.data.node_groups.get(name)
    if old:
        bpy.data.node_groups.remove(old)
    ng = bpy.data.node_groups.new(name, "ShaderNodeTree")
    for s in ("U", "V", "Cell", "Aspect"):
        ng.interface.new_socket(s, in_out="INPUT", socket_type="NodeSocketFloat")
    for s, t in (("Alpha", "NodeSocketFloat"), ("Color", "NodeSocketColor"), ("Height", "NodeSocketFloat"),
                 ("Rough", "NodeSocketFloat"), ("Metal", "NodeSocketFloat")):
        ng.interface.new_socket(s, in_out="OUTPUT", socket_type=t)
    g = G(ng)
    gi, go = g.node("NodeGroupInput"), g.node("NodeGroupOutput")
    u, v, cell, aspect = gi.outputs["U"], gi.outputs["V"], gi.outputs["Cell"], gi.outputs["Aspect"]
    stencil = T["decal_color"]
    # centred coordinates, height units: x in -aspect..aspect, y in -1..1
    px = g.mul(g.mul(g.math("SUBTRACT", u, 0.5), 2.0), aspect)
    py = g.mul(g.math("SUBTRACT", v, 0.5), 2.0)
    r = g.vmath("LENGTH", g.xyz(px, py))
    noise = g.noise(g.xyz(u, v), 9.0, 5, 0.6)
    cells = {}

    # star in a ring
    th = g.math("ARCTAN2", px, py)
    a = g.math("FRACT", g.add(g.mul(th, 5 / (2 * math.pi)), 1.0))
    tri = g.math("POWER", g.mul(g.math("ABSOLUTE", g.math("SUBTRACT", a, 0.5)), 2.0), 1.6)
    rs = g.add(0.30, g.mul(tri, 0.48))
    star = g.math("LESS_THAN", r, rs)
    ring = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", r, 0.90)), 0.055)
    cells["star"] = (g.math("MAXIMUM", star, ring), stencil, 0.15, 0.6, 0.0)

    # stencil number: seven-segment digits with stencil gaps, in a box 1.2 x 1 (height units)
    x = g.add(g.mul(px, 0.5), 0.6)           # 0..1.2 across when aspect = 1.2
    y = g.mul(g.add(py, 1.0), 0.5)           # 0..1
    w, gap, t, gs, h, y0 = 0.50, 0.12, 0.12, 0.035, 0.84, 0.08
    digits = T["decal_number"]
    x0 = (1.2 - (len(digits) * w + (len(digits) - 1) * gap)) / 2
    segs = {"a": (t + gs, w - t - gs, h - t, h), "d": (t + gs, w - t - gs, 0, t),
            "g": (t + gs, w - t - gs, h / 2 - t / 2, h / 2 + t / 2),
            "f": (0, t, h / 2 + gs, h), "b": (w - t, w, h / 2 + gs, h),
            "e": (0, t, 0, h / 2 - gs), "c": (w - t, w, 0, h / 2 - gs)}
    num = 0.0
    for k, ch in enumerate(digits):
        ox = x0 + k * (w + gap)
        for sname in SEGMENTS[ch]:
            sx0, sx1, sy0, sy1 = segs[sname]
            num = g.math("MAXIMUM", num, g.box(x, y, ox + sx0, ox + sx1, y0 + sy0, y0 + sy1))
    cells["number"] = (num, stencil, 0.15, 0.6, 0.0)

    # hazard stripes at 45 degrees, one unit wide
    sx = g.mul(g.add(u, 0.0), aspect)
    stripes = g.math("LESS_THAN", g.math("FRACT", g.mul(g.add(sx, v), 0.5)), 0.5)
    cells["stripes"] = (stripes, stencil, 0.15, 0.6, 0.0)

    # bullet hole: dark hole, bright torn rim, cracked dark ring; height down in the hole
    rn = g.add(r, g.mul(g.math("SUBTRACT", noise, 0.5), 0.25))
    hole = g.math("LESS_THAN", rn, 0.10)
    rim = g.mul(g.inv(hole), g.math("LESS_THAN", rn, 0.18))
    col = g.mixc(g.smooth(rn, 0.18, 0.45), (0.02, 0.018, 0.016, 1), (0.06, 0.05, 0.045, 1))
    col = g.mixc(rim, col, (0.32, 0.32, 0.33, 1))
    col = g.mixc(hole, col, (0.004, 0.004, 0.004, 1))
    alpha = g.inv(g.smooth(rn, 0.32, 0.55))
    height = g.add(g.mul(hole, -1.0), g.mul(rim, 0.6))
    cells["bullet_hole"] = (alpha, col, height, g.mixf(rim, 0.7, 0.35), rim)

    # scorch: soft dark blast with a noisy edge
    rs2 = g.add(r, g.mul(g.math("SUBTRACT", noise, 0.5), 0.6))
    alpha = g.mul(g.inv(g.smooth(rs2, 0.15, 0.95)), 0.95)
    col = g.mixc(g.smooth(rs2, 0.0, 0.8), (0.006, 0.005, 0.005, 1), (0.05, 0.035, 0.025, 1))
    cells["scorch"] = (alpha, col, 0.0, 0.92, 0.0)

    outs = [0.0, (0, 0, 0, 1), 0.0, 0.5, 0.0]
    for k, cname in enumerate(T["decal_cells"]):
        on = g.math("COMPARE", cell, float(k), 0.25)
        al, co, he, ro, me = cells[cname]
        outs[0] = g.add(outs[0], g.mul(on, al))
        outs[1] = g.mixc(on, outs[1], co)
        outs[2] = g.add(outs[2], g.mul(on, he))
        outs[3] = g.mixf(on, outs[3], ro)
        outs[4] = g.add(outs[4], g.mul(on, me))
    for i, s in enumerate(("Alpha", "Color", "Height", "Rough", "Metal")):
        g.put(go.inputs[s], outs[i])
    return ng


# ------------------------------------------------------------------ procedural materials
def _new_material(name):
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m


def _finish(g, m, base, rough, metal, ao, height, alpha=1.0, normal_strength=None):
    bump = g.node("ShaderNodeBump")
    g.put(bump.inputs["Strength"], T["bump_strength"] if normal_strength is None else normal_strength)
    g.put(bump.inputs["Distance"], T["bump_distance"])
    g.put(bump.inputs["Height"], height)
    bsdf = g.node("ShaderNodeBsdfPrincipled")
    g.put(bsdf.inputs["Base Color"], base)
    g.put(bsdf.inputs["Roughness"], rough)
    g.put(bsdf.inputs["Metallic"], metal)
    g.put(bsdf.inputs["Alpha"], alpha)
    m.node_tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    out = g.node("ShaderNodeOutputMaterial")
    m.node_tree.links.new(bsdf.outputs[0], out.inputs["Surface"])
    g.channel("base", base)
    # height x bump strength; bake_job.py turns it into the tangent normal map (numpy, UV space)
    hs = g.mul(height, T["bump_strength"] if normal_strength is None else normal_strength)
    g.channel("height", g.xyz(hs, hs, hs))
    g.channel("orm", g.xyz(ao, rough, metal))  # packed: one bake for occlusion, roughness, metallic
    g.channel("alpha", g.xyz(alpha, alpha, alpha))
    em = g.node("ShaderNodeEmission")
    em.name = "TX_EMIT"
    img = g.node("ShaderNodeTexImage")
    img.name = "TX_BAKE"
    m.node_tree.nodes.active = img


def _common(g):
    tc = g.node("ShaderNodeTexCoord")
    geo = g.node("ShaderNodeNewGeometry")
    po, pw, nw = tc.outputs["Object"], geo.outputs["Position"], geo.outputs["Normal"]
    bev = g.node("ShaderNodeBevel", samples=T["bevel_samples"])
    g.put(bev.inputs["Radius"], T["edge_radius"])
    edge = g.smooth(g.inv(g.vmath("DOT_PRODUCT", bev.outputs["Normal"], nw)), T["edge_wear_range"][0],
                    T["edge_wear_range"][1])
    ao_n = g.node("ShaderNodeAmbientOcclusion", samples=T["ao_samples"], only_local=True)
    g.put(ao_n.inputs["Distance"], T["ao_distance"])
    # the ray-traced masks go through named reroutes: bake_job.py bakes them once per tile
    # (channel "mask") and then feeds every other pass from that image instead of the rays
    edge = g.channel("SRC_edge", edge, prefix="")
    ao = g.channel("SRC_ao", ao_n.outputs["AO"], prefix="")
    g.channel("mask", g.xyz(edge.outputs[0], ao.outputs[0]))
    edge, ao = edge.outputs[0], ao.outputs[0]
    nb = g.noise(po, T["noise_scale"], 4, 0.55)
    nd = g.noise(po, T["detail_scale"], 6, 0.6)
    z = g.sep(pw)[2]
    low = g.inv(g.smooth(z, 0.0, T["dirt_height"]))
    return dict(po=po, pw=pw, nw=nw, edge=edge, ao=ao, cav=g.inv(ao), nb=nb, nd=nd, low=low)


def _dirt(g, k, amount):
    d = g.add(g.mul(k["low"], 0.9), g.mul(k["cav"], 0.6), g.mul(g.math("SUBTRACT", k["nb"], 0.5), 0.8))
    return g.mul(g.smooth(d, 0.35, 0.9), amount, clamp=True)


def _decal(g, k, exposed):
    """Stencil decal from the object's tx_decal_* properties (see assign_decals)."""
    obj = lambda n: g.attr(n, "OBJECT")
    d = g.vmath("SUBTRACT", k["pw"], obj("tx_decal_c")["Vector"])
    u = g.add(g.vmath("DOT_PRODUCT", d, obj("tx_decal_u")["Vector"]), 0.5)
    v = g.add(g.vmath("DOT_PRODUCT", d, obj("tx_decal_v")["Vector"]), 0.5)
    inside = g.box(u, v, 0.0, 1.0, 0.0, 1.0)
    facing = g.math("GREATER_THAN", g.vmath("DOT_PRODUCT", k["nw"], obj("tx_decal_n")["Vector"]), 0.5)
    art = g.node("ShaderNodeGroup")
    art.node_tree = bpy.data.node_groups.get("TX_DecalArt") or decal_group()
    g.put(art.inputs["U"], u)
    g.put(art.inputs["V"], v)
    g.put(art.inputs["Cell"], obj("tx_decal_cell")["Fac"])
    g.put(art.inputs["Aspect"], obj("tx_decal_aspect")["Fac"])
    wear = g.smooth(g.add(k["nd"], g.mul(k["nb"], 0.5)), 1.05 - T["decal_wear"] * 0.5, 1.1)
    a = g.mul(art.outputs["Alpha"], g.mul(inside, facing))
    a = g.mul(a, g.mul(obj("tx_decal_on")["Fac"], g.mul(g.inv(exposed), g.inv(wear))))
    return a, art


def metal_material(name, sf):
    """Paint over steel: chips (edges, dents, tears, noise) show bare steel or rust; rust
    blisters through the paint; streaks run down; dirt at the bottom and in cavities."""
    m = _new_material(name)
    g = G(m.node_tree)
    k = _common(g)
    dmg = g.sep(g.attr("damage")["Color"])
    dent, tear = dmg[0], dmg[1]
    nb, nd, edge = k["nb"], k["nd"], k["edge"]
    jit = lambda w1, w2: g.add(g.mul(g.math("SUBTRACT", nd, 0.5), w1), g.mul(g.math("SUBTRACT", nb, 0.5), w2))
    chip_s = g.add(sf["chip"], g.mul(edge, sf["chip_edge"]), g.mul(dent, sf["chip_dent"]),
                   g.mul(tear, sf["chip_tear"]), jit(*T["chip_noise"]))
    chipped = g.smooth(chip_s, 0.62, 0.68)
    rust_s = g.add(sf["rust"], g.mul(edge, sf["rust_edge"]), g.mul(dent, sf["rust_dent"]),
                   g.mul(tear, sf["rust_tear"]), g.mul(k["cav"], 0.3), jit(*T["rust_noise"]))
    rust = g.smooth(rust_s, 0.45, 0.62)
    blister = g.smooth(rust_s, 0.85, 0.92)
    exposed = g.math("MAXIMUM", chipped, blister)
    paint = sf["paint"]
    light = [c * 1.6 + 0.02 for c in paint]
    faded = g.mixc(g.mul(nb, sf["fade"] * 2.0, clamp=True), paint + [1], light + [1])
    faded = g.mixc(g.mul(g.math("SUBTRACT", nd, 0.5), 0.6, clamp=True), faded, [c * 0.7 for c in paint] + [1])
    rust_col = g.mixc(nd, T["rust_dark"] + [1], T["rust_light"] + [1])
    steel = g.mixc(nd, [c * 0.75 for c in T["metal_color"]] + [1], [min(1, c * 1.25) for c in T["metal_color"]] + [1])
    under = g.mixc(rust, steel, rust_col)
    col = g.mixc(exposed, faded, under)
    pw_scaled = g.vmath("MULTIPLY", k["pw"], T["streak_scale"])
    streak = g.mul(g.smooth(g.noise(pw_scaled, 1.0, 3, 0.5), 0.56, 0.72), sf["streaks"])
    col = g.mixc(g.mul(streak, g.mul(g.inv(exposed), 0.65)), col, [c * 0.8 for c in T["rust_light"]] + [1])
    decal_a, art = (None, None)
    if sf.get("decals"):
        decal_a, art = _decal(g, k, exposed)
        col = g.mixc(decal_a, col, art.outputs["Color"])
    dirt = _dirt(g, k, sf["dirt"])
    col = g.mixc(g.mul(dirt, 0.85), col, T["dirt_color"] + [1])
    rough = g.mixf(exposed, g.add(sf["paint_rough"], g.mul(g.math("SUBTRACT", nd, 0.5), 0.15)),
                   g.mixf(rust, 0.35, 0.88))
    rough = g.mixf(g.mul(streak, 0.5), rough, 0.75)
    rough = g.mixf(dirt, rough, 0.92)
    metal = g.mul(g.mul(exposed, g.inv(rust)), g.inv(dirt))
    height = g.add(g.mul(g.inv(exposed), 0.5), g.mul(g.mul(rust, nd), 0.8), g.mul(dirt, 0.2))
    if decal_a is not None:
        height = g.add(height, g.mul(decal_a, 0.1))
    _finish(g, m, col, rough, metal, k["ao"], height)
    return m


def rubber_material(name, sf):
    m = _new_material(name)
    g = G(m.node_tree)
    k = _common(g)
    base = sf["color"]
    col = g.mixc(k["nd"], [c * 0.8 for c in base] + [1], [c * 1.3 for c in base] + [1])
    col = g.mixc(g.mul(k["edge"], 0.5), col, [c * 2.0 for c in base] + [1])  # scuffed edges
    dirt = _dirt(g, k, sf["dirt"])
    col = g.mixc(g.mul(dirt, 0.8), col, T["dirt_color"] + [1])
    rough = g.mixf(dirt, g.add(sf["rough"], g.mul(g.math("SUBTRACT", k["nd"], 0.5), 0.1)), 0.95)
    _finish(g, m, col, rough, 0.0, k["ao"], g.mul(k["nd"], 0.6))
    return m


def lens_material(name, sf, color):
    m = _new_material(name)
    g = G(m.node_tree)
    k = _common(g)
    dirt = _dirt(g, k, sf["dirt"])
    col = g.mixc(g.mul(dirt, 0.7), list(color[:3]) + [1], T["dirt_color"] + [1])
    rough = g.mixf(dirt, sf["rough"], 0.8)
    _finish(g, m, col, rough, 0.0, k["ao"], g.mul(dirt, 0.3))
    return m


def glass_material(name, sf):
    m = _new_material(name)
    g = G(m.node_tree)
    k = _common(g)
    dirt = g.math("MAXIMUM", _dirt(g, k, sf["dirt"]), g.mul(k["edge"], sf["edge_dirt"]))
    scratches = g.smooth(g.noise(g.vmath("MULTIPLY", k["po"], (60.0, 60.0, 3.0)), 1.0, 2, 0.4), 0.70, 0.74)
    col = g.mixc(g.mul(dirt, 0.8), sf["color"] + [1], T["dirt_color"] + [1])
    alpha = g.mixf(g.mul(dirt, 0.9), sf["alpha"], 0.95)
    rough = g.mixf(g.math("MAXIMUM", dirt, g.mul(scratches, 0.5)), sf["rough"], 0.7)
    _finish(g, m, col, rough, 0.0, k["ao"], g.mul(scratches, 0.2), alpha=alpha, normal_strength=0.1)
    m.surface_render_method = "BLENDED"
    return m


def sheet_material():
    """Decal sheet cells: CellUV across each cell plane; the plane's tx_cell / tx_aspect pick the art."""
    m = _new_material("tx_decal_sheet")
    g = G(m.node_tree)
    uvn = g.node("ShaderNodeUVMap", uv_map="CellUV")
    u, v = g.sep(uvn.outputs["UV"])[0], g.sep(uvn.outputs["UV"])[1]
    art = g.node("ShaderNodeGroup")
    art.node_tree = bpy.data.node_groups.get("TX_DecalArt") or decal_group()
    g.put(art.inputs["U"], u)
    g.put(art.inputs["V"], v)
    g.put(art.inputs["Cell"], g.attr("tx_cell", "OBJECT")["Fac"])
    g.put(art.inputs["Aspect"], g.attr("tx_aspect", "OBJECT")["Fac"])
    o = art.outputs
    _finish(g, m, o["Color"], o["Rough"], o["Metal"], 1.0, g.mul(o["Height"], 0.5), alpha=o["Alpha"])
    m.surface_render_method = "BLENDED"
    return m


def surface_for(part, mat_name):
    return T["part_surface"].get(part) or T["surface_of"][mat_name]


def procedural_materials(objs):
    """Swap every slot of objs to its procedural material (one per surface; lenses per colour)."""
    decal_group()
    made, seen = {}, set()
    for o in objs:
        part = o.users_collection[0].name
        me = o.data
        if me.name in seen:  # shared mesh (the four wheels): swapped once
            continue
        seen.add(me.name)
        srcs = [bpy.data.materials.get(n) for n in me["tx_src_materials"]] if "tx_src_materials" in me \
            else list(me.materials)
        for i, src in enumerate(srcs):
            if src is None:
                continue
            sname = surface_for(part, src.name)
            sf = T["surfaces"][sname]
            key = f"tx_{sname}" + (f"_{src.name}" if sf["kind"] == "lens" else "")
            if key not in made:
                kind = sf["kind"]
                made[key] = (metal_material(key, sf) if kind == "metal" else
                             rubber_material(key, sf) if kind == "rubber" else
                             lens_material(key, sf, src.diffuse_color) if kind == "lens" else
                             glass_material(key, sf))
            me.materials[i] = made[key]
    return made


# ------------------------------------------------------------------ decals
def world_matrix(ob):
    if ob.parent is None:
        return ob.matrix_basis
    return world_matrix(ob.parent) @ ob.matrix_parent_inverse @ ob.matrix_basis


def assign_decals():
    """tx_decal_* object properties on every state of each decal's panel (world space)."""
    cells = T["decal_cells"]
    out = {}
    for dname, d in T["decals"].items():
        base = bpy.data.objects.get(d["object"])
        if base is None:
            continue
        mw = world_matrix(base)
        pts = [mw @ Vector(c) for c in base.bound_box]
        f, up = Vector(d["face"]).normalized(), Vector(d["up"]).normalized()
        right = (-f).cross(up)
        span = lambda ax: (min(p.dot(ax) for p in pts), max(p.dot(ax) for p in pts))
        (r0, r1), (u0, u1), (_, f1) = span(right), span(up), span(f)
        c = right * (r0 + (r1 - r0) * d["u"]) + up * (u0 + (u1 - u0) * d["v"]) + f * f1
        hgt, wid = d["size"], d["size"] * d["aspect"]
        targets = [o for o in bpy.data.objects if o.type == "MESH"
                   and (o.name == d["object"] or o.get("panel") == d["object"])]
        for o in targets:
            o["tx_decal_on"] = 1.0
            o["tx_decal_c"] = list(c)
            o["tx_decal_u"] = list(right / wid)
            o["tx_decal_v"] = list(up / hgt)
            o["tx_decal_n"] = list(f)
            o["tx_decal_cell"] = float(cells.index(d["cell"]))
            o["tx_decal_aspect"] = float(d["aspect"])
        out[dname] = [o.name for o in targets]
    return out


def sheet_aspects():
    """Art aspect per decal cell: the one its decals use (1 for runtime decals)."""
    asp = {c: 1.0 for c in T["decal_cells"]}
    for d in T["decals"].values():
        asp[d["cell"]] = d["aspect"]
    return asp


def sheet_cells(slot):
    """(cell name, index, aspect, (x0, y0, x1, y1) in px within the tile) for the decal sheet:
    a grid of square cells; each art rectangle is centred in its cell at its aspect."""
    _, sx, sy, s = slot
    cells = T["decal_cells"]
    cols = math.ceil(math.sqrt(len(cells)))
    cw = s / cols
    pad = C["uv"]["padding_px"]
    asp = sheet_aspects()
    out = []
    for i, cname in enumerate(cells):
        cx, cy = sx + (i % cols) * cw, sy + s - (i // cols + 1) * cw
        w = cw - 2 * pad
        hgt = w / asp[cname]
        x0, y0 = cx + pad, cy + (cw - hgt) / 2
        out.append((cname, i, asp[cname], (x0, y0, x0 + w, y0 + hgt)))
    return out


def make_sheet_planes(slot, coll):
    """Bake helper (background job only): one quad per decal cell, BakeUV into the sheet."""
    mat = sheet_material()
    ti = slot[0]
    obs = []
    for cname, i, asp, (x0, y0, x1, y1) in sheet_cells(slot):
        w = (x1 - x0) / C["uv"]["texel_density"]
        hgt = (y1 - y0) / C["uv"]["texel_density"]
        me = bpy.data.meshes.new(f"tx_sheet_{cname}")
        me.from_pydata([(0, 0, 0), (w, 0, 0), (w, hgt, 0), (0, hgt, 0)], [], [(0, 1, 2, 3)])
        cell_uv = me.uv_layers.new(name="CellUV")
        bake_uv = me.uv_layers.new(name=LAYER)
        for li, (a, b) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            cell_uv.data[li].uv = (a, b)
            bake_uv.data[li].uv = ((ti % 10) + (x0 + a * (x1 - x0)) / TILE, (ti // 10) + (y0 + b * (y1 - y0)) / TILE)
        me.uv_layers.active = bake_uv
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"tx_sheet_{cname}", me)
        ob.location = (10.0 + 2.0 * i, 0.0, 5.0)
        ob["tx_cell"] = float(i)
        ob["tx_aspect"] = float(asp)
        coll.objects.link(ob)
        obs.append(ob)
    return obs


# ------------------------------------------------------------------ baked materials
def tex_path(set_name, map_name, tile=None):
    t = "<UDIM>" if tile is None else str(tile)
    return os.path.join(ROOT, T["dir"], set_name, f"{set_name}_{map_name}.{t}.png")


def baked_material(set_name):
    """One material per set: UDIM base colour (sRGB, alpha = opacity), tangent normal map and
    ORM (occlusion, roughness, metallic) on BakeUV."""
    m = _new_material(f"tx_set_{set_name}")
    g = G(m.node_tree)
    uvn = g.node("ShaderNodeUVMap", uv_map=LAYER)
    imgs = {}
    for mp in T["maps"]:
        name = f"{set_name}_{mp}"
        old = bpy.data.images.get(name)
        if old:
            bpy.data.images.remove(old)
        img = bpy.data.images.load(tex_path(set_name, mp, 1001), check_existing=False)
        img.name = name
        img.source = "TILED"
        img.filepath = tex_path(set_name, mp)
        img.colorspace_settings.name = "sRGB" if mp == "basecolor" else "Non-Color"
        img.reload()
        node = g.node("ShaderNodeTexImage", image=img, name=f"TX_{mp}")
        g.put(node.inputs["Vector"], uvn.outputs["UV"])
        imgs[mp] = node
    bsdf = g.node("ShaderNodeBsdfPrincipled")
    g.put(bsdf.inputs["Base Color"], imgs["basecolor"].outputs["Color"])
    orm = g.sep(imgs["orm"].outputs["Color"])
    g.put(bsdf.inputs["Roughness"], orm[1])
    g.put(bsdf.inputs["Metallic"], orm[2])
    nm = g.node("ShaderNodeNormalMap", space="TANGENT", uv_map=LAYER)
    g.put(nm.inputs["Color"], imgs["normal"].outputs["Color"])
    g.put(bsdf.inputs["Normal"], nm.outputs["Normal"])
    if set_name == T["decal_sheet_set"]:
        g.put(bsdf.inputs["Alpha"], imgs["basecolor"].outputs["Alpha"])
        m.surface_render_method = "BLENDED"
    out = g.node("ShaderNodeOutputMaterial")
    m.node_tree.links.new(bsdf.outputs[0], out.inputs["Surface"])
    m.node_tree.nodes.active = imgs["basecolor"]  # Solid view, Color: Texture shows this one
    return m
