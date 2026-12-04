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

### 2026-11-08 — Codex — Trivia art loop, refinement WIP
- Did: continued the authorized refinement after pulling latest. Added heavier gathered curtains/tassels, cloth swags, carved leaves/rosettes, damask and varied surface roughness, padded seat backs, fabric bunting, detailed lamps, fluted urns and rebuilt bouquets. Reviewed iterations 17–21, rejected angular petals/stems and intersecting urn surfaces, and rerendered all three fixed reference views at 2x resolution. Room proportions remain unchanged as requested.
- Files: `art-source/`, `tools/blender/`, `Assets/_OneMoreFloor/Art/`, `HANDOFF.md`. Current evidence: `art-source/renders/trivia/round-01/comparison-21_view-*.jpg` and `round-03/` before/after, close-up, Blender/Unity and walking captures. Scripts, evidence, provenance and reports are committed; model/maps/materials/review scene/probes and their metas remain local pending approval. Small evidence uses the existing scoped ordinary-Git exception because LFS quota remains exhausted.
- Other agent needs to know: fixed a real review-lighting defect: independently baked reflection maps vanished on scene reload. They now serialize in Custom probe mode with an indoor fallback; both reloaded-scene validation and the walking test check this. All 179 source interaction/collision checks and all 77 imported marker positions/axes are unchanged. 1,379,764 Unity triangles (+46% from iteration 16), 520 render meshes, 25 materials, 106 maps (17 sets at 2K, 8 at 64px); 79 colliders/16 buttons/5 screens/43 lights. Blender/import audits pass; 82 EditMode + 22 PlayMode tests pass, none skipped. Shared graphics/settings assets are unchanged.
- Owner to check: no playtest requested now; he explicitly deferred it. Review the saved comparisons when ready. Remaining gaps are documented candidly: repeated sculpted detail, botanical realism, cloth/URP material response, production indirect light, and unproven laptop performance. The original “only minor differences” gate is not claimed passed.
- Next: continue from the owner's visual feedback; reserve room-proportion changes for his later playtest. Claude Code has the local FBX, maps/materials, stable reactive parts/markers/colliders, lighting sheet and corrected review scene available for integration when appropriate. Do not treat this WIP as art acceptance or a later build-step approval.

### 2026-11-06 — Codex — Trivia art loop, polish pass WIP
- Did: pulled latest; inspected native renders for zigzags and geometry defects. Added 4x MSAA + High SMAA to art review rendering, mipmaps/trilinear/aniso filtering, smoother petals/leaves, corrected balcony seat intersections and closed the top-step gap. Rerendered all three reference angles at 2x resolution/192 samples; iteration 16 comparisons and controlled AA-off/on crops are saved.
- Files: `art-source/`, `tools/blender/`, `Assets/_OneMoreFloor/Art/`, `HANDOFF.md`. Added an art-owned review scene builder, temporary quality override and walk-through test; existing gameplay/controller files and shared graphics assets are unchanged. Generated scene/probes, blend/FBX/maps/materials and their metas remain local pending approval.
- Repository note: GitHub rejected the first push because its LFS budget is exhausted. This iteration's five small comparison images use a scoped ordinary-Git exception in `art-source/renders/trivia/.gitattributes`; large art remains excluded. Existing LFS history is unchanged and may remain unavailable to fresh clones until the account's quota is restored.
- Other agent needs to know: the review scene copies the existing MovementTest local-host player/camera and adds the theatre, 79 colliders, open door display pose, 43 lights, four shadow sources and two baked reflection probes. It has no Trivia rules or baked indirect light. All 77 imported marker positions/axes are unchanged. 945,460 imported triangles (+98,799, mainly petal curves), 102 maps, 24 materials; performance target remains unproven. Blender/import audits pass; 82 EditMode + 22 PlayMode tests pass. New test walks out of the lift, climbs the stage and captures both views with AA enabled.
- Owner to check: Unity menu **OneMoreFloor > Art > Open Trivia Review**, then **Play** and click Game view. WASD/mouse, Space jump, V first/third person, scroll camera distance, Escape cursor. Assess close-up edges/moving shimmer, stage navigation, camera comfort and mood. Evidence and remaining gaps: `art-source/renders/trivia/round-02/review.md`.
- Next: owner playtest and feedback. Richer cloth/flowers/ornament, closer reverse-hall proportions, production lighting and distance LODs still need work; the original reference gate is not claimed passed. Keep interaction pivots and marker names stable.

