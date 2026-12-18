# Prompts

Three kinds of prompt built the pickup-4x4 truck that this kit comes from:

1. **The step briefs**: what we typed into Claude Code, step by step, verbatim. Each step's main brief ends
   with a "Done =" line: what has to be true, and shown, before the step counts as finished.
2. **The concept-art prompt** (step 3): the only paid API call. It produced a mood reference, never a size.
3. **The blind judge prompt** (step 9): three models scored renders without knowing which one was ours.

At the end there is a **starter prompt for your homework**.

## 1. The step briefs

Short follow-ups that only said "commit it" are left out. Paths are from our machine
(`D:\BlenderLab`); Blender ran as a separate Windows user that could write only to `out/` and `render/`.

### Step 1: project set-up and the Blender connection

```text
We are building a game-ready, destructible 4x4 pickup in Blender, and you will write every piece of it as code. Blender is open and its official MCP connector is listening on 127.0.0.1:9876; it runs under a separate Windows user that cannot read my projects or keys.

First, set up the project:
1. Write CLAUDE.md with the rules: no hand-made vertices, one build script per part in parts/, every script is deterministic (fixed seed) and can rebuild its part from an empty scene, all numbers live in contract.yaml.
2. Connect to Blender through the connector and report its version and what is in the scene.
3. Prove the isolation: from inside Blender, try to list D:\ and E:\ and show me the error.

Done = CLAUDE.md exists, Blender answered, both listings are denied. Show me the evidence, not a summary.
```

### Step 2: references and a skeleton in numbers

```text
One correction first: Blender can read and write its own workspace D:\BlenderLab, and this project lives there. Only the rest of D:\ and E:\ is closed. So run the part scripts from disk, do not paste them as text.

Step 2: references and a skeleton in numbers.
1. Collect 12-20 photo references of real 4x4 pickups, armour plates, rust and damaged cars. Only as guidance: save source URL and license for each in refs/refs.md, do not download anything without a clear license.
2. Our truck is fictional, post-apocalyptic. Put its key dimensions in contract.yaml: wheelbase, track, wheel diameter, overall length, width, height, ground clearance. Pick values inside the range of real mid-size pickups and cite which references they came from.
3. Write parts/blockout.py that builds a grey blockout from contract.yaml and run it in the open Blender.

Done = refs.md with sources and licenses, contract.yaml with cited numbers, the blockout visible in Blender. Prove it with a viewport screenshot and the measured bounding box versus the contract.
```

### Step 3: concept art over the blockout (paid image API, budgeted)

```text
Access update: Blender can now write only to out/ and render/ in this project; everything else here is read-only for it. The OpenAI key is in the environment as OPENAI_API_KEY: use it, never print it.

Step 3: concept art drawn over our blockout, not from scratch.
1. Render the blockout from the side, front and 3/4.
2. Send the side render to the OpenAI image API in edit mode with a prompt for a rugged post-apocalyptic 4x4 pickup: scrap armour plates, roof rack, bull bar, rust, faded paint. Budget for this step: $15 total, log every call with its cost in costs.md.
3. Measure proportions on the result (wheel diameter, wheelbase, cab height relative to length) and compare with the blockout in percent.
4. If anything drifts more than 5 %, say so and retry once with a stricter prompt.

Done = concept images in concept/, a table of proportions blockout vs concept with the drift in %, costs.md. Ask me before spending more than the budget.
```

### Step 3, follow-up: the contract wins over the concept

```text
No more calls. The concept is a mood reference, not a drawing to copy: the contract wins every time the two disagree. Write concept/README.md with two short lists from side_v2: what we take (bull bar, roof rack, armour plates, rust and paint) and what we ignore (any size or proportion). Add the bull bar and rear light cage lengths to contract.yaml as their own parts, so the overall length grows on purpose, not by drift.
```

### Step 4: hard-surface modelling with clean topology

