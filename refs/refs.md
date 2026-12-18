# References

Guidance only. **No image files are downloaded or stored in this repo.** Every photo below was
checked on its commons.wikimedia.org file page, and its license and author were re-confirmed
through the Commons API (`prop=imageinfo&iiprop=extmetadata`) on 2026-12-09.
Only clear licenses are accepted: Public domain, CC0, CC BY, CC BY-SA.

All of these show real makes. The truck is fictional: no badges, grilles or brand shapes are copied.
If any of these images is ever shipped or redistributed, credit the author, and for CC BY-SA
files apply the same license to that redistribution.

## Photo references

| # | Use | File (Commons page) | Author | License | Useful for |
|---|---|---|---|---|---|
| P1 | pickup | [2016 Toyota HiLux Invincible D-4D 4WD 2.4 Side](https://commons.wikimedia.org/wiki/File:2016_Toyota_HiLux_Invincible_D-4D_4WD_2.4_Side.jpg) | Vauxford | CC BY-SA 4.0 | clean side profile, double-cab proportions |
| P2 | pickup | [2017 Ford Ranger Wildtrak 4X4 facelift 3.2 Front](https://commons.wikimedia.org/wiki/File:2017_Ford_Ranger_Wildtrak_4X4_facelift_3.2_Front.jpg) | Vauxford | CC BY-SA 4.0 | front 3/4, grille and bumper volumes |
| P3 | pickup | [2017 Nissan Navara Tekna DCi 2.3 Front](https://commons.wikimedia.org/wiki/File:2017_Nissan_Navara_Tekna_DCi_2.3_Front.jpg) | Vauxford | CC BY-SA 4.0 | double-cab front 3/4 |
| P4 | pickup | [2016 Mitsubishi L200 Barbarian Di-D 2.4](https://commons.wikimedia.org/wiki/File:2016_Mitsubishi_L200_Barbarian_Di-D_2.4.jpg) | Vauxford | CC BY-SA 4.0 | 3/4 view, cab-to-bed line |
| P5 | pickup | [2017 Isuzu D-Max Hi-Lander 1.9 Ddi Z-Prestige Double-Cab](https://commons.wikimedia.org/wiki/File:2017_Isuzu_D-Max_Hi-Lander_1.9_Ddi_Z-Prestige_Double-Cab.jpg) | Chanokchon | CC BY-SA 4.0 | body sides and wheel arches |
| P6 | pickup | [2016 Toyota Tacoma](https://commons.wikimedia.org/wiki/File:2016_Toyota_Tacoma_.jpg) | Slapotoic | CC BY-SA 4.0 | off-road stance, ground clearance |
| A1 | armour | [IraqiNationalGuardtechnical](https://commons.wikimedia.org/wiki/File:IraqiNationalGuardtechnical.JPG) | MatthewVanitas | CC BY-SA 3.0 | real pickup technical, mount in the bed |
| A2 | armour | [Armored Toyota HiLux, Plasan Sasa company](https://commons.wikimedia.org/wiki/File:Armored_Toyota_HiLux,_Plasan_Sasa_company.jpg) | Israel Police | CC BY-SA 3.0 | how armour panels sit on a pickup body |
| A3 | armour | [Lada 4x4 technical](https://commons.wikimedia.org/wiki/File:Lada_4x4_technical.jpg) | Vitaly V. Kuzmin | CC BY-SA 4.0 | improvised build details |
| R1 | rust | [Abandoned pickup at Kelvin A. Lewis farm in Creeds 3](https://commons.wikimedia.org/wiki/File:Abandoned_pickup_at_Kelvin_A._Lewis_farm_in_Creeds_3.jpg) | PumpkinSky | CC BY-SA 3.0 | abandoned pickup, weathering, overgrowth |
| R2 | rust | [Rusty Ford Truck, Old Metal, NB 7-25-13](https://commons.wikimedia.org/wiki/File:Rusty_Ford_Truck,_Old_Metal,_NB_7-25-13_(10784237423).jpg) | inkknife_2000 | CC BY-SA 2.0 | heavy panel rust, texture reference |
| R3 | rust | [T1 pickup (2)](https://commons.wikimedia.org/wiki/File:T1_pickup_(2).jpg) | Palauenc05 | CC BY-SA 4.0 | rotted-through, holed sheet metal |
| R4 | rust | [Rusted car, Strezlecki Track](https://commons.wikimedia.org/wiki/File:Rusted_car,_Strezlecki_Track.jpg) | PookieFugglestein | CC0 | desert-bleached rust, paint loss |
| X1 | damage | [Accidented Car, Ooops Vauxhall Astra](https://commons.wikimedia.org/wiki/File:Accidented_Car,_Ooops_Vauxhall_Astra.jpg) | Leonora (Ellie) Enking | CC BY-SA 2.0 | crumpled panels after a crash |
| X2 | damage | [Altima-Accident](https://commons.wikimedia.org/wiki/File:Altima-Accident.jpg) | Ryanandlenny | CC BY 3.0 | front-end collision, dents and creases |
| X3 | damage | [2017 Pohang earthquake car damage](https://commons.wikimedia.org/wiki/File:2017_Pohang_earthquake_car_damage.jpg) | Sphinx222 | CC BY-SA 4.0 | crushed roof and pillars |

Rejected: `Technical_Liberia.jpg` (marked public domain but "lacking author information"),
`Autounfall1.JPG` (several overlapping licenses plus a custom attribution line).

## Clip environment (CC0, fetched by `tools/fetch_env.py`, not tracked)

| Use | Asset | Author | License |
|---|---|---|---|
| sky and light | [Quarry 03](https://polyhaven.com/a/quarry_03) HDRI, 4k EXR | Sergej Majboroda | CC0 |
| ground | [Gravelly Sand](https://polyhaven.com/a/gravelly_sand) scan, 2k JPG (diffuse, roughness, normal GL) | Dario Barresi | CC0 |

Files and md5 sums: `contract.yaml` `clip.env`. Poly Haven license: https://polyhaven.com/license.

## Dimension sources (used by contract.yaml)

| Key | Vehicle / variant | Source | Values taken |
|---|---|---|---|
| D1 | Toyota Hilux Double Cab 4x4 (UK, 2024) | [Toyota UK Hilux Tech Specs, 2024-05-28 (PDF)](https://media.toyota.co.uk/wp-content/uploads/sites/5/pdf/240528-Hilux-Tech-Specs.pdf) | wheelbase 3,085; front/rear track 1,540/1,550; length 5,325; width 1,855; height 1,815; min. running ground clearance 310; rear overhang 1,255; deck length 1,525, max. width 1,540, height 480; tyres 265/65R17 |
| D2 | Ford Ranger Wildtrak 2023, 2.0L 4-door Pickup 4x4 | [CarExpert, Ranger Wildtrak (2023) specs](https://www.carexpert.com.au/ford/ranger/2023-wildtrak-jowwk55w20221110) | wheelbase 3,270; track 1,620/1,620; length 5,370; width 1,918 (no mirrors); height 1,886; ground clearance 234; tyres 255/65R18 |

All values in mm. Tyre outer diameter = rim × 25.4 + 2 × width × aspect:
265/65R17 → 776 mm, 255/65R18 → 789 mm.
