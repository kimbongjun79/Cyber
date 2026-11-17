using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using CyberArm;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.SceneManagement;

namespace CyberArm.EditorTools
{
    /// <summary>
    /// Verification for a CyberArm import (<see cref="CyberArmProfile"/>; results go outside Assets, to the profile's CheckOutput):
    ///  - Import Report: the 17 FBX importer settings, clips (frames, seconds, loop, events, curve counts).
    ///  - Check Poses: every take sampled at every whole frame against the Blender evaluation of the source .blend
    ///    (unity_check/reference/blender_reference.csv, made by unity_check/tools/uc_reference.py), raw and with the effect tables.
    ///  - Play Check (v06 only): Play in Assets/Scenes/CyberArm_Test.unity with a virtual Input System keyboard: key selection,
    ///    Draw / Sheathe katana re-parenting by AnimationEvent, Dash loop, and Game view captures.
    /// </summary>
    [InitializeOnLoad]
    public static class CyberArmChecks
    {
        public static readonly string Output = CyberArmProfile.V06.CheckOutput;
        private const string PlayFlag = "CyberArm.CheckPlay";
        private static readonly CultureInfo CI = CultureInfo.InvariantCulture;
        // CAM_FP_Anim: vertical FOV 60 deg, 16:9 (MANIFEST 2).
        private static readonly float TanHalfV = Mathf.Tan(30f * Mathf.Deg2Rad);
        private static readonly float TanHalfH = TanHalfV * 16f / 9f;

        static CyberArmChecks()
        {
            EditorApplication.playModeStateChanged += state =>
            {
                if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(PlayFlag, false)) BeginPlayCheck();
                if (state == PlayModeStateChange.ExitingPlayMode) StopPlayCheck();
            };
        }

        // ------------------------------------------------------------------ import report
        [MenuItem("Tools/CyberArm/Checks/Import Report")]
        public static string ImportReportV06() => ImportReport(CyberArmProfile.V06);

        [MenuItem("Tools/CyberArm/v08b/Import Report")]
        public static string ImportReportV08b() => ImportReport(CyberArmProfile.V08b);

