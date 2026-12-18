# Step 9: blind panel review

Judges: fable = `claude-fable-5-2`, opus = `claude-opus-5-5`, sonnet = `claude-sonnet-5-5`. 40 renders, one fresh `claude -p` call per judge per render. Spent $4.51 of $60.00.
Reference (known-good): https://opengameart.org/content/car-kit (Kenney Car Kit 3.1, kenney_car-kit_3.1.zip). License: (Creative Commons Zero, CC0) http://creativecommons.org/publicdomain/zero/1.0/  (refs/kenney_car-kit/License.txt)

## Raw scores (render order as the judges got them)

Scores per judge: close / silh / mat / dmg / game (1-10), then the judge's mean.

| id | subject | view | fable | opus | sonnet |
|---|---|---|---|---|---|
| bzvtt6 | reference | rear | 2 3 2 2 3 = 2.4 | 2 3 2 2 4 = 2.6 | 2 4 2 2 4 = 2.8 |
| 623ha6 | blockout | truck_3q | 1 3 1 1 2 = 1.6 | 1 3 1 1 2 = 1.6 | 1 3 1 2 2 = 1.8 |
| akgc6q | ours_intact | cabin | 5 4 5 3 4 = 4.2 | 6 5 6 4 6 = 5.4 | 6 6 5 3 5 = 5.0 |
| 9sz7k9 | ours_broken | truck_3q | 5 6 5 4 5 = 5.0 | 5 6 5 4 5 = 5.0 | 6 7 5 4 5 = 5.4 |
| faw7sy | ours_dented | cockpit | 4 3 4 3 3 = 3.4 | 4 2 5 3 3 = 3.4 | 6 5 5 4 5 = 5.0 |
| jn2bhg | blockout | side | 1 3 1 1 2 = 1.6 | 1 3 1 1 2 = 1.6 | 2 4 1 2 2 = 2.2 |
| buxwjd | ours_dented | rear | 5 5 5 3 5 = 4.6 | 5 4 6 4 5 = 4.8 | 4 5 6 3 6 = 4.8 |
| xxeb47 | blockout | cockpit | 1 1 1 1 1 = 1.0 | 1 1 1 1 2 = 1.2 | 1 1 1 1 1 = 1.0 |
| xxzscz | reference | wheel | 2 3 2 2 3 = 2.4 | 2 2 2 2 3 = 2.2 | 2 3 2 2 3 = 2.4 |
| ygpqrc | ours_intact | handle | 5 4 5 3 4 = 4.2 | 6 4 5 3 4 = 4.4 | 6 5 5 4 5 = 5.0 |
| dw4dc8 | ours_dented | front | 5 5 5 4 5 = 4.8 | 6 5 6 5 6 = 5.6 | 5 5 5 3 6 = 4.8 |
| s9kxv7 | ours_dented | wheel | 5 5 5 4 4 = 4.6 | 5 4 6 4 4 = 4.6 | 5 5 6 4 5 = 5.0 |
| 93pd9g | ours_broken | wheel | 5 4 5 3 3 = 4.0 | 5 4 5 3 4 = 4.2 | 5 5 5 3 4 = 4.4 |
| n9ut8y | reference | cabin | 2 3 2 2 3 = 2.4 | 2 3 2 2 3 = 2.4 | 2 5 2 2 4 = 3.0 |
| gxt3qd | blockout | handle | 1 2 1 1 2 = 1.4 | 1 2 1 1 2 = 1.4 | 1 2 1 1 1 = 1.2 |
| rm92y7 | ours_broken | cockpit | 4 3 4 3 3 = 3.4 | 5 3 4 4 4 = 4.0 | 6 5 5 4 5 = 5.0 |
| fzxb53 | ours_dented | cabin | 5 4 5 3 4 = 4.2 | 6 4 5 3 5 = 4.6 | 6 7 5 4 5 = 5.4 |
| ykgpes | ours_dented | handle | 5 4 5 3 4 = 4.2 | 5 3 5 4 4 = 4.2 | 6 6 5 4 5 = 5.2 |
| kbtvwm | blockout | rear | 1 2 1 1 2 = 1.4 | 1 2 1 1 1 = 1.2 | 1 3 1 1 2 = 1.6 |
| gac3cy | ours_intact | rear | 4 5 5 3 4 = 4.2 | 5 5 5 3 6 = 4.8 | 5 6 6 3 6 = 5.2 |
| srux56 | blockout | front | 1 2 1 1 2 = 1.4 | 1 2 1 1 2 = 1.4 | 1 3 1 2 2 = 1.8 |
| s5xa22 | ours_intact | cockpit | 4 3 3 3 3 = 3.2 | 4 3 4 3 4 = 3.6 | 6 5 5 4 5 = 5.0 |
| rey7ps | reference | front | 2 3 2 2 3 = 2.4 | 2 3 2 2 3 = 2.4 | 2 3 2 2 3 = 2.4 |
| s5g7gp | ours_broken | front | 5 5 5 4 4 = 4.6 | 6 5 6 4 5 = 5.2 | 5 6 5 4 5 = 5.0 |
| b5jyeh | ours_dented | truck_3q | 5 6 5 4 5 = 5.0 | 6 6 6 4 6 = 5.6 | 6 7 5 3 5 = 5.2 |
| hwwayw | blockout | wheel | 1 2 1 1 2 = 1.4 | 1 2 1 1 2 = 1.4 | 1 2 1 2 2 = 1.6 |
| z8ufre | reference | cockpit | 1 1 2 1 1 = 1.2 | 2 1 2 2 2 = 1.8 | 2 1 3 2 2 = 2.0 |
| 38dmse | reference | handle | 2 3 2 2 3 = 2.4 | 2 3 2 2 3 = 2.4 | 2 4 2 2 3 = 2.6 |
| 49zyxr | reference | side | 2 4 2 2 3 = 2.6 | 2 4 2 2 3 = 2.6 | 2 5 3 2 6 = 3.6 |
| cutume | ours_intact | truck_3q | 5 6 5 3 5 = 4.8 | 6 6 6 4 6 = 5.6 | 7 7 5 3 5 = 5.4 |
| 3nzj3c | ours_broken | side | 5 6 5 4 5 = 5.0 | 5 5 5 4 5 = 4.8 | 5 7 4 3 4 = 4.6 |
| t4gtqw | ours_broken | cabin | 5 5 5 3 4 = 4.4 | 6 5 5 4 5 = 5.0 | 6 6 5 3 4 = 4.8 |
| 47s9g2 | ours_intact | front | 5 5 5 4 5 = 4.8 | 6 4 6 4 5 = 5.0 | 5 5 5 3 6 = 4.8 |
| 5vqf7r | ours_broken | handle | 5 4 5 3 4 = 4.2 | 6 4 6 4 4 = 4.8 | 6 6 5 3 4 = 4.8 |
| nz3d2z | reference | truck_3q | 2 4 2 2 4 = 2.8 | 2 4 2 2 4 = 2.8 | 2 6 3 2 6 = 3.8 |
| zn7f5r | ours_intact | side | 5 6 5 3 5 = 4.8 | 6 5 6 4 4 = 5.0 | 6 7 5 3 5 = 5.2 |
| 7d443s | ours_intact | wheel | 5 4 5 3 4 = 4.2 | 5 4 6 4 4 = 4.6 | 6 5 6 4 5 = 5.2 |
| 2e23ds | ours_dented | side | 5 6 5 4 5 = 5.0 | 6 5 5 3 5 = 4.8 | 6 7 5 4 5 = 5.4 |
| z28786 | blockout | cabin | 1 3 1 1 2 = 1.6 | 1 3 1 1 2 = 1.6 | 1 3 1 1 1 = 1.4 |
| 97hxa4 | ours_broken | rear | 4 4 5 4 3 = 4.0 | 4 5 6 4 4 = 4.6 | 4 6 5 3 4 = 4.4 |

