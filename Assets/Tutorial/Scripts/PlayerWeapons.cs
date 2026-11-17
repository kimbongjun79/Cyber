using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;

namespace CyberTutorial
{
    /// <summary>
    /// Right-hand katana and left-hand throwing knife (docs/Player_Spec.md §4).
    /// Light combo (Attack): the approved take Katana_Attack3 holds all three slashes in order. Each hit plays its frame segment of
    /// that take; when the player stops after hit 1 or 2 the matching Recover take brings the arm back to the combo3 rest pose.
    /// Guard (Guard, held): GuardEnter -> GuardHold loop -> GuardExit; hits from the front are blocked with one of three reactions.
    /// Heavy attack = Attack while guarding: GuardSlam, the guard-release downward strike.
    /// The knife is independent of the katana, so it can be thrown mid-combo or while guarding. Damage is expressed against the
    /// 2-HP basic enemy.
    /// </summary>
    public class PlayerWeapons : MonoBehaviour
    {
        private const float InputBufferSeconds = 0.25f;
        /// <summary>Frame rate of the arm takes (CyberArm README §1).</summary>
        private const float TakeFps = 30f;

        private const string ComboState = "Katana_Attack3";
        private const string GuardEnterState = "Katana_GuardEnter";
        private const string GuardExitState = "Katana_GuardExit";
        private const string GuardHitState = "Katana_GuardHit";
        private const string GuardHitHeavyState = "Katana_GuardHitHeavy";
        private const string GuardHitLeftState = "Katana_GuardHitLeft";
        private const string SlamState = "Katana_GuardSlam";
        // Recover take after hit 1 / hit 2 (the last hit returns to rest inside the combo take).
        private static readonly string[] RecoverStates = { "Katana_Recover_After1", "Katana_Recover_After2" };

        /// <summary>What a katana hit test reaches and how hard it hits.</summary>
        [Serializable]
        public struct HitArea
        {
            public float range;
            public float halfAngle;
            public int damage;
            [Tooltip("Hits every target in the arc instead of the nearest one.")]
            public bool cleave;
            public string label;
        }

        /// <summary>One slash of the light combo = one frame segment of Katana_Attack3.</summary>
        [Serializable]
        public struct ComboHit
        {
            [Tooltip("Combo-take frame of the hit test (the blade crosses the view centre).")]
            public float impactFrame;
            [Tooltip("Hits 1–2: branch frame — continue into the next hit if requested, otherwise play the Recover take. " +
                     "Last hit: frame from which a new combo or the guard may start (the take itself returns to rest).")]
            public float endFrame;
            [Tooltip("Hits 1–2: a request up to this combo-take frame still continues the combo (the Recover take holds the end pose until then).")]
            public float continueFrame;
            public HitArea area;
        }

        private enum Katana
        {
            Ready,
            Combo,
            Recover,
            Guard,
            Slam,
            // Knife throw: the right arm is lowered, attacks are ignored and the guard is down until the left-arm take ends.
            Throw,
        }

        [SerializeField] private PlayerMotor motor;
        [SerializeField] private PlayerViewmodel viewmodel;
        [SerializeField] private Transform aim;
        [SerializeField] private LayerMask hitMask = ~0;

        // Frames from the v08b export events.json attack3_split (= Combo3_anim_v04 key poses): hit 1 f0–9, contact key P03 f7.272,
        // hold to H05 f14; hit 2 f9–19, contact P09 f18.294, hold to H10 f23; hit 3 f19–45, contact P13 f29.897, back on the rest pose
        // (P19) at f43 — a new combo restarting from f0 there is seamless. Branch to Recover_After1/2 at f9/f19 (poses equal).
        [Header("Katana: light combo (Attack)")]
        [Tooltip("Playback speed of the combo and Recover takes (1 = approved timing).")]
        [SerializeField] private float comboSpeed = 1f;
        [SerializeField] private ComboHit[] combo =
        {
            new ComboHit { impactFrame = 7.272f, endFrame = 9f, continueFrame = 14f, area = new HitArea { range = 2.8f, halfAngle = 50f, damage = 2, label = "카타나" } },
            new ComboHit { impactFrame = 18.294f, endFrame = 19f, continueFrame = 23f, area = new HitArea { range = 2.8f, halfAngle = 50f, damage = 2, label = "카타나" } },
            new ComboHit { impactFrame = 29.897f, endFrame = 43f, continueFrame = 43f, area = new HitArea { range = 3.2f, halfAngle = 60f, damage = 2, cleave = true, label = "카타나" } },
        };