```text
Step 4, the first fear: hard-surface modelling with clean topology.
Using contract.yaml and concept/ as reference, build the body and the detachable parts (doors, hood, tailgate, fenders, bumpers, armour plates). One script per part in parts/, each part has its own attach point (an empty at the hinge or bolt line). Quads where the surface is visible, no n-gons on curved panels, consistent edge flow around openings.

After each part: run it in Blender, then run checks/mesh_check.py (write it) for non-manifold edges, n-gons, flipped normals, loose vertices and triangle count per part.

Done = all body parts built from scripts, a full rebuild from an empty scene matches the live scene, mesh_check is green. Show the report and a wireframe screenshot.
```

### Step 4, second pass: from toy to game asset

```text
Honest look at the screenshot: it is clean, but it reads like a toy. Flat slabs, razor-sharp edges, cylinder wheels, an open nose. Nobody would ship this in a game. Second pass, same rules (scripts only, contract numbers, mesh_check green, rebuild matches):
1. Edges: chamfers or support loops on every visible hard edge, so highlights catch them. Panels get a slight crown, not dead flat.
2. Wheels: tyre with sidewall profile and tread blocks, steel rim with holes and lug nuts, brake disc behind. Write parts/wheel.py and use it four times.
3. Front: grille, headlights and indicators, radiator panel; windshield and window frames with a glass slot (glass itself comes in step 5).
4. Underside and inside, low detail but present: chassis rails, axles, fuel tank, exhaust; seats and dashboard as simple blocks.
5. Bull bar, rear light cage and roof rack from contract.yaml addons as their own parts.
Budget: LOD0 80-120k triangles for the whole truck; put per-part budgets in contract.yaml before modelling. Done = mesh_check green, rebuild matches, a before/after screenshot pair from the same 3/4 camera, and the triangle table.
```

### Step 5: glass and destruction (three states, fracture, physics test)

```text
First, the width you flagged: push the fender flare out so the body is back within 1 mm of the contract width. The contract tolerance is not negotiable.

Step 5, the second fear: glass and destruction.
1. Every body panel gets three states as separate meshes: intact, dented, broken (holes, torn edges). Same attach point for all three.
2. Pre-fracture every window into shards with your own fracture script (Cell Fracture is not available, write it).
3. Write checks/physics_test.py: hit the truck with rigid-body projectiles and one heavy impact, simulate 90 frames, then check that shards fall, nothing goes through the floor, nothing flies further than 3 m, no NaN transforms.

If the physics fails, show me the failing report first, then fix it. Done = three states for every panel, fractured glass, physics_test green, and a short summary of what broke and how you fixed it.
```

### Step 6: UV unwrapping

```text
First, the hole you flagged: the rear tyre shows through the bed floor. Add wheel housings (wheel tubs) in the bed for all three damage states, with clearance from contract.yaml, then re-run mesh_check, rebuild_check and physics_test.

Step 6, the third fear: UV unwrapping.
Unwrap every part with a script: seams along hard edges and hidden lines, no overlaps, consistent texel density across the truck (target from contract.yaml). Write checks/uv_check.py for overlaps, out-of-bounds islands, texel density spread and stretch.

Done = uv_check green and a checker texture on the whole truck in the viewport. Show the report and the screenshot.
```

### Step 7: textures and baking

```text
First, the thing you flagged: the front tyres cut into the engine-bay side walls. Fix it the same way as the rear (30 mm clearance, all three damage states), then re-run mesh_check, rebuild_check and physics_test.
Also: keep the live Blender window in Solid mode. Last time Material Preview on EEVEE turned the whole window black. To show textures live, use Solid with Color set to Texture; anything that needs EEVEE, render offscreen to a file.

Step 7, the fourth fear: textures and baking.
AI images are not used as textures. Build procedural materials (painted steel, rust, bare metal, rubber, glass, decals) with damage masks that follow the three panel states. Bake to 4K texture sets: body, interior, wheels and underside, glass and decals. Run bakes in background Blender processes in parallel while you keep working in the live window.

Done = baked sets in textures/, the truck in the viewport with baked materials in all three damage states, a checks/texture_check.py report (resolution, missing maps, texel density). Show it.
```

### Step 7, follow-up: a shared GPU

```text
Don't list other programs: the GPU is shared with other apps on this machine, outside this project. Treat it as a busy GPU. Bake with one worker, keep the cheaper normal path if it holds up, and continue the step.
```

### Step 7, follow-up: show it live before the commit

