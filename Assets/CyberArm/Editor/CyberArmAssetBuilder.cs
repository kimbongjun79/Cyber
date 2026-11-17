using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using CyberArm;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace CyberArm.EditorTools
{
    /// <summary>
    /// Import builder shared by every CyberArm version (<see cref="CyberArmProfile"/>: v06 → Assets/CyberArm, v08b → Assets/CyberArm_v08b)
    /// with all approved motions (ArtSource/Arms/CyberHand_&lt;version&gt;/unity_export_all).
    /// Order: ImportFromSource (copy) -> ConfigureTextures -> BuildMaterials -> ConfigureModelImports -> BuildController -> BuildPrefab
    /// (-> BuildScene, v06 test scene only).
    /// Every step overwrites only the generated assets under the profile root (and Assets/Scenes/CyberArm_Test.unity); GUIDs of copied files are kept.
    /// </summary>
    public static class CyberArmAssetBuilder
    {
        public const string ScenePath = "Assets/Scenes/CyberArm_Test.unity";
        private const string WindowsBuildPath = "Builds/CyberArm_Test/CyberArm_Test.exe";
        private const string ViewmodelLayerName = "Viewmodel";

        // MANIFEST 2: CAM_FP_Anim vertical FOV 60, near 0.01 m. The base (world) camera keeps the project's 0.1 m.
        private const float VerticalFov = 60f;
        private const float ViewmodelNearClip = 0.01f;
        private const float ViewmodelFarClip = 5f;
        private const float WorldNearClip = 0.1f;

        public const string DashTake = "Katana_Dash";
        public const string DashInClip = CyberArmClipTester.DashInState;
        public const string DashLoopClip = "Katana_Dash_Loop";
        public const string DashOutClip = "Katana_Dash_Out";
        public const string DefaultState = "Katana_GuardHold";
        public const string KatanaToHandEvent = nameof(CyberArmKatanaSockets.KatanaToHand);
        public const string KatanaToScabbardEvent = nameof(CyberArmKatanaSockets.KatanaToScabbard);

        // ---------------------------------------------------------------- events.json / materials_urp.json (JsonUtility contract classes)
        [Serializable] public class SwordParent { public string take; public int frame; public string katana_parent; public string from; }
        [Serializable] public class LoopRanges { public int[] Katana_Dash; public int[] Katana_GuardHold; public int[] Katana_JumpAir; }
        [Serializable]
        public class TakeNames
        {
            public string Katana_Attack3, Katana_Recover_After1, Katana_Recover_After2, Katana_Dash, Katana_GuardEnter, Katana_GuardHold,
                Katana_GuardHit, Katana_GuardHitHeavy, Katana_GuardHitLeft, Katana_GuardExit, Katana_GuardSlam, Katana_JumpStart,
                Katana_JumpAir, Katana_JumpLand, Katana_Draw, Katana_Sheathe;
        }
        [Serializable] public class EventsFile { public int fps; public TakeNames take_names; public SwordParent[] sword_parent; public LoopRanges loops; }

        [Serializable]
        public class MaterialDef
        {
            public float[] base_color_linear; public string base_color_texture; public float metallic; public string metallic_roughness_texture;
            public float smoothness; public string normal_texture; public float[] emission_color_linear; public float emission_strength_blender;
            public string[] emission_driver;
        }
        /// <summary>v06 materials (field name = material name).</summary>
        [Serializable]
        public class MaterialSet
        {
            public MaterialDef M_CA6_SatinLight, M_CA6_Gunmetal, M_CA6_CoreBlack, M_CA6_Teal, M_CA6_Cavity, M_CA6_EdgeLight, M_CA6_BrightMetal,
                M_Katana_Cyber_v01_CA;
        }
        /// <summary>v08b materials (field name = material name).</summary>
        [Serializable]
        public class MaterialSetV08b
        {
            public MaterialDef M_CA8_SatinLight, M_CA8_Gunmetal, M_CA8_CoreBlack, M_CA8_GlowBlue, M_CA8_Cavity, M_CA8_EdgeLight, M_CA8_BrightMetal,
                M_Katana_Cyber_v01_CA;
        }

        public static EventsFile LoadEvents(CyberArmProfile p) => JsonUtility.FromJson<EventsFile>(File.ReadAllText(p.EventsPath));

        /// <summary>Take name -> source action name (FX table prefix), in MANIFEST order.</summary>
        public static List<KeyValuePair<string, string>> TakeActions(CyberArmProfile p)
        {
            var names = LoadEvents(p).take_names;
            return typeof(TakeNames).GetFields().Select(f => new KeyValuePair<string, string>(f.Name, (string)f.GetValue(names))).ToList();
        }

        public static Dictionary<string, int[]> Loops(CyberArmProfile p)
        {
            var loops = LoadEvents(p).loops;
            return typeof(LoopRanges).GetFields().ToDictionary(f => f.Name, f => (int[])f.GetValue(loops));
        }

        private static IEnumerable<string> MaterialNames(CyberArmProfile p) => p.MaterialSetType.GetFields().Select(f => f.Name);

        // ---------------------------------------------------------------- menu
        [MenuItem("Tools/CyberArm/Build All (import settings, materials, controller, prefab, test scene)")]
        public static void BuildAll()
        {
            var p = CyberArmProfile.V06;
            ConfigureTextures(p);
            BuildMaterials(p);
            ConfigureModelImports(p);
            var controller = BuildController(p);
            var prefab = BuildPrefab(p, controller);
            BuildScene(prefab);
        }

        [MenuItem("Tools/CyberArm/v08b/Import From Source (unity_export_all → Assets/CyberArm_v08b)")]
        public static void ImportV08b() => ImportFromSource(CyberArmProfile.V08b);

        /// <summary>
        /// Copies unity_export_all (fbx/, textures/ except the URP-split ORM, fx/, events.json, materials_urp.json) into the profile root,
        /// keeping the GUID of files already there, then applies the import settings and builds materials / controller / prefab.
        /// No scene is (re)built.
        /// </summary>
        public static void ImportFromSource(CyberArmProfile p, string sourceDir = null)
        {
            sourceDir ??= p.DefaultSource;
            foreach (var dir in new[] { p.ModelDir, p.TextureDir, p.FxDir, p.MaterialDir, p.Root + "/Animation", p.Root + "/Prefabs" })
                EnsureFolder(dir);
            foreach (var f in Directory.GetFiles(Path.Combine(sourceDir, "fbx"), p.ModelName + "*.fbx"))
                File.Copy(f, Path.Combine(p.ModelDir, Path.GetFileName(f)), true);
            // The ORM texture is already split for URP (MetallicSmoothness + Occlusion) in the same folder.
            foreach (var f in Directory.GetFiles(Path.Combine(sourceDir, "textures"), "*.png").Where(f => !Path.GetFileName(f).Contains("_ORM_")))
                File.Copy(f, Path.Combine(p.TextureDir, Path.GetFileName(f)), true);
            foreach (var f in Directory.GetFiles(Path.Combine(sourceDir, "fx"), "*.csv"))
                File.Copy(f, Path.Combine(p.FxDir, Path.GetFileName(f)), true);
            File.Copy(Path.Combine(sourceDir, "events.json"), p.EventsPath, true);
            File.Copy(Path.Combine(sourceDir, "materials_urp.json"), p.MaterialsJsonPath, true);
            CopyExtraTakes(p);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            ConfigureTextures(p);
            BuildMaterials(p);
            ConfigureModelImports(p);
            BuildPrefab(p, BuildController(p));
        }

        [MenuItem("Tools/CyberArm/v08b/Import Extra Takes (knife-throw lowering)")]
        public static void ImportExtraTakesV08b() => ImportExtraTakes(CyberArmProfile.V08b);

        /// <summary>
        /// Copies and imports only the profile's extra takes and rebuilds the controller in place (GUID kept). The prefab and the
        /// other takes are untouched, so scene instances and their overrides stay as they are.
        /// </summary>
        public static void ImportExtraTakes(CyberArmProfile p)
        {
            CopyExtraTakes(p);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            ConfigureExtraTakes(p, ModelAvatar(p));
            BuildController(p);
        }

        private static void CopyExtraTakes(CyberArmProfile p)
        {
            foreach (var take in p.ExtraTakes)
            {
                string src = Path.Combine(p.ExtraSource, "fbx", $"{p.ModelName}@{take}.fbx");
                if (!File.Exists(src)) throw new InvalidOperationException("Missing extra take " + src);
                File.Copy(src, p.TakePath(take), true);
            }
        }

        private static Avatar ModelAvatar(CyberArmProfile p) =>
            AssetDatabase.LoadAllAssetsAtPath(p.ModelPath).OfType<Avatar>().FirstOrDefault()
            ?? throw new InvalidOperationException("No avatar generated for " + p.ModelPath);

        /// <summary>Extra takes: same importer settings, one clip named after the take, no loop, no events.</summary>
        private static void ConfigureExtraTakes(CyberArmProfile p, Avatar avatar)
        {
            foreach (var take in p.ExtraTakes)
            {
                var ti = (ModelImporter)AssetImporter.GetAtPath(p.TakePath(take))
                    ?? throw new InvalidOperationException("Missing " + p.TakePath(take));
                ApplyCommon(ti);
                ti.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
                ti.sourceAvatar = avatar;
                ti.importAnimation = true;
                ti.materialImportMode = ModelImporterMaterialImportMode.None;
                var src = ti.defaultClipAnimations;
                if (src.Length != 1) throw new InvalidOperationException($"{take}: expected 1 take, found {src.Length}");
                src[0].name = take;
                SetupClip(src[0], false);
                ti.clipAnimations = src;
                ti.SaveAndReimport();
            }
        }

        // ---------------------------------------------------------------- textures / materials
        /// <summary>Textures copied from unity_export_all/textures (Env_* are generated for the v06 test scene).</summary>
        private static IEnumerable<string> SourceTexturePaths(CyberArmProfile p) =>
            Directory.GetFiles(p.TextureDir, "*.png").Select(f => f.Replace('\\', '/')).Where(f => !Path.GetFileName(f).StartsWith("Env_"));

        [MenuItem("Tools/CyberArm/Steps/Configure Textures")]
        public static void ConfigureTexturesV06() => ConfigureTextures(CyberArmProfile.V06);

        public static void ConfigureTextures(CyberArmProfile p)
        {
            foreach (var path in SourceTexturePaths(p))
            {
                var ti = (TextureImporter)AssetImporter.GetAtPath(path);
                string name = Path.GetFileNameWithoutExtension(path);
                bool normal = name.Contains("Normal");
                bool data = name.Contains("MetallicSmoothness") || name.Contains("Occlusion");
                ti.textureType = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
                ti.sRGBTexture = !(normal || data);
                ti.alphaSource = name.Contains("MetallicSmoothness") ? TextureImporterAlphaSource.FromInput : TextureImporterAlphaSource.None;
                ti.maxTextureSize = 4096;
                ti.mipmapEnabled = true;
                ti.anisoLevel = 4;
                ti.textureCompression = TextureImporterCompression.CompressedHQ;
                ti.SaveAndReimport();
            }
        }

        [MenuItem("Tools/CyberArm/Steps/Build Materials")]
        public static void BuildMaterialsV06() => BuildMaterials(CyberArmProfile.V06);

        public static void BuildMaterials(CyberArmProfile p)
        {
            EnsureFolder(p.MaterialDir);
            var set = JsonUtility.FromJson(File.ReadAllText(p.MaterialsJsonPath), typeof(MaterialsFileOf<>).MakeGenericType(p.MaterialSetType));
            var materials = set.GetType().GetField("materials").GetValue(set);
            foreach (var field in p.MaterialSetType.GetFields())
            {
                var def = (MaterialDef)field.GetValue(materials);
                if (def == null) throw new InvalidOperationException(field.Name + " missing in " + p.MaterialsJsonPath);
                var mat = LoadOrCreateLit(p, field.Name);
                bool textured = !string.IsNullOrEmpty(def.base_color_texture);
                // Linear values from Blender; Material.SetColor takes sRGB-space colours in a linear project, hence .gamma.
                mat.SetColor("_BaseColor", textured ? Color.white : Linear(def.base_color_linear, 1f).gamma);
                mat.SetTexture("_BaseMap", textured ? Tex(p, def.base_color_texture) : null);
                mat.SetFloat("_Metallic", def.metallic);
                mat.SetFloat("_Smoothness", def.smoothness);
                mat.SetTexture("_MetallicGlossMap", null);
                mat.SetTexture("_OcclusionMap", null);
                if (!string.IsNullOrEmpty(def.metallic_roughness_texture))
                {
                    // ORM (R occlusion, G roughness, B metal) is split for URP: MetallicSmoothness (R metal, A 1-roughness) + Occlusion.
                    var stem = def.metallic_roughness_texture.Replace("_ORM_", "_");
                    mat.SetTexture("_MetallicGlossMap", Tex(p, stem.Replace("_4K", "_MetallicSmoothness_4K")));
                    mat.SetTexture("_OcclusionMap", Tex(p, stem.Replace("_4K", "_Occlusion_4K")));
                    mat.SetFloat("_Metallic", 1f);
                    mat.SetFloat("_Smoothness", 1f);
                    mat.SetFloat("_SmoothnessTextureChannel", 0f);
                    mat.SetFloat("_OcclusionStrength", 1f);
                }
                mat.SetTexture("_BumpMap", Tex(p, def.normal_texture));
                mat.SetFloat("_BumpScale", 1f);

                // Glow: Blender strength 1 ~ Unity intensity 0 EV, i.e. HDR colour = linear colour x strength, baked at the profile's rest strength.
                int glow = Array.FindIndex(p.Glows, g => g.Material == field.Name);
                bool katana = field.Name == "M_Katana_Cyber_v01_CA";
                if (glow >= 0)
                {
                    var c = katana ? Color.white : Linear(def.emission_color_linear, 1f);
                    mat.SetColor("_EmissionColor", (c * p.Glows[glow].RestStrength).gamma);
                    mat.SetTexture("_EmissionMap", katana ? Tex(p, "Katana_Cyber_v01_EmissionMask_2K") : null);
                    mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                }
                else
                {
                    mat.SetColor("_EmissionColor", Color.black);
                    mat.SetTexture("_EmissionMap", null);
                    mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.EmissiveIsBlack;
                }
                SetKeyword(mat, "_EMISSION", glow >= 0);
                SetKeyword(mat, "_NORMALMAP", mat.GetTexture("_BumpMap") != null);
                SetKeyword(mat, "_METALLICSPECGLOSSMAP", mat.GetTexture("_MetallicGlossMap") != null);
                SetKeyword(mat, "_OCCLUSIONMAP", mat.GetTexture("_OcclusionMap") != null);
                EditorUtility.SetDirty(mat);
            }
            AssetDatabase.SaveAssets();
        }

        [Serializable] private class MaterialsFileOf<T> { public string note; public T materials; }

        private static Color Linear(float[] c, float a) => new Color(c[0], c[1], c[2], a);

        private static Texture2D Tex(CyberArmProfile p, string name)
        {
            if (string.IsNullOrEmpty(name)) return null;
            var t = AssetDatabase.LoadAssetAtPath<Texture2D>($"{p.TextureDir}/{name}.png");
            if (t == null) throw new InvalidOperationException($"Texture {name}.png not found in {p.TextureDir}");
            return t;
        }

        private static Material LoadOrCreateLit(CyberArmProfile p, string name)
        {
            string path = $"{p.MaterialDir}/{name}.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat == null)
            {
                mat = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = name };
                AssetDatabase.CreateAsset(mat, path);
            }
            return mat;
        }

        private static void SetKeyword(Material m, string keyword, bool on)
        {
            if (on) m.EnableKeyword(keyword); else m.DisableKeyword(keyword);
        }

        // ---------------------------------------------------------------- model / take import
        [MenuItem("Tools/CyberArm/Steps/Configure Model Imports")]
        public static void ConfigureModelImportsV06() => ConfigureModelImports(CyberArmProfile.V06);

        public static void ConfigureModelImports(CyberArmProfile p)
        {
            var model = (ModelImporter)AssetImporter.GetAtPath(p.ModelPath);
            ApplyCommon(model);
            model.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            model.importAnimation = false;
            model.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
            foreach (var name in MaterialNames(p))
                model.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), name),
                    AssetDatabase.LoadAssetAtPath<Material>($"{p.MaterialDir}/{name}.mat"));
            model.SaveAndReimport();
            var avatar = ModelAvatar(p);

            var events = LoadEvents(p);
            var loops = Loops(p);
            foreach (var take in TakeActions(p).Select(a => a.Key))
            {
                var ti = (ModelImporter)AssetImporter.GetAtPath(p.TakePath(take))
                    ?? throw new InvalidOperationException("Missing " + p.TakePath(take));
                ApplyCommon(ti);
                ti.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
                ti.sourceAvatar = avatar;
                ti.importAnimation = true;
                ti.materialImportMode = ModelImporterMaterialImportMode.None;
                var src = ti.defaultClipAnimations;
                if (src.Length != 1) throw new InvalidOperationException($"{take}: expected 1 take, found {src.Length}");
                var full = src[0];
                full.name = take;
                bool wholeLoop = loops.TryGetValue(take, out var range) && range[0] == Mathf.RoundToInt(full.firstFrame) && range[1] == Mathf.RoundToInt(full.lastFrame);
                SetupClip(full, wholeLoop);
                full.events = events.sword_parent.Where(e => e.take == take).Select(e => new AnimationEvent
                {
                    // ModelImporter event time is normalised over the clip range.
                    time = (e.frame - full.firstFrame) / (full.lastFrame - full.firstFrame),
                    functionName = e.katana_parent == "Katana_HandSlot" ? KatanaToHandEvent : KatanaToScabbardEvent,
                }).ToArray();
                var clips = new List<ModelImporterClipAnimation> { full };
                if (take == DashTake)
                {
                    // Loop range f10-22 (inclusive; f22 = f10 pose): split into in / loop / out clips on the same take.
                    clips.Add(Segment(full, DashInClip, full.firstFrame, range[0], false));
                    clips.Add(Segment(full, DashLoopClip, range[0], range[1], true));
                    clips.Add(Segment(full, DashOutClip, range[1], full.lastFrame, false));
                }
                ti.clipAnimations = clips.ToArray();
                ti.SaveAndReimport();
            }
            ConfigureExtraTakes(p, avatar);
        }

        internal static void ApplyCommon(ModelImporter mi)
        {
            mi.animationType = ModelImporterAnimationType.Generic;
            mi.bakeAxisConversion = true;
            mi.globalScale = 1f;
            // Take FBX have a single top node (FX_CamBase); without this Unity makes it the clip root and the curve paths lose
            // the "FX_CamBase/" prefix of the model hierarchy (the bones would not bind).
            mi.preserveHierarchy = true;
            mi.useFileScale = true;
            mi.importCameras = false;
            mi.importLights = false;
            mi.importBlendShapes = false;
            mi.optimizeGameObjects = false;
            mi.resampleCurves = false;
            mi.animationCompression = ModelImporterAnimationCompression.Off;
            mi.removeConstantScaleCurves = false;
        }

        internal static void SetupClip(ModelImporterClipAnimation c, bool loop)
        {
            c.loopTime = loop;
            c.loopPose = false;
            c.lockRootRotation = c.lockRootHeightY = c.lockRootPositionXZ = false;
            c.keepOriginalOrientation = c.keepOriginalPositionY = c.keepOriginalPositionXZ = true;
        }

        private static ModelImporterClipAnimation Segment(ModelImporterClipAnimation src, string name, float first, float last, bool loop)
        {
            var c = new ModelImporterClipAnimation { name = name, takeName = src.takeName, firstFrame = first, lastFrame = last };
            SetupClip(c, loop);
            return c;
        }

        public static AnimationClip LoadClip(CyberArmProfile p, string take, string clipName = null)
        {
            clipName ??= take;
            return AssetDatabase.LoadAllAssetsAtPath(p.TakePath(take)).OfType<AnimationClip>().FirstOrDefault(c => c.name == clipName)
                ?? throw new InvalidOperationException($"Clip {clipName} not found in {p.TakePath(take)}");
        }

        // ---------------------------------------------------------------- controller
        [MenuItem("Tools/CyberArm/Steps/Build Controller")]
        public static void BuildControllerV06() => BuildController(CyberArmProfile.V06);

        public static AnimatorController BuildController(CyberArmProfile p)
        {
            EnsureFolder(p.Root + "/Animation");
            // Rebuild in place so the controller keeps its GUID across re-imports.
            var controller = AssetDatabase.LoadAssetAtPath<AnimatorController>(p.ControllerPath)
                ?? AnimatorController.CreateAnimatorControllerAtPath(p.ControllerPath);
            while (controller.layers.Length > 1) controller.RemoveLayer(controller.layers.Length - 1);
            foreach (var param in controller.parameters) controller.RemoveParameter(param);
            var sm = controller.layers[0].stateMachine;
            foreach (var s in sm.states) sm.RemoveState(s.state);
            foreach (var t in sm.anyStateTransitions) sm.RemoveAnyStateTransition(t);
            foreach (var t in sm.entryTransitions) sm.RemoveEntryTransition(t);
            controller.AddParameter(CyberArmClipTester.DashHoldParameter, AnimatorControllerParameterType.Bool);
            var takes = TakeActions(p).Select(a => a.Key).ToList();
            AnimatorState defaultState = null;
            for (int i = 0; i < takes.Count; i++)
            {
                var s = sm.AddState(takes[i], new Vector3(300f + (i / 8) * 260f, 60f + (i % 8) * 60f, 0f));
                s.motion = LoadClip(p, takes[i]);
                if (takes[i] == DefaultState) defaultState = s;
            }
            sm.defaultState = defaultState ?? throw new InvalidOperationException(DefaultState + " missing");

            // Dash loop chain: In (f0-10) -> Loop (f10-22) while DashHold -> Out (f22-30) at the end of a loop cycle.
            var dashIn = sm.AddState(DashInClip, new Vector3(860f, 60f, 0f));
            dashIn.motion = LoadClip(p, DashTake, DashInClip);
            var dashLoop = sm.AddState(DashLoopClip, new Vector3(860f, 140f, 0f));
            dashLoop.motion = LoadClip(p, DashTake, DashLoopClip);
            var dashOut = sm.AddState(DashOutClip, new Vector3(860f, 220f, 0f));
            dashOut.motion = LoadClip(p, DashTake, DashOutClip);
            var toLoop = dashIn.AddTransition(dashLoop);
            Cut(toLoop, true);
            var toOut = dashLoop.AddTransition(dashOut);
            Cut(toOut, true);
            toOut.AddCondition(AnimatorConditionMode.IfNot, 0f, CyberArmClipTester.DashHoldParameter);

            // Extra takes (no transitions; played by game code).
            for (int i = 0; i < p.ExtraTakes.Length; i++)
                sm.AddState(p.ExtraTakes[i], new Vector3(1120f, 60f + i * 60f, 0f)).motion = LoadClip(p, p.ExtraTakes[i]);

            EditorUtility.SetDirty(controller);
            AssetDatabase.SaveAssets();
            return controller;
        }

        private static void Cut(AnimatorStateTransition t, bool atEnd)
        {
            t.hasExitTime = atEnd;
            t.exitTime = 1f;
            t.hasFixedDuration = true;
            t.duration = 0f;
            t.offset = 0f;
            t.interruptionSource = TransitionInterruptionSource.None;
        }

        // ---------------------------------------------------------------- prefab
        [MenuItem("Tools/CyberArm/Steps/Build Prefab")]
        public static void BuildPrefabMenu() => BuildPrefab(CyberArmProfile.V06, AssetDatabase.LoadAssetAtPath<AnimatorController>(CyberArmProfile.V06.ControllerPath));

        public static GameObject BuildPrefab(CyberArmProfile p, RuntimeAnimatorController controller)
        {
            int layer = ViewmodelLayer();
            EnsureFolder(p.Root + "/Prefabs");
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(p.ModelPath);
            var go = (GameObject)PrefabUtility.InstantiatePrefab(model);
            try
            {
                go.name = p.PrefabName;
                go.transform.SetLocalPositionAndRotation(Vector3.zero, Quaternion.identity);
                go.transform.localScale = Vector3.one;
                foreach (var t in go.GetComponentsInChildren<Transform>(true))
                    t.gameObject.layer = layer;

                if (!go.TryGetComponent<Animator>(out var animator)) animator = go.AddComponent<Animator>();
                animator.runtimeAnimatorController = controller;
                animator.applyRootMotion = false;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                {
                    r.shadowCastingMode = ShadowCastingMode.Off;
                    r.lightProbeUsage = LightProbeUsage.BlendProbes;
                    // The skinned arm leaves its import bounds in several takes (Draw / Sheathe reach down); never cull the viewmodel.
                    if (r is SkinnedMeshRenderer smr) smr.updateWhenOffscreen = true;
                }

                var sockets = go.AddComponent<CyberArmKatanaSockets>();
                var so = new SerializedObject(sockets);
                so.FindProperty("katana").objectReferenceValue = Find(go, "Katana_Cyber_v01");
                so.FindProperty("handSlot").objectReferenceValue = Find(go, "Katana_HandSlot");
                so.FindProperty("scabbardSlot").objectReferenceValue = Find(go, "Katana_ScabbardSlot");
                so.ApplyModifiedPropertiesWithoutUndo();

                var fx = go.AddComponent<CyberArmFxPlayer>();
                so = new SerializedObject(fx);
                so.FindProperty("animator").objectReferenceValue = animator;
                so.FindProperty("camShake").objectReferenceValue = Find(go, "FX_CamShake");
                so.FindProperty("body").objectReferenceValue = Find(go, "FX_Body");
                so.FindProperty("glowMaterials").arraySize = 0;
                var glow = so.FindProperty("glowChannels");
                glow.arraySize = p.Glows.Length;
                for (int i = 0; i < p.Glows.Length; i++)
                {
                    var e = glow.GetArrayElementAtIndex(i);
                    e.FindPropertyRelative("material").objectReferenceValue = AssetDatabase.LoadAssetAtPath<Material>($"{p.MaterialDir}/{p.Glows[i].Material}.mat");
                    e.FindPropertyRelative("column").stringValue = p.Glows[i].Column;
                    e.FindPropertyRelative("restStrength").floatValue = p.Glows[i].RestStrength;
                }
                var takes = TakeActions(p);
                var tables = so.FindProperty("takes");
                tables.arraySize = takes.Count;
                for (int i = 0; i < takes.Count; i++)
                {
                    var e = tables.GetArrayElementAtIndex(i);
                    e.FindPropertyRelative("take").stringValue = takes[i].Key;
                    e.FindPropertyRelative("camFx").objectReferenceValue = FxTable(p, takes[i].Value, "CamFX");
                    e.FindPropertyRelative("bodyFx").objectReferenceValue = FxTable(p, takes[i].Value, "BodyFX");
                    e.FindPropertyRelative("cyberFx").objectReferenceValue = FxTable(p, takes[i].Value, "CyberFX");
                }
                var dashRange = Loops(p)[DashTake];
                var segs = so.FindProperty("segments");
                segs.arraySize = 3;
                SetSegment(segs.GetArrayElementAtIndex(0), DashInClip, 0f);
                SetSegment(segs.GetArrayElementAtIndex(1), DashLoopClip, dashRange[0]);
                SetSegment(segs.GetArrayElementAtIndex(2), DashOutClip, dashRange[1]);
                so.ApplyModifiedPropertiesWithoutUndo();

                return PrefabUtility.SaveAsPrefabAsset(go, p.PrefabPath);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(go);
            }
        }

        private static void SetSegment(SerializedProperty prop, string clip, float start)
        {
            prop.FindPropertyRelative("clip").stringValue = clip;
            prop.FindPropertyRelative("take").stringValue = DashTake;
            prop.FindPropertyRelative("startFrame").floatValue = start;
        }

        /// <summary>0.25-frame table (&lt;action&gt;_&lt;kind&gt;_q.csv) of the given source action.</summary>
        private static TextAsset FxTable(CyberArmProfile p, string action, string kind)
        {
            string path = $"{p.FxDir}/{action}_{kind}_q.csv";
            return AssetDatabase.LoadAssetAtPath<TextAsset>(path) ?? throw new InvalidOperationException("Missing " + path);
        }

        public static Transform Find(GameObject root, string name) =>
            root.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == name)
            ?? throw new InvalidOperationException($"{name} not found under {root.name}");

        // ---------------------------------------------------------------- v06 test scene
        [MenuItem("Tools/CyberArm/Steps/Build Test Scene")]
        public static void BuildSceneMenu() => BuildScene(AssetDatabase.LoadAssetAtPath<GameObject>(CyberArmProfile.V06.PrefabPath));

        public static void BuildScene(GameObject prefab)
        {
            for (int i = 0; i < EditorSceneManager.sceneCount; i++)
                if (EditorSceneManager.GetSceneAt(i).isDirty)
                    throw new InvalidOperationException($"Scene {EditorSceneManager.GetSceneAt(i).path} has unsaved changes; save or discard it first.");
            int layer = ViewmodelLayer();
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

            BuildEnvironment(CyberArmProfile.V06);

            var player = new GameObject("CyberArm_Player");
            var vm = (GameObject)PrefabUtility.InstantiatePrefab(prefab, player.transform);
            vm.transform.SetLocalPositionAndRotation(Vector3.zero, Quaternion.identity);

            // Cameras ride on CAM_FP_Anim (under FX_CamShake), so CamFX moves the view and the arm together as in Blender.
            var camNode = Find(vm, "CAM_FP_Anim");
            var camGo = new GameObject("PlayerCamera") { layer = 0, tag = "MainCamera" };
            camGo.transform.SetParent(camNode, false);
            var fwd = CyberArmFxPlayer.BlenderToUnityVector(new Vector3(0f, 1f, 0f));
            var up = CyberArmFxPlayer.BlenderToUnityVector(new Vector3(0f, 0f, 1f));
            // CAM_FP_Anim imports with its own axes (forward = -X); the Unity camera looks along the Blender view (+Y) = Unity +Z.
            camGo.transform.rotation = player.transform.rotation * Quaternion.LookRotation(fwd, up);
            camGo.transform.localPosition = Vector3.zero;
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = VerticalFov;
            cam.nearClipPlane = WorldNearClip;
            cam.farClipPlane = 300f;
            cam.cullingMask = ~(1 << layer);
            camGo.AddComponent<AudioListener>();
            var baseData = cam.GetUniversalAdditionalCameraData();
            baseData.renderType = CameraRenderType.Base;
            baseData.renderPostProcessing = false;

            var vmCamGo = new GameObject("ViewmodelCamera") { layer = 0 };
            vmCamGo.transform.SetParent(camGo.transform, false);
            var vmCam = vmCamGo.AddComponent<Camera>();
            vmCam.fieldOfView = VerticalFov;
            vmCam.nearClipPlane = ViewmodelNearClip;
            vmCam.farClipPlane = ViewmodelFarClip;
            vmCam.cullingMask = 1 << layer;
            var vmData = vmCam.GetUniversalAdditionalCameraData();
            vmData.renderType = CameraRenderType.Overlay;
            vmData.renderShadows = true;
            baseData.cameraStack.Add(vmCam);

            var testerGo = new GameObject("CyberArm_Tester");
            var tester = testerGo.AddComponent<CyberArmClipTester>();
            var so = new SerializedObject(tester);
            so.FindProperty("animator").objectReferenceValue = vm.GetComponent<Animator>();
            so.FindProperty("sockets").objectReferenceValue = vm.GetComponent<CyberArmKatanaSockets>();
            so.FindProperty("fx").objectReferenceValue = vm.GetComponent<CyberArmFxPlayer>();
            so.FindProperty("startTake").intValue = Array.IndexOf(CyberArmClipTester.Takes, DefaultState);
            so.ApplyModifiedPropertiesWithoutUndo();

            EditorSceneManager.SaveScene(scene, ScenePath);
        }

        private static void BuildEnvironment(CyberArmProfile p)
        {
            var env = new GameObject("Environment").transform;
            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.name = "Floor_20m";
            floor.transform.SetParent(env, false);
            floor.transform.localScale = new Vector3(2f, 1f, 2f);
            var floorMat = LoadOrCreateEnv(p, "Env_CA_Floor", new Color(0.5f, 0.5f, 0.52f), 0.25f);
            floorMat.SetTexture("_BaseMap", GridTexture(p));
            floorMat.SetTextureScale("_BaseMap", new Vector2(20f, 20f));
            floor.GetComponent<Renderer>().sharedMaterial = floorMat;
            var propMat = LoadOrCreateEnv(p, "Env_CA_Prop", new Color(0.35f, 0.4f, 0.48f), 0.4f);
            // Size references: 1 m crate ahead, 3 m wall behind it.
            Box(env, "Crate_1m", new Vector3(0.9f, 0.5f, 3f), Vector3.one, 20f, propMat);
            Box(env, "Wall_3m", new Vector3(0f, 1.5f, 7f), new Vector3(8f, 3f, 0.3f), 0f, propMat);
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

        private static Material LoadOrCreateEnv(CyberArmProfile p, string name, Color color, float smoothness)
        {
            var mat = LoadOrCreateLit(p, name);
            mat.SetColor("_BaseColor", color);
            mat.SetFloat("_Smoothness", smoothness);
            mat.SetFloat("_Metallic", 0f);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Texture2D GridTexture(CyberArmProfile p)
        {
            string path = p.TextureDir + "/Env_CA_Grid.png";
            var existing = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if (existing != null) return existing;
            const int size = 128;
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            var pixels = new Color32[size * size];
            for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
            {
                byte v = x < 2 || y < 2 ? (byte)60 : x == size / 2 || y == size / 2 ? (byte)150 : (byte)200;
                pixels[y * size + x] = new Color32(v, v, v, 255);
            }
            tex.SetPixels32(pixels);
            File.WriteAllBytes(path, tex.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(tex);
            AssetDatabase.ImportAsset(path);
            var ti = (TextureImporter)AssetImporter.GetAtPath(path);
            ti.wrapMode = TextureWrapMode.Repeat;
            ti.anisoLevel = 8;
            ti.SaveAndReimport();
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        // ---------------------------------------------------------------- build
        [MenuItem("Tools/CyberArm/Build Windows Player (test scene only)")]
        public static void BuildWindowsPlayer()
        {
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = WindowsBuildPath,
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.None,
            });
            var details = new System.Text.StringBuilder();
            details.AppendLine($"result={report.summary.result} errors={report.summary.totalErrors} warnings={report.summary.totalWarnings} bytes={report.summary.totalSize} duration={report.summary.totalTime}");
            foreach (var step in report.steps)
                foreach (var message in step.messages)
                    if (message.type is LogType.Error or LogType.Exception or LogType.Warning)
                        details.AppendLine(message.type + ": " + message.content);
            File.WriteAllText(Path.Combine(Path.GetDirectoryName(WindowsBuildPath)!, "build_report.txt"), details.ToString());
            Debug.Log($"CyberArm Windows build: {report.summary.result}, errors {report.summary.totalErrors} -> {WindowsBuildPath}");
        }

        // ---------------------------------------------------------------- helpers
        internal static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path)) return;
            int slash = path.LastIndexOf('/');
            EnsureFolder(path.Substring(0, slash));
            AssetDatabase.CreateFolder(path.Substring(0, slash), path.Substring(slash + 1));
        }

        internal static int ViewmodelLayer()
        {
            int layer = LayerMask.NameToLayer(ViewmodelLayerName);
            if (layer < 0) throw new InvalidOperationException($"Add a '{ViewmodelLayerName}' layer in Project Settings > Tags and Layers first.");
            return layer;
        }
    }
}
