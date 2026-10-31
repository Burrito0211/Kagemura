using System.Collections.Generic;
using Kagemura.Systems;
using UnityEngine;

namespace Kagemura.Feedback
{
    /// <summary>
    /// Greybox impact particles: a spray of small shards that streak out of a hit, fall, shrink
    /// and fade.
    ///
    /// Plain sprites moved by hand rather than a ParticleSystem, for the same reason the rest of
    /// greybox is built from GreyboxArt: nothing here needs an asset, a material or a prefab to
    /// exist, so it works in every scene the moment the game starts. Replaced at the art pass.
    ///
    /// Shards are pooled and parented to the feedback object, which survives scene loads, so a
    /// fight never allocates after its first few hits.
    /// </summary>
    public class ImpactBurst : MonoBehaviour
    {
        private const int MaxLive = 160;
        private const int SortingOrder = 20;    // over actors and projectiles (10)
        private const float Gravity = 16f;
        private const float Drag = 5f;
        private const float AimedSpread = 55f;  // degrees either side of the hit direction

        private class Shard
        {
            public GameObject Go;
            public SpriteRenderer Sprite;
            public Vector2 Velocity;
            public Color Color;
            public float Age, Life, Size;
        }

        private readonly List<Shard> _live = new List<Shard>();
        private readonly Stack<Shard> _free = new Stack<Shard>();

        /// <summary>
        /// Throw <paramref name="count"/> shards from a point. With a direction they fan out along
        /// it — the way the blow was travelling — and with Vector2.zero they burst in a full ring.
        /// </summary>
        public void Emit(Vector2 at, Vector2 direction, Color color, int count, float speed, float size)
        {
            bool aimed = direction.sqrMagnitude > 0.0001f;
            float baseAngle = aimed ? Mathf.Atan2(direction.y, direction.x) * Mathf.Rad2Deg : 0f;

            for (int i = 0; i < count && _live.Count < MaxLive; i++)
            {
                float angle = (aimed
                    ? baseAngle + Random.Range(-AimedSpread, AimedSpread)
                    : Random.Range(0f, 360f)) * Mathf.Deg2Rad;

                var shard = Take();
                shard.Velocity = new Vector2(Mathf.Cos(angle), Mathf.Sin(angle)) * (speed * Random.Range(0.45f, 1f));
                shard.Life = Random.Range(0.18f, 0.35f);
                shard.Size = size * Random.Range(0.6f, 1.2f);
                shard.Color = color;
                shard.Age = 0f;
                shard.Go.transform.position = at;
                shard.Go.SetActive(true);

                _live.Add(shard);
                Apply(shard, 0f);
            }
        }

        /// <summary>Put every shard away. Called on scene load.</summary>
        public void Clear()
        {
            for (int i = _live.Count - 1; i >= 0; i--) Release(i);
        }

        private void Update()
        {
            // Scaled time on purpose: during a hit-stop the shards hang in the air at the moment
            // of impact and burst outward when it ends, which sells the stop rather than fighting it.
            float dt = Time.deltaTime;
            if (dt <= 0f) return;

            // Backwards, because Release swaps the last live shard into the freed slot — and that
            // one has already been updated this frame.
            for (int i = _live.Count - 1; i >= 0; i--)
            {
                var shard = _live[i];
                shard.Age += dt;
                if (shard.Age >= shard.Life)
                {
                    Release(i);
                    continue;
                }

                shard.Velocity.y -= Gravity * dt;
                shard.Velocity *= Mathf.Max(0f, 1f - Drag * dt);
                shard.Go.transform.position += (Vector3)(shard.Velocity * dt);
                Apply(shard, shard.Age / shard.Life);
            }
        }

        /// <summary>Stretch along the direction of travel, shrink and fade with age.</summary>
        private static void Apply(Shard shard, float t)
        {
            float shrink = 1f - t;
            float length = shard.Size * (1f + shard.Velocity.magnitude * 0.08f);
            shard.Go.transform.localScale = new Vector3(length * shrink, shard.Size * shrink, 1f);

            float angle = Mathf.Atan2(shard.Velocity.y, shard.Velocity.x) * Mathf.Rad2Deg;
            shard.Go.transform.rotation = Quaternion.Euler(0f, 0f, angle);

            Color c = shard.Color;
            c.a *= 1f - t * t;
            shard.Sprite.color = c;
        }

        private Shard Take()
        {
            if (_free.Count > 0) return _free.Pop();

            var go = new GameObject("Shard");
            go.transform.SetParent(transform, false);

            var sprite = go.AddComponent<SpriteRenderer>();
            sprite.sprite = GreyboxArt.WhiteSprite();
            sprite.sortingOrder = SortingOrder;

            return new Shard { Go = go, Sprite = sprite };
        }

        private void Release(int index)
        {
            var shard = _live[index];
            shard.Go.SetActive(false);
            _free.Push(shard);

            int last = _live.Count - 1;
            _live[index] = _live[last];
            _live.RemoveAt(last);
        }
    }
}
