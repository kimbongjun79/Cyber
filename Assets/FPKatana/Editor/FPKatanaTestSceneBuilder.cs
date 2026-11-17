using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace FPKatana.EditorTools
{
    /// <summary>
    /// Builds the FP katana Idle/Walk test assets: Animator controller, viewmodel prefab (variant of the FBX)
    /// and Assets/Scenes/FPKatana_Test.unity (also registered in Build Settings). Re-running overwrites only these generated assets.
    /// Import settings, textures and materials of the FBX are set up once and are not touched here.
    /// Requires the "Viewmodel" layer: the base camera culls it and a URP Overlay camera renders only it,
    /// so world geometry never hides the arms/sword.
    /// </summary>
    public static class FPKatanaTestSceneBuilder
    {
        private const string Root = "Assets/FPKatana";
        public const string ModelPath = Root + "/Models/FP_Katana_IdleWalk.fbx";
        private const string ControllerPath = Root + "/Animation/FPKatana_Viewmodel.controller";
        private const string LeftArmMaskPath = Root + "/Animation/FP_LeftArm.mask";
        public const string ThrowLayerName = "Throw";
        // idle_walk_r5 README_ENGINE.md section 3: the sword follows only the right-hand / BODY chain; the left arm is free.
        private const string LeftArmRootPath = "VM_Rig/VM_Root/UPPER_L";
        private const string PrefabPath = Root + "/Prefabs/FP_Katana_Viewmodel.prefab";
        private const string GridTexturePath = Root + "/Textures/Env_Grid.png";
        private const string MaterialDir = Root + "/Materials";
        private const string ScenePath = "Assets/Scenes/FPKatana_Test.unity";
        private const string InputActionsPath = "Assets/InputSystem_Actions.inputactions";
        private const string ViewmodelLayerName = "Viewmodel";
        private const string WindowsBuildPath = "Builds/FPKatana_Test/FPKatana_Test.exe";

        // idle_walk_r2 README_ENGINE.md sections 5-7.
        private const float CameraVerticalFov = 60f;
        private const float ViewmodelNearClip = 0.05f;
        private const float ViewmodelFarClip = 5f;
        private const float WorldNearClip = 0.1f;
        private const float CrossfadeSeconds = 0.2f;
        private const float WalkEnterSpeed = 0.2f;
        private const float WalkExitSpeed = 0.1f;
        private const float EyeHeight = 1.62f;

        [MenuItem("Tools/FPKatana/Build Test Scene")]
        public static void BuildAll()
        {
            var controller = BuildController();
            var prefab = BuildViewmodelPrefab(controller);
            BuildScene(prefab);
            AddSceneToBuildSettings();
        }

        /// <summary>Swaps a same-contract FBX revision in place, preserving its Unity GUID and every scene/prefab/clip reference.</summary>
        public static void ImportFromSource(string sourcePath)
        {
            System.IO.File.Copy(sourcePath, ModelPath, true);
            AssetDatabase.ImportAsset(ModelPath, ImportAssetOptions.ForceUpdate | ImportAssetOptions.ForceSynchronousImport);
            ConfigureImport();
        }

        [MenuItem("Tools/FPKatana/Apply Recommended Model Import")]
        public static void ConfigureImport()
        {
            var importer = (ModelImporter)AssetImporter.GetAtPath(ModelPath);
            importer.animationType = ModelImporterAnimationType.Generic;
            importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            importer.bakeAxisConversion = true;
            importer.importCameras = false;
            importer.importLights = false;
            importer.globalScale = 1f;
            importer.useFileScale = true;
            importer.optimizeGameObjects = false;
            importer.resampleCurves = false;
            importer.animationCompression = ModelImporterAnimationCompression.Off;
            var clips = importer.defaultClipAnimations;
            foreach (var clip in clips)
            {
                clip.name = clip.takeName.Substring(clip.takeName.LastIndexOf('|') + 1);
                clip.loopTime = clip.name != "FP_IW_Base";
                clip.loopPose = false;
                if (clip.name == "FP_IW_Base") clip.lastFrame = Mathf.Max(clip.lastFrame, 1f);
                clip.lockRootRotation = clip.lockRootHeightY = clip.lockRootPositionXZ = true;
                clip.keepOriginalOrientation = clip.keepOriginalPositionY = clip.keepOriginalPositionXZ = true;
            }
            importer.clipAnimations = clips;
            var materials = new System.Collections.Generic.Dictionary<string, string>
            {
                { "FP_ARM_F2_material", "FP_Arm" }, { "V16_HAND_MAT", "V16_Hand" },
                { "V16_CUP_MAT", "V16_Cup" }, { "VARCO_SWORD_REAL_material_0.001", "Katana" },
            };
            foreach (var pair in materials)
                importer.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), pair.Key),
                    AssetDatabase.LoadAssetAtPath<Material>(MaterialDir + "/" + pair.Value + ".mat"));
            importer.SaveAndReimport();
        }

        [MenuItem("Tools/FPKatana/Build Windows Player (test scene only)")]
        public static void BuildWindowsPlayer()
        {
            var options = new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = WindowsBuildPath,
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.None,
            };
            var report = BuildPipeline.BuildPlayer(options);
            var details = new System.Text.StringBuilder();
            details.AppendLine($"result={report.summary.result} errors={report.summary.totalErrors} warnings={report.summary.totalWarnings} bytes={report.summary.totalSize} duration={report.summary.totalTime}");
            foreach (var step in report.steps)
                foreach (var message in step.messages)
                    if (message.type == LogType.Error || message.type == LogType.Exception || message.type == LogType.Warning)
                        details.AppendLine(message.type + ": " + message.content);
            System.IO.File.WriteAllText(System.IO.Path.Combine(System.IO.Path.GetDirectoryName(WindowsBuildPath), "build_report.txt"), details.ToString());
            Debug.Log($"FPKatana Windows build: {report.summary.result}, errors {report.summary.totalErrors}, warnings {report.summary.totalWarnings}, {report.summary.totalSize / (1024 * 1024)} MB -> {WindowsBuildPath}");
        }


        public static AnimatorController BuildController()
        {
            var clips = LoadClips();
            EnsureFolder(Root + "/Animation");
            AssetDatabase.DeleteAsset(ControllerPath);
            var controller = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
            controller.AddParameter("Speed", AnimatorControllerParameterType.Float);
            controller.AddParameter(new AnimatorControllerParameter { name = "WalkSpeedMul", type = AnimatorControllerParameterType.Float, defaultFloat = 1f });

            var sm = controller.layers[0].stateMachine;
            var idle = sm.AddState("Idle", new Vector3(300f, 100f, 0f));
            idle.motion = clips.idle;
            var walk = sm.AddState("Walk", new Vector3(300f, 220f, 0f));
            walk.motion = clips.walk;
            walk.speedParameterActive = true;
            walk.speedParameter = "WalkSpeedMul";
            sm.defaultState = idle;

            // Both clips start on the same pose (f0); offset 0 enters Walk at phase 0 (settle after the right-foot contact).
            var toWalk = idle.AddTransition(walk);
            ConfigureCrossfade(toWalk);
            toWalk.AddCondition(AnimatorConditionMode.Greater, WalkEnterSpeed, "Speed");
            var toIdle = walk.AddTransition(idle);
            ConfigureCrossfade(toIdle);
            toIdle.AddCondition(AnimatorConditionMode.Less, WalkExitSpeed, "Speed");

            EnsureThrowLayer(controller);
            EditorUtility.SetDirty(controller);
            AssetDatabase.SaveAssets();
            return controller;
        }

        /// <summary>Left-arm transform mask (UPPER_L and all its descendants: the 24 bones listed in idle_walk_r5 README section 3) for the future throwable layer.</summary>
        [MenuItem("Tools/FPKatana/Build Left Arm Mask + Throw Layer")]
        public static void BuildLeftArmMaskAndThrowLayer()
        {
            EnsureThrowLayer(AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath));
        }

        public static AvatarMask BuildLeftArmMask()
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            var leftArm = model.transform.Find(LeftArmRootPath)
                ?? throw new System.InvalidOperationException(LeftArmRootPath + " not found in " + ModelPath);
            var mask = AssetDatabase.LoadAssetAtPath<AvatarMask>(LeftArmMaskPath);
            if (mask == null)
            {
                mask = new AvatarMask();
                AssetDatabase.CreateAsset(mask, LeftArmMaskPath);
            }
            var all = model.GetComponentsInChildren<Transform>(true);
            mask.transformCount = all.Length;
            for (int i = 0; i < all.Length; i++)
            {
                mask.SetTransformPath(i, AnimationUtility.CalculateTransformPath(all[i], model.transform));
                mask.SetTransformActive(i, all[i] == leftArm || all[i].IsChildOf(leftArm));
            }
            for (var part = AvatarMaskBodyPart.Root; part < AvatarMaskBodyPart.LastBodyPart; part++)
                mask.SetHumanoidBodyPartActive(part, false);
            EditorUtility.SetDirty(mask);
            AssetDatabase.SaveAssets();
            return mask;
        }

        /// <summary>Adds (or refreshes) an override "Throw" layer, weight 0, masked to the left arm, with one empty state.</summary>
        public static void EnsureThrowLayer(AnimatorController controller)
        {
            var mask = BuildLeftArmMask();
            var layers = controller.layers;
            int index = System.Array.FindIndex(layers, l => l.name == ThrowLayerName);
            if (index < 0)
            {
                controller.AddLayer(ThrowLayerName);
                layers = controller.layers;
                index = layers.Length - 1;
            }
            var layer = layers[index];
            layer.avatarMask = mask;
            layer.blendingMode = AnimatorLayerBlendingMode.Override;
            layer.defaultWeight = 0f;
            var sm = layer.stateMachine;
            var empty = System.Array.Find(sm.states, s => s.state.name == "Empty").state ?? sm.AddState("Empty", new Vector3(300f, 100f, 0f));
            // No motion and no write-defaults: the layer contributes nothing until a throw clip is assigned.
            empty.motion = null;
            empty.writeDefaultValues = false;
            sm.defaultState = empty;
            controller.layers = layers;
            EditorUtility.SetDirty(controller);
            AssetDatabase.SaveAssets();
        }

        public static GameObject BuildViewmodelPrefab(RuntimeAnimatorController controller)
        {
            int viewmodelLayer = GetViewmodelLayer();
            EnsureFolder(Root + "/Prefabs");
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(model);
            instance.name = "FP_Katana_Viewmodel";
            instance.transform.SetLocalPositionAndRotation(Vector3.zero, Quaternion.identity);
            instance.transform.localScale = Vector3.one;
            foreach (var t in instance.GetComponentsInChildren<Transform>(true))
                t.gameObject.layer = viewmodelLayer;

            var animator = instance.GetComponent<Animator>();
            animator.runtimeAnimatorController = controller;
            animator.applyRootMotion = false;
            animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            foreach (var r in instance.GetComponentsInChildren<Renderer>())
            {
                r.shadowCastingMode = ShadowCastingMode.Off;
                r.lightProbeUsage = LightProbeUsage.BlendProbes;
            }

            var prefab = PrefabUtility.SaveAsPrefabAsset(instance, PrefabPath);
            Object.DestroyImmediate(instance);
            return prefab;
        }

        public static void BuildScene(GameObject viewmodelPrefab)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            RenderSettings.ambientMode = AmbientMode.Skybox;

            var lightGo = new GameObject("Directional Light");
            var light = lightGo.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 1.5f;
            light.color = new Color(1f, 0.956f, 0.894f);
            light.shadows = LightShadows.Soft;
            lightGo.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
            RenderSettings.sun = light;

            BuildEnvironment();

            var player = new GameObject("FPKatana_Player");
            player.transform.position = new Vector3(0f, 0.02f, 0f);
            var cc = player.AddComponent<CharacterController>();
            cc.height = 1.8f;
            cc.radius = 0.3f;
            cc.center = new Vector3(0f, 0.9f, 0f);
            cc.stepOffset = 0.3f;

            var pivot = new GameObject("CameraPivot").transform;
            pivot.SetParent(player.transform, false);
            pivot.localPosition = new Vector3(0f, EyeHeight, 0f);

            int viewmodelLayer = GetViewmodelLayer();
            var camGo = new GameObject("PlayerCamera");
            camGo.tag = "MainCamera";
            camGo.transform.SetParent(pivot, false);
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = CameraVerticalFov;
            cam.nearClipPlane = WorldNearClip;
            cam.farClipPlane = 300f;
            cam.cullingMask = ~(1 << viewmodelLayer);
            camGo.AddComponent<AudioListener>();
            var baseData = cam.GetUniversalAdditionalCameraData();
            baseData.renderType = CameraRenderType.Base;
            baseData.renderPostProcessing = false;

            // Overlay camera: fixed vFOV 60 / near 0.05 for the viewmodel only, drawn after the world with cleared depth.
            var vmCamGo = new GameObject("ViewmodelCamera");
            vmCamGo.transform.SetParent(camGo.transform, false);
            var vmCam = vmCamGo.AddComponent<Camera>();
            vmCam.fieldOfView = CameraVerticalFov;
            vmCam.nearClipPlane = ViewmodelNearClip;
            vmCam.farClipPlane = ViewmodelFarClip;
            vmCam.cullingMask = 1 << viewmodelLayer;
            var vmData = vmCam.GetUniversalAdditionalCameraData();
            vmData.renderType = CameraRenderType.Overlay;
            // New UniversalAdditionalCameraData defaults clearDepth to true (URP exposes it read-only).
            vmData.renderShadows = true;
            baseData.cameraStack.Add(vmCam);

            var viewmodel = (GameObject)PrefabUtility.InstantiatePrefab(viewmodelPrefab, camGo.transform);
            viewmodel.transform.SetLocalPositionAndRotation(Vector3.zero, Quaternion.identity);
            viewmodel.transform.localScale = Vector3.one;
            var animator = viewmodel.GetComponent<Animator>();

            var playerScript = player.AddComponent<FPTestPlayer>();
            var so = new SerializedObject(playerScript);
            so.FindProperty("actions").objectReferenceValue = AssetDatabase.LoadAssetAtPath<InputActionAsset>(InputActionsPath);
            so.FindProperty("cameraPivot").objectReferenceValue = pivot;
            so.FindProperty("viewmodelAnimator").objectReferenceValue = animator;
            so.ApplyModifiedPropertiesWithoutUndo();

            var bob = camGo.AddComponent<FPCameraBob>();
            var bobSo = new SerializedObject(bob);
            bobSo.FindProperty("viewmodelAnimator").objectReferenceValue = animator;
            bobSo.ApplyModifiedPropertiesWithoutUndo();

            EditorSceneManager.SaveScene(scene, ScenePath);
        }

        private static void BuildEnvironment()
        {
            var env = new GameObject("Environment").transform;
            var floorMat = LoadOrCreateMaterial("Env_Floor", new Color(0.55f, 0.55f, 0.55f), 0.2f, GetGridTexture());
            floorMat.SetTextureScale("_BaseMap", new Vector2(40f, 40f));
            var propMat = LoadOrCreateMaterial("Env_Prop", new Color(0.62f, 0.45f, 0.30f), 0.3f, null);
            var concreteMat = LoadOrCreateMaterial("Env_Concrete", new Color(0.42f, 0.44f, 0.47f), 0.15f, null);
            var refMat = LoadOrCreateMaterial("Env_HumanRef", new Color(0.20f, 0.45f, 0.75f), 0.4f, null);

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.name = "Floor_40m";
            floor.transform.SetParent(env, false);
            floor.transform.localScale = new Vector3(4f, 1f, 4f);
            floor.GetComponent<Renderer>().sharedMaterial = floorMat;

            // 1 m grid floor + props of known size for scale: crates 1 m / 0.5 m, table 0.75 m, pillar 3 m, 1.8 m person.
            Box(env, "Crate_1m_A", new Vector3(-1.5f, 0.5f, 4f), Vector3.one, 15f, propMat);
            Box(env, "Crate_1m_B", new Vector3(-1.5f, 1.5f, 4f), Vector3.one, -10f, propMat);
            Box(env, "Crate_0.5m", new Vector3(-0.6f, 0.25f, 3.5f), Vector3.one * 0.5f, 30f, propMat);
            Box(env, "Table_0.75m", new Vector3(1.6f, 0.375f, 3f), new Vector3(1.2f, 0.75f, 0.7f), 0f, propMat);
            Box(env, "Pillar_3m", new Vector3(2.5f, 1.5f, 7f), new Vector3(0.6f, 3f, 0.6f), 0f, concreteMat);
            Box(env, "Wall_3m", new Vector3(0f, 1.5f, 12f), new Vector3(10f, 3f, 0.3f), 0f, concreteMat);
            Box(env, "Wall_Side_3m", new Vector3(-6f, 1.5f, 6f), new Vector3(0.3f, 3f, 12f), 0f, concreteMat);

            var human = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            human.name = "HumanRef_1.8m";
            human.transform.SetParent(env, false);
            human.transform.localPosition = new Vector3(0.8f, 0.9f, 6f);
            human.transform.localScale = new Vector3(0.5f, 0.9f, 0.5f);
            human.GetComponent<Renderer>().sharedMaterial = refMat;

            foreach (var t in env.GetComponentsInChildren<Transform>())
                GameObjectUtility.SetStaticEditorFlags(t.gameObject, StaticEditorFlags.BatchingStatic | StaticEditorFlags.OccluderStatic | StaticEditorFlags.OccludeeStatic);
        }

        private static void Box(Transform parent, string name, Vector3 position, Vector3 size, float yaw, Material mat)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.SetLocalPositionAndRotation(position, Quaternion.Euler(0f, yaw, 0f));
            go.transform.localScale = size;
            go.GetComponent<Renderer>().sharedMaterial = mat;
        }

        private static Material LoadOrCreateMaterial(string name, Color color, float smoothness, Texture2D baseMap)
        {
            string path = MaterialDir + "/" + name + ".mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat == null)
            {
                mat = new Material(Shader.Find("Universal Render Pipeline/Lit"));
                AssetDatabase.CreateAsset(mat, path);
            }
            mat.SetColor("_BaseColor", color);
            mat.SetFloat("_Smoothness", smoothness);
            mat.SetTexture("_BaseMap", baseMap);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Texture2D GetGridTexture()
        {
            var existing = AssetDatabase.LoadAssetAtPath<Texture2D>(GridTexturePath);
            if (existing != null) return existing;

            const int size = 128;
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            var pixels = new Color32[size * size];
            for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
            {
                bool line = x < 2 || y < 2;
                bool half = x == size / 2 || y == size / 2;
                byte v = line ? (byte)60 : half ? (byte)150 : (byte)200;
                pixels[y * size + x] = new Color32(v, v, v, 255);
            }
            tex.SetPixels32(pixels);
            System.IO.File.WriteAllBytes(GridTexturePath, tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
            AssetDatabase.ImportAsset(GridTexturePath);
            var importer = (TextureImporter)AssetImporter.GetAtPath(GridTexturePath);
            importer.wrapMode = TextureWrapMode.Repeat;
            importer.anisoLevel = 8;
            importer.SaveAndReimport();
            return AssetDatabase.LoadAssetAtPath<Texture2D>(GridTexturePath);
        }

        private static void ConfigureCrossfade(AnimatorStateTransition t)
        {
            t.hasExitTime = false;
            t.hasFixedDuration = true;
            t.duration = CrossfadeSeconds;
            t.offset = 0f;
            t.interruptionSource = TransitionInterruptionSource.None;
        }

        private static (AnimationClip idle, AnimationClip walk) LoadClips()
        {
            AnimationClip idle = null, walk = null;
            foreach (var o in AssetDatabase.LoadAllAssetsAtPath(ModelPath))
            {
                if (o is not AnimationClip c) continue;
                if (c.name == "FP_Idle") idle = c;
                else if (c.name == "FP_Walk") walk = c;
            }
            if (idle == null || walk == null)
                throw new System.InvalidOperationException("FP_Idle / FP_Walk not found in " + ModelPath + " (clip import names).");
            return (idle, walk);
        }

        private static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path)) return;
            int slash = path.LastIndexOf('/');
            AssetDatabase.CreateFolder(path.Substring(0, slash), path.Substring(slash + 1));
        }

        private static int GetViewmodelLayer()
        {
            int layer = LayerMask.NameToLayer(ViewmodelLayerName);
            if (layer < 0)
                throw new System.InvalidOperationException($"Add a '{ViewmodelLayerName}' layer in Project Settings > Tags and Layers first.");
            return layer;
        }

        private static void AddSceneToBuildSettings()
        {
            var scenes = new System.Collections.Generic.List<EditorBuildSettingsScene>(EditorBuildSettings.scenes);
            if (scenes.Exists(s => s.path == ScenePath)) return;
            scenes.Add(new EditorBuildSettingsScene(ScenePath, true));
            EditorBuildSettings.scenes = scenes.ToArray();
        }
    }
}
