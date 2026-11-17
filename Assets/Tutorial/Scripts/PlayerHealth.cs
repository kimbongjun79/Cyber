using System;
using UnityEngine;

namespace CyberTutorial
{
    /// <summary>
    /// Three-hit health (docs/Player_Spec.md §1): every hit removes one point, short invulnerability after a hit, no regeneration.
    /// Hits blocked by the katana guard (<see cref="PlayerWeapons.TryBlock"/>) do no damage.
    /// </summary>
    public class PlayerHealth : MonoBehaviour, IDamageable
    {
        [SerializeField] private int maxHits = 3;
        [SerializeField] private float invulnerableSeconds = 0.6f;
        [Tooltip("Katana guard checked before a hit lands.")]
        [SerializeField] private PlayerWeapons weapons;

        private float invulnerableUntil;

        public int Max => maxHits;
        public int Current { get; private set; }
        public bool IsDead { get; private set; }

        /// <summary>Raised with the attacker position after a hit that was not absorbed by invulnerability.</summary>
        public event Action<DamageInfo> Damaged;
        /// <summary>Raised once with the cause (attacker name or "추락").</summary>
        public event Action<string> Died;

        private void Awake()
        {
            Current = maxHits;
        }

        public void TakeHit(DamageInfo hit)
        {
            if (IsDead || weapons.TryBlock(hit) || Time.time < invulnerableUntil) return;
            Current = Mathf.Max(0, Current - 1);
            invulnerableUntil = Time.time + invulnerableSeconds;
            Damaged?.Invoke(hit);
            if (Current == 0) Die(hit.SourceName);
        }

        public void Kill(string cause)
        {
            if (IsDead) return;
            Current = 0;
            Die(cause);
        }

        public void Restore()
        {
            Current = maxHits;
            IsDead = false;
            invulnerableUntil = 0f;
        }

        private void Die(string cause)
        {
            IsDead = true;
            Died?.Invoke(cause);
        }
    }
}
