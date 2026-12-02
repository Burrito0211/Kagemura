using Kagemura.Enemies;
using UnityEngine;

namespace Kagemura.Art
{
    /// <summary>
    /// Idle or moving, plus the boss's phase-2 set. Enemies tell their attacks with colour —
    /// the wind-up tint, the shielded guard states — and that stays exactly as it was: this only
    /// swaps the sprite under the tint, so every tell from greybox still reads.
    ///
    /// Sits on the enemy root; the renderer is the Body child EnemyFactory builds.
    /// </summary>
    public class EnemyAnimator : MonoBehaviour
    {
        [SerializeField] private CharacterArt art;
        [SerializeField] private float moveThreshold = 0.2f;

        private SpriteRenderer _renderer;
        private Rigidbody2D _rb;
        private BossController _boss;
        private float _clock;

        public void SetArt(CharacterArt value) => art = value;

        private void Awake()
        {
            _renderer = GetComponentInChildren<SpriteRenderer>();
            _rb = GetComponent<Rigidbody2D>();
            _boss = GetComponent<BossController>();

            // Desynchronise a row of identical yokai so they don't breathe in unison.
            _clock = Random.value * 2f;
        }

        private void Update()
        {
            if (art == null || _renderer == null) return;
            _clock += Time.deltaTime;

            bool phase2 = _boss != null && _boss.Phase >= 2 && art.phase2Idle != null && art.phase2Idle.Length > 0;
            var idle = phase2 ? art.phase2Idle : art.idle;
            var move = phase2 && art.phase2Move != null && art.phase2Move.Length > 0 ? art.phase2Move : art.move;

            bool moving = _rb != null && Mathf.Abs(_rb.linearVelocity.x) > moveThreshold
                          && move != null && move.Length > 0;

            var frame = moving ? CharacterArt.Frame(move, _clock, art.moveFps)
                               : CharacterArt.Frame(idle, _clock, art.idleFps);
            if (frame != null && _renderer.sprite != frame) _renderer.sprite = frame;
        }
    }
}
