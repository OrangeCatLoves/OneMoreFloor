# Player character reference audit - 4 December 2026

> **Retired 10 December 2026:** the owner cancelled the Codex character work and requested deletion of all generated models. The observations below are historical; their proposed build/continuation steps are no longer authorised. See README.md.

Pre-modelling analysis for the owner's replacement character-preview request.
No character generator, model, material or preview application was changed by
this audit. The owner rejected Claude Code's first draft. The request is for
five young men and five young women, clothing/hair/accessory choices, and a
rotatable preview, with fidelity to the four Trivia reference players.

## Exact source files

- `../concept/floors/trivia/trivia_tier1_game-show-wide_01.png`
- `../concept/floors/trivia/trivia_tier1_game-show-stage_02.png`
- `../concept/floors/trivia/trivia_tier1_game-show-reverse_03.png`

All are 1672 x 941. They are the owner's original ChatGPT references, not
renders of the existing generated meshes. The stage image is strongest for
the full rear/three-quarter silhouette, garment layers, backpacks and shoes.
The reverse image is strongest for faces, expressions and front garment
details. The wide image checks how the four designs read together at distance.
The host and audience are not the player design targets.

## Four designs actually shown

| Anchor | Visible features to preserve |
|---|---|
| Teal man | Tall swept chestnut quiff, irregular layered locks, full dark beard/moustache with a shaped cheek boundary, expressive brows, broad smiling mouth, teal zip hoodie, charcoal cargo trousers, brown/black boots, compact dark-brown backpack with brass fittings. |
| Coral man | Compact dark curls, shorter full beard, broad open smile, coral zip hoodie, charcoal cargo trousers, dark boots, same backpack family. Hair silhouette must consist of overlapping curl groups rather than bumps embossed on a cap. |
| Mustard woman | Brown hair gathered into a high loose bun, swept front strands and loose strands at the temples, lifted cheeks and open smile, mustard zip hoodie, charcoal cargo trousers, brown/black boots, backpack. Keep the garment's relaxed bulk rather than an exaggerated hourglass body. |
| Lavender woman | High plum-brown ponytail, swept side/front section with a visible tie and curved locks, lively eyes and smiling cheeks, lavender zip hoodie, charcoal cargo trousers, boots and backpack. |

Only two men and two women are supplied. The remaining three designs per
gender are necessarily new variants. They must be labelled as variants, never
claimed to be literal copies of people absent from these images. The proposed
four-reference-plus-six-variant plan has been sent to the owner for approval.

## Shape and surface specification

