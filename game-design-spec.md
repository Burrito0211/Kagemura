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

> **STATUS — DEFERRED 2026-07-31. Do not pick this up unless explicitly asked.**
>
> **Deferred, not cut.** The story stays in the design; only the authoring work is postponed.
>
> What exists: the whole delivery system — `DialogueData`, `DialogueTrigger`, `DialogueUI`
> (commit `96b7590`). It works and needs no further code.
>
> What does not exist: any content. There are zero `DialogueData` assets in the project and
> zero `DialogueTrigger` instances in any scene, so every beat is currently a no-op.
>
> Why deferred: blocked on the protagonist's motivation (§9), which is undecided — beats
> can't be written before the thing they reveal exists. §3.2 also recommends placing beats
> after combat pacing is known, and the levels (Build Order step 9) aren't built yet.
>
> To resume: decide the motivation in §9, author `DialogueData` assets, drop
> `DialogueTrigger` components into the level scenes. No new scripts required.

- Short, linear narrative following a masked ronin traveling through yokai-corrupted land across the four seasons, driven by a personal motivation (revenge, redemption, or seeking someone lost) revealed gradually.
- Structure: opening hook (why the ronin is on this path) → 1–2 mid-game story beats (one per season transition, revealing more of the motivation/backstory) → ending resolved at the boss fight.
- Delivered via short dialogue/text boxes or environmental storytelling — avoid heavy cutscene production cost.
- Recommend: define exact story beats **after** core combat is prototyped, so narrative moments can be placed at natural gameplay pacing breaks (after a hard fight, before a boss, etc.)

### 3.3 3D Background Elements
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
9. **Level greybox → art pass**, level by level. — **Greybox done 2026-08-01** (four seasons + arena, playable start to boss; see §3.1). **Art pass outstanding** and blocked on the sprite-medium question in §9 — there is no 2D art to pass with yet.
10. **3D background layer system.**
11. **Boss fight (2 phases).**
12. ~~**Story/dialogue integration.**~~ — **DEFERRED 2026-07-31, skip this step.** System is built; content is unwritten and blocked on §9's motivation question. Full note in §3.2.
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
- Resource system for bow/specials: shared "Focus" meter, or separate stamina/mana?
- How large is the seasonal weapon edge (§2.6)? Starts at ~+20%. The number that matters is not the damage — it is whether a playtester still switches weapons inside a season. Too big and the level becomes single-weapon; too small and nobody notices. Only a playtest answers it.
- Story delivery: text boxes, voice-lite (grunts/sfx + text), or full dialogue UI with portraits?
- Art medium for 2D sprites: pixel art vs. hand-drawn/vector — both can support the ukiyo-e direction, but affect workload differently (pixel art may be faster solo; vector/flat-shaded may match the woodblock look more directly).
- Final title: confirm "Hazakura" or one of the listed alternates.
- Exact protagonist backstory/motivation (revenge vs. redemption vs. searching for someone) — needed before writing story beats. **This is what Build Order step 12 is blocked on (deferred 2026-07-31, see §3.2); answering it is what unblocks it.**
