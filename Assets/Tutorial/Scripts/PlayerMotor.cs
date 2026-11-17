using System;
using UnityEngine;
using UnityEngine.InputSystem;

namespace CyberTutorial
{
    /// <summary>
    /// First-person movement (docs/Player_Spec.md §2–3): walk / run / sprint / jump + double jump / dash / ledge mantle / crouch
    /// on a CharacterController, plus wall running on any vertical static wall.
    /// Speeds are tuned for a fast, Cyberpunk-2077-style feel: quick acceleration, strong air control, short dash cooldown.
    /// </summary>
    [RequireComponent(typeof(CharacterController))]
    public class PlayerMotor : MonoBehaviour
    {
        private const float MaxPitch = 85f;
        private const float GroundStickVelocity = -2f;
        private const float CoyoteSeconds = 0.12f;
        private const float MantleMaxSeconds = 0.6f;

        [SerializeField] private InputActionAsset actions;
        [SerializeField] private Transform cameraPivot;
        [Tooltip("Rolled during wall runs; the parent of the camera and viewmodel.")]
        [SerializeField] private Transform cameraRoll;

        [Header("Ground")]
        [Tooltip("Toggled with the Walk action; sprinting cancels it.")]
        [SerializeField] private float walkSpeed = 3.2f;
        [SerializeField] private float runSpeed = 7.5f;
        [SerializeField] private float sprintSpeed = 11f;
        [SerializeField] private float crouchSpeed = 4f;
        [SerializeField] private float groundAcceleration = 90f;
        [SerializeField] private float airAcceleration = 30f;
        [SerializeField] private float jumpHeight = 1.6f;
        [SerializeField] private float gravity = 24f;
        [SerializeField] private float standHeight = 1.8f;
        [SerializeField] private float crouchHeight = 1.1f;
        [SerializeField] private float eyeHeight = 1.6f;
        [SerializeField] private float lookSensitivity = 0.1f;

        [Header("Double jump")]
        [SerializeField] private int airJumps = 1;
        [SerializeField] private float airJumpHeight = 1.6f;

        [Header("Dash")]
        [SerializeField] private float dashDistance = 8f;
        [SerializeField] private float dashSeconds = 0.16f;
        [SerializeField] private float dashCooldown = 0.45f;
        [Tooltip("Air dashes per airtime; refilled on landing or wall run.")]
        [SerializeField] private int airDashes = 1;

        [Header("Mantle")]
        [Tooltip("Highest ledge (above the feet) the player can pull up onto while airborne.")]
        [SerializeField] private float mantleReach = 2f;
        [SerializeField] private float mantleSpeed = 11f;

        [Header("Wall run")]
        [SerializeField] private float wallRunMaxSeconds = 1.8f;
        [Tooltip("Max angle between the travel direction and the wall plane when attaching.")]
        [SerializeField] private float wallRunMaxEntryAngle = 60f;
        [SerializeField] private float wallRunMinSpeed = 3f;
        [SerializeField] private float wallRunEntryUpVelocity = 3.5f;
        [SerializeField] private float wallRunGravity = 5f;
        [SerializeField] private float wallJumpSideVelocity = 6f;
        [SerializeField] private float wallProbeDistance = 0.6f;
        [Tooltip("A new wall run needs a wall whose normal differs at least this much from the last one (until landing).")]
        [SerializeField] private float wallReentryAngle = 35f;
        [SerializeField] private float wallRunCameraRoll = 8f;
        [SerializeField] private float cameraRollSpeed = 60f;

        private CharacterController controller;
        private InputActionMap map;
        private InputAction moveAction;
        private InputAction lookAction;
        private InputAction jumpAction;
        private InputAction sprintAction;
        private InputAction crouchAction;
        private InputAction dashAction;
        private InputAction walkAction;

