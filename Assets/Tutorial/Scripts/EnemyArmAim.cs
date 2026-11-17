using UnityEngine;

namespace CyberTutorial
{
    /// <summary>
    /// Visual aim for the gun arm, applied in LateUpdate on top of the Animator pose. Points the barrel exactly along the
    /// shooter's shot direction and pins the muzzle tip on the hit-scan origin <see cref="muzzle"/>.
    /// Reach is extended in order of need: two-bone arm IK → spine/chest twist → clavicle → (last resort) sliding the tip
    /// forward along the shot line, which keeps <see cref="muzzle"/> on the barrel axis. Gameplay never reads these bones.
    /// </summary>
    public class EnemyArmAim : MonoBehaviour
    {
        [Tooltip("Hit-scan origin (non-animated child of the enemy root). The muzzle tip is pinned here.")]
        [SerializeField] private Transform muzzle;

        [Header("Rig")]
        [SerializeField] private Transform spine;
        [SerializeField] private Transform chest;
        [SerializeField] private Transform clavicle;
        [SerializeField] private Transform upperArm;
        [SerializeField] private Transform forearm;
        [Tooltip("Wrist ball joint; the barrel runs from here to the muzzle socket.")]
        [SerializeField] private Transform barrel;
        [SerializeField] private Transform muzzleSocket;

        [Header("Limits")]
        [Tooltip("Total torso twist, split evenly between spine and chest.")]
        [SerializeField] private float maxTorsoYaw = 60f;
        [SerializeField] private float maxTorsoPitch = 40f;
        [SerializeField] private float maxClavicleAngle = 35f;
        [Tooltip("Elbow bend direction in root space (outward and down).")]
        [SerializeField] private Vector3 elbowPole = new Vector3(1f, -1f, 0f);

        private const int SearchSteps = 10;

        private Vector3 direction = Vector3.forward;
        private float weight;
        private bool posed;
        private Quaternion spineAnim, chestAnim, clavicleAnim, upperAnim, foreAnim, barrelAnim;

        /// <summary>Set by the shooter each frame; applied in LateUpdate after the Animator.</summary>
        public void SetAim(Vector3 worldDirection, float ikWeight)
        {
            direction = worldDirection;
            weight = ikWeight;
        }

        /// <summary>Checkpoint reset: drops the aim and puts back the last animated pose so no IK offset survives a Rebind.</summary>
        public void ResetPose()
        {
            weight = 0f;
            RestoreAnimatedPose();
        }

        private void Update()
        {
            // Runs before the Animator: undo last frame's IK so bones that no clip keys never accumulate it.
            RestoreAnimatedPose();
        }

        private void RestoreAnimatedPose()
        {
            if (!posed) return;
            posed = false;
            spine.localRotation = spineAnim;
            chest.localRotation = chestAnim;
            clavicle.localRotation = clavicleAnim;
            upperArm.localRotation = upperAnim;
            forearm.localRotation = foreAnim;
            barrel.localRotation = barrelAnim;
        }

        private void LateUpdate()
        {
            if (weight > 0f) Apply(direction, weight);
        }

        /// <summary>Poses the rig on top of the current (animated) pose. Public so edit-mode checks can sweep directions.</summary>
        public void Apply(Vector3 worldDirection, float ikWeight)
        {
            spineAnim = spine.localRotation;
            chestAnim = chest.localRotation;
            clavicleAnim = clavicle.localRotation;
            upperAnim = upperArm.localRotation;
            foreAnim = forearm.localRotation;
            barrelAnim = barrel.localRotation;
            posed = true;

            Vector3 dir = worldDirection.normalized;
            float barrelLength = Vector3.Distance(barrel.position, muzzleSocket.position);
            float a = Vector3.Distance(upperArm.position, forearm.position);
            float b = Vector3.Distance(forearm.position, barrel.position);
            float reach = (a + b) * 0.999f;
            Vector3 wrist = muzzle.position - dir * barrelLength;

            if (!Reachable(wrist, reach)) TwistTorso(wrist, reach);
            if (!Reachable(wrist, reach)) SwingClavicle(wrist, reach);
            if (!Reachable(wrist, reach)) wrist += dir * SlideAlongShot(wrist, dir, reach, barrelLength);

            SolveArm(wrist, a, b);
            barrel.rotation = Quaternion.FromToRotation(muzzleSocket.position - barrel.position, dir) * barrel.rotation;

            if (ikWeight < 1f)
            {
                spine.localRotation = Quaternion.Slerp(spineAnim, spine.localRotation, ikWeight);
                chest.localRotation = Quaternion.Slerp(chestAnim, chest.localRotation, ikWeight);
                clavicle.localRotation = Quaternion.Slerp(clavicleAnim, clavicle.localRotation, ikWeight);
                upperArm.localRotation = Quaternion.Slerp(upperAnim, upperArm.localRotation, ikWeight);
                forearm.localRotation = Quaternion.Slerp(foreAnim, forearm.localRotation, ikWeight);
                barrel.localRotation = Quaternion.Slerp(barrelAnim, barrel.localRotation, ikWeight);
            }
        }

        private bool Reachable(Vector3 wrist, float reach) => (wrist - upperArm.position).sqrMagnitude <= reach * reach;