```text
Before the commit: show the textured truck in the live Blender window. Switch intact, dented, broken, a few seconds each, and turn the view around the truck so the rust, decals and armour plates are visible. Solid mode with Texture colour, as before. Then commit.
```

### Step 7b: doors, driving, braking, steering as game actions

```text
New step, the truck has to move like a game vehicle.
1. Doors: every door that opens on the real truck (all cab doors and the tailgate) becomes its own part with the pivot on its hinge line. Animate open and close for each, with a hinge limit from contract.yaml. Check the swing: no door may cut into the fender, the body or the armour plate at any frame.
2. Driving: wheels roll with rotation tied to distance (angle = distance / tyre radius, no sliding), the truck moves forward.
3. Braking: wheels stop over a short distance, the body pitches forward on the suspension and settles.
4. Steering: front wheels turn left and right around the kingpin up to the lock angle in contract.yaml, the truck follows a curve. Check that a fully turned tyre keeps the 30 mm clearance in the wheel tub.
Each one is a separate named action, so a game engine can play them one by one. Scripts only, the rebuild must still match, all checks green.
Play each animation in the live Blender window, Solid with Texture colour. Done = the actions table (name, frames, what moves), the clearance numbers for doors and steered wheels, and short playblasts in render/.
```

### Step 8: polygon budget, LODs and FBX

```text
Step 8, the fifth fear: polygon budget and LODs.
Count triangles per part and for the whole truck in each damage state. Build LOD1-LOD3 with scripts. Budget from contract.yaml: 80-120k triangles for LOD0, then about 50 %, 25 % and 10 %. Export FBX with the animation actions from the previous step and re-import it to check that nothing was lost, actions included.
Show each LOD in the live Blender window (Solid, Texture colour) next to LOD0 as you build it.

Done = a budget table per part and per LOD, FBX round trip green. Compare LOD0 with published triangle counts of cars from released games and give sources.
```

### Step 8b: third detail pass

```text
Honest look at the renders: the checks are green, but up close it still doesn't read as a real vehicle. Third detail pass, same rules (scripts only, contract numbers first, all checks green, rebuild matches):
1. Glass: transparent with a slight tint, so the cabin is visible through it, in every damage state; cracked glass stays readable.
2. Cabin: a believable interior: dashboard with instrument cluster, steering wheel and column, front seats and rear bench with real shapes, door cards, gear lever, pedals.
3. Doors: an exterior handle on every door and a latch on the tailgate, so it is clear how they open; inner handles too. Handles move with their doors, motion_check stays green.
4. Wheels: real tyres: sidewall profile, an off-road tread with blocks and grooves in the geometry, bead and rim lip; rim with holes, lug nuts and a valve. They must read as wheels from a 3/4 view.
Update per-part triangle budgets in contract.yaml before modelling and keep LOD0 within 80-120k. Rebake only the tiles that changed. Then re-run the LOD build, the budget table and the FBX round trip from the previous step on the new model.
Show before/after in the live Blender window from the same 3/4 view, plus close-ups of a wheel, a door handle and the cabin through the glass. Solid mode, or an offscreen render if Solid can't show the tint.
```

### Step 8b, follow-up: the cockpit view

```text
Wheels, glass and handles read well now. The cabin doesn't yet: through the windscreen I can make out the seats, but not the dashboard, the cluster or the steering wheel. Add one more view to detail_views: front driver door open (use the door-open action), camera at the opening looking across the dash, so the cluster, wheel, seats, gear lever and the door card all read. If something looks wrong up close, fix it first, same rules. Show it in the live window, then commit it all with the detail renders and textures.
```

### Step 8b, follow-up: the budget holds in every damage state

```text
The cockpit reads now. One thing I can't accept: the 80-120k LOD0 range has to hold for every damage state, not only the intact truck. In the game the dented and broken trucks replace the intact one in the same busy scene, so their 126k and 130k are over budget. Bring the dented and broken LOD0 under 120k without losing what we just added (handles, door cards, cabin, tread): look first at where the damage adds triangles, fix it in the scripts, rebuild, re-run the LOD check, the budget table and the FBX round trip, and make lod_check fail if any state's LOD0 is over the range. Show the new per-state table, then commit.
```