        private Vector3 planarVelocity;
        private float verticalVelocity;
        private float yaw;
        private float pitch;
        private float lastGroundedTime = float.NegativeInfinity;
        private bool grounded;
        private bool crouching;
        private bool walking;
        private int airJumpsLeft;
        private int airDashesLeft;

        private bool dashing;
        private float dashEndTime;
        private float nextDashTime;
        private Vector3 dashDirection;

        private bool mantling;
        private float mantleStartTime;
        private Vector3 mantleTarget;

        private bool wallRunning;
        private float wallRunTime;
        private Vector3 wallNormal;
        private bool hasLastWall;
        private Vector3 lastWallNormal;
        private float roll;

        public InputActionMap Map
        {
            get
            {
                if (map == null) map = actions.FindActionMap("Player", true);
                return map;
            }
        }

        /// <summary>Movement and look are ignored while true (pause, death, result screen).</summary>
        public bool InputLocked { get; set; }
        public bool IsGrounded => grounded;
        public bool IsWalking => walking;
        public bool IsWallRunning => wallRunning;
        public bool IsDashing => dashing;
        public bool IsMantling => mantling;
        public float WallRunRemaining01 => wallRunning ? 1f - wallRunTime / wallRunMaxSeconds : 0f;
        /// <summary>True when a dash can start now (cooldown over and, in the air, a charge left).</summary>
        public bool DashReady => Time.time >= nextDashTime && (grounded || airDashesLeft > 0);
        public int AirJumpsLeft => airJumpsLeft;
        public Transform CameraPivot => cameraPivot;
        public Vector3 Velocity => planarVelocity + Vector3.up * verticalVelocity;
        public float RunSpeed => runSpeed;

        /// <summary>Raised when a ground, air or wall jump starts.</summary>
        public event Action Jumped;
        /// <summary>Raised on the frame the player touches the ground after being airborne.</summary>
        public event Action Landed;
        public event Action Dashed;

        private void Awake()
        {
            controller = GetComponent<CharacterController>();
            moveAction = Map.FindAction("Move", true);
            lookAction = Map.FindAction("Look", true);
            jumpAction = Map.FindAction("Jump", true);
            sprintAction = Map.FindAction("Sprint", true);
            crouchAction = Map.FindAction("Crouch", true);
            dashAction = Map.FindAction("Dash", true);
            walkAction = Map.FindAction("Walk", true);
            yaw = transform.eulerAngles.y;
            RefillAirMoves();
        }

        private void OnEnable()
        {
            Map.Enable();
            SetCursorLocked(true);
        }

        private void OnDisable()
        {
            Map.Disable();
            SetCursorLocked(false);
        }

        public static void SetCursorLocked(bool locked)
        {
            Cursor.lockState = locked ? CursorLockMode.Locked : CursorLockMode.None;
            Cursor.visible = !locked;
        }

        /// <summary>Moves the player to a spawn point and clears all momentum and movement state.</summary>
        public void Teleport(Transform spawn)
        {
            controller.enabled = false;
            transform.SetPositionAndRotation(spawn.position, Quaternion.Euler(0f, spawn.eulerAngles.y, 0f));
            controller.enabled = true;
            yaw = spawn.eulerAngles.y;
            pitch = 0f;
            cameraPivot.localRotation = Quaternion.identity;
            planarVelocity = Vector3.zero;
            verticalVelocity = 0f;
            dashing = false;
            mantling = false;
            wallRunning = false;
            hasLastWall = false;
            nextDashTime = 0f;
            RefillAirMoves();
            roll = 0f;
            if (cameraRoll != null) cameraRoll.localRotation = Quaternion.identity;
            SetCrouch(false);
        }

