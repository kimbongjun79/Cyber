using System;
using System.Collections.Generic;
using CyberArm;
using UnityEngine;

namespace CyberTutorial
{
    /// <summary>
    /// Drives the first-person CyberArm viewmodel: the right arm holds the katana and plays the approved takes by state name
    /// (states = clips of the arm controller); the left arm (Assets/DaggerThrow) is shown only for the knife throw.
    /// One-shots have a priority (katana &gt; dash &gt; jump/land). When one ends the arm returns to its base pose:
    /// GuardHold while guarding, JumpAir while airborne, otherwise the combo3 rest pose.
    /// </summary>
    public class PlayerViewmodel : MonoBehaviour
    {
        // Rest pose = combo3 rest pose = Katana_Attack3 f0 = its last frame f45 (= end of both Recover takes and of GuardExit).
        // Held as the last frame of the combo take, so a combo that ends on the take simply stays there.
        private const string RestState = "Katana_Attack3";
        private const string GuardHoldState = "Katana_GuardHold";
        private const string AirState = "Katana_JumpAir";
        private const string JumpStartState = "Katana_JumpStart";
        private const string JumpLandState = "Katana_JumpLand";
        // Katana_Dash split clips (CyberArm README §4): In -> Loop while DashHold -> Out at the end of a loop cycle.
        private const string DashInState = "Katana_Dash_In";
        private const string DashLoopState = "Katana_Dash_Loop";
        private const string DashOutState = "Katana_Dash_Out";
        private static readonly int DashHoldId = Animator.StringToHash("DashHold");
        private const float BaseFade = 0.12f;
        // Right arm during the knife throw (3D: ArtSource/Anim/Dagger/unity_export, added to the v08b arm controller by the DaggerThrow import).
        private const string ThrowLowerState = "Katana_ThrowLower";
        private const string ThrowLowerFromGuardState = "Katana_ThrowLower_FromGuard";
        // Right-arm takes during which the knife throw is refused (user decision 2026-11-17): the slash combo and its recovers, the dash
        // carry chain, draw / sheathe and the guard slam. Idle (Attack3 last frame as the rest pose), guard and jumps allow it.
        private static readonly HashSet<string> ThrowBlockingStates = new()
        {
            "Katana_Attack3", "Katana_Recover_After1", "Katana_Recover_After2",
            DashInState, DashLoopState, DashOutState, "Katana_Dash",
            "Katana_Draw", "Katana_Sheathe", "Katana_GuardSlam",
        };

        private enum Priority
        {
            None,
            Move,
            Dash,
            Katana,
        }

        private enum BasePose
        {
            Unset,
            Rest,
            Air,
            Guard,
        }

        [SerializeField] private PlayerMotor motor;
        [SerializeField] private Animator rightArm;
        [Tooltip("Left arm with the throwing dagger (Assets/DaggerThrow); hidden except while throwing.")]
        [SerializeField] private DaggerThrowArm leftArm;
        [Tooltip("Overlay camera that renders the arms; offset for the movement bob so the world view stays steady.")]
        [SerializeField] private Transform viewmodelCamera;

        [Header("Bob")]
        [SerializeField] private float bobAmplitude = 0.007f;
        [Tooltip("Metres travelled per bob cycle.")]
        [SerializeField] private float bobStride = 2.4f;

        [Header("Dash carry pose")]
        [Tooltip("Playback speed of Katana_Dash_In / _Out (the loop plays at 1).")]
        [SerializeField] private float dashSpeed = 1.8f;
        [Tooltip("After the dash the carry loop holds while running on the ground at least this fast (sprint keeps it).")]
        [SerializeField] private float dashCarryMinSpeed = 9f;

        private readonly Dictionary<string, float> clipSeconds = new();
        private Priority current;
        private float oneShotEnd;
        private string oneShotState;
        private BasePose applied;
        private bool guarding;
        private float bobPhase;
        private float bobWeight;

        /// <summary>Raised at the dagger release with the hand-dagger world position and rotation (forwarded from the left arm).</summary>
        public event Action<Vector3, Quaternion> KnifeReleased;

        /// <summary>True from the throw input until the left-arm take ends.</summary>
        public bool IsThrowing => leftArm.IsThrowing;

        private void Awake()
        {
            // State names equal clip names in the arm controller.
            foreach (var clip in rightArm.runtimeAnimatorController.animationClips)
                clipSeconds[clip.name] = clip.length;
        }

        private void OnEnable()
        {
            motor.Jumped += OnJumped;
            motor.Landed += OnLanded;
            motor.Dashed += OnDashed;
            leftArm.Released += OnKnifeReleased;
        }

        private void OnDisable()
        {
            motor.Jumped -= OnJumped;
            motor.Landed -= OnLanded;
            motor.Dashed -= OnDashed;
            leftArm.Released -= OnKnifeReleased;
        }

        private void OnKnifeReleased(Vector3 position, Quaternion rotation) => KnifeReleased?.Invoke(position, rotation);

        private void Start()
        {
            rightArm.Play(RestState, 0, 1f);
            applied = BasePose.Rest;
            leftArm.Cancel();
        }

        /// <summary>Base pose while no one-shot plays: GuardHold loop when true.</summary>
        public void SetGuard(bool value) => guarding = value;

        /// <summary>Checkpoint / retry: guard dropped and the arm sent back to its base pose.</summary>
        public void ResetKatana()
        {
            guarding = false;
            current = Priority.None;
            applied = BasePose.Unset;
        }

