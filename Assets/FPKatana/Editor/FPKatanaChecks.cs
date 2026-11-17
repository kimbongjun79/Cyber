using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.Rendering;

namespace FPKatana.EditorTools
{
    // Editor-only checks. No runtime test components or Inspector overrides are saved into the scene/build.
    [InitializeOnLoad]
    public static class FPKatanaChecks
    {
        public static string Output
        {
            get => SessionState.GetString("FPKatana.CheckOutput", "C:/dev/varco_hands_compare/fp_anim/final/idle_walk_r2/unity_check");
            set => SessionState.SetString("FPKatana.CheckOutput", value);
        }
        private const string Model = FPKatanaTestSceneBuilder.ModelPath;
        private const string Prefab = "Assets/FPKatana/Prefabs/FP_Katana_Viewmodel.prefab";
        private static readonly CultureInfo CI = CultureInfo.InvariantCulture;
        private static StreamWriter recorder;
        private static Keyboard keyboard;
        private static readonly List<InputDevice> disabledDevices = new List<InputDevice>();
        private static FPTestPlayer player;
        private static CharacterController character;
        private static Animator animator;
        private static Transform cameraTransform;
        private static Transform[] bones;
        private static Transform weapon;
        private static float startTime;
        private static int stage = -1;
        private static int lastFrame = -1;
        private static bool capturePending;
        private static bool runInBackground;
        private static InputSettings.BackgroundBehavior backgroundBehavior;
        private static InputSettings.EditorInputBehaviorInPlayMode editorBehavior;
        private static Vector3 guard, tip, mid;

        static FPKatanaChecks()
        {
            EditorApplication.playModeStateChanged += state =>
            {
                if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool("FPKatana.CheckPlay", false))
                    BeginPlayRecording();
                if (state == PlayModeStateChange.ExitingPlayMode) StopRecording();
            };
        }

        private static AnimationClip[] Clips() => AssetDatabase.LoadAllAssetsAtPath(Model)
            .OfType<AnimationClip>().Where(c => c.name == "FP_Idle" || c.name == "FP_Walk").ToArray();

        private static float Angle(Quaternion a, Quaternion b)
        {
            Quaternion d = Quaternion.Inverse(a) * b;
            return (float)(2.0 * Math.Atan2(Math.Sqrt((double)d.x*d.x + (double)d.y*d.y + (double)d.z*d.z), Math.Abs(d.w)) * 180.0 / Math.PI);
        }

        private static void Landmarks(GameObject model)
        {
            var sword = model.GetComponentsInChildren<MeshFilter>().Single(m => m.name == "VM_Katana");
            weapon = sword.transform.parent;
            var vertices = sword.sharedMesh.vertices.Select(v => weapon.InverseTransformPoint(sword.transform.TransformPoint(v))).ToArray();
            float min = vertices.Min(v => v.y), max = vertices.Max(v => v.y), best = -1f;
            tip = vertices.OrderByDescending(v => v.y).First();
            mid = Vector3.zero; int midCount = 0;
            foreach (var v in vertices) if (Mathf.Abs(v.y - 0.45f) < 0.01f) { mid += v; midCount++; }
            mid /= midCount;
            for (int k = 0; k < 299; k++)
            {
                float lo = Mathf.Lerp(min, max, k / 299f), hi = Mathf.Lerp(min, max, (k+1) / 299f);
                if (hi > 0.4f) continue;
                var slice = vertices.Where(v => v.y >= lo && v.y < hi).ToArray();
                if (slice.Length < 8) continue;
                Vector3 center = Vector3.zero;
                foreach (var v in slice) center += v;
                center /= slice.Length;
                float radius = slice.Max(v => new Vector2(v.x-center.x, v.z-center.z).magnitude);
                if (radius > best) { best = radius; guard = new Vector3(center.x, (lo+hi)*0.5f, center.z); }
            }
        }

