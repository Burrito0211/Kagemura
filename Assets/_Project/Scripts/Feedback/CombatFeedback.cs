using Kagemura.CameraRig;
using Kagemura.Enemies;
using Kagemura.Player;
using Kagemura.Systems;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Kagemura.Feedback
{
    /// <summary>
    /// Build Order step 15, juice: hit-stop, screen shake and impact shards for every hit, kill,
    /// block, parry and dodge in the game.
    ///
    /// Listens to Health's game-wide events rather than to each body, because enemies come and
    /// go mid-level (the dev spawn menu builds them at runtime) and a subscription per enemy is a
    /// thing every spawner would have to remember. Nothing in the game references this: it is
    /// created at startup and survives scene loads, like PlaytestLog, so deleting the folder takes
    /// the juice out and changes nothing else.
    ///
    /// Every number is here, in one place, because the feel of a hit is all three effects at once.
    /// Tuned one at a time in separate files, a shake ends up drowning the stop it was meant to
    /// sell. Changes to them are tune/ commits.
    /// </summary>
    public class CombatFeedback : MonoBehaviour
    {
        // --- Player hits an enemy. Scaled by damage, so a sickle flurry ticks and a slam lands.
        // At these numbers: sickle 7 -> 0.03s, sword 20 -> 0.05s, bow 34 -> 0.07s, slam 45 -> 0.09s.
        private const float HitStopPerDamage = 0.002f;
        private const float MinHitStop = 0.03f;
        private const float MaxHitStop = 0.09f;
        private const float HitShakePerDamage = 0.012f;
        private const float MaxHitShake = 0.55f;

        // --- An enemy dies. Added on top of the killing blow's own stop, which it outlasts.
        private const float KillStop = 0.1f;
        private const float KillShake = 0.4f;
        private const float BossDeathStop = 0.35f;
        private const float BossDeathShake = 1f;
        private const float BossPhaseStop = 0.15f;
        private const float BossPhaseShake = 0.7f;

        // --- The player is hit. Heavier than dealing a hit: getting hurt should be unmistakable.
        private const float PlayerHitStop = 0.08f;
        private const float PlayerHitShake = 0.5f;
        private const float PlayerDeathStop = 0.25f;
        private const float PlayerDeathShake = 0.8f;

        // --- Defence.
        private const float ParryStop = 0.12f;      // the longest stop the player can earn: it's the greedy read
        private const float ParryShake = 0.3f;
        private const float BlockStop = 0.03f;      // a guard refused the hit — it connected, and did nothing

        // --- Palette (spec §4): parchment for the player's blows, vermillion for the player's blood.
        private static readonly Color Parchment = new Color(0.96f, 0.92f, 0.80f);
        private static readonly Color Vermillion = new Color(0.89f, 0.26f, 0.20f);
        private static readonly Color CurseMark = new Color(0.55f, 0.08f, 0.14f);   // sickle bleed (§1.1)
        private static readonly Color Steel = new Color(0.70f, 0.74f, 0.80f);
        private static readonly Color ParryGold = new Color(1f, 0.85f, 0.45f);
        private static readonly Color DodgeWisp = new Color(0.60f, 0.72f, 1f, 0.8f);

        private HitStop _stop;
        private ImpactBurst _burst;
        private CameraFollow _camera;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Bootstrap()
        {
            var go = new GameObject("[CombatFeedback]");
            DontDestroyOnLoad(go);
            go.AddComponent<CombatFeedback>();
        }

        private void Awake()
        {
            _stop = gameObject.AddComponent<HitStop>();
            _burst = gameObject.AddComponent<ImpactBurst>();

            Health.AnyDamaged += HandleDamaged;
            Health.AnyDamageAvoided += HandleDamageAvoided;
            Health.AnyDied += HandleDied;

            // Here rather than OnEnable, as in PlaytestLog: BeforeSceneLoad runs before the first
            // scene's sceneLoaded, and that first scene has to be caught too.
            SceneManager.sceneLoaded += HandleSceneLoaded;
        }

        private void OnDestroy()
        {
            Health.AnyDamaged -= HandleDamaged;
            Health.AnyDamageAvoided -= HandleDamageAvoided;
            Health.AnyDied -= HandleDied;
            SceneManager.sceneLoaded -= HandleSceneLoaded;
        }

        private void HandleSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            if (mode != LoadSceneMode.Single) return;

            _stop.Clear();
            _burst.Clear();
            _camera = null;

            // The boss is destroyed with its scene, so this subscription never needs undoing.
            var boss = FindFirstObjectByType<BossController>();
            if (boss != null)
                boss.OnPhaseChanged += phase => HandleBossPhase(boss, phase);
        }

        private void HandleDamaged(Health victim, DamageInfo info)
        {
            Vector2 at = PointOf(victim, info);

            if (IsPlayer(victim))
            {
                _stop.Freeze(PlayerHitStop);
                Shake(PlayerHitShake);
                _burst.Emit(at, info.KnockbackDir, Vermillion, 8, 7f, 0.14f);
                return;
            }

            // A bleed tick is a curse-mark pulsing, not a blow. No stop and no shake: at one tick
            // every half second they would make the sickle feel like it was stuttering.
            if (info.IgnoresStagger)
            {
                _burst.Emit(victim.transform.position, Vector2.up, CurseMark, 3, 3f, 0.1f);
                return;
            }

            _stop.Freeze(Mathf.Clamp(info.Amount * HitStopPerDamage, MinHitStop, MaxHitStop));
            Shake(Mathf.Min(info.Amount * HitShakePerDamage, MaxHitShake));
            _burst.Emit(at, info.KnockbackDir, Parchment, 6, 8f, 0.12f);
        }

        private void HandleDamageAvoided(Health victim, DamageInfo info)
        {
            Vector2 at = PointOf(victim, info);

            if (IsPlayer(victim))
            {
                // Checked before the dodge: the parry window is held i-frames too. It is still
                // open here — the parry's own handler has already run and closes it next frame.
                if (victim.TryGetComponent<ParryController>(out var parry) && parry.IsParrying)
                {
                    // Just in front of the player, toward the attacker. Not the midpoint: a parried
                    // archer's bolt would put the spark halfway across the screen.
                    Vector2 self = victim.transform.position;
                    Vector2 clash = info.Source != null
                        ? self + ((Vector2)info.Source.transform.position - self).normalized * 0.6f
                        : at;

                    _stop.Freeze(ParryStop);
                    Shake(ParryShake);
                    _burst.Emit(clash, Vector2.zero, ParryGold, 12, 9f, 0.13f);
                    return;
                }

                // A read the player made — dodge or dash-strike. No stop: the dodge is about tempo,
                // and freezing the game would take the moment away from the player who earned it.
                // The free i-frames after taking a hit show nothing; nobody did anything.
                if (victim.IsInvulnerableFromAbility)
                    _burst.Emit(victim.transform.position, Vector2.zero, DodgeWisp, 5, 4f, 0.1f);
                return;
            }

            // An enemy refused the hit — the shielded yokai's guard. The short stop says the blow
            // connected; the steel spray, thrown back at the player, says it did nothing.
            _stop.Freeze(BlockStop);
            _burst.Emit(at, -info.KnockbackDir, Steel, 5, 6f, 0.1f);
        }

        private void HandleDied(Health victim)
        {
            Vector2 at = victim.transform.position;

            if (IsPlayer(victim))
            {
                _stop.Freeze(PlayerDeathStop);
                Shake(PlayerDeathShake);
                _burst.Emit(at, Vector2.zero, Vermillion, 16, 9f, 0.16f);
                return;
            }

            if (victim.TryGetComponent<BossController>(out _))
            {
                _stop.Freeze(BossDeathStop);
                Shake(BossDeathShake);
                _burst.Emit(at, Vector2.zero, Parchment, 40, 13f, 0.2f);
                return;
            }

            _stop.Freeze(KillStop);
            Shake(KillShake);
            _burst.Emit(at, Vector2.zero, Parchment, 14, 9f, 0.14f);
        }

        /// <summary>Phase 2's tell (spec §2.5) — a jolt alongside the colour change.</summary>
        private void HandleBossPhase(BossController boss, int phase)
        {
            if (phase <= 1 || boss == null) return;

            _stop.Freeze(BossPhaseStop);
            Shake(BossPhaseShake);
            _burst.Emit(boss.transform.position, Vector2.zero, Vermillion, 24, 11f, 0.18f);
        }

        private void Shake(float strength)
        {
            if (_camera == null)
            {
                var main = Camera.main;
                if (main != null) main.TryGetComponent(out _camera);
            }

            if (_camera != null) _camera.Shake(strength);
        }

        private static bool IsPlayer(Health health) => health.TryGetComponent<PlayerController>(out _);

        /// <summary>Where the hit landed, or the body's centre for hits that don't say.</summary>
        private static Vector2 PointOf(Health victim, in DamageInfo info) =>
            info.HitPoint != Vector2.zero ? info.HitPoint : (Vector2)victim.transform.position;
    }
}