## Mean per subject (all views)

| subject | judge | up_close | silhouette | materials | damage | game_ready | overall |
|---|---|---|---|---|---|---|---|
| ours_intact | fable | 4.75 | 4.62 | 4.75 | 3.12 | 4.25 | 4.30 |
| ours_intact | opus | 5.50 | 4.50 | 5.50 | 3.62 | 4.88 | 4.80 |
| ours_intact | sonnet | 5.88 | 5.75 | 5.25 | 3.38 | 5.25 | 5.10 |
| ours_dented | fable | 4.88 | 4.75 | 4.88 | 3.50 | 4.38 | 4.47 |
| ours_dented | opus | 5.38 | 4.12 | 5.50 | 3.75 | 4.75 | 4.70 |
| ours_dented | sonnet | 5.50 | 5.88 | 5.25 | 3.62 | 5.25 | 5.10 |
| ours_broken | fable | 4.75 | 4.62 | 4.88 | 3.50 | 3.88 | 4.33 |
| ours_broken | opus | 5.25 | 4.62 | 5.25 | 3.88 | 4.50 | 4.70 |
| ours_broken | sonnet | 5.38 | 6.00 | 4.88 | 3.38 | 4.38 | 4.80 |
| blockout | fable | 1.00 | 2.25 | 1.00 | 1.00 | 1.88 | 1.43 |
| blockout | opus | 1.00 | 2.25 | 1.00 | 1.00 | 1.88 | 1.43 |
| blockout | sonnet | 1.12 | 2.62 | 1.00 | 1.50 | 1.62 | 1.57 |
| reference | fable | 1.88 | 3.00 | 2.00 | 1.88 | 2.88 | 2.32 |
| reference | opus | 2.00 | 2.88 | 2.00 | 2.00 | 3.12 | 2.40 |
| reference | sonnet | 2.00 | 3.88 | 2.38 | 2.00 | 3.88 | 2.83 |