        private void Update()
        {
            if (Time.deltaTime <= 0f) return;
            float dt = Time.deltaTime;

            Vector2 move = Vector2.zero;
            if (!InputLocked)
            {
                Vector2 look = lookAction.ReadValue<Vector2>() * lookSensitivity;
                yaw += look.x;
                pitch = Mathf.Clamp(pitch - look.y, -MaxPitch, MaxPitch);
                transform.rotation = Quaternion.Euler(0f, yaw, 0f);
                cameraPivot.localRotation = Quaternion.Euler(pitch, 0f, 0f);
                move = Vector2.ClampMagnitude(moveAction.ReadValue<Vector2>(), 1f);
                if (walkAction.WasPressedThisFrame()) walking = !walking;
            }

            bool wasGrounded = grounded;
            grounded = controller.isGrounded;
            if (grounded)
            {
                lastGroundedTime = Time.time;
                hasLastWall = false;
                wallRunning = false;
                RefillAirMoves();
                if (!wasGrounded) Landed?.Invoke();
            }

            if (mantling)
            {
                UpdateMantle(dt);
                UpdateCameraRoll(dt);
                return;
            }

            if (!InputLocked) UpdateCrouch();
            bool jumpPressed = !InputLocked && jumpAction.WasPressedThisFrame();
            bool dashPressed = !InputLocked && dashAction.WasPressedThisFrame();

            if (dashPressed && DashReady && !crouching) StartDash(move);

            if (dashing) UpdateDash();
            else if (wallRunning) UpdateWallRun(move, jumpPressed, dt);
            else
            {
                UpdateFreeMove(move, jumpPressed, dt);
                if (!grounded && !TryStartMantle(move)) TryStartWallRun(move);
            }

            if (!mantling)
            {
                controller.Move((planarVelocity + Vector3.up * verticalVelocity) * dt);
                if ((controller.collisionFlags & CollisionFlags.Above) != 0 && verticalVelocity > 0f) verticalVelocity = 0f;
            }

            UpdateCameraRoll(dt);
        }

        private void RefillAirMoves()
        {
            airJumpsLeft = airJumps;
            airDashesLeft = airDashes;
        }

        private void UpdateFreeMove(Vector2 move, bool jumpPressed, float dt)
        {
            bool sprint = sprintAction.IsPressed() && !InputLocked;
            if (sprint) walking = false;
            float speed = crouching ? crouchSpeed : sprint ? sprintSpeed : walking ? walkSpeed : runSpeed;
            Vector3 target = (transform.right * move.x + transform.forward * move.y) * speed;

            if (grounded)
            {
                planarVelocity = Vector3.MoveTowards(planarVelocity, target, groundAcceleration * dt);
                verticalVelocity = GroundStickVelocity;
            }
            else
            {
                // Keep momentum (wall jump, dash) when there is no input; steer toward input otherwise.
                if (move.sqrMagnitude > 0.01f)
                {
                    float keep = Mathf.Max(planarVelocity.magnitude, speed);
                    planarVelocity = Vector3.ClampMagnitude(Vector3.MoveTowards(planarVelocity, target.normalized * keep, airAcceleration * dt), keep);
                }
                verticalVelocity -= gravity * dt;
            }

            if (!jumpPressed || crouching) return;
            if (Time.time - lastGroundedTime <= CoyoteSeconds)
            {
                verticalVelocity = Mathf.Sqrt(2f * gravity * jumpHeight);
                lastGroundedTime = float.NegativeInfinity;
                Jumped?.Invoke();
            }
            else if (airJumpsLeft > 0)
            {
                airJumpsLeft--;
                verticalVelocity = Mathf.Sqrt(2f * gravity * airJumpHeight);
                // A double jump also re-aims horizontal momentum toward the current input.
                if (move.sqrMagnitude > 0.01f) planarVelocity = target.normalized * Mathf.Max(planarVelocity.magnitude, runSpeed);
                Jumped?.Invoke();
            }
        }

        private void StartDash(Vector2 move)
        {
            Vector3 dir = transform.right * move.x + transform.forward * move.y;
            dashDirection = dir.sqrMagnitude > 0.01f ? dir.normalized : transform.forward;
            if (!grounded) airDashesLeft--;
            dashing = true;
            wallRunning = false;
            dashEndTime = Time.time + dashSeconds;
            nextDashTime = Time.time + dashCooldown;
            Dashed?.Invoke();
        }

