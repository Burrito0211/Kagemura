using Kagemura.Enemies;
using UnityEngine;

namespace Kagemura.Narrative
{
    /// <summary>
    /// The story beat that belongs to the boss's phase change (spec §3.2): the red mask breaks,
    /// and the bandit chief turns out to be Sota.
    ///
    /// Polls the phase rather than subscribing to BossController.OnPhaseChanged, because that
    /// event fires at the END of the phase turn and the reveal belongs at its start — the moment
    /// the art swaps to the broken mask. Holds off while anything has the game fully paused, so
    /// it never opens on top of the pause menu; a hit-stop in progress is fine, because the
    /// dialogue box and the hit-stop already agree on how to share Time.timeScale.
    /// </summary>
    public class BossStoryBeats : MonoBehaviour
    {
        [SerializeField] private BossController boss;
        [SerializeField] private DialogueData phaseTwoBeat;

        private bool _played;

        public void Configure(BossController target, DialogueData beat)
        {
            boss = target;
            phaseTwoBeat = beat;
        }

        private void Awake()
        {
            if (boss == null) boss = FindFirstObjectByType<BossController>();
        }

        private void Update()
        {
            if (_played || boss == null || phaseTwoBeat == null) return;
            if (boss.Phase < 2 || Time.timeScale <= 0f) return;

            var ui = DialogueUI.Instance;
            if (ui == null || ui.IsPlaying) return;

            ui.Play(phaseTwoBeat);
            _played = true;
        }
    }
}
