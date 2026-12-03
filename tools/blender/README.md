# Lift design drafts (Claude Code, 27 Nov 2026)

`lift_drafts.py` builds five lift designs at the shared sizes (`docs/sizes.json`) in front of the same
plain wall and renders each with doors closed, doors open and from inside the cab:
`tools/homepc/blender.sh tools/blender/lift_drafts.py [--drafts A,B --samples 192]`. Renders go to
`art-source/renders/lift/drafts-01/` (small JPGs, kept in ordinary Git). Drafts for the owner to choose
from. The owner picked **B, Showtime Marquee**: `trivia_round_three.py` `lift()` builds it into the Trivia room.

# Current task: Trivia round 3 (Claude Code)

`trivia_round_three.py` applies the owner's round 3 feedback after the round 2 pass. Rebuild from the
laptop with Unity open on the home PC: `tools/homepc/build-trivia.sh --iteration <n>` (Blender build on
the PC, Unity review scene rebuild and bake there, results copied back). Then run the room checks:
`unity test . --mode EditMode --filter TriviaRoomChecks`. Notes: `art-source/trivia/README.md`.

No two visible surfaces may lie in the same plane where they overlap: they flicker (z-fighting). The room
check `NoSurfacesFlicker` finds them (`Assets/_OneMoreFloor/Tests/EditMode/RoomChecks/SurfaceFights.cs`).
When parts meet, make one stand at least 2 mm proud, end inside the other, or stop short. Tubes in one
plane with the same radius have flat faces in a common plane, so overlapping ones fight: build a path as one
tube, or give crossing tubes different radii or heights (owner, 4 Dec 2026: the lift doorway flickered).

# Round 2 (historical)

The owner's 11 November feedback is the stopping boundary. Rebuild the source,
then run the Unity evidence/audit chain (Unity closed first):

```powershell
& 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe' -b --python-exit-code 1 --python tools/blender/build_trivia.py -- --iteration 23
powershell -NoProfile -ExecutionPolicy Bypass -File tools/blender/verify_round_two.ps1 -UseCurrentBuild
& 'C:/Program Files/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe' tools/blender/report_trivia_round_two.py
powershell -NoProfile -ExecutionPolicy Bypass -File tools/blender/compare_round_two.ps1
& 'C:/Program Files/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe' tools/blender/log_trivia_assets.py --date 2026-11-12 --round 05 --iteration 23
```

`trivia_round_two.py` performs the feedback's layout and circulation changes.
`resume_trivia_round_two.py` can restart that pass from the local
`Trivia_Round2Base.blend` checkpoint; **changes to podium construction or other
base geometry require a full build**. `verify_round_two.ps1` without
`-UseCurrentBuild` uses that restart point. Neither checkpoint nor temporary
axis-probe FBX is a deliverable.

`TriviaRoundTwoReview.Before` captured the original Unity scene before any model
changes. Preserve those baseline PNGs/inventory; do not recapture them from the
new scene. `After` uses the identical twelve cameras. JPEG comparisons add only
labels. Source and Unity audits check cloth intersections, all lamp lenses,
TV visibility, screen proportions and the triangle ceiling. The coplanar check
scans the entire imported room. The walkthrough tests actual collision routes.

The exporter explicitly converts each object's local basis while preserving
world vertices/pivots, then disables Blender's problematic automatic FBX space
bake. `probe_trivia_export.py` / `TriviaAxisProbe.Run` retain the diagnostic that
exposed and verified this nested-hierarchy fix.

The earlier round-1 commands below are historical reference workflows, not a
request to restart open-ended refinement.

# Trivia art pipeline

Run from the project root with Blender 5.2 LTS installed. No downloaded mesh,
texture pack, Python package or paid service is required.

```powershell
& 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe' --background --python-exit-code 1 --python tools/blender/build_trivia.py -- --refresh-textures --iteration 22 --width 3344
& 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe' --background --python-exit-code 1 --python tools/blender/render_trivia.py -- --iteration 22 --width 3344 --save
powershell -NoProfile -ExecutionPolicy Bypass -File tools/blender/review_images.ps1 -Iteration 22 -Downsample
& 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe' --background --python-exit-code 1 --python tools/blender/render_trivia_details.py -- --tag final
& 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe' --background --python-exit-code 1 --python tools/blender/audit_trivia.py
unity run . --timeout 900 -- -executeMethod OneMoreFloor.ArtReview.TriviaReviewSceneBuilder.BuildAndCapture
& 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe' --background --python-exit-code 1 --python tools/blender/audit_trivia.py
unity test . --mode EditMode
unity test . --mode PlayMode
powershell -NoProfile -ExecutionPolicy Bypass -File tools/blender/compare_trivia.ps1 -Iteration 22
powershell -NoProfile -ExecutionPolicy Bypass -File tools/blender/compare_refinement.ps1 -Iteration 22
& 'C:/Program Files/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe' tools/blender/log_trivia_assets.py --date 2026-11-09 --round 04 --iteration 22
```

- `build_trivia.py`: geometry, scene setup, markers, collision, FBX and EEVEE
  renders. `--pilot` builds one podium. `--refresh-textures` overwrites generated
  PNG contents while preserving Unity `.meta` IDs. Use it after material changes.
