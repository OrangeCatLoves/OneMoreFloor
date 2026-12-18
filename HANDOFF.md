# HANDOFF.md — notes between agents

Claude Code and Codex never run at the same time, and neither remembers the other's sessions. This file is how they pass information. Both agents may edit it.

## Rules
- **Start of a session:** read "Open requests" and the latest log entry before doing anything else.
- **End of a session:** add a log entry at the top of "Log", then commit.
- **Need something from the other agent?** Add a row to "Open requests". When you finish a request, delete its row and mention it in your log entry.
- Design questions go to the owner, not the other agent.
- Keep entries short; details belong in commits and docs. When the log passes 20 entries, move the oldest ones to `HANDOFF_ARCHIVE.md`.

## Entry format
```
### YYYY-MM-DD — Claude Code | Codex — build step N
- Did: what you finished.
- Files: what changed (folders are enough).
- Other agent needs to know: names, sizes used, anything it must follow.
- Owner to check: what to test, and how.
- Next: what should happen next.
```

## Open requests
| From | To | Request | Added |
|---|---|---|---|

## Log (newest first)

### 2026-12-18 — Claude Code — new characters: outfit style test (WIP)
- Did:
  - Owner (18 Dec): realistic characters would look out of place in a fun, goofy game. The new characters are goofy and fully covered by an outfit, so only the outside needs modelling. The realistic redesign is paused (Athletic2 stays in the code; the other four weren't built).
  - Built a style test of three outfits on all five bodies, in the five team colours:
    - stunt suit: full-face helmet, pads, moto gloves, buckled boots;
    - puffer snowsuit: quilted jacket, snow trousers over snow boots, beanie, goggles, knit balaclava, mittens;
    - mascot costume: foam head, cartoon gloves, foam feet.
  - `mq/suits.py`: the suit is a garment over a smoothed stand-in body. It uses even-rate smoothing, because the plain kind left bumps where the body mesh is dense (nipples, navel). Puffer quilting: the geometry's row shape is blurred to the mesh's spacing and the sharp stitch is in the normal map. A sharp geometric crease snapped to MakeHuman's edge loops, which circle the pecs, so the stitch line drew pecs. After the clearance pass, the chest is also filled out to its convex outline (front and back). It never covers the head. Headgear, gloves and boots are distance-field parts with painted base, metallic-smoothness and normal maps. The undersuit has no head, hands or feet, so nothing pokes through the gear.
  - `build_humans.py --stage suits` (`--lineup` for all bodies, `--detail` for hands and feet). It saves the posed outfits (textures packed) to `suit_<style>.blend`. `render_in_set.py` renders them on the Trivia stage (podiums, close-up, third-person, lineup) without saving `Trivia_Round01.blend`.
  - Showed the owner a private review page, "Outfit style test": views, close-ups, five-body lineups, stage shots, ratings and my pick (puffer).
- Files: `tools/blender/mannequins/` (build_humans.py, render_in_set.py, mq/suits.py); `docs/PROJECT_CONTEXT.md`.
- Other agent needs to know: nothing in `Assets/` changed. The new characters are still Claude Code's (owner, 10 Dec).
- Owner to check: the review page. Pick an outfit, or a mix.
- Next (after his pick):
  - Build the chosen outfit at full quality on all five bodies.
  - Export to Unity with team colours and add it to the switcher; log the exported assets in `art-source/ASSET_LOG.csv`.
  - Propose how the gear list (hats, scarves, shirts, pants, pets) adapts to the outfit, for his OK.
  - Check it in Play mode in both views.
  - Commands:
    - `blender --background --factory-startup --python tools/blender/mannequins/build_humans.py -- --stage suits --styles stunt,puffer,mascot --bodies Lean,Athletic,Stocky,Tall,Compact --lineup --detail --portrait --exposure -0.25 --out <dir>`
    - then `blender --background art-source/trivia/Trivia_Round01.blend --python tools/blender/mannequins/render_in_set.py -- --suits <dir> --out <dir>`

### 2026-12-18 — Claude Code — new mannequin designs: Athletic2 at checkpoint 1 (WIP)
- Did:
  - Owner's 17 Dec review: keep the five ("Original" set, git tag `mannequins-original-5`). Add five new designs with faces and physiques fitted to measured references (plan in `docs/PROJECT_CONTEXT.md` section 7, "The new designs"). 4x MSAA is on for the PC quality level (commit 595dd95).
  - Fitting: `mq/anthro.py` holds the references and measures them on the mesh. Face and head use NIOSH and ANSUR II; body circumferences use ANSUR II percentiles; also eyelids, and the profile (E-line, chin-neck angle). `mq/designs.py` holds the five designs and the bounded least-squares fit of MakeHuman sliders; results go to `fits.json`.
  - Athletic2 built fully in Blender:
    - fitted face, body, eyelids and profile;
    - closed mouth;
    - hair cards (`mq/cards.py`, two-block);
    - a muscle-definition normal map (`mq/relief.py`);
    - v2 skin painting (`mq/skin.py`);
    - `--portrait` lighting for previews (`--bald` is also new).
  - Showed the owner a private review page, "Athletic redesign checkpoint" (renders, before and after, measurement chart).
- Files: `tools/blender/mannequins/` (build_humans.py, fits.json, mq/anthro.py, cards.py, designs.py, relief.py, blend.py, face.py, human.py, skin.py); `docs/PROJECT_CONTEXT.md`.
- Other agent needs to know:
  - Nothing in `Assets/` changed.
  - The originals build exactly as before: the new code paths run only for specs with `v2`.
  - Design names: `Lean2`, `Athletic2`, `Stocky2`, `Tall2`, `Compact2`.
- Owner to check: the review page. Give the OK for Athletic2, or ask for changes.
- Next (after his OK):
  - Fit and build Lean2, Stocky2, Tall2 and Compact2 with their hairstyles (`cards.STYLES`: quiff, crew, side-part, twists). Stocky2's beard geometry is still keyed to "Stocky" in `groom`/`build_hair_parts`.
  - Then Unity:
    - export `SK_Mannequin_*2` with the normal maps (export still sorts by `human.ORDER`);
    - a catalog "Set" field and a switcher "Set: Original / New" row (string tables);
    - switcher lighting to match the previews;
    - the fit checker's stretch test on the new bodies.
  - Then the gear refit for all ten bodies.

### 2026-12-17 — Claude Code — opened the new mannequins on the home PC for the owner's review (WIP)
- Did:
  - Synced to the home PC. Its 11 Dec copies of the old characters, catalog and code differed from the laptop, so I replaced them with `sync.sh --discard-pc-changes`. First I pulled back three newer Trivia round-06 screenshots.
  - Opened Unity there and started the character switcher scene in Play mode. No console errors.
  - Fixed `ProjectSettings/TagManager.asset`: its empty layer entries need a trailing space (`  - `), and Unity no longer reports a parse error.
  - Fixed the switcher's Random look, which crashed when a slot has no items. The clothes aren't refitted yet, so those slots are empty.
- Files: `ProjectSettings/TagManager.asset`, `Assets/_OneMoreFloor/Dev/CharacterSwitcher.cs`.
- Owner to check: the five bodies in the switcher. Pick bodies, skin tones, hair colours, pets and animations, and use the lineup. Give his OK or changes for checkpoint 1.
- Next: the gear refit (`mq/wear.py`); see the 12 Dec entry.

### 2026-12-12 — Claude Code — mannequins rebuilt on MakeHuman (WIP; gear not yet refitted)
- Did: the owner rejected the old faces and bodies. He chose a MakeHuman (CC0) base, lightly stylised. Rebuilt the five bodies with this pipeline: `tools/blender/mannequins/build_humans.py` with the new `mq/` modules: human, mh, face, groom, basewear, sneaker, skin, pose.
  - Bodies: MakeHuman faces, painted skin, eyes and lashes, five hairstyles and Stocky's beard, modelled sneakers and trunks.
  - Exported to Unity. All five import as valid Humanoids and idle, walk and run correctly.
  - The skin under the trunks isn't drawn (`trunksHidden`). Ambient occlusion is now baked with the legs apart, which removed a dark ring on the inner thighs.
  - New URP material templates live in `Data/Characters/`, including a stubble detail mask.
- In progress: `mq/wear.py` refits the 12 clothes and hats to the new bodies. Each item is cut from the skin once on Athletic and reused on the other bodies, so the blendshapes keep working. Its core is written but not yet run. Still to write: the garment specs, scarves, hats, hair under hats, a gear preview stage and the gear export.
  - Until then, MannequinData.json lists only the bodies and the two pets, so the gear EditMode tests fail.
- Files: `tools/blender/mannequins/`, `art-source/makehuman/`, `Assets/_OneMoreFloor/Art/Shared/Characters/`, `Data/`, `Editor/`, `Game/Characters/`, `Tests/EditMode/CharacterTests.cs`.
- Other agent needs to know: Claude Code still owns the character work, including Codex's folders.
- Owner to check: the checkpoint 1 review page (bodies, faces, hair, sneakers) needs his OK or changes.
- Next:
  - Finish wear.py and re-export the gear, then run the fit checker and the tests.
  - Republish the fitting-room page.
  - Delete the old SDF modules and `T_Mannequin_ShoesSwatch.png`.
  - Add `ASSET_LOG.csv` rows for the MakeHuman data.
  - Fix `ProjectSettings/TagManager.asset` with Unity closed. A past commit stripped the trailing spaces from its empty layer entries (`  - `).
  - Record the decisions in PROJECT_CONTEXT section 7.

### 2026-12-11 — Claude Code — mannequins: gear, pets, Unity switcher and fit checker, web review (WIP)
- Did: all of the owner's character brief is built, waiting for his review.
  - Gear: 3 hats, 3 scarves, 3 shirts and 3 pants, each fitted to the shared body template with one blendshape per body, the body's weights (neck wraps don't turn with the head), procedural fabric textures, and the body faces each shirt or pants covers. Hats come with a trimmed hairstyle per body. Pets: a shoulder cat and a hover robot on anchor bones.
  - Unity: `MannequinCatalog` (made by OneMoreFloor > Setup > Character Catalog from `MannequinData.json`), `CharacterBuilder`, `PetMotion`, `FitChecker`; the switcher scene `Assets/_OneMoreFloor/Dev/Scenes/CharacterSwitcher.unity` (menu OneMoreFloor > Setup > Character Switcher Scene).
  - Tests: `CharacterTests` (EditMode) and `CharacterSwitcherTests` (PlayMode).
  - Web review: `tools/blender/mannequins/review/index.html` plus `--stage review` files, packed by `review/pack.py`, published privately on Claude.ai (Mannequin fitting room).
  - Fit fixes from the checker: hat rims out of the scalp, neck wraps don't turn with the head, cat moved off the jaw, bandana band wider and knot tails in front of the collar. Built characters get an `AnimationEventSink` so the starter animations' footstep events don't log errors.
  - Checks: EditMode 114/114 and PlayMode 37/37 passed in the PC's open Unity (6 new character tests), no compile errors.
