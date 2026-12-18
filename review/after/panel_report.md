# Step 10: panel rerun after the fixes

Judges: fable = `claude-fable-5-2`, opus = `claude-opus-5-5`, sonnet = `claude-sonnet-5-5`. 24 renders, one fresh `claude -p` call per judge per render. Spent $2.80 of $60.00.
Reference (known-good): https://opengameart.org/content/car-kit (Kenney Car Kit 3.1, kenney_car-kit_3.1.zip). License: (Creative Commons Zero, CC0) http://creativecommons.org/publicdomain/zero/1.0/  (refs/kenney_car-kit/License.txt)

## Raw scores (render order as the judges got them)

Scores per judge: close / silh / mat / dmg / game (1-10), then the judge's mean.

| id | subject | view | fable | opus | sonnet |
|---|---|---|---|---|---|
| tnb2ze | ours_intact | cockpit | 4 3 4 3 3 = 3.4 | 5 3 4 4 3 = 3.8 | 6 5 5 4 5 = 5.0 |
| xgwh3m | ours_intact | front | 6 6 6 4 6 = 5.6 | 6 5 6 4 5 = 5.2 | 5 6 5 3 5 = 4.8 |
| ggf322 | ours_broken | cabin | 5 4 5 4 4 = 4.4 | 5 4 5 4 4 = 4.4 | 5 6 5 3 3 = 4.4 |
| a4m4c8 | ours_dented | truck_3q | 5 6 5 3 5 = 4.8 | 6 5 6 4 5 = 5.2 | 6 7 5 3 5 = 5.2 |
| rgrmy8 | ours_broken | rear | 4 5 4 3 3 = 3.8 | 5 5 5 4 4 = 4.6 | 4 5 5 3 3 = 4.0 |
| 98dffb | ours_broken | wheel | 4 4 4 3 3 = 3.6 | 5 4 4 4 4 = 4.2 | 5 5 5 3 4 = 4.4 |
| t4pj48 | ours_dented | wheel | 5 5 5 3 4 = 4.4 | 5 4 5 3 5 = 4.4 | 6 6 5 4 5 = 5.2 |
| yd2jwf | ours_dented | handle | 5 4 5 3 4 = 4.2 | 6 4 5 3 4 = 4.4 | 6 6 5 3 5 = 5.0 |
| mx8c9p | ours_dented | rear | 5 5 5 4 5 = 4.8 | 5 5 6 4 6 = 5.2 | 5 6 5 4 6 = 5.2 |
| z8ka49 | ours_intact | handle | 5 4 5 3 4 = 4.2 | 5 4 5 3 5 = 4.4 | 6 6 6 4 5 = 5.4 |
| jsrfq3 | ours_intact | wheel | 5 5 5 4 4 = 4.6 | 5 4 6 4 4 = 4.6 | 6 6 6 4 6 = 5.6 |
| d4texg | ours_dented | cockpit | 4 3 4 3 3 = 3.4 | 4 2 4 3 2 = 3.0 | 6 5 5 4 5 = 5.0 |
| pqt9qx | ours_broken | side | 5 6 5 4 4 = 4.8 | 5 5 5 4 4 = 4.6 | 5 7 4 3 4 = 4.6 |
| vy6dvg | ours_broken | truck_3q | 4 5 4 3 4 = 4.0 | 5 5 5 4 5 = 4.8 | 6 7 5 3 4 = 5.0 |
| s4mtef | ours_dented | front | 6 6 6 4 5 = 5.4 | 6 5 6 4 5 = 5.2 | 6 7 5 3 5 = 5.2 |
| 6juf8e | ours_broken | handle | 5 4 5 4 4 = 4.4 | 6 4 5 4 4 = 4.6 | 5 6 5 3 3 = 4.4 |
| qfkdqj | ours_broken | front | 5 6 5 4 5 = 5.0 | 5 5 5 4 5 = 4.8 | 6 6 5 4 5 = 5.2 |
| 9yk3rj | ours_broken | cockpit | 5 3 4 4 3 = 3.8 | 5 3 4 5 4 = 4.2 | 5 5 4 4 4 = 4.4 |
| qkw8v6 | ours_dented | side | 5 5 4 3 4 = 4.2 | 5 5 4 3 4 = 4.2 | 6 7 5 4 5 = 5.4 |
| kc6n73 | ours_intact | cabin | 5 4 5 4 4 = 4.4 | 6 4 5 3 5 = 4.6 | 6 5 6 4 4 = 5.0 |
| n5w6e7 | ours_intact | rear | 5 6 5 4 5 = 5.0 | 5 4 6 4 5 = 4.8 | 5 5 5 3 6 = 4.8 |
| gzjd2f | ours_intact | side | 5 5 5 3 5 = 4.6 | 5 5 5 3 5 = 4.6 | 6 7 5 4 5 = 5.4 |
| rgq4rb | ours_intact | truck_3q | 5 5 5 3 5 = 4.6 | 5 5 5 3 4 = 4.4 | 6 7 5 3 5 = 5.2 |
| erguwy | ours_dented | cabin | 5 4 5 3 4 = 4.2 | 6 4 6 4 5 = 5.0 | 6 6 5 4 5 = 5.2 |

