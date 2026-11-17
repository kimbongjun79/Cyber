using UnityEngine;

namespace CyberTutorial
{
    /// <summary>Indestructible practice target: flashes and tilts when hit so the player can read each weapon's hit result.</summary>
    public class PracticeTarget : MonoBehaviour, IDamageable
    {
        [SerializeField] private Renderer face;
        [SerializeField] private Material idleMaterial;
        [SerializeField] private Material hitMaterial;
        [SerializeField] private Transform pivot;
        [SerializeField] private float flashSeconds = 0.35f;

        private float hitTime = float.NegativeInfinity;
        private Quaternion restRotation;

        public int Hits { get; private set; }

        private void Awake()
        {
            if (pivot != null) restRotation = pivot.localRotation;
        }

        public void TakeHit(DamageInfo hit)
        {
            Hits++;
            hitTime = Time.time;
            if (face != null) face.sharedMaterial = hitMaterial;
        }

        private void Update()
        {
            float k = Mathf.Clamp01((Time.time - hitTime) / flashSeconds);
            if (pivot != null) pivot.localRotation = restRotation * Quaternion.Euler(-35f * Mathf.Sin(k * Mathf.PI), 0f, 0f);
            if (k >= 1f && face != null && face.sharedMaterial != idleMaterial) face.sharedMaterial = idleMaterial;
        }
    }
}
