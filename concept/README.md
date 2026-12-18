# Concept art: mood reference only

`side_v2.png` is the reference. It sets the look; it is not a drawing to copy.
**Wherever the concept and `contract.yaml` disagree, the contract wins.**

## What we take from side_v2

- Bull bar: welded tube frame across the front (how far it sticks out is in `contract.yaml` → `addons.bull_bar`)
- Rear light cage: tube guards over the tail lights (`addons.rear_light_cage`)
- Roof rack: tube rack carrying a spare wheel and jerrycans
- Armour plates: bolted, riveted scrap-metal panels over the doors, bed sides and fenders
- Rust and paint: rust streaks, faded and chipped grey-blue paint, bare metal at the edges

## What we ignore

- Every size and proportion: wheel diameter, wheelbase, cab and roof height, body length,
  overhangs, ground clearance. These come only from `contract.yaml`.
- Exact shapes and placement of the add-ons: the contract gives sizes, the build scripts give shapes.
- Real-brand cues: grilles, badges, lights that look like any real make.

## Files

- `side_v1.png`, `side_v2.png`: image edits of `render/blockout_side.png` (prompts: `prompt_v1.txt`, `prompt_v2.txt`)
- `*_measured.png`, `*_measure.json`: proportion checks from `tools/measure_side.py`
- `side_v1.json`, `side_v2.json`: API call metadata. Costs are in `../costs.md`.
