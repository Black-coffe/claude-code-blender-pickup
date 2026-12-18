"""Put the baked texture sets (textures/<set>/) on the truck in the live session.

Every mesh gets its BakeUV layer (tools/texsets.py atlas, the same layout the bakes used) and
every material slot the set's material tx_set_<set> (UDIM base colour, normal, ORM).
STATE = "intact" | "dented" | "broken" shows that damage state on every panel part (the others
are hidden). The 3D views are set to Solid, Color: Texture (the live window stays out of EEVEE).
SNAPSHOT = True also writes render/textures_<STATE>.png (offscreen viewport render).
Sets REPORT.
"""
import importlib
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import texsets as X  # noqa: E402

importlib.reload(X)
T = X.T
STATE = globals().get("STATE", "intact")
SNAPSHOT = globals().get("SNAPSHOT", False)


def show_state(state):
    """Show `state` on every panel that has it; a panel without it (glass: intact pane and
    broken shards, no dented state) shows its intact object."""
    have = {}
    for o in bpy.data.objects:
        if o.get("state"):
            have.setdefault(o.get("panel", o.name), set()).add(o["state"])
    shown = 0
    for o in bpy.data.objects:
        st = o.get("state")
        if st is None:
            continue
        want = state if state in have[o.get("panel", o.name)] else "intact"
        o.hide_viewport = o.hide_render = st != want
        shown += st == want
    return shown


def solid_texture_views():
    n = 0
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                sh = a.spaces.active.shading
                sh.type = "SOLID"
                sh.color_type = "TEXTURE"
                n += 1
    return n


def snapshot(state):
    """Offscreen render of the first 3D view (the live window capture comes back black)."""
    sc = bpy.context.scene
    path = os.path.join(ROOT, "render", f"textures_{state}.png")
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                reg = next(r for r in a.regions if r.type == "WINDOW")
                with bpy.context.temp_override(window=w, area=a, region=reg):
                    old = sc.render.filepath
                    sc.render.filepath = path
                    bpy.ops.render.opengl(write_still=True, view_context=True)
                    sc.render.filepath = old
                return path
    return None


def main():
    missing = [X.tex_path(s, mp, X.udim(t)) for s in T["set_names"] for t in range(X.atlas(s)["tiles"])
               for mp in T["maps"] if not os.path.exists(X.tex_path(s, mp, X.udim(t)))]
    if missing:
        return {"error": "texture files missing", "missing": missing[:10], "count": len(missing)}
    out = {}
    for s in T["set_names"]:
        lay = X.apply_bake_uv(s)
        mat = X.baked_material(s)
        vc = T.get("viewport_color", {}).get(s)
        if vc:  # Solid view ignores texture alpha; this makes the glass see-through there
            mat.diffuse_color = vc
        objs = X.set_objects(s)
        for me in X.unique_meshes(objs):
            if "tx_src_materials" not in me:  # the bakes map these to surfaces (texsets.surface_for)
                me["tx_src_materials"] = [m.name for m in me.materials]
            for m in me.materials:
                if m and not m.name.startswith("tx_"):
                    m.use_fake_user = True
            for i in range(len(me.materials)):
                me.materials[i] = mat
        out[s] = {"tiles": lay["tiles"], "objects": len(objs), "material": mat.name}
    rep = {"sets": out, "state": STATE, "shown_state_objects": show_state(STATE),
           "solid_texture_views": solid_texture_views()}
    if SNAPSHOT:
        rep["snapshot"] = snapshot(STATE)
    return rep


if __name__ == "__main__":
    REPORT = main()
