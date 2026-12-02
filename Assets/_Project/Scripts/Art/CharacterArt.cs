using UnityEngine;

namespace Kagemura.Art
{
    /// <summary>
    /// One character's frames (spec §4, pixel art). Data only: the animators read it, and
    /// LevelDressing fills it from the sprites Tools/pixelart/generate.py writes.
    ///
    /// One shape for every character rather than a type per character, because they all need
    /// the same thing — "what does it look like standing, moving, in the air" — and a field a
    /// character doesn't use simply stays empty. The animators fall back down the list
    /// (attack → idle, fall → jump → idle), so a half-filled set still draws something.
    ///
    /// Frame counts are whatever generate.py drew; nothing here assumes a length.
    /// </summary>
    [CreateAssetMenu(fileName = "CharacterArt", menuName = "Kagemura/Character Art")]
    public class CharacterArt : ScriptableObject
    {
        [Header("Ground")]
        public Sprite[] idle;
        public Sprite[] move;
        [Min(0.1f)] public float idleFps = 3f;
        [Min(0.1f)] public float moveFps = 10f;

        [Header("Air and dodge (player)")]
        public Sprite[] jump;
        public Sprite[] fall;
        public Sprite[] dodge;
        [Min(0.1f)] public float airFps = 6f;
        [Min(0.1f)] public float dodgeFps = 16f;

        [Header("Attacks (player)")]
        [Tooltip("Wind-up then cut. Played across the attack pose time on each swing.")]
        public Sprite[] swordAttack;
        public Sprite[] sickleAttack;
        [Tooltip("Nock to full draw. The frame follows how far the bow is drawn.")]
        public Sprite[] bowDraw;

        [Header("Boss phase 2")]
        [Tooltip("Swapped in when the boss enters phase 2 — the mask breaking is the phase tell " +
                 "(spec §2.5) and the story's reveal (§3.2) in one image.")]
        public Sprite[] phase2Idle;
        public Sprite[] phase2Move;

        public static bool Has(Sprite[] frames) => frames != null && frames.Length > 0;

        /// <summary>The frame for a 0-1 progress through a one-shot clip.</summary>
        public static Sprite At(Sprite[] frames, float progress)
        {
            if (!Has(frames)) return null;
            int i = Mathf.Clamp(Mathf.FloorToInt(progress * frames.Length), 0, frames.Length - 1);
            return frames[i];
        }

        public static Sprite Frame(Sprite[] frames, float time, float fps)
        {
            if (frames == null || frames.Length == 0) return null;
            int i = Mathf.FloorToInt(time * fps) % frames.Length;
            return frames[i < 0 ? 0 : i];
        }
    }
}