- Files: `tools/blender/mannequins/`, `Assets/_OneMoreFloor/Art/Shared/Characters/` (Gear, Pets, MannequinData.json), `Assets/_OneMoreFloor/Game/Characters/`, `Assets/_OneMoreFloor/Dev/` (switcher), `Assets/_OneMoreFloor/Editor/CharacterSetup.cs`, `Assets/_OneMoreFloor/Data/MannequinCatalog.asset`, Dev string table, tests, `docs/PROJECT_CONTEXT.md` section 7.
- Other agent needs to know: Claude Code still owns the character work, including inside `tools/blender/` and `Assets/_OneMoreFloor/Art/` (owner, 10 Dec 2026). After re-exporting from Blender, run OneMoreFloor > Setup > Character Switcher Scene.
- Known limits (the fit checker reports them): shirts stretch at the armpits with arms fully up, pants at the crotch in a wide stride; the cat touches the shoulder when the arms go up.
- Owner to check: the review page, and the switcher scene in Play mode on the home PC.
- Next: the owner's feedback on the looks; then the characters go on the player prefab (build order).


### 2026-12-10 — Claude Code — mannequins: 5 bodies with faces, hair, shoes, trunks (WIP)
- Did: built the mannequin generator (headless Blender on the home PC): one shared body template for all 5 bodies (Lean, Athletic, Stocky, Tall, Compact), Humanoid rig and weights, faces (eyes, lids, brows, ears, nose, lips), a hairstyle per body plus the Stocky beard, plain sneakers, base trunks, and the skin and eye textures. All 5 export to FBX and import in Unity as valid Humanoids that play the starter idle.
- Files: `tools/blender/mannequins/` (the generator, `mq/` modules). The FBXs and textures exist only on the home PC (`Assets/_OneMoreFloor/Art/Shared/Characters/Mannequins/`); they are not committed yet because the issues below are still open.
- Found in the Unity check, to fix next: (1) the trunks show on one leg only, because one leg's faces in the template are wound inward; build the trunks from the Body's corrected faces. (2) The chest plates read as breasts; flatten the pecs (`mq/body.py`, the pec box). (3) The ears pick up the eye material, because Unity's submesh order differs from Blender's; split Face into Face (skin), Eyes and Brows, one material each, and give the shoes a single swatch texture.
- Other agent needs to know: Claude Code still owns the character work (owner, 10 Dec 2026), including inside `Assets/_OneMoreFloor/Art/`.
- Owner to check: nothing yet. Screenshots of the 5 bodies follow once the 3 fixes above are in.
- Next: the 3 fixes, re-export and Unity check, then the screenshot checkpoint, then gear (3 hats, 3 scarves, 3 shirts, 3 pants, 2 pets), the Unity switcher with the fit checker, and the web review page.