        private void UpdateDash()
        {
            planarVelocity = dashDirection * (dashDistance / dashSeconds);
            verticalVelocity = 0f;
            if (Time.time < dashEndTime) return;
            dashing = false;
            planarVelocity = dashDirection * sprintSpeed;
        }

        private bool TryStartMantle(Vector2 move)
        {
            if (move.y < 0.1f || crouching) return false;
            Vector3 feet = transform.position;
            Vector3 forward = transform.forward;
            Vector3 chest = feet + Vector3.up * 1.0f;
            if (!Physics.Raycast(chest, forward, out RaycastHit wall, controller.radius + 0.5f, ~0, QueryTriggerInteraction.Ignore)) return false;
            if (Mathf.Abs(wall.normal.y) > 0.3f || Vector3.Angle(-wall.normal, forward) > 45f || !IsStaticWorld(wall.collider)) return false;

            Vector3 above = wall.point - Vector3.ProjectOnPlane(wall.normal, Vector3.up).normalized * 0.4f;
            above.y = feet.y + mantleReach + 0.1f;
            if (!Physics.Raycast(above, Vector3.down, out RaycastHit ledge, mantleReach + 0.1f, ~0, QueryTriggerInteraction.Ignore)) return false;
            float height = ledge.point.y - feet.y;
            if (ledge.normal.y < 0.7f || height < 0.4f || height > mantleReach) return false;
            Vector3 bottom = ledge.point + Vector3.up * (controller.radius + 0.05f);
            Vector3 top = ledge.point + Vector3.up * (standHeight - controller.radius);
            if (Physics.CheckCapsule(bottom, top, controller.radius * 0.9f, ~0, QueryTriggerInteraction.Ignore)) return false;

            mantling = true;
            mantleStartTime = Time.time;
            mantleTarget = ledge.point + forward * 0.3f + Vector3.up * 0.05f;
            planarVelocity = Vector3.zero;
            verticalVelocity = 0f;
            return true;
        }

        private void UpdateMantle(float dt)
        {
            Vector3 pos = transform.position;
            Vector3 step;
            if (pos.y < mantleTarget.y) step = Vector3.up * Mathf.Min(mantleSpeed * dt, mantleTarget.y - pos.y + 0.01f);
            else
            {
                Vector3 flat = new Vector3(mantleTarget.x - pos.x, 0f, mantleTarget.z - pos.z);
                step = Vector3.ClampMagnitude(flat, mantleSpeed * dt);
                if (flat.magnitude < 0.05f) EndMantle();
            }
            controller.Move(step);
            if (Time.time - mantleStartTime > MantleMaxSeconds) EndMantle();
        }

        private void EndMantle()
        {
            if (!mantling) return;
            mantling = false;
            planarVelocity = transform.forward * runSpeed * 0.5f;
            verticalVelocity = 0f;
            RefillAirMoves();
        }

        private void TryStartWallRun(Vector2 move)
        {
            if (move.y < 0.1f || crouching) return;
            Vector3 travel = planarVelocity;
            if (travel.magnitude < wallRunMinSpeed) return;
            if (!ProbeWall(transform.right, out RaycastHit hit) && !ProbeWall(-transform.right, out hit)) return;

            Vector3 normal = Vector3.ProjectOnPlane(hit.normal, Vector3.up).normalized;
            if (hasLastWall && Vector3.Angle(normal, lastWallNormal) < wallReentryAngle) return;
            // Angle between travel direction and the wall plane = 90° - angle to the normal.
            float angleToPlane = 90f - Vector3.Angle(-normal, travel.normalized);
            if (angleToPlane > wallRunMaxEntryAngle) return;

            wallRunning = true;
            wallRunTime = 0f;
            wallNormal = normal;
            RefillAirMoves();
            Vector3 along = Vector3.ProjectOnPlane(travel, normal).normalized;
            planarVelocity = along * Mathf.Max(travel.magnitude, runSpeed);
            // Small fixed lift (≈1.2 m arc) regardless of how fast the player was rising, so wall runs never become a climb.
            verticalVelocity = Mathf.Clamp(verticalVelocity, 0f, wallRunEntryUpVelocity);
        }

