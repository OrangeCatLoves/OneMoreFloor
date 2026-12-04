# Character preview studies

**5 December 2026: the owner rejected preview 2.** The current rebuild is a
focused study of **F1 only**, the mustard-hoodie woman. The other nine models
and wardrobe bundles below remain the rejected version. The replacement is
still below the reference's visual quality; do not treat it as approved art.

Open the current study at **http://127.0.0.1:8766/hero-review.html**. It has a
rotatable model, full/portrait/face/back views, warm/neutral light, the original
reference crop and the actual rejected-model capture for comparison.

Rebuild it with the existing Blender installation:

```powershell
& 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe' -b --python-exit-code 1 --python tools/blender/characters/build_hero.py -- --full --width 1400
& tools/blender/characters/preview/serve-preview.ps1
Start-Process 'http://127.0.0.1:8766/hero-review.html'
```

On a fresh checkout, run `node tools/blender/characters/preview/package-v2.mjs`
once to cache the existing Three.js/Draco dependencies. The hero builder copies
its own HTML, unchanged reference and before capture. Its local generated files
are in `preview/hero/`: `F1-full.blend`, `F1.glb`, `F1-full.png`, `F1-back.png`
and `F1-portrait.png`. The blend retains semantic parts; the GLB combines
material groups to reduce browser draw calls. Both are unrigged studies.

The new modelling sources are `hero_forms.py` (continuous face and hair) and
`hero_outfit.py` (garments and hands), driven by `build_hero.py`. Existing mesh
helpers, iris texture, boots and some backpack hardware are reused. Evidence
and candid findings are in [review-03/visual-review.md](review-03/visual-review.md).
`preview/review-hero.mjs` captures the real GLB using the dedicated Chrome
review session on port 9223.

The documentation below describes the **earlier rejected ten-character cast**.

The owner authorised the replacement preview on 4 December 2026 after the
reference audit. The four observed players are M1 (teal), M2 (coral), F1
(mustard) and F2 (lavender). M3–M5 and F3–F5 are explicitly labelled new
variations, giving five men and five women. Their neutral standing pose is for
inspecting the clothing and silhouette.

This is a modelling/design review, before rigging or game integration. It does
not replace the working Unity player or change the Trivia room. See
[reference-audit.md](reference-audit.md) for the source images, measured colours
and the limits of what can be recovered from them.

## Open the preview

From the project root in PowerShell:

```powershell
& tools/blender/characters/preview/serve-preview.ps1
Start-Process 'http://127.0.0.1:8766/'
```

The local preview contains rotation/zoom, five designs per gender, ten hair
styles, eight skin/hair/top colours, four tops, three bottoms, three footwear
choices and five accessories. Face, full, back and lineup views are provided.
The reference viewer displays the three untouched original concept images.
Choices are stored locally in that browser and can be copied as JSON.

The server is bound to this computer only and serves only
`art-source/characters/preview/`. Once packaged, the preview needs no Internet
connection. Generated models and cached libraries stay in that ignored folder.

## Rebuild

Requires the project's existing Blender 5.2 installation and Node. No additional
Python modules or npm packages are installed.

```powershell
$blenderExe = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
& $blenderExe -b --python-exit-code 1 --python tools/blender/characters/build_cast.py -- --stage faces
& $blenderExe -b --python-exit-code 1 --python tools/blender/characters/build_cast.py -- --stage anchor
& $blenderExe -b --python-exit-code 1 --python tools/blender/characters/build_cast.py -- --stage export
node tools/blender/characters/preview/package-v2.mjs
```

For an iteration on existing exported sources, `--stage refresh --parts face`
rebuilds the faces; `--parts hair,top` rebuilds those layers. `--parts eyes`
updates the iris textures/UVs without regenerating the sculpt. A full `export`
always regenerates everything from the current source.

The first packaging run caches Three.js 0.160.0 and its Draco decoder, the same
versions/dependency family used by draft 1. Later runs use the local cache.
The Three.js MIT licence is included with those files.

Sources are separated into face/hair (`sculpt_faces.py`), garments/equipment
(`sculpt_wardrobe.py`), mesh/material helpers (`sculpt_mesh.py`), design presets
(`cast_catalog.py`) and export (`export_cast.py`). The existing signed-distance
mesher `sdf.py` is reused unchanged. Draft 1's generator and preview remain intact.

The export writes two modular bundles, `male.glb` and `female.glb`. Each has five
face meshes plus interchangeable wardrobe pieces. `characters.json` defines the
ten complete looks. The native sources are `Cast_male.blend` and
`Cast_female.blend`. Mesh names retain `category:option:material` so the preview
can select actual exported pieces, including separate outfit layers.

Blender uses metres, Z up and forward -Y; GLB converts to Y up and forward +Z.
Transforms are applied before export. These detailed, unrigged study meshes
have no game-ready skeleton, animations, LODs or Unity prefabs.

## Review evidence

`mesh-audit.json` records exported mesh/triangle counts and byte sizes.
`review-02/browser-audit.json` records browser errors, visible parts per design,
and wardrobe selection checks. The accompanying screenshots capture actual
exported geometry in the functioning browser preview.

The browser review script is
`tools/blender/characters/preview/review-preview.mjs`. It connects to a separate
Chrome session on localhost:9223, never to the owner's normal browser profile.

Visual findings and remaining differences are recorded in
`review-02/visual-review.md`. Passing technical checks does not establish a
100% visual match to the reference images.