        [Header("Katana: guard (Guard held)")]
        [Tooltip("Hits whose source is within this horizontal angle of the facing direction are blocked.")]
        [SerializeField] private float guardHalfAngle = 60f;
        [Tooltip("Blocked hits from further left than this play the left reaction (GuardHitLeft).")]
        [SerializeField] private float guardLeftAngle = 20f;
        [Tooltip("Blocked hits of at least this damage play the heavy reaction (GuardHitHeavy).")]
        [SerializeField] private int guardHeavyDamage = 2;

        [Header("Katana: guard slam (Attack while guarding)")]
        [Tooltip("GuardSlam frame of the hit test (events.json guard_slam impact pose S4 f8).")]
        [SerializeField] private float slamImpactFrame = 8f;
        [Tooltip("GuardSlam frame from which the katana takes new input (21 = end of the take).")]
        [SerializeField] private float slamEndFrame = 21f;
        [SerializeField] private HitArea slamArea = new HitArea { range = 3.4f, halfAngle = 65f, damage = 4, cleave = true, label = "카타나 강공격" };

        [Header("Throwing knife (left hand)")]
        [SerializeField] private KnifeProjectile knifePrefab;
        [SerializeField] private int startKnives = 3;
        [Tooltip("Flight speed (events.json release speed_mps).")]
        [SerializeField] private float knifeSpeed = 35f;
        [SerializeField] private float knifeInterval = 0.45f;

        private readonly HashSet<IDamageable> struck = new();
        private InputAction attackAction;
        private InputAction guardAction;
        private InputAction knifeAction;

        private Katana katana;
        private int hit;
        // Time at which the combo take was (virtually) at frame 0; Recover keeps the same clock so a late request resumes in step.
        private float comboZero;
        private float slamEnd;
        private bool attackBuffered;
        private float bufferUntil;
        // A press any time during hit 1 or 2 continues the combo at the branch frame (no buffer expiry inside the segment).
        private bool nextQueued;
        private bool hitPending;
        private float hitAt;
        private HitArea pendingArea;

        private float nextKnifeTime;

        public int Knives { get; private set; }
        /// <summary>1–3 while a light combo hit is running or can still be continued, 0 otherwise.</summary>
        public int ComboStep => katana == Katana.Combo || (katana == Katana.Recover && ComboFrame <= combo[hit].continueFrame) ? hit + 1 : 0;
        /// <summary>True from GuardEnter until the guard is released or turned into a slam; frontal hits are blocked meanwhile.</summary>
        public bool IsGuarding => katana == Katana.Guard;
        /// <summary>Reaction take of the last blocked hit (for HUD / checks).</summary>
        public string LastGuardReaction { get; private set; }

        private float ComboFrame => (Time.time - comboZero) * TakeFps * comboSpeed;

        private void Awake()
        {
            var map = motor.Map;
            attackAction = map.FindAction("Attack", true);
            guardAction = map.FindAction("Guard", true);
            knifeAction = map.FindAction("ThrowKnife", true);
            ResetLoadout();
        }

        /// <summary>Checkpoint / retry: knives refilled, any strike, guard or throw in progress dropped.</summary>
        public void ResetLoadout()
        {
            Knives = startKnives;
            attackBuffered = false;
            hitPending = false;
            katana = Katana.Ready;
            hit = 0;
            LastGuardReaction = null;
            if (viewmodel != null)
            {
                viewmodel.ResetKatana();
                viewmodel.CancelThrow();
            }
        }

        private void OnEnable() => viewmodel.KnifeReleased += ReleaseKnife;

        private void OnDisable() => viewmodel.KnifeReleased -= ReleaseKnife;