        private bool ProbeWall(Vector3 direction, out RaycastHit hit)
        {
            Vector3 origin = transform.position + Vector3.up * (controller.height * 0.5f);
            if (Physics.Raycast(origin, direction, out hit, controller.radius + wallProbeDistance, ~0, QueryTriggerInteraction.Ignore)
                && Mathf.Abs(hit.normal.y) < 0.2f
                && IsStaticWorld(hit.collider))
                return true;
            hit = default;
            return false;
        }

        /// <summary>Any level geometry counts as a wall; enemies, targets and physics props do not.</summary>
        private static bool IsStaticWorld(Collider col) =>
            col.attachedRigidbody == null && col.GetComponentInParent<IDamageable>() == null;

        private void UpdateWallRun(Vector2 move, bool jumpPressed, float dt)
        {
            wallRunTime += dt;
            if (jumpPressed)
            {
                Vector3 along = planarVelocity;
                EndWallRun();
                planarVelocity = along + wallNormal * wallJumpSideVelocity;
                verticalVelocity = Mathf.Sqrt(2f * gravity * jumpHeight);
                Jumped?.Invoke();
                return;
            }

            // Curved walls are many segments: stay attached while the wall normal keeps roughly the same direction.
            bool stillOnWall = ProbeWall(-wallNormal, out RaycastHit hit)
                               && Vector3.Angle(Vector3.ProjectOnPlane(hit.normal, Vector3.up), wallNormal) < 30f;
            if (!stillOnWall || move.y < 0.1f || wallRunTime >= wallRunMaxSeconds)
            {
                EndWallRun();
                return;
            }

            wallNormal = Vector3.ProjectOnPlane(hit.normal, Vector3.up).normalized;
            Vector3 dir = Vector3.ProjectOnPlane(planarVelocity, wallNormal).normalized;
            planarVelocity = dir * Mathf.Max(planarVelocity.magnitude, runSpeed) - wallNormal * 1f; // slight pull keeps contact
            verticalVelocity -= wallRunGravity * dt;
        }

        private void EndWallRun()
        {
            if (!wallRunning) return;
            wallRunning = false;
            hasLastWall = true;
            lastWallNormal = wallNormal;
        }

        private void UpdateCrouch()
        {
            bool wantCrouch = crouchAction.IsPressed() && grounded;
            if (wantCrouch != crouching) SetCrouch(wantCrouch);
        }

        private void SetCrouch(bool value)
        {
            if (!value && crouching)
            {
                // Stand only when there is headroom.
                Vector3 origin = transform.position + Vector3.up * (crouchHeight - controller.radius);
                if (Physics.SphereCast(origin, controller.radius * 0.9f, Vector3.up, out _, standHeight - crouchHeight, ~0, QueryTriggerInteraction.Ignore))
                    return;
            }
            crouching = value;
            float h = crouching ? crouchHeight : standHeight;
            controller.height = h;
            controller.center = new Vector3(0f, h * 0.5f, 0f);
            cameraPivot.localPosition = new Vector3(0f, eyeHeight - (standHeight - h), 0f);
        }

        private void UpdateCameraRoll(float dt)
        {
            if (cameraRoll == null) return;
            float target = 0f;
            if (wallRunning) target = Vector3.Dot(wallNormal, transform.right) > 0f ? -wallRunCameraRoll : wallRunCameraRoll;
            roll = Mathf.MoveTowards(roll, target, cameraRollSpeed * dt);
            cameraRoll.localRotation = Quaternion.Euler(0f, 0f, roll);
        }
    }
}
