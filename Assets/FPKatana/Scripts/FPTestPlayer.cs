using UnityEngine;
using UnityEngine.InputSystem;

namespace FPKatana
{
    /// <summary>
    /// Minimal first-person test controller (Input System WASD + mouse look on a CharacterController).
    /// Drives the katana viewmodel Animator: "Speed" (horizontal m/s) selects Idle/Walk and
    /// "WalkSpeedMul" scales FP_Walk playback (idle_walk_r2 README_ENGINE.md section 7: clip is authored for 2.4 m/s).
    /// </summary>
    [RequireComponent(typeof(CharacterController))]
    public class FPTestPlayer : MonoBehaviour
    {
        // FP_Walk r2 is authored at 2.4 m/s (0.80 m stride, 180 steps/min); usable multiplier range 0.85-1.2.
        private const float ClipWalkSpeed = 2.4f;
        private const float MinWalkSpeedMul = 0.85f;
        private const float MaxWalkSpeedMul = 1.2f;
        private const float MaxPitch = 85f;

        private static readonly int SpeedId = Animator.StringToHash("Speed");
        private static readonly int WalkSpeedMulId = Animator.StringToHash("WalkSpeedMul");

        [SerializeField] private InputActionAsset actions;
        [SerializeField] private Transform cameraPivot;
        [SerializeField] private Animator viewmodelAnimator;
        [SerializeField] private float walkSpeed = 2.4f;
        [SerializeField] private float sprintSpeed = 2.88f;
        [SerializeField] private float acceleration = 8f;
        [SerializeField] private float lookSensitivity = 0.1f;
        [Tooltip("QA: walk forward at walkSpeed without input (for hands-free capture of the walk cycle).")]
        [SerializeField] private bool autoWalkForward;

        private CharacterController controller;
        private InputAction moveAction;
        private InputAction lookAction;
        private InputAction sprintAction;
        private Vector3 horizontalVelocity;
        private float verticalVelocity;
        private float yaw;
        private float pitch;

        public bool AutoWalkForward
        {
            get => autoWalkForward;
            set => autoWalkForward = value;
        }

        private void Awake()
        {
            controller = GetComponent<CharacterController>();
            var map = actions.FindActionMap("Player", true);
            moveAction = map.FindAction("Move", true);
            lookAction = map.FindAction("Look", true);
            sprintAction = map.FindAction("Sprint", true);
            yaw = transform.eulerAngles.y;
            pitch = cameraPivot.localEulerAngles.x;
            if (pitch > 180f) pitch -= 360f;
        }

        private void OnEnable()
        {
            moveAction.Enable();
            lookAction.Enable();
            sprintAction.Enable();
            Cursor.lockState = CursorLockMode.Locked;
            Cursor.visible = false;
        }

        private void OnDisable()
        {
            moveAction.Disable();
            lookAction.Disable();
            sprintAction.Disable();
            Cursor.lockState = CursorLockMode.None;
            Cursor.visible = true;
        }

        private void Update()
        {
            UpdateCursorLock();
            if (Cursor.lockState == CursorLockMode.Locked)
            {
                Vector2 look = lookAction.ReadValue<Vector2>() * lookSensitivity;
                yaw += look.x;
                pitch = Mathf.Clamp(pitch - look.y, -MaxPitch, MaxPitch);
                transform.rotation = Quaternion.Euler(0f, yaw, 0f);
                cameraPivot.localRotation = Quaternion.Euler(pitch, 0f, 0f);
            }

            Vector2 move = autoWalkForward ? Vector2.up : Vector2.ClampMagnitude(moveAction.ReadValue<Vector2>(), 1f);
            float speed = !autoWalkForward && sprintAction.IsPressed() ? sprintSpeed : walkSpeed;
            Vector3 target = (transform.right * move.x + transform.forward * move.y) * speed;
            horizontalVelocity = Vector3.MoveTowards(horizontalVelocity, target, acceleration * Time.deltaTime);

            verticalVelocity = controller.isGrounded ? -1f : verticalVelocity + Physics.gravity.y * Time.deltaTime;
            controller.Move((horizontalVelocity + Vector3.up * verticalVelocity) * Time.deltaTime);

            Vector3 actual = controller.velocity;
            float planarSpeed = new Vector2(actual.x, actual.z).magnitude;
            viewmodelAnimator.SetFloat(SpeedId, planarSpeed);
            viewmodelAnimator.SetFloat(WalkSpeedMulId, Mathf.Clamp(planarSpeed / ClipWalkSpeed, MinWalkSpeedMul, MaxWalkSpeedMul));
        }

        private static void UpdateCursorLock()
        {
            var keyboard = Keyboard.current;
            var mouse = Mouse.current;
            if (keyboard != null && keyboard.escapeKey.wasPressedThisFrame)
            {
                Cursor.lockState = CursorLockMode.None;
                Cursor.visible = true;
            }
            else if (mouse != null && mouse.leftButton.wasPressedThisFrame && Cursor.lockState != CursorLockMode.Locked)
            {
                Cursor.lockState = CursorLockMode.Locked;
                Cursor.visible = false;
            }
        }
    }
}
