# Game Design & Technical Spec

**Working Title:** Hazakura ("blade-blossom")
*Alternate name options: Kagemura ("shadow village"), Onikage ("demon shadow"), Kanshi no Katana ("the watching blade")*
**Engine:** Unity 6 (LTS), C#
**Genre:** 2D side-scrolling action, with stylized 3D background elements
**Setting:** Edo-era Japan, ukiyo-e inspired
**Target scope:** Complete, polished short-form game (~20–30 min playtime)
**Reference inspiration:** Nine Sols, Dead Cells (tone/feel only — scope is intentionally much smaller)

---

## 1. Game Overview

A linear, side-scrolling action game with tight melee-focused combat, a short handcrafted story arc, and atmospheric 3D background elements layered behind 2D gameplay. The player fights through a small sequence of levels using three weapons with distinct playstyles, culminating in a final boss fight that resolves the story.

**Design pillars (in priority order):**
1. Combat must feel good before anything else is built on top of it.
2. The game must be finishable start-to-end — no dangling systems.
3. Visual "wow" comes from 3D background/atmosphere, not gameplay complexity.

### 1.1 Core Hook / Identity

**A masked ronin cutting through yokai-corrupted land across the four seasons.**

This single premise ties together visuals, mechanics, and structure without adding new systems to build:

- **Protagonist:** A disgraced or wandering ronin, wearing a distinctive mask (strong single-image identity, doubles as a portfolio/marketing asset). Personal motivation (revenge, redemption, or seeking a lost person) drives the short story arc.
- **Enemies as yokai:** Enemies are folklore spirits (yokai) corrupting people/land, which justifies stylized, non-realistic silhouettes (easier to design than realistic human enemies) and gives combat a supernatural flavor at no extra system cost — e.g., sickle bleed reads as a curse-mark, offensive burst special reads as a brief possession state.
- **Seasonal structure:** Each level represents a season (spring → summer → autumn → winter). Palette, enemy reskins, and environmental motifs shift per season, giving visual variety by re-skinning existing planned content rather than building new content types. The final (winter) level leads into the boss.

This hook should inform naming, palette choices, and enemy/boss flavor text throughout production, but does not add new engineering scope.

---

## 2. Core Gameplay Systems

### 2.1 Movement
- Run, jump, single mid-air jump (optional stretch), fall.
- 2D physics-based (Rigidbody2D) or kinematic controller — recommend kinematic (CharacterController2D-style) for precise, non-floaty platforming feel.

### 2.2 Weapons

| Weapon | Speed | Range | Damage | Identity / Feel |
|---|---|---|---|---|
| **Melee (Sword)** | Medium | Short | Medium | Balanced default. 2-hit combo. This is the first thing to prototype and tune. |
| **Sickle** | Fast | Very short | Low per hit | High attack speed; bleed-stack or small lifesteal on hit. Rewards aggressive close play. |
| **Bow** | Slow to fire | Long | Medium-high | Resource-limited (stamina or arrow count) or has charge-up. Forces positioning decisions; can't be spammed safely. |

Implementation note: build all three off a shared `WeaponBase` class/interface (attack timing, hitbox activation, damage value, on-hit effect) rather than separate systems per weapon. Differentiate via data (ScriptableObject stats) wherever possible instead of unique code paths.

Each weapon is also sharpened by one season — see §2.6.

