using UnityEngine;
using UnityEngine.InputSystem;

namespace FPKatana
{
    /// <summary>
    /// Optional procedural camera bob phase-locked to FP_Walk r2 (idle_walk_r2 README_ENGINE.md sections 7-8; values are untested starting points).
    /// Contacts: left foot phase 0.30, right foot 0.80. Vertical lows sit 2 frames after contact (phase 0.40 / 0.90).
    /// Off by default; B toggles it in Play mode. Put this on the camera that parents the viewmodel.
    /// </summary>
    public class FPCameraBob : MonoBehaviour
    {
        private const float RightFootLowPhase = 0.90f;

        [SerializeField] private Animator viewmodelAnimator;
        [SerializeField] private string walkStateName = "Walk";
        [SerializeField] private bool bobEnabled;
        [SerializeField] private float verticalAmplitude = 0.010f;
        [SerializeField] private float lateralAmplitude = 0.004f;
        [SerializeField] private float rollAmplitude = 0.1f;
        [SerializeField] private float fadeTime = 0.2f;

        private int walkStateHash;
        private Vector3 baseLocalPosition;
        private Quaternion baseLocalRotation;
        private float weight;
        private float phase;

        private void Awake()
        {
            walkStateHash = Animator.StringToHash(walkStateName);
            baseLocalPosition = transform.localPosition;
            baseLocalRotation = transform.localRotation;
        }

        private void LateUpdate()
        {
            var keyboard = Keyboard.current;
            if (keyboard != null && keyboard.bKey.wasPressedThisFrame) bobEnabled = !bobEnabled;

            bool walking = TryGetWalkPhase(out float walkPhase);
            if (walking) phase = walkPhase;
            float targetWeight = bobEnabled && walking ? 1f : 0f;
            weight = Mathf.MoveTowards(weight, targetWeight, Time.deltaTime / fadeTime);

            // Lows at 0.40 / 0.90; lateral and roll lean right after the right-foot contact.
            float stride = 2f * Mathf.PI * (phase - RightFootLowPhase);
            float vertical = -verticalAmplitude * Mathf.Cos(2f * stride);
            float lateral = lateralAmplitude * Mathf.Cos(stride);
            float roll = rollAmplitude * Mathf.Cos(stride);
            transform.localPosition = baseLocalPosition + weight * new Vector3(lateral, vertical, 0f);
            transform.localRotation = baseLocalRotation * Quaternion.Euler(0f, 0f, -weight * roll);
        }

        private bool TryGetWalkPhase(out float walkPhase)
        {
            if (viewmodelAnimator.IsInTransition(0))
            {
                var next = viewmodelAnimator.GetNextAnimatorStateInfo(0);
                if (next.shortNameHash == walkStateHash)
                {
                    walkPhase = Mathf.Repeat(next.normalizedTime, 1f);
                    return true;
                }
                // Walk -> Idle: let the bob fade instead of continuing on the outgoing state.
                walkPhase = 0f;
                return false;
            }

            var current = viewmodelAnimator.GetCurrentAnimatorStateInfo(0);
            walkPhase = Mathf.Repeat(current.normalizedTime, 1f);
            return current.shortNameHash == walkStateHash;
        }
    }
}