        private void Update()
        {
            if (hitPending && Time.time >= hitAt)
            {
                hitPending = false;
                Resolve(pendingArea);
            }

            bool locked = motor.InputLocked;
            if (locked) attackBuffered = false;
            else if (attackAction.WasPressedThisFrame())
            {
                attackBuffered = true;
                bufferUntil = Time.time + InputBufferSeconds;
            }
            if (attackBuffered && Time.time > bufferUntil) attackBuffered = false;
            bool guardHeld = !locked && guardAction.IsPressed();

            UpdateKatana(guardHeld);

            // The knife is thrown only from the ready pose or the guard. It is refused outright (no arm, no knife spent, nothing buffered)
            // during a combo / recover / slam and while the right arm dashes, draws or sheathes (PlayerViewmodel.BlocksThrow).
            // Checked after the katana so an attack pressed this frame wins.
            if (!locked && knifeAction.WasPressedThisFrame() && (katana == Katana.Ready || katana == Katana.Guard) && !viewmodel.BlocksThrow)
                ThrowKnife();
        }

        private void UpdateKatana(bool guardHeld)
        {
            switch (katana)
            {
                case Katana.Combo:
                    if (hit < combo.Length - 1 && ConsumeAttack()) nextQueued = true;
                    if (ComboFrame < combo[hit].endFrame) return;
                    if (hit == combo.Length - 1) katana = Katana.Ready;
                    else if (nextQueued) StartHit(hit + 1);
                    else
                    {
                        // Stop: the Recover take starts on the branch pose, so it is a cut.
                        katana = Katana.Recover;
                        viewmodel.PlayAttack(RecoverStates[hit], 0f, comboSpeed, 0f);
                    }
                    return;
                case Katana.Recover:
                    if (ComboFrame > combo[hit].continueFrame)
                    {
                        katana = Katana.Ready;
                        break;
                    }
                    if (guardHeld) EnterGuard();
                    else if (ConsumeAttack())
                    {
                        // Late request: the Recover take is still holding the end pose, so return to the combo take in step.
                        viewmodel.PlayAttack(ComboState, 0.05f, comboSpeed, ComboFrame);
                        StartHit(hit + 1);
                    }
                    return;
                case Katana.Guard:
                    if (!guardHeld)
                    {
                        katana = Katana.Ready;
                        viewmodel.SetGuard(false);
                        viewmodel.PlayAttack(GuardExitState, 0.06f, 1f, 0f);
                    }
                    else if (ConsumeAttack()) StartSlam();
                    return;
                case Katana.Slam:
                    if (Time.time < slamEnd) return;
                    katana = Katana.Ready;
                    break;
                case Katana.Throw:
                    // Attacks pressed during the throw are dropped, not queued.
                    attackBuffered = false;
                    if (viewmodel.IsThrowing) return;
                    katana = Katana.Ready;
                    // Guard still held: back into the guard (Ready below).
                    break;
            }

            // Ready (also a Recover past its continue window or a finished slam / last hit).
            if (guardHeld) EnterGuard();
            else if (ConsumeAttack())
            {
                comboZero = Time.time;
                viewmodel.PlayAttack(ComboState, 0.05f, comboSpeed, 0f);
                StartHit(0);
            }
        }

        private bool ConsumeAttack()
        {
            if (!attackBuffered) return false;
            attackBuffered = false;
            return true;
        }

        /// <summary>Hit <paramref name="index"/> of the combo; the arm is already on (or has just been sent to) the combo take.</summary>
        private void StartHit(int index)
        {
            katana = Katana.Combo;
            hit = index;
            nextQueued = false;
            Schedule(combo[index].area, comboZero + combo[index].impactFrame / (TakeFps * comboSpeed));
        }

        private void EnterGuard()
        {
            katana = Katana.Guard;
            viewmodel.SetGuard(true);
            viewmodel.PlayAttack(GuardEnterState, 0.06f, 1f, 0f);
        }

        private void StartSlam()
        {
            katana = Katana.Slam;
            slamEnd = Time.time + slamEndFrame / TakeFps;
            viewmodel.SetGuard(false);
            // GuardSlam starts on the GuardHold pose.
            viewmodel.PlayAttack(SlamState, 0.04f, 1f, 0f);
            Schedule(slamArea, Time.time + slamImpactFrame / TakeFps);
        }

