using System;
using UnityEngine;

namespace CyberArm
{
    /// <summary>
    /// Left-arm throwing-dagger viewmodel (Assets/DaggerThrow/README.md): plays Dagger_Throw_L and moves the dagger as events.json says —
    /// hip sheath slot at f0, hand slot from the grab, and at the release the hand dagger is hidden and <see cref="Released"/> reports the
    /// hand-slot pose so the projectile can start exactly there. Times follow the Animator's clip time, read after the Animator has
    /// evaluated (LateUpdate), so the swap happens on the frame whose pose is on screen. The arm hides itself when the take ends.
    /// </summary>
    public class DaggerThrowArm : MonoBehaviour
    {
        [SerializeField] private Animator animator;
        [SerializeField] private string throwState = "Dagger_Throw_L";
        [Tooltip("Dagger model carried by the arm (child of a slot, local identity).")]
        [SerializeField] private Transform dagger;
        [SerializeField] private Transform handSlot;
        [SerializeField] private Transform sheathSlot;
        [Tooltip("events.json grab time (s): sheath -> hand.")]
        [SerializeField] private float grabSeconds;
        [Tooltip("events.json release time (s): hand -> projectile.")]
        [SerializeField] private float releaseSeconds;
        [Tooltip("Length of the throw take (s).")]
        [SerializeField] private float clipSeconds;

        private bool playing;
        private bool released;

        /// <summary>Raised once per throw at the release with the hand-slot world position and rotation (= the dagger pose).</summary>
        public event Action<Vector3, Quaternion> Released;

        public bool IsThrowing => playing;
        public float ReleaseSeconds => releaseSeconds;
        public Transform Dagger => dagger;

        /// <summary>Shows the arm and plays the throw from the start; the dagger starts in the sheath slot.</summary>
        public void Play()
        {
            gameObject.SetActive(true);
            Attach(sheathSlot);
            dagger.gameObject.SetActive(true);
            animator.Play(throwState, 0, 0f);
            animator.Update(0f);
            playing = true;
            released = false;
        }

        /// <summary>Drops a throw in progress without releasing (checkpoint / retry).</summary>
        public void Cancel()
        {
            playing = false;
            gameObject.SetActive(false);
        }

        private void LateUpdate()
        {
            if (!playing) return;
            float t = animator.GetCurrentAnimatorStateInfo(0).normalizedTime * clipSeconds;
            if (!released && t >= grabSeconds && dagger.parent != handSlot) Attach(handSlot);
            if (!released && t >= releaseSeconds)
            {
                released = true;
                Attach(handSlot);
                Vector3 position = handSlot.position;
                Quaternion rotation = handSlot.rotation;
                dagger.gameObject.SetActive(false);
                Released?.Invoke(position, rotation);
            }
            if (t >= clipSeconds) Cancel();
        }

        private void Attach(Transform slot)
        {
            if (dagger.parent == slot) return;
            dagger.SetParent(slot, false);
            dagger.SetLocalPositionAndRotation(Vector3.zero, Quaternion.identity);
            dagger.localScale = Vector3.one;
        }
    }
}
