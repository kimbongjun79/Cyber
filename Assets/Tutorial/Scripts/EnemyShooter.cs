using UnityEngine;

namespace CyberTutorial
{
    /// <summary>
    /// Stationary basic shooter: needs line of sight → telegraphs with a red aim line that thickens and blinks →
    /// freezes its aim for the last moment (dodge window) → one hitscan shot → cooldown.
    /// Losing sight before the aim locks cancels the shot, so it never fires through walls it could not see past.
    /// Presentation: the Animator plays Idle / Aim / Fire / Exit (base layer) and Hit (additive layer, gun arm masked out);
    /// <see cref="EnemyArmAim"/> points the gun arm along the drawn aim line. Neither feeds back into sight, timing or the shot.
    /// </summary>
    public class EnemyShooter : MonoBehaviour, IDamageable, ISectionResettable
    {
        private enum State
        {
            Idle,
            Aiming,
            Cooldown,
            Dead,
        }

        [SerializeField] private string displayName = "기본 사격 적";
        [SerializeField] private int section = 1;
        [SerializeField] private int maxHealth = 2;

        [Header("Sight & shot")]
        [SerializeField] private float detectRange = 35f;
        [SerializeField] private float aimSeconds = 1.0f;
        [Tooltip("Final part of the aim during which the direction no longer tracks the player.")]
        [SerializeField] private float lockSeconds = 0.3f;
        [SerializeField] private float cooldownSeconds = 1.6f;
        [SerializeField] private float turnDegreesPerSecond = 240f;
        [SerializeField] private LayerMask sightMask = ~0;

        [Header("Parts")]
        [SerializeField] private Transform muzzle;
        [SerializeField] private Animator animator;
        [SerializeField] private EnemyArmAim armAim;
        [SerializeField] private LineRenderer aimLine;
        [SerializeField] private Light warningLight;
        [SerializeField] private Renderer[] bodyRenderers;
        [SerializeField] private Material aliveMaterial;
        [SerializeField] private Material hitFlashMaterial;
        [SerializeField] private Material deadMaterial;

        private const string HitLayerName = "Hit";
        private const float ShotFlashSeconds = 0.08f;
        // Arm IK weight: blend in over the first 0.15 s of the aim, hold through the shot, then let the Fire recoil show.
        private const float AimBlendInSeconds = 0.15f;
        private const float FireBlendOutSeconds = 0.12f;
        private const float IdleBlendOutSeconds = 0.2f;
        private const float ExitBlendSeconds = 0.1f;
        private static readonly int IdleStateHash = Animator.StringToHash("Idle");
        private static readonly int AimStateHash = Animator.StringToHash("Aim");
        private static readonly int FireStateHash = Animator.StringToHash("Fire");
        private static readonly int ExitStateHash = Animator.StringToHash("Exit");
        private static readonly int HitStateHash = Animator.StringToHash("Hit");

        private Collider[] colliders;
        private PlayerHealth player;
        private State state;
        private int health;
        private float stateTime;
        private float flashUntil;
        private float shotFlashUntil;
        private Vector3 lockedDirection;
        private Vector3 startPosition;
        private Quaternion startRotation;
        private int hitLayer;
        private float aimWeight;
        private Vector3 aimLineDirection = Vector3.forward;

        public int Section => section;
        public bool IsDead => state == State.Dead;

        /// <summary>
        /// Sight and shot origin: inside the enemy's own capsule (rays starting inside a collider ignore it),
        /// so a shooter facing away can still see and turn. The muzzle is only for the visible aim line.
        /// </summary>
        private Vector3 Eye => transform.position + Vector3.up * 1.5f;

        private void Awake()
        {
            colliders = GetComponentsInChildren<Collider>();
            startPosition = transform.position;
            startRotation = transform.rotation;
            health = maxHealth;
            hitLayer = animator.GetLayerIndex(HitLayerName);
        }

        private void Start()
        {
            player = FindAnyObjectByType<PlayerHealth>();
            SetAimVisual(false, 0f);
        }

        public void ResetState()
        {
            transform.SetPositionAndRotation(startPosition, startRotation);
            health = maxHealth;
            foreach (var c in colliders) c.enabled = true;
            flashUntil = 0f;
            shotFlashUntil = 0f;
            SetMaterial(aliveMaterial);
            // Clear the IK before the Rebind so the next Animator pass starts from a clean Idle pose (also from Exit).
            armAim.ResetPose();
            aimWeight = 0f;
            animator.Rebind();
            Enter(State.Idle);
        }

        public void TakeHit(DamageInfo hit)
        {
            if (state == State.Dead) return;
            health -= hit.Amount;
            if (health <= 0)
            {
                Die();
                return;
            }
            flashUntil = Time.time + 0.1f;
            SetMaterial(hitFlashMaterial);
            animator.Play(HitStateHash, hitLayer, 0f);
        }

        private void Die()
        {
            Enter(State.Dead);
            foreach (var c in colliders) c.enabled = false;
            SetMaterial(deadMaterial);
        }

