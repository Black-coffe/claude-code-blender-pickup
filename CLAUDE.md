# pickup-4x4: game-ready destructible 4x4 pickup, built entirely from code

## Rules

1. **No hand-made vertices.** Every piece of geometry is produced by a script. No manual
   modelling in the Blender UI, no hard-coded vertex lists typed in by hand; geometry is
   derived procedurally from parameters in `contract.yaml`.
2. **One build script per part, in `parts/`.** e.g. `parts/chassis.py`, `parts/cab.py`,
   `parts/bed.py`, `parts/wheel.py`. A script builds exactly one part and nothing else.
3. **Deterministic.** Every script sets a fixed seed (from `contract.yaml`) for any
   randomness (fracture patterns, noise, scatter). Same inputs give the same output, every run.
4. **Rebuildable from an empty scene.** Each part script must run against an empty scene and
   produce its part completely, without relying on objects made by other scripts or by hand.
   Re-running a script replaces its part rather than duplicating it.
5. **All numbers live in `contract.yaml`.** Dimensions, counts, seeds, LOD ratios, fracture
   settings and material values are read from `contract.yaml`. No magic numbers in `parts/`.

6. **The contract wins.** Concept art (`concept/`) is a mood reference only; see
   `concept/README.md` for what is taken from it. Never take a size or proportion from it.

## Blender access