| Part | What the references show | Consequence for modelling and review |
|---|---|---|
| Overall physique | Stylised young adults with relatively large heads, compact necks, substantial hands/boots, rounded shoulders and believable body mass under relaxed clothing. | Match projected full-body silhouettes in the stage view before treating a numerical head/body ratio as settled. Perspective and poses prevent an exact anatomical ratio from these images alone. Avoid skinny tubular limbs and abrupt shoulder spheres. |
| Skull and face | A coherent forehead/temple/cheek/jaw surface; cheeks rise into the lower eyelids when smiling. Men's beard shapes broaden the lower-face silhouette; women's jaws are softer. | Model connected facial planes and expression together. Enlarging the eyeballs or carving a crescent hole into a generic head is insufficient. |
| Eyes and brows | Rounded almond openings, shaped upper/lower lids, dark iris/pupil structure, small bright highlights, substantial curved brows. Gaze follows the host. | Eyelids must seat into the face and wrap the eyes. Avoid exposed floating eyeballs, a uniform dark eyelash wire and large rectangular catchlights dominating the eyes. Individual iris details are not fully resolvable. |
| Nose and ears | Rounded nose bridge/tip/nostril wings, soft transitions into cheeks, ears with helix and inner recesses. | Check profile and three-quarter silhouette as well as front. Nose size cannot be selected from a generic male/female preset. |
| Smile | Raised corners, lifted cheeks, teeth beneath a shaped upper lip, a dark mouth cavity and a visible lower lip/chin transition. | The expression must affect cheeks, eyelids and nasolabial area. Avoid a flat white tooth slab and an empty triangular mouth. Exact tooth divisions are not resolved in the source. |
| Hair | Strong directional locks with overlapping silhouettes, broad clumps subdivided by finer grooves and highlight bands; different flow around parting, temples, bun and ponytail. | Build the primary lock volumes and their roots/overlaps first. Dense evenly spaced grooves on a smooth helmet do not match the reference. No individual-strand ground truth exists at this resolution. |
| Beard | Shaped moustache and beard following the jaw and cheeks, with the lips kept clear and a readable boundary at the neck. | Avoid the current shiny shell extending down the neck like a helmet strap. Retain separate moustache/cheek/chin flow and restrained roughness. |
| Hoodie | Visible hood opening and lining, shoulder and sleeve transitions, centre zipper and pull, drawstrings, cuffs/hem, pockets and small sleeve badges. Fabric gathers at elbows, wrists, waist and backpack contact. | Model cloth with thickness, seam direction and folds caused by pose/tension. Keep skin, undershirt, hood lining and outer shell separate. Check for trouser/body breakthrough at the hem. Small badge graphics are not legible enough for exact transcription. |
| Cargo trousers | Loose thigh/seat volume, flap pockets, knees that bend, folded fabric stacking above boots, varied longitudinal creases. | Replace cylindrical legs and evenly spaced horizontal ankle rings. Pocket flaps, seams and fastenings should conform to the cloth. |
| Shoes | Rounded toe, substantial outsole, layered upper, heel and ankle structure; laces/seams are partly visible. | Preserve grounded weight and shoe silhouette. Hidden sole tread and obscured lace patterns require reconstruction. |
| Backpack | Compact dark leather/canvas body, shaped flap, raised pockets, top handle, shoulder straps, edging and brass buckles/studs. | Straps must follow shoulders and terminate on the pack; straps compress the hoodie. Avoid the current pale rounded-box pack. Material differentiation needs restrained leather sheen and fabric roughness. |
| Hands | Five fingers, curved around/resting on the podium edge, knuckles and softened palm volume. | Check finger separation and joints in close-up and keep gestures natural. The underside and complete palm detail are not shown. |
| Shading | Smooth three-dimensional modelling, soft warm key light, amber rim/bounce, darker occlusion in garment layers, selective eye/hair/leather highlights. No continuous black comic outline. | Compare under both neutral inspection light and a reference-like warm rig. Do not use strong lighting or low exposure to hide geometry faults. Render colour depends on lighting and tone mapping as well as material colour. |

## Actual pixel samples

Median RGB of a 5 x 5 patch in `reverse_03`, centred at the coordinates below
(origin at the top-left). These are **lit image sRGB values**, not recovered
material base colours. Do not paste them into linear shader inputs and claim
an exact colour match. Lighting, colour-space conversion and tone mapping must
be calibrated using rendered output.

| Patch | Centre x,y | Hex | RGB |
|---|---|---|---|
| Teal sleeve | 1530,510 | #3C92A5 | 60,146,165 |
| Coral sleeve | 868,475 | #F36155 | 243,97,85 |
| Mustard sleeve | 1190,474 | #F98F0C | 249,143,12 |
| Lavender sleeve | 572,476 | #A15C9E | 161,92,158 |
| Charcoal trouser | 1537,738 | #442E31 | 68,46,49 |
| Chestnut hair shadow | 1496,334 | #31150D | 49,21,13 |
| Dark curl shadow | 789,336 | #1D0E0A | 29,14,10 |
| Ponytail shadow | 476,358 | #160A0B | 22,10,11 |
| Warmly lit cheek | 1134,375 | #ED704E | 237,112,78 |
| Boot upper | 1537,820 | #362832 | 54,40,50 |

## Existing draft: observed discrepancies

Inspected `Temp/characters/closeup-threequarter.jpg`,
`lineup-threequarter.jpg`, and `outfits-back.jpg`, plus the generator and preview
source. These are the existing draft, not new Codex output.

- Hair forms are too smooth and cap-like; shallow regular grooves replace
  overlapping swept locks. Bun/ponytail roots do not reproduce the reference flow.
- Eye sockets, lids and cheeks do not form the reference's expressive face.
  Brows look attached, and the mouth/teeth read as a cut-out slit rather than
  a smile involving the whole face.
