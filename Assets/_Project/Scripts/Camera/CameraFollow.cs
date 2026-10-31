using UnityEngine;

namespace Kagemura.CameraRig
{
    /// <summary>
    /// Build Order step 1: smooth camera follow for 2D side-scrolling.
    /// Uses SmoothDamp for a non-jerky follow with a configurable offset.
    /// Vertical follow can be softened/disabled so small hops don't jitter the frame.
    ///
    /// Step 15 adds screen shake on top. The shake is layered over the followed position rather
    /// than written into it: SmoothDamp reads the camera's last position, so a shake folded in
    /// there would be chased and smoothed, and the camera would drift after every hit.
    /// </summary>
    public class CameraFollow : MonoBehaviour
    {
        [Header("Target")]
        [SerializeField] private Transform target;

        [Header("Framing")]
        [Tooltip("World-space offset from the target. Z should stay negative for a 2D camera.")]
        [SerializeField] private Vector3 offset = new Vector3(0f, 1.5f, -10f);

        [Header("Smoothing")]
        [Tooltip("Approx time (seconds) to reach the target. Lower = tighter follow.")]
        [SerializeField] private float smoothTime = 0.15f;

        [Tooltip("If off, the camera holds a fixed Y and only tracks horizontally.")]
        [SerializeField] private bool followVertical = true;
        [Tooltip("Fixed Y used when 'Follow Vertical' is off.")]
        [SerializeField] private float fixedY = 0f;

        [Header("Shake")]
        [Tooltip("How far the camera moves at full-strength shake, in world units.")]
        [SerializeField] private float maxShakeOffset = 0.4f;
        [Tooltip("Shake strength lost per second. At 2, a full-strength shake is gone in half a second.")]
        [SerializeField] private float shakeDecay = 2f;
        [Tooltip("How fast the shake wobbles. Higher reads as a sharp impact, lower as a rumble.")]
        [SerializeField] private float shakeFrequency = 28f;

        private Vector3 _velocity;
        private Vector3 _followPosition;
        private float _shake;
        private float _noiseSeed;
        private Vector3 _shakeOffset;

        private void Awake()
        {
            _followPosition = transform.position;
            _noiseSeed = Random.value * 100f;
        }

        private void LateUpdate()
        {
            if (target == null) return;

            Vector3 desired = target.position + offset;
            if (!followVertical)
                desired.y = fixedY + offset.y;

            _followPosition = Vector3.SmoothDamp(_followPosition, desired, ref _velocity, smoothTime);
            transform.position = _followPosition + UpdateShake();
        }

        /// <summary>Assign the follow target at runtime (e.g., after spawning the player).</summary>
        public void SetTarget(Transform newTarget) => target = newTarget;

        /// <summary>
        /// Shake the camera, 0 to 1. A weaker shake arriving during a stronger one is absorbed
        /// rather than added, so a flurry of sickle hits can't stack into an earthquake.
        /// </summary>
        public void Shake(float strength)
        {
            _shake = Mathf.Clamp01(Mathf.Max(_shake, strength));
        }

        private Vector3 UpdateShake()
        {
            if (_shake <= 0f) return Vector3.zero;

            // Paused: hold the frame where it is rather than jittering behind a menu.
            if (Time.timeScale <= 0f) return _shakeOffset;

            // Unscaled, so the shake plays through a hit-stop instead of freezing with it — the
            // stop is the hit landing, the shake is the hit's weight, and they should overlap.
            _shake = Mathf.Max(0f, _shake - shakeDecay * Time.unscaledDeltaTime);

            float amount = _shake * maxShakeOffset;
            float t = Time.unscaledTime * shakeFrequency;
            _shakeOffset = new Vector3(
                (Mathf.PerlinNoise(_noiseSeed, t) * 2f - 1f) * amount,
                (Mathf.PerlinNoise(_noiseSeed + 50f, t) * 2f - 1f) * amount,
                0f);
            return _shakeOffset;
        }
    }
}