- Blender is driven through the Blender MCP connector (127.0.0.1:9876).
- Blender runs under a separate Windows user (`blenderlab`). In this project it can write
  **only** to `out/` and `render/`; everything else here is read-only for it. The rest of
  `D:\` and `E:\` is closed. Do not try to work around that isolation.
- Non-part scripts (rendering, measuring) live in `tools/`; their numbers live in `contract.yaml` too.

## Secrets and paid APIs

- `OPENAI_API_KEY` is in the host environment (not Blender's). Use it from host scripts only;
  never print, log, echo or write it to a file.
- Log every paid API call with its cost in `costs.md`. Ask the user before exceeding a step's budget.
- **Run part scripts from disk**, never by pasting their text into the connector:
  `exec(compile(open(p).read(), p, "exec"), {"__name__": "__main__", "__file__": p})`
  with `p = r"D:\BlenderLab\pickup-4x4\parts\<part>.py"`.
- Blender's Python has no PyYAML: scripts load `contract.yaml` with `parts/_contract.py`
  (a small YAML-subset loader: nested maps, numbers, strings, bools, inline lists).

## Parts, checks, rebuild

- A part script may build mirrored instances of one part (left/right doors, fenders) and a
  set of like pieces (armour plates); nothing else. Shared code lives in `parts/_*.py`
  (`_contract`, `_layout` = all stations, `_mesh` = quad builders, `_door`); those build nothing.
- Every part mesh is a closed, quad-only solid, parented to an attach-point empty
  (`kind` = hinge | bolt, local Z = hinge axis / bolt line, `mounts_on` = what it attaches to).
- Damage states: every part in `damage.parts` builds `<name>` (intact, visible), `<name>_dented`
  and `<name>_broken` (hidden) on one attach point, via `parts/_damage.py` (damage goes on the
  open skin before it is thickened). Glass (`parts/glass.py`): intact pane + one object per
  Voronoi shard on the pane's mount. LOD0 and `tri_budget` count intact meshes only.
- Physics proof: `checks/physics_test.py` (own scene, removed afterwards unless KEEP = True)
  must be green after a full build.
- UVs: `_mesh.make_mesh` unwraps every mesh with `parts/_uv.py` (seams on hard edges and chamfer
  middle lines, hidden cuts for tubes/rings, angle-based unwrap, islands that still fold are
  split and redone, every island at `uv.texel_density`, skyline-packed into the smallest
  `uv.texture_sizes` square; the mesh's `uv_texture_px` stores it). `checks/uv_check.py` must be
  green after a build. `tools/uv_checker.py` shows a density checker in the viewport
  (`APPLY = False` removes it; `SNAPSHOT = True` writes `render/uv_checker.png`).
- Textures (contract `textures`; no AI images): `tools/texsets.py` holds the sets, the atlas
  (each mesh's `uv_texture_px` square in 4096 px UDIM tiles, `BakeUV` layer, so 480 px/m holds),
  the damage masks (from `damage_sites`, which `_damage.build_states` stores on damaged meshes) and
  the procedural materials. `tools/bake_textures.py` (MODE start / status / preview; JOBS rebakes only listed tiles) saves
  `out/bake/scene.blend` and runs `tools/bake_job.py` in background Blender processes; they write
  `out/bake/textures/`. Blender cannot write `textures/`: the host copies `out/bake/textures/*`
  there. `tools/apply_textures.py` puts the baked sets on (STATE = intact | dented | broken; build_all
  runs it when `textures.apply_on_build`), and `checks/texture_check.py` must then be green.
- Rig and animation (contract `steering`, `motion`): `tools/vehicle_rig.py` (build_all runs it after
  the parts; rerun it after rebuilding a single part) parents every attach empty by its `mounts_on`
  under `truck_root` (drive motion) / `truck_sprung` (pitch), keeps each rest pose in `rest_world`,
  and builds one slotted action per motion: `<door>_open/_close`, `tailgate_open/_close`, `drive`,
  `brake`, `steer_left/_right` (left = towards the _L side, -X). Actions stay unassigned (rest pose);
  MODE "rest" restores it. The front tubs are sized for the tyre swept over the steering range
  (`_layout.steer_sweep`); door rear faces are arcs about their hinges (`_door.shut_face`).
  `checks/motion_check.py` (every frame of every action: door swing, tyre and tub clearance,
  rolling without slip) must be green. `tools/playblast.py` MODE render writes
  `render/motion_<action>.mp4`, MODE live plays the same shots in the live window.
- LODs (contract `lod`): `tools/build_lods.py` (build_all runs it last; rerun it after rebuilding a
  part or re-applying textures) decimates every part mesh of every damage state into LOD1-LOD3
  (`<object>_LOD<k>`, same attach empty and transform, collections `lod1..3` under `lod`, excluded
  from the view layer), one collapse ratio per state so each state's total lands on `lod.ratio`
  (LOD BakeUV clamped to its LOD0 bounds);
  shells squashed flat are dropped. `checks/lod_check.py` must be green: LOD0 of every damage state inside `mesh_check.lod0_total` (writes out/lod_budget.md,
  the per-part table). `tools/lod_show.py` shows the levels beside LOD0 in the live window
  (collection instances; APPLY = False removes them). Shared helpers: `tools/lodsets.py`.
- FBX: `tools/export_fbx.py` writes out/fbx/pickup_4x4.fbx (empties + all meshes, LOD0 named
  `_LOD0`) and one `pickup_4x4@<action>.fbx` per action (Blender's exporter cannot keep a
  multi-object action as one named take in a shared file). `checks/fbx_roundtrip.py` imports them
  into a temporary scene, compares with the live scene and must be green.
- Damage geometry (`parts/_damage.py`, contract `damage`): dents are real displacement (elliptical,
  bell/cone profile); broken adds `broken_dents` and holes whose torn edge curls inward as petals
  (`lip_*`) and thins to `lip_thickness` at the rim (doors and bed sides taper along their slab).
  Armour plates and the skin under them share impact sites (`impact_sites`), so a dented plate
  covers a dented panel. After the tear, `_untangle` pulls any kept quad that bow-ties or folds
  past `tear_max_fold_deg` back towards its pre-tear shape (UV stretch, bevel). Door damage stays
  off the shut edges (`door.damage_edge`), fender damage off its outline (arch vs tyre).
- Doors carry their door card (armrest, map pocket, speaker, inner release lever; interior material)
  and the exterior pull handle (stands through the armour plate) in the door mesh, so both swing with
  the door; damaged states push the card in behind the dented skin (ray probes in `_door.door`). The tailgate
  carries its latch. Damage sites keep off handles and latches (`_damage.keepout`; armour plates too).
- Interior (`parts/interior.py`): seats, bench, dash with cluster, steering, console, pedals; its dash
  and seats leave room for the door cards even when a door is fully crushed (`_door.card_reach`).
- Glass: Solid view ignores texture alpha, so `apply_textures` gives the glass set's baked material
  the viewport colour `textures.viewport_color` (alpha < 1): see-through in the live window.
- Partial rebakes: `tools/tile_state.py` MODE save records what every baked tile was baked from
  (run it while the scene matches textures/; it hashes geometry, UVs, materials and their contract
  `textures.surfaces`); after edits MODE diff returns the JOBS for
  `tools/bake_textures.py`. A part rebuilt in a live scene can only be baked after a full build_all
  (shared fixes in `_mesh` change other parts too).
- `tools/detail_views.py`: fixed before/after views (contract `detail_views`; a view with `action`/`frame`
  poses the rig, e.g. `cockpit` with the driver door open; MODE rest restores the rest pose); SNAPSHOT = "<tag>"
  writes render/detail_<view>_<tag>.png, MODE compare joins before|after into render/detail_<view>.png.
- Blind panel review (contract `review`, rubric included): `tools/review_renders.py` (Blender) renders
  ours in all three states, the blockout (known-bad) and the CC0 reference in `refs/` (known-good) from
  `review.views` to `render/review/`; `tools/review_panel.py` (host: blind / trial / run / report) copies them
  under random ids to `../review_blind/<id>/` (outside the project, so judges see no project context), runs
  each judge as a fresh `claude -p --output-format json --restricted --tools Read` call with the prompt on
  stdin (as an argument, claude.cmd cuts it at the first newline), logs `total_cost_usd` in `costs.md`, and
  writes the key, raw replies, scores and report to `review/` (tracked).
- Destruction clip (contract `clip`): `tools/destruction_clip.py` MODE build makes its own scene from the
  built truck (linked copies parented to one free ACTIVE compound body whose children are the parts' LOD2
  meshes, body shell left out; four wheels on GENERIC_SPRING joints; the simulation starts `truck.settle_s`
  before the clip so the body settles out of shot), bakes the Bullet simulation and checks it
  (out/clip/clip_report.json `green`: every hit on time, shattered panes shed shards, the torn door lands
  away from the truck, the heavy hit slides and rocks the truck without turning it over and breaks at
  least one part, nothing below the floor or non-finite), saves out/clip/clip.blend and removes the
  scene (KEEP = True leaves it). Nothing that breaks is keyframed: every pane's shards hang on breakable
  FIXED joints, the door on one breakable joint, the heavy hit is a wrecking ball on a HINGE joint;
  projectiles are driven only until release (Blender has no initial velocity); panels swap to their
  prepared states at the contact frames the bake reports, the parts the ball reaches by distance from
  its contact point (only visibility is keyed). Environment: CC0 Poly Haven HDRI + ground scan,
  fetched by the host with `tools/fetch_env.py` into `assets/env/` (not tracked). The blast that tears the door off is a
  kinematic plate on the door's collision layer (a force field pushed 0.3 kg shards as hard as the door).
  MODE render starts `tools/clip_job.py` in one background Blender (Cycles, OptiX, resumable PNG frames in
  out/clip/frames, then render/destruction_clip.mp4); MODE status shows progress. Run it after a full
  build; the live scene is left as it was.
- Homework kit (`homework/`, for viewers, self-contained): its own `contract.yaml`, `lib/` (copies of
  `parts/_contract`, `_mesh`, `_uv`, `_damage`; attach size under `attach`), `objects/example_door.py`, and
  `check.py`, one command on CPU only (`blender --factory-startup --background --python check.py --
  objects/<name>.py`): rules, build/rebuild, mesh, uv, damage, 3D Voronoi fracture, Bullet physics. Test it
  from a copy in `out/scratch/` (Blender cannot write `homework/report/`), launched from the live session as
  a background process with an empty `BLENDER_USER_RESOURCES`. `prompts/PROMPTS.md` holds the step briefs.
- The live window stays in Solid view (Color: Texture). Never switch it to Material Preview /
  EEVEE (the window went black); anything that needs EEVEE or Cycles renders offscreen to a file.
- Meshes are written in canonical element order (`_mesh.canonical_mesh`): `bmesh.ops.solidify`
  does not keep face order stable between runs, so never skip it.
- After building a part, run `checks/mesh_check.py` (set `PARTS = ["<part>"]`); it must be green.
- Full rebuild proof: `tools/rebuild_check.py` (backs up to `out/live_backup.blend`, empties the
  session, runs `tools/build_all.py`, compares fingerprints). The background-Blender CLI tool
  times out here, so the empty scene is made in the live session.

## Conventions

- Units: metres. Up = +Z, forward = -Y (Blender front view shows the truck's nose).
- Origin: on the ground, midway between the axles, on the centreline.
- Each part lives in its own collection, named after the script; a rerun deletes and rebuilds it.
