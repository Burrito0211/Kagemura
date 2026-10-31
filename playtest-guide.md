# Playtest Guide (Build Order step 14)

Four or five people, each playing start to finish: Spring → Summer → Autumn → Winter → Boss Arena.
The build is greybox, so you are testing combat feel and pacing, not art.

The session has two jobs, in this order:

1. **Combat feel** (spec §1, pillar 1). Does fighting feel good, and does each of the three
   weapons feel like its own weapon?
2. **The seasonal edge** (§2.6, §9). Did the player notice which weapon the season sharpened,
   and did they switch weapons anyway? If they never switch, the edge is too big. If they never
   notice it, it is too small.

---

## 1. Make the build

In Unity, run **Kagemura → Build → Playtest Build (Windows)**. The build goes to `Builds/Playtest/`.
Zip that folder and send it.

From the command line, with the editor closed:

```
"C:\Program Files\Unity\Hub\Editor\6000.3.20f1\Editor\Unity.exe" -batchmode -quit -projectPath . ^
  -executeMethod Kagemura.DevTools.PlaytestBuild.BuildWindows
```

It is a release build. The dev spawn menu (`` ` ``) does nothing in it, so a tester cannot
spawn extra enemies and spoil the data.

> Building re-saves a few URP and ProjectSettings assets (`UniversalRP.asset`,
> `ProjectSettings.asset`, `UnityConnectSettings.asset`, …). These are side effects of the
> build, not real changes. Revert them before you commit.

## 2. Run the session

- **Don't coach.** Before they start, say only: "it's a 2D action game, the controls are in the
  pause menu, think out loud." Explaining the dodge, the parry or the season banner tells you how
  well you explain things, not how well the game does.
- **Don't answer gameplay questions while they play.** Write the question down. A question is a
  finding.
- **Stay through to the boss.** If someone is stuck on one level for more than ~10 minutes, let
  them skip it, and write down where and why.
- **Get the log at the end.** It is in `PlaytestLogs/` next to the exe, one CSV per launch.
  Rename it to the tester's name or number, e.g. `tester3.csv`.

## 3. Watch for

Note the level and roughly when. Mark anything you saw more than once.

| Watch for | What it tells you |
|---|---|
| Pauses or squints at the season banner / HUD marker | Edge noticed (§2.6 rule 4) |
| Switches weapon mid-fight, not only at level start | Weapons have distinct jobs (§2.2) |
| Uses only one weapon for a whole season | Edge too strong, or the other weapons have no reason to exist there |
| Gets hit and says "that wasn't fair" / "I didn't see that" | Telegraph or readability problem |
| Mashes attack on the shielded yokai | Shielded enemy isn't teaching its lesson (§2.5) |
| Never parries, or only parries | Dodge/parry balance (§2.3: tune the parry first) |
| Never uses a special | Focus economy or the special buttons are invisible |
| Falls into pits repeatedly in Autumn | Terrain difficulty, not combat difficulty |
| Boss phase 2: notices the change | Phase tell is readable (§2.5) |

## 4. Ask afterwards

Ask in this order. The open questions come first so the specific ones don't plant answers.

1. What was the best moment? What was the most frustrating moment?
2. Which weapon did you like most? Which did you use most? (These are often different answers,
   and that's useful.)
3. Was any death unfair? Which one?
4. Did you notice anything different about the seasons, apart from the colours?
5. *(Only now)* Each season sharpened one weapon. Did you notice? Did it change what you used?
6. Did you switch weapons inside a level? Why or why not?
7. Dodge or parry: which did you rely on, and why?
8. Was there anything you didn't understand by the end?
9. On a scale of 1–5, how good did the combat feel? What would make it a 5?

## 5. Read the log

There is one row per attempt at a level. A death followed by Retry gives two rows.

| Column | Meaning |
|---|---|
| `outcome` | `cleared`, `died`, `restarted`, `quit-to-menu`, `victory` (boss killed), `closed-game` |
| `seconds` | Time actually played. Time spent paused is not counted |
| `sharpened` | The weapon this season sharpened (`none` in Winter and the arena) |
| `sword_s`, `sickle_s`, `bow_s` | Seconds with each weapon in hand |
| `switches` | Weapon switches during the attempt |
| `*_attacks` | Attacks that actually started (input blocked by cooldown isn't counted; for the bow, draws) |
| `hits_taken`, `damage_taken` | Hits that got through, and their total damage |
| `hits_avoided` | Hits dodged or dash-struck through. These are the "reads" that earn Focus |
| `dodges`, `parries`, `parry_whiffs` | Defence used |
| `slams`, `dash_strikes` | Specials fired |
| `boss_phase` | Furthest boss phase reached (0 means not the arena) |

**The §2.6 number:** in each season, divide time with the sharpened weapon by total weapon time.
Across testers:

- **Above ~85%:** the season has become a single-weapon level. Lower the edge in that level's
  `LevelData`.
- **About the same as in Winter, where nothing is sharpened:** nobody responds to the edge.
  Raise it, or make the marker easier to see.
- **In between, and testers say they noticed:** leave it.

Change these values with a `tune/` commit, and write down the playtest it came from in the body.
