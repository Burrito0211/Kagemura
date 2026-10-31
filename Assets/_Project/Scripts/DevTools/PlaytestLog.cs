using System;
using System.Globalization;
using System.IO;
using System.Text;
using Kagemura.Enemies;
using Kagemura.Player;
using Kagemura.Player.Specials;
using Kagemura.Player.Weapons;
using Kagemura.Systems;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Kagemura.DevTools
{
    /// <summary>
    /// Build Order step 14: writes one CSV row per level attempt, so a playtest leaves numbers
    /// behind as well as impressions.
    ///
    /// Exists for the question the seasonal edge (spec §2.6, §9) cannot answer any other way:
    /// does a player still switch weapons inside a season? Asked afterwards, people remember the
    /// weapon they liked, not the one they held; the time-per-weapon columns say what actually
    /// happened. The rest — deaths, damage taken, dodges, parries, specials — is the cheap half of
    /// "does combat feel good", the part that shows up as a count.
    ///
    /// Builds only. Editor play sessions are tuning, not testing, and would bury the real runs.
    /// It is created from nothing at startup and survives scene loads, so no scene needs it
    /// placed and nothing in the game references it — delete the file and the game is unchanged.
    ///
    /// Each row is appended the moment its attempt ends, so a crash or a closed window costs the
    /// attempt in progress and nothing before it.
    /// </summary>
    public class PlaytestLog : MonoBehaviour
    {
        private const string Header =
            "attempt,scene,outcome,seconds,sharpened,sword_s,sickle_s,bow_s,switches," +
            "sword_attacks,sickle_attacks,bow_attacks,hits_taken,damage_taken,hits_avoided," +
            "dodges,parries,parry_whiffs,slams,dash_strikes,boss_phase,ended_at";

        private const int Sword = 0, Sickle = 1, Bow = 2;

        /// <summary>Everything counted during one load of one level.</summary>
        private class Attempt
        {
            public string Scene;
            public string Outcome;          // set by an event, or decided when the attempt ends
            public string Sharpened = "none";
            public float Seconds;
            public readonly float[] WeaponSeconds = new float[3];
            public readonly int[] WeaponAttacks = new int[3];
            public int Switches, HitsTaken, DamageTaken, HitsAvoided;
            public int Dodges, Parries, ParryWhiffs, Slams, DashStrikes, BossPhase;
        }

        private string _path;
        private int _attemptNumber;
        private Attempt _current;
        private PlayerCombat _combat;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Bootstrap()
        {
            if (Application.isEditor) return;

            var go = new GameObject("[PlaytestLog]");
            DontDestroyOnLoad(go);
            go.AddComponent<PlaytestLog>();
        }

        private void Awake()
        {
            _path = ResolvePath();
            if (_path != null) Debug.Log($"[PlaytestLog] Writing to {_path}");

            // Subscribed here rather than in OnEnable: BeforeSceneLoad runs before the first
            // scene's sceneLoaded, and that first scene has to be caught too.
            SceneManager.sceneLoaded += HandleSceneLoaded;
        }

        private void OnDestroy() => SceneManager.sceneLoaded -= HandleSceneLoaded;

        private void OnApplicationQuit() => Finish("closed-game", null);

        private void Update()
        {
            if (_current == null) return;

            // Scaled time, so a paused game or an open menu is not counted as time with a weapon.
            float dt = Time.deltaTime;
            _current.Seconds += dt;

            if (_combat != null && _combat.CurrentWeapon != null)
            {
                int slot = Slot(_combat.CurrentWeapon);
                if (slot >= 0) _current.WeaponSeconds[slot] += dt;
            }
        }

        private void HandleSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            if (mode != LoadSceneMode.Single) return;

            // The previous attempt ends here rather than on unload, because only now is the next
            // scene known — and that is what tells a restart from a clear.
            Finish(null, scene.name);
            Begin(scene);
        }

        /// <summary>
        /// Start counting, if this scene has a player in it. Runs after every Awake in the scene,
        /// so the seasonal edge has already been applied and the specials have found their slots.
        /// </summary>
        private void Begin(Scene scene)
        {
            _combat = FindFirstObjectByType<PlayerCombat>();
            if (_combat == null) return;   // the main menu

            var attempt = new Attempt { Scene = scene.name };
            _current = attempt;

            // Every handler captures this attempt, not _current. The player and the level are
            // destroyed with the scene, so these subscriptions never need undoing — and a late
            // event from a dying scene cannot land in the next level's row.
            _combat.OnWeaponChanged += _ => attempt.Switches++;

            foreach (var weapon in _combat.GetComponents<WeaponBase>())
            {
                int slot = Slot(weapon);
                if (slot < 0) continue;

                weapon.OnAttackStarted += () => attempt.WeaponAttacks[slot]++;
                if (weapon.IsSharpened) attempt.Sharpened = SlotName(slot);
            }

            if (_combat.TryGetComponent<Health>(out var health))
            {
                health.OnDamaged += info =>
                {
                    attempt.HitsTaken++;
                    attempt.DamageTaken += info.Amount;
                };

                // Only hits an ability held off — a dodge or a dash-strike — not the free post-hit
                // window, which is not a read the player made.
                health.OnDamageAvoided += _ =>
                {
                    if (health.IsInvulnerableFromAbility) attempt.HitsAvoided++;
                };

                health.OnDied += () => attempt.Outcome ??= "died";
            }

            if (_combat.TryGetComponent<DodgeController>(out var dodge))
                dodge.OnDodgeStarted += _ => attempt.Dodges++;

            if (_combat.TryGetComponent<ParryController>(out var parry))
            {
                parry.OnParrySuccess += _ => attempt.Parries++;
                parry.OnParryFailed += () => attempt.ParryWhiffs++;
            }

            if (_combat.TryGetComponent<PlayerSpecials>(out var specials))
            {
                if (specials.Burst != null) specials.Burst.OnUsed += () => attempt.Slams++;
                if (specials.Mobility != null) specials.Mobility.OnUsed += () => attempt.DashStrikes++;
            }

            var boss = FindFirstObjectByType<BossController>();
            if (boss != null)
            {
                attempt.BossPhase = 1;
                boss.OnPhaseChanged += phase => attempt.BossPhase = phase;

                if (boss.TryGetComponent<Health>(out var bossHealth))
                    bossHealth.OnDied += () => attempt.Outcome ??= "victory";
            }
        }

        /// <summary>
        /// Close the attempt in progress and append its row. An outcome an event already set —
        /// died, victory — wins; first one only, so a traded killing blow is not rewritten.
        /// </summary>
        private void Finish(string forcedOutcome, string nextScene)
        {
            var attempt = _current;
            if (attempt == null) return;

            _current = null;
            _combat = null;

            attempt.Outcome ??= forcedOutcome ?? DecideOutcome(attempt.Scene, nextScene);
            Append(attempt);
        }

        private static string DecideOutcome(string scene, string nextScene)
        {
            if (nextScene == scene) return "restarted";
            if (nextScene == UI.SceneRoutes.DefaultMainMenu) return "quit-to-menu";
            return "cleared";
        }

        private void Append(Attempt a)
        {
            if (_path == null) return;

            _attemptNumber++;
            var c = CultureInfo.InvariantCulture;
            var row = new StringBuilder()
                .Append(_attemptNumber).Append(',')
                .Append(Csv(a.Scene)).Append(',')
                .Append(a.Outcome).Append(',')
                .Append(a.Seconds.ToString("0.0", c)).Append(',')
                .Append(a.Sharpened).Append(',')
                .Append(a.WeaponSeconds[Sword].ToString("0.0", c)).Append(',')
                .Append(a.WeaponSeconds[Sickle].ToString("0.0", c)).Append(',')
                .Append(a.WeaponSeconds[Bow].ToString("0.0", c)).Append(',')
                .Append(a.Switches).Append(',')
                .Append(a.WeaponAttacks[Sword]).Append(',')
                .Append(a.WeaponAttacks[Sickle]).Append(',')
                .Append(a.WeaponAttacks[Bow]).Append(',')
                .Append(a.HitsTaken).Append(',')
                .Append(a.DamageTaken).Append(',')
                .Append(a.HitsAvoided).Append(',')
                .Append(a.Dodges).Append(',')
                .Append(a.Parries).Append(',')
                .Append(a.ParryWhiffs).Append(',')
                .Append(a.Slams).Append(',')
                .Append(a.DashStrikes).Append(',')
                .Append(a.BossPhase).Append(',')
                .Append(DateTime.Now.ToString("HH:mm:ss", c))
                .AppendLine();

            try
            {
                File.AppendAllText(_path, row.ToString());
            }
            catch (Exception e)
            {
                // Never let the log take the game down with it; a lost row is a lost row.
                Debug.LogWarning($"[PlaytestLog] Could not write {_path}: {e.Message}");
            }
        }

        /// <summary>
        /// Next to the executable when that folder is writable, because "send me the PlaytestLogs
        /// folder beside the game" is an instruction a tester can follow and a path under
        /// AppData\LocalLow is not. Falls back to persistentDataPath for a build installed
        /// somewhere read-only.
        /// </summary>
        private static string ResolvePath()
        {
            string file = $"session_{DateTime.Now:yyyy-MM-dd_HH-mm-ss}.csv";

            foreach (string root in new[]
                     {
                         Path.GetDirectoryName(Application.dataPath),
                         Application.persistentDataPath
                     })
            {
                if (string.IsNullOrEmpty(root)) continue;

                try
                {
                    string dir = Path.Combine(root, "PlaytestLogs");
                    Directory.CreateDirectory(dir);

                    string path = Path.Combine(dir, file);
                    File.WriteAllText(path, Header + Environment.NewLine);
                    return path;
                }
                catch (Exception)
                {
                    // Try the next root.
                }
            }

            Debug.LogWarning("[PlaytestLog] No writable folder found; this session is not logged.");
            return null;
        }

        private static int Slot(WeaponBase weapon) => weapon switch
        {
            SwordWeapon => Sword,
            SickleWeapon => Sickle,
            BowWeapon => Bow,
            _ => -1
        };

        private static string SlotName(int slot) => slot switch
        {
            Sword => "sword",
            Sickle => "sickle",
            Bow => "bow",
            _ => "none"
        };

        // Scene names have spaces but, so far, no commas. Quoted anyway so one rename can't
        // shift every column after it.
        private static string Csv(string value) => "\"" + value.Replace("\"", "\"\"") + "\"";
    }
}