### Step 9: a blind panel review

```text
Step 9: you do not accept your own work.
Render our truck from the control angles in all three states. Mix the renders, unlabeled, with one known-bad and one known-good reference model. Ask three models (Fable, Opus, Sonnet) to score each render blind against the rubric in contract.yaml. Budget: $60 total, check the price with one trial call first.

Done = scores per model per render, which one was ours, and where the panel says we are weak. No summary without the raw scores.
```

### Step 9, follow-up: how to run the judges

```text
1. No API key. Run each judge headless from a host script: claude -p with --model for Fable, Opus and Sonnet and --output-format json, one fresh call per render, the render passed as a file under its random ID. Take the price from total_cost_usd. The trial call is the first of those.
2. Draft the rubric from what this project already asks for, not your taste: up close a player recognises the truck and sees how it works (door handles, hinges, tyre tread, clear glass with a cabin behind it); silhouette and proportions; materials and texturing; believable damage; game-ready. 1-10 each plus the weakest point in one line. Put it in contract.yaml and use it, no need to wait for me.
3. Angles: detail_views plus front, side and rear. Known-bad: the blockout. Known-good: look for a CC0 pickup (Poly Haven, ambientCG or another CC0 source) and show the licence line. If there is no CC0 pickup, drop the known-good and say so in the report.
```

### Step 9b: fix what the panel calls weak, then rerun it

```text
The panel agrees on what is weak. Fix those, one pass:
- dents are painted, not made: the dented state needs real dents in the panel geometry, the broken state more;
- holes are flat cut-outs: give the torn edges metal thickness and bent lips;
- wheels sit oddly in the arches and the front tyre clips the fender: seat them, keep the clearance check green;
- the front bumper hides the wheels from the front: make it read as a 4x4 again.
Keep the LOD0 range for every state and all checks green.

Then run the same panel again on our truck only: same views, same rubric, same judge prompt, same three models. Done = before/after scores per judge per view, and what the panel still calls weak.
```

### Step 9b, follow-up

```text
Commit the fixes and the rerun panel results. One pass was the limit, so the next pass stays a note in the report.
```

### Step 10: the destruction clip

```text
Step 10: the destruction clip.
Set up a 10-12 second shot: the truck stands, takes several shots (glass shatters, a door is torn off, panels dent), then one heavy impact. Use the real rigid-body simulation and the prepared states, no faked keyframes for debris. Render 1920x1080, 30 fps, with Cycles on the GPU.

Then rebuild the whole truck from an empty scene with the scripts and compare it with the live scene. Done = the clip in render/, the rebuild comparison green, and total time and cost of the project from costs.md.
```

### Step 10, follow-up: billed versus API prices

```text
One fix before the commit: the $7.66 is not all paid. Only the OpenAI concept art ($0.36) was billed. Both panel rounds ran through claude -p on the subscription, so $4.51 and $2.80 are what those calls would cost at API prices, not money spent. Split the totals in costs.md into "billed" and "at API prices (subscription, not billed)", say the same in your summary, then commit.
```

### Step 10b: a clip worth watching

```text
Step 10b: this clip is the first thing a viewer sees, and right now it is weak. One pass:
- the heavy hit should matter: the truck is no longer pinned, it rocks and slides, and the panels it hits dent or tear;
- glass falls out as visible shards, not only cracks;
- a CC0 environment (sky HDRI and ground, Poly Haven or ambientCG) instead of the grey plane;
- a slow camera move, motion blur, and light that shows the panel shapes so the dents read.
Same rules: real rigid-body simulation, no keyframed debris, Cycles on the GPU, 1920x1080, 30 fps, 10-12 s, clip check green. Keep the first clip as destruction_clip_v1.mp4.

Done = the new clip next to the old one in render/, and a short list of what changed.
```

### Step 11: this homework kit

```text
Step 11: the homework kit.
Prepare a folder homework/ for viewers: the contract, the check scripts, the fracture and physics test, the prompts we used, and an example object (a door with three states). A viewer builds one object of their own (door, barrel or crate) and runs one command that checks it. Test it on a clean Blender 5.1.1 with factory settings.

Done = homework/README.md in English, one command, green on the example door. Show me the green run.

Keep the check CPU-only, no Cycles or EEVEE renders: a viewer may not have a big GPU.
```