### 2.3 Dodge / Parry
- **Dodge with i-frames** (Dead Cells-style) — safer to tune, more forgiving for a first solo project. Built at step 3 and the base of the combat loop.
- **Decided: dodge + parry** (was §9's first open question, settled 2026-07-30). The parry was built on top of the dodge, not instead of it, and the two are deliberately different answers to the same moment:
  - **Dodge** — longer window, moves you clear, no punish for a miss beyond the roll's tail. The safe read, always available.
  - **Parry** — shorter window, no movement, and a whiff roots the player in place. A success drops the attacker's swing outright (including a live hitbox), staggers it, and pays bonus Focus. The greedy read.
  - A parry deals **no damage** — the reward is tempo and Focus. Making it also a free hit would leave no reason to do anything else.
  - Dodge was **not** nerfed to make room. If the parry proves strictly better in playtesting, tighten the parry or lengthen its whiff lockout before touching the dodge — the dodge is what the rest of the game is tuned against.
- Parry-only combat remains rejected as an initial design: high-risk to get feeling good.

### 2.4 Special Abilities (2 total)
1. **Offensive burst** — e.g. AoE slam or heavy strike, resource/cooldown gated.
2. **Utility/mobility** — e.g. dash-strike or short-range pull, doubles as a traversal tool for level design.

Both specials share one resource pool (e.g., "Focus") to avoid building two separate economy systems.

### 2.5 Enemies
- 2–3 base enemy types, differentiated by behavior pattern (not just stats):
  - **Type A – Melee rusher:** closes distance, punishes standing still.
  - **Type B – Ranged/turret:** punishes reckless approach, rewards dodge timing.
  - **Type C (optional) – Shielded/armored:** punishes button-mashing, rewards using the heavier weapon or specials.
- **1 final boss:** 2 attack phases, phase 2 triggered at an HP threshold with a visual tell (color change, arena change, etc.)

### 2.6 Seasonal Weapon Edge

> **STATUS — BUILT 2026-08-04 (Build Order step 13.5).** Live in all five level scenes.
> Unplayed: the +20% opening value has not been through a playtest, and rule 1 below is the
> thing that playtest exists to check.

**Each season sharpens one weapon.** The blade answers the season it is carried through — a
flavour hook (§1.1) that also gives the four levels a mechanical identity, not just a palette.

| Season | Sharpened | What "sharpened" means | Why this pairing |
|---|---|---|---|
| **Spring** | **Sword** | Second combo hit strikes harder | The season you learn the sword in. Reinforces the tutorial rather than distracting from it. |
| **Summer** | **Bow** | Faster charge / cheaper shot | Summer is the vertical level with archers on perches. Range duels range. |
| **Autumn** | **Sickle** | Bleed stacks faster and lasts longer | Narrow platforms over pits force close quarters — you cannot kite on a ten-unit ledge. Decay season, bleed as curse-mark (§1.1): the strongest thematic pairing of the set. |
| **Winter** | **None** | — | See below. |

**Winter deliberately sharpens nothing.** There are three weapons and four seasons, and the honest
answer to that mismatch is not to invent a fourth weapon (§8 forbids it) or to double up a season.
Winter is where the game stops helping — every enemy type at once, no edge, straight into the
arena. That is a real dramatic beat for zero engineering, and it is the reason the mismatch is a
feature rather than a hole to patch.

**Rules this system must obey:**

1. **The edge is a nudge, not a mandate.** If the sharpened weapon is strictly correct, three
   weapons collapse into one per level and the game gets *less* varied — the opposite of the
   point, and a direct contradiction of §2.2's distinct playstyles. Start around **+20%** and let
   playtesting push it, not the other way round.
2. **Every season keeps a reason to switch.** Autumn sharpens the sickle *and* introduces the
   shielded yokai, which the sickle is bad against (§2.5 — armour punishes chip damage). That
   tension is deliberate and every season needs its own version of it.
3. **Sharpen the weapon's identity, not its damage number.** A flat damage multiplier is nearly
   worthless on the sickle (low per hit, the bleed does the work) and overwhelming on the bow
   (already medium-high). One number per weapon, chosen to amplify what that weapon already is —
   see the table.
4. **The player must be told.** The HUD already has a weapon indicator (§5); the sharpened one
   gets marked there, plus a line at level start. An invisible buff is worse than no buff — it
   changes the numbers without changing any decision.
5. **Never write the buff into the `WeaponData` asset.** ScriptableObject edits persist in the
   editor and leak between play sessions, so a spring bonus applied that way is still there in
   winter and still there tomorrow. It has to be a runtime multiplier layered over the data.

Not a §8 violation: this adds no weapon, special, enemy or boss. It is two fields on `LevelData`,
a runtime multiplier on `WeaponBase` that each weapon spends its own way, one `SeasonalEdge`
component per level scene, and a marker plus a level-start banner on the HUD.

**As built:** the edge is a single multiplier (`WeaponBase.SetEdge`, clamped at 1 so a mistyped
field cannot dull a weapon), never written into `WeaponData`. Spring puts it on the sword's
finisher only, so it rewards committing to the full combo rather than poking; summer shortens the
bow's draw rather than raising its damage, buying back the time the bow actually costs; autumn
makes the sickle's bleed tick faster and last longer, rewarding staying in range to keep stacks
alive. `SeasonalEdge` is the only thing at runtime that reads a `LevelData` — everything else in a
level is baked geometry.

---

## 3. Levels & Story

### 3.1 Structure
- **4 linear levels, one per season** (Spring → Summer → Autumn → Winter), ~2–3 minutes of core gameplay each (excludes narrative beats), followed by a boss arena.
- Levels are handcrafted, not procedural. Each season introduces or re-contextualizes one enemy type or environmental hazard rather than everything at once — e.g. Spring (cherry blossoms, first yokai encounters), Summer (rain/storm hazards, second enemy type), Autumn (falling leaves, environmental traps), Winter (snow, reduced visibility, leads into boss).
- Seasonal palette shifts handle most of the "visual variety" workload without requiring new art categories per level.

**Greybox pass — done 2026-08-01 (Build Order step 9, first half).** Five scenes exist: the four
seasons plus the arena, linked end to end, Start button to boss. What each season introduces was
settled as **enemy types, not hazards**:

| Level | Introduces | Terrain | Sharpens (§2.6) |
|---|---|---|---|
| Spring | Rusher only | Flat, wide gaps — movement and the sword | Sword |
| Summer | Ranged, on perches | Vertical, climbable | Bow |
| Autumn | Shielded | Narrow platforms over pits | Sickle |
| Winter | All three together | Mixed, leads into the arena | Nothing |

Three enemy types across four seasons is exactly enough to introduce one at a time and then
combine them, so no environmental hazard was built. §3.1 offers "one enemy type **or** one hazard"
per season and the types alone cover all four — a hazard would have meant a new system built for
greybox, which §8 exists to prevent. If a season later needs something the enemy roster can't
give it, the hazard is the thing to add, and it comes out of the same budget as everything else.

Layouts, palettes and enemy placement live in `LevelData` assets and are baked into scenes by
`Kagemura/Setup/5`, so retuning a level means editing one asset and rebuilding rather than
dragging colliders. That arrangement is for greybox only — at the art pass the scenes get
hand-dressed and stop being regenerated.

### 3.2 Story

> **STATUS — WRITTEN 2026-12-01 (Build Order step 12).** Seven beats are authored as `DialogueData`
> assets in `Assets/_Project/Scripts/DialogueData/` and placed by `Kagemura/Setup/7`. Edit the
> wording in those assets; the setup step never overwrites them. Not yet playtested: beat
> placement and length still need the playtest's read on pacing.

**Shape: a story in two parts. This game is Part One.** Part One plays as an ordinary, small
revenge errand, and its final boss turns it into something bigger. Part Two is where that bigger
thing gets fought. **Part Two is a hook, not scope.** It would be a separate game or expansion
with its own cut list, and nothing here builds toward it beyond the final lines. §8 still
holds: one boss, linear, no branches.

**Cast**

| Who | What |
|---|---|
| **Ren** | The masked ronin. Bare-headed, with a white mask (one vermillion stroke) worn pushed to the side of his head, and a loose sea-green kimono. Grew up in Kagemura ("shadow village"), which burned ten years ago; Ren ran that night. Believes he is nobody's son. |
| **Oume** | The old woman who runs the Willow teahouse and took Ren in. Opening beat only. |
| **Akabane, "the Red Feather"** | Bandit chief in a red oni mask. His raiders, with yokai at their heels, burned the teahouse and stole the sword of Oume's late husband. The boss. |
| **Sota** | Ren's sworn brother from the Kagemura dojo, thought to have died in the fire. Akabane is Sota. |
| **The Kagami and the Kurogane** | Two great houses that have feuded in the shadows for ten years, feeding their grudge to the yokai. Ren is the last of the Kagami. They are named only in the ending; they belong to Part Two. |

**Part One: the small revenge (the four seasons)**

| Beat | Where | What it does |
|---|---|---|
| 1. The Burned Teahouse | Spring, start | The hook. The Red Feather band burned Oume's teahouse and took her husband's sword, and Ren goes after them. Small, personal, ordinary. |
| 2. The Storm Road | Summer, start | A dying bandit: "the chief said you'd come... said you still hold your sword too high." Only one man ever said that to Ren. |
| 3. The Old Village Road | Autumn, start | The trail runs through the ruins of Kagemura. Ren remembers running while Sota stayed. The yokai hunt in formation, so someone is leading them. |
| 4. Above the Snowline | Winter, start | No more trails. Whoever is behind the red mask, it ends tonight. Winter is where the game stops helping (§2.6), and the story stops dropping hints too. |
| 5. The Red Feather | Arena, start | Akabane: "Take it from me. The way we used to." |

**The turn: the boss (end of Part One)**

| Beat | Where | What it does |
|---|---|---|
| 6. The Mask Breaks | Boss phase 2 | The red mask splits and Sota's face shows through. **The broken mask is also the phase-2 visual tell (§2.5).** The boss sprite swaps to the unmasked set at the same moment, so one image does both the story's job and the fight's. |
| 7. Part One ends | Boss defeated, before the victory screen | Sota staged the raids to draw Ren out. Kagemura did not burn by chance: the Kagami and the Kurogane have fed their feud to the yokai for a decade, Ren is the last Kagami, and the Kurogane are calling the Night Parade (Hyakki Yagyō) for the first night of spring. The stolen sword was always Ren's, and it bears the Kagami crest. The victory screen reads **END OF PART ONE**. |

**Part Two (not in scope):** the Night Parade, the two houses, and Ren choosing whether to carry
the Kagami name. Recorded here only so the ending's promises stay consistent if Part Two is ever
made.

**Delivery:** text boxes with no portraits (§9). Every beat pauses the game. Beats 1–5 open a
level or the arena, beat 6 fires on the boss's phase change (`BossStoryBeats`), and beat 7
plays from `EndScreen` between the kill and the victory screen.

- Short, linear narrative following a masked ronin traveling through yokai-corrupted land across the four seasons, driven by a personal motivation (revenge, redemption, or seeking someone lost) revealed gradually.
- Structure: opening hook (why the ronin is on this path) → 1–2 mid-game story beats (one per season transition, revealing more of the motivation/backstory) → ending resolved at the boss fight.
- Delivered via short dialogue/text boxes or environmental storytelling — avoid heavy cutscene production cost.
- Recommend: define exact story beats **after** core combat is prototyped, so narrative moments can be placed at natural gameplay pacing breaks (after a hard fight, before a boss, etc.)

### 3.3 3D Background Elements

> **AS BUILT 2026-12-01: 2D art on the 3D rig.** The backdrop is a set of flat pixel-art cards
> (sky, far peaks, mid hills and near ridge, one set per season) placed at real depths in front of
> the step-10 perspective background camera (`BackgroundRig`). The URP camera stack composites it
> under the 2D gameplay camera. The rig is exactly as specified below; the only change is that it
> looks at 2D cards instead of 3D meshes. The perspective camera supplies depth parallax for
> free. `IdleDiorama` and real 3D geometry are unused for now, and remain the upgrade path if a
> 3D silhouette is wanted later.
- Gameplay remains strictly 2D (2D physics, 2D colliders, sprites).
- 3D used only for non-interactive atmosphere:
  - Parallax background layers using 3D geometry + a separate background camera.
  - A rotating/idle 3D silhouette or diorama visible behind gameplay (torii gates, pine trees, Mt. Fuji-esque peaks, seasonal foliage).
  - Optionally, one 3D camera-pan cutscene moment (e.g., story reveal) using Cinemachine.
- Technical approach: separate camera stack — a 3D background camera (rendering to a layer) composited behind the 2D gameplay camera. This isolates 3D complexity from gameplay code entirely.
- **Render style for 3D layers:** unlit or toon-shaded with strong rim lighting, rather than realistic lighting — this mimics the flat, poster-like look of ukiyo-e prints and is significantly less work to get looking good than realistic 3D lighting.

---

## 4. Art Direction

**Style: "Ukiyo-e stylized"** — flat, poster-like color blocking evoking Edo-period woodblock prints, rather than painterly or realistic rendering.

**Medium: pixel art (decided 2026-12-01).** 32 pixels per unit, point filtered, with an
ink-black key-line around every character, standing in for the woodblock outline. Characters
are small rigs posed per frame and cel-shaded from three-tone ramps; cloth (sleeves, ponytail,
cape, tongue) follows a travelling wave, so it moves on every frame. Every sprite
is drawn by `Tools/pixelart/generate.py` and imported by `PixelArtImporter`. While that script is
the source, art is changed by regenerating it, not by hand-editing the PNGs. Characters are kept
mid-to-light in value on purpose: enemies telegraph by multiplying a tint over the sprite
(§2.5), and a dark sprite swallows the tell.

| Sprite | Design |
|---|---|
| Ren (player) | Bare-headed with wild hair and a long ink ponytail; the white mask with one vermillion stroke worn on the side of his head, face showing; a weathered sea-green kimono worn loose and open at the chest with wide hanging sleeves, high-waisted slate hakama, a dark obi with the katana and wakizashi thrust through it. Idle 4, run 8, jump 2, fall 2, dodge 4, sword 4, sickle 4, bow draw 3. |
| Rusher | An ash-pale, hunched oni with red horns, long clawed arms and a tiger-stripe loincloth. |
| Ranged | A chōchin-obake: a torn paper lantern with one eye and a long tongue, hopping on one wooden leg. |
| Shielded | A stone gate-bearer carrying a temple door as a shield on its facing side, with a vermillion crest. |
| Boss | Akabane: steel lamellar armour, a red feathered cape, an odachi and a red oni mask. In phase 2 the mask splits and Sota's face shows. |
| Level exit | A vermillion torii gate. |

- **Palette:** 4–6 colors per scene max — deep indigo, vermillion red, aged parchment cream, ink black, plus one accent color that shifts per season.
- **Silhouettes:** Strong, readable silhouettes for enemies and background elements — favor bold shapes over fine detail, both for visual clarity in combat and to reduce art workload.
- **Recurring motifs:** Wave/cloud patterns (Hokusai-style), cherry blossoms, torii gates, paper lanterns — cheap to reuse across levels while instantly reading as "Edo Japan."
- **Seasonal palette guide:**
  - Spring — soft pink/cream, cherry blossom accents
  - Summer — deep green/indigo, storm-grey accents
  - Autumn — burnt orange/vermillion, falling leaves
  - Winter — cool blue/white, ink-black silhouettes for the boss arena
- **Protagonist:** Masked ronin — mask design should be a strong, simple, instantly recognizable silhouette, since it's the game's primary visual identity.
- **Enemies (yokai):** Non-realistic, folklore-inspired silhouettes rather than realistic human/creature designs — easier to design solo and reinforces the supernatural tone.

---

## 5. UI / Menus
- Main menu (Start, Quit, maybe Settings)
- Pause menu (Resume, Restart, Quit to menu)
- HUD: health, resource/Focus meter, current weapon indicator
- Game over screen
- Win/ending screen

---

## 6. Technical Architecture (Unity + Claude Code notes)

Suggested folder/project structure to keep Claude Code sessions scoped and easy to navigate:

```
Assets/
  _Project/
    Scripts/
      Player/
        PlayerController.cs
        PlayerHealth.cs
        WeaponBase.cs
        Weapons/
          SwordWeapon.cs
          SickleWeapon.cs
          BowWeapon.cs
        Abilities/
          SpecialBase.cs
          OffensiveBurst.cs
          MobilityDash.cs
        DodgeController.cs
      Enemies/
        EnemyBase.cs
        EnemyRusher.cs
        EnemyRanged.cs
        BossController.cs
        BossPhase1.cs / BossPhase2.cs (or state machine)
      Systems/
        GameManager.cs
        HealthSystem.cs
        ResourceSystem.cs (Focus meter)
        DamageSystem.cs
      UI/
        HUDController.cs
        PauseMenu.cs
        MainMenu.cs
      Narrative/
        DialogueTrigger.cs
        DialogueUI.cs
    ScriptableObjects/
      WeaponData/
      EnemyData/
      DialogueData/
    Scenes/
      MainMenu.unity
      Level_01.unity ... Level_05.unity
      BossArena.unity
    Prefabs/
    Art/
      Sprites/
      3D_Background/
    Audio/
```

**Design pattern recommendations:**
- **ScriptableObjects for weapon/enemy stats** — lets you tune damage/speed/range without touching code, and keeps Claude Code changes localized to data assets rather than logic.
- **Simple state machine for boss phases** (enum + switch, or a lightweight FSM) — avoid over-engineering with a full behavior tree for a 2-phase boss.
- **Event-driven damage/health** (C# events or UnityEvents) so UI, sound, and game logic don't need direct references to each other.

**Suggested Claude Code workflow:**
- Build and test one system at a time (e.g., "implement PlayerController movement + jump" → test in-editor → "add WeaponBase + SwordWeapon" → test → etc.)
- Keep prompts scoped to one script or one feature per session where possible; this matches the phased build order below and keeps generated code easy to review.

### 6.1 Commit Convention (required)

**Every commit message must use this form — no exceptions:**

```
<type>/ <short imperative description>
```

Example: `feat/ add dodge function with i-frames`

Rules:
- Type first, then a trailing slash, then a **space** — no colon.
- Description is lowercase, imperative mood ("add", not "added"/"adds"), and describes the change, not the file.
- Keep the subject line under ~72 characters. Longer explanation goes in the body after a blank line — that's the place for *why*, and for the Build Order step the commit belongs to.

Allowed types:

| Type | Use for |
|---|---|
| `feat/` | New gameplay system, mechanic, weapon, enemy, level, or UI screen |
| `fix/` | Bug fix — wrong behaviour, broken references, crashes |
| `refactor/` | Restructuring with no behaviour change |
| `art/` | Sprites, animations, 3D background assets, VFX, audio |
| `tune/` | Balance/feel-only changes: ScriptableObject values, timings, curves |
| `docs/` | This spec, README, code comments |
| `chore/` | Project settings, packages, .gitignore, meta housekeeping |

Notes:
- `tune/` exists separately from `feat/` on purpose — this project lives or dies on combat feel, and being able to `git log --grep '^tune/'` to find every balance change is worth the extra type.
- Unity scene/prefab/`.meta` churn rides along with the commit that caused it; it doesn't get its own `chore/`.
- Commits made before this convention was adopted are left as-is — do not rewrite history to match. The convention was previously written `/feat …` with a leading slash; commits in that form stay as they are, so a full history search needs both patterns: `git log --grep '^/\?tune'`.

---

## 7. Build Order (maps to semester timeline)

1. **Movement + camera follow** — get basic platforming feeling right.
2. **Sword combat vs. one dummy enemy** — the foundation. Don't move on until this feels good.
3. **Dodge (i-frames) tuned against a real enemy attack.**
4. **Health/damage system + HUD.**
5. **Sickle weapon** — should feel meaningfully different, not a reskin.
6. **Bow weapon** — aiming/projectile logic, resource cost.
7. **Specials (2)** — offensive burst, then mobility.
8. **Enemy types A and B**, then optional C.
9. **Level greybox → art pass**, level by level. — **Greybox done 2026-08-01** (four seasons + arena, playable start to boss; see §3.1). **First art pass in 2026-12-01** (pixel art, §4): characters, tiled seasonal terrain, the torii exit and the backdrop, all fitted by `Kagemura/Setup/7` without rebuilding the levels. Still greybox: HUD, menus, projectiles and VFX.
10. **3D background layer system.** — Code done 2026-07-31. **Wired into every level 2026-12-01** by `Kagemura/Setup/7`, drawing 2D cards (§3.3).
11. **Boss fight (2 phases).**
12. **Story/dialogue integration.** — **Done 2026-12-01.** Seven beats written and placed (§3.2). Had been deferred since 2026-07-31, waiting on the motivation decision.
13. **UI/menus (main menu, pause, game over, win screen).**
13.5. **Seasonal weapon edge (§2.6).** — **DONE 2026-08-04.** Fitted into the five existing level
    scenes rather than rebuilt into them (`Kagemura/Setup/6`), so no greybox layout was lost.
    Still needs the playtest question answered: did you notice which weapon was sharpened, and did
    you switch anyway?
14. **Playtesting pass (4–5 people, start to finish).** — **Kit ready 2026-10-06, sessions not
    yet run.** `playtest-guide.md` has the build command, the facilitator rules, what to watch
    for and the questions to ask. Release builds write one CSV row per level attempt
    (`PlaytestLog`), including time spent with each weapon, which answers §2.6's "did you switch
    anyway?" with numbers rather than recall.
15. **Polish:** juice (hit-stop, screen shake, particles), audio, bug fixing. — **Juice in
    2026-10-22, unplayed; audio and bug fixing outstanding.** `CombatFeedback` listens to every
    `Health` in the game and answers hits, kills, blocks, parries, dodges and the boss's phase
    change with hit-stop, shake and greybox shards. All its numbers are in that one file. The
    hit-stop shares `Time.timeScale` with the pause menus and is built not to fight them.
16. **Build export + buffer.**

---

## 8. Explicit Cut List (do not add without cutting something else)

- No more than 3 weapons, 2 specials, 3 enemy types, 1 boss.
- No branching story paths — linear only.
- No interactive 3D gameplay — 3D is background/atmosphere only.
- No procedural level generation.
- Parry mechanic is a stretch goal only, added after dodge-based combat is solid — not a launch requirement.

---

## 9. Open Questions (to resolve during prototyping)
- ~~Final decision: dodge-only vs. dodge+parry?~~ **Resolved 2026-07-30: dodge + parry.** See §2.3.
- ~~Resource system for bow/specials: shared "Focus" meter, or separate stamina/mana?~~ **Resolved in the build:** both specials share one Focus meter; the bow uses a charge-up instead of a resource.
- How large is the seasonal weapon edge (§2.6)? Starts at ~+20%. The number that matters is not the damage — it is whether a playtester still switches weapons inside a season. Too big and the level becomes single-weapon; too small and nobody notices. Only a playtest answers it.
- ~~Story delivery: text boxes, voice-lite (grunts/sfx + text), or full dialogue UI with portraits?~~ **Resolved: text boxes, no portraits** (`DialogueUI`).
- ~~Art medium for 2D sprites: pixel art vs. hand-drawn/vector?~~ **Resolved 2026-12-01: pixel art.** See §4.
- Final title: confirm "Hazakura" or one of the listed alternates.
- ~~Exact protagonist backstory/motivation?~~ **Resolved 2026-12-01: a small revenge errand that turns at the boss.** Ren chases the bandits who robbed Oume, the boss turns out to be Ren's sworn brother Sota, and Sota reveals the Kagami–Kurogane feud. See §3.2.
