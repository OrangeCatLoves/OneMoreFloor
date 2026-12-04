# Character preview 2 — visual review, 5 December 2026

## Verdict

Ten selectable 3D character studies and the modular wardrobe are implemented.
The preview is usable for reviewing their design. **The requested 1:1 likeness
has not been achieved.** The visible discrepancies are substantial, particularly
in the faces, hair and clothing's weight. They cannot all be explained by hidden
parts of the references or a different camera. These are unapproved studies,
not final game characters.

The four observed players are M1, M2, F1 and F2. The other six are additional
designs, explicitly marked as new variations. All preview images render the
actual exported geometry. No generated illustration substitutes for a model.

## Iterations and fixes

1. The first head renders showed protruding eyeballs, detached mouth geometry,
   a large grin, repeated hair strips and a beard extending onto the nose.
   Rebuilt the exposed eye surfaces, reduced/seated the mouth and teeth, fitted
   the beard to the jaw and removed the nasal overlap.
2. Corrected reversed hair/eye surface normals. Replaced the repeated crown
   strips with a continuous surface plus fewer broad locks. Smoothed the
   trimmed beard boundary and reduced its exaggerated ribbing.
3. Full-body renders exposed flat shoulder caps, ledges at the hips, pockets
   floating off the torso, black palms and hidden boot laces. Joined the cloth
   volumes into continuous surfaces, fitted details to the cloth/shoe surfaces,
   and supplied the missing skin colour attributes on the palms.
4. Browser review exposed sanitized mesh names hiding all parts. Read the
   original names retained by the loader, including multi-material children.
   The actual exported wardrobe now selects correctly.
5. Corrected the shoulder strap route, sleeve/cuff overlap and hoodie opening.
   Raised/thickened the hood, reduced and lifted the curls, and changed the
   direction of the crown grooves. Removed overlapping eyelid surfaces that
   created double creases and corner intersections.
6. Calibrated the browser to warmer skin pigments and ACES lighting. Improved
   full-body framing, removed the sidebar's horizontal overflow and reset
   rotation when changing views. The full-body check found iris textures
   averaging towards white: replaced polar UVs with planar iris coordinates.

## Remaining differences seen in the comparisons

| Area | Difference from the originals |
|---|---|
| Face silhouette | Jaw, chin, cheek and nose profiles still differ. The studies are too uniform and sculpted compared with the references' fuller, softer faces. |
| Expression | Symmetrical, fixed smiles do not reproduce the raised cheeks, upper-lid shapes, upward gaze, open jaw and animated asymmetry in the references. |
| Eyes | Iris readability is corrected, but the opening shape, brow relationship and soft lid anatomy still differ. F2's green iris is an interpretation; its exact colour is not established by the source. |
| Hair | M1's quiff remains a large smooth mass; the crown channels look repetitive. M2's curls are too regular. Bun/ponytail shapes, flyaways and side locks lack the source's natural variation. |
| Beard | The boundary and mass are too clean and solid. The reference has finer transitions and a more convincing moustache-to-cheek connection. |
| Physique | The neutral stance is rigid. The torso, waist and hip transitions are still generic; the silhouettes do not reproduce the posed reference characters exactly. |
| Clothing | Fabric remains too smooth and taut. Hood opening, neck layering, sleeves, knee folds and ankle bunching need a more deliberate cloth sculpt. The references' small chest pockets are more developed. |
| Backpack | Separate flap, pockets, handle, buckles and fitted straps exist, but the bag remains boxier, harder and more regular than the source. |
| Footwear | Laces and tread are visible, but the boots are too brown and regular; the outsole is too heavy. Sneakers/high tops share too much of the same underlying shape. |
| Materials/light | Warm studio lighting improves the colour relationship, but the reference's soft skin response, hair highlights, cloth shading and theatre light are not reproduced exactly. |
| Micro-details | A number of marks, seams, buttons and folds are reconstructed. They have not been independently verified as exact copies of the small source details. |

The side-by-side images use untouched crops from the reverse reference and
approximate viewing angles for the meshes. Camera elevation, head pose and
lighting are still different. Original stage and wide references remain
available in the preview for clothing/silhouette inspection.

## Verification and delivery limits

- Browser audit: ten complete looks; 40 gender/wardrobe option selections;
  required face, hair, hands, top, bottom and shoe categories present.
- Checked reference-image loading, light switching, rotation, front/face/back/
  lineup views and the 1366 × 768 laptop layout. Screenshots and the machine
  report are stored beside this file.
- The exporter checks vertex values are finite and records mesh/triangle counts.
  `mesh-audit.json` and `browser-audit.json` describe these detailed study meshes.
- The review is visual plus functional selection testing. It does not certify
  every possible outfit/accessory combination against intersections.
- No Unity import, rig, animation, LOD or game performance validation was done.
  Most complete looks are near one million triangles. These meshes require
  production retopology and rigging after design approval. No Unity files changed.
- Native Blender files and GLB bundles stay local in the ignored `preview/`
  folder; source, review evidence and provenance are committed. Draft 1 remains
  intact. The local browser preview does not update Claude's private Artifact.
