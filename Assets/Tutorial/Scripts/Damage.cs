using UnityEngine;

namespace CyberTutorial
{
    /// <summary>One hit delivered by a weapon, enemy shot or explosion.</summary>
    public readonly struct DamageInfo
    {
        public readonly int Amount;
        public readonly Vector3 SourcePosition;
        public readonly string SourceName;

        public DamageInfo(int amount, Vector3 sourcePosition, string sourceName)
        {
            Amount = amount;
            SourcePosition = sourcePosition;
            SourceName = sourceName;
        }
    }

    public interface IDamageable
    {
        void TakeHit(DamageInfo hit);
    }

    /// <summary>Objects restored to their initial state when the player respawns at a checkpoint of <see cref="Section"/> or earlier.</summary>
    public interface ISectionResettable
    {
        int Section { get; }
        void ResetState();
    }
}
