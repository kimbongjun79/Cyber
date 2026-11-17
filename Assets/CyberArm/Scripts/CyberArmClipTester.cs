using UnityEngine;
using UnityEngine.InputSystem;

namespace CyberArm
{
    /// <summary>
    /// Test-scene driver for the CyberArm viewmodel: picks one of the 16 takes by key, shows the clip / frame / katana slot on screen.
    /// Keys (Input System): 1-9, 0, Q, W, E, R, T, Y = takes 1-16; Left/Right = previous/next; Space = replay;
    /// hold G = Dash with its f10-22 loop (Dash_In -> Dash_Loop while held -> Dash_Out); P = pause; '.' = +1 frame (fires events),
    /// ',' = -1 frame (no events); F = effect tables on/off; H = help on/off.
    /// Before a take starts the katana is put where that take starts (Draw: scabbard, every other take: hand); the switches inside
    /// Draw / Sheathe come from the clips' AnimationEvents.
    /// </summary>
    public class CyberArmClipTester : MonoBehaviour
    {
        public static readonly string[] Takes =
        {
            "Katana_Attack3", "Katana_Recover_After1", "Katana_Recover_After2", "Katana_Dash", "Katana_GuardEnter", "Katana_GuardHold",
            "Katana_GuardHit", "Katana_GuardHitHeavy", "Katana_GuardHitLeft", "Katana_GuardExit", "Katana_GuardSlam", "Katana_JumpStart",
            "Katana_JumpAir", "Katana_JumpLand", "Katana_Draw", "Katana_Sheathe",
        };
        private static readonly Key[] TakeKeys =
        {
            Key.Digit1, Key.Digit2, Key.Digit3, Key.Digit4, Key.Digit5, Key.Digit6, Key.Digit7, Key.Digit8, Key.Digit9, Key.Digit0,
            Key.Q, Key.W, Key.E, Key.R, Key.T, Key.Y,
        };
        private static readonly string[] KeyLabels = { "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "Q", "W", "E", "R", "T", "Y" };
        public const string DashInState = "Katana_Dash_In";
        public const string DashHoldParameter = "DashHold";
        private static readonly int DashHoldId = Animator.StringToHash(DashHoldParameter);

        [SerializeField] private Animator animator;
        [SerializeField] private CyberArmKatanaSockets sockets;
        [SerializeField] private CyberArmFxPlayer fx;
        [SerializeField] private int startTake = 5;
        [SerializeField] private bool showHelp = true;

        private int current;
        private bool paused;
        private GUIStyle style;

        public string CurrentState { get; private set; }
        public bool Paused => paused;

        private void Start()
        {
            current = Mathf.Clamp(startTake, 0, Takes.Length - 1);
            PlayTake(current);
        }

        private void Update()
        {
            var kb = Keyboard.current;
            if (kb == null) return;
            for (int i = 0; i < TakeKeys.Length; i++)
                if (kb[TakeKeys[i]].wasPressedThisFrame) PlayTake(i);
            if (kb.rightArrowKey.wasPressedThisFrame) PlayTake((current + 1) % Takes.Length);
            if (kb.leftArrowKey.wasPressedThisFrame) PlayTake((current + Takes.Length - 1) % Takes.Length);
            if (kb.spaceKey.wasPressedThisFrame) PlayTake(current);
            if (kb.gKey.wasPressedThisFrame) PlayDashLoop();
            animator.SetBool(DashHoldId, kb.gKey.isPressed);
            if (kb.pKey.wasPressedThisFrame) SetPaused(!paused);
            if (kb.periodKey.wasPressedThisFrame) StepFrames(1);
            if (kb.commaKey.wasPressedThisFrame) StepFrames(-1);
            if (kb.fKey.wasPressedThisFrame) fx.FxEnabled = !fx.FxEnabled;
            if (kb.hKey.wasPressedThisFrame) showHelp = !showHelp;
        }

        /// <summary>Starts take <paramref name="index"/> (0-15) from frame 0 with the katana where the take starts.</summary>
        public void PlayTake(int index)
        {
            current = index;
            string take = Takes[index];
            if (take == "Katana_Draw") sockets.KatanaToScabbard();
            else sockets.KatanaToHand();
            Play(take);
        }

        /// <summary>Dash with the loop range: Dash_In (f0-10) -> Dash_Loop (f10-22) while DashHold -> Dash_Out (f22-30).</summary>
        public void PlayDashLoop()
        {
            current = System.Array.IndexOf(Takes, "Katana_Dash");
            sockets.KatanaToHand();
            Play(DashInState);
        }

        private void Play(string state)
        {
            CurrentState = state;
            animator.Play(state, 0, 0f);
            animator.speed = paused ? 0f : 1f;
            if (paused) animator.Update(0f);
        }

        public void SetPaused(bool value)
        {
            paused = value;
            animator.speed = paused ? 0f : 1f;
        }

        /// <summary>QA: take <paramref name="index"/> paused at <paramref name="frame"/>, reached by advancing from f0 so the clip's events fire.</summary>
        public void ShowFrame(int index, float frame)
        {
            SetPaused(true);
            PlayTake(index);
            animator.Update(0f);
            if (frame > 0f)
            {
                animator.speed = 1f;
                animator.Update(frame / CyberArmFxPlayer.Fps);
                animator.speed = 0f;
            }
        }

        /// <summary>Paused frame step. Forward steps advance the Animator (AnimationEvents fire); backward steps jump without events.</summary>
        public void StepFrames(int frames)
        {
            SetPaused(true);
            if (frames > 0)
            {
                animator.speed = 1f;
                animator.Update(frames / CyberArmFxPlayer.Fps);
                animator.speed = 0f;
                return;
            }
            var info = animator.GetCurrentAnimatorStateInfo(0);
            float length = info.length > 0f ? info.length : 1f;
            float t = Mathf.Max(0f, info.normalizedTime * length + frames / CyberArmFxPlayer.Fps);
            animator.Play(info.fullPathHash, 0, t / length);
            animator.Update(0f);
        }

        private void OnGUI()
        {
            style ??= new GUIStyle(GUI.skin.label) { fontSize = 22, richText = true };
            var clips = animator.GetCurrentAnimatorClipInfo(0);
            var info = animator.GetCurrentAnimatorStateInfo(0);
            string clipName = clips.Length > 0 ? clips[0].clip.name : "-";
            float length = clips.Length > 0 ? clips[0].clip.length : 0f;
            bool loop = clips.Length > 0 && clips[0].clip.isLooping;
            float n = loop ? info.normalizedTime - Mathf.Floor(info.normalizedTime) : Mathf.Clamp01(info.normalizedTime);
            int lastFrame = Mathf.RoundToInt(length * CyberArmFxPlayer.Fps);
            string text =
                $"<b>[{KeyLabels[current]}] {clipName}</b>  f {n * length * CyberArmFxPlayer.Fps:0.0} / {lastFrame}  ({length:0.000} s{(loop ? ", loop" : "")}){(paused ? "  <color=yellow>PAUSED</color>" : "")}\n" +
                $"katana: {(sockets.InHand ? "hand (Katana_HandSlot)" : "scabbard (Katana_ScabbardSlot)")}   FX: {(fx.FxEnabled ? "on" : "off")}  glow {fx.CurrentGlow:0.00}";
            if (showHelp)
            {
                text += "\n<size=16>";
                for (int i = 0; i < Takes.Length; i++)
                    text += $"{KeyLabels[i]} {Takes[i].Substring("Katana_".Length)}{(i % 8 == 7 ? "\n" : "   ")}";
                text += "←/→ prev/next   Space replay   hold G Dash loop   P pause   . +1f   , -1f   F FX   H help</size>";
            }
            var rect = new Rect(16f, 12f, Screen.width - 32f, 220f);
            GUI.color = Color.black;
            GUI.Label(new Rect(rect.x + 2f, rect.y + 2f, rect.width, rect.height), StripColor(text), style);
            GUI.color = Color.white;
            GUI.Label(rect, text, style);
        }

        private static string StripColor(string s) => s.Replace("<color=yellow>", "").Replace("</color>", "");
    }
}
