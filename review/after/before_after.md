# Panel before / after (Step 10: panel rerun after the fixes)

Each cell: the judge's mean of the five rubric scores (1-10), before -> after (change). Before: review/panel_report.md. After: review/after/panel_report.md. Same views, rubric, prompt and judges; fresh blind ids.

| subject | view | fable | opus | sonnet |
|---|---|---|---|---|
| ours_intact | truck_3q | 4.8 -> 4.6 (-0.2) | 5.6 -> 4.4 (-1.2) | 5.4 -> 5.2 (-0.2) |
| ours_intact | wheel | 4.2 -> 4.6 (+0.4) | 4.6 -> 4.6 (+0.0) | 5.2 -> 5.6 (+0.4) |
| ours_intact | handle | 4.2 -> 4.2 (+0.0) | 4.4 -> 4.4 (+0.0) | 5.0 -> 5.4 (+0.4) |
| ours_intact | cabin | 4.2 -> 4.4 (+0.2) | 5.4 -> 4.6 (-0.8) | 5.0 -> 5.0 (+0.0) |
| ours_intact | cockpit | 3.2 -> 3.4 (+0.2) | 3.6 -> 3.8 (+0.2) | 5.0 -> 5.0 (+0.0) |
| ours_intact | front | 4.8 -> 5.6 (+0.8) | 5.0 -> 5.2 (+0.2) | 4.8 -> 4.8 (+0.0) |
| ours_intact | side | 4.8 -> 4.6 (-0.2) | 5.0 -> 4.6 (-0.4) | 5.2 -> 5.4 (+0.2) |
| ours_intact | rear | 4.2 -> 5.0 (+0.8) | 4.8 -> 4.8 (+0.0) | 5.2 -> 4.8 (-0.4) |
| ours_dented | truck_3q | 5.0 -> 4.8 (-0.2) | 5.6 -> 5.2 (-0.4) | 5.2 -> 5.2 (+0.0) |
| ours_dented | wheel | 4.6 -> 4.4 (-0.2) | 4.6 -> 4.4 (-0.2) | 5.0 -> 5.2 (+0.2) |
| ours_dented | handle | 4.2 -> 4.2 (+0.0) | 4.2 -> 4.4 (+0.2) | 5.2 -> 5.0 (-0.2) |
| ours_dented | cabin | 4.2 -> 4.2 (+0.0) | 4.6 -> 5.0 (+0.4) | 5.4 -> 5.2 (-0.2) |
| ours_dented | cockpit | 3.4 -> 3.4 (+0.0) | 3.4 -> 3.0 (-0.4) | 5.0 -> 5.0 (+0.0) |
| ours_dented | front | 4.8 -> 5.4 (+0.6) | 5.6 -> 5.2 (-0.4) | 4.8 -> 5.2 (+0.4) |
| ours_dented | side | 5.0 -> 4.2 (-0.8) | 4.8 -> 4.2 (-0.6) | 5.4 -> 5.4 (+0.0) |
| ours_dented | rear | 4.6 -> 4.8 (+0.2) | 4.8 -> 5.2 (+0.4) | 4.8 -> 5.2 (+0.4) |
| ours_broken | truck_3q | 5.0 -> 4.0 (-1.0) | 5.0 -> 4.8 (-0.2) | 5.4 -> 5.0 (-0.4) |
| ours_broken | wheel | 4.0 -> 3.6 (-0.4) | 4.2 -> 4.2 (+0.0) | 4.4 -> 4.4 (+0.0) |
| ours_broken | handle | 4.2 -> 4.4 (+0.2) | 4.8 -> 4.6 (-0.2) | 4.8 -> 4.4 (-0.4) |
| ours_broken | cabin | 4.4 -> 4.4 (+0.0) | 5.0 -> 4.4 (-0.6) | 4.8 -> 4.4 (-0.4) |
| ours_broken | cockpit | 3.4 -> 3.8 (+0.4) | 4.0 -> 4.2 (+0.2) | 5.0 -> 4.4 (-0.6) |
| ours_broken | front | 4.6 -> 5.0 (+0.4) | 5.2 -> 4.8 (-0.4) | 5.0 -> 5.2 (+0.2) |
| ours_broken | side | 5.0 -> 4.8 (-0.2) | 4.8 -> 4.6 (-0.2) | 4.6 -> 4.6 (+0.0) |
| ours_broken | rear | 4.0 -> 3.8 (-0.2) | 4.6 -> 4.6 (+0.0) | 4.4 -> 4.0 (-0.4) |

## Per subject, all views

| subject | judge | before | after | change |
|---|---|---|---|---|
| ours_intact | fable | 4.30 | 4.55 | +0.25 |
| ours_intact | opus | 4.80 | 4.55 | -0.25 |
| ours_intact | sonnet | 5.10 | 5.15 | +0.05 |
| ours_dented | fable | 4.47 | 4.42 | -0.05 |
| ours_dented | opus | 4.70 | 4.58 | -0.12 |
| ours_dented | sonnet | 5.10 | 5.17 | +0.07 |
| ours_broken | fable | 4.33 | 4.22 | -0.11 |
| ours_broken | opus | 4.70 | 4.53 | -0.17 |
| ours_broken | sonnet | 4.80 | 4.55 | -0.25 |

## Per criterion, our three states together

| judge | criterion | before | after | change |
|---|---|---|---|---|
| fable | up_close | 4.79 | 4.87 | +0.08 |
| fable | silhouette | 4.66 | 4.71 | +0.04 |
| fable | materials | 4.84 | 4.79 | -0.04 |
| fable | damage | 3.37 | 3.46 | +0.08 |
| fable | game_ready | 4.17 | 4.17 | -0.00 |
| opus | up_close | 5.38 | 5.25 | -0.13 |
| opus | silhouette | 4.41 | 4.29 | -0.12 |
| opus | materials | 5.42 | 5.08 | -0.33 |
| opus | damage | 3.75 | 3.71 | -0.04 |
| opus | game_ready | 4.71 | 4.42 | -0.29 |
| sonnet | up_close | 5.59 | 5.58 | -0.00 |
| sonnet | silhouette | 5.88 | 6.00 | +0.13 |
| sonnet | materials | 5.13 | 5.04 | -0.08 |
| sonnet | damage | 3.46 | 3.50 | +0.04 |
| sonnet | game_ready | 4.96 | 4.66 | -0.30 |

## Still weak after this pass (from the rerun's weakest-point replies, review/after/panel_report.md)

- Dents: on the dented state most replies still say "no dents, rust painted on flat panels". The dents
  are geometry now (4-7.5 cm), but the flat Solid-view light of the review renders hardly shows them.
- Holes: the torn edges have thickness and curled lips, yet still read as "flat polygonal cut-outs",
  "chunks poking through" (tailgate) or "mesh errors".
- Wheels: front view now "narrow, tucked under the body"; rear view shows no wheels, so the truck
  "seems to float"; a few wheel views still say "sits oddly in the arch".
- Outside this pass: uniform Voronoi glass cracks read as stained glass (most broken replies), flat
  untextured interior, blurry decal-like rust, boxy slab body and long hood.

Next pass (not done: this request allowed one pass): review renders with light that shows panel
shape, so dents can read; torn lips wider than one quad row; then the glass crack pattern.