        private void Update()
        {
            if (state == State.Dead)
            {
                UpdateArmAim();
                return;
            }
            if (flashUntil > 0f && Time.time >= flashUntil)
            {
                flashUntil = 0f;
                SetMaterial(aliveMaterial);
            }
            if (shotFlashUntil > 0f && Time.time >= shotFlashUntil)
            {
                shotFlashUntil = 0f;
                if (state != State.Aiming) aimLine.enabled = false;
            }
            stateTime += Time.deltaTime;
            bool visible = CanSeePlayer(out Vector3 target);

            switch (state)
            {
                case State.Idle:
                    if (visible) Enter(State.Aiming);
                    break;

                case State.Aiming:
                    bool locked = stateTime >= aimSeconds - lockSeconds;
                    if (!locked)
                    {
                        if (!visible)
                        {
                            Enter(State.Idle);
                            break;
                        }
                        lockedDirection = (target - Eye).normalized;
                        TurnToward(target);
                    }
                    float charge = Mathf.Clamp01(stateTime / aimSeconds);
                    SetAimVisual(true, charge);
                    if (stateTime >= aimSeconds) Shoot();
                    break;

                case State.Cooldown:
                    if (visible) TurnToward(target);
                    if (stateTime >= cooldownSeconds) Enter(visible ? State.Aiming : State.Idle);
                    break;
            }
            UpdateArmAim();
        }

        private void UpdateArmAim()
        {
            float dt = Time.deltaTime;
            switch (state)
            {
                case State.Aiming:
                    // On the entry frame lockedDirection still holds the previous shot; it is refreshed from the next frame.
                    if (stateTime > 0f) aimWeight = Mathf.MoveTowards(aimWeight, 1f, dt / AimBlendInSeconds);
                    break;
                case State.Cooldown:
                    if (stateTime > ShotFlashSeconds) aimWeight = Mathf.MoveTowards(aimWeight, 0f, dt / FireBlendOutSeconds);
                    break;
                case State.Dead:
                    aimWeight = Mathf.MoveTowards(aimWeight, 0f, dt / ExitBlendSeconds);
                    break;
                default:
                    aimWeight = Mathf.MoveTowards(aimWeight, 0f, dt / IdleBlendOutSeconds);
                    break;
            }
            // The barrel follows the line the player sees (aim telegraph, then the shot flash); it never steers the shot.
            if (aimLine.enabled) aimLineDirection = (aimLine.GetPosition(1) - aimLine.GetPosition(0)).normalized;
            armAim.SetAim(aimLineDirection, aimWeight);
        }

        private void Enter(State next)
        {
            state = next;
            stateTime = 0f;
            if (next != State.Aiming) SetAimVisual(false, 0f);
            switch (next)
            {
                case State.Idle:
                    animator.CrossFadeInFixedTime(IdleStateHash, IdleBlendOutSeconds);
                    break;
                case State.Aiming:
                    animator.CrossFadeInFixedTime(AimStateHash, AimBlendInSeconds);
                    break;
                case State.Cooldown:
                    animator.Play(FireStateHash, 0, 0f);
                    break;
                case State.Dead:
                    animator.CrossFadeInFixedTime(ExitStateHash, ExitBlendSeconds);
                    break;
            }
        }

        private bool CanSeePlayer(out Vector3 target)
        {
            target = default;
            if (player == null || player.IsDead) return false;
            target = player.transform.position + Vector3.up * 1.4f;
            Vector3 to = target - Eye;
            if (to.magnitude > detectRange) return false;
            return Physics.Raycast(Eye, to.normalized, out RaycastHit hit, detectRange, sightMask, QueryTriggerInteraction.Ignore)
                   && hit.collider.GetComponentInParent<PlayerHealth>() == player;
        }

        private void TurnToward(Vector3 target)
        {
            Vector3 flat = Vector3.ProjectOnPlane(target - transform.position, Vector3.up);
            if (flat.sqrMagnitude < 0.01f) return;
            transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(flat), turnDegreesPerSecond * Time.deltaTime);
        }

        private void Shoot()
        {
            Vector3 end = Eye + lockedDirection * detectRange;
            if (Physics.Raycast(Eye, lockedDirection, out RaycastHit hit, detectRange, sightMask, QueryTriggerInteraction.Ignore))
            {
                end = hit.point;
                var victim = hit.collider.GetComponentInParent<PlayerHealth>();
                if (victim != null) victim.TakeHit(new DamageInfo(1, Eye, displayName));
            }
            Enter(State.Cooldown);
            // Muzzle flash: show the actual shot line briefly at full width.
            aimLine.enabled = true;
            aimLine.widthMultiplier = 0.06f;
            aimLine.SetPosition(0, muzzle.position);
            aimLine.SetPosition(1, end);
            shotFlashUntil = Time.time + ShotFlashSeconds;
        }

        private void SetAimVisual(bool on, float charge)
        {
            if (aimLine != null)
            {
                aimLine.enabled = on;
                if (on)
                {
                    aimLine.widthMultiplier = Mathf.Lerp(0.01f, 0.05f, charge);
                    aimLine.SetPosition(0, muzzle.position);
                    aimLine.SetPosition(1, Eye + lockedDirection * detectRange);
                }
            }
            if (warningLight != null)
            {
                // Blink faster as the shot approaches.
                float rate = Mathf.Lerp(4f, 16f, charge);
                warningLight.enabled = on && Mathf.Repeat(Time.time * rate, 1f) < 0.5f;
            }
        }

        private void SetMaterial(Material m)
        {
            if (m == null) return;
            foreach (var r in bodyRenderers) r.sharedMaterial = m;
        }

        private void OnDrawGizmosSelected()
        {
            Gizmos.color = Color.red;
            Gizmos.DrawWireSphere(transform.position, detectRange);
        }
    }
}