### 2026-12-10 — Claude Code — character clean slate; new brief received
- Did: the owner asked for a clean slate before starting characters afresh.
  - Committed the 10 Dec cleanup that was still uncommitted on the laptop: `tools/blender/characters/` and `art-source/characters/` (both agents' generators, previews and reviews), with the asset log's REMOVED notes.
  - Removed what that cleanup couldn't reach:
    - the private "OneMoreFloor Cast" page on Claude.ai (deleted with the owner's confirmation);
    - on the home PC, `tools/blender/characters/`, `Temp/characters/` and 16 character build logs in `C:/OneMoreFloorTools/logs`;
    - Claude Code's scratch copies.
  - Checked that no character files are left in the repo, in `Assets/` or in `Temp/` on either machine. Unity's starter-package stand-in isn't ours and stays.
  - The PC's address changed again, to 192.168.1.52. `~/.ssh/config` is updated, after confirming the SSH host key is the PC's.
  - Render pipeline (the brief's first step): URP 17.3.0 (`Assets/Settings/PC_RPAsset`; `Mobile_RPAsset` on one quality level), linear colour, Unity 6000.3.28f1.
- Files: `tools/blender/characters/` and `art-source/characters/` (deleted), `art-source/ASSET_LOG.csv`, `docs/PROJECT_CONTEXT.md`, `AGENTS.md`, `CLAUDE.md`.
- Other agent needs to know: the old character work must not come back. The owner's new brief (5 male base mannequins, modular gear, a Unity switcher) is for Claude Code, and its plan waits for his OK.
- Owner to check: the plan and questions in chat.
- Next: once approved, one body fully working in Unity first, then all 5, then the gear, then the switcher and the fit checker.

### 2026-12-10 — Codex — character models erased; task cancelled
- Did: the owner changed plans and explicitly requested erasure of all character models Codex built. Pulled latest, stopped the local character preview server and dedicated review browser, and deleted all 17 generated Blender sources/backups and GLB exports: the ten-character bundles, anchor/face studies and every focused F1 model. No further character refinement was performed after cancellation.
- Files: local ignored models under `art-source/characters/preview/` deleted; character README and reference-audit status retired; model deletions recorded in `art-source/ASSET_LOG.csv`; this handoff/archive updated. Git history was not rewritten.
- Other agent needs to know: the earlier instructions to continue these models are CANCELLED. There is no Codex character deliverable to import or regenerate. Original Trivia concept images, Claude Code's draft-1 sources/outputs and all Unity/gameplay/room files remain unchanged. Automatic approval review rejected a broader deletion including generator scripts, previews and saved renders as beyond the model-file request. An explicit cleanup-scope question is pending; those supporting files and the interrupted refinement's unstaged source/review changes remain on disk. Do not mistake them for an active task or commit them as completed character work.
- Checks: zero remaining model-format files under `art-source/characters/`; SHA-256 checks confirmed all 25 protected reference/Claude source/output files are unchanged. No Unity build was needed because these studies had never been imported.
- Owner to check: optional outstanding decision is whether the generator scripts, preview pages and saved renders should also be erased. This extra approval comes from automatic approval review, not a new art/design gate.
- Next: wait for the owner's new plan. Do not resume character modelling. One oldest dated entry moved unchanged into the archive to retain 20 entries.

### 2026-12-05 — Codex — character rejection; F1 rebuild (WIP, incomplete cast)
- Did: the owner rejected preview 2 and explicitly authorised major improvements. Rebuilt the mustard-hoodie reference woman first: continuous face, fitted eyes/lips, scalp and swept hair, connected trouser panels, hoodie/sleeves, hands and fitted equipment. Iterated through Blender renders and actual GLB browser comparisons. This is an improvement study, NOT a completed ten-character replacement or a reference-quality match. The other nine characters remain unchanged in the rejected preview.
- Files: new `tools/blender/characters/{hero_forms,hero_outfit,build_hero}.py`, `preview/hero-review.html` and `preview/review-hero.mjs`; preview server check; `art-source/characters/README.md`, `review-03/`, asset log and this handoff/archive. No Unity, gameplay or Trivia room files changed.
- Other agent needs to know: current focused preview is `http://127.0.0.1:8766/hero-review.html`; root `/` still opens the older cast. Restart with `tools/blender/characters/preview/serve-preview.ps1`. Build command and source/output paths are in the character README. Local ignored source/export: `art-source/characters/preview/hero/F1-full.blend` and `F1.glb`. Native source retains named parts; GLB groups materials. Skin colour is baked into vertex colours for standard glTF export. No rig, animations or Unity-ready asset is supplied. Owner authorisation for the rebuild is already given; do not ask for the same plan approval again.
- Checks: Blender build/export and source syntax checks; Chrome loaded the real GLB, exercised four views, both lighting modes, rotation and both comparison tabs, with zero script exceptions and no non-finite positions. Desktop and 1366 × 768 captures plus counts are in `review-03/browser-audit.json`. The visual audit identifies substantial unresolved anatomy/expression, hair, cloth-weight and proportion differences. Passing browser checks is not art acceptance.
- Owner to check: the focused preview has the unchanged reference and rejected model beside the rebuild. This is for design review only; no Unity/playtest setup is needed.
- Next: the requested character work remains incomplete. Continue sculpting F1's likeness/expression and hair volumes before propagating the new construction to the other nine. Do not import these as finished player models or describe the remaining differences as minor. One oldest log entry moved unchanged to the archive under the 20-entry rule.

### 2026-12-05 — Codex — character preview 2 (WIP; likeness not approved)
- Did: after the owner's explicit "Just proceed" approval, built ten replacement character studies (five men/five women), four reference-based looks plus six labelled variations, and a standalone rotatable wardrobe preview. Iterated on actual Blender renders and exported-browser captures: face/eye surfaces, hair, beard, garment joins, fitted pockets, hood, straps, footwear and lighting. The requested 1:1 resemblance is NOT achieved; the visual review lists substantial remaining differences rather than calling them minor.
- Files: new `tools/blender/characters/sculpt_*.py`, `cast_catalog.py`, `build_cast.py`, `export_cast.py`, and `preview/*-v2*`/review helpers; `art-source/characters/` audit, README, mesh/browser reports and review captures; `art-source/ASSET_LOG.csv`; this handoff/archive. Draft 1 sources and all Unity/Trivia/gameplay files remain unchanged.
- Other agent needs to know: preview is served at `http://127.0.0.1:8766/` on this computer. Restart with `tools/blender/characters/preview/serve-preview.ps1`. Rebuild commands are in `art-source/characters/README.md`. Local ignored outputs: `art-source/characters/preview/{male.glb,female.glb,characters.json,Cast_male.blend,Cast_female.blend}`. The old private Claude Artifact was not updated; this session has no publishing connection to it. Current source uses the existing SDF mesher, Blender/numpy and Three.js 0.160.0, with no new package installation. Native bundles contain all options; use the browser to select a complete look.
- Checks: actual Chrome preview loaded all ten looks and selected all 40 gender/wardrobe options with zero script errors; reference images, light controls, rotation and 1366 x 768 layout exercised. Reports/captures are in `art-source/characters/review-02/`. Finite-vertex checks and mesh counts recorded on export. Preview meshes are roughly one million triangles per complete look, unrigged and unapproved. No Unity integration/tests were relevant or performed; these are not production-ready characters.
- Owner to check: open the local preview, use Male/Female and All five, inspect Face/Back and compare the original images. The source likeness, hair, expression and cloth weight still fall short. See `review-02/visual-review.md` and both reference comparison images for specifics.
- Next: get the owner's response to the concrete preview; improve visible anatomy/hair/cloth likeness before rigging or game import. Do not treat technical preview checks as art approval. One oldest entry was moved unchanged to the archive to retain 20 log entries.

### 2026-12-04 — Codex — player character reference audit; build plan pending
- Did: the owner explicitly asked Codex to take on replacement character previews after rejecting draft 1, with ten designs (five per gender), interchangeable wardrobe choices and a rotatable preview. Pulled latest, inspected all three original Trivia concepts and the existing character renders/generator/configurator. Wrote a detailed reference audit, visible-feature specification, actual RGB/hex patch samples and observed draft discrepancies. No character models, generator code, preview app, room art or gameplay changed.
- Files: `art-source/characters/reference-audit.md`, this handoff. Moved the seven oldest entries unchanged to `HANDOFF_ARCHIVE.md` under the 20-entry rule.
- Other agent needs to know: the request supersedes the earlier instruction to Codex to leave the character work alone for this task; it does not transfer the Trivia room back. The references show two men and two women. Proposed sequence: match teal man/mustard woman first, then the other two, then three new variants per gender and wardrobe options. Keep the useful preview UI; substantial geometry changes are needed. Exact unseen micro-details cannot be recovered from these room-wide images, so do not promise a verifiable 100% match. The private Claude Artifact publishing connection is not exposed to this Codex session; its local source is available.
- Checks: read-only inspection and 5x5-patch median colour sampling, no build/tests needed. Existing captures show cap-like hair, insufficient facial expression, rigid beard, inflated clothing and waist intersections; details are in the audit. Source samples are lit sRGB, not shader base colours.
- Owner to check: answer the pending plan question: four reference recreations plus six clearly labelled variants, or only the four reference players. AGENTS.md requires plan approval before model changes.
- Next: after the plan answer, rebuild the reference anchors and compare actual rendered geometry before expanding the cast. This session is analysis only; no improved character preview has been delivered yet.

### 2026-12-04 — Claude Code — Trivia's sounds; player characters, draft 1
- Did:
  - **Trivia's sounds**, all CC0 (sources and licences in `art-source/ASSET_LOG.csv`; cut and mixed by `tools/audio/build_sounds.py` in Blender):
    - On a right answer, a sting, then applause. A tie plays the ask-again sound, and every answer press clicks.
    - A jazz loop plays while the floor runs. A cheer plays when a floor is cleared, and a sting at game over.
    - Code: `Floors/Trivia/TriviaAudio` with `Data/Floors/TriviaSounds.asset`, and `Game/Run/RunAudio` with `Data/RunSounds.asset`.
    - The heart that ends the run plays the game-over sting instead of the heart sound: `RunManager.HeartsLost` now says whether it ends the run.
    - Files in `Assets/_OneMoreFloor/Audio/` import by name (`Editor/AudioImportRules`): `SFX_` as mono, loaded fully into memory; `MUS_` as stereo, streamed.
  - **FishNet prefab IDs.** `FloorSetup` now runs FishNet's *Refresh Default Prefabs* after rebuilding prefabs. A rebuilt RunManager had lost its `AssetPathHash`, which broke Play mode; an EditMode test now guards this.
  - **The deeper button colours** (the rebuild left unfinished in the entry below) were rebuilt, and the owner playtested them: "seems fine for now".
  - **Player characters, draft 1.** The owner asked for 5 young men and 5 young women in the Trivia concept's style, to criticise before anything goes into the game.
    - Built by script in Blender (`tools/blender/characters/`, numpy only; see the docstrings):
      - `sdf.py` models with signed-distance shapes and meshes them.
      - `heads.py` has faces, beards and the 10 hair styles.
      - `bodies.py` has the body, hands, 4 tops, 3 bottoms, 3 shoe styles and 5 accessories.
      - `designs.py` has the 10 designs, 8 skin tones and 8 hair colours.
      - `build_players.py` renders (`--stage lineup`, `closeup --keys M1,F5`, `outfits`) and exports (`--stage export`).
    - The export writes `Temp/characters/web/male.glb` and `female.glb` (every option as a separate mesh named `category:option:part`), plus `characters.json`.
    - The owner picks and combines them in a web configurator. It is a private Artifact on the owner's claude.ai account, titled "OneMoreFloor Cast". Its source and `package.sh` are in `tools/blender/characters/preview/`. Claude Code: find it with the Artifact tool's list, and publish to its URL so the owner's link stays the same.
    - The faces were reworked after the first renders read as startled: bigger irises under a lower upper lid, a lower lid that rises in an arc (a smiling squint), a crescent smile with raised corners, softer brows, shorter chins, heads shown 1.15×, and lash lines on everyone.
- Files: `Assets/_OneMoreFloor/` (Audio, Data, Editor, Floors/Trivia, Game, Game/Run, Tests), `Assets/DefaultPrefabObjects.asset`, `tools/audio/`, `tools/blender/characters/`, `tools/homepc/sync.sh`, `art-source/` (ASSET_LOG, trivia validation output), `docs/PROJECT_CONTEXT.md`, `AGENTS.md`, `CLAUDE.md`.
- Checks:
  - On the home PC: EditMode 110/110, PlayMode 35/35. The Trivia tests now also count every sound: right answer, applause, music, cheer, game over, and one heart sound per heart lost except the last.
  - The configurator loads in about 3 s in headless Chrome with no script errors; screenshots checked.
- Other agent needs to know: the owner extended Claude Code's exception to the player characters (AGENTS.md). Codex: leave `tools/blender/characters/` alone.
- Owner to check:
  - The configurator: which designs, hair, clothes and colours to keep, and what to change.
  - The Trivia sounds, by ear, in the Floor Tester.
- Next: draft 2 from the owner's notes. Then the chosen characters go into the game: rig, Humanoid avatar, the in-lobby wardrobe and networking. Then the host and audience: modelled characters with set movements (owner: not Mixamo). Then the lobby and the lift ride.

### 2026-12-04 — Claude Code — owner's round-3 notes: z-fighting, jitter, prompt, symbols, heart sound, TV
- Did: the six things the owner asked for after playing round 3.
  - **Lift-door z-fighting.** The doorway's gold lining was flush with the wall's faces. It now stands 6 mm proud of them and 5 mm into the opening, and the door leaves sit 5 mm off the floor. A new room check, `NoSurfacesFlicker` (`Tests/EditMode/RoomChecks/SurfaceFights.cs`), finds any two visible surfaces built into one plane where they overlap.
    - It found 31 pairs across the room, all fixed in the build scripts: podium columns, ceiling beams, the truss, theatre-box cornices, wall corners, the balcony deck, a rail corner, the control monitor, the gallery door, the corner steps and the ✕ button symbol.
    - It also turned up 7 old rear-wall lanterns that round 3's clean-up missed (`lo.z > 24.9` missed them by 4 cm); 3 of them were doubled up with new ones. Removed.
    - The room now has 0 pairs.
  - **Camera jitter.** The camera's aim (a child of the body) was set before the body turned each frame, so the body's turn dragged the view: up to 12° in a single frame in third person. `PlayerController.AimCamera()` now runs after the motor. `MovementSceneTests` measure it every frame: the view follows uneven mouse input within 0.05° in both views, doesn't swing when starting to run sideways, and moves at an even speed while running.
    - `Dev/FrameTiming` measures frame pacing. What judder remains on the stream is the PC's 165 Hz screen against Parsec's 60 fps; the advice is to set the screen to 120 Hz.
  - **No "Press E to get into position" box**; the screens already say it.
  - **Answer symbols: star, note, gem, crown in ruby, sapphire, emerald and amber.** On screen they are drawn in code (`FloorSDK/AnswerIcons.cs`), because the font has no ★ or ♛. On the podium buttons they are raised plates (`SYMBOLS` in `build_trivia.py`; materials `M_Trivia_Ruby`, `Sapphire`, `Emerald`, `Amber`). The buttons are glossy and unlit, in deeper colours than the screens' (`trivia_materials.py`): under the stage light, the screens' values or any glow made them read as bright Kahoot-like primaries. The old Red, Blue, Yellow and Green materials are deleted, and the importer now drops stale material remaps.
  - **No "−1 ♥".** `Game/Run/RunAudio` plays `Data/RunSounds.asset`'s heart-lost clip on every machine: Kenney's CC0 `jingles_SAX01`, saved as `Assets/_OneMoreFloor/Audio/SFX_HeartLost.ogg`. It is stored in plain Git via that folder's `.gitattributes`, and `Editor/AudioImportRules` imports it as mono, loaded fully into memory.
  - **The players' TV is removed.** An empty, `MK_PodiumCameraAim`, keeps the podium camera's framing.
- Also:
  - `tools/homepc/sync.sh` now keeps files the PC *changed* since the last sync, not only new ones. A sync had overwritten fresh setup output there, which was then rebuilt. It also skips `__pycache__`.
  - `art-source/renders/trivia/round-06/.gitignore` keeps the full-size captures local, like the other rounds.
- Files: `tools/blender/` (build_trivia, trivia_round_two, trivia_round_three, trivia_materials, README), `tools/homepc/sync.sh`, `Assets/_OneMoreFloor/` (FloorSDK, Floors/Trivia, Game, Game/Run, Editor, Art/Editor, Audio, Data, Localization, Dev, Tests), `Assets/DefaultPrefabObjects.asset`, `ProjectSettings/QualitySettings.asset` (Unity's own re-save), `art-source/ASSET_LOG.csv`, `docs/`.
- Checks: EditMode 108/108. Room checks 8/8 (0 z-fighting pairs, brightness 0.30; the views from the podiums lost the bright TV). PlayMode 35/35 (including the new camera checks and the heart sound). Screenshots: the doorway from the hall and from the cab is clean; the button symbols read clearly.
- Other agent needs to know:
  - Parts that meet must not share a plane: stand one at least 2 mm proud, end it inside the other, or stop it short.
  - Tubes with the same radius in one plane have flat faces in a common plane, so they fight where they overlap. Build a path as one tube, or vary the radius or height.
  - Button objects are `SM_Trivia_Podium_0n_Button_<Star|Note|Gem|Crown>`.
  - The screen symbols (`AnswerIcons`) must match `SYMBOLS`, and `UiKit.AnswerColours` must match the button materials.
- Owner to check:
  - The lift doors from the hall and inside the cab: no flicker.
  - Running while turning the mouse, in both views, after setting the PC's screen to 120 Hz.
  - The new symbols and colours.
  - The heart-lost sound: in the Floor Tester, F9 costs a heart. Approve it by ear; `Data/RunSounds.asset` swaps it.
  - No TV at the stage front.
- Unfinished: the rebuild that applies the deeper button colours (`tools/homepc/build-trivia.sh`) was stopped on the laptop by Claude Code because the laptop ran low on memory. Blender on the PC carried on and made the new button textures, but the Unity scene build, bake and copy-back didn't run. Run `build-trivia.sh` again, then the z-fighting scan and room checks, and pull back the button textures (`Textures/T_Trivia_<Ruby|Sapphire|Emerald|Amber>_*`). The colours were checked on the stage with live material edits before they went into the script.
- Next: the full CC0 audio set, the Mixamo host and audience, then the lobby and lift ride.

### 2026-11-27 — Claude Code — owner's answers: early end, harder questions, Marquee lift
- Did: the owner playtested Trivia's logic ("It seems fine": step 5a done). A question now ends a moment after every player has voted (`TriviaSettings.secondsAfterEveryoneVoted`, 1 s), not only when time runs out; the hint text says so. Questions get harder per level (already the default; confirmed). Built the owner's lift pick, the Showtime Marquee, into the Trivia room (`trivia_round_three.py` `lift()`): velvet frame with bulbs, star doors, velvet cab, and two bulb floor signs that the game lights with the floor number (`Game/Run/LiftFloorSigns.cs`). The Localization package's Game-view language menu is off by default (`LocalizationEditorDefaults`): it threw editor errors when Play mode started.
- Files: `tools/blender/trivia_round_three.py`, `tools/blender/README.md`, `Assets/_OneMoreFloor/Art/Editor/TriviaReviewSceneBuilder.cs`, `Assets/_OneMoreFloor/Floors/Trivia/`, `Assets/_OneMoreFloor/Game/Run/`, `Assets/_OneMoreFloor/Editor/`, `Assets/_OneMoreFloor/Localization/`, `Assets/_OneMoreFloor/Tests/PlayMode/`, `art-source/trivia/`, `docs/`.
- Checks: room checks 7/7 (brightness 0.32), EditMode 104/104, PlayMode 31/31 (new: a question ends early once everyone has voted; the lift signs show floor 6 on a level-2 floor test). Screenshots of the lift from the hall and inside the cab.
- Other agent needs to know: lift sign segments are named `SM_LiftSign_<Out|In>_<Tens|Ones>_<a-g>` and must stay separate objects; `COL_Trivia_LiftFrameGuard*` go on the PlayerBlocker layer (review builder). Don't run editor tools (like the text setup) while PlayMode tests run: it breaks the test run.
- Owner to check: walk out of the lift and look back at it; ride in the cab view.
- Next: CC0 audio, the Mixamo host and audience, then the lobby and lift ride (the same Marquee lift).

### 2026-11-27 — Claude Code — build step 5a: Trivia's logic; Floor Tester; lift drafts
- Did: Trivia's logic, as the owner decided it: E at a podium to get into position (fixed podium camera, cursor free), Ready once everyone is in position (any player's click), 30 s per question, hidden votes changeable until time runs out (keys 1-4 or click), most votes wins, a tie asked again once and then 1 heart, wrong or no answer 1 heart, about 3 s reveal with the votes per answer and each podium's vote, 5 / 8 / 12 questions for levels 1 / 2 / 3+. Shown on the player's screen, the big screen, the players' TV and the four podium screens. Built the floor contract (`FloorDefinition`, `NetworkFloor`, `IFloorRun` with `RunMemory`, `IFloorPlayer`), the run manager (hearts, title card, cleared and game-over banners, results with Play again) and its HUD; TextMesh Pro and string tables from JSON sources. Drafted the 120-question starter bank. The owner's Floor Tester (OneMoreFloor > Floor Tester): play one floor straight away at any level, with restart / level / clear / lose-a-heart keys; developer-only assembly `OneMoreFloor.Dev` that release builds leave out. Five lift design drafts for the owner (page: https://claude.ai/artifact/A5P7NRpiryRSJmnyp2qQ5o). Rebuilt the Trivia room (picks up the gallery collider removal; adds screen markers and the run starter). Tools: `unity-eval.sh`, `remote-player.sh`, sync keeps PC-made files, `pull.sh` fixes.
- Files: `Assets/_OneMoreFloor/` (FloorSDK, Floors/Trivia, Game, Dev, Editor, Localization, Data, Tests), `Assets/TextMesh Pro/`, `Assets/AddressableAssetsData/`, `Assets/DefaultPrefabObjects.asset`, `ProjectSettings/EditorBuildSettings.asset`, `Assets/_OneMoreFloor/Art/Editor/TriviaReviewSceneBuilder.cs`, `Assets/_OneMoreFloor/Art/Tests/`, `tools/blender/lift_drafts.py`, `tools/homepc/`, `art-source/renders/lift/`, `art-source/ASSET_LOG.csv`, `docs/`.
- Checks: EditMode 104/104. PlayMode 29/29, including 6 new Trivia tests (clear and drain to game over at levels 1 and 3, a wrong answer, stepping out); the room walkthrough had a flaky last step (the test stopped ticking gravity), now fixed and 3/3. Room checks 7/7 (brightness 0.32). Two players in Multiplayer Play Mode: a joining player took a podium and started the questions; a tie was asked again, a second tie cost 1 heart, both right was correct, and a player stepping out mid-question had their vote withdrawn.
- Other agent needs to know: the review builder now adds `MK_Screen_*` markers (centre, forward out of the screen, scale = width and height) and the `RunBootstrap` prefab; keep both if the builder changes. Trivia finds podiums by `MK_Objective_0n` and `COL_Trivia_Podium_0n`. Lift drafts are in `tools/blender/lift_drafts.py` (not the room).
- Owner to check: open the Floor Tester, pick Trivia and a level, Play floor: walk to a podium, E, Ready, answer. Review the question bank (`Assets/_OneMoreFloor/Floors/Trivia/Data/TriviaQuestions.json`). Pick a lift draft. Open questions 10 and 11 in `docs/PROJECT_CONTEXT.md`.
- Next: build the lift the owner picks; then CC0 audio, the Mixamo host and audience, and the lobby and lift ride.

### 2026-11-27 — Claude Code — round 3 playtest fixes; Trivia logic decided
- Did: the owner's round 3 playtest: brightness down (exposure 2.0, measured 0.32; room check target now 0.29–0.34), carpet on every floor off the stage (new `Carpet` material in `trivia_materials.py`), dark lattice grilles removed, players' TV 1.9 m wide. Camera twitch: walking out of the lift snapped the third-person camera by up to 2 m (its shoulder point hit the door frame) and invisible collision boxes made it jump near the stage. Fix: invisible player-only colliders are on a new `PlayerBlocker` layer the camera ignores, and Cinemachine's Deoccluder (eases, ignores brief blocking) replaces the rig's built-in avoidance; settings in `PlayerCameraSettings`. Spawns moved closer to the lift's centre line. `build-trivia.sh` no longer stops silently. Recorded the owner's Trivia logic decisions in `docs/floors/trivia.md` and the decision log.
- Files: `tools/blender/`, `tools/homepc/`, `Assets/_OneMoreFloor/Game/Player/`, `Assets/_OneMoreFloor/Data/`, `Assets/_OneMoreFloor/Editor/`, `Assets/_OneMoreFloor/Art/Editor/`, `Assets/_OneMoreFloor/Art/Tests/`, `Assets/_OneMoreFloor/Tests/`, `ProjectSettings/TagManager.asset`, `docs/`.
- Checks: room checks 7/7 twice (brightness 0.32). EditMode 82/82, PlayMode 23/23 twice. Camera on the lift exit, corner steps, ramps and walls: no single-frame jumps over 0.13 m (was 2 m), camera stays out of walls.
- Other agent needs to know: new physics layer 9 `PlayerBlocker` for invisible colliders that stop players but not the camera; the review builder puts `COL_Trivia_DecorProxy`, `COL_Trivia_ApronEdgeGuard*` and `COL_Trivia_RearPanelGuard` on it.
- Owner to check: running around, especially out of the lift and down the corner steps: is the twitch gone?
- Next: build Trivia's logic (plan agreed with the owner today), then CC0 audio, then the Mixamo host and audience, then the lobby and lift ride.

### 2026-11-26 — Claude Code — Trivia art round 3 (built by Claude Code)
- Did: the owner moved round 3 from Codex to Claude Code until he hands the art back (AGENTS.md exception). Built round 3 with `tools/blender/trivia_round_three.py` after the round 2 pass: the lift at the centre of the back wall; 10 rows at 1.3 m with ramped centre and side aisles; curved corner flights; no front rail or stage-front bars; galleries kept but unreachable (stairs gone, side gallery seats added, doors at the back); rope tie-backs; upright TV and podium monitors (`MONITOR_TILT` in `build_trivia.py`); dressed TV back and control desk; chandeliers, ivory ceiling, exposure 2.3; proxy colliders and play-area markers. Installed Blender 5.2.3 on the home PC (owner's OK) and added `tools/homepc/` build tooling (`blender.sh`, `pull.sh`, `build-trivia.sh`, address recovery in `common.sh`). Updated the review builder (doors slide along the rear wall, spawns face the doors, light `range_m`, probe positions) and rewrote the walkthrough test for the new layout. Codex's round 3 request is closed: Claude Code did it.
- Files: `tools/blender/`, `tools/homepc/`, `Assets/_OneMoreFloor/Art/Editor/`, `Assets/_OneMoreFloor/Art/Tests/`, `Assets/_OneMoreFloor/Tests/`, `art-source/trivia/README.md`, `art-source/ASSET_LOG.csv`, `docs/`, `AGENTS.md`, `CLAUDE.md`. The model, textures, review scene and lightmaps stay local (not in Git) as before.
- Checks: all 7 room checks pass (brightness 0.36). PlayMode 23/23 twice, including the new walkthrough; EditMode 82/82; no console errors or warnings. About 175 fps uncapped on the RTX 3060. Tests now disable the real mouse and keyboard while they drive the player: real input from the PC (or Parsec) had been steering the player mid-test.
- Other agent needs to know: if the owner hands the art back, start from `art-source/trivia/README.md` ("What changed") and rebuild with `tools/homepc/build-trivia.sh`. Light numbers no longer repeat after removals (`LIGHT_NUMBERS` in `build_trivia.py`).
- Owner to check: playtest round 3 on the home PC through Parsec: walk out of the lift and down the aisle, up the corner steps, look at the tie-backs, the TV back, the chandeliers and the brightness, and run around for the camera feel.
- Next: the owner's round 3 playtest feedback.

### 2026-11-20 — Claude Code — automated room checks for the Trivia art
- Did: built the checks each art round must pass before the owner playtests (`Assets/_OneMoreFloor/Tests/EditMode/RoomChecks/`). They cover where players can reach (against `MK_PlayArea_nn` boxes), standing inside visible meshes, the walking route to the podiums, small floor edges, upright screens and brightness (the owner's target is 0.35). The checks are Explicit, so everyday runs skip them. Wrote round 3 for Codex (`docs/floors/trivia_art_feedback.md`) with the owner's answers: lift at the back centre, ramped centre aisle, steps at both front stage corners, lift opens straight into the hall.
- Files: `Assets/_OneMoreFloor/Tests/EditMode/`, `docs/`, `HANDOFF.md`.
- Checks: on the home PC, 82/82 everyday EditMode tests pass. On round 2 the room checks catch everything the owner reported: players reach the 4.8 m gallery deck; the player fits inside visible meshes on 973 spots (back curtain, tied drapes, proscenium capitals, pilasters…); the TV is tilted 25° and the podium screens 16.7°; brightness is 0.12 with up to 91% of the view near-black. The route and floor-edge checks pass.
- Other agent needs to know: run the checks before handing round 3 back. Name pass-through visuals with `Beam`, `Haze`, `Glow` or `Decal`.
- Owner to check: nothing until round 3.
- Next: Codex builds round 3. Claude Code reruns the checks, then opens the room on the home PC.

### 2026-11-19 — Claude Code — camera twitch while running
- Did: the owner saw the view twitch while running. Measured it on the home PC, frame by frame. Causes: (1) the character climbs each 20 cm step in a few milliseconds, so the camera jolted up to 38 mm per frame; (2) VSync was off, so the Editor drew ~300 fps into Parsec's 60 fps stream. Fixes: the camera now eases up and down steps (`stepSmoothTime`, `maxSmoothedStep` in `PlayerCameraSettings`); VSync on for players; `PlaytestFrameRate` Editor script caps Play mode to the stream rate (FishNet resets the cap to 500, so it is re-applied). Added `PlayerController.PlaceAt` for teleports.
- Files: `Assets/_OneMoreFloor/Game/Player/`, `Assets/_OneMoreFloor/Data/`, `Assets/_OneMoreFloor/Editor/`, `Assets/_OneMoreFloor/Tests/PlayMode/`, `ProjectSettings/QualitySettings.asset`, `docs/PROJECT_CONTEXT.md`.
- Checks: on the home PC, 82 EditMode tests pass; 22 of 23 PlayMode tests pass, including the new stairs test. The failure is Codex's walkthrough test, which writes into `art-source/` (not synced to the PC). On stairs the camera now rises at the stairs' slope (≤15 mm per frame at ~250 fps) instead of jolting. Flat running and standing were already smooth (camera within 0.1 mm). The camera's collision with props caused no pops. Play mode holds 60 fps on the PC.
- Other agent needs to know: the test arena's jump block `GapAfter5m` overlaps half the stairs (my layout mistake, harmless).
- Owner to check: whether running, and running up the stage steps, still feels twitchy.

### 2026-11-19 — Claude Code — home PC: agents open Unity themselves
- Did: added `tools/homepc/open-unity.sh`, which opens Unity on the home PC's desktop from the laptop (a one-off scheduled task, deleted straight away) and waits until it's ready. The owner asked for this and allowed the script in `.claude/settings.local.json`. The laptop now reaches the PC by name (`WeiBin`), because its IP address changed from .207 to .103. Sent round 2 to the home PC and opened it for the owner's playtest.
- Files: `tools/homepc/`, `docs/PROJECT_CONTEXT.md`, `HANDOFF.md`.
- Checks: the script started Unity in the owner's desktop session (session 5) and left no task behind. In Play mode, the Trivia review scene runs on the RTX 3060 at about 190–300 fps, with no Console errors or warnings.
- Other agent needs to know: before a home PC playtest, run `bash tools/homepc/sync.sh`, then `bash tools/homepc/open-unity.sh`. Codex's round 2 request is done (synced and opened).
- Owner to check: playtest round 2 through Parsec and give comments.
- Next: turn the owner's comments plus my six round 2 findings into a round 3 request for Codex.

### 2026-11-12 — Claude Code — review of Trivia art round 2
- Did: reviewed Codex's round 2 in Unity on the laptop, with my own captures from 10 viewpoints. Made `tools/homepc/sync.sh` report an unreachable home PC instead of failing silently. The room has not been sent to the home PC: the laptop was off the home network.
- Files: `tools/homepc/`, `HANDOFF.md`.
- Checks: 82 EditMode and 22 PlayMode tests pass. 997,614 triangles, no broken materials, 3 lightmaps, no Console errors from the room. On the laptop's Intel Arc graphics: about 68 fps in a small 826×400 Game view, looking out of the lift.
- Other agent needs to know: all nine items are addressed, but I found issues the owner may want fixed before he playtests. (1) The tie-back is a 3 cm straight rod that enters the curtain; it doesn't read as a rope wrapped around it. (2) Ground seating rows are now 2 m apart, which makes the hall look emptier, against item 8. (3) The audience side walls are still mostly bare, and the ornate side boxes were removed. (4) The step landing is a plain slab with no trim, the stage's lit gold edge stops dead where it meets it, and floor lamp 09 and an urn stand at the top of the steps. (5) The players' TV is 1.4 m wide: from the outer podiums it is about 6 m away at a steep angle, and its plain black back faces the audience at centre stage. (6) The rear control desk is plain black boxes. These are not a request yet: the owner decides.
- Owner to check: decide whether Codex fixes these first or he playtests first.
- Next: on the owner's decision, either a round 3 request to Codex, or `tools/homepc/sync.sh` and a playtest on the home PC.

### 2026-11-12 — Codex — Trivia art round 2 WIP
- Did: completed the nine feedback items and whole-room audit, keeping the hall's outer dimensions. Fixed attached curtain ties, lift floor overlap and all lamp axes; turned podiums, added the shared TV, moved steps to the lift corner, expanded the big screen, and made seating/galleries/control/camera positions functional. Rebuilt and rebaked Unity, reviewed twelve matching before/after pairs. Closed the round-2 open request; stopped for playtest.
- Files: owned art folders, `tools/blender/`, asset log and this handoff. Evidence and remaining gaps: `art-source/renders/trivia/round-05/review.md`; complete list of 648 changed/added/removed imported object records: `name-changes.md` beside it. Source, reports, new C# metas and small ordinary-Git JPEGs are committed; large generated art/metas stay local pending approval and are included by home-PC sync.
- Other agent needs to know: 997,614 imported triangles (down 35.6%), 397 render meshes, 96 colliders, 16 buttons, 6 live surfaces, 50 light markers, 25 materials/110 maps. Big screen and player TV share 2.9634146:1. Objectives face +Z at y=0.6, z=1.45; host is (-6.4, 0.6, 3.1); button press vector is (0, -0.978148, +0.207912). New optical markers and explicit FBX basis conversion fix nested lamp transforms. Import README has all contracts. Baked scene: 185 receivers, 42 UV2 copies, 3 lightmaps and 113 probes.
- Checks: final rebuild/captures/source and imported audits pass; all 12 actual lamp lenses align and all 20 player-to-TV rays clear. Whole-room coplanar scan removes the 7.5 m² hall/cab defect; 31 retained construction/decorative contact pairs are classified candidly in the journal. 82 EditMode + 22 PlayMode tests pass, none skipped. Existing player motor walks lift/stage, all seating rows, rear control, both gallery stairs and galleries; first/third-person evidence saved. Shared project settings restored after Unity's automatic serialization.
- Owner to check: after Claude syncs the home PC, assess four-player/camera comfort, TV readability, moving shimmer and the revised room. Cloth/flower/ornament realism still falls short of the concepts; 500k visible triangles, laptop performance and multiplayer room behaviour remain unproven. This is WIP pending owner acceptance, not a passed visual gate.
- Next: Claude Code sends this room to the home PC and opens the review. No further self-directed art refinement before the owner's feedback; host/audience and game rules remain outside this art round.

### 2026-11-11 — Claude Code — owner's first Trivia playtest
- Did: the owner playtested iteration 22 on his home PC. Wrote his feedback up as round 2 in `docs/floors/trivia_art_feedback.md`, after confirming three defects in the review scene's data: the lift and hall floors overlap at the same height, the 4 floor lamp heads point down while their lights shine up, and the tie-back is one floating 19.8 m band. Updated the art brief and the Trivia spec to match his decisions.
- Files: `docs/floors/`, `HANDOFF.md`, `docs/PROJECT_CONTEXT.md`.
- Other agent needs to know: the owner decided the players face the audience, one TV for the players sits at the centre of the stage front, the stage steps move to the lift side, and the big screen loses its side panels. The room's size is fine. His design instruction is quoted in the feedback file and applies to the whole room.
- Owner to check: nothing until Codex finishes round 2.
- Next: Codex does round 2. Claude Code then runs `tools/homepc/sync.sh` and opens the room on the home PC for the owner's next playtest.

### 2026-11-10 — Claude Code — home PC playtest setup
- Did: set up the owner's home PC (RTX 3060) as the playtest machine, reached from the laptop over SSH. Installed the Unity CLI and Unity 6000.3.28f1 there, copied the project to `C:\OneMoreFloor`, and added `tools/homepc/sync.sh` to send changes. Work and files stay on the laptop.
- Files: `tools/homepc/`, `HANDOFF.md`, `docs/PROJECT_CONTEXT.md`.
- Other agent needs to know: how it works is in `docs/PROJECT_CONTEXT.md` section 11. After an art round, run `tools/homepc/sync.sh` before the owner playtests; it also sends the local-only art. Never edit the copy on the home PC.
- Checks: the owner opened the project there through Unity Hub (**Add > Add project from disk**, `C:\OneMoreFloor`). Claude Code opened the Trivia review scene and pressed Play over SSH: Unity reports the RTX 3060, 319 lightmapped renderers and 2 lightmaps loaded, no broken materials, no Console errors, about 230–245 fps with one player.
- Owner to check: playtest the Trivia review scene on the home PC and give feedback on the room's look and size.
- Next: Claude Code passes the owner's feedback to Codex as an open request. The Trivia rule questions in `docs/floors/trivia.md` still need answers before build step 5.

### 2026-11-10 — Claude Code — review of Trivia art, iteration 22
- Did: reviewed Codex's iteration 22 (journal, comparisons, import notes). Recorded the owner's decision to playtest only on his home PC (RTX 3060) through Parsec. Confirmed that a fresh clone can't download LFS files: GitHub answers "This repository exceeded its LFS budget". No code or art changed.
- Files: `HANDOFF.md`, `docs/PROJECT_CONTEXT.md`.
- Other agent needs to know: the review scene has not been opened for the owner yet. Unity must run on the home PC for his playtests, and the local-only files (Starter Assets, Trivia's FBX, maps, materials and review scene) exist only on the laptop. Don't start more self-directed refinement passes: the next input is the owner's playtest feedback.
- Owner to check: decide how the home PC gets the project (`docs/PROJECT_CONTEXT.md` section 13, questions 8 and 9).
- Next: set up the home PC, then the owner playtests the Trivia review scene there.

### 2026-11-09 — Codex — Trivia refinement WIP
- Did: pulled latest; rebuilt denser rose/phlox bouquets, rounded petals and veined leaves, refined carved relief, added cloth specular maps/wood clearcoat and warm-white bulbs. Rendered iteration 22 from all three fixed cameras and reviewed close-ups. Room proportions remain frozen.
- Files: owned art folders and this handoff. Current journal/comparisons: `art-source/renders/trivia/round-04/` and `round-01/comparison-22_view-*.jpg`. Large binaries/metas remain local pending approval; small JPEG evidence retains the scoped ordinary-Git exception while LFS quota is exhausted.
- Other agent needs to know: review lighting now includes baked areas/bounce, 319 lightmapped renderers, 79 UV2 mesh copies and 113 light probes. Preserve Custom cubemap assignments/indoor fallback and the corrected reflection bake: disable reflection feedback and import linear HDR. A saturated-probe failure was isolated and fixed; the audit now rejects excessive/nonfinite HDR. Screen is Unlit; wood Complex Lit; cloth low-F0 Lit. Full light counts, settings and rebuild commands are in `art-source/trivia/README.md`.
- Checks: 1,549,521 imported triangles (+12.3%), 520 render objects, 25 materials/110 maps (17 sets 2K, 8 at 64px). All 179 source interaction/collision checks and 77 imported markers unchanged. Geometry/import/HDR audits pass; 82 EditMode + 22 PlayMode tests pass, none skipped, including saved lighting and first/third-person walking captures. Shared settings unchanged. Existing shared-seat FBX export warnings remain; imported bindings pass.
- Owner to check: playtest still deferred. Saved comparisons show remaining procedural flower/ornament repetition, regular folds, darker reverse hall and engine reflection/sheen gaps. Performance is unproven. Differences are not all minor; the visual gate remains open.
- Next: Claude Code has the local FBX, 110 maps/25 materials, 79 colliders, 16 buttons, 5 screens, stable markers and review/bake tools ready when integration is appropriate. Bespoke cloth/ornament, production reflections/LODs and laptop/two-player checks remain; reserve proportion changes for the owner's later feedback.