        [MenuItem("Tools/FPKatana/Check Import Compression")]
        public static void Compression()
        {
            Directory.CreateDirectory(Output);
            var importer = (ModelImporter)AssetImporter.GetAtPath(Model);
            var baseline = new Dictionary<string, (Vector3[][] p, Quaternion[][] q)>();
            var report = new StringBuilder("All VM_Rig descendant transforms (including rigid sword); 60 Hz.\n");
            try
            {
                foreach (bool compressed in new[] { false, true })
                {
                    importer.animationCompression = compressed ? ModelImporterAnimationCompression.Optimal : ModelImporterAnimationCompression.Off;
                    importer.animationRotationError = importer.animationPositionError = importer.animationScaleError = 0.1f;
                    importer.SaveAndReimport();
                    var go = UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(Model));
                    try
                    {
                        var transforms = go.transform.Find("VM_Rig").GetComponentsInChildren<Transform>();
                        long memory = 0;
                        foreach (var clip in Clips())
                        {
                            memory += UnityEngine.Profiling.Profiler.GetRuntimeMemorySizeLong(clip);
                            int n = Mathf.RoundToInt(clip.length * 60);
                            var positions = new Vector3[n+1][];
                            var rotations = new Quaternion[n+1][];
                            float maxP = 0, maxR = 0;
                            for (int i=0; i<=n; i++)
                            {
                                clip.SampleAnimation(go, i/60f);
                                positions[i] = transforms.Select(t => go.transform.InverseTransformPoint(t.position)).ToArray();
                                rotations[i] = transforms.Select(t => Quaternion.Inverse(go.transform.rotation)*t.rotation).ToArray();
                                if (compressed)
                                    for (int b=0; b<transforms.Length; b++)
                                    {
                                        maxP = Mathf.Max(maxP, (positions[i][b]-baseline[clip.name].p[i][b]).magnitude*1000);
                                        maxR = Mathf.Max(maxR, Angle(rotations[i][b], baseline[clip.name].q[i][b]));
                                    }
                            }
                            if (!compressed) baseline[clip.name] = (positions, rotations);
                            float seamP = 0, seamR = 0, wrapP = 0, wrapR = 0;
                            var steps = new List<float>();
                            for (int b=0; b<transforms.Length; b++)
                            {
                                seamP = Mathf.Max(seamP, (positions[n][b]-positions[0][b]).magnitude*1000);
                                seamR = Mathf.Max(seamR, Angle(rotations[n][b],rotations[0][b]));
                                wrapP = Mathf.Max(wrapP, (positions[1][b]-positions[n][b]).magnitude*1000);
                                wrapR = Mathf.Max(wrapR, Angle(rotations[1][b],rotations[n][b]));
                            }
                            for(int i=1;i<=n;i++) steps.Add(Enumerable.Range(0,transforms.Length).Max(b=>(positions[i][b]-positions[i-1][b]).magnitude*1000));
                            steps.Sort();
                            report.AppendLine(string.Format(CI,"{0} {1}: length={2:F6}s max_vs_Off={3:F4}mm/{4:F4}deg end-start={5:F5}mm/{6:F5}deg wrap_step={7:F4}mm/{8:F4}deg step_median={9:F4}mm p95={10:F4}mm max={11:F4}mm", compressed?"Optimal_0.1":"Off",clip.name,clip.length,maxP,maxR,seamP,seamR,wrapP,wrapR,steps[n/2],steps[(int)(n*.95f)],steps[n-1]));
                        }
                        report.AppendLine((compressed?"Optimal_0.1":"Off")+" clip_memory_KB="+memory/1024);
                    }
                    finally { UnityEngine.Object.DestroyImmediate(go); }
                }
            }
            finally { importer.animationCompression=ModelImporterAnimationCompression.Off; importer.SaveAndReimport(); }
            File.WriteAllText(Output+"/compression.txt",report.ToString());
            Debug.Log(report.ToString());
        }

        [MenuItem("Tools/FPKatana/Check Animator at 60 Hz")]
        public static void Simulate()
        {
            Directory.CreateDirectory(Output);
            var go = UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(Prefab));
            var root = go.transform;
            var a = go.GetComponent<Animator>(); a.Rebind(); a.Update(0);
            var allBones = root.Find("VM_Rig").GetComponentsInChildren<Transform>();
            Landmarks(go);
            var renderers = go.GetComponentsInChildren<SkinnedMeshRenderer>();
            var baked = new Mesh();
            float minDistance = float.MaxValue, minZ = float.MaxValue;
            int nearHits=0, meshFrames=0;
            var segments = new float[,] {{7,0},{3,2.4f},{1.5f,0},{2,2.88f},{1,0},{2,2.04f},{.1f,0},{.1f,2.4f},{.1f,0},{.3f,2.4f},{.15f,0},{.6f,2.4f},{1,0}};
            try
            {
                using (var writer=new StreamWriter(Output+"/animator_sim_60hz.csv"))
                {
                    writer.Write("frame,time,seg,speed,mul,state,nt,transition,next,nextNt,gx,gy,gz,tx,ty,tz,mx,my,mz");
                    foreach(var b in allBones) writer.Write($",{b.name}_px,{b.name}_py,{b.name}_pz,{b.name}_qx,{b.name}_qy,{b.name}_qz,{b.name}_qw");
                    writer.WriteLine();
                    int frame=0;
                    for(int s=0;s<segments.GetLength(0);s++)
                        for(int i=0;i<Mathf.RoundToInt(segments[s,0]*60);i++)
                        {
                            float speed=segments[s,1], mul=Mathf.Clamp(speed/2.4f,.85f,1.2f);
                            a.SetFloat("Speed",speed); a.SetFloat("WalkSpeedMul",mul); a.Update(1f/60f); frame++;
                            var current=a.GetCurrentAnimatorStateInfo(0); var next=a.GetNextAnimatorStateInfo(0);
                            writer.Write(string.Format(CI,"{0},{1:F6},{2},{3:F4},{4:F4},{5},{6:F6},{7},{8},{9:F6}",frame,frame/60f,s,speed,mul,current.IsName("Idle")?"Idle":"Walk",current.normalizedTime,a.IsInTransition(0)?1:0,a.IsInTransition(0)?(next.IsName("Idle")?"Idle":"Walk"):"",next.normalizedTime));
                            WriteVector(writer,root.InverseTransformPoint(weapon.TransformPoint(guard)));
                            WriteVector(writer,root.InverseTransformPoint(weapon.TransformPoint(tip)));
                            WriteVector(writer,root.InverseTransformPoint(weapon.TransformPoint(mid)));
                            foreach(var b in allBones)
                            {
                                WriteVector(writer,root.InverseTransformPoint(b.position));
                                var q=Quaternion.Inverse(root.rotation)*b.rotation;
                                writer.Write(string.Format(CI,",{0:F8},{1:F8},{2:F8},{3:F8}",q.x,q.y,q.z,q.w));
                            }
                            writer.WriteLine();
                            if(frame%4!=0) continue;
                            meshFrames++;
                            foreach(var r in renderers)
                            {
                                r.BakeMesh(baked);
                                var v=baked.vertices.Select(p=>root.InverseTransformPoint(r.transform.TransformPoint(p))).ToArray();
                                foreach(var p in v)
                                {
                                    minDistance=Mathf.Min(minDistance,p.magnitude);
                                    if(p.z>0 && Mathf.Abs(p.x)<p.z*1.0264f && Mathf.Abs(p.y)<p.z*.57735f) minZ=Mathf.Min(minZ,p.z);
                                }
                                var tris=baked.triangles;
                                for(int k=0;k<tris.Length;k+=3) for(int e=0;e<3;e++)
                                {
                                    var p=v[tris[k+e]]; var q=v[tris[k+(e+1)%3]];
                                    if((p.z-.05f)*(q.z-.05f)>=0) continue;
                                    var x=Vector3.Lerp(p,q,(.05f-p.z)/(q.z-p.z));
                                    if(Mathf.Abs(x.x)<.05f*1.0264f && Mathf.Abs(x.y)<.05f*.57735f) nearHits++;
                                }
                            }
                        }
                }
                File.WriteAllText(Output+"/near_clip.txt",string.Format(CI,"Skinned mesh sample frames={0}, min_vertex_distance={1:F6}m min_in_frustum_z={2:F6}m near_rect_edge_crossings={3}\nGuard WEAPON local={4}, tip={5}, mid={6}\nVM_Katana local: {7} {8} {9}",meshFrames,minDistance,minZ,nearHits,guard,tip,mid,weapon.Find("VM_Katana").localPosition,weapon.Find("VM_Katana").localEulerAngles,weapon.Find("VM_Katana").localScale));
            }
            finally { UnityEngine.Object.DestroyImmediate(baked); UnityEngine.Object.DestroyImmediate(go); }
        }

        private static void WriteVector(TextWriter writer, Vector3 p) => writer.Write(string.Format(CI,",{0:F8},{1:F8},{2:F8}",p.x,p.y,p.z));

        [MenuItem("Tools/FPKatana/Check Simulated Keyboard Play")]
        public static void StartPlay()
        {
            if(EditorApplication.isPlaying) throw new InvalidOperationException("Exit Play before starting this check.");
            Directory.CreateDirectory(Output);
            EditorApplication.ExecuteMenuItem("Window/General/Game");
            SessionState.SetBool("FPKatana.CheckPlay",true);
            EditorApplication.isPlaying=true;
        }

        private static void BeginPlayRecording()
        {
            SessionState.SetBool("FPKatana.CheckPlay",false);
            runInBackground = Application.runInBackground;
            Application.runInBackground = true;
            backgroundBehavior=InputSystem.settings.backgroundBehavior;
            editorBehavior=InputSystem.settings.editorInputBehaviorInPlayMode;
            InputSystem.settings.backgroundBehavior=InputSettings.BackgroundBehavior.IgnoreFocus;
            InputSystem.settings.editorInputBehaviorInPlayMode=InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            keyboard=InputSystem.AddDevice<Keyboard>("FPKatanaCheckKeyboard");
            disabledDevices.Clear();
            foreach (var device in InputSystem.devices.ToArray())
                if (device != keyboard && device.enabled && (device is Keyboard || device is Mouse || device is Gamepad))
                {
                    disabledDevices.Add(device);
                    InputSystem.DisableDevice(device);
                }
            player=UnityEngine.Object.FindFirstObjectByType<FPTestPlayer>(); character=player.GetComponent<CharacterController>();
            animator=player.GetComponentInChildren<Animator>(); cameraTransform=Camera.main.transform;
            bones=animator.transform.Find("VM_Rig").GetComponentsInChildren<Transform>(); Landmarks(animator.gameObject);
            recorder=new StreamWriter(Output+"/playmode_keyboard.csv");
            recorder.Write("frame,time,dt,stage,px,pz,speed,mul,state,nt,transition,gx,gy,gz,camY,camRoll");
            foreach(var b in bones) recorder.Write($",{b.name}_px,{b.name}_py,{b.name}_pz");
            recorder.WriteLine();
            stage=-1; lastFrame=-1; startTime=Time.time;
            InputSystem.onBeforeUpdate+=DriveKeyboard;
            RenderPipelineManager.endContextRendering+=Record;
        }

        private static int StageAt(float t)
        {
            if(t<7) return 0; if(t<10) return 1; if(t<13) return 2; if(t<16) return 3;
            if(t<18) return 4; if(t<20) return 5; if(t<20.1f) return 6; if(t<20.2f) return 7;
            if(t<20.3f) return 8; if(t<20.6f) return 9; if(t<21) return 10; if(t<23) return 11;
            if(t<25) return 12; if(t<27) return 13; return 14;
        }

        private static void DriveKeyboard()
        {
            if(!EditorApplication.isPlaying || recorder==null || InputState.currentUpdateType!=InputUpdateType.Dynamic) return;
            float elapsed=Time.time-startTime; int next=StageAt(elapsed);
            if(next!=stage)
            {
                stage=next; capturePending=true;
                var field=typeof(FPTestPlayer).GetField("walkSpeed",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic);
                field.SetValue(player,stage==1?2.04f:2.4f);
                if(stage==1 || stage==2 || stage==3 || stage==5 || stage==11)
                {
                    character.enabled=false; player.transform.position=new Vector3(0,.02f,-8); character.enabled=true;
                }
                if(stage==12)
                {
                    character.enabled=false; player.transform.position=new Vector3(0,.08f,11.47f); character.enabled=true;
                }
                if(stage==13)
                {
                    character.enabled=false; player.transform.position=new Vector3(0,.02f,-8); character.enabled=true;
                    var bob=player.GetComponentInChildren<FPCameraBob>();
                    typeof(FPCameraBob).GetField("bobEnabled",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(bob,true);
                }
            }
            bool moving=stage==1||stage==2||stage==3||stage==5||stage==7||stage==9||stage==11||stage==13;
            InputSystem.QueueStateEvent(keyboard,stage==3?new KeyboardState(Key.W,Key.LeftShift):moving?new KeyboardState(Key.W):new KeyboardState());
            if(stage==14)
            {
                StopRecording();
                File.WriteAllText(Output+"/play_complete.txt","Simulated Input System keyboard W at 2.04, 2.4, W+Shift at 2.88 m/s; stop/start and rapid toggles; wall; optional bob.\n");
            }
        }

        private static void Record(ScriptableRenderContext context,List<Camera> cameras)
        {
            if(recorder==null||Time.frameCount==lastFrame) return;
            lastFrame=Time.frameCount;
            var s=animator.GetCurrentAnimatorStateInfo(0); var g=cameraTransform.InverseTransformPoint(weapon.TransformPoint(guard));
            recorder.Write(string.Format(CI,"{0},{1:F6},{2:F6},{3},{4:F6},{5:F6},{6:F6},{7:F6},{8},{9:F6},{10},{11:F8},{12:F8},{13:F8},{14:F8},{15:F6}",Time.frameCount,Time.time-startTime,Time.deltaTime,stage,player.transform.position.x,player.transform.position.z,animator.GetFloat("Speed"),animator.GetFloat("WalkSpeedMul"),s.IsName("Idle")?"Idle":"Walk",s.normalizedTime,animator.IsInTransition(0)?1:0,g.x,g.y,g.z,cameraTransform.localPosition.y,cameraTransform.localEulerAngles.z));
            foreach(var b in bones) WriteVector(recorder,cameraTransform.InverseTransformPoint(b.position));
            recorder.WriteLine();
            if(capturePending && !animator.IsInTransition(0) && (stage==0||stage==1||stage==2||stage==3||stage==12||stage==13))
            {
                // ScreenCapture is scheduled after this frame; allow movement to reach the target speed first.
                float target=stage==1?2.04f:stage==3?2.88f:2.4f;
                if(stage!=0 && stage!=12 && animator.GetFloat("Speed")<target-.02f) return;
                ScreenCapture.CaptureScreenshot(Output+"/play_stage"+stage+".png"); capturePending=false;
            }
        }

        private static void StopRecording()
        {
            if(recorder==null) return;
            InputSystem.onBeforeUpdate-=DriveKeyboard; RenderPipelineManager.endContextRendering-=Record;
            recorder.Close(); recorder=null;
            if(keyboard!=null) InputSystem.RemoveDevice(keyboard);
            foreach (var device in disabledDevices) if (device.added) InputSystem.EnableDevice(device);
            disabledDevices.Clear();
            Application.runInBackground = runInBackground;
            InputSystem.settings.backgroundBehavior=backgroundBehavior;
            InputSystem.settings.editorInputBehaviorInPlayMode=editorBehavior;
        }
    }
}