## Weakest point, per render and judge

| id | subject | view | judge | weakest |
|---|---|---|---|---|
| bzvtt6 | reference | rear | fable | Flat-coloured blockout with no detail: opaque grey rear window with no cabin behind it, no tailgate seams, handle or tyres visible, taillights are plain red rectangles, and the camera is cropped too tight to read the vehicle. |
| bzvtt6 | reference | rear | opus | From the rear it's a crude block-out: flat untextured colours, an opaque grey slab for the rear glass with no cabin behind it, no tailgate handle, hinges or tyres, and boxy primitive shapes. |
| bzvtt6 | reference | rear | sonnet | Flat, untextured low-poly blocks with no tailgate seams, handles, hinges or visible wheels, and an opaque grey slab for a window with no cabin behind it. |
| 623ha6 | blockout | truck_3q | fable | Untextured grey blockout of primitive boxes and cylinders: no glass, cabin, doors, lights, tyre tread or materials, with wheels sticking out of the body and no wheel arches. |
| 623ha6 | blockout | truck_3q | opus | An untextured blockout made from primitive boxes, with no glass, no doors or handles, flat cylinder wheels with no tread, and small floating parts under the front. It reads more like a sedan than a 4x4 pickup. |
| 623ha6 | blockout | truck_3q | sonnet | It is an untextured grey blockout of boxes and flat cylinder wheels, with no glass, doors, tyres, lights or any surface detail. |
| akgc6q | ours_intact | cabin | fable | Boxy, slab-like bodywork: the hood is a flat featureless box with no front wheel arch or fender shaping visible, and the damage is only painted-on rust blotches with no dents or deformed panels. |
| akgc6q | ours_intact | cabin | opus | The hood and front end are one huge flat box with no shaping, and the damage is only painted-on rust with no dents or deformation, so the vehicle looks blocky and untouched. |
| akgc6q | ours_intact | cabin | sonnet | The front end is a flat, featureless slab-sided box with no fender, wheel arch or panel forms, so it reads as a placeholder and shows no impact damage, only painted-on rust. |
| 9sz7k9 | ours_broken | truck_3q | fable | Glass is covered in a uniform Voronoi-style crack pattern that reads as a procedural overlay rather than broken glass, and the body is a boxy slab where damage is painted rust blotches instead of deformed panels. |
| 9sz7k9 | ours_broken | truck_3q | opus | Damage is mostly flat rust decals and uniform Voronoi crack lines on the glass, with almost no real dents in the geometry. The boxy, blocky panels look flat and toy-like rather than like formed sheet metal. |
| 9sz7k9 | ours_broken | truck_3q | sonnet | Damage looks like decals and cut-outs (uniform Voronoi cracked glass, flat polygonal holes and rust patches) with no real denting or deformation of the panels. |
| faw7sy | ours_dented | cockpit | fable | Interior camera shows a blocky, untextured cabin (flat grey seats, box dashboard, no visible glass or roof) with an open door and panels that look like thin floating sheets, so the vehicle barely reads as a pickup. |
| faw7sy | ours_dented | cockpit | opus | Camera clips inside the cabin, so no pickup silhouette is visible. The windshield and side windows have no visible glass, and the seats and dash are crude untextured blocks next to the rust-worn metal. |
| faw7sy | ours_dented | cockpit | sonnet | The interior is flat, blocky slabs: untextured seats, dashboard and door cards read as grey primitives with no upholstery, plastic grain or fine detail. |
| jn2bhg | blockout | side | fable | Untextured grey blockout of primitive boxes and cylinders: no windows, doors, tyre detail or materials, with a visible gap between cab and bed and low sedan-like ride height. |
| jn2bhg | blockout | side | opus | It's an untextured blockout made of primitive boxes and cylinders. There are no materials, glass, cabin, door details or tyre tread, the wheels cut into the body and the panels have visible gaps. |
| jn2bhg | blockout | side | sonnet | It is an untextured grey blockout: flat boxes and plain discs for wheels, with no glass, tyres, handles, lights or any other surface detail. |
| buxwjd | ours_dented | rear | fable | No wheels or tyres are visible from the rear and the body ends in a flat bumper slab, so it reads as a floating box; damage is only painted rust patches with no dents or deformed panels, and the stencil number looks mirrored. |
| buxwjd | ours_dented | rear | opus | From directly behind, no wheels or tyres show at all: the body sits on a flat slab bumper and reads more like a box than a raised 4x4, and the rust is only flat paint-on decals with no dents or real panel deformation. |
| buxwjd | ours_dented | rear | sonnet | No wheels or tyres show at all from the rear, as the oversized slab bumper reaches the bottom of the frame and the truck reads as a boxy shell with blocky placeholder seats and almost no real damage. |
| xxeb47 | blockout | cockpit | fable | The render shows only flat, untextured grey planes meeting at a ledge, with the camera so close or so badly framed that no vehicle, part or material can be recognised. |
| xxeb47 | blockout | cockpit | opus | The render shows only a featureless untextured grey flat panel and a ledge. No vehicle can be recognised: there are no wheels, glass, handles or pickup silhouette, and no materials are applied. |
| xxeb47 | blockout | cockpit | sonnet | No recognisable vehicle is visible, only flat untextured grey slabs with thin slivers and misaligned edges, so nothing reads as a 4x4 pickup. |
| xxzscz | reference | wheel | fable | Wheel close-up is a faceted low-poly cylinder with flat untextured colours: no tyre tread, sidewall detail, lug nuts, spokes or brake hardware, and the body panels around it are blank slabs. |
| xxzscz | reference | wheel | opus | The close-up wheel is a low-poly faceted cylinder with no tread, lug nuts or sidewall detail, and it sits on untextured flat-shaded box panels. |
| xxzscz | reference | wheel | sonnet | The wheel is a faceted, flat-shaded stack of plain discs with no tread, lug nuts, rim detail or distinct materials, so up close it reads as an untextured blockout. |
| ygpqrc | ours_intact | handle | fable | Body is built from flat boxy slabs with thick picture-frame door insets and a chunky protruding B-pillar; the wheel sits oddly under a thin fender with no proper arch, and the damage is only painted rust blotches with no dents or deformation. |
| ygpqrc | ours_intact | handle | opus | The front wheel sits outside and below the fender, looking detached from the body. The blocky, framed door panels read like a box with insets rather than a pickup's pressed sheet metal, and the rust is a flat, uniform decal with no dents or panel deformation. |
| ygpqrc | ours_intact | handle | sonnet | Flat, slab-like body panels with no dents or hinges, and uniform splotchy rust decals that read as paint overlay rather than wear on real metal. |
| dw4dc8 | ours_dented | front | fable | Boxy, slab-like front end with an oversized flat bumper that hides almost all of the wheels, blank white headlight rectangles with no lens detail, and wear limited to painted rust blotches rather than any real panel deformation. |
| dw4dc8 | ours_dented | front | opus | The front bumper is a huge, flat, boxy slab that hides nearly all of the small, narrow wheels, so from the front the truck looks top-heavy and not much like a 4x4. The headlights are also flat white with no lens detail. |
| dw4dc8 | ours_dented | front | sonnet | The huge slab-like front bumper and body hide almost all of the wheels, leaving a squat, boxy shape with barely any real impact damage, only painted-on rust. |
| s9kxv7 | ours_dented | wheel | fable | Wheel sits oddly in the arch with the tyre appearing to clip the fender lip, and the tread is crude blocky lugs with a flat, smeared sidewall; body panels are flat and boxy with rust only painted on, no real dents. |
| s9kxv7 | ours_dented | wheel | opus | The wheel looks pasted on, not fitted: it sticks out past the flat, slab-like body and sits loosely below a shallow arch, the far wheels look too small, and there's no glass or cabin in view. |
| s9kxv7 | ours_dented | wheel | sonnet | The rear quarter panel is a flat, smooth slab with a floating-looking blank square patch and smeared shading in place of a convincing dent, and there is no suspension or axle visible behind the wheels. |
| 93pd9g | ours_broken | wheel | fable | Damage holes in the body panel are flat polygonal cut-outs showing featureless grey with no torn metal thickness or interior, and the tyre tread blocks look like separate floating/intersecting chunks around a wheel that sits oddly in the arch. |
| 93pd9g | ours_broken | wheel | opus | Fender damage is just flat, jagged cutouts with no metal thickness or deformation, and the oversized front tyre clips through the wheel arch, while the far wheels look mismatched in size. |
| 93pd9g | ours_broken | wheel | sonnet | The damage holes are flat, hard-edged polygon cut-outs with no thickness, bent metal or interior, so they read as missing faces or decals rather than impact damage. |
| n9ut8y | reference | cabin | fable | Up close it is a flat-shaded blockout: opaque grey slabs for glass with no cabin behind, a wing mirror that is a bare box pushed into the door, and no door seams, handles, tyre tread or any texturing. |
| n9ut8y | reference | cabin | opus | Up close it is a flat-shaded blockout: the glass is opaque grey with no cabin behind it, there are no door handles, hinges or panel lines, the tyres have no tread, and the mirror is a plain box stuck into the side. |
| n9ut8y | reference | cabin | sonnet | Up close it is a flat-shaded blockout: opaque glass with no cabin, no door seams, handles or tread, and a plain box standing in for the side mirror. |
| gxt3qd | blockout | handle | fable | Untextured grey blockout: flat box panels and a faceted plain cylinder for a wheel, with no handles, glass, tread, materials or any surface detail, and the camera is so close the vehicle is barely identifiable. |
| gxt3qd | blockout | handle | opus | It's an untextured blockout: flat boxes and a plain cylinder wheel, with no handles, tread, glass or cabin, and no material work at all. |
| gxt3qd | blockout | handle | sonnet | It is an untextured grey blockout: flat slabs and a plain cylinder for a wheel, with no door handles, glass, tyre tread, materials or any other vehicle detail. |
| rm92y7 | ours_broken | cockpit | fable | Interior view shows glass as opaque grey panes with a flat Voronoi line pattern instead of real cracked transparent glass, with blocky untextured seats and dash and door/pillar panels that appear to intersect at the right. |
| rm92y7 | ours_broken | cockpit | opus | The interior view shows blocky, untextured flat-grey seats and dash and an overly regular Voronoi crack pattern on the windshield. The camera clips through the open door, so the pickup's silhouette can't be judged. |
| rm92y7 | ours_broken | cockpit | sonnet | The cracked glass is a uniform polygonal cell web with no impact points, so it reads as a wireframe or cobweb overlay rather than broken glass, over a very blocky, flat-shaded interior. |
| fzxb53 | ours_dented | cabin | fable | Bonnet and front wing are a flat featureless slab with no wheel arch, panel seams or front wheel visible, and the star decal is duplicated/wrapped across the edge; damage is only painted rust patches with no dents or deformation. |
| fzxb53 | ours_dented | cabin | opus | The hood is a huge flat box, far too long and wide for the small cab and undersized wheels, so the truck looks out of proportion. The rust is flat splotches painted on with no dents or panel deformation under it. |
| fzxb53 | ours_dented | cabin | sonnet | Damage is mostly painted-on rust on flat slab panels, with door skins that look like stuck-on plates with warped edges and gaps rather than real dented metal. |
| ykgpes | ours_dented | handle | fable | Blocky, box-built body with flat inset door panels and thick slab frames; the wheel sits oddly outboard/below the fender, and rust is a uniform blotchy overlay with no real dents or panel deformation. |
| ykgpes | ours_dented | handle | opus | The body is built from boxy slabs: the door panels are inset rectangles with no hinges or seam lines, the fender sticks out flat and blocky, and the wheel floats without any visible suspension. The rust also looks like the same flat decal copied across every panel, with no dents or real panel shape underneath. |
| ykgpes | ours_dented | handle | sonnet | Rust is flat, procedural-looking blotches with hard edges and no depth or impact damage, and the doors lack visible hinges and read as raised slabs on a blocky body. |
| kbtvwm | blockout | rear | fable | Untextured grey blockout: a plain box bed and slab cab with no tailgate detail, lights, glass, bumper or materials, and tiny wheels barely visible under the body. |
| kbtvwm | blockout | rear | opus | Untextured grey blockout made of plain boxes: no tailgate detail, lights, glass, bumper or visible tyre tread, and odd vertical posts stick down below the bed. |
| kbtvwm | blockout | rear | sonnet | It is an untextured grey blockout of plain boxes with no glass, lights, handles or readable wheels, plus z-fighting where the rear struts pass through the tailgate. |
| gac3cy | ours_intact | rear | fable | No wheels or tyres are visible below the body from this rear view, so the truck reads as a floating box; the bed and tailgate are flat slabs with painted-on rust and no dents, hinges or panel depth. |
| gac3cy | ours_intact | rear | opus | From the rear, the truck shows no wheels or tyres and the boxy bumper is unbroken, so it doesn't read as a 4x4. The rust is only flat decals with no dents or panel damage. |
| gac3cy | ours_intact | rear | sonnet | No wheels, tyres or underbody are visible from this rear view, and with flat, undented panels and block-like seats it reads as a simple toy-like shell with only painted-on rust. |
| srux56 | blockout | front | fable | Untextured grey blockout of plain boxes: no glass, lights, grille, bumper, handles, tread or any material, so it reads as a generic box on wheels rather than a 4x4 pickup. |
| srux56 | blockout | front | opus | Untextured blockout made of primitive boxes and cylinders, with no glass, lights, tread, handles or materials. From this end view it only barely reads as a vehicle. |
| srux56 | blockout | front | sonnet | It is an untextured grey blockout of plain boxes and faceted cylinders, with no glass, lights, bumper, handles, tread or any other vehicle detail. |
| s5xa22 | ours_intact | cockpit | fable | Interior camera shows a blocky, flat-shaded cabin with untextured seats and dash, no visible glass in the windows, the cabin floor running straight into the exterior bonnet with no firewall or footwell, and a confusing open door/pillar arrangement that reads as missing or interpenetrating geometry. |
| s5xa22 | ours_intact | cockpit | opus | The cabin interior looks crude and blocky: the windows have no glass, the seats and dash are flat untextured boxes, and the rust decals are spread evenly instead of following any real wear or damage pattern. |
| s5xa22 | ours_intact | cockpit | sonnet | The interior is flat, blocky untextured primitives (seats, dashboard, door cards) with seats, plastic and rubber all reading as the same dull grey material. |
| rey7ps | reference | front | fable | Blockout-level front view: flat untextured colours, opaque windscreen with no cabin, no grille, headlight or tyre detail, and wheels barely visible under an oversized bumper. |
| rey7ps | reference | front | opus | Untextured flat-colour blockout: the windshield is an opaque grey panel with no cabin behind it, the grille, lights and tow hook are bare boxes, and the wheels are barely visible, so up close it reads as a placeholder, not a pickup. |
| rey7ps | reference | front | sonnet | Flat untextured low-poly blocks with an opaque grey window and no handles, hinges, visible tyres or cabin, so it reads as a placeholder toy car rather than a 4x4 pickup. |
| s5g7gp | ours_broken | front | fable | Windscreen cracks read as a uniform Voronoi cell pattern rather than impact fractures, and the massive slab bumper hides the wheels and makes the front end look boxy and blocky, with flat white headlights lacking lens detail. |
| s5g7gp | ours_broken | front | opus | The windshield cracks are a flat, even Voronoi line pattern with no impact point, and the panels have rust decals but no real dents. Together with the oversized slab bumper that hides the wheels, the damage looks painted on rather than caused by impacts. |
| s5g7gp | ours_broken | front | sonnet | The damage looks painted on or procedural: the windshield cracks are a uniform Voronoi web with no impact point, and the panels have rust decals but almost no believable dents. |
| b5jyeh | ours_dented | truck_3q | fable | Boxy, slab-sided body with crude blocky fenders and bumper; damage is only painted rust patches with no dents or panel deformation, and the bed is too short for the cab. |
| b5jyeh | ours_dented | truck_3q | opus | The damage is only painted-on rust decals on flat, boxy panels with no real dents or deformation. The body is blocky and the wheels sit oddly far forward and back, so it reads as a low-detail model. |
| b5jyeh | ours_dented | truck_3q | sonnet | Damage is only painted-on rust blotches over flat, boxy slab panels, with no dents, tears or breakage and crude overlapping plates at the fenders, hood and doors. |
| hwwayw | blockout | wheel | fable | Wheel is a flat untextured low-poly disc with no tyre, rim, tread or hub, set against blank grey body panels with no materials or detail at all — reads as a blockout, not a finished asset. |
| hwwayw | blockout | wheel | opus | Untextured blockout: the wheels are flat, low-poly cylinders with no tread, rim or hub, sitting on a featureless grey box body that has no wheel arches, handles or materials. |
| hwwayw | blockout | wheel | sonnet | The wheels are plain faceted cylinders with no tyre, tread or rim, on an untextured grey slab body with no door handles or other working detail. |
| z8ufre | reference | cockpit | fable | Camera sits inside or under the mesh, so the render shows only flat untextured interior faces and clipped wheel-like blobs with no recognisable pickup form. |
| z8ufre | reference | cockpit | opus | The camera sits inside or under the body, so you can't tell it's a pickup: you only see flat, untextured slab panels with tyre and wheel-arch shapes sticking through the floor. The geometry is very low-poly and the tread texture is blotchy and stretched. |
| z8ufre | reference | cockpit | sonnet | The camera is inside or under the model, showing only flat untextured panels and clipped cylinders, so it can't be recognised as a 4x4 pickup at all. |
| 38dmse | reference | handle | fable | Extreme close-up shows only flat untextured colour blocks: no door seams, handle, hinges, tyre tread or cabin behind opaque grey glass, with a coarse faceted wheel arch and a grey slab that appears to float beside the body. |
| 38dmse | reference | handle | opus | Up close the door is a flat green slab with no handles, panel seams, hinges or texture, the glass is opaque grey with no cabin visible, and the tyre has no tread. |
| 38dmse | reference | handle | sonnet | Up close the side is a huge blank flat slab with no door seams, handles, hinges or texture, and the glass is opaque flat grey with no cabin behind it. |
| 49zyxr | reference | side | fable | Flat-colour blockout with no functional detail: no door seams, handles, tyre tread or panel lines, opaque glass with no cabin behind it, and a tiny pyramid cab on a low, toy-like body that does not read as a 4x4. |
| 49zyxr | reference | side | opus | Very low-poly blockout. It has flat untextured colours and opaque glass with no cabin behind it. There are no door lines, handles or tyre tread. The wheels are faceted and the cab is oddly placed and has no visible bed. |
| 49zyxr | reference | side | sonnet | No up-close detail: no door seams, handles, hinges or tyre tread, and the window is an opaque flat panel with no cabin behind it. |
| cutume | ours_intact | truck_3q | fable | Body is a set of flat boxy slabs with rust splotches painted on as decals; no dents or panel deformation, the front wheel arch is a crude cut-out, and the cab and roof sit on the body like separate blocks. |
| cutume | ours_intact | truck_3q | opus | The body is made of boxy, flat slab panels. The damage is only painted-on rust decals with no real dents, and the rear bed and wheel arches look blocky and simplified. |
| cutume | ours_intact | truck_3q | sonnet | The body is flat, slab-like boxes with no dents or real damage, only repeated rust splotches pasted on, so the panels read as plastic blocks rather than pressed metal. |
| 3nzj3c | ours_broken | side | fable | Damage reads as painted-on decals: flat cut-out holes and tears on perfectly flat slab panels with no deformation, plus a Voronoi-style glass crack pattern that looks like wireframe rather than shattered glass. |
| 3nzj3c | ours_broken | side | opus | Damage looks painted on rather than modelled: the bullet holes are flat dark decals on panels that don't deform, and the glass cracks are uniform line overlays. The blocky bed also has no rear wheel arch, so the rear tyre just sits under a flat panel. |
| 3nzj3c | ours_broken | side | sonnet | Damage reads as pasted-on decals and cut-out holes with flat uniform crack lines and blotchy rust, with no dented or torn metal around any impact. |
| t4gtqw | ours_broken | cabin | fable | Damage is unconvincing: identical clean-edged polygonal holes punched in doors and hood with no deformation, and glass cracks look like a uniform Voronoi stained-glass pattern rather than impact fractures. |
| t4gtqw | ours_broken | cabin | opus | The damage reads as procedural decals: the holes are flat geometric cut-outs with no deformed metal, the rust patches look stamped on, and the cracks are a uniform Voronoi pattern on every window. The hood is also much too long and flat for the cab. |
| t4gtqw | ours_broken | cabin | sonnet | Damage reads as fake: crisp polygonal cut-out holes and uniform Voronoi-line glass cracks with no dents, torn edges or impact points. |
| 47s9g2 | ours_intact | front | fable | Huge featureless slab of a front bumper/valance hides the wheels and dwarfs the narrow track, with blank white headlights and no mirrors or wipers, so the front reads as a boxy toy rather than a real 4x4. |
| 47s9g2 | ours_intact | front | opus | The front bumper is a huge, flat, boxy slab that hangs low and hides most of the wheels. The cab is narrow compared with the wide body. Together these make the truck look top-heavy and toy-like rather than like a believable 4x4 pickup. |
| 47s9g2 | ours_intact | front | sonnet | The front end is a flat, slab-like block: an oversized featureless bumper hides almost all the wheels, and there are no dents or breakage, only sparse rust speckles. |
| 5vqf7r | ours_broken | handle | fable | Damage reads as fake: hexagonal cookie-cutter holes punched in flat panels with no surrounding deformation, and Voronoi-cell 'cracked' glass that looks like stained-glass leading rather than impact fractures. |
| 5vqf7r | ours_broken | handle | opus | The holes in the panels look like flat cut-outs with blocky rims and no bent metal around them. The doors look like boxy slabs with inset panels, and the cabin sits on a thin support that floats above the ground. |
| 5vqf7r | ours_broken | handle | sonnet | The door holes are flat polygonal cut-outs with no dents, torn edges or bent metal, and the glass cracks are a uniform Voronoi pattern, so the damage looks procedural. |
| nz3d2z | reference | truck_3q | fable | Flat-colour low-poly blockout with no textures or functional detail: opaque glass with no cabin, no door seams or handles, no tyre tread, and toy-like stubby proportions with low ride height that don't read as a 4x4. |
| nz3d2z | reference | truck_3q | opus | Flat untextured low-poly blockout: opaque windows with no cabin behind them, treadless tyres, no door seams or handles, a block-shaped mirror, and a stubby bed and low ride height that don't read as a 4x4. |
| nz3d2z | reference | truck_3q | sonnet | No close-up detail: flat single-colour surfaces, opaque windows with no cabin, no door seams, handles or tyre tread. |
| zn7f5r | ours_intact | side | fable | Boxy, slab-sided body with no real wheel arches or panel deformation: rust is flat stamped-on blotches and the wheels sit under a body that looks like extruded boxes rather than pressed panels. |
| zn7f5r | ours_intact | side | opus | Blocky, primitive-like body with no wheel arch cutouts: the tyres clip straight into flat-bottomed fenders, and the side mirror sits behind the glass inside the cabin instead of outside the door. |
| zn7f5r | ours_intact | side | sonnet | Flat, slab-like body panels with repeated splotchy rust decals and no real dents or breakage, so the surfaces read as painted boxes rather than worn sheet metal. |
| 7d443s | ours_intact | wheel | fable | Tyre pokes through the wheel-arch lip and sits skewed in the arch, with blocky tread lugs and flat slab body panels showing only painted-on rust, no real dents or panel deformation. |
| 7d443s | ours_intact | wheel | opus | The front wheel sticks out past the body and isn't seated in the wheel arch, so it looks bolted onto the side. The tyre tread is made of separate blocky boxes, and the rust is only painted on, with no dents in the panels. |
| 7d443s | ours_intact | wheel | sonnet | The rear wheel sits out of the arch and overlaps the body panel, with no wheel well, axle or suspension behind it, so the wheels look floating and clipped on. |
| 2e23ds | ours_dented | side | fable | Boxy, slab-sided body with no real wheel arches (wheels sit under a flat-cut body) and rust that is only repeated painted-on blotches with no dents or panel deformation. |
| 2e23ds | ours_dented | side | opus | Proportions are off: the wheels sit too far inboard, leaving very long front and rear overhangs. The rust is flat, repeated stamp-like patches on perfectly smooth, undented panels, and the side mirror seems to sit inside the glass. |
| 2e23ds | ours_dented | side | sonnet | Flat, slab-like body panels with repetitive splotchy rust decals and no real dents or edge wear, so it reads as a painted box model rather than weathered, damaged sheet metal. |
| z28786 | blockout | cabin | fable | Untextured grey blockout: solid cabin block with no windows, doors, handles or lights, a featureless disc for a wheel, and no materials or panel detail at all. |
| z28786 | blockout | cabin | opus | An untextured blockout made of plain grey boxes: there's no glass, door, handle or tyre tread, and the flat disc wheel sits outside the body with no proper wheel arch. |
| z28786 | blockout | cabin | sonnet | This is an untextured grey blockout of primitive boxes and plain cylinder wheels, with no glass, doors, tyres, cabin or surface detail. |
| 97hxa4 | ours_broken | rear | fable | No wheels or tyres visible from the rear and the bumper appears to float below the body; tailgate holes are crude polygonal cut-outs and the cracked glass reads as a flat Voronoi line pattern. |
| 97hxa4 | ours_broken | rear | opus | The tailgate holes are clean, faceted hexagon cutouts showing blocky inner geometry, with no torn or bent metal edges, and no tyres are visible below the bumper, so the truck looks like it has no wheels. |
| 97hxa4 | ours_broken | rear | sonnet | The tailgate holes are flat polygonal cut-outs with faceted plates inside, no torn or bent metal, so they read as modelling errors rather than damage. |