        public static string ImportReport(CyberArmProfile p)
        {
            var sb = new StringBuilder();
            var paths = new List<string> { p.ModelPath };
            paths.AddRange(CyberArmAssetBuilder.TakeActions(p).Select(a => p.TakePath(a.Key)).Concat(p.ExtraTakes.Select(p.TakePath)));
            sb.AppendLine("file,animationType,avatarSetup,sourceAvatar,bakeAxisConversion,globalScale,useFileScale,compression,resampleCurves,removeConstantScaleCurves,optimizeGameObjects,preserveHierarchy,importCameras");
            foreach (var path in paths)
            {
                var mi = (ModelImporter)AssetImporter.GetAtPath(path);
                sb.AppendLine(string.Join(",", Path.GetFileName(path), mi.animationType, mi.avatarSetup, mi.sourceAvatar ? AssetDatabase.GetAssetPath(mi.sourceAvatar) : "-",
                    mi.bakeAxisConversion, mi.globalScale.ToString(CI), mi.useFileScale, mi.animationCompression, mi.resampleCurves, mi.removeConstantScaleCurves,
                    mi.optimizeGameObjects, mi.preserveHierarchy, mi.importCameras));
            }
            sb.AppendLine();
            sb.AppendLine("clip,file,firstFrame,lastFrame,frames,seconds,frameRate,loopTime,isLooping,events,posCurves,rotCurves,scaleCurves,animatedScaleCurves,unboundCurves");
            var preview = EditorSceneManager.NewPreviewScene();
            var model = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(p.ModelPath), preview);
            try
            {
                foreach (var path in paths.Skip(1))
                {
                    var mi = (ModelImporter)AssetImporter.GetAtPath(path);
                    foreach (var ca in mi.clipAnimations)
                    {
                        var clip = AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>().First(c => c.name == ca.name);
                        var bindings = AnimationUtility.GetCurveBindings(clip);
                        int pos = bindings.Count(b => b.propertyName.StartsWith("m_LocalPosition"));
                        int rot = bindings.Count(b => b.propertyName.StartsWith("m_LocalRotation") || b.propertyName.StartsWith("localEulerAngles"));
                        var scale = bindings.Where(b => b.propertyName.StartsWith("m_LocalScale")).ToArray();
                        int animatedScale = scale.Count(b =>
                        {
                            var keys = AnimationUtility.GetEditorCurve(clip, b).keys;
                            return keys.Any(k => Mathf.Abs(k.value - keys[0].value) > 1e-5f);
                        });
                        // Curves whose path does not exist in the model hierarchy (would not animate the prefab).
                        int unbound = bindings.Count(b => AnimationUtility.GetAnimatedObject(model, b) == null);
                        var events = string.Join(" ", AnimationUtility.GetAnimationEvents(clip).Select(e => $"{e.functionName}@{e.time:0.0000}s(f{e.time * clip.frameRate:0.##})"));
                        sb.AppendLine(string.Join(",", clip.name, Path.GetFileName(path), ca.firstFrame.ToString(CI), ca.lastFrame.ToString(CI),
                            (ca.lastFrame - ca.firstFrame + 1).ToString(CI), clip.length.ToString("0.0000", CI), clip.frameRate.ToString(CI), ca.loopTime, clip.isLooping,
                            events.Length == 0 ? "-" : events, pos, rot, scale.Length, animatedScale, unbound));
                    }
                }
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(model);
                EditorSceneManager.ClosePreviewScene(preview);
            }
            Directory.CreateDirectory(p.CheckOutput);
            File.WriteAllText(p.CheckOutput + "/import_report.csv", sb.ToString());
            return sb.ToString();
        }

        // ------------------------------------------------------------------ pose check
        private class RefFrame
        {
            public readonly Dictionary<string, Vector3> values = new();
        }

        private static Dictionary<(string mode, string take, int frame), RefFrame> LoadReference(CyberArmProfile p)
        {
            var result = new Dictionary<(string, string, int), RefFrame>();
            foreach (var line in File.ReadLines(p.CheckOutput + "/reference/blender_reference.csv").Skip(1))
            {
                var c = line.Split(',');
                if (c.Length < 7) continue;
                var key = (c[0], c[1], int.Parse(c[2], CI));
                if (!result.TryGetValue(key, out var f)) result[key] = f = new RefFrame();
                f.values[c[3]] = new Vector3(float.Parse(c[4], CI), float.Parse(c[5], CI), float.Parse(c[6], CI));
            }
            return result;
        }

        [MenuItem("Tools/CyberArm/Checks/Check Poses (vs Blender reference)")]
        public static string CheckPosesV06() => CheckPoses(CyberArmProfile.V06);

        [MenuItem("Tools/CyberArm/v08b/Check Poses (vs Blender reference)")]
        public static string CheckPosesV08b() => CheckPoses(CyberArmProfile.V08b);

        public static string CheckPoses(CyberArmProfile p)
        {
            var reference = LoadReference(p);
            var events = CyberArmAssetBuilder.LoadEvents(p);
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(p.PrefabPath);
            var preview = EditorSceneManager.NewPreviewScene();
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, preview);
            // Edit-mode prefab instances refuse SetParent; unpack the throw-away copy so the katana slot switch can be applied.
            PrefabUtility.UnpackPrefabInstance(go, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            var sb = new StringBuilder();
            var detail = new StringBuilder("mode,take,frame,bone_max_err_mm,worst_bone,tip_err_mm,cam_pos_err_mm,cam_fwd_err_deg,cam_up_err_deg,hand_scale_dev,upperarm_stretch,katana_min_dist_m,katana_min_view_depth_m,katana_slot\n");
            try
            {
                var root = go.transform;
                var bones = root.GetComponentsInChildren<Transform>(true).ToDictionary(t => t.name);
                var sockets = go.GetComponent<CyberArmKatanaSockets>();
                var fx = go.GetComponent<CyberArmFxPlayer>();
                var katana = sockets.Katana;
                var verts = katana.GetComponent<MeshFilter>().sharedMesh.vertices;
                var tipLocal = verts.OrderByDescending(v => v.sqrMagnitude).First();
                var cam = bones["CAM_FP_Anim"];
                // Camera view axes in CAM_FP_Anim local space: Blender view forward (+Y) / up (+Z) at rest.
                var camFwdLocal = cam.InverseTransformDirection(root.TransformDirection(CyberArmFxPlayer.BlenderToUnityVector(Vector3.up)));
                var camUpLocal = cam.InverseTransformDirection(root.TransformDirection(CyberArmFxPlayer.BlenderToUnityVector(Vector3.forward)));
                string[] squashCheck = { "Hand.R", "Index_3_DIP.R", "Middle_3_DIP.R", "Ring_3_DIP.R", "Pinky_3_DIP.R", "Thumb_3_IP.R", "Katana_Socket.R", "Katana_HandSlot", "Katana_Cyber_v01" };
                sb.AppendLine("mode,take,frames,bone_max_err_mm,worst,tip_max_err_mm,cam_pos_max_err_mm,cam_axes_max_err_deg,hand_scale_max_dev,upperarm_stretch_max,katana_min_dist_m(frame),katana_min_view_depth_m(frame)");
                float globalBone = 0f, globalTip = 0f, globalCam = 0f, globalAngle = 0f, globalScale = 0f;
                foreach (string mode in new[] { "raw", "fx" })
                {
                    foreach (var take in CyberArmAssetBuilder.TakeActions(p).Select(a => a.Key))
                    {
                        var clip = CyberArmAssetBuilder.LoadClip(p, take);
                        int last = Mathf.RoundToInt(clip.length * clip.frameRate);
                        var sw = events.sword_parent.FirstOrDefault(e => e.take == take);
                        float boneMax = 0f, tipMax = 0f, camMax = 0f, angMax = 0f, scaleMax = 0f, stretchMax = 0f, distMin = float.MaxValue, depthMin = float.MaxValue;
                        string worst = "-"; int depthFrame = -1, distFrame = -1;
                        for (int f = 0; f <= last; f++)
                        {
                            if (!reference.TryGetValue((mode, take, f), out var r))
                                throw new InvalidOperationException($"reference row missing: {mode} {take} f{f}");
                            fx.ResetToRest();
                            clip.SampleAnimation(go, f / clip.frameRate);
                            // events.json: the katana starts in the hand; Sheathe moves it to the scabbard at f19.
                            if (sw != null && sw.katana_parent == "Katana_ScabbardSlot" && f >= sw.frame) sockets.KatanaToScabbard();
                            else sockets.KatanaToHand();
                            if (mode == "fx") fx.ApplyAt(take, f);

                            float frameBone = 0f; string frameWorst = "-";
                            foreach (var kv in r.values)
                            {
                                if (!bones.TryGetValue(kv.Key, out var t) || kv.Key == "CAM_FP_Anim") continue;
                                float e = Err(root, t.position, kv.Value);
                                if (e > frameBone) { frameBone = e; frameWorst = kv.Key; }
                            }
                            float tipErr = Err(root, katana.TransformPoint(tipLocal), r.values["KatanaTip"]);
                            float camErr = Err(root, cam.position, r.values["CAM_FP_Anim"]);
                            float fwdErr = Vector3.Angle(cam.TransformDirection(camFwdLocal), root.TransformDirection(CyberArmFxPlayer.BlenderToUnityVector(r.values["CAM_FP_Anim.fwd"])));
                            float upErr = Vector3.Angle(cam.TransformDirection(camUpLocal), root.TransformDirection(CyberArmFxPlayer.BlenderToUnityVector(r.values["CAM_FP_Anim.up"])));
                            float scaleDev = squashCheck.Max(n => Dev(bones[n].lossyScale));
                            float stretch = bones["UpperArm.R"].lossyScale.y;
                            // Nearest katana vertex to the eye (distance) and nearest in-view vertex depth (vFOV 60, 16:9): the near-clip margin.
                            var eye = cam.position; var viewFwd = cam.TransformDirection(camFwdLocal); var viewUp = cam.TransformDirection(camUpLocal);
                            var viewRight = Vector3.Cross(viewUp, viewFwd);
                            float dMin = float.MaxValue, zMin = float.MaxValue;
                            var m = katana.localToWorldMatrix;
                            foreach (var v in verts)
                            {
                                var w = m.MultiplyPoint3x4(v) - eye;
                                dMin = Mathf.Min(dMin, w.magnitude);
                                float z = Vector3.Dot(w, viewFwd);
                                if (z > 0f && Mathf.Abs(Vector3.Dot(w, viewRight)) <= z * TanHalfH && Mathf.Abs(Vector3.Dot(w, viewUp)) <= z * TanHalfV)
                                    zMin = Mathf.Min(zMin, z);
                            }
                            detail.AppendLine(string.Join(",", mode, take, f, (frameBone * 1000f).ToString("0.000", CI), frameWorst, (tipErr * 1000f).ToString("0.000", CI),
                                (camErr * 1000f).ToString("0.000", CI), fwdErr.ToString("0.000", CI), upErr.ToString("0.000", CI), scaleDev.ToString("0.000000", CI),
                                stretch.ToString("0.0000", CI), dMin.ToString("0.0000", CI), zMin == float.MaxValue ? "-" : zMin.ToString("0.0000", CI),
                                sockets.InHand ? "hand" : "scabbard"));
                            if (frameBone > boneMax) { boneMax = frameBone; worst = $"{frameWorst}@f{f}"; }
                            tipMax = Mathf.Max(tipMax, tipErr); camMax = Mathf.Max(camMax, camErr); angMax = Mathf.Max(angMax, Mathf.Max(fwdErr, upErr));
                            scaleMax = Mathf.Max(scaleMax, scaleDev); stretchMax = Mathf.Max(stretchMax, stretch);
                            if (zMin < depthMin) { depthMin = zMin; depthFrame = f; }
                            if (dMin < distMin) { distMin = dMin; distFrame = f; }
                        }
                        sb.AppendLine(string.Join(",", mode, take, last + 1, (boneMax * 1000f).ToString("0.000", CI), worst, (tipMax * 1000f).ToString("0.000", CI),
                            (camMax * 1000f).ToString("0.000", CI), angMax.ToString("0.000", CI), scaleMax.ToString("0.000000", CI), stretchMax.ToString("0.0000", CI),
                            $"{distMin.ToString("0.0000", CI)}(f{distFrame})", depthFrame < 0 ? "-" : $"{depthMin.ToString("0.0000", CI)}(f{depthFrame})"));
                        globalBone = Mathf.Max(globalBone, boneMax); globalTip = Mathf.Max(globalTip, tipMax); globalCam = Mathf.Max(globalCam, camMax);
                        globalAngle = Mathf.Max(globalAngle, angMax); globalScale = Mathf.Max(globalScale, scaleMax);
                    }
                }
                sb.AppendLine($"ALL,bone_max_err_mm={globalBone * 1000f:0.000},tip_max_err_mm={globalTip * 1000f:0.000},cam_pos_max_err_mm={globalCam * 1000f:0.000},cam_axes_max_err_deg={globalAngle:0.000},hand_scale_max_dev={globalScale:0.000000}");
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(go);
                EditorSceneManager.ClosePreviewScene(preview);
            }
            Directory.CreateDirectory(p.CheckOutput);
            File.WriteAllText(p.CheckOutput + "/pose_check_summary.csv", sb.ToString());
            File.WriteAllText(p.CheckOutput + "/pose_check_frames.csv", detail.ToString());
            return sb.ToString();
        }

        /// <summary>Distance (m) between a Unity world point and a Blender world point of the model (prefab root = Blender origin).</summary>
        private static float Err(Transform root, Vector3 unityWorld, Vector3 blender) =>
            (root.InverseTransformPoint(unityWorld) - CyberArmFxPlayer.BlenderToUnityVector(blender)).magnitude;

        private static float Dev(Vector3 s) => Mathf.Max(Mathf.Abs(s.x - 1f), Mathf.Max(Mathf.Abs(s.y - 1f), Mathf.Abs(s.z - 1f)));

        // ------------------------------------------------------------------ play check
        private static Keyboard keyboard;
        private static readonly List<InputDevice> disabledDevices = new();
        private static bool runInBackground;
        private static bool asyncShaders;
        private static InputSettings.BackgroundBehavior backgroundBehavior;
        private static InputSettings.EditorInputBehaviorInPlayMode editorBehavior;
        private static List<(float wait, Action action)> steps;
        private static int stepIndex;
        private static double stepTime;
        private static StringBuilder log;
        private static CyberArmClipTester tester;
        private static Animator animator;
        private static CyberArmKatanaSockets sockets;
        private static Key[] held = Array.Empty<Key>();

        [MenuItem("Tools/CyberArm/Checks/Play Check (keys, katana events, captures)")]
        public static void StartPlayCheck()
        {
            if (EditorApplication.isPlaying) throw new InvalidOperationException("Exit Play before starting this check.");
            if (SceneManager.GetActiveScene().path != CyberArmAssetBuilder.ScenePath)
                throw new InvalidOperationException("Open " + CyberArmAssetBuilder.ScenePath + " first.");
            Directory.CreateDirectory(Output);
            EditorApplication.ExecuteMenuItem("Window/General/Game");
            SessionState.SetBool(PlayFlag, true);
            EditorApplication.isPlaying = true;
        }

        private static int TakeIndex(string take) => Array.IndexOf(CyberArmClipTester.Takes, take);
        private static string Parent() => sockets.Katana.parent.name;
        private static string StateName()
        {
            var clips = animator.GetCurrentAnimatorClipInfo(0);
            return clips.Length > 0 ? clips[0].clip.name : "-";
        }

        private static void Capture(string name)
        {
            string path = $"{Output}/{name}.png";
            ScreenCapture.CaptureScreenshot(path);
            log.AppendLine($"capture {path} (state {StateName()}, katana {Parent()}, screen {Screen.width}x{Screen.height})");
        }

        private static void Press(params Key[] keys) => held = keys;

        private static void BeginPlayCheck()
        {
            SessionState.SetBool(PlayFlag, false);
            runInBackground = Application.runInBackground;
            // Captures must not show the cyan placeholder of shaders still compiling asynchronously.
            asyncShaders = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false;
            Application.runInBackground = true;
            backgroundBehavior = InputSystem.settings.backgroundBehavior;
            editorBehavior = InputSystem.settings.editorInputBehaviorInPlayMode;
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            keyboard = InputSystem.AddDevice<Keyboard>("CyberArmCheckKeyboard");
            disabledDevices.Clear();
            foreach (var device in InputSystem.devices.ToArray())
                if (device != keyboard && device.enabled && (device is Keyboard || device is Mouse || device is Gamepad))
                {
                    disabledDevices.Add(device);
                    InputSystem.DisableDevice(device);
                }
            keyboard.MakeCurrent();
            tester = UnityEngine.Object.FindFirstObjectByType<CyberArmClipTester>();
            animator = UnityEngine.Object.FindFirstObjectByType<CyberArmKatanaSockets>().GetComponent<Animator>();
            sockets = animator.GetComponent<CyberArmKatanaSockets>();
            log = new StringBuilder($"CyberArm play check {DateTime.Now:yyyy-MM-dd HH:mm:ss}\n");
            int draw = TakeIndex("Katana_Draw"), sheathe = TakeIndex("Katana_Sheathe");
            string drawStart = null;
            steps = new List<(float, Action)>
            {
                (2.0f, () => { log.AppendLine($"start: state {StateName()} (default), katana {Parent()}"); Capture("01_default_GuardHold"); }),
                // Real-time Draw: the tester puts the katana in the scabbard; the f0 event must move it to the hand.
                (0.5f, () => { tester.PlayTake(draw); drawStart = Parent(); }),
                (0.1f, () => log.AppendLine($"Draw (real time): katana before Play {drawStart}, 0.1 s after start {Parent()} -> {(sockets.InHand ? "PASS" : "FAIL")}")),
                (0.8f, () => log.AppendLine($"Draw end: state {StateName()}, katana {Parent()}")),
                // Real-time Sheathe: in hand until f19 (last frame), then in the scabbard.
                (0.1f, () => tester.PlayTake(sheathe)),
                (0.45f, () => log.AppendLine($"Sheathe f~13 (real time): katana {Parent()} -> {(sockets.InHand ? "PASS" : "FAIL")} (expect hand)")),
                (0.6f, () => log.AppendLine($"Sheathe end: katana {Parent()} -> {(!sockets.InHand ? "PASS" : "FAIL")} (expect scabbard)")),
                (0.2f, () => Capture("05_Sheathe_end_scabbard")),
                // Key selection through the Input System (virtual keyboard).
                (0.3f, () => Press(Key.Digit1)), (0.1f, () => Press()),
                (0.1f, () => log.AppendLine($"key 1 -> {StateName()} katana {Parent()} {(StateName() == "Katana_Attack3" && sockets.InHand ? "PASS" : "FAIL")}")),
                (0.1f, () => Press(Key.RightArrow)), (0.1f, () => Press()),
                (0.1f, () => log.AppendLine($"key Right -> {StateName()} {(StateName() == "Katana_Recover_After1" ? "PASS" : "FAIL")}")),
                (0.1f, () => Press(Key.LeftArrow)), (0.1f, () => Press()), (0.1f, () => Press(Key.LeftArrow)), (0.1f, () => Press()),
                (0.1f, () => log.AppendLine($"key Left x2 -> {StateName()} {(StateName() == "Katana_Sheathe" ? "PASS" : "FAIL")}")),
                (0.1f, () => Press(Key.Digit8)), (0.1f, () => Press()),
                (0.1f, () => log.AppendLine($"key 8 -> {StateName()} {(StateName() == "Katana_GuardHitHeavy" ? "PASS" : "FAIL")}")),
                (0.1f, () => Press(Key.T)), (0.1f, () => Press()),
                (0.15f, () => log.AppendLine($"key T -> {StateName()} katana {Parent()} {(StateName() == "Katana_Draw" && sockets.InHand ? "PASS" : "FAIL")}")),
                (0.1f, () => Press(Key.Y)), (0.1f, () => Press()),
                (0.9f, () => log.AppendLine($"key Y -> {StateName()} end katana {Parent()} {(StateName() == "Katana_Sheathe" && !sockets.InHand ? "PASS" : "FAIL")}")),
                // Dash loop: hold G -> Dash_In then Dash_Loop while held; release -> Dash_Out at the end of the loop cycle.
                (0.1f, () => Press(Key.G)),
                (0.6f, () => log.AppendLine($"hold G 0.6 s -> {StateName()} {(StateName() == "Katana_Dash_Loop" ? "PASS" : "FAIL")}")),
                (1.0f, () => log.AppendLine($"hold G 1.6 s -> {StateName()} {(StateName() == "Katana_Dash_Loop" ? "PASS" : "FAIL")}")),
                (0.0f, () => Press()),
                (0.6f, () => log.AppendLine($"G released 0.6 s -> {StateName()} {(StateName() == "Katana_Dash_Out" ? "PASS" : "FAIL")}")),
                // Paused captures (reached by advancing from f0, so Draw's f0 event fires).
                (0.2f, () => tester.ShowFrame(TakeIndex("Katana_Attack3"), 22f)),
                (0.3f, () => Capture("02_Attack3_f22_mid")),
                (0.2f, () => tester.ShowFrame(TakeIndex("Katana_GuardHitHeavy"), 4f)),
                (0.3f, () => Capture("03_GuardHitHeavy_f4")),
                (0.2f, () => tester.ShowFrame(draw, 10f)),
                (0.3f, () => { log.AppendLine($"Draw paused f10: katana {Parent()} {(sockets.InHand ? "PASS" : "FAIL")}"); Capture("04_Draw_f10_mid"); }),
                (0.3f, () => { tester.SetPaused(false); tester.PlayTake(TakeIndex("Katana_GuardHold")); }),
                (0.5f, () => { File.WriteAllText(Output + "/play_check.txt", log.ToString()); EditorApplication.isPlaying = false; }),
            };
            stepIndex = 0;
            stepTime = EditorApplication.timeSinceStartup;
            EditorApplication.update += Drive;
            InputSystem.onBeforeUpdate += FeedKeyboard;
        }

        private static void FeedKeyboard()
        {
            if (keyboard == null || InputState.currentUpdateType != InputUpdateType.Dynamic) return;
            InputSystem.QueueStateEvent(keyboard, new KeyboardState(held));
        }

        private static void Drive()
        {
            if (!EditorApplication.isPlaying || steps == null || stepIndex >= steps.Count) return;
            if (EditorApplication.timeSinceStartup - stepTime < steps[stepIndex].wait) return;
            var action = steps[stepIndex].action;
            stepIndex++;
            stepTime = EditorApplication.timeSinceStartup;
            try { action(); }
            catch (Exception e)
            {
                log.AppendLine("EXCEPTION " + e);
                File.WriteAllText(Output + "/play_check.txt", log.ToString());
                EditorApplication.isPlaying = false;
            }
        }

        private static void StopPlayCheck()
        {
            if (steps == null) return;
            EditorApplication.update -= Drive;
            InputSystem.onBeforeUpdate -= FeedKeyboard;
            steps = null;
            held = Array.Empty<Key>();
            if (keyboard != null) InputSystem.RemoveDevice(keyboard);
            keyboard = null;
            foreach (var device in disabledDevices) if (device.added) InputSystem.EnableDevice(device);
            disabledDevices.Clear();
            Application.runInBackground = runInBackground;
            ShaderUtil.allowAsyncCompilation = asyncShaders;
            InputSystem.settings.backgroundBehavior = backgroundBehavior;
            InputSystem.settings.editorInputBehaviorInPlayMode = editorBehavior;
        }
    }
}
