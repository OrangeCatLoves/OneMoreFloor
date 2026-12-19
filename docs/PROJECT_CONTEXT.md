# OneMoreFloor — Project Context

Version 0.11 · 5 Nov 2026 · Owner: Wei Bin (GitHub: OrangeCatLoves)

The single source of truth for what the game is and how it is built. Written for the owner and for AI coding agents (Claude Code, Codex).

- **Status:** pre-production. Build steps 1 and 2c are done. Build step 3 (movement and camera) is built and waiting for the owner to try it. Trivia's logic (step 5a) is done: the owner playtested it (27 Nov 2026). Trivia's art round 3 is built, now with the Showtime Marquee lift; the Floor Tester plays one floor directly (section 11). The owner's 4 Dec 2026 notes (lift z-fighting, camera jitter, prompt, answer symbols, heart sound, players' TV) are done and wait for his playtest.
- **Current focus:** Phase P0, on Trivia only (section 9). Next: CC0 audio, the Mixamo host and audience, and the lobby and lift ride. No backend work yet.
- **Character art (owner, 10 Dec 2026):** the previous character work is cancelled and fully removed (repo, both machines, the private preview page). Claude Code is building the new characters to the owner's brief and approved plan (section 7, Characters). Since 18 Dec 2026 they are goofy characters fully covered by an outfit. Round 1 of the outfit style test (stunt suit, puffer snowsuit, mascot costume) had the right idea but looked "rather surgical" (owner, 19 Dec 2026). Round 2 is built (19 Dec 2026), after his go-ahead ("Yes proceed with all of them"): eight outfits on the Athletic body (Snow day, cardboard robot, stunt rider, mascot, deep-sea diver, bomb-disposal suit, tin knight, beekeeper), on the private review page "Outfit style test". Waiting for his shortlist of two or three.
- **Conflicts:** if this file disagrees with the code or with the owner's latest instruction, stop and ask.

---

## 0. Rules for AI agents

These rules are repeated in `AGENTS.md`, which Claude Code and Codex load automatically. Change both together.

- The owner is a strong software engineer (Java, Go, Python, TypeScript, SQL, Docker) but new to game development and Unity.
  - Explain game-dev ideas in plain words. Define any jargon in one line.
  - For anything he must do in the Unity Editor, give exact steps: menu paths, Inspector fields, values.