## Mean per subject (all views)

| subject | judge | up_close | silhouette | materials | damage | game_ready | overall |
|---|---|---|---|---|---|---|---|
| ours_intact | fable | 5.00 | 4.75 | 5.00 | 3.50 | 4.50 | 4.55 |
| ours_intact | opus | 5.25 | 4.25 | 5.25 | 3.50 | 4.50 | 4.55 |
| ours_intact | sonnet | 5.75 | 5.88 | 5.38 | 3.62 | 5.12 | 5.15 |
| ours_dented | fable | 5.00 | 4.75 | 4.88 | 3.25 | 4.25 | 4.42 |
| ours_dented | opus | 5.38 | 4.25 | 5.25 | 3.50 | 4.50 | 4.58 |
| ours_dented | sonnet | 5.88 | 6.25 | 5.00 | 3.62 | 5.12 | 5.17 |
| ours_broken | fable | 4.62 | 4.62 | 4.50 | 3.62 | 3.75 | 4.22 |
| ours_broken | opus | 5.12 | 4.38 | 4.75 | 4.12 | 4.25 | 4.53 |
| ours_broken | sonnet | 5.12 | 5.88 | 4.75 | 3.25 | 3.75 | 4.55 |

## Weakest point, per render and judge

| id | subject | view | judge | weakest |
|---|---|---|---|---|
| tnb2ze | ours_intact | cockpit | fable | Interior is blocky untextured primitives (flat grey seats, boxy dash, floating-looking pedals and steering wheel) with no visible glass, and exterior paint/rust texture is applied to the cabin floor; the camera clips through the body so the vehicle form can't be read. |
| tnb2ze | ours_intact | cockpit | opus | Interior is blocky and unfinished: the seats and dash are flat-shaded grey boxes with no texture, the windows have no glass, and the roof and A-pillar panels look disconnected and floating. |
| tnb2ze | ours_intact | cockpit | sonnet | The interior is built from flat, untextured dark blocks (seats, dash, door cards) that read as placeholder primitives, with no upholstery, plastic grain or fine detail. |
| xgwh3m | ours_intact | front | fable | Boxy, slab-like front end with flat blank headlights and no real panel deformation — wear is only painted-on rust, and the bull bar/tow hooks look like they intersect the bumper. |
| xgwh3m | ours_intact | front | opus | Front view looks boxy and top-heavy: the body sits low over undersized blocky tyres, the bull bar seems to float in front of the bumper and the fender panels look like thin flat slabs, while the damage is only surface rust decals and there are no dents. |
| xgwh3m | ours_intact | front | sonnet | The bodywork is flat, slab-like boxes with thin plates standing off the fenders and hood and no dents or breakage, so it reads as a blockout with a light rust overlay. |
| ggf322 | ours_broken | cabin | fable | Glass cracks are a uniform Voronoi cell pattern that reads as stained glass, and the damage is flat-edged polygonal cut-outs on a slab-like boxy body with no front wheel or arch visible under the bonnet. |
| ggf322 | ours_broken | cabin | opus | The panels are blocky, flat slabs with shapes cut into them for holes. The very long, flat hood and the identical Voronoi crack pattern on every window make it read as a stylised box, not a believable dented 4x4 pickup. |
| ggf322 | ours_broken | cabin | sonnet | Damage reads as jagged polygon cut-outs and flat shards pasted onto slab panels, with no dents, bent metal or depth, so it looks like mesh errors rather than impacts. |
| a4m4c8 | ours_dented | truck_3q | fable | Body is a set of flat boxy slabs with rust decals painted on: no dents or deformation, the front wing reads as a paper-thin flat plate with a crude wheel-arch cut, and the bull bar and roof rack look only loosely attached. |
| a4m4c8 | ours_dented | truck_3q | opus | The boxy, flat-slab body has oversized blocky front fenders and a short, shallow bed. Rust patches are painted onto perfectly flat panels with no dents or deformation, so the damage looks like decals rather than wear on real metal. |
| a4m4c8 | ours_dented | truck_3q | sonnet | The body is flat slab panels with hard-edged, pasted-on rust patches and no dents or deformation, so the front fenders and hood read as thin boxes rather than damaged sheet metal. |
| rgrmy8 | ours_broken | rear | fable | Tailgate damage reads as blocky chunks poking through holes with blurry, smeared rust patches, and no wheels or tyres are visible below the bumper, so the truck appears to float. |
| rgrmy8 | ours_broken | rear | opus | The tailgate damage is two blocky, chunk-like holes with blurry white smudges around them and geometry poking through, so they don't read as torn sheet metal. No wheels or tyres are visible from this angle, and the cracked rear glass is just a flat Voronoi line overlay. |
| rgrmy8 | ours_broken | rear | sonnet | The tailgate holes look like crude polygonal cutouts with flat chunks stuck inside them, reading as modelling errors rather than impact damage. |
| 98dffb | ours_broken | wheel | fable | Damage reads as flat polygonal cut-out patches with hard jagged edges pasted over the panels rather than dented or torn metal, and the blocky tyre tread lugs look like floating/interpenetrating boxes with the wheel sitting oddly in a paper-thin fender arch. |
| 98dffb | ours_broken | wheel | opus | Rust and paint-loss look like flat, flatly lit decal patches. The 'tears' are clean cutouts with no bent metal or panel thickness, and the wheel sits oddly outside the arch and overlaps the fender skirt. |
| 98dffb | ours_broken | wheel | sonnet | The damage reads as flat, jagged grey polygon decals or cut-outs pasted on the panels, with no depth, bent metal or torn edges, so it looks like a texture or geometry error. |
| t4pj48 | ours_dented | wheel | fable | Wheel sits oddly in the arch with the tyre appearing to clip the fender lip, and body panels are flat slabs with painted-on rust patches and no real dents or panel deformation. |
| t4pj48 | ours_dented | wheel | opus | Body panels are flat slabs covered in an even procedural rust and peeling-paint noise. There are no dents, creases or panel edges for the wear to follow, so the damage looks painted on, and the wheel looks like it is floating, with no visible axle or suspension. |
| t4pj48 | ours_dented | wheel | sonnet | Rust is a flat, noisy splotch overlay with no depth or logical wear pattern, and with only one faint dent the panels read as smooth painted slabs over an empty wheel well with no visible suspension or axle. |
| yd2jwf | ours_dented | handle | fable | Blocky, slab-like body panels with rectangular rust patches that read as pasted-on decals rather than real wear; the wheel sits oddly outside/under the arch and there are no dents or real panel deformation. |
| yd2jwf | ours_dented | handle | opus | The rust is a flat procedural overlay spread evenly over boxy, perfectly flat panels with no dents. The front wheel looks skewed and misaligned with its arch, the rear door has no handle and no hinges are visible anywhere. |
| yd2jwf | ours_dented | handle | sonnet | The doors are flat slabs with raised rectangular plates and painted-on rust, with no real dents, hinges or crisp shut lines, so they read as boxes rather than damaged sheet metal. |
| mx8c9p | ours_dented | rear | fable | No wheels or tyres are visible from the rear, so the truck seems to sit on its bumper; the rust is a flat painted overlay with no dents or panel deformation, and the bumper is a blocky slab with no number plate or hitch. |
| mx8c9p | ours_dented | rear | opus | The rear view shows no wheels or tyres, and the flat, undented panels make the rust look painted on instead of showing impact damage. |
| mx8c9p | ours_dented | rear | sonnet | Rust is flat, repetitive blotchy decals with no depth or dents, over boxy, simplistic panels lacking tailgate hinges and other fine detail, with no wheels or tyres visible below the bumper. |
| z8ka49 | ours_intact | handle | fable | Doors are flat boxy slabs with inset rectangles and thick extruded frames, no real panel gaps, hinges or dents; the wheel looks undersized and sunk into a slab-like body, so it reads as a blockout with a rust overlay rather than a real pickup. |
| z8ka49 | ours_intact | handle | opus | Blocky, flat-faced door panels with inset rectangles and rust that looks like stamped decals rather than real wear; it reads as box geometry, not pressed sheet metal, and shows no dents or real damage. |
| z8ka49 | ours_intact | handle | sonnet | The body is flat, boxy slabs with no hinges, real door gaps or dents, and the rust reads as a uniform splotch overlay rather than wear on real stamped panels. |
| jsrfq3 | ours_intact | wheel | fable | Wheel sits oddly in the arch with the tyre appearing to clip the fender lip, tread blocks are chunky floating-looking slabs on a smooth blurry sidewall, and the body panels are flat with low-res rust decals and no real dents. |
| jsrfq3 | ours_intact | wheel | opus | The tyre tread is made of loose box blocks with visible gaps, and the tyre seems to clip through the flat slab body panel and wheel-arch edge on the right side. |
| jsrfq3 | ours_intact | wheel | sonnet | The wheel well is a shallow, empty shell with no visible suspension, axle or inner liner, and the tyre and rim look smooth and plasticky with blocky, uniform tread. |
| d4texg | ours_dented | cockpit | fable | Interior is blocky untextured primitives (flat grey seats, box dash, floating pedals and stick) with paper-thin body panels and no visible glass, so the cabin reads as a blockout rather than a finished pickup. |
| d4texg | ours_dented | cockpit | opus | The camera sits inside a cabin with no glass and an open roof, where panels and pillars float at odd angles and cut through each other, so no pickup silhouette can be read. |
| d4texg | ours_dented | cockpit | sonnet | The interior is flat, untextured dark blocks (seats, dash, door cards) with no stitching, plastic grain or wear, so it looks like a blockout beside the rusted paint. |
| pqt9qx | ours_broken | side | fable | Rust-ringed holes look like blurry, stretched decals punched through flat panels with no bent metal or depth, and the cracked glass reads as a drawn Voronoi line pattern over an opaque cabin. |
| pqt9qx | ours_broken | side | opus | The damage holes are flat cutouts with no torn metal edges, and they sit on boxy slab panels. The rust is blurry, smeared blotches, and the window cracks are uniform line decals that read as stained glass. |
| pqt9qx | ours_broken | side | sonnet | The damage reads as jagged polygon holes cut into flat panels, with no bent metal, torn edges or depth, plus smeared dark shading blotches and uniform line-pattern glass cracks. |
| vy6dvg | ours_broken | truck_3q | fable | Glass is covered in a uniform Voronoi 'stained-glass' crack pattern and the damage is flat polygonal rust decals/holes rather than real dents, on a boxy, slab-sided body with an oversized hood. |
| vy6dvg | ours_broken | truck_3q | opus | Every window has the same even Voronoi crack pattern, so the glass looks like leaded stained glass rather than shattered glass; the blotchy rust patches with cut-out holes look like decals stuck on flat panels, not impact damage. |
| vy6dvg | ours_broken | truck_3q | sonnet | Damage looks like flat cut-out holes and decals, with jagged star-shaped punctures, no dented or torn metal depth, and uniform Voronoi-pattern cracked glass. |
| s4mtef | ours_dented | front | fable | Front wheels sit tucked narrow under a flat, slab-like bumper with flat white featureless headlights and no real dents or deformation — rust is only a painted overlay on boxy panels. |
| s4mtef | ours_dented | front | opus | The boxy front is flat with no panel deformation. Wear is only a painted-on rust decal, the wheels sit narrow and tucked under the body, and the slab-like side panels stick up next to the hood like loose boards. |
| s4mtef | ours_dented | front | sonnet | Damage is almost entirely painted-on rust on flat, slab-like panels, with no convincing dents or tears, and the hood and fender sides look like loose plates floating over gaps. |
| 6juf8e | ours_broken | handle | fable | Damage reads as fake: polygonal cut-out holes in the door panels open onto flat dark voids with no torn or bent metal, and the cracked glass is a uniform Voronoi cell pattern rather than impact fractures. |
| 6juf8e | ours_broken | handle | opus | Damage is stamped on rather than modelled: the holes are flat polygonal cutouts in otherwise undented panels, and the glass cracks are a regular Voronoi grid that looks like leaded stained glass, not shattered glass. |
| 6juf8e | ours_broken | handle | sonnet | The damage holes are flat, hard-edged polygon cut-outs with jagged floating flaps and no denting, so they look like broken geometry rather than impacts (the uniform Voronoi glass cracks are similarly artificial). |
| qfkdqj | ours_broken | front | fable | Windscreen cracks read as a uniform Voronoi cell pattern rather than impact fractures, and the wheels sit oddly narrow and tucked under a boxy body with flat, blank headlights. |
| qfkdqj | ours_broken | front | opus | Damage is surface-only: the rust decals and Voronoi-pattern windshield crack lines sit on flat, undented panels, and the boxy fender flares look like slabs and read as unfinished. |
| qfkdqj | ours_broken | front | sonnet | The damage looks fake: a uniform Voronoi-cell line pattern for the cracked windshield, and a hood that reads as a loose warped slab with rust blotches rather than impact-dented sheet metal. |
| 9yk3rj | ours_broken | cockpit | fable | Interior view with blocky, untextured flat-grey seats and dash, glass cracks reading as a uniform Voronoi line pattern, and body panels that look paper-thin and appear to intersect at the door/pillar on the right. |
| 9yk3rj | ours_broken | cockpit | opus | The interior is a basic blockout. The seats and dash are untextured flat grey boxes, the floor looks like bare exterior sheet metal with rust, and the cracked-glass Voronoi lines look like wireframe instead of real breakage. |
| 9yk3rj | ours_broken | cockpit | sonnet | Seats, dash and door cards are flat untextured blocky primitives, and the shattered glass reads as a uniform wireframe web rather than real cracked glass. |
| qkw8v6 | ours_dented | side | fable | Rust is blurry, low-res blotches and large soft rectangles pasted over door and bed panels, with no real dents or panel deformation; the slab-sided body has a boxy, featureless hood and a visible gap between cab and bed. |
| qkw8v6 | ours_dented | side | opus | The rust is blurry, repeated blotches stamped onto flat, boxy panels with no dents or edge wear, and the front fender has no proper wheel-arch cutout, so the slab body reads as a blockout rather than a real truck. |
| qkw8v6 | ours_dented | side | sonnet | Damage and wear look painted on: rust blotches and soft smudge-like dents sit on flat slab panels, with raised rectangular plates on the bed and doors that read as stuck-on boxes. |
| kc6n73 | ours_intact | cabin | fable | Body is a set of flat-sided boxes: the slab hood and front wing have no wheel arch, panel curvature or visible front wheel, so it reads as a blockout with rust decals rather than real pressed panels. |
| kc6n73 | ours_intact | cabin | opus | The front end is a huge flat slab box with no visible front wheel arch, so the pickup looks like a crate. The rust is repeated flat decal blotches, and the panels show no dents or deformation. |
| kc6n73 | ours_intact | cabin | sonnet | The front end is a slab-sided box with no visible wheel arch, wider and cruder than the cab, so it reads as a placeholder block stuck onto the truck. |
| n5w6e7 | ours_intact | rear | fable | No wheels or tyres are visible below the body from this rear view, so the truck appears to float, and the bumper is a plain block with the body in the same flat grey and only painted-on rust patches, no real dents or panel deformation. |
| n5w6e7 | ours_intact | rear | opus | From directly behind, no tyres or wheels show under the body, so it reads as a box rather than a 4x4. The panels are perfectly flat with no dents, and the rust is only flat decal patches. |
| n5w6e7 | ours_intact | rear | sonnet | No wheels, tyres or underbody show below the huge slab bumper, and the flat, boxy panels have only painted-on rust with no dents or real damage. |
| gzjd2f | ours_intact | side | fable | Boxy slab-sided body with a flat featureless hood/front and no real damage — rust is just repeated decal splotches on perfectly flat panels, with no dents, hinges or panel depth. |
| gzjd2f | ours_intact | side | opus | The body is made of flat slab-sided boxes with no panel curvature. The rust is flat splotch decals with no dents or deformation, and the bed sits as high as the beltline, so it reads more like a blocky van than a believable 4x4 pickup. |
| gzjd2f | ours_intact | side | sonnet | The body is flat, slab-like boxes with stuck-on panel plates and repeated rust splotches, and has no dents or real panel shaping, most obviously on the blunt, boxy front end and bed. |
| rgq4rb | ours_intact | truck_3q | fable | Body is a set of flat, boxy slabs with a paper-thin front fender/door skin and stuck-on panel rectangles; the only damage is painted rust blotches, with no dents or deformation in the geometry. |
| rgq4rb | ours_intact | truck_3q | opus | Boxy, slab-sided body with flat panel bevels and a fender that sticks out like a plank. The panels have rust decals but no real dents, and the bed is too short for the long cab and hood, so it reads as a blockout rather than a real pickup. |
| rgq4rb | ours_intact | truck_3q | sonnet | The front fenders and hood are flat, thin slabs with sharp edges overhanging the grille and wheels, so the front end looks like assembled cardboard, with no real dents or damage beyond painted rust spots. |
| erguwy | ours_dented | cabin | fable | Boxy, slab-like body with an overlong flat bonnet and no front wheel arch visible; rust is flat rectangular patches painted on the doors rather than real panel damage, with no dents or deformation. |
| erguwy | ours_dented | cabin | opus | The hood is a flat, boxy, very long slab and the door rust sits in flat rectangular inset patches, so the truck looks blocky and its proportions look wrong. There are also no dents. All damage is painted on. |
| erguwy | ours_dented | cabin | sonnet | The body is flat, slab-sided boxes with raised rust-coloured plates and splotchy rust decals that read as stuck-on patches, not worn or damaged sheet metal. |