        /// <summary>Turns spine + chest (half each) just enough to bring the shoulder within reach, up to the twist limits.</summary>
        private void TwistTorso(Vector3 wrist, float reach)
        {
            Vector3 up = transform.up;
            Vector3 pivot = chest.position;
            Vector3 toShoulder = upperArm.position - pivot;
            Vector3 toWrist = wrist - pivot;
            float yaw = Mathf.Clamp(Vector3.SignedAngle(Vector3.ProjectOnPlane(toShoulder, up), Vector3.ProjectOnPlane(toWrist, up), up), -maxTorsoYaw, maxTorsoYaw);
            Vector3 flat = Quaternion.AngleAxis(yaw, up) * Vector3.ProjectOnPlane(toShoulder, up);
            float pitch = Mathf.Clamp(Elevation(toWrist, up) - Elevation(toShoulder, up), -maxTorsoPitch, maxTorsoPitch);
            Quaternion full = Quaternion.AngleAxis(pitch, Vector3.Cross(flat, up).normalized) * Quaternion.AngleAxis(yaw, up);
            TurnMinimally(spine, chest, Quaternion.Slerp(Quaternion.identity, full, 0.5f), wrist, reach);
        }

        /// <summary>Swings the clavicle just enough to move the shoulder toward the wrist target, up to its angle limit.</summary>
        private void SwingClavicle(Vector3 wrist, float reach)
        {
            Vector3 pivot = clavicle.position;
            Quaternion toward = Quaternion.FromToRotation(upperArm.position - pivot, wrist - pivot);
            TurnMinimally(clavicle, null, Quaternion.RotateTowards(Quaternion.identity, toward, maxClavicleAngle), wrist, reach);
        }

        /// <summary>
        /// Applies the smallest fraction of a world-space turn (to <paramref name="first"/>, then again to the optional
        /// <paramref name="second"/>) that makes the wrist reachable; the full turn if none does.
        /// </summary>
        private void TurnMinimally(Transform first, Transform second, Quaternion turn, Vector3 wrist, float reach)
        {
            Quaternion firstStart = first.localRotation;
            Quaternion secondStart = second != null ? second.localRotation : Quaternion.identity;
            PoseFraction(first, firstStart, second, secondStart, turn, 1f);
            if (!Reachable(wrist, reach)) return;
            float lo = 0f, hi = 1f;
            for (int i = 0; i < SearchSteps; i++)
            {
                float mid = 0.5f * (lo + hi);
                PoseFraction(first, firstStart, second, secondStart, turn, mid);
                if (Reachable(wrist, reach)) hi = mid;
                else lo = mid;
            }
            PoseFraction(first, firstStart, second, secondStart, turn, hi);
        }

        private static void PoseFraction(Transform first, Quaternion firstStart, Transform second, Quaternion secondStart, Quaternion turn, float fraction)
        {
            Quaternion q = Quaternion.Slerp(Quaternion.identity, turn, fraction);
            first.localRotation = firstStart;
            first.rotation = q * first.rotation;
            if (second == null) return;
            second.localRotation = secondStart;
            second.rotation = q * second.rotation;
        }

        /// <summary>
        /// Smallest forward slide s ∈ [0, barrelLength] of the whole barrel along the shot line that brings the wrist within reach
        /// (closest approach if none). The barrel stays on the shot line and the muzzle point stays inside it.
        /// </summary>
        private float SlideAlongShot(Vector3 wrist, Vector3 dir, float reach, float barrelLength)
        {
            Vector3 u = wrist - upperArm.position;
            float ud = Vector3.Dot(u, dir);
            float disc = ud * ud - u.sqrMagnitude + reach * reach;
            float s = disc < 0f ? -ud : -ud - Mathf.Sqrt(disc);
            return Mathf.Clamp(s, 0f, barrelLength);
        }

        private void SolveArm(Vector3 wrist, float a, float b)
        {
            Vector3 shoulder = upperArm.position;
            Vector3 toWrist = wrist - shoulder;
            float d = Mathf.Clamp(toWrist.magnitude, Mathf.Abs(a - b) + 1e-4f, a + b - 1e-4f);
            Vector3 axis = toWrist.normalized;
            Vector3 pole = Vector3.ProjectOnPlane(transform.TransformDirection(elbowPole), axis);
            if (pole.sqrMagnitude < 1e-6f) pole = Vector3.ProjectOnPlane(transform.right, axis);
            pole.Normalize();
            float cos = Mathf.Clamp((a * a + d * d - b * b) / (2f * a * d), -1f, 1f);
            Vector3 elbow = shoulder + axis * (a * cos) + pole * (a * Mathf.Sqrt(1f - cos * cos));

            upperArm.rotation = Quaternion.FromToRotation(forearm.position - shoulder, elbow - shoulder) * upperArm.rotation;
            forearm.rotation = Quaternion.FromToRotation(barrel.position - forearm.position, wrist - forearm.position) * forearm.rotation;
        }

        private static float Elevation(Vector3 v, Vector3 up) => Mathf.Asin(Mathf.Clamp(Vector3.Dot(v.normalized, up), -1f, 1f)) * Mathf.Rad2Deg;
    }
}