- Beard material/shape reads as a shiny rigid shell and extends too far down
  the neck. Skin is pale and waxy in the existing studio captures.
- Sleeves and legs read as inflated tubes. Cloth folds and fabric thickness
  do not describe the actual pose, layering or backpack pressure.
- The rear outfit capture visibly shows garment/body intersections near the
  waist. The backpack's colour, flap, pockets and proportions differ substantially.
- The neutral studio lighting differs from the theatrical reference. Lighting
  changes alone cannot repair the shape discrepancies above.

The current generator uses blended distance-field shapes, then meshes them.
That technique can remain useful for supporting volumes, but raising its
resolution alone will not correct these silhouettes or facial landmarks.
The next build should use deliberately shaped face surfaces, eyelids, hair
locks and garment layers rather than merely denser versions of the same forms.

## Preview and proposed implementation sequence

The existing `tools/blender/characters/preview/index.html` already provides
rotation/zoom, design selection, skin and hair colours, tops, bottoms, shoes,
accessories and a copy-selection function. Its packaging script wraps male and
female GLBs plus `characters.json` for Claude's private Artifact host. Retain
useful interaction code; replace the displayed geometry and calibrate its
lighting. Publishing to that same private Claude Artifact requires a connection
not exposed in this Codex session; a local browser preview can use the source.

The owner authorised this sequence on 4 December 2026: "Just proceed with
designing the characters for me. I want to see the preview at the end."
The replacement preview and its visual findings are documented in
`README.md` and `review-02/visual-review.md`. The sequence below records the
approved scope; it is not a claim that the resulting likeness has been accepted.

1. Reconstruct the teal man and mustard woman as the first two reference
   anchors. Compare silhouette and facial landmarks at matching views before
   multiplying the designs. Use the other two players as cross-checks.
2. Complete the coral man and lavender woman, including separate garment,
   hair, shoe and backpack pieces. Record visible mismatches after every review.
3. Add three variants per gender in the same established proportions/material
   language, then the interchangeable wardrobe choices. Label these as variants.
4. Review the actual exported meshes in the browser, not only Blender renders.
   Include reference comparisons, face/body/back views and neutral/warm light.
   Check outfit combinations for penetrations, floating attachments and seams.
5. Report unresolved visual differences honestly; update provenance and handoff.
   Preview approval precedes rigging/gameplay integration. No change to the
   Trivia room or its working code is part of this task.

## Fidelity limit

The references do not specify hidden topology, back-of-eye anatomy, all clothing
interiors, exact material parameters, every hair strand, or the six additional
designs. Fronts are partly hidden behind podiums; faces occupy small regions
of room-wide images. A 100% verifiable 3D recreation of every micro-detail is
therefore not a supportable promise. Match the visible evidence closely, keep
unseen reconstruction explicit, and do not report an indistinguishable result
unless the comparisons actually justify it.

## F1 facial measurement pass — 5 December 2026

The owner rejected the focused F1 rebuild as well. The next iteration uses the
same unmodified `reverse_03.png`, with a face crop at **x 1117, y 329, width 106,
height 91** pixels. Dark-pixel pupil centroids in manually selected eye patches
are approximately **(1131.82, 363.55)** and **(1148.45, 365.68)**. The separation
is about **16.77 pixels**, with the near pupil about **2.14 pixels lower**. These
are image measurements, not anatomical dimensions; the low pixel count gives
substantial uncertainty to any inferred 3D ratio.

The previous study placed the eyes too far apart relative to the smile and
tilted their line in the wrong direction. The new head narrows their spacing,
deepens the sockets, changes the nose/cheek/jaw profiles, raises the brows and
widens and flattens the grin. The rear jaw now rises toward the ear. The eye
surfaces, lids and upper lash share the actual fitted opening, and head posing
transforms authored normals as well as positions.

`build_portrait.py` records the projected model pupils. The comparison page
scales and translates the rendered image using these two landmarks; it neither
warps the face nor projects reference pixels onto the mesh. Matching two
landmarks is a framing aid, **not evidence that the face is a faithful match**.
The remaining visual differences and browser checks belong in
`review-04/visual-review.md`.
