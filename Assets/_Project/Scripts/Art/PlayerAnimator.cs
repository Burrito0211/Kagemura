using Kagemura.Player;
using Kagemura.Player.Specials;
using Kagemura.Player.Weapons;
using UnityEngine;

namespace Kagemura.Art
{
    /// <summary>
    /// Picks Ren's frame from what the player is already doing. Reads gameplay state, never
    /// writes it — no gameplay script knows this exists, so the art can be swapped or removed
    /// without touching combat.
    ///
    /// Only the sprite is touched. The colour stays with the scripts that already own it (the
    /// dodge's i-frame tint, the parry flash, the hit flash), and facing stays with the root's
    /// scale flip in PlayerController — the frames are drawn facing right.
    ///
    /// Scaled time on purpose: hit-stop freezes the pose with everything else, which is half
    /// of why a hit-stop reads as impact.
    /// </summary>
    [RequireComponent(typeof(SpriteRenderer))]
    public class PlayerAnimator : MonoBehaviour
    {
        [SerializeField] private CharacterArt art;

        [Tooltip("How long a swing's pose is held. Short — the pose is a read, not a lock.")]
        [SerializeField] private float attackPoseTime = 0.26f;
        [Tooltip("Horizontal speed above which Ren counts as running.")]
        [SerializeField] private float runThreshold = 0.5f;

        private SpriteRenderer _renderer;
        private Rigidbody2D _rb;
        private PlayerController _player;
        private PlayerCombat _combat;
        private DodgeController _dodge;
        private SpecialAbility[] _specials;
        private WeaponBase[] _weapons;

        private float _clock;
        private float _attackStarted = -10f;
        private float _dodgeStarted;
        private bool _wasDodging;
        private WeaponBase _attackWeapon;

        public void SetArt(CharacterArt value) => art = value;

        private void Awake()
        {
            _renderer = GetComponent<SpriteRenderer>();
            _rb = GetComponent<Rigidbody2D>();
            _player = GetComponent<PlayerController>();
            _combat = GetComponent<PlayerCombat>();
            _dodge = GetComponent<DodgeController>();
            _specials = GetComponents<SpecialAbility>();
            _weapons = GetComponents<WeaponBase>();
        }

        private void OnEnable()
        {
            if (_weapons == null) return;
            foreach (var w in _weapons) w.OnAttackStarted += HandleAttack(w);
        }

        private void OnDisable()
        {
            if (_weapons == null) return;
            foreach (var w in _weapons) w.OnAttackStarted -= HandleAttack(w);
        }

        // One cached handler per weapon, so the unsubscribe removes the same delegate.
        private System.Collections.Generic.Dictionary<WeaponBase, System.Action> _handlers;

        private System.Action HandleAttack(WeaponBase weapon)
        {
            _handlers ??= new System.Collections.Generic.Dictionary<WeaponBase, System.Action>();
            if (!_handlers.TryGetValue(weapon, out var handler))
            {
                handler = () => { _attackStarted = Time.time; _attackWeapon = weapon; };
                _handlers[weapon] = handler;
            }
            return handler;
        }

        private void Update()
        {
            if (art == null) return;

            _clock += Time.deltaTime;
            var frame = Pick();
            if (frame != null && _renderer.sprite != frame) _renderer.sprite = frame;
        }

        private Sprite Pick()
        {
            bool dodging = _dodge != null && _dodge.IsDodging;
            if (dodging && !_wasDodging) _dodgeStarted = Time.time;
            _wasDodging = dodging;
            if (dodging && CharacterArt.Has(art.dodge))
                return OneShot(art.dodge, Time.time - _dodgeStarted, art.dodgeFps);

            if (_specials != null)
            {
                foreach (var special in _specials)
                {
                    if (!special.IsRunning) continue;
                    if (special is DashStrikeSpecial)
                        return Or(CharacterArt.At(art.swordAttack, 0.4f), Last(art.dodge));
                    if (special is SlamSpecial)
                        return Or(Last(art.fall), Last(art.jump));
                }
            }

            // The bow's frame follows how far it is drawn: nock, half, full.
            var current = _combat != null ? _combat.CurrentWeapon : null;
            if (current is BowWeapon bow && bow.DrawProgress > 0f && CharacterArt.Has(art.bowDraw))
                return CharacterArt.At(art.bowDraw, bow.DrawProgress);

            float sinceAttack = Time.time - _attackStarted;
            if (sinceAttack < attackPoseTime && _attackWeapon != null)
            {
                var frames = _attackWeapon is BowWeapon ? null
                           : _attackWeapon is SickleWeapon ? art.sickleAttack
                           : art.swordAttack;
                if (_attackWeapon is BowWeapon && CharacterArt.Has(art.bowDraw)) return Last(art.bowDraw);
                if (CharacterArt.Has(frames)) return CharacterArt.At(frames, sinceAttack / attackPoseTime);
            }

            bool grounded = _player == null || _player.IsGrounded;
            Vector2 v = _rb != null ? _rb.linearVelocity : Vector2.zero;

            if (!grounded)
            {
                if (v.y > 0.5f && CharacterArt.Has(art.jump)) return CharacterArt.Frame(art.jump, _clock, art.airFps);
                if (CharacterArt.Has(art.fall)) return CharacterArt.Frame(art.fall, _clock, art.airFps);
                if (CharacterArt.Has(art.jump)) return Last(art.jump);
            }
            else if (Mathf.Abs(v.x) > runThreshold && CharacterArt.Has(art.move))
            {
                return CharacterArt.Frame(art.move, _clock, art.moveFps);
            }

            return CharacterArt.Frame(art.idle, _clock, art.idleFps);
        }

        /// <summary>Play once at fps from the start, then hold the last frame.</summary>
        private static Sprite OneShot(Sprite[] frames, float elapsed, float fps) =>
            frames[Mathf.Clamp(Mathf.FloorToInt(elapsed * fps), 0, frames.Length - 1)];

        // Unity objects compare to null through their own operator; ?? skips it.
        private static Sprite Or(Sprite a, Sprite b) => a != null ? a : b;

        private static Sprite Last(Sprite[] frames) =>
            frames != null && frames.Length > 0 ? frames[frames.Length - 1] : null;
    }
}