- Keep replies short and direct.
- Don't ask the owner to do setup you can do yourself, such as creating folders. Do it and tell him the exact path.
- The owner has handed technical decisions to the agents. Make them and report them. Design stays his.
- **The owner designs the story, the setting and every floor's rules.** Never invent them. If something is missing or unclear, use a neutral placeholder and ask.
- **Old character work cancelled (owner, 10 Dec 2026):** its models, generator scripts, preview pages and renders are all removed. Don't rebuild that cast or resume its workflow, and don't use the Trivia concept images as character reference (keep the images). The owner's new character brief is in `docs/PROJECT_CONTEXT.md` section 7 (Characters).
- Ask before adding packages, assets, paid services or new top-level folders.
- Never edit vendored code (`Assets/FishNet/`, `Assets/Starter Assets/`, third-party packages).
- `docs/` belongs to the owner. Read it; edit it only when the owner asks or to record a notable change (see the rule on notable changes below).
- Doors, corridors, stairs, ceilings and the elevator get their sizes from `docs/sizes.json` (metres). Don't hard-code these in scripts or models. Each floor's overall size starts from its spec and is tuned by playing.
- Game rules are plain C# with no `UnityEngine` references, and have unit tests.
- The host decides outcomes. Clients only send requests.
- All randomness comes from the run's seeded random generator. Never `UnityEngine.Random` in game rules.
- Tunable numbers live in data assets (ScriptableObjects), not in code.
- A floor never references another floor. Floors talk to the game only through the Floor contract (section 4).
- The game is played with keyboard and mouse. Read input through Input System actions, not raw keys, so players can rebind controls and a controller could be added later.
- All on-screen text comes from the string tables. Never hard-code text (section 5).
- Follow the build order (section 9). Don't start work from a later phase until the current gate passes.
- Only one agent runs at a time. Start every session by reading `HANDOFF.md`; end it by adding an entry there and committing (start the commit message with `WIP:` if the owner hasn't confirmed the work yet). The commit history lists only `OrangeCatLoves`: no co-author or AI attribution lines.
- Work in small steps. After each change: what changed, what you checked and the results. Run every check you can yourself; ask the owner to test only what needs a person (how it feels, looks and plays, or hardware you can't reach).
- When something notable changes (a decision, a tech choice, the project's setup or build status), update the relevant Markdown files in the same session so they stay accurate. Record the owner's decisions; don't make them for him.
- Unclear design rule? Check section 13 and ask. Don't guess.

---

## 1. The game

OneMoreFloor is a 3D challenge game on Steam for Windows PC, played with keyboard and mouse, solo or in co-op, in first-person or third-person view (each player's choice). Players ride an elevator up a building. Every floor is a surprise challenge from a different genre: trivia, escaping a collapsing building, shooting monsters, a spelling bee, parkour, finding keys while a monster hunts you. The team stays on a floor until it clears it, and every mistake costs hearts from one shared pool. When the pool hits zero, the run ends on the spot. Score = floors cleared. Two leaderboards — solo and multiplayer — show the highest floors.

The higher the team climbs, the harder the floors get and the more epic they look: ordinary rooms at the bottom, other worlds further up.

- **Tone:** tense but fun. Thrilling and sometimes scary, but light enough to laugh at a fail. Like a deadly game show.
- **Story and setting:** designed by the owner in `docs/STORY.md`. Until it exists, use a neutral building.
- **Business model:** paid game, one price on Steam. No in-game shop.
- **Between runs:** cosmetic unlocks only (section 2).
- **Language:** English only at launch.
- **First release (MVP):** solo + co-op, 12–15 floors. PvP comes in a later release.

**Design pillars** — judge every feature against these:
1. **Surprise** — players never know what the next floor is.
2. **Instant clarity** — any floor is understood in ~5 seconds (name + one-line goal). Surprise must never mean confusion.
3. **Thrill** — time pressure, shared stakes, close calls.
4. **Climb higher** — short floors, a fast loop, a score worth chasing, and harder, more epic floors the higher you go.

---

## 2. Core rules

*(tunable)* = lives in data. *(default — confirm)* = needs the owner's sign-off (section 13).

### Modes
| Mode | Players | Status |
|---|---|---|
| Solo | 1 | MVP — build first |
| Co-op | 2–4 | MVP — build after solo |
| PvP (solo and team) | TBD | Later release |

### Lobby and joining
- Lobby *(default — confirm)*: players gather, pick a character and colour, see both leaderboards, ready up, and step into the elevator.
- Players join in the lobby only, never mid-run *(default — confirm)*.

### Camera view
- Each player chooses first-person or third-person view. Players start in third person.
- The mouse scroll wheel zooms the camera smoothly, and scrolling all the way in becomes first person. The `V` key switches views, for laptops where scrolling is awkward, and players can rebind it. Players can change view at any time, so there is no separate menu for it.
- In first person, a player sees only their own arms.
- The view is personal: it changes only that player's camera. Teammates still see their full character.
- A floor may switch the view when it needs to (e.g. a trivia screen). A floor's spec can also limit it.

### Hearts
- One shared pool per run.
- Starting hearts = `heartsPerPlayer × players` *(tunable; default 10)* → 1p: 10, 2p: 20, 3p: 30, 4p: 40. Hearts grow in proportion to team size.
- Why 10: every mistake costs hearts, so the pool must cover many mistakes. At about 1 mistake per player per floor, 10 hearts per player last about 10 floors; at ~90 s per floor that is 10 × 90 s = 15 min of play. Tune in playtests.
- Each floor's spec says what costs hearts and how many. One mistake can cost more than 1 heart.
- Hearts can be lost at any moment during a floor, not only at the end. They are only lost during play: a late hit after a floor is cleared, or anything during the title card, costs nothing *(default — confirm)*.
- Hearts reach 0 → the run ends immediately, usually mid-floor → results screen → score submitted.
- Future: some floors may give hearts back (the owner will design these). All heart changes go through the run manager, so adding this later is a small change.

### Floor loop
1. Elevator ride (~5–10 s, *tunable*). The next floor is chosen and loaded behind closed doors.
2. Doors open → title card: floor name + one-line goal (~5 s) → countdown.
3. Play. Mistakes cost hearts, and the team keeps trying. A floor can't be failed or skipped: the team keeps going until it clears the floor or runs out of hearts.
4. Floor cleared → everyone back in the elevator → floor count +1 → next ride.

### Floor rules (set by the owner, per floor)
- The owner writes every floor's rules in its spec (`docs/floors/<id>.md`, from `docs/floors/_TEMPLATE.md`): what clears it, what costs hearts and how many, how players respawn or the floor resets, and how it gets harder.
- No global default — floors differ. Example: Spelling Bee needs every player to pass at least twice.
- Every spec must answer: what stops a team from stalling forever? Recommended: something keeps costing hearts when the team stops making progress (e.g. a timer that costs a heart, then restarts).
- Target length of a clean run through one floor: 30–120 s *(tunable)*.

### Difficulty (floors get harder as you climb)
- Each floor number has a difficulty level. Default *(tunable)*: level = 1 + ⌊(floor − 1) ÷ 5⌋, so the level goes up by 1 every 5 floors.
  - How it works: floor 7 → 7 − 1 = 6 → 6 ÷ 5 = 1.2 → round down to 1 → 1 + 1 = level 2. Floors 1–5 are level 1, floors 6–10 level 2, floors 11–15 level 3.
- Each floor's spec says what "harder" means at each level (e.g. harder questions, faster collapse, more monsters). The owner decides.
- Past the last level in its spec, a floor stays at its hardest. If playtests show runs that never end, the owner adds harder levels.
- Floors can't be skipped, so a sudden jump in difficulty ends runs. Ramp slowly; watch "hearts lost per floor" in playtests.

### Visual tiers (floors get more epic as you climb)
| Tier | Floors *(tunable)* | Look |
|---|---|---|
| 1 | 1–10 | Ordinary rooms in one building (e.g. office, gym, library) |
| 2 | 11–20 | Bigger, stranger, more dramatic rooms |
| 3 | 21+ | The doors open onto other worlds |

- Why these ranges: an average run lasts about 10 floors (hearts maths above), so tier 2 starts around where an average run ends. Only strong teams reach tier 3.
- A floor's mechanics stay the same in every tier; only its room (look and layout) changes. The same Collapse Escape can be an office block in tier 1 and a crumbling sky temple in tier 3.
- Some floors may only exist in higher tiers.
- Tier 1 is what most players see: build it first and best. Higher tiers are the reward for climbing, and the best trailer shots.

### Score and leaderboards
- Score = floors cleared.
- Two boards: **Solo** and **Multiplayer** (teams of 2–4 together).
- A run's board is set by how many players started it *(default — confirm)*: a duo that drops to one player stays on the multiplayer board.
- Tie-break: lower total time *(default — confirm when the leaderboard is designed)*.
- Full leaderboard design comes later. Technical side: section 8.

### Unlocks (cosmetic only)
- Reaching floor milestones unlocks cosmetics: character colours, outfits, extra characters. Which milestone unlocks what is the owner's call.
- Unlocks never change hearts, difficulty or abilities, so the leaderboards stay fair.

### Leaving
- A player quits mid-run: the run continues for the rest; hearts unchanged.
- The host quits: the run ends and the score is saved (MVP). Host migration is a later improvement.

### Floor selection (the "director")
- Random from the catalog, seeded per run.
- Never the same floor or genre twice in a row. The one exception: a repeat is allowed when no other floor is available, which is always the case while only Trivia exists. The rule applies in full as soon as there is an alternative.
- A floor only appears from its `minFloor` onward.
- Uses the floor's room for the current visual tier. If the floor has no room for this tier, use its highest tier below.
- Later: special floors every N floors, a daily seed shared by everyone.

---

## 3. Floors

**Launch target: 12–15 floors.** An average run is about 10 floors, so each floor shows up less than once per average run: 10 ÷ 12 ≈ 0.8 times, 10 ÷ 15 ≈ 0.7 times. The 6 starter floors below come first; the owner designs the rest.

Build order (section 9): **Trivia → Collapse Escape → Monster Arena** first. Trivia is the simplest test of the Floor contract and the vertical slice: it is seen through to production quality before the next floor's design starts. Collapse Escape sets the movement sizes the art needs. Monster Arena adds shooting and monster AI. Spelling Bee, Parkour Run and Key Hunt come after.

The owner writes each floor's spec before it is built, using `docs/floors/_TEMPLATE.md`. A spec covers: goal, clear rule, what costs hearts and how many, respawn or reset, anti-stall rule, how it gets harder per level, 1-player vs 4-player behaviour, controls, camera view (if the floor switches or limits it), size (in plain words), rooms per visual tier, assets needed.

Rules marked TBD are placeholders until the owner's spec exists.

| # | Floor | Genre | Clear rule | Costs hearts | Main tech |
|---|---|---|---|---|---|
| 1 | Trivia | Q&A | **The team goes through all the questions for its level, answering each by majority vote — owner's rule** | **Wrong team answer, or nobody answers: 1 heart — owner's rule** | UI, question bank |
| 2 | Collapse Escape | Panic escape | TBD (e.g. every player gets out) | TBD (e.g. hit by debris, still inside at collapse) | Scripted collapse, timer, checkpoints |
| 3 | Monster Arena | Shooting | TBD (e.g. all monsters dead) | TBD (e.g. hit by a monster) | Aiming, weapons, hit checks by the host, monster AI (NavMesh), animation, effects |
| 4 | Spelling Bee | Listening + typing | **Every player passes at least twice (2 correct words each) — owner's rule** | TBD (e.g. misspelling) | Word audio clips, text input |
| 5 | Parkour Run | Movement | TBD (e.g. every player reaches the exit) | TBD (e.g. falling) | Movement tuning, checkpoints, fall zones |
| 6 | Key Hunt | Stealth + puzzle | TBD (e.g. exit unlocked, everyone out) | TBD (e.g. caught by the monster) | Monster AI (reused from Monster Arena), keys, doors |

- Question banks and word lists are data files (CSV/JSON) in English, with difficulty tags. No repeats within a run.
- Spelling audio is pre-generated (one clip per word), not live text-to-speech.
- Both camera views: aiming (Monster Arena) and judging jumps (Parkour Run) play differently in first and third person, so their specs and playtests should cover both.

---

## 4. The Floor contract

How a floor plugs in. This keeps floors independent, so an agent can build one floor without touching the others.

Every floor has four parts:
1. **FloorDefinition** (ScriptableObject — a data asset edited in the Inspector), the fields every floor shares: `id` (stable string, e.g. `collapse_escape`), `displayName`, `goalText` (one line), `genre`, `minPlayers`, `maxPlayers`, `minFloor` (optional: first floor it can appear on), `selectionWeight`, `schemaVersion`, `rooms` (one room prefab per visual tier it supports), `settings` (link to the floor's own settings asset).
2. **Floor settings asset** — one type per floor, holding the numbers from its spec, including a row per difficulty level. Example, Spelling Bee: `passesPerPlayer = 2`, plus per-level values (word difficulty, time per word, heart costs) taken from the owner's spec.
3. **Room prefabs** — one per visual tier: geometry plus marker points (spawns, exit, checkpoints, key spots, monster spawns, objective and hazard anchors). Every room of a floor has the markers its controller needs, so the same code runs in every tier.
4. **Floor controller** (runs on the host). Lifecycle: `Setup(seed, players, room, level)` → `Intro` → `Play` → `Cleared` → `Cleanup`. During `Play` it reports each mistake with `LoseHearts(player, amount, reason)` and calls `Cleared()` when done. It also reports floor stats: time taken, hearts lost per player.

Rules:
- Floors never edit hearts or score directly. They call `LoseHearts`; the run manager applies it at once. (Heart rewards later get a matching `GainHearts`.)
- The run can end mid-floor (hearts hit 0). Floors must stop cleanly at any moment.
- Floors use only the random generator they are given.
- Floors work for 1–4 players or declare their limits.
- Floors work in first-person and third-person view unless their spec says otherwise.
- Floors handle a player leaving mid-floor.
- Floor text comes from the string tables.
- Shared helpers (timers, interaction, kill zones, checkpoints, respawn) live in the Floor SDK and never depend on a specific floor.

---

## 5. Tech stack

| Area | Choice | Why |
|---|---|---|
| Engine | Unity 6 LTS (newest LTS; 6.3 LTS at the time of writing) | Code is plain C# text that AI agents edit well; fast multiplayer testing; free below $200k yearly revenue + funding |
| Rendering | URP | Runs well on mid-range PCs and laptops; suits a stylized look |
| Networking | FishNet | Free and royalty-free under its own licence (not MIT; it allows games you sell); the same code runs as host or dedicated server; client-side prediction built in (needed for PvP). Raycast lag compensation needs paid FishNet Pro — decide before PvP |
| Transport | Tugboat (LAN, dev) → Steam via FishySteamworks (online) | Steam's relay and friend invites cost nothing extra on Steam |
| Steam features | Steamworks.NET | Login, lobbies, leaderboards, Cloud saves, achievements |
| Platform | Windows PC (desktops and laptops), on Steam | Keyboard and mouse only for now. Steam doesn't require controller support, and it could be added later |
| Camera | First-person and third-person with Cinemachine. Each player chooses, starting in third person. The mouse scroll wheel zooms smoothly and scrolling all the way in becomes first person; other custom controls can change the view too; a floor may switch view (e.g. a trivia screen) | Players play the way they prefer; third person shows their character and makes parkour and fights easier |
| Character controller | Written for this project, using Cinemachine and FishNet. Unity's free *First Person + Third Person \| Character Controllers* package supplies a stand-in character and animations | Built for smooth zoom from third to first person and for multiplayer from the start |
| Input | Unity Input System | One set of actions for keyboard and mouse; supports custom controls, such as for changing camera view, and leaves room for a controller later |
| Text | Unity Localization package (string tables) | English only at launch; more languages later without code changes |
| Voice chat | Later, after launch | Pick the tool then: Steam's voice functions or a voice service |
| Greyboxing | ProBuilder | Build test levels inside Unity |
| Monster AI | AI Navigation package (NavMesh) | Pathfinding |
| Tests | Unity Test Framework (EditMode, PlayMode); Multiplayer Play Mode for 2–4 players in the editor | |
| Agent tooling | Unity CLI (free) | Lets AI agents work with the open Unity Editor: compile, run tests, run builds. The owner doesn't have to copy errors back and forth |
| Version control | Git + Git LFS on GitHub (public repo for now) | Watch LFS storage limits. The LFS budget ran out on 6 Nov 2026 (section 13, question 9) |

### Desktops and laptops
- **Controls:** keyboard and mouse. A laptop's trackpad must also work.
- **Screen:** layouts work from 1280×720 up, on 16:9 and ultrawide screens. Text stays readable on a small laptop.
- **Speed:** at least 30 fps at 1280×720 on default settings on a mid-range laptop. Aim higher.

Not chosen:
- **Unreal Engine 5** — better graphics and strong built-in netcode, but its beginner scripting (Blueprints) is saved as binary files AI agents can't edit, C++ is slow to iterate, and the editor is heavy.
- **Netcode for GameObjects** — Unity's official, free option with the most tutorials. FishNet was picked for its built-in client-side prediction, which PvP will need.
- **Photon Fusion** — capable, but cost grows with concurrent users and ties us to one vendor.

---

## 6. Code architecture (inside Unity)

### Layers
Each layer is its own assembly (asmdef), so wrong dependencies fail to compile.

```
Core           pure rules, depends on nothing
  ▲
FloorSDK       floor contract + shared floor helpers
  ▲
Floors/<Name>  one per floor, never reference each other

Game           elevator, lobby, player, HUD, run manager   (uses Core, FloorSDK)
Services       backend clients behind interfaces            (uses Core)
Editor         validators, import tools, menus
```
- **Core**: no `UnityEngine`, no FishNet (asmdef `noEngineReferences: true`). Run state, hearts, scoring, floor sequence, difficulty levels, visual tiers, unlock milestones, seeded RNG, rule data. Fully unit-tested.
- **Services**: each has a fake version so the game runs offline.
- Each module is an asmdef named `OneMoreFloor.<Layer>` with `autoReferenced: false`, so every dependency must be listed in its asmdef. `Core` also blocks engine references and all precompiled DLLs.
- The `Editor` module's namespace is `OneMoreFloor.EditorTools`, because a namespace called `Editor` would clash with Unity's `Editor` class.
- Each floor gets its own asmdef when it is built.

### Who owns state
- The host owns run state: phase, floor number, hearts, seed, players, config version. Clients get read-only copies (SyncVars).
- Clients send requests ("I reached the exit", "my answer is B", "I fired here"). The host checks and decides, including every heart loss and every hit on a monster.
- Run phases: `Lobby → Elevator → FloorIntro → FloorPlay → FloorCleared → Elevator …`. `GameOver` can happen at any moment hearts hit 0, then `Results`.

### Solo = host with one player
Solo starts a local host session (no internet) on the same code path as multiplayer. Never write solo-only gameplay code. Turning a single-player game into multiplayer later usually means rewriting it.

### Movement
Now: each client moves its own character; the host decides outcomes. Fine for co-op. PvP needs host-authoritative movement with FishNet's prediction, so keep movement in one component behind an interface.

### Tuning without code
- `GameRules` asset: hearts per player, elevator ride length, intro and countdown lengths, respawn delay.
- `MovementSettings` asset: run speed, jump height, gravity, air control — tuned by the owner in the Inspector.
- `PlayerCameraSettings` asset: look sensitivity, zoom range and speed, camera position — tuned the same way.
- Per floor: `FloorDefinition` + its settings asset (section 4).
- `DirectorSettings`: difficulty curve, visual tier ranges. (Selection weights are per floor, in `FloorDefinition`. The no-repeat rule is fixed, in `FloorPicker`.)
- `Unlocks` asset: floor milestone → cosmetic.
- Later: export the same data as versioned JSON on a CDN, so balance changes ship without a new build. Every run records the config version it used.

### Player save
- Holds unlocks, best floors and settings. Synced between devices with Steam Cloud (e.g. desktop ↔ laptop).
- Once the backend exists (P2), the server's records are the source of truth for best floors.

---

## 7. Assets and art (current priority)

### The key idea
A 3D model is a stage set: shapes and paint, no behaviour. A door from Blender can't open, block anyone or check for a key until Unity code is attached. So:
- Blender (or any AI tool) makes **pieces**: separate, named objects, plus empty **marker** points that say *where* things happen.
- Unity code decides *what* happens.
- Never deliver a whole floor as one welded mesh. Anything that moves or reacts is its own object — including every piece of a building that is meant to collapse.

### Order of work (art track; how it fits with code: section 9)
For Trivia, the art loop in section 9 replaces this order. It still applies to later floors unless the owner says otherwise.

1. **Check the characters** against the checklist below. Fix what's needed before other art depends on them.
2. **Three style explorations**, built around the owner's characters. For each style: concept images of the lobby, one tier-1 room and one tier-3 world, with the characters in the scene. Use the owner's setting if `docs/STORY.md` exists; otherwise a neutral building. The owner picks one style. This proves the style fits the characters and stretches from an ordinary office to an epic world.
3. **Style guide** (`docs/STYLE_GUIDE.md`, one page) for the chosen style: palette, shapes, lighting mood, UI look, kit grid size, and how the look changes per tier.
4. **2D concept images** in that style: lobby, elevator, each starter floor. Tier 1 first. Check each at small laptop size (1280×720): small details and thin text disappear.
5. **Greybox** each floor in Unity with plain boxes. Play it. Fix gap widths, room sizes and paths until it's fun — they depend on how far the character runs and jumps.
6. **Modular kits** that match the greybox: walls, floor tiles, stairs, door frames, railings, props. Tier 1 first.
7. **Swap**: replace grey boxes with art; keep markers and colliders.
8. **Polish**: lighting, effects, sound.
9. **Tier 2–3 rooms** once the tier-1 game works.

### Which tool for what
| Job | Tool |
|---|---|
| Mood and style exploration | 2D image models |
| Single props and creatures | AI 3D generators (e.g. Meshy, Tripo, Hunyuan3D), then clean up in Blender |
| Modular kits, blockouts, batch fixes, export | An agent writing Blender Python scripts (Codex with GPT-6 Astra, or Claude Code). Scripts beat clicking through Blender's screen: re-run with new sizes when the greybox changes |
| Layout, markers, prefabs, game logic | Unity |
| Character rigs | Unity Humanoid rig. Auto-riggers handle clean human shapes; unusual bodies need manual rigging |

### Characters
Decision (owner, 10 Dec 2026): the previous character work is cancelled and removed: Claude Code's draft 1 and Codex's replacements, with their generators, preview pages, renders and exports, on both machines, and the private "OneMoreFloor Cast" page on Claude.ai. None of it had reached Unity. Don't regenerate it. The images in `art-source/concept/floors/trivia/` stay, but they are no longer character reference.

New brief (owner, 10 Dec 2026), for Claude Code, in his words: "Build 5 distinct stylized mid-poly male base mannequins (lean, athletic, stocky, tall, compact) with believable proportions, varied silhouettes, matching Humanoid joint pivots, and swappable skin tones. Detect this Unity project's render pipeline first, use any available 3D tools or MCPs (like headless Blender) instead of building meshes in C#, and export clean FBXs. Add modular gear that fits all 5 bases without clipping via shared anchors and weights or blendshapes—3 hats (with hair hiding), 3 scarves, 3 shirts, 3 pants, and 2 pets—plus a quick Unity switcher to test combinations and catch joint or clipping issues." He reviews the result on a platform where he picks one of the 5 designs and the items.

The owner's choices (10 Dec 2026), on Claude Code's plan, which he approved:
- **Style:** stylised realism: believable anatomy, simplified smooth forms, slightly bigger heads and hands so they read at a distance. He may change the style if it doesn't work out.
- **Faces:** simple stylised faces: eyes, brows, nose, closed mouth, a calm friendly look.
- **Hair and feet:** each base has its own hairstyle with a swappable hair colour; all five wear the same plain sneakers.
- **Items:** hats: knit beanie, baseball cap, bucket hat. Scarves: chunky knit wrap, long striped scarf with fringed ends, bandana knotted at the throat. Shirts: T-shirt, knit sweater, short-sleeve button-up. Pants: straight jeans, cargo pants, knee shorts. Pets: a cat that rides on the shoulder, and a small hovering robot beside the head.
- **Review:** the Unity switcher on the home PC, plus a private web page.

The plan (technical choices by Claude Code):
- All five bodies are one shared template, reshaped. They share the vertex layout, skin weights and the Humanoid skeleton's bone names, with joints at each body's own joint centres.
- Shirts, pants, scarves, hats and the sneakers are built from the body's own surface. Each item holds one shape per body as blendshapes and copies the body's weights. Body parts under clothing are hidden.
- Each hairstyle has a trimmed version for each hat. The pets sit on anchor points.
- One shared skin material, recoloured per character.
- In Unity: import rules that set up the Humanoid avatars by bone name; a character builder; the switcher (a developer tool, like the Floor Tester); and a fit checker that tries every body with every item in sampled animation poses. The fit checker also runs as tests.
- Order: one body fully working in Unity, then all five with faces and hair (screenshots to the owner), then the gear, the switcher and checker, and the review.
- Files: Blender scripts in `tools/blender/mannequins/`, models in `Assets/_OneMoreFloor/Art/Shared/Characters/`, code in `Assets/_OneMoreFloor/Game/Characters/`, the switcher in `Assets/_OneMoreFloor/Dev/`.

How it works now (Claude Code, 11 Dec 2026; awaiting the owner's review):
- **Rebuild:** `tools/homepc/blender.sh tools/blender/mannequins/build_mannequins.py --stage export` (about 8 minutes on the home PC) writes the 5 bodies, 12 gear FBXs (`Gear/SK_Gear_*`), the 2 pets (`Pets/SK_Pet_*`), their textures and `MannequinData.json`. Then in Unity: OneMoreFloor > Setup > Character Switcher Scene (it remakes `Assets/_OneMoreFloor/Data/MannequinCatalog.asset` from the JSON, then the scene). `--stage review` writes the web review page's files.
- **In the game:** `CharacterBuilder` builds a `CharacterLook` (body, skin tone, hair colour, one item per slot) under any object. Gear is re-bound to the body's bones by name, set to the body's blendshape, and the body faces it covers aren't drawn. Hats switch to that body's `Hair_<Hat>`. Trunks hide under pants. Pets ride an anchor bone (`ShoulderPet` on LeftShoulder, `HoverPet` on UpperChest) with a small idle motion (`PetMotion`). Materials are URP Lit, made at runtime from the catalog. Skin and hair colours are palettes in the catalog.
- **Switcher:** `Assets/_OneMoreFloor/Dev/Scenes/CharacterSwitcher.unity`. Arrows for every slot, random look (R), lineup of all five (L), turntable (T), idle/walk/run/jump/stress-pose/rest animations, Check fit (C) and Check every combination (every body × 27 shirt/pants/scarf combinations, hats and pets in turn).
- **Fit checker** (`FitChecker`): poses the character (9 range-of-motion poses plus idle, walk, run and jump frames). It measures each visible gear surface against the skin under it (each gear vertex knows its body-template vertex), the layer order (pants, shirt, scarf; not at the neck), stretch against the rest pose, and pets sinking into the body. Its thresholds are in the catalog.
- **Openings:** near an item's open edge (neckline, hem, cuff; 2 rings of vertices) layers may overlap, as a scarf passes under a collar, so the layer check skips those vertices. The tests fail on any clip or layer problem touching more than `maxContactVertices` (10) vertices.
- **Web review page:** after `--stage review`, run `python tools/blender/mannequins/review/pack.py Temp/mannequins/review Temp/mannequins/review-pack`. It packs each model into one binary glTF with its textures, stored as base64 text, because the private page host only serves text and image types. Then publish `Temp/mannequins/review-pack/`.

The new designs (owner, 17 Dec 2026). After reviewing the five in the switcher, he found the faces unattractive and too alike and the outlines jagged. He asked to keep the five ("Original" set, git tag `mannequins-original-5`) and add five new designs with better faces and physiques, faces taken from trusted references. His choices: idealised realistic faces, variety in physique, a different background each, new modern haircuts. The plan he approved:

| Design | Height | Background | Physique | Hair |
|---|---|---|---|---|
| Lean2 | 1.81 m | South Asian | slim runner | textured quiff, light stubble |
| Athletic2 | 1.82 m | East Asian | fitness model | two-block cut with soft fringe, clean-shaven |
| Stocky2 | 1.745 m | Latino | powerlifter | crew cut with fade, short boxed beard |
| Tall2 | 1.95 m | Northern European | basketball build | side-part undercut, stubble |
| Compact2 | 1.68 m | Black | boxer | short twists, taper fade |

- Unity: 4x MSAA on the PC quality level (`Assets/Settings/PC_RPAsset.asset`), which smooths the jagged outlines. The switcher will get a "Set: Original / New" row.
- Method (Claude Code): each design's MakeHuman sliders are fitted by least squares to measured references. Faces and heads use NIOSH (Zhuang et al. 2010) and ANSUR II (Gordon et al. 2014) by group, height and weight, pushed at most 0.5 SD toward a stronger jaw (Langlois & Roggman 1990; Rhodes 2006). The profile uses aesthetic norms: forehead-nose and nose-lip angles, Ricketts' E-line and Ellenbogen & Karlin's chin-neck angle. Eyelids use clinical norms; body circumferences use ANSUR II percentiles. Code: `mq/anthro.py` (references, measuring), `mq/designs.py` (designs, fit; saved to `fits.json`). Hair is cards (`mq/cards.py`), and muscle definition is a normal map placed from each body's landmarks (`mq/relief.py`). The mouth is closed, with lids resting on the iris.
- Order: Athletic2 first (checkpoint 1: renders and a measurement table, then the owner's OK), then the other four, then Unity, then the gear refit for all ten bodies.

Change of direction (owner, 18 Dec 2026). He found Athletic2's face much better, but decided that realistic characters would look out of place in a fun, possibly goofy game. The characters should be goofy and fictional and fully covered by an outfit (his reference: how a hazmat suit hides the body in Lethal Company). Then only the outside needs modelling. He asked what they should wear instead of hazmat suits. The realistic redesign is paused: Athletic2 is kept in the code, and the other four were not built.
- Claude Code's suggestions: a padded stunt suit with a full-face helmet, a puffer snowsuit with balaclava, goggles and bobble hat, a mascot costume with a big foam head, and a bomb-disposal suit. All original, none copied from another game.
- Style test (built 18 Dec 2026, waiting for his pick): the first three, on all five existing bodies in the five team colours. The bodies stay hidden underneath and give each outfit its size, skeleton and skin weights. The suit is a garment over a smoothed copy of the body. The headgear, gloves and footwear are shapes sized from the body's joints, with textures painted from 3D masks (base, metallic/smoothness and normal maps, as Unity's Lit shader takes them). Code: `mq/suits.py`, the `suits` stage of `build_humans.py`, and `render_in_set.py`, which renders them on the Trivia stage without saving the set's file. He chooses from a private review page ("Outfit style test"). Claude Code recommends the puffer snowsuit (best fit for the hat, scarf, shirt and pants gear; goofy but not uncanny); the choice is his.
- Round 2 (owner, 19 Dec 2026). His verdict on round 1: the idea is there, but the designs aren't good enough; they look "rather surgical". He asked for the three to be improved and for more suit designs. Modelling runs on the laptop while his PC is busy. Claude Code's diagnosis: pastel colours with white masks, caps and gloves read as hospital scrubs; real human proportions show through; surfaces are perfectly clean; faces are blank; poses are stiff; the backdrop is a grey studio. The plan he approved:
  - For every design: cartoon proportions set by the outfit (headgear about 1.4 times bigger, chunkier hands and boots, bulkier bodies; the bodies, skeleton and hitbox unchanged). A face that changes expression, as swappable textures. Folds, seams, scuffs and dirt; pockets, straps, patches, a number on the back. Bolder, deeper team colours with a dark neutral and one accent, white only in small touches. Renders in poses (idle with attitude, wave, cheer), warm light, and on the Trivia stage.
  - Order: first a checkpoint of two, the puffer reworked ("Snow day") and a cardboard robot, on the Athletic body. After his OK: the stunt suit and mascot reworked, then a deep-sea diver, a bomb-disposal suit, a tin knight and a beekeeper (alternates: a retro astronaut, a hockey goalie). Five-body lineups later, for his shortlist.
  - Snow day: an oversized quilted jacket with a zip flap, chest pocket and sleeve patch; a hood with a fur ruff and drawstrings; a navy knit mask with a Fair Isle band; big goggles whose lens shows the character's cartoon eyes (the lens is its own part, so its texture can swap expressions); knit mittens; puffy navy snow trousers bunched over chunky snow boots.
  - Cardboard robot: a box body painted in the team colour (worn to the kraft at the edges), with a control panel, bottle-cap buttons, duct tape, "this way up" arrows and the player's number painted on the back; a kraft box head with a marker-drawn face (its texture swaps expressions), folded-up flaps and a spring antenna; foil dryer-duct arms, legs and neck; oven mitts; yellow rain boots. The arm holes are centred on the shoulder joints and sized so the arms can swing about 40 degrees above or below level without hitting the box.
  - Four expressions each so far: bright, happy, surprised, determined. Round 2 uses deeper versions of the five team colours (`costumes.TEAM2`).
  - The other six (owner, 19 Dec 2026: "Yes proceed with all of them"), in `mq/outfits.py`:
    - Stunt rider: a big rounded helmet with stickers and a smoked visor showing a glowing LED face; armour plates; the number on the back plate and helmet; chunky gloves and buckled boots.
    - Mascot: a head 1.5 times bigger with eyes, brows and mouths that change; fur in the team colour; a dark team jersey with the number; dark four-finger gloves; big floppy feet.
    - Deep-sea diver (after the US Navy Mark V helmet): a copper and brass helmet with portholes, the eyes in the front port; a canvas suit in the team colour; a breastplate with wing nuts; a weight belt; an air hose; lead boots.
    - Bomb-disposal suit: comically bulky quilted padding in the team colour, dark armour plates, a giant helmet with a visor showing the face, a high padded collar, hazard stripes, a cartoon bomb badge.
    - Tin knight: an oversized bucket helm with an eye slit and a plume, dented plate armour over chainmail, mitten gauntlets, a team-colour tabard with a chevron and the number.
    - Beekeeper: a wide straw hat with a mesh veil (the face shows through), a baggy team-colour suit with pockets and zips, long leather gloves, wellies, a bee smoker on the belt.
    - One pipeline for all eight: each style gives its suit and its parts; plates sit at a set distance from the suit mesh; a glowing paint becomes an Emission map.
  - All eight were rendered on 19 Dec 2026 and are on the review page (an outfit picker, before/after for the three reworked ones, the Trivia stage per outfit). Render one outfit per Blender process: two full builds at once ran the laptop out of memory.
  - Code: `mq/costumes.py` (the parts, faces and poses), the `snowday` style in `mq/suits.py`, the `costumes` stage of `build_humans.py` (a turnaround, three poses, a hero shot, the expressions, four team colours, close-ups, and `suit_<style>.blend` for `render_in_set.py`), a two-bone pose solver in `mq/pose.py` (feet stay planted, hands can reach a point), and a warm studio in `mq/blend.py` (`setup_stage`, `turn_shoot`; lighting from Blender's bundled CC0 HDRIs, preview renders only).

Checklist for the new characters:
- [ ] **Rig:** a human-like skeleton that Unity's Humanoid type can map (hips, spine, head, arms, legs). Best: all characters share one skeleton, so every animation works on every character.
- [ ] **Animations:** teammates and the third-person view show the character all the time, so it needs a full set — idle, walk, run, jump (take-off, in air, land), fall, climb, hit, knocked down, respawn, interact, aim and shoot, celebrate. Start with the animations from Unity's free character package (build step 2d); add a Humanoid pack with shooting animations for Monster Arena. Any Humanoid animation plays on any Humanoid rig.
- [ ] **Materials:** Blender's node materials don't carry over to Unity. Bake them into texture images (colour, normal, roughness/metal), then rebuild them as URP materials.
- [ ] **Colour areas:** a mask texture marks which parts take the player's colour, so team colours and colour unlocks need no new art.
- [ ] **Same hitbox for everyone:** one capsule size for all characters, whatever they look like. Fair in co-op, required for PvP.
- [ ] **Easy to tell apart:** distinct shapes plus a player colour, so 4 teammates are clear at a distance and on a small laptop screen.
- [ ] **Unlockables fit:** extra characters and outfits use the same skeleton and hitbox.
- [ ] **Loose parts** (capes, long hair, tails): need extra bones with physics, or they look stiff and poke through walls.
- [ ] **First-person arms:** in first person a player sees only their own arms, taken from their character so its colour and outfit still show.
- [ ] **Budget:** ≤ 20k triangles at full detail, 3 LODs (4 players + monsters on screen, on a mid-range laptop).
- [ ] **Export:** about 1.8 m tall, transforms applied, faces +Z in Unity.
- [ ] **AI log:** if any AI tool helped make them, record it in `art-source/ASSET_LOG.csv` (for Steam's disclosure form).

### Rules for every asset
- Sizes: doors, corridors, stairs, ceilings and the elevator get their sizes from `docs/sizes.json` (metres). These spaces are bigger than real ones, because in third-person view the camera sits a few metres behind the player and needs room. The numbers are starting guesses until build step 5.
- Each floor has its own overall size, from a small trivia room to a long race track or a whole world. Its spec describes the size in plain words (how long a clean run takes, how many players must fit). Claude Code turns that into metres, and the owner tunes it by playing. In a world-sized floor, only the area players can reach gets built; scenery beyond it makes the world look endless.
- Scale: 1 Blender unit = 1 m = 1 Unity unit. Player ≈ 1.8 m tall.
- Kit pieces snap to one grid (size set in the style guide).
- Origin: bottom centre for props; one fixed corner for kit pieces.
- Apply transforms before export (rotation 0, scale 1). In Unity, models stand upright and face +Z.
- One shared export preset or script for everything. FBX by default.
- Names:
  - `SM_` static mesh, `SK_` rigged mesh, `M_` material, `T_` texture, `A_` animation.
  - `COL_` simple collision mesh → the import script turns it into an invisible collider.
  - `MK_` empty marker → the import script turns it into the matching anchor: `MK_Spawn_01`, `MK_Exit`, `MK_Checkpoint_02`, `MK_Key_A`, `MK_MonsterSpawn_01`, `MK_Objective_01`, `MK_Hazard_01`, `MK_Host`, `MK_Light_Spot_01`.
- Budgets *(defaults; profile on a mid-range laptop and adjust)*: character ≤ 20k triangles at full detail, 3 LODs; a floor ≤ ~500k visible triangles; textures 1K–2K.
- Share materials and combine static pieces where possible: fewer separate objects = faster, especially on laptops.
- Get one asset fully working in Unity (scale, names, colliders, markers) before making many.
- New files in `Assets/` need their Unity `.meta` files (the ID Unity uses to find each file) committed with them. Before committing new assets, click into Unity once so it creates them.
- Source files (`.blend`, concept art) live in `art-source/`, outside `Assets/`, in Git LFS.

### AI asset hygiene
- Check each tool's licence for commercial use. Some free tiers are non-commercial; Hunyuan3D's licence excludes the EU, UK and South Korea.
- Log every AI-made asset in `art-source/ASSET_LOG.csv`: file, tool, prompt or source, licence, date.
- Steam requires disclosing AI-generated content that players see or hear; AI coding tools don't need disclosure. The log makes the store form easy.
- Usual fixes for AI meshes: wrong scale, off-centre origin, too many triangles, lighting baked into textures, fused parts that need to move, messy UVs.

---

## 8. Online architecture (built to scale, delivered in phases)

### Why this game scales easily
Each run is a sealed bubble of 1–4 players, and bubbles never interact. More players = more bubbles side by side (horizontal scaling). Only accounts, matchmaking and the leaderboards are shared, and those are small stateless web services that scale by running more copies.

### Target pieces
1. **Game client** — Unity.
2. **Run host** — co-op: one player's PC (listen server) through Steam's relay. PvP and "verified" runs: a headless Unity server built from the same project.
3. **Backend services** — Go, stateless, behind a load balancer:
   - **Auth**: checks the Steam login ticket, issues our own token (JWT).
   - **Runs** (write side): issues a run ticket (run ID, seed, config version, signature); receives results; checks them; saves; updates the player's best floors (which drive unlocks); announces "run finished".
   - **Leaderboards** (read side): solo and multiplayer rankings in Redis; serves top lists and "my rank".
   - **Matchmaking / parties** (later): queues by region, mode and team size; books dedicated servers for PvP.
   - **Config**: versioned balance files on a CDN.
4. **Data**
   - **PostgreSQL** — source of truth: players, runs, per-floor results, unlocks.
   - **Redis (or Valkey)** — leaderboards (sorted sets), cache, rate limits. Always rebuildable from Postgres.
   - **Object storage + CDN** — config files; later replays and content packs. Cloudflare R2 fits (no download fees; the owner already uses Cloudflare).
5. **Event stream** — NATS JetStream first (simple to run); Kafka or Redpanda only when volume demands it. Events: `RunStarted`, `FloorCleared` (time, hearts lost per player), `RunFinished` (floor reached). Listeners: leaderboards, unlocks, cheat checks, analytics, achievements.

### Patterns, in plain words
- **Clean Architecture** — game rules don't know about Unity, networks or databases. Rules sit in the middle; tools plug in around them and can be swapped without touching the rules.
- **CQRS** — saving a score and reading a leaderboard are separate paths. Saving is careful (check, store, announce). Reading uses a fast copy in Redis. Reads far outnumber writes, so each side scales on its own.
- **Event streaming** — the run service announces "run finished" once; each interested service reacts. A new feature = a new listener; nothing else changes.
- **Outbox** — the run record and its announcement are saved in one database transaction; a relay sends the announcement after. No lost or phantom events.
- **Idempotency** — the run ID is the key, so sending the same result twice changes nothing.

### Saving: fast vs. safe
- During a run: state lives in the host's memory. No database writes mid-run.
- At each elevator ride: a tiny checkpoint (floor, hearts, seed, players) so a dropped player can rejoin.
- End of run: one database transaction (always consistent).
- Leaderboards: updated from events within seconds (briefly behind is fine). If Redis is lost, rebuild from Postgres.

### Leaderboard integrity
Solo and co-op runs execute on players' PCs, so results can be faked. Defences, cheapest first:
1. Server-issued run ticket: seed + signature.
2. Per-floor log with timings and heart losses; the server checks it is possible (floor order matches the seed, no impossible times).
3. Outlier detection on scores and times.
4. Review top entries (replays, later).
5. "Verified" boards only for runs on our dedicated servers (PvP, tournaments).

Start with 1–3. Running every run on our own servers stops most cheating but costs money for every session. Ban confirmed cheaters by Steam ID; in a paid game, a new account means buying a new copy.

### Rough scale math
Assumptions, not targets: 1,000,000 players online, average team of 2.
- Live runs: 1,000,000 ÷ 2 = 500,000.
- Average run 15 min = 900 s → runs finishing per second: 500,000 ÷ 900 ≈ 556 → about 556 small database transactions per second. Fine with batching and monthly table partitions.
- One floor event per run per minute: 500,000 ÷ 60 ≈ 8,300 events per second. Fine for NATS or Kafka.
- Conclusion: the database isn't the hard part; game servers are. Co-op on players' PCs costs us almost nothing; dedicated servers cost money for every live match. Hence co-op = player-hosted, PvP = dedicated.

### Dedicated server hosting (decide at PvP)
Edgegap, Gameye, Multiplay (run by Rocket Science Group since Unity ended its own service on 31 Mar 2026), or self-managed Agones on Kubernetes.

### Phases
The step-by-step order, with who does what, is in section 9.

| Phase | Scope | Online pieces |
|---|---|---|
| P0 Pre-production (now) | Project setup, core rules, your character in Unity, movement, game loop, Trivia's logic | None |
| Vertical slice | Trivia, the lobby and the elevator at final quality | None |
| P1 Solo slice | Collapse Escape and Monster Arena at final quality; difficulty levels, menus, local best floor | None (local host) |
| P2 Online basics | Steam login, solo leaderboard, run tickets + checks, Steam Cloud saves | Steam leaderboards, or one Go service + Postgres + Redis |
| P3 Co-op 2–4 | Steam lobbies and invites, shared hearts, team clear rules, disconnects, multiplayer leaderboard | + Steam relay |
| Launch (MVP) | 12–15 floors, tier 2–3 rooms for some floors, cosmetic unlocks | — |
| P4 After launch | In-game voice chat, analytics (which floors drain the most hearts), remote balance, seasons, daily seed | + event stream, CDN config, voice tool |
| P5 PvP | Dedicated servers, host-authoritative movement + prediction, lag compensation, anti-cheat, matchmaking, skill rating | + server hosting, matchmaker |

The other floors (Spelling Bee, Parkour Run, Key Hunt, then new ones up to 12–15 in total) and tier 2–3 rooms are built alongside P2–P3.

Don't build before P4–P5: Kafka, Kubernetes, microservices, matchmaking.

### Key trade-offs
| Decision | Gain | Cost |
|---|---|---|
| Solo built on host mode | No rewrite for multiplayer | A bit more complex from day one |
| Co-op player-hosted + Steam relay | Near-zero server cost | Host can cheat; host leaving ends the run |
| PvP on dedicated servers | Fair, harder to cheat | Money and ops work |
| FishNet | Free; prediction built in | Smaller community than Unity's official netcode; raycast lag compensation is paid |
| Postgres + Redis | Safe records, fast rankings | Two systems to run |
| NATS before Kafka | Simple start | A migration if volume grows |
| Floors as data + modules | Designers tune safely; agents build floors in isolation | Framework work up front |
| One room per visual tier, same mechanics | Floors get more epic without new code | More art per floor |
| Keyboard and mouse only for now | Less work: no controller menus or Steam Deck testing | Fewer potential players and no "Deck Verified" badge; adding a controller later means extra menu work |
| Cosmetic-only unlocks | Fair leaderboards | Fewer power rewards to chase |
| Unity over Unreal | AI-editable code, fast iteration | Lower graphics ceiling (not needed) |
| Player chooses first or third person | Players play the way they prefer | Two cameras to build; every floor tested in both; fairness to watch on shared leaderboards |

---

## 9. Build order

Three tracks run side by side:
- **You (owner):** floor rules, story, style choice, playtesting, decisions.
- **Claude Code:** all code.
- **Codex + GPT-6 Astra:** art — Blender scripts for building pieces and exports, AI 3D tools for props and monsters.

Folder ownership: Codex works only in `art-source/`, `tools/blender/` and `Assets/_OneMoreFloor/Art/`; Claude Code owns everything else; `HANDOFF.md` is shared. Current exceptions: Claude Code builds the Trivia art in those folders until the owner hands it back to Codex (owner, 26 Nov 2026), and the new characters (owner, 10 Dec 2026; the earlier character exception was cancelled that day). Only one agent runs at a time: each session starts by reading `HANDOFF.md` and ends with a new entry there and a commit.

Each phase ends at its **gate**. Each P0 step ends with a **Done when** check. Don't move on until it passes.

First three floors, in this order: **Trivia → Collapse Escape → Monster Arena** (shooting). Spelling Bee, Parkour Run and Key Hunt come after P1.

### Before step 1 — owner setup (done 4 Nov 2026)
- Install Unity Hub, sign in, and install Unity 6.3 LTS (newest patch). Install Git, Git LFS and Blender.
- Create an empty GitHub repo (no README, no .gitignore). It is public for now (section 13, question 7).
- In Unity Hub: New project → Universal 3D (URP) template → Create new local project, name OneMoreFloor → tick Use Unity CLI.
- Put `AGENTS.md` and `CLAUDE.md` in the project folder, and `PROJECT_CONTEXT.md` in its `docs` folder. Open a terminal there and start Claude Code.
- Install the Unity CLI: `winget install Unity.CLI`, then `unity auth login`. Ticking Use Unity CLI only adds the project's package, not the command itself (done 5 Nov 2026).

### P0 — Foundations (now)

**Trivia's art loop (owner's decision, 5 Nov 2026).** Codex builds Trivia's real 3D assets in Blender from the concept images → Claude Code imports them → the owner playtests → Codex reworks what he dislikes → repeat until he is satisfied with the whole floor. For Trivia this replaces the style tests (2b), the grey kit (2e) and the style guide (step 6). The room, lift, big screen and podiums come first; the host and audience come last, because animated people are the hardest part. Large model and texture files stay out of Git until the owner approves a version, because Git LFS keeps every committed version. Codex's brief is `docs/floors/trivia_art_brief.md`.

**Step 1 — Project setup** (Claude Code) — done 5 Nov 2026
- Git: Unity `.gitignore`, Git LFS rules for art and audio files, connected to the GitHub repo.
- Packages: Input System, Cinemachine, ProBuilder, AI Navigation, Localization, Test Framework, Multiplayer Play Mode, FishNet.
- The folder layout (section 10) and the asmdef layers (section 6).
- The Unity CLI connection, plus one EditMode test it can run.
- **Done when:** Unity opens with no errors in the Console, the test passes from the command line, and the first commit is on GitHub.

**Step 2 — Five jobs at once.** 2a and 2b don't need step 1; start them any time. The rest start once step 1 is done.
- **2a. You — floor spec.** Write `docs/floors/trivia.md` from `docs/floors/_TEMPLATE.md`. Collapse Escape's spec comes after Trivia is complete. Monster Arena's spec can wait until P1.
  - **Done when:** Claude Code can build the floor without asking you a design question.
- **2b. You — 3 style tests** (not needed for Trivia: see the art loop). In an image tool, make 3 sets of concept images, one set per style: the lobby, an ordinary office floor (tier 1) and an epic world (tier 3), with your character in each.
  - **Done when:** the 3 sets sit side by side, ready to compare.
- **2c. Claude Code — core rules** (done 5 Nov 2026) in plain C# with unit tests: hearts pool, run phases, seeded floor picker (no repeats), difficulty levels, visual tiers, and the data assets that hold their numbers.
  - **Done when:** all EditMode tests pass from the command line.
- **2d. A real character in Unity.** Playtests never use a plain capsule. The package's character stands in until yours is ready.
  - **You:** add Unity's free *First Person + Third Person | Character Controllers* package to your account and download it (needed before step 3).
  - **Codex:** a shared Blender export script that applies the asset rules (section 7); run it on one of your characters.
  - **Claude Code:** import the package's `Runtime` folder, then import your character as Humanoid and play the package's animations on it. The package stays out of Git, because its licence isn't confirmed for a public repo. After a fresh clone, re-import it: `unity assets import "<file>" --include "Assets/Starter Assets/Runtime/**"`. Don't import the whole package: it includes a `Packages/manifest.json`.
  - **Done when:** your character idles, runs and jumps in Unity at the right size (~1.8 m), with nothing stretched or broken.
- **2e. Codex — generator scripts** (not needed for Trivia: see the art loop). Blender scripts in `tools/blender/` that build the elevator and a basic room kit (wall pieces, floor tiles, door frames, stairs) from the numbers in `docs/sizes.json`, following the asset rules (doors as separate objects, `MK_` markers, `COL_` shapes). For now they make plain grey versions; Claude Code may use them in steps 4–5 instead of its own boxes.
  - **Done when:** changing a number in `docs/sizes.json` and re-running the script gives a new elevator that imports into Unity at the right scale, with its doors as separate objects.

**Step 3 — Movement and camera** (Claude Code) — built 5 Nov 2026, waiting for the owner to try it
- First-person and third-person controller and cameras, written for this project using Cinemachine and FishNet: each player moves their own character, and everyone sees everyone. The package's character stands in until yours arrives.
- Players start in third person. The mouse scroll wheel zooms smoothly, scrolling all the way in becomes first person (arms only, once your character arrives), and the `V` key switches views (section 2).
- The camera doesn't clip through walls in either view.
- Movement numbers (run speed, jump height, gravity) live in the `MovementSettings` asset, which you tune in the Inspector.
- **Done when:** in both views, you can run, jump, look around and change view with a keyboard and mouse, and 2 players in the editor see each other move smoothly.

**Step 4 — Game loop** (Claude Code)
- Lobby → ready up → elevator ride (doors close, next floor loads) → title card → play → floor cleared → back in the elevator, floor count +1.
- Hearts on screen; game over at 0 hearts, even mid-floor; results screen; back to the lobby.
- A placeholder test floor: one button clears it, one button costs a heart.
- Runs as a local host. From here on, every test also runs with 2 players in the editor.
- All text from the string tables.
- **Done when:** lobby → 3 test floors → game over → results → lobby works, solo and with 2 players.

**Step 5 — Trivia's logic** (Claude Code builds, you playtest) — 5a done 27 Nov 2026 (owner playtested: "It seems fine")
- **5a. Trivia:** the question screen, 4 podiums and team voting by keyboard or mouse, built on Codex's room, with plain boxes standing in for anything not ready yet, the clear rule and heart costs from your spec, and a sample question file (you supply the real questions).
- **5b. Collapse Escape (later, once Trivia is complete):** a plain-box building section — corridors, stairs, doors — with the collapse, falling debris, checkpoints and the exit as your spec describes.
- **5c. You:** playtest Trivia, tune movement in `MovementSettings`, and say what feels too big or too small. Claude Code iterates on the floor's size and puts the real shared sizes in `docs/sizes.json` as they settle. Trivia settles the door, ceiling and elevator sizes; corridors, stairs and the widest gap and highest ledge a player can jump stay guesses until Collapse Escape. Codex re-runs the generator scripts with them.
- **Done when:** Trivia can be cleared and can drain hearts to game over, solo and with 2 players, and you're happy with its size.

**Step 6 — Pick the style** (You; not needed for Trivia: see the art loop)
- Pick one of the 3 style tests and write `docs/STYLE_GUIDE.md` (one page): palette, shapes, lighting mood, UI look, kit grid size (from 5c), and how the look changes per tier.
- **Done when:** someone could make a matching asset from the page alone.

**Gate:** Trivia playable start to finish with your character, solo and with 2 players in the editor. Collapse Escape starts once Trivia is complete.

### Vertical slice — Trivia at final quality
7. **Claude Code:** import tools (`MK_` markers → anchors, `COL_` meshes → colliders) and a floor validator.
8. **Codex + Astra:** Trivia's room and props through the art loop, then the lobby and the elevator. For later floors: the tier-1 building kit from the generator scripts in 2e, given the chosen style.
9. **Everyone:** Trivia, lobby and elevator with final art, lighting and sound. Fix every pipeline problem here: scale, names, materials, colliders.

**Gate:** you are satisfied with everything about Trivia, including its final art and logic, and comfortable releasing it to production. Only then does the next floor's design start, and only then mass-produce art.

### P1 — Solo slice
10. **Collapse Escape**, then **Monster Arena** (shooting): your spec → greybox → playtest → art for each. Collapse Escape covers the scripted collapse, checkpoints and the remaining shared sizes. Monster Arena covers aiming, weapons, hit checks done by the host, monster AI (NavMesh), animations and effects.
11. **Claude Code:** difficulty levels in play, menus, settings (including camera view and its controls), local best floor.
12. **You:** register on Steamworks and put the Steam page up with final-looking screenshots and a short trailer, so wishlists start building.

**Gate:** Trivia, Collapse Escape and Monster Arena at final quality, fun solo.

### P2 — Online basics
13. Steam login, solo leaderboard, Steam Cloud saves. Start with Steam's built-in leaderboards; add the Go service with run checks (section 8) when cheating appears or Steam's version isn't enough.

### P3 — Co-op
14. Steam lobbies and invites (FishySteamworks), every floor with 2–4 players, team clear rules, disconnects, multiplayer leaderboard.

Alongside P2–P3: the other floors — Spelling Bee, Parkour Run, Key Hunt, then new ones up to 12–15 in total (same loop: spec → greybox → playtest → art) — and tier 2–3 rooms.

### Launch
15. Cosmetic unlocks, hearts and difficulty balance, achievements, closed playtests, a demo for Steam Next Fest, then release.

### After launch
16. P4: voice chat, analytics, remote balance, daily seed, seasons.
17. Epic Games Store, then consoles, if Steam sales justify it (recommended; owner decides).
18. P5: PvP.

---

## 10. Repo layout (target)

```
OneMoreFloor/
  AGENTS.md                 shared always-on rules for Claude Code and Codex
  CLAUDE.md                 imports AGENTS.md, plus Claude Code notes
  HANDOFF.md                notes between agents (both write to it)
  docs/
    PROJECT_CONTEXT.md      this file
    sizes.json              shared sizes in metres, read by Blender scripts and Unity (owner)
    STORY.md                story and setting, written by the owner
    STYLE_GUIDE.md
    FLOOR_AUTHORING.md      how to build a floor, step by step
    floors/_TEMPLATE.md     blank floor spec
    floors/<floor-id>.md    one-page spec per floor, written by the owner
  art-source/               .blend files, concept art, ASSET_LOG.csv (Git LFS)
    concept/style-tests/<style>/   one folder per style test
    concept/floors/<floor-id>/     concept images for one floor
  tools/blender/            Blender scripts: export, kit builders (Codex)
  tools/homepc/             home PC tools: sync, pull back, open Unity, run Blender (Claude Code)
  Assets/_OneMoreFloor/
    Core/ FloorSDK/ Floors/<Name>/ Game/ Services/ Dev/
    Game/Player/ Game/Networking/ Game/Scenes/ Game/Greybox/
    Art/Shared/             kits, characters, shared materials
    Data/                   GameRules, MovementSettings, DirectorSettings, Unlocks, FloorDefinitions, floor settings
    Localization/           string tables (English): edit Source/<Table>.en.json, then OneMoreFloor > Setup > Text and Localization
    Dev/                    developer-only tools (Floor Tester, remote control for tests); release builds leave it out
    Editor/                 validators, import tools
    Tests/                  EditMode, PlayMode
  Assets/FishNet/           vendored, read-only
  Assets/Starter Assets/    Unity's character package, read-only, local only (not in Git)
  Assets/Settings/PlayMode/ the two-player test setup for the editor
  Assets/DefaultPrefabObjects.asset   generated by FishNet
  Assets/TextMesh Pro/      TextMesh Pro's default font and settings (made by Unity)
  Assets/AddressableAssetsData/   Addressables settings, which Localization uses (made by Unity)
backend/                    later (may become its own repo): Go services, DB migrations, docker-compose
```

Empty folders hold a `.gitkeep` so Git keeps them; delete it when real files arrive. Codex creates its own folders (`art-source/`, `tools/blender/`, `Assets/_OneMoreFloor/Art/`) when it first needs them.

Concept images stay out of `Assets/`, where Unity would import every one. Name them `<floor-id>_tier<N>_<what-it-shows>_<NN>.png`, for example `trivia_tier1_quiz-room_01.png`, and keep only the ones worth referring back to, because Git LFS keeps every committed file for good.

---

## 11. Testing

- Run EditMode tests from the command line with Unity closed: `unity test . --mode EditMode`. Exit code 0 = passed, 8 = a test failed, 6 = the run never finished (e.g. compile errors; the reason is in `%LOCALAPPDATA%\Unity\Editor\Editor.log`).
- Agents can also check an open Unity through the CLI: `unity open .`, wait for `unity status` to say `ready`, then `unity command console status`, `console get --level error`, `package list`, `test run --mode editor`, `editor.playmode start` and `stop`, and `capture game_view --output-path <file>` for a screenshot. Close it with `unity command editor quit`. Don't use `editor save_all` while the open scene has never been saved: it opens a Save dialog that blocks Unity until someone closes it.
- Agents can test 2 players too: activate the scenario (`editor.playmode set_active_scenario --path Assets/Settings/PlayMode/TwoPlayers.asset`), then `unity command editor.playmode start_scenario`; stop with `editor.playmode stop_scenario`. Virtual players have no Unity command server (only the main Editor does), so agents drive Player 2 through the developer-only remote control: `tools/homepc/remote-player.sh 2 "<command>"`, with commands `place x y z yaw`, `call <Component> <Method> [args]` and `shot Temp/<name>.png` (`Assets/_OneMoreFloor/Dev/FloorTestRemote.cs`). Movement reaches the host a moment late: after placing a player, wait about a second before asking for something that checks where they stand.
- **Floor Tester** (developers only, the owner's request): **OneMoreFloor > Floor Tester** in Unity. Pick a floor and a difficulty level and press **Play floor**: the game starts straight in that floor, with no lobby, lift ride or floor picker. Options: replay exactly the same run (fixed seed), unlimited hearts, skip the title card. While playing, a panel on the host's screen (F1 hides it) restarts the floor (F5), changes the level (F6 / F7), clears the floor (F8) and costs a heart (F9). Each floor's FloorDefinition names its room scene, and its settings asset describes each level in the window. The tester lives in `Assets/_OneMoreFloor/Dev/`, an assembly that release builds leave out (a test checks this). Development builds take `-floorTest <id> -level <n> [-unlimitedHearts] [-seed <n>]` on the command line.
- Trivia's PlayMode tests (`TriviaFloorTests`) play the floor in its room as a local host, with short timers: it clears, and hearts drain to game over, at level 1 and at level 3; a wrong answer costs exactly 1 heart and plays the heart-lost sound once; stepping out frees the podium.
- Camera smoothness (`MovementSceneTests`): every frame, while running and turning the mouse by uneven amounts, the view must turn by exactly what the mouse asked (within 0.05 degrees), in both views; starting to run sideways must not swing the view; running straight, the camera's speed must stay even.
- The movement test arena and player are built by code: `unity run . -- -executeMethod OneMoreFloor.EditorTools.MovementTestBuilder.Build`, or the **OneMoreFloor** menu in Unity. Re-run it after changing `docs/sizes.json`.
- Room checks gate every art round before the owner playtests it: `Assets/_OneMoreFloor/Tests/EditMode/RoomChecks/`. They map everywhere a player can reach (on foot and by jumping) and check it against the room's `MK_PlayArea_nn` boxes; check that the player can't stand inside any visible mesh; check for a walking route from the lift to every podium and for no small floor edges; check that live screens are upright; check that no two visible surfaces are built into the same plane where they overlap (z-fighting, `SurfaceFights`); and check measured brightness against the owner's target. They are marked Explicit, so everyday runs skip them. Run them on request: `unity test . --mode EditMode --filter TriviaRoomChecks`, or in an open Editor `unity command test run --mode editor --filter RoomChecks --filter-type category --include-explicit true`. Report: `Temp/OneMoreFloor/TriviaRoomChecks.txt`.
- What agents can't judge, and the owner tests: how it feels, looks and plays.
- Owner playtests run on his home PC (RTX 3060), which he views from the laptop through Parsec. Art is also built there (Blender and Unity bakes). The laptop holds the project's master copy; the home PC holds a working copy at `C:\OneMoreFloor`.
  - `tools/homepc/sync.sh` sends the laptop's changes (`Assets`, `Packages`, `ProjectSettings`, `docs`, `tools`, `art-source`). It sends only changed files, deletes files the laptop no longer has, never touches the home PC's `Library` folder, and copies back `.meta` files Unity made there for assets the laptop also has.
  - `tools/homepc/pull.sh [--mirror] <paths>` copies back what the home PC built (a model from Blender, a review scene and lightmaps from Unity). Run it after building there and before the next sync, which would otherwise delete or overwrite those files. `--mirror` also deletes laptop files under those paths that the PC no longer has (for fully generated folders such as the review scene's).
  - `tools/homepc/build-trivia.sh [--iteration n]` rebuilds the Trivia room end to end: Blender build on the PC, model copied back, review scene rebuilt and baked in the PC's open Editor, scene and lightmaps copied back (about 6.5 minutes).
  - `tools/homepc/unity-eval.sh <snippet.cs> [timeout]` runs a C# snippet in the PC's open Editor and prints the result; `--recompile` compiles and waits.
  - `sync.sh` keeps (and lists) files made or changed on the home PC since the last sync instead of deleting or overwriting them, so Unity or Blender output that wasn't pulled back yet isn't lost; `--discard-pc-changes` deletes them, or overwrites them with the laptop's copies. Don't sync while a build is running there.
  - `tools/homepc/blender.sh [--file <scene.blend>] <script.py> [args]` syncs, then runs a Blender script on the home PC (`--file` opens a scene first, e.g. the Trivia set for `render_in_set.py`) (Blender 5.2.3 LTS at `C:\OneMoreFloorTools\blender-5.2.3-windows-x64`, the laptop's version; installed 26 Nov 2026 with the owner's OK). Its log goes to `C:\OneMoreFloorTools\logs`.
  - The laptop reaches the home PC over SSH on the home network only, as the host `homepc` in `~/.ssh/config` (key `~/.ssh/onemorefloor_homepc`). The router changes the PC's address now and then (.207, .103, .222 so far); the scripts then look the PC up by its name `WeiBin` and update `~/.ssh/config` themselves. Reserving the address in the router would stop it changing. `ssh homepc "unity ..."` runs Unity CLI commands there.
  - Agents open Unity on the home PC's desktop themselves: `bash tools/homepc/open-unity.sh` starts it and waits until it is ready. A program started over SSH has no visible window, so the script creates a one-off Windows scheduled task that runs in the owner's desktop session, starts it once and deletes it straight away. The owner must be signed in on the PC (a locked screen is fine). The owner allowed this script, and only this script, in `.claude/settings.local.json` on the laptop (not committed). Agents then drive that Editor with `ssh homepc "unity command --project-path C:\OneMoreFloor ..."`.
  - The owner can still open it by hand: from Unity Hub on the home PC, or with the shortcut **OneMoreFloor - 2 Open Unity** on its desktop (its desktop folder is `D:\`).
  - Play mode frame rate: built games use VSync (one frame per screen refresh). In the Editor, menu **OneMoreFloor > Playtest Frame Rate** picks VSync or a cap that matches a Parsec stream; it is saved per machine. The home PC is set to **Parsec Stream at 60 fps**, Parsec's default. Without a cap the Editor draws ~300 fps and the 60 fps stream shows uneven motion.
  - Never edit the copy on the home PC: the next sync overwrites it.
- Core rules: EditMode unit tests — hearts maths, multi-heart mistakes, game over mid-floor, floor order from a seed, difficulty level and visual tier for a floor number, unlock milestones.
- Every floor: a PlayMode smoke test that clears it, and one that drains hearts to game over — at level 1 and at its hardest level.
- Every floor follows its spec's numbers (e.g. Spelling Bee clears only after 2 passes per player).
- From build step 4 on, every floor is tested with 2 players in Multiplayer Play Mode, even before co-op ships. Networking changes: test with 2–4 players.
- Same seed → same floor order, every time.
- Camera views: every floor works in first-person and third-person view, unless its spec limits the view.
- Before closing a milestone: test a standalone build, not just the editor. From P1 on, also on a mid-range laptop: at least 30 fps, text readable.

---

## 12. Decision log

- 3 Nov 2026 — New project from a clean slate.
- 3 Nov 2026 — Modes: solo first, then co-op (max 4). PvP in a later release, not the MVP.
- 3 Nov 2026 — PC on Steam first.
- 3 Nov 2026 — Third-person camera (replaced on 5 Nov: players now choose).
- 3 Nov 2026 — A floor can't be failed or skipped: mistakes cost hearts until the team clears it or the hearts run out.
- 3 Nov 2026 — Hearts can drop mid-floor; one mistake can cost more than 1 heart.
- 3 Nov 2026 — The run ends the moment hearts hit 0. No cash-out mechanic.
- 3 Nov 2026 — Two leaderboards: solo and multiplayer.
- 3 Nov 2026 — Art style: explore 3 styles, then pick one.
- 3 Nov 2026 — The owner sets each floor's rules. No global default. Spelling Bee: every player passes at least twice.
- 3 Nov 2026 — Some floors may give hearts back in a later version.
- 3 Nov 2026 — Floors get more epic as the team climbs; higher floors can open onto other worlds.
- 3 Nov 2026 — Tone: tense but fun.
- 3 Nov 2026 — Characters: use the owner's existing Blender characters.
- 3 Nov 2026 — Paid game, one price. No in-game shop.
- 3 Nov 2026 — Story and setting: designed by the owner.
- 3 Nov 2026 — English only at launch.
- 3 Nov 2026 — In-game voice chat later, not at launch.
- 3 Nov 2026 — 12–15 floors at launch.
- 3 Nov 2026 — Floors get harder as the team climbs; each floor's spec says how.
- 3 Nov 2026 — Steam Deck planned from day one (replaced on 5 Nov: keyboard and mouse only).
- 3 Nov 2026 — Between runs: cosmetic unlocks only. No power upgrades.
- 4 Nov 2026 — Owner setup done: Unity 6.3 LTS project (Universal 3D, local, Unity CLI on).
- 4 Nov 2026 — First three floors: Trivia → Collapse Escape → Monster Arena. Spelling Bee, Parkour Run and Key Hunt come after.
- 4 Nov 2026 — Monster Arena is a shooting floor.
- 4 Nov 2026 — Agents run one at a time and pass information through `HANDOFF.md`.
- 5 Nov 2026 — Camera: each player chooses first-person or third-person view and can change it with the mouse scroll wheel or other custom controls.
- 5 Nov 2026 — Correction: FishNet's licence is its own, not MIT. It is free and royalty-free and allows games you sell.
- 5 Nov 2026 — Agents update the relevant Markdown files whenever something notable changes.
- 5 Nov 2026 — The commit history lists only `OrangeCatLoves`, with no co-author or AI attribution lines.
- 5 Nov 2026 — The GitHub repo stays public for now.
- 5 Nov 2026 — Agents run every check they can; the owner tests only what needs a person.
- 5 Nov 2026 — Build step 1 confirmed by the owner.
- 5 Nov 2026 — Camera: players start in third person. The scroll wheel zooms smoothly, and scrolling all the way in becomes first person, where a player sees only their arms.
- 5 Nov 2026 — Sizes: `docs/sizes.json` holds only what every floor shares. Each floor has its own size, set by playtesting and the owner's feedback.
- 5 Nov 2026 — P0 focuses on Trivia. It is the vertical slice: "complete" means the owner is satisfied with its final art, logic and everything else, and comfortable releasing it to production. Only then does the next floor's design start.
- 5 Nov 2026 — While only one floor exists, the floor picker may repeat it. The no-repeat rule applies as soon as there is an alternative.
- 5 Nov 2026 — Build step 2c confirmed by the owner.
- 5 Nov 2026 — Keyboard and mouse only for now, on desktops and laptops. Controller support and Steam Deck are no longer requirements.
- 5 Nov 2026 — Camera: the scroll wheel zooms, the `V` key switches views, and players can change view at any time.
- 5 Nov 2026 — Movement and camera are written for this project. Playtests use a real character, not a capsule: the owner downloads Unity's free character package, and its character stands in until his own is ready. The package's licence decides whether it can be committed to the public repo.
- 5 Nov 2026 — The owner has handed technical decisions to the agents. Design stays his.
- 5 Nov 2026 — Trivia: one variant first, the game-show stage with an audience (for Trivia only), answered as a team by majority vote. See `docs/floors/trivia.md`.
- 5 Nov 2026 — Run In Background is on, so a co-op host who alt-tabs doesn't freeze the game for the team.
- 5 Nov 2026 — Trivia's art is built directly in 3D from the concept images and reworked through playtests until the owner is satisfied (section 9, art loop). The owner cares more about the design than the room size, which is easy to change.
- 5 Nov 2026 — First playtests use the package's robot. The final host and audience must look realistic and move and jump around as if it's real.
- 10 Nov 2026 — The owner playtests only on his home PC (RTX 3060), reached from the laptop through Parsec, never on the laptop's Intel graphics. Unity runs on the home PC for this, on a copy of the project sent from the laptop over SSH (section 11). The agents and all files stay on the laptop. The game's performance target is still a mid-range laptop, so agents keep checking that separately.
- 11 Nov 2026 — Trivia room, after the owner's first playtest: its size is fine. The players face the audience at the podiums. One TV for the players sits at the centre of the stage front and shows the same content as the big screen. The stage steps move to the lift side. The big screen loses its side panels. The 4 floor lamps stay, aimed upward. Every object must have a purpose and follow good interior design, not only match the concept images. Details: `docs/floors/trivia_art_feedback.md`.
- 19 Nov 2026 — Trivia room, after the owner's second playtest: the lift moves to the centre of the hall's back wall and opens straight into the hall, facing the stage. A centre aisle ramps gently down to the stage, and steps at both front corners lead up onto it. Players can't reach a second level: the galleries stay as audience seating but lose their in-hall stairs (owner, 21 Nov). Both front rails go. The room becomes a lot brighter, and the screens stand upright. Codex builds round 3; Claude Code's automated room checks (section 11) must pass before the owner sees it.
- 20 Nov 2026 — Agents may open Unity on the home PC themselves (`tools/homepc/open-unity.sh`), so the owner doesn't have to start it through Parsec.
- 26 Nov 2026 — Claude Code builds the Trivia art (round 3) instead of Codex, until the owner hands it back. Blender is installed on the home PC so art builds and bakes run there; the laptop stays the master copy.
- 20 Nov 2026 — Trivia brightness target: at least 0.35 average screen brightness from the player's views (0 black, 1 white), a well-lit TV studio. Round 2 measured 0.12.
- 27 Nov 2026 — Round 3 playtest (owner): 0.36 is a little too bright, so the target is now 0.29–0.34 (round 3 measures 0.32). Every floor off the stage is carpeted; the stage stays wood. The dark lattice panels on the walls go. The players' TV grows from 1.4 m to 1.9 m wide.
- 27 Nov 2026 — Trivia logic (owner): no points (the run's score stays floors cleared). 30 s per question. Players press E at a podium to get into position; the questions start only when every player is in position and one of them clicks Ready. Votes are hidden and can be changed until time runs out; most votes wins; a tie re-asks the question once, and a second tie costs 1 heart. The right answer shows for about 3 s. Claude Code drafts the starter question bank for the owner to review. The lobby and lift ride come right after Trivia's logic.
- 27 Nov 2026 — Audio comes from free CC0 libraries (Claude Code sources and logs it; the owner approves by listening). The host and audience come from Mixamo (the owner downloads with his Adobe account; Claude Code sets them up).
- 27 Nov 2026 — Trivia's logic is built (step 5a). The host runs the questions, votes and timer; players only send requests. At the reveal, the big screen, TV and players' screens show the votes for each answer, and each podium's screen shows its player's vote. The timer always runs the full 30 s, even when everyone has voted (open question 10). Level 1 asks easy questions, level 2 medium, level 3 and up hard (the spec's default, still to confirm). The starter bank has 120 questions, 40 per difficulty, in `Assets/_OneMoreFloor/Floors/Trivia/Data/TriviaQuestions.json`: English only for now; another language would get its own bank.
- 27 Nov 2026 — On-screen text uses TextMesh Pro, and its words come from Unity Localization string tables made from JSON files in `Assets/_OneMoreFloor/Localization/Source` (OneMoreFloor > Setup > Text and Localization). This added two Unity-made folders, `Assets/TextMesh Pro` and `Assets/AddressableAssetsData`.
- 27 Nov 2026 — Until the lobby and lift ride exist, a run starts with the session, the ride is instant, and a cleared floor is followed by the next floor in the same room. A floor's room is a scene for now (the Room Scene field of its FloorDefinition); room prefabs per visual tier come with the import tools (step 7). The game finds Trivia's screens through `MK_Screen_*` markers that the room's scene build makes from the screen meshes.
- 27 Nov 2026 — Floor Tester (owner's request): a developer-only way to play one floor straight away at any difficulty level, to test its physics, logic and flow; release builds leave it out (section 11).
- 27 Nov 2026 — Lift: the owner asked for several design drafts to choose from before the lift is built for real (`art-source/renders/lift/drafts-01`).
- 27 Nov 2026 — Owner: Trivia's logic "seems fine" after his playtest (step 5a done). A question ends as soon as every player has voted (a 1 s beat after the last vote, `TriviaSettings`), not only when time runs out. The questions get harder per level: level 1 easy, level 2 medium, level 3 and up hard.
- 27 Nov 2026 — Lift: the owner picked the Showtime Marquee draft (B): red velvet frame lined with bulbs, gold star doors, a velvet cab with gold pilasters, carpet and bulb-lined ceiling. Built into the Trivia room first. Its bulb floor signs (outside, and inside over the door) show the run's floor number: each segment is its own object (`SM_LiftSign_<Out|In>_<Tens|Ones>_<a-g>`), lit by the game's `LiftFloorSigns`.
- 4 Dec 2026 — Owner, after playing round 3 with the Marquee lift:
  - **Z-fighting at the lift doors fixed.** The doorway's gold lining sat flush with the wall's faces, so the two flickered. The lining now stands a few millimetres proud. A new room check finds any two visible surfaces built into the same plane; it found 30 more pairs across the room (podium columns, crossing ceiling beams, the truss, wall corners, the theatre boxes and others), all fixed in the build scripts. It also found seven old rear-wall lanterns that an earlier clean-up had missed, three of them doubled up with new ones; they are gone.
  - **Camera jitter fixed at its cause.** Each frame the camera's aim was set before the body turned, and the body's turn then dragged the view along: up to 12° extra in a single frame in third person. The aim is now set after the body moves. Tests measure the view every frame against the mouse. The stream from the home PC can still judder because its 165 Hz screen doesn't divide evenly into Parsec's 60 fps. Claude Code's advice is to set that screen to 120 Hz.
  - **No "Press E to get into position" box** on the player's screen; the big screen and podium screens already say it.
  - **Answer symbols:** star, note, gem and crown in ruby, sapphire, emerald and amber, on the screens and the podium buttons (they looked like Kahoot). The game's font has no star or crown, so the symbols are drawn in code (`AnswerIcons`) and no new font was added. The buttons use deeper colours than the screens and don't glow, because the stage's warm light washes them towards bright primaries.
  - **No "−1 ♥" on screen.** Losing hearts plays a sound on every player's machine instead. Kenney's CC0 "jingles_SAX01", a falling 0.8 s sax phrase, is the first choice. The owner approves it by listening, and `Data/RunSounds.asset` swaps it.
  - **The players' TV at the stage front is gone** (unnecessary). The podium camera keeps the same framing: it aims at a marker where the TV stood (`MK_PodiumCameraAim`).
  - **Sound effects are stored in plain Git**, not LFS: they are small, and LFS has a monthly budget. A `.gitattributes` in `Assets/_OneMoreFloor/Audio` sets this. Large art stays in LFS.
  - **Sync safety net widened.** `tools/homepc/sync.sh` also keeps files the home PC *changed* since the last sync, not only new ones. A sync had overwritten fresh setup output there, which was then rebuilt.
- 4 Dec 2026 — Owner, after playtesting those fixes: "it seems fine for now". Next, in his words:
  - **The rest of the sounds** (applause, right and wrong answer stings, button presses, music), from free CC0 libraries as before.
  - **Host and audience: no Mixamo.** He thinks animation through Mixamo isn't ideal here: it is easier to model each character with its own pre-defined movement. This comes later.
  - **Player characters come first.** Claude Code models a young man and a young woman in the style of the players in the Trivia concept images (`art-source/concept/floors/trivia/`): the same vibe and look, down to the details. Then come different clothes, hair styles, skin colours and shoes, and a way for each player to choose their gender, hair, skin colour and clothes. This replaces the earlier plan to use the owner's existing Blender characters (section 7). Claude Code builds this art too (see AGENTS.md).

- 17 Dec 2026 — Owner, after reviewing the five mannequins in the switcher: the general structure is good, but the faces are unattractive and look alike, and the body edges are jagged. Keep the five as they are and add five new designs with better faces and physiques, faces taken from trusted references (idealised realistic; varied physiques; a different background each; modern haircuts). Plan and method in section 7 (Characters, "The new designs").
- 18 Dec 2026 — Owner: realistic characters would look out of place in a fun, goofy game. The characters should be goofy and fictional and fully covered by an outfit (like a full suit), so only the outside needs modelling. The realistic redesign is paused. Claude Code builds a style test of outfit ideas for him to choose from (section 7, Characters, "Change of direction").
- 19 Dec 2026 — Owner, on round 1 of the outfit style test: the idea is right, but the designs look "rather surgical". Improve the three and design more suits; model on the laptop while his PC is busy. He approved Claude Code's plan: a checkpoint of two (Snow day, cardboard robot) for his OK, then the stunt suit and mascot reworked and a diver, bomb-disposal suit, knight and beekeeper (section 7, Characters, "Round 2").
- 19 Dec 2026 — Owner, after the checkpoint (Snow day, cardboard robot): "Yes proceed with all of them": rework the stunt suit and the mascot, and build the diver, the bomb-disposal suit, the tin knight and the beekeeper (section 7, Characters, "Round 2").
---

## 13. Open questions

1. Voice chat (later): does the whole team hear everyone, or only nearby players?
2. Heart rewards (later): is there a maximum, e.g. the starting amount?
3. Multiplayer tie-break: lower total time (default)? Decide with the leaderboard design.
4. PvP format: race the same floors, 1v1, or team vs team? (Later.)
5. Defaults to confirm: hearts are only lost during play; lobby contents (section 2); no joining mid-run; a run's board is set by its starting team size; difficulty +1 level every 5 floors.
6. Camera view: third person can see around corners, and the leaderboards are shared. Should any floor (e.g. Key Hunt) or PvP limit the view?
7. Repo: when should it go private? It is public for now, and the game will be sold, so anyone can read the code and art and build the game while it stays public.
8. Home PC: the laptop can only reach it on the home network. Does the owner also need to playtest when away from home? That would need a private link between the two machines, such as Tailscale.
9. Git LFS: GitHub's free LFS allowance is 10 GiB of storage and 10 GiB of downloads a month. Downloads used it up in November (checked 10 Nov 2026); it resets on the 1st, and LFS works again (checked 4 Dec 2026, with about 0.03 GB stored). Beyond the allowance GitHub charges $0.07 per GiB per month for storage and $0.0875 per GiB downloaded (docs.github.com, Git LFS billing). Set a spending limit (e.g. $5 a month) so LFS never blocks, or keep moving small files out of LFS (sound effects already are)?

---

## 14. Glossary

- **Prefab** — a saved, reusable game object (model + scripts + settings). Like a class you instantiate.
- **ScriptableObject** — a data asset edited in Unity's Inspector. Like a typed config file.
- **Greybox / blockout** — a level built from plain boxes to test gameplay before art.
- **Vertical slice** — one floor built to final quality, to prove the whole pipeline before mass production.
- **Gate** — the check that must pass before the next phase starts (section 9).
- **Visual tier** — the look band a floor number falls in (section 2).
- **Difficulty level** — a number worked out from the floor number that tells a floor how hard to be (section 2).
- **Host / listen server** — one player's game also acts as the server.
- **Dedicated server** — a server program with no player, running in the cloud.
- **Relay** — a middleman that passes traffic when players can't connect directly.
- **SyncVar / RPC** — FishNet's synced variable / remote function call.
- **Client-side prediction** — your movement shows instantly; the server corrects it if it disagrees.
- **Lag compensation** — the server rewinds time to judge hits fairly for laggy players.
- **Hitbox** — the invisible shape the game uses for collisions and hits.
- **NavMesh** — a map of walkable areas that monsters use to find paths.
- **LOD** — lower-detail copies of a model used at a distance.
- **Rig / Humanoid** — the skeleton that makes a model animate; Unity's Humanoid type lets characters share animations.
- **Bake** — turn Blender's node materials into plain texture images that Unity can read.
- **Cinemachine** — Unity's camera package; handles the first-person camera and a third-person follow camera that doesn't clip through walls.
- **First-person / third-person view** — seeing through the character's eyes / from a camera behind the character. Also called POV (point of view).
- **String table** — a list of all on-screen text, one entry per line of text, so it can be translated without touching code.
- **Steam Cloud** — Steam's save sync between a player's devices.
- **asmdef** — Unity assembly definition; splits code into modules and blocks unwanted dependencies.
- **URP** — Universal Render Pipeline, Unity's general-purpose renderer.

---

## 15. References (checked 3–5 Nov 2026)

- Unity plans and pricing: https://unity.com/products/pricing-updates
- Unity 6 LTS versions and support dates: https://unity.com/ja/releases/unity-6/support
- Unity CLI (replaces the old Unity MCP server): https://docs.unity.com/en-us/unity-cli/replace-mcp-server-unity-cli
- Unity's free character package, the source of the stand-in character and animations (First Person + Third Person | Character Controllers, URP, works with 6.3; its licence is listed as a non-standard EULA, so check it before committing anything from it): https://assetstore.unity.com/packages/slug/196526
- Unreal Engine licence: https://www.unrealengine.com/license
- FishNet features (prediction; Pro features): https://fish-networking.gitbook.io/docs/overview/readme/features
- FishNet licence: https://github.com/FirstGearGames/FishNet/blob/main/LICENSE.md
- Unity Multiplay handover: https://docs.unity.com/multiplay-hosting/concepts/ecosystem
- Steam AI disclosure (Jan 2026 rewrite): https://videogameschronicle.com/news/valve-has-significantly-rewritten-steams-rules-for-how-developers-much-disclose-ai-use
- Claude Code CLAUDE.md / AGENTS.md: https://code.claude.com/docs/en/memory.md
