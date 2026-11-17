using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;

namespace CyberTutorial
{
    /// <summary>
    /// Owns the tutorial run: active checkpoint, death → respawn (docs/Tutorial_Map_Flow.md CP rule), pause, timer/deaths and the exit result.
    /// </summary>
    public class TutorialFlow : MonoBehaviour
    {
        [SerializeField] private PlayerMotor motor;
        [SerializeField] private PlayerHealth health;
        [SerializeField] private PlayerWeapons weapons;
        [SerializeField] private TutorialHUD hud;
        [Tooltip("All checkpoints, any order; the lowest section is the start.")]
        [SerializeField] private Checkpoint[] checkpoints;
        [Tooltip("Death screen time before respawning (design target: moving again within 2 s).")]
        [SerializeField] private float respawnDelay = 1.2f;

        private readonly List<ISectionResettable> resettables = new();
        private InputAction pauseAction;
        private Checkpoint current;
        private TutorialZone activeHint;
        private float elapsed;
        private float respawnAt = -1f;
        private bool paused;
        private bool finished;

        public int Deaths { get; private set; }
        public float Elapsed => elapsed;
        public Checkpoint Current => current;

        private void Start()
        {
            pauseAction = motor.Map.FindAction("Pause", true);
            foreach (var behaviour in FindObjectsByType<MonoBehaviour>(FindObjectsSortMode.None))
                if (behaviour is ISectionResettable r) resettables.Add(r);
            current = checkpoints[0];
            foreach (var cp in checkpoints)
                if (cp.Section < current.Section) current = cp;
            current.SetActiveVisual(true);
            health.Died += OnDied;
            health.Damaged += hud.ShowDamage;
        }

        private void OnDestroy()
        {
            Time.timeScale = 1f;
            if (health != null)
            {
                health.Died -= OnDied;
                health.Damaged -= hud.ShowDamage;
            }
        }

        private void Update()
        {
            var keyboard = Keyboard.current;
            bool confirm = keyboard != null && (keyboard.enterKey.wasPressedThisFrame || keyboard.numpadEnterKey.wasPressedThisFrame);

            if (finished)
            {
                if (confirm) SceneManager.LoadScene(gameObject.scene.name);
                return;
            }

            if (pauseAction.WasPressedThisFrame() && respawnAt < 0f) SetPaused(!paused);
            if (paused)
            {
                if (confirm)
                {
                    SetPaused(false);
                    Respawn();
                }
                return;
            }

            if (respawnAt > 0f)
            {
                if (Time.time >= respawnAt) Respawn();
                return;
            }

            elapsed += Time.deltaTime;
            hud.SetRunStats(elapsed, Deaths);
            if (motor.IsGrounded && !health.IsDead) CheckArrival();
        }

        private void CheckArrival()
        {
            Vector3 p = motor.transform.position;
            Checkpoint best = null;
            foreach (var cp in checkpoints)
                if (cp.Section > current.Section && cp.Contains(p) && (best == null || cp.Section > best.Section)) best = cp;
            if (best != null) Reach(best);
        }

        private void Reach(Checkpoint checkpoint)
        {
            if (finished) return;
            current.SetActiveVisual(false);
            current = checkpoint;
            current.SetActiveVisual(true);
            health.Restore();
            weapons.ResetLoadout();
            hud.Toast($"{checkpoint.Label} — 체크포인트, 체력·단검 복원");
        }

        public void ShowHint(TutorialZone zone)
        {
            activeHint = zone;
            hud.SetHint(zone.Hint);
        }

        public void HideHint(TutorialZone zone)
        {
            if (activeHint != zone) return;
            activeHint = null;
            hud.SetHint(null);
        }

        public void Finish()
        {
            if (finished || health.IsDead) return;
            finished = true;
            motor.InputLocked = true;
            hud.SetHint(null);
            hud.ShowCenter($"탈출 완료\n\n시간 {FormatTime(elapsed)} · 사망 {Deaths}회\n\nEnter: 처음부터 다시");
        }

        private void OnDied(string cause)
        {
            Deaths++;
            motor.InputLocked = true;
            respawnAt = Time.time + respawnDelay;
            string reason = cause == "추락" ? "추락" : $"{cause}에게 3회 피격";
            hud.ShowCenter($"사망 — {reason}\n\n체크포인트에서 다시 시작합니다");
        }

        private void Respawn()
        {
            respawnAt = -1f;
            foreach (var r in resettables)
                if (r.Section >= current.Section) r.ResetState();
            foreach (var k in FindObjectsByType<KnifeProjectile>(FindObjectsSortMode.None)) Destroy(k.gameObject);

            motor.Teleport(current.SpawnPoint);
            health.Restore();
            weapons.ResetLoadout();
            activeHint = null;
            hud.SetHint(null);
            hud.ClearCenter();
            motor.InputLocked = false;
        }

        private void SetPaused(bool value)
        {
            paused = value;
            Time.timeScale = paused ? 0f : 1f;
            motor.InputLocked = paused;
            PlayerMotor.SetCursorLocked(!paused);
            if (paused) hud.ShowCenter("일시정지\n\nEsc: 계속 · Enter: 체크포인트에서 다시");
            else hud.ClearCenter();
        }

        private static string FormatTime(float seconds) => $"{(int)(seconds / 60f)}:{seconds % 60f:00.0}";
    }
}
