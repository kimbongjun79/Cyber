using UnityEngine;

namespace CyberTutorial
{
    /// <summary>
    /// Fast, nearly straight throwing knife. Moves itself and sweeps with a raycast each frame so it cannot tunnel through thin targets.
    /// The visual (dagger model, origin = grip) starts in the pose the hand released it in and spins forward about tip x velocity
    /// (Assets/DaggerThrow/README.md: 2.5 rev/s).
    /// </summary>
    public class KnifeProjectile : MonoBehaviour
    {
        [SerializeField] private float gravity = 3f;
        [SerializeField] private float lifetime = 4f;
        [SerializeField] private int damage = 2;
        [SerializeField] private float spinDegreesPerSecond = 900f;
        [SerializeField] private Transform visual;
        [Tooltip("Blade tip direction in the visual's local space.")]
        [SerializeField] private Vector3 visualTipAxis = Vector3.forward;

        private Vector3 velocity;
        private LayerMask hitMask;
        private float dieAt;
        private bool stuck;
        // Spin axis in the root's local space (the root keeps facing along the velocity).
        private Vector3 spinAxisLocal = Vector3.right;

        /// <summary>Starts the flight; the visual takes <paramref name="visualRotation"/> (the released hand-dagger rotation).</summary>
        public void Launch(Vector3 initialVelocity, LayerMask mask, Quaternion visualRotation)
        {
            velocity = initialVelocity;
            hitMask = mask;
            dieAt = Time.time + lifetime;
            transform.rotation = Quaternion.LookRotation(initialVelocity);
            visual.rotation = visualRotation;
            Vector3 tip = visual.TransformDirection(visualTipAxis);
            Vector3 axis = Vector3.Cross(tip, initialVelocity);
            spinAxisLocal = transform.InverseTransformDirection(axis.sqrMagnitude > 1e-8f ? axis.normalized : transform.right);
        }

        private void Update()
        {
            if (Time.time >= dieAt)
            {
                Destroy(gameObject);
                return;
            }
            if (stuck) return;

            float dt = Time.deltaTime;
            velocity += Vector3.down * gravity * dt;
            Vector3 step = velocity * dt;
            if (Physics.Raycast(transform.position, step.normalized, out RaycastHit hit, step.magnitude, hitMask, QueryTriggerInteraction.Ignore))
            {
                transform.position = hit.point;
                stuck = true;
                transform.SetParent(hit.collider.transform, true);
                // Knives are only thrown by the player: never damage the player.
                var target = hit.collider.GetComponentInParent<IDamageable>();
                if (target != null && target is not PlayerHealth) target.TakeHit(new DamageInfo(damage, transform.position, "투척무기"));
                dieAt = Time.time + 1.5f;
                return;
            }
            transform.position += step;
            transform.rotation = Quaternion.LookRotation(velocity);
            visual.Rotate(transform.TransformDirection(spinAxisLocal), spinDegreesPerSecond * dt, Space.World);
        }
    }
}
