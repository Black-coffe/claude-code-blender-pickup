# Homework: one destructible object, built from code

In the video we built a game-ready, destructible 4x4 pickup in Blender without modelling a single
vertex by hand: every part is a Python script, every number lives in one contract file, and
scripts check the result. This folder is that workflow cut down to one object, for you.

**Your task:** build one object of your own, a **door**, a **barrel** or a **crate**, with three
damage states (intact, dented, broken). Then run **one command** that checks it. When it prints
`ALL GREEN`, you are done.

Everything runs on the CPU in background Blender: no Cycles, no EEVEE, no GPU, no add-ons.

## What you need

- **Blender 5.1** (tested on 5.1.1 with factory settings), from blender.org. Nothing else: no pip
  packages, no add-ons. The check uses only what ships with Blender (Python, bmesh, Bullet physics,
  numpy).
- A terminal. Run every command from this `homework/` folder.

## The one command

```sh
blender --factory-startup --background --python check.py -- objects/example_door.py
```

`blender` is the Blender executable. If it is not on your PATH, give its full path:

| System  | Command |
|---------|---------|
| Windows | `"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" --factory-startup --background --python check.py -- objects/example_door.py` |
| macOS   | `/Applications/Blender.app/Contents/MacOS/Blender --factory-startup --background --python check.py -- objects/example_door.py` |
| Linux   | `blender --factory-startup --background --python check.py -- objects/example_door.py` |

`--factory-startup` ignores your own preferences and add-ons, so you get the same result as everyone
else. The run takes a few seconds. This is the example door on a clean Blender 5.1.1:

```text
homework check: example_door  (Blender 5.1.1, factory startup True, background True, CPU only)

  rules     GREEN  objects.example_door; 0 problems
  build     GREEN  empty scene True, rerun replaces True, deterministic True, one object True, structure ok
  mesh      GREEN  intact 1540/2500 tris, dented 1968/4500 tris, broken 1956/4500 tris
  uv        GREEN  intact 1024 px, 52 islands, stretch p99 1.0327, dented 1024 px, 62 islands, stretch p99 1.0448, broken 1024 px, 66 islands, stretch p99 1.1039
  damage    GREEN  dented 0.0351 m deep (mean 0.00127); broken 0.0421 m (mean 0.00213), torn True, volume -15.1%
  fracture  GREEN  24 shards, open edges 0, volume error 0.00%, deterministic True
  physics   GREEN  holds True (0.0002 m), came off 6/24, lowest z -0.0033, travel 2.714 m, end speed 0.022 m/s

ALL GREEN  (3.1 s)
```

The exit code is 0 when everything is green and 1 otherwise. The full report goes to
`report/<name>.json` and `report/<name>.md`.

Options go after the script path:
- `--save` also writes `report/<name>.blend`. Open it to look at your three states and the physics
  set-up; scrub the timeline to replay the hit.
- `--out DIR` writes the report somewhere else.

The check empties the scene it runs in, so it refuses to run inside a Blender window. Use the command above.

## Your homework, step by step

1. **Pick your object:** door, barrel or crate. Give it a file name, e.g. `oil_barrel`. That name
   is used everywhere: script, collection, objects and contract section.
2. **Numbers first.** Add a section `objects.oil_barrel` at the end of `contract.yaml`, with every size,
   count and colour your script will need, plus `mounts_on`, `tri_budget` and `tri_budget_damaged`
   (copy `example_door` as a start). Comment where each number comes from.
3. **Write `objects/oil_barrel.py`.** Start from a copy of `objects/example_door.py`. Build the
   shape with `lib/_mesh.py` and damage it with `lib/_damage.py`. The rules are below.
4. **Look at it.** In Blender's Scripting workspace, run your script from disk (it only replaces its
   own collection):
   ```python
   p = r"C:\path\to\homework\objects\oil_barrel.py"
   exec(compile(open(p).read(), p, "exec"), {"__name__": "__main__", "__file__": p})
   ```
   The dented and broken states start hidden. Unhide them in the Outliner.
5. **Check it:** `blender --factory-startup --background --python check.py -- objects/oil_barrel.py`
6. **Red?** Read the line, open `report/oil_barrel.json` for the details, fix the **object**, run
   again. Do not edit the checks or loosen their thresholds to get green: that is the one thing the
   homework is not about.

## The rules (what the check enforces)

These are the rules the truck was built under, unchanged:

1. **No hand-made vertices.** Geometry comes from parameters through code: no modelling in the UI,
   no vertex lists typed in.
2. **One script, one object.** `objects/<name>.py` builds exactly one object (mirrored instances or a
   set of like pieces are fine) into one collection named `<name>`, and nothing else.
3. **Deterministic.** Any randomness uses `random.Random(seed)` with a seed from the contract, never
   the global `random.random()`. The same script gives the same object on every run and machine.
4. **Rebuildable from an empty scene.** The script needs nothing else in the scene. Running it again
   replaces its object instead of duplicating it.
5. **All numbers live in `contract.yaml`.** The script may type only `0, 1, 2, 0.5`
   (`checks.literals_allowed`; a minus sign is fine). Every other number goes in the contract.

And the shape of the result:

- One **attach empty** (`kind` = `hinge` or `bolt`, local Z = the hinge axis or bolt line, a
  `mounts_on` property and `states` = `intact,dented,broken`). Every mesh is parented to it, with its
  origin at the attach point.
- Three meshes on it: `<name>` (intact, visible), `<name>_dented` and `<name>_broken` (hidden), each
  with a `state` property. `lib/_damage.build_states` does all of this for you.
