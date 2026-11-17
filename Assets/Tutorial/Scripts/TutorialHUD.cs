using UnityEngine;
using UnityEngine.UI;

namespace CyberTutorial
{
    /// <summary>Blockout HUD (docs/Player_Spec.md §6): health pips, weapon/ammo/throwables, hit direction, last-pip warning, wall-run timer, hints and center messages.</summary>
    public class TutorialHUD : MonoBehaviour
    {
        [SerializeField] private PlayerHealth health;
        [SerializeField] private PlayerWeapons weapons;
        [SerializeField] private PlayerMotor motor;

        [Header("Text")]
        [SerializeField] private Text healthText;
        [SerializeField] private Text weaponText;
        [SerializeField] private Text throwText;
        [SerializeField] private Text runText;
        [SerializeField] private Text moveText;
        [SerializeField] private Text hintText;
        [SerializeField] private Text toastText;
        [SerializeField] private Text centerText;

        [Header("Feedback")]
        [SerializeField] private Image damageFront;
        [SerializeField] private Image damageBack;
        [SerializeField] private Image damageLeft;
        [SerializeField] private Image damageRight;
        [SerializeField] private Image lowHealthOverlay;
        [SerializeField] private RectTransform wallRunBar;
        [SerializeField] private float damageFadeSeconds = 0.8f;
        [SerializeField] private float toastSeconds = 2f;

        private float toastUntil;
        private float frontHit, backHit, leftHit, rightHit;

        private void Awake()
        {
            // Korean glyphs: prefer an installed Korean OS font over the built-in Latin font.
            var font = Font.CreateDynamicFontFromOSFont(new[] { "Malgun Gothic", "맑은 고딕", "Segoe UI" }, 32);
            if (font != null)
                foreach (var t in GetComponentsInChildren<Text>(true)) t.font = font;
            SetHint(null);
            ClearCenter();
            toastText.text = string.Empty;
        }

        private void Update()
        {
            healthText.text = "체력 " + new string('■', health.Current) + new string('□', health.Max - health.Current);
            int combo = weapons.ComboStep;
            weaponText.text = combo > 0 ? $"카타나  콤보 {combo}" : weapons.IsGuarding ? "카타나  가드" : "카타나";
            throwText.text = $"[Q] 단검 {weapons.Knives}";
            moveText.text = $"[Ctrl] 대시 {(motor.DashReady ? "●" : "○")}   공중 점프 {(motor.IsGrounded || motor.AirJumpsLeft > 0 ? "●" : "○")}{(motor.IsWalking ? "   걷기" : string.Empty)}";

            float dt = Time.unscaledDeltaTime / damageFadeSeconds;
            frontHit = Mathf.Max(0f, frontHit - dt);
            backHit = Mathf.Max(0f, backHit - dt);
            leftHit = Mathf.Max(0f, leftHit - dt);
            rightHit = Mathf.Max(0f, rightHit - dt);
            SetAlpha(damageFront, frontHit * 0.7f);
            SetAlpha(damageBack, backHit * 0.7f);
            SetAlpha(damageLeft, leftHit * 0.7f);
            SetAlpha(damageRight, rightHit * 0.7f);

            bool lastPip = health.Current == 1 && !health.IsDead;
            SetAlpha(lowHealthOverlay, lastPip ? 0.12f + 0.08f * Mathf.Sin(Time.unscaledTime * 6f) : 0f);

            wallRunBar.gameObject.SetActive(motor.IsWallRunning);
            if (motor.IsWallRunning) wallRunBar.localScale = new Vector3(motor.WallRunRemaining01, 1f, 1f);

            if (toastUntil > 0f && Time.unscaledTime >= toastUntil)
            {
                toastUntil = 0f;
                toastText.text = string.Empty;
            }
        }

        public void ShowDamage(DamageInfo hit)
        {
            Vector3 local = motor.transform.InverseTransformPoint(hit.SourcePosition);
            float angle = Mathf.Atan2(local.x, local.z) * Mathf.Rad2Deg;
            if (Mathf.Abs(angle) <= 45f) frontHit = 1f;
            else if (Mathf.Abs(angle) >= 135f) backHit = 1f;
            else if (angle > 0f) rightHit = 1f;
            else leftHit = 1f;
        }

        public void SetRunStats(float elapsed, int deaths)
        {
            runText.text = $"{(int)(elapsed / 60f)}:{elapsed % 60f:00.0}   사망 {deaths}";
        }

        public void SetHint(string text)
        {
            hintText.text = text ?? string.Empty;
            hintText.transform.parent.gameObject.SetActive(!string.IsNullOrEmpty(text));
        }

        public void Toast(string text)
        {
            toastText.text = text;
            toastUntil = Time.unscaledTime + toastSeconds;
        }

        public void ShowCenter(string text)
        {
            centerText.text = text;
            centerText.transform.parent.gameObject.SetActive(true);
        }

        public void ClearCenter()
        {
            centerText.text = string.Empty;
            centerText.transform.parent.gameObject.SetActive(false);
        }

        private static void SetAlpha(Image image, float alpha)
        {
            var c = image.color;
            c.a = alpha;
            image.color = c;
        }
    }
}
