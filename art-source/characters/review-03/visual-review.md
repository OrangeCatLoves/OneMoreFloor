# Character rebuild: F1 — 5 December 2026

The owner rejected the previous ten-character preview. This iteration rebuilds
the mustard-hoodie woman first. **It does not complete the ten-character request,
and it does not reach the original reference's quality.** The other nine designs
are unchanged in the earlier preview. Do not confuse working browser controls
with acceptance of the art.

## What changed

- Replaced the overlapping primitive face with a continuous shaped head,
  coordinated cheek/jaw/nose profiles, fitted eye openings and a seated smile.
  Rebuilt lids, lip surfaces, teeth, nostrils and the exposed eye surfaces.
- Rebuilt the hair crown and swept locks, added face-framing strands and a bun
  tie, corrected scalp intersections, and added a directional fibre normal map.
- Replaced the trouser seat/leg union with connected garment panels. The thigh,
  knee and ankle folds are deformations of the garment surface.
- Rebuilt the hoodie and relaxed sleeves; removed the exposed shoulder caps,
  waistband breakthrough and raised fold strips. Changed the hood opening,
  zipper height, cuffs, hem, pockets, drawstrings and fitted sleeve patches.
- Rebuilt the hands, rounded the pack body, and fitted its shoulder straps and
  adjusters to the actual hoodie surface. Boots and some pack hardware reuse
  the previous authored components.
- Added a focused 3D comparison page. The original reference crop and rejected
  render can be switched beside the real exported GLB. No generated illustration
  substitutes for geometry.

## Render/compare/fix loop

The saved final captures are in this directory; intermediate Blender images
were overwritten during iteration and are not presented as an archived history.

1. Close-up renders showed protruding eyes, a mouth cavity outside the chin,
   detached hair roots and scalp breakthroughs. Re-fitted the exposed eye and
   mouth surfaces, changed the chin profile and rebuilt the scalp/locks.
2. The lid and lip offsets used a different facial-depth formula from the head.
   Corrected the shared surface evaluation, then blended eyelid edge normals
   and matched its complexion attributes to the adjacent skin.
3. Full-body renders exposed sleeve-root caps and trousers outside the hoodie.
   Moved the sleeve roots inside the torso, narrowed the concealed trouser waist
   and adjusted the hem. Removed several unsuccessful hair-shape experiments.
4. Browser capture revealed white skin: the glTF exporter did not preserve the
   Blender colour multiplication node. Baked that multiplier into the vertex
   colours and exported a standard colour input. Verified the actual GLB again.
5. Browser views exposed floating strap routes, a collar ring, projecting sleeve
   patches and unnatural bun flyaways. Re-fitted the straps and patches to the
   garment, corrected the collar material and removed those flyaways.
6. Consolidated the GLB by material to reduce hundreds of small draw calls.
   The saved blend retains individually named parts for further modelling.

## Remaining differences — substantial

| Area | What still falls short |
|---|---|
| Face likeness | The cheeks, eye sockets and jaw are cleaner but still generic. The reference has a more convincing adult face and sculpted transitions around the smiling cheeks, nose and mouth. |
| Expression | The upward gaze and head tilt are present, but the eyes/brows and smile do not convey the same energy. The teeth/lips remain too regular; some mouth-corner transitions still read mechanically. |
| Hair | The silhouette is more coherent, but the large swept masses are too solid. The bun is too orderly; the reference has softer overlapping locks and finer irregular highlights. The fibre map cannot replace those missing volumes. |
| Hoodie | The fabric is continuous and its details are seated more consistently. It still looks too uniform and stiff, particularly at the hood, front panel and hem. The reference's hood has more soft, folded weight. |
| Body and pose | This remains a straight standing inspection pose, with relatively broad shoulders and stiff hands. It does not reproduce the relaxed podium gesture or its cloth tension. Proportions require further reference comparison. |
| Equipment | The rounded pack body is improved, but the flap/pockets and retained boot construction still read as simple manufactured forms. Some details remain less natural than the reference. |
| Light/materials | Warm and neutral browser rigs are available. They are inspection lights, not a recreation of the theatre. Skin softness, leather variation and hair highlight breakup remain weaker. |

These differences are not explained away by low source resolution or hidden
surfaces. The visible reference establishes a clear quality bar. The analytic
surface construction has improved continuity but has not supplied the sculpted
facial anatomy, expression and hair volumes needed for the requested likeness.

## Evidence and checks

- `F1-reference-comparison.jpg`: the actual GLB beside the unchanged source crop.
- `F1-before-comparison.jpg`: the actual GLB beside the rejected-model capture.
- `F1-full.jpg`, `F1-face.jpg`, `F1-back.jpg`: inspection views.
- `F1-neutral-back.jpg`: neutral-light check.
- `laptop-preview.jpg`: 1366 × 768 layout.
- `browser-audit.json`: exported counts, finite-position check, view/light/tab/
  rotation checks and browser exceptions. Zero script exceptions were observed.
- Blender full build/export completed; Python modules and the browser review
  script pass syntax checks. No additional packages were installed.

The native source and GLB are local, ignored design outputs under
`art-source/characters/preview/hero/`. They are unrigged and too dense for a
finished player asset. No Unity integration or gameplay tests were performed.
Nothing here is approved for game import. Continue the likeness work on this
anchor before multiplying the same unresolved problems across the cast.