## 2. The concept-art prompt (step 3, OpenAI image edit of our blockout render)

The first try drifted more than 5 % from the blockout's proportions, so step 3 allowed one retry with a
stricter prompt. This is the second one. Its image was used for mood only (bull bar, roof rack, armour
plates, rust); every size came from `contract.yaml`.

```textEdit this image. It is a flat orthographic side elevation of a grey blockout of a double-cab pickup truck, nose on the left. Turn it into detailed concept art of a rugged, fictional post-apocalyptic 4x4 double-cab pickup: bolted and welded scrap-metal armour plates over the doors and bed sides, a roof rack loaded with a spare wheel and jerrycans, a heavy welded bull bar on the front, rust streaks, faded and chipped paint.

STRICT GEOMETRY. The grey shapes are exact measurements; paint over them, do not resize them:
- Wheels: the two grey discs are the exact outer edge of the tyres. Each tyre's outer diameter must equal the grey disc's diameter, with the same centre. Do not enlarge the tyres and do not use oversized off-road tyres; use ordinary all-terrain tyres that fill the grey discs exactly. The bottoms of both tyres touch the same ground line as the grey discs.
- Keep the wheelbase (distance between wheel centres) exactly as in the input.
- The top of the roof (not counting the roof rack) is exactly at the top of the grey cab. The body starts and ends where the grey body does; only the bull bar may extend past the front.
- Same camera: flat orthographic side view, same scale and framing as the input, no perspective.

Plain white background, no ground, no shadow, no scenery, no text, no logos or badges of real car brands.
```

## 3. The blind judge prompt (step 9)

Each render was copied under a random id into an empty folder. Each judge (three models) ran as a fresh
headless call: `claude -p --model <model> --output-format json`, with the prompt on stdin and only the Read
tool allowed. `<id>` is the random id. The criteria come from the rubric in the truck's contract.

```text
You are an independent reviewer judging 3D vehicle assets made for a video game.
The file <id>.png in your working directory is one viewport render of one asset, from one camera angle.
Open it with the Read tool and judge only what this image shows.
Score each criterion from 1 to 10 (1 = unacceptable for a game asset, 10 = could ship as is):
- up_close: Up close a player recognises the vehicle and sees how it works: door handles, hinges, tyre tread, clear glass with a cabin behind it.
- silhouette: Silhouette and proportions read as a believable 4x4 pickup.
- materials: Materials and texturing: painted metal, rubber, glass, plastic and wear read as what they are; texture detail is even and not stretched.
- damage: Believable damage: dents, tears and breakage look like impacts on real panels. If no damage is visible, judge whether the surfaces look like real panels that could take damage.
- game_ready: Game-ready: clean shapes and shading, no holes, z-fighting, floating or interpenetrating parts or texture errors; it could ship in a game.
- weakest: The weakest point of this render, in one line.
Reply with only this JSON object, nothing before or after it:
{"id": "<id>", "scores": {"up_close": 0, "silhouette": 0, "materials": 0, "damage": 0, "game_ready": 0}, "weakest": "..."}
```

## 4. A starter prompt for your homework

Open Claude Code (or any coding agent) in this `homework/` folder and give it something like this.
Change the object and the numbers to your own:

```text
We are doing the homework in this folder. Read README.md, contract.yaml, objects/example_door.py
and the lib/ modules first.

Build one object: a steel oil barrel (or: a wooden crate, a car door of my own design).
1. Add its section to contract.yaml under objects: first: every size, count and material, with a
   comment saying where each number comes from. A barrel stands on the ground: mounts_on ground.
2. Write objects/<name>.py that builds it from those numbers only, with lib/_mesh.py and
   lib/_damage.py: three states (intact, dented, broken) on one attach empty, closed all-quad solids.
3. Run the check (see README.md) and show me the table. If anything is red, show me the red
   report first, then fix the object, not the check or its thresholds.

Done = the check prints ALL GREEN for objects/<name>.py, and you show me the table.
```