- Every mesh is a **closed, all-quad solid**: no holes, no triangles or n-gons, no flipped faces.
  Each mesh is UV-unwrapped at 480 px/m; `lib/_mesh.make_mesh` does that.
- `mounts_on: ground` for things that stand on the floor (barrel, crate). Anything else (`frame`,
  `wall`, ...) hangs from its attach line, like the door on its hinge. The physics test anchors the
  object accordingly.

## What each check does

| Check | What it proves | Main thresholds (`contract.yaml`) |
|-------|----------------|-----------------------------------|
| rules | contract section exists, no stray numbers, no typed-in vertex lists, no unseeded random | `checks.literals_allowed` |
| build | builds in an empty scene; a second run replaces it with an identical result (fingerprint of geometry, UVs, transforms); one collection; attach empty and three states | none |
| mesh | closed, manifold, all quads, no flipped, loose or degenerate elements, triangle budget | `objects.<name>.tri_budget`, `tri_budget_damaged` |
| uv | every state unwrapped: no overlaps or flips, hard edges are seams, texel density and stretch within limits | `uv.*` |
| damage | dented is really displaced, not painted; broken is torn (a hole, or lost volume) and deformed more than dented; nothing swells | `checks.dent_min`, `torn_volume_loss`, `volume_gain_max`, `deviation_max` |
| fracture | our own 3D Voronoi fracture of the intact mesh (no Cell Fracture add-on): closed shards that together keep the volume; deterministic | `fracture.*` |
| physics | Bullet rigid bodies: the shards on breakable joints hold the object's weight, a projectile breaks pieces off, nothing sinks through the floor or flies away, everything comes to rest | `physics.*` |

Each check file in `checks/` starts with an exact description of what it measures.

## What is in this folder

```text
homework/
  README.md            this file
  check.py             the one command: runs every check, prints the table, writes report/
  contract.yaml        every number: shared settings, check thresholds, one section per object
  objects/
    example_door.py    the example: a car door with a window, a handle and three damage states
  lib/                 copied from the truck's parts/ (builds nothing on its own)
    _contract.py       contract loader (Blender has no PyYAML); for_object() merges per-object overrides
    _mesh.py           quad builders: grid, loft, box, box_grid, obox, tube, ring_sweep, revolve, ...;
                       Shell (solidify, thicken_along); make_mesh (chamfer, UVs, canonical order)
    _damage.py         dents, torn holes with curled lips, keep-out zones; build_states
    _uv.py             the unwrap: seams, angle-based unwrap, texel density, packing
  checks/              rules, build, mesh, uv, damage, fracture, physics
  prompts/PROMPTS.md   the prompts we used for the truck, and a starter prompt for yours
```

## Hints for a barrel or a crate

- **Damage needs an open skin.** `_damage.skin()` dents and tears a surface before it is thickened
  (`Shell.thicken_along` for a flat slab, `Shell.solidify` for a curved one). Build the barrel wall as an
  open quad grid wrapped around the axis (a row that repeats its first point closes the loop; see
  `_mesh.grid`), damage it, then solidify it. Add the lids and rings as their own shells.
- **Damage comes from one direction.** `_damage.skin(..., outward, ...)` pushes dents along one inward
  normal. On a barrel, pick the side that takes the hit, e.g. `(1, 0, 0)`, and keep the sites on that
  side with `where=`.
- **Crate:** `_damage.damaged_box()` gives a closed beam with a dented, torn, hollowed broken state
  (finish it with `bevel=False`). Planks are boxes (`_mesh.box`, `_mesh.obox`); damage the planks
  that face the hit.
- **Your own damage settings:** any key of the shared sections (`damage`, `finish`, `uv`, `fracture`,
  `physics`) can be overridden inside your object's section, e.g.
  `objects.oil_barrel.damage.dent_radius`. A small object wants smaller dents. Change the shared
  sections and you change them for everyone.
- **Triangle budgets:** the damaged states are meshed finer (`damage.edge_scale`) and gain torn rims, so
  they need more triangles than the intact state: about 1.3 times for the example door, far more for a
  plain box that is gridded only once it is damaged. Run the check once and set the budgets with some room.

## Common reds

| Red | Usually means |
|-----|---------------|
| rules: `line 40: 0.35` | a number typed in the script: move it to your contract section |
| build: deterministic False | something random without a seed, or iteration over a `set` of geometry |
| build: rerun replaces False | the script does not start with `_mesh.reset_collection(NAME)`, or it makes data outside its collection |
| mesh: non_manifold_edges | an open surface that was never thickened, or two shells sharing an edge |
| mesh: ngons / tri_faces | a cap or fill that is not split into quads; a bevel with 1 or 3 segments |
| damage: dented ... deep < 0.02 | the damage sites missed the skin (check `where=`) or the mask is zero everywhere |
| damage: torn False | no hole fitted: `damage.hole_radius` is too large for your panel |
| fracture: open edges | the intact mesh is not closed (the mesh check is red too) |
| physics: holds False | anchors missing: `mounts_on` does not match how the object really hangs or stands |

## Where this comes from

The truck project's `contract.yaml` and `parts/_*.py` are the source of `contract.yaml` and `lib/`
here. The check scripts are the truck's `checks/mesh_check.py` and `checks/uv_check.py` per object,
plus the damage, fracture and physics tests written for this kit. The truck's own fracture was 2D (glass
panes); a whole object needs 3D cells. `prompts/PROMPTS.md` lists the step briefs that built the
truck, in order.
