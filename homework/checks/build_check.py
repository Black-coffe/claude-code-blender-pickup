"""Build the object twice and check what the script made.

  empty_scene   the first build runs in an empty scene (factory startup, everything removed)
  rerun         the second build replaces the first: same objects, same meshes, nothing duplicated
  deterministic both builds give the same fingerprint (geometry, UVs, transforms, properties)
  only_its_own  the script made nothing outside its collection (one script = one object)
  structure     collection <name>; one attach empty (kind hinge | bolt, mounts_on, states =
                intact,dented,broken); meshes <name>, <name>_dented, <name>_broken parented to it,
                each with its "state" property; dented and broken hidden, intact visible; every
                mesh's origin is the attach point (identity parent inverse)
"""
import bpy

from common import fingerprint, identity


def empty_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights,
                  bpy.data.actions):
        for d in list(block):
            block.remove(d)


def run_script(script):
    code = compile(open(script, encoding="utf-8").read(), script, "exec")
    exec(code, {"__name__": "__main__", "__file__": script})


def counts():
    return {"objects": len(bpy.data.objects), "meshes": len(bpy.data.meshes),
            "collections": len(bpy.data.collections), "materials": len(bpy.data.materials)}


def structure(name, states):
    out, problems = {}, []
    coll = bpy.data.collections.get(name)
    if coll is None:
        return {"green": False, "problems": [f"no collection named {name!r}"]}
    emps = [o for o in coll.objects if o.type == "EMPTY" and o.get("kind") in ("hinge", "bolt")]
    if len(emps) != 1:
        problems.append(f"{len(emps)} attach empties (kind hinge | bolt); want 1")
    emp = emps[0] if emps else None
    if emp is not None:
        if not emp.get("mounts_on"):
            problems.append(f"{emp.name}: no mounts_on property")
        if emp.get("states") != ",".join(states):
            problems.append(f"{emp.name}: states = {emp.get('states')!r}; want {','.join(states)!r}")
        out["attach"] = {"name": emp.name, "kind": emp.get("kind"), "mounts_on": emp.get("mounts_on"),
                         "location": [round(c, 4) for c in emp.matrix_world.translation]}
    want = {s: (name if s == "intact" else f"{name}_{s}") for s in states}
    for s, oname in want.items():
        ob = coll.objects.get(oname)
        if ob is None or ob.type != "MESH":
            problems.append(f"mesh {oname!r} missing")
            continue
        if ob.parent is not emp:
            problems.append(f"{oname}: not parented to the attach empty")
        if not identity(ob.matrix_parent_inverse) or not identity(ob.matrix_basis):
            problems.append(f"{oname}: origin is not the attach point")
        if ob.get("state") != s:
            problems.append(f"{oname}: state = {ob.get('state')!r}; want {s!r}")
        if s == "intact" and (ob.hide_render or ob.hide_viewport):
            problems.append(f"{oname}: hidden; the intact state must be visible")
        if s != "intact" and not (ob.hide_render and ob.hide_viewport):
            problems.append(f"{oname}: visible; damage states start hidden")
    extra = [o.name for o in coll.objects if o.type == "MESH" and o.name not in want.values()]
    if extra:
        out["extra_meshes"] = extra   # allowed (a set of like pieces), listed for the reader
    out["problems"] = problems
    out["green"] = not problems
    return out


def run(script, name, states):
    empty_scene()
    before = counts()
    run_script(script)
    coll = bpy.data.collections.get(name)
    first = counts()
    fp1 = fingerprint(coll.all_objects) if coll else None
    outside = [o.name for o in bpy.data.objects if not coll or o.name not in coll.all_objects]
    run_script(script)
    coll = bpy.data.collections.get(name)
    second = counts()
    fp2 = fingerprint(coll.all_objects) if coll else None
    st = structure(name, states)
    r = {
        "empty_scene": before["objects"] == 0 and before["meshes"] == 0,
        "rerun_replaces": first == second,
        "deterministic": fp1 is not None and fp1 == fp2,
        "only_its_own": not outside,
        "counts": second, "fingerprint": fp2[:16] if fp2 else None,
        "outside_collection": outside, "structure": st,
    }
    r["green"] = all((r["empty_scene"], r["rerun_replaces"], r["deterministic"], r["only_its_own"], st["green"]))
    return r