### 2026-11-06 — Codex — Trivia art loop, round 1 WIP
- Did: pulled latest; built the theatre in Blender after validating one podium in Unity. Rendered all three reference views through 14 passes; saved labelled comparisons and a candid difference journal. Renamed/logged the 3 concepts and preserved the owner's exact ChatGPT prompt. Created the requested art folders, asset log, export scripts and lighting sheet. Visual quality gate remains open; this is not an approved final-art handoff.
- Files: `art-source/`, `tools/blender/`, `Assets/_OneMoreFloor/Art/`, `HANDOFF.md`. Large blend/FBX/maps/materials and their metas remain local as the brief requires; scripts regenerate them after a fresh clone.
- Other agent needs to know: ready locally: `SM_Trivia_Theatre.fbx`, 102 texture maps, 24 URP materials, 79 collision meshes, 16 buttons, 5 live screens, 43 light markers, 3 marquee chase sets and 12 pan/tilt hierarchies. Import notes: `art-source/trivia/README.md`. 846,661 Unity triangles (901,052 source); roughly 500k visible target not yet demonstrated. Geometry/import audits passed, a measured 1.8 m KyleRobot fits, and all existing tests passed (82 EditMode, 21 PlayMode). Flowers are a documented procedural substitute because no suitable connected AI 3D provider was available.
- Owner to check: `art-source/renders/trivia/round-01/comparison-14_view-1.jpg` through `view-3.jpg`. Ornament, cloth/flower variation, reverse-view proportions and material/lighting polish still fall short of the references. No art acceptance or playable-camera comfort is claimed.
- Next: continue art refinement from the journal; use the importable WIP for an integration review after the owner reviews it. Claude Code owns the walkable scene and engine lighting. Preserve object names, pivots and markers, and commit the large assets only after the owner approves a version.

### 2026-11-05 — Claude Code — art loop
- Did: raised run speed to 5.8 after the owner's playtest. Switched Trivia to the owner's art loop: Codex builds real 3D assets from the concept images, Claude Code imports them, the owner playtests, and it repeats until he is satisfied.
- Files: `Assets/_OneMoreFloor/Data/`, `HANDOFF.md`, `docs/`.
- Other agent needs to know: see your updated request above. Don't build the grey kit from 2e for Trivia. Add a log entry listing what's ready so Claude Code can import it.
- Owner to check: run Codex with the message from chat.
- Next: Codex builds the first round. Claude Code imports it into a scene the owner can walk around, then does steps 4 and 5 between rounds.

### 2026-11-05 — Claude Code — build step 3
- Did: built movement, the camera with scroll zoom and the `V` key, and 2-player networking, using the package's robot. Recorded Trivia's team voting rules in `docs/floors/trivia.md`. All 103 tests pass (82 EditMode, 21 PlayMode). In a real 2-player run, each player saw the other, and the host saw Player 2's movement and run animation.
- Files: `Assets/_OneMoreFloor/Game/`, `Editor/`, `Tests/`, `Data/`, `Assets/Settings/PlayMode/`, `ProjectSettings/`, `AGENTS.md`, `HANDOFF.md`, `docs/`.
- Other agent needs to know: Unity's character package is in `Assets/Starter Assets/`, local only and not in Git. The player layer is `Player`. The test arena reads `docs/sizes.json`, so re-run its builder after those numbers change.
- Owner to check: press Play and try the controls for feel. Answer the open questions in `docs/floors/trivia.md`.
- Next: the owner tries step 3, then Claude Code does step 4 (game loop). Codex can do 2e while Claude Code isn't working.

### 2026-11-05 — Claude Code — before build step 3
- Did: the owner wrote the Trivia spec and added 3 concept images. Renamed the spec to `docs/floors/trivia.md`, filled in its id and drafted its asset list from the images. Playtests now use a real character instead of a capsule: the owner is downloading Unity's character package.
- Files: `HANDOFF.md`, `docs/`.
- Other agent needs to know: the concept images are in `art-source/concept/floors/trivia/` and are not committed yet: rename them, log them and commit them (see Open requests). They show one design, a game-show stage. Final art for it waits for the greybox playtests and the style choice.
- Owner to check: answer the open points on the Trivia spec. Download the package.
- Next: Claude Code imports the package, checks its licence, then does steps 3 and 4.

