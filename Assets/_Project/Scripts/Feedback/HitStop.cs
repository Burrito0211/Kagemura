using UnityEngine;

namespace Kagemura.Feedback
{
    /// <summary>
    /// Freezes the game for a few hundredths of a second when a hit lands — the single cheapest
    /// thing that makes a hit feel like it connected.
    ///
    /// It works through Time.timeScale, which the menus, the settings window and the dialogue box
    /// also use to pause. They all pause the same way: save the current scale, set 0, put the saved
    /// value back on close. Everything below exists so the two never fight:
    ///   - A stop never starts from a scale it didn't set, so it can't capture a pause and then
    ///     "restore" the game to full speed behind an open menu.
    ///   - A menu opened mid-stop saves the stop's scale and hands it back on close; the stop then
    ///     finishes what it had left and only then returns the game to 1.
    /// </summary>
    public class HitStop : MonoBehaviour
    {
        // Not 0. A menu opening mid-stop saves this and restores it on close; were it 0, a frozen
        // game and a paused one would look identical and the stop could never tell which it was
        // looking at — the game would stay frozen after the menu closed.
        private const float FrozenScale = 0.02f;

        private float _remaining;

        /// <summary>Freeze for this many real seconds. Never shortens a stop already running.</summary>
        public void Freeze(float seconds)
        {
            if (seconds <= 0f) return;
            if (Time.timeScale != 1f && Time.timeScale != FrozenScale) return;

            _remaining = Mathf.Max(_remaining, seconds);
            Time.timeScale = FrozenScale;
        }

        /// <summary>End any stop now. Called on scene load, where a stop has nothing left to say.</summary>
        public void Clear()
        {
            _remaining = 0f;
            if (Time.timeScale == FrozenScale) Time.timeScale = 1f;
        }

        private void Update()
        {
            if (_remaining <= 0f) return;

            // A menu paused the game mid-stop. Keep the rest of the stop for when it closes.
            if (Time.timeScale <= 0f) return;

            _remaining -= Time.unscaledDeltaTime;
            if (_remaining > 0f) return;

            Clear();
        }
    }
}