        /// <summary>
        /// Plays a katana take (combo segment, Recover, guard, slam) from <paramref name="startFrame"/> on the right arm; overrides every
        /// other one-shot. The arm keeps the take until its end, then returns to the base pose.
        /// </summary>
        public void PlayAttack(string state, float fade, float speed, float startFrame)
        {
            float start = startFrame / 30f;
            OneShot(state, fade, speed, start, (clipSeconds[state] - start) / speed, Priority.Katana);
        }

        /// <summary>
        /// True while the right arm plays a one-shot that forbids the knife throw (<see cref="ThrowBlockingStates"/>). The rest pose shares
        /// the Katana_Attack3 state but is not a one-shot, so it never blocks.
        /// </summary>
        public bool BlocksThrow => current != Priority.None && Time.time < oneShotEnd && ThrowBlockingStates.Contains(oneShotState);

        /// <summary>
        /// Knife throw: the right arm lowers (Katana_ThrowLower from the ready pose, Katana_ThrowLower_FromGuard from the guard) while the
        /// left arm throws; <see cref="KnifeReleased"/> fires at the left take's release time. The lowering is a katana one-shot, so
        /// jump / land / dash takes do not replace it.
        /// </summary>
        public void PlayThrow(bool fromGuard)
        {
            leftArm.Play();
            string state = fromGuard ? ThrowLowerFromGuardState : ThrowLowerState;
            OneShot(state, 0.05f, 1f, 0f, clipSeconds[state], Priority.Katana);
        }

        /// <summary>Checkpoint / retry: a throw in progress is dropped without releasing.</summary>
        public void CancelThrow() => leftArm.Cancel();

        private void OnJumped() => OneShot(JumpStartState, 0.05f, 1f, 0f, clipSeconds[JumpStartState], Priority.Move);
        private void OnLanded() => OneShot(JumpLandState, 0.05f, 1f, 0f, clipSeconds[JumpLandState], Priority.Move);

        // The carry loop has no fixed length: the one-shot stays open until Katana_Dash_Out has finished (UpdateDash).
        private void OnDashed()
        {
            if (OneShot(DashInState, 0.05f, dashSpeed, 0f, float.PositiveInfinity, Priority.Dash))
                rightArm.SetBool(DashHoldId, true);
        }

        private bool OneShot(string state, float fade, float speed, float startSeconds, float seconds, Priority priority)
        {
            if (current > priority && Time.time < oneShotEnd) return false;
            // The guard pose stays up while jumping, landing or dashing.
            if (guarding && priority < Priority.Katana) return false;
            current = priority;
            oneShotEnd = Time.time + seconds;
            oneShotState = state;
            rightArm.SetBool(DashHoldId, false);
            rightArm.speed = speed;
            // Fades are given in real seconds; the Animator scales transition time by its speed.
            // A cross-fade into the state that is already playing is ignored by the Animator, so restart it instead.
            if (fade <= 0f || (rightArm.GetCurrentAnimatorStateInfo(0).IsName(state) && !rightArm.IsInTransition(0)))
                rightArm.PlayInFixedTime(state, 0, startSeconds);
            else rightArm.CrossFadeInFixedTime(state, fade * speed, 0, startSeconds);
            return true;
        }

        private void Update()
        {
            if (current == Priority.Dash) UpdateDash();

            var desired = guarding ? BasePose.Guard : motor.IsGrounded ? BasePose.Rest : BasePose.Air;
            if (current != Priority.None && Time.time >= oneShotEnd)
            {
                current = Priority.None;
                ToBase(desired);
            }
            else if (current == Priority.None && desired != applied) ToBase(desired);

            UpdateBob();
        }

        private void UpdateDash()
        {
            Vector3 v = motor.Velocity;
            bool hold = motor.IsDashing || (motor.IsGrounded && new Vector2(v.x, v.z).magnitude >= dashCarryMinSpeed);
            rightArm.SetBool(DashHoldId, hold);
            var state = rightArm.GetCurrentAnimatorStateInfo(0);
            rightArm.speed = state.IsName(DashLoopState) ? 1f : dashSpeed;
            bool inDash = state.IsName(DashInState) || state.IsName(DashLoopState) || state.IsName(DashOutState);
            if (rightArm.IsInTransition(0)) return;
            if (!inDash || (state.IsName(DashOutState) && state.normalizedTime >= 1f)) oneShotEnd = Time.time;
        }

        private void ToBase(BasePose pose)
        {
            applied = pose;
            rightArm.speed = 1f;
            rightArm.SetBool(DashHoldId, false);
            switch (pose)
            {
                case BasePose.Guard:
                    rightArm.CrossFadeInFixedTime(GuardHoldState, BaseFade, 0, 0f);
                    break;
                case BasePose.Air:
                    rightArm.CrossFadeInFixedTime(AirState, BaseFade, 0, 0f);
                    break;
                default:
                    // Last frame of the combo take; if the arm is already there (combo finished) the Animator keeps it.
                    rightArm.CrossFadeInFixedTime(RestState, BaseFade, 0, clipSeconds[RestState]);
                    break;
            }
        }

        private void UpdateBob()
        {
            Vector3 v = motor.Velocity;
            float speed = motor.IsGrounded ? new Vector2(v.x, v.z).magnitude : 0f;
            bobWeight = Mathf.MoveTowards(bobWeight, Mathf.Clamp01(speed / motor.RunSpeed), Time.deltaTime * 6f);
            bobPhase += speed / bobStride * Mathf.PI * 2f * Time.deltaTime;
            // Moving the overlay camera one way reads as the arm moving the other way.
            viewmodelCamera.localPosition = new Vector3(Mathf.Sin(bobPhase) * bobAmplitude, Mathf.Abs(Mathf.Cos(bobPhase)) * bobAmplitude, 0f) * bobWeight;
        }
    }
}