- `trivia_geometry.py`: reusable geometry; repeated seats and small primitives
  share mesh data. Static detail is joined by semantic part; reactive parts stay
  separate. Closed solid meshes have outward-facing normals.
- `trivia_refinement.py`: gathered cloth, curved gilt leaves, rosettes, floral
  upholstered backs and fixture details. `trivia_botanicals.py` supplies overlapping
  rose whorls, phlox clusters and veined leaves with explicit base-to-tip UVs. Local RNG seeds keep
  botanical edits independent of the room layout and stage planks.
- `trivia_materials.py`: deterministic surface functions evaluated into image
  maps. The same images are used by Blender and Unity. These are procedural
  texture bakes, not photographs or a high-to-low sculpt bake.
- `export_unity.py`: the shared metre-scale FBX preset. Blender source front is
  -Y; exported room front is Unity +Z. Rotation and scale are applied to meshes.
  Measured Unity coordinate conversion for this preset is `(-x, z, -y)`;
  the lighting sheet is checked against imported marker positions.
- `render_trivia.py`: rerender a saved `.blend` using `review_settings.json`,
  without rebuilding geometry. `--views 2` selects one view. Light multipliers
  are applied to the loaded saved lights, not cumulatively across normal runs.
- `audit_trivia.py`: validates geometry contracts, inventories triangle counts,
  checks clear dimensions and writes the lighting sheet. If Unity review probe
  EXRs exist, it also checks their HDR pixels to reject empty, nonfinite or implausibly bright
  reflection bakes. The room-specific HDR peak limit is 500.
- `compare_trivia.ps1`: places the unaltered reference beside its EEVEE render.
  Windows System.Drawing only resizes the images and adds comparison labels.
- `review_images.ps1`: resolves 2x supersampled Blender renders with bicubic
  filtering while retaining the raw PNGs locally. It also assembles native
  Unity AA-off/on crops enlarged with nearest-neighbour filtering, and the
  actual first/third-person playtest captures.
- `log_trivia_assets.py`: explicit per-file asset provenance register.
- `render_trivia_details.py`: unretouched bouquet, curtain and carving close-ups.
  `preview_trivia_bouquet.py` replaces only the bouquet in memory for quick
  floral experiments; it never saves or exports the deliverable scene.
- `compare_refinement.ps1`: previous/current and Blender/Unity comparisons;
  defaults to `-Iteration 22 -Previous 21 -Round 04`. The previous raw images
  must exist locally for before/after. Historical pixels are never rerendered.
- `audit_trivia_refinement.py`: checks the 179 frozen interaction/collision
  contracts against a local pre-edit `.blend` snapshot (`--before <path>`).
  Keep that snapshot before changing source; it is not required on a fresh clone.
  Optional `--unity-before <saved-marker-json>` also compares the actual imported
  marker positions and axes, writing `marker-stability.json`.

Generated deliverables:

- `art-source/trivia/Trivia_Round01.blend`
- `Assets/_OneMoreFloor/Art/Floors/Trivia/SM_Trivia_Theatre.fbx`
- `Assets/_OneMoreFloor/Art/Floors/Trivia/Textures/`
- `Assets/_OneMoreFloor/Art/Floors/Trivia/Materials/` after the Unity validator
- `art-source/renders/trivia/round-01/`
- `art-source/renders/trivia/lighting_sheet.md`
- `Assets/_OneMoreFloor/Art/Floors/Trivia/Review/TriviaArtReview.unity`
- `art-source/renders/trivia/round-02/`
- `art-source/renders/trivia/round-03/` (historical)
- `art-source/renders/trivia/round-04/` (current)

The Blender and FBX/texture/material binaries stay local until the owner approves
a version. Their `.meta` files stay with them locally. Scripts, reference images,
comparison evidence, provenance and reports are committed. Do not use `git add -f`
to bypass these review exclusions.

Unity art helpers live under the owned Art folder. The scene builder copies the
existing MovementTest setup into a separate art scene, assembles collision and
review lighting, lightmaps and 113 light probes, then bakes two reflection maps. It does not replace the
movement scene, create Trivia rules or register a floor definition. The test
reuses the existing player/controller and local host. Generated review scenes,
probe textures, UV2 mesh copies, lightmaps and grading assets stay local with
the unapproved model. `TriviaReviewBaking.cs` uses Progressive CPU at 10 texels/m,
32 direct / 128 indirect samples and 3 bounces. The first bake took about 95 s;
import, UV preparation and cubemap captures add time. Allow up to 900 s.
The builder uses Custom-mode assignments for the separately baked reflection
maps, validates them after reopening, and supplies an indoor fallback cubemap.
`CaptureLightingStudy` disables realtime shadows/reflections for diagnostic
frames; it cannot remove already baked shadows or light. It does not save those
temporary scene changes. Rebuild the scene to change baked lights.

Reflection bakes disable existing reflection contributions while capturing both
first-bounce maps, then restore the two Custom probes and indoor fallback.
Their EXR imports are explicitly linear and uncompressed. Use
`TriviaReviewSceneBuilder.RebakeReflectionsAndCapture` for a probe-only repair.