### 2026-11-05 — Claude Code — after build step 2c
- Did: the owner confirmed 2c. Removed the controller and Steam Deck requirements: the game is keyboard and mouse only for now. Made Trivia the vertical slice, so it is finished to production quality before the next floor's design starts. Dropped the Asset Store package: I write movement and camera myself, with a capsule standing in until the owner's character arrives.
- Files: `AGENTS.md`, `HANDOFF.md`, `docs/`.
- Other agent needs to know: art budgets now target a mid-range laptop instead of a Steam Deck, and concept images are checked at 1280×720. Your final art work (step 8) is Trivia's room, the lobby and the elevator, not Collapse Escape.
- Owner to check: write `docs/floors/trivia.md`. Put concept images in `art-source/concept/floors/trivia/`.
- Next: Codex does 2e. Claude Code does step 3.

### 2026-11-05 — Claude Code — build step 2c
- Did: built the core rules in `Core`: hearts pool, run phases, seeded random generator, floor picker, difficulty levels and visual tiers. Added the `GameRules` and `DirectorSettings` data assets. All 64 EditMode tests pass from the command line. P0 now focuses on Trivia, seen through to completion before Collapse Escape starts.
- Files: `Assets/_OneMoreFloor/Core/`, `Game/`, `Data/`, `Tests/EditMode/`, `art-source/concept/`, `AGENTS.md`, `HANDOFF.md`, `docs/`.
- Other agent needs to know: nothing changes for 2e. Put concept images in `art-source/concept/floors/<floor-id>/` or `style-tests/<style>/`.
- Owner to check: nothing to test; there is nothing to play yet. Write `docs/floors/trivia.md`. Do step 2d. Decide section 13, questions 8, 11 and 12.
- Next: Codex does 2e. Step 3 needs the character package from 2d and an answer to question 11.

### 2026-11-05 — Claude Code — before build step 2
- Did: recorded the owner's camera decisions and the new approach to sizes. Wrote `docs/sizes.json` with starting guesses for what every floor shares. Each floor now gets its own size from its spec and from playtests.
- Files: `AGENTS.md`, `HANDOFF.md`, `docs/`.
- Other agent needs to know: in 2e, build grey pieces only. Final rooms wait for the greybox playtests and the style choice (section 9, steps 5, 6 and 8). Concept images in `art-source/concept/` are reference only.
- Owner to check: write `docs/floors/trivia.md` from the template. Do step 2d. Answer section 13, question 8 before step 3.
- Next: Codex does 2e. Claude Code does 2c once the owner OKs the plan.

### 2026-11-05 — Claude Code — build step 1
- Did: installed and signed in the Unity CLI. Set up Git and LFS. Added Cinemachine 3.1.7, ProBuilder 6.1.4, Localization 1.5.13, Multiplayer Play Mode 2.0.2, Newtonsoft JSON 3.2.2 and FishNet 4.7.4. Added the folder layout, the code modules and one EditMode test, which passes from the command line. Updated the docs for the owner's decision: each player chooses first-person or third-person view and can change it with the mouse scroll wheel or other custom controls. Corrected FishNet's licence in the docs (its own licence, not MIT).
- Files: `.gitignore`, `.gitattributes`, `Packages/`, `ProjectSettings/`, `Assets/FishNet/`, `Assets/_OneMoreFloor/`, `AGENTS.md`, `HANDOFF.md`, `docs/`.
- Other agent needs to know: rooms stay sized for the third-person camera. Characters keep the full animation set, because teammates and third-person view show them. `docs/sizes.json` is listed in the setup entry below but isn't in the project; the owner has been asked to add it. Update the relevant Markdown files whenever something notable changes. The commit history lists only `OrangeCatLoves` (see `AGENTS.md` for both rules).
- Owner to check: nothing for step 1; the owner confirmed it. The repo stays public, and the work is pushed. Agents now run every check they can and ask the owner only for what needs a person (see `AGENTS.md`).
- Next: the owner decides how `docs/sizes.json` should work, which Codex needs for 2e. Claude Code does 2c after showing its plan.

### 2026-11-04 — Owner — setup
- Did: created the Unity 6.3 LTS project (Universal 3D template, local project, Unity CLI on). Added `AGENTS.md`, `CLAUDE.md`, `HANDOFF.md`, and in `docs/`: `PROJECT_CONTEXT.md`, `sizes.json`, `floors/_TEMPLATE.md`.
- Next: Claude Code does build step 1. Codex starts step 2e after that.
