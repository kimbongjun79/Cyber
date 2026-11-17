using UnityEngine;

namespace CyberTutorial
{
    /// <summary>
    /// Respawn point that activates when the grounded player stands inside its arrival band
    /// (height ≥ <see cref="MinHeight"/>, horizontal distance from the map centre within [min, max] radius).
    /// Tiers of the circular map are reached by ramp, wall run or mantle anywhere, so arrival is a band, not a trigger box.
    /// <see cref="Section"/> orders checkpoints: respawning here resets every <see cref="ISectionResettable"/> of the same or later section.
    /// </summary>
    public class Checkpoint : MonoBehaviour
    {
        [SerializeField] private int section;
        [SerializeField] private string label;
        [SerializeField] private Transform spawnPoint;
        [SerializeField] private float minHeight;
        [SerializeField] private float minRadius;
        [SerializeField] private float maxRadius = 1000f;
        [Tooltip("When not zero, arrival is this world-axis box centred on the checkpoint instead of the radius band.")]
        [SerializeField] private Vector3 boxSize;
        [SerializeField] private Renderer beacon;
        [SerializeField] private Material inactiveMaterial;
        [SerializeField] private Material activeMaterial;

        public int Section => section;
        public string Label => label;
        public Transform SpawnPoint => spawnPoint != null ? spawnPoint : transform;

        private void Awake()
        {
            SetActiveVisual(false);
        }

        public bool Contains(Vector3 position)
        {
            if (boxSize != Vector3.zero) return new Bounds(transform.position, boxSize).Contains(position);
            float r = new Vector2(position.x, position.z).magnitude;
            return position.y >= minHeight - 0.3f && r >= minRadius && r <= maxRadius;
        }

        public void SetActiveVisual(bool active)
        {
            if (beacon != null) beacon.sharedMaterial = active ? activeMaterial : inactiveMaterial;
        }

        private void OnDrawGizmosSelected()
        {
            var p = SpawnPoint;
            Gizmos.color = Color.green;
            Gizmos.DrawWireSphere(p.position, 0.4f);
            Gizmos.color = Color.blue;
            Gizmos.DrawLine(p.position + Vector3.up, p.position + Vector3.up + p.forward * 1.5f);
            Gizmos.color = Color.yellow;
            if (boxSize != Vector3.zero)
            {
                Gizmos.DrawWireCube(transform.position, boxSize);
                return;
            }
            DrawCircle(minRadius, minHeight);
            DrawCircle(Mathf.Min(maxRadius, 200f), minHeight);
        }

        private static void DrawCircle(float radius, float y)
        {
            const int steps = 48;
            for (int i = 0; i < steps; i++)
            {
                float a0 = i * Mathf.PI * 2f / steps, a1 = (i + 1) * Mathf.PI * 2f / steps;
                Gizmos.DrawLine(new Vector3(Mathf.Sin(a0) * radius, y, Mathf.Cos(a0) * radius), new Vector3(Mathf.Sin(a1) * radius, y, Mathf.Cos(a1) * radius));
            }
        }
    }
}