        private void Schedule(HitArea area, float time)
        {
            pendingArea = area;
            hitAt = time;
            hitPending = true;
        }

        /// <summary>
        /// Called by <see cref="PlayerHealth"/> before a hit lands: while guarding, a hit from within ±<see cref="guardHalfAngle"/> of the
        /// facing direction is blocked and plays a reaction — heavy (damage ≥ <see cref="guardHeavyDamage"/>) &gt; from the left &gt; default.
        /// </summary>
        public bool TryBlock(in DamageInfo info)
        {
            if (katana != Katana.Guard) return false;
            Vector3 to = Vector3.ProjectOnPlane(info.SourcePosition - transform.position, Vector3.up);
            if (to.sqrMagnitude < 0.0001f) return false;
            float angle = Vector3.SignedAngle(transform.forward, to, Vector3.up);
            if (Mathf.Abs(angle) > guardHalfAngle) return false;
            LastGuardReaction = info.Amount >= guardHeavyDamage ? GuardHitHeavyState
                : angle < -guardLeftAngle ? GuardHitLeftState
                : GuardHitState;
            viewmodel.PlayAttack(LastGuardReaction, 0.03f, 1f, 0f);
            return true;
        }

        private void Resolve(HitArea area)
        {
            struck.Clear();
            IDamageable best = null;
            float bestDistance = float.MaxValue;
            Vector3 origin = aim.position;
            foreach (var col in Physics.OverlapSphere(origin, area.range, hitMask, QueryTriggerInteraction.Ignore))
            {
                var target = col.GetComponentInParent<IDamageable>();
                if (target == null || col.transform.IsChildOf(transform) || struck.Contains(target)) continue;
                Vector3 to = col.ClosestPoint(origin) - origin;
                float distance = to.magnitude;
                if (distance > area.range || (distance > 0.01f && Vector3.Angle(aim.forward, to) > area.halfAngle)) continue;
                // No hits through cover: the first collider toward the target must belong to it.
                if (Physics.Linecast(origin, col.bounds.center, out RaycastHit block, hitMask, QueryTriggerInteraction.Ignore)
                    && block.collider.GetComponentInParent<IDamageable>() != target)
                    continue;
                if (area.cleave)
                {
                    struck.Add(target);
                    target.TakeHit(new DamageInfo(area.damage, origin, area.label));
                }
                else if (distance < bestDistance)
                {
                    bestDistance = distance;
                    best = target;
                }
            }
            best?.TakeHit(new DamageInfo(area.damage, origin, area.label));
        }

        private void ThrowKnife()
        {
            if (Knives <= 0 || Time.time < nextKnifeTime) return;
            Knives--;
            nextKnifeTime = Time.time + knifeInterval;
            bool fromGuard = katana == Katana.Guard;
            // The guard drops for the throw (no blocking until it is raised again).
            if (fromGuard) viewmodel.SetGuard(false);
            katana = Katana.Throw;
            attackBuffered = false;
            // Right arm lowers, left arm throws; the dagger leaves the hand at the left take's release time (events.json) via KnifeReleased.
            viewmodel.PlayThrow(fromGuard);
        }

        /// <summary>
        /// The hand let go: the projectile starts at the hand-dagger pose (<paramref name="handPosition"/>, <paramref name="handRotation"/>)
        /// and flies to what the view centre sees.
        /// </summary>
        private void ReleaseKnife(Vector3 handPosition, Quaternion handRotation)
        {
            Vector3 target = Physics.Raycast(aim.position, aim.forward, out RaycastHit seen, 80f, hitMask, QueryTriggerInteraction.Ignore)
                ? seen.point
                : aim.position + aim.forward * 80f;
            Vector3 origin = handPosition;
            // Hand inside a wall or the target closer than the hand: throw from the eye instead.
            if (Physics.Linecast(aim.position, origin, hitMask, QueryTriggerInteraction.Ignore) || Vector3.Dot(target - origin, aim.forward) < 0.2f)
                origin = aim.position + aim.forward * 0.2f;
            Vector3 velocity = (target - origin).normalized * knifeSpeed;
            var knife = Instantiate(knifePrefab, origin, Quaternion.LookRotation(velocity));
            knife.Launch(velocity, hitMask, handRotation);
        }
    }
}
