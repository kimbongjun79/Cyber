using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using CyberArm;
using CyberArm.EditorTools;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using UnityEngine.Rendering;

namespace DaggerThrow.EditorTools
{
    /// <summary>
    /// Import of the left-arm dagger throw (ArtSource/Anim/Dagger/unity_export, MANIFEST.md) into Assets/DaggerThrow:
    /// left arm LArm_v08b + take Dagger_Throw_L + stand-alone dagger Dagger_v01 (projectile visual).
    /// Same importer settings as the CyberArm takes (<see cref="CyberArmAssetBuilder.ApplyCommon"/>). The arm meshes use the v08b arm
    /// materials (same names, mirrored UVs), so they are remapped to Assets/CyberArm_v08b/Materials; only M_Dagger_v01 is new.
    /// The prefab's <see cref="DaggerThrowArm"/> gets the grab / release times from events.json — the game reads no hard-coded value.
    /// </summary>
    public static class DaggerThrowAssetBuilder
    {
        public const string Root = "Assets/DaggerThrow";
        public const string DefaultSource = "C:/dev/Cyber/ArtSource/Anim/Dagger/unity_export";
        public const string ModelDir = Root + "/Models";
        public const string ArmModelPath = ModelDir + "/LArm_v08b.fbx";
        public const string TakePath = ModelDir + "/LArm_v08b@Dagger_Throw_L.fbx";
        public const string DaggerModelPath = ModelDir + "/Dagger_v01.fbx";
        public const string TextureDir = Root + "/Textures";
        public const string MaterialDir = Root + "/Materials";
        public const string DaggerMaterialPath = MaterialDir + "/M_Dagger_v01.mat";
        public const string EventsPath = Root + "/Data/events.json";
        public const string ControllerPath = Root + "/Animation/LArm_v08b_Dagger.controller";
        public const string PrefabPath = Root + "/Prefabs/LArm_v08b_Dagger.prefab";
        public const string ThrowTake = "Dagger_Throw_L";
        private const string ArmMaterialDir = "Assets/CyberArm_v08b/Materials";
        private const string KnifeProjectilePath = "Assets/Tutorial/Prefabs/Projectile_Knife.prefab";

        // ---------------------------------------------------------------- events.json (JsonUtility contract)
        [Serializable] public class ParentSwitch { public float frame; public float time_s; public string parent; public string from; }
        [Serializable] public class Release { public float frame; public float time_s; public float speed_mps; public float spin_rev_s; }
        [Serializable]
        public class EventsFile
        {
            public int fps; public string take; public int length_frames; public float length_s;
            public ParentSwitch[] dagger_parent; public Release release; public string[] blocked_right_takes_during_throw;
        }

        public static EventsFile LoadEvents() => JsonUtility.FromJson<EventsFile>(File.ReadAllText(EventsPath));

        [MenuItem("Tools/DaggerThrow/Import From Source (Anim/Dagger/unity_export → Assets/DaggerThrow)")]
        public static void ImportMenu() => ImportFromSource();

        public static void ImportFromSource(string sourceDir = DefaultSource)
        {
            foreach (var dir in new[] { ModelDir, TextureDir, MaterialDir, Root + "/Data", Root + "/Animation", Root + "/Prefabs" })
                CyberArmAssetBuilder.EnsureFolder(dir);
            foreach (var f in Directory.GetFiles(Path.Combine(sourceDir, "fbx"), "*.fbx"))
                File.Copy(f, Path.Combine(ModelDir, Path.GetFileName(f)), true);
            // Arm normal map belongs to the v08b arm materials; ORM is already split into MetallicSmoothness + Occlusion.
            foreach (var f in Directory.GetFiles(Path.Combine(sourceDir, "textures"), "T_Dagger_*.png").Where(f => !f.Contains("_ORM")))
                File.Copy(f, Path.Combine(TextureDir, Path.GetFileName(f)), true);
            File.Copy(Path.Combine(sourceDir, "events.json"), EventsPath, true);
            File.Copy(Path.Combine(sourceDir, "materials_urp.json"), Root + "/Data/materials_urp.json", true);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            ConfigureTextures();
            BuildDaggerMaterial();
            ConfigureModels();
            BuildPrefab(BuildController());
            UpdateKnifeProjectile();
        }

        private static void ConfigureTextures()
        {
            foreach (var path in Directory.GetFiles(TextureDir, "*.png").Select(f => f.Replace('\\', '/')))
            {
                var ti = (TextureImporter)AssetImporter.GetAtPath(path);
                string name = Path.GetFileNameWithoutExtension(path);
                bool normal = name.EndsWith("_Normal");
                bool data = name.EndsWith("_MetallicSmoothness") || name.EndsWith("_Occlusion");
                ti.textureType = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
                ti.sRGBTexture = !(normal || data);
                ti.alphaSource = name.EndsWith("_MetallicSmoothness") ? TextureImporterAlphaSource.FromInput : TextureImporterAlphaSource.None;
                ti.maxTextureSize = 2048;
                ti.mipmapEnabled = true;
                ti.anisoLevel = 4;
                ti.textureCompression = TextureImporterCompression.CompressedHQ;
                ti.SaveAndReimport();
            }
        }

        /// <summary>materials_urp.json M_Dagger_v01: textured URP Lit, emission = Emission texture (already #2F7BFF) × 2.5 (arm glow rest).</summary>
        private static void BuildDaggerMaterial()
        {
            var mat = AssetDatabase.LoadAssetAtPath<Material>(DaggerMaterialPath);
            if (mat == null)
            {
                mat = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = "M_Dagger_v01" };
                AssetDatabase.CreateAsset(mat, DaggerMaterialPath);
            }
            mat.SetColor("_BaseColor", Color.white);
            mat.SetTexture("_BaseMap", Tex("T_Dagger_v01_BaseColor"));
            mat.SetTexture("_MetallicGlossMap", Tex("T_Dagger_v01_MetallicSmoothness"));
            mat.SetFloat("_Metallic", 1f);
            mat.SetFloat("_Smoothness", 1f);
            mat.SetFloat("_SmoothnessTextureChannel", 0f);
            mat.SetTexture("_OcclusionMap", Tex("T_Dagger_v01_Occlusion"));
            mat.SetFloat("_OcclusionStrength", 1f);
            mat.SetTexture("_BumpMap", Tex("T_Dagger_v01_Normal"));
            mat.SetFloat("_BumpScale", 1f);
            mat.SetTexture("_EmissionMap", Tex("T_Dagger_v01_Emission"));
            mat.SetColor("_EmissionColor", (Color.white * 2.5f).gamma);
            mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
            foreach (var k in new[] { "_EMISSION", "_NORMALMAP", "_METALLICSPECGLOSSMAP", "_OCCLUSIONMAP" }) mat.EnableKeyword(k);
            EditorUtility.SetDirty(mat);
            AssetDatabase.SaveAssets();
        }

        private static Texture2D Tex(string name) =>
            AssetDatabase.LoadAssetAtPath<Texture2D>($"{TextureDir}/{name}.png") ?? throw new InvalidOperationException($"Missing {name}.png in {TextureDir}");

        private static void ConfigureModels()
        {
            var arm = (ModelImporter)AssetImporter.GetAtPath(ArmModelPath);
            CyberArmAssetBuilder.ApplyCommon(arm);
            arm.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            arm.importAnimation = false;
            arm.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
            foreach (var m in Directory.GetFiles(ArmMaterialDir, "M_CA8_*.mat").Select(f => f.Replace('\\', '/')))
                arm.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), Path.GetFileNameWithoutExtension(m)), AssetDatabase.LoadAssetAtPath<Material>(m));
            arm.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), "M_Dagger_v01"), AssetDatabase.LoadAssetAtPath<Material>(DaggerMaterialPath));
            arm.SaveAndReimport();
            var avatar = AssetDatabase.LoadAllAssetsAtPath(ArmModelPath).OfType<Avatar>().FirstOrDefault()
                ?? throw new InvalidOperationException("No avatar generated for " + ArmModelPath);

            var take = (ModelImporter)AssetImporter.GetAtPath(TakePath);
            CyberArmAssetBuilder.ApplyCommon(take);
            take.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
            take.sourceAvatar = avatar;
            take.importAnimation = true;
            take.materialImportMode = ModelImporterMaterialImportMode.None;
            var clips = take.defaultClipAnimations;
            if (clips.Length != 1) throw new InvalidOperationException($"{TakePath}: expected 1 take, found {clips.Length}");
            clips[0].name = ThrowTake;
            CyberArmAssetBuilder.SetupClip(clips[0], false);
            take.clipAnimations = clips;
            take.SaveAndReimport();

            var dagger = (ModelImporter)AssetImporter.GetAtPath(DaggerModelPath);
            CyberArmAssetBuilder.ApplyCommon(dagger);
            dagger.animationType = ModelImporterAnimationType.None;
            dagger.importAnimation = false;
            dagger.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
            dagger.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), "M_Dagger_v01"), AssetDatabase.LoadAssetAtPath<Material>(DaggerMaterialPath));
            dagger.SaveAndReimport();
        }

        public static AnimationClip LoadClip() =>
            AssetDatabase.LoadAllAssetsAtPath(TakePath).OfType<AnimationClip>().FirstOrDefault(c => c.name == ThrowTake)
            ?? throw new InvalidOperationException($"Clip {ThrowTake} not found in {TakePath}");

        private static AnimatorController BuildController()
        {
            var controller = AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath)
                ?? AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
            var sm = controller.layers[0].stateMachine;
            foreach (var s in sm.states) sm.RemoveState(s.state);
            var state = sm.AddState(ThrowTake, new Vector3(300f, 60f, 0f));
            state.motion = LoadClip();
            sm.defaultState = state;
            EditorUtility.SetDirty(controller);
            AssetDatabase.SaveAssets();
            return controller;
        }

        private static void BuildPrefab(RuntimeAnimatorController controller)
        {
            var events = LoadEvents();
            float ParentTime(string parent) => events.dagger_parent.First(e => e.parent == parent).time_s;
            int layer = CyberArmAssetBuilder.ViewmodelLayer();
            var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(ArmModelPath));
            try
            {
                go.name = "LArm_v08b_Dagger";
                foreach (var t in go.GetComponentsInChildren<Transform>(true)) t.gameObject.layer = layer;
                if (!go.TryGetComponent<Animator>(out var animator)) animator = go.AddComponent<Animator>();
                animator.runtimeAnimatorController = controller;
                animator.applyRootMotion = false;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                {
                    r.shadowCastingMode = ShadowCastingMode.Off;
                    r.lightProbeUsage = LightProbeUsage.BlendProbes;
                    if (r is SkinnedMeshRenderer smr) smr.updateWhenOffscreen = true;
                }
                var arm = go.AddComponent<DaggerThrowArm>();
                var so = new SerializedObject(arm);
                so.FindProperty("animator").objectReferenceValue = animator;
                so.FindProperty("throwState").stringValue = ThrowTake;
                so.FindProperty("dagger").objectReferenceValue = CyberArmAssetBuilder.Find(go, "Dagger_v01");
                so.FindProperty("handSlot").objectReferenceValue = CyberArmAssetBuilder.Find(go, "Dagger_HandSlot");
                so.FindProperty("sheathSlot").objectReferenceValue = CyberArmAssetBuilder.Find(go, "Dagger_SheathSlot");
                so.FindProperty("grabSeconds").floatValue = ParentTime("Dagger_HandSlot");
                so.FindProperty("releaseSeconds").floatValue = events.release.time_s;
                so.FindProperty("clipSeconds").floatValue = LoadClip().length;
                so.ApplyModifiedPropertiesWithoutUndo();
                PrefabUtility.SaveAsPrefabAsset(go, PrefabPath);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(go);
            }
        }

        /// <summary>
        /// Projectile_Knife visual = the dagger model (origin = grip, same as the hand slot), spin = events.json spin_rev_s, tip axis measured
        /// on the mesh (farthest extent from the grip).
        /// </summary>
        public static void UpdateKnifeProjectile()
        {
            var events = LoadEvents();
            var root = PrefabUtility.LoadPrefabContents(KnifeProjectilePath);
            try
            {
                var knife = root.GetComponent<CyberTutorial.KnifeProjectile>();
                var so = new SerializedObject(knife);
                // Rebuilt from scratch: every child of the projectile root is visual only.
                for (int i = root.transform.childCount - 1; i >= 0; i--) UnityEngine.Object.DestroyImmediate(root.transform.GetChild(i).gameObject);
                var model = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(DaggerModelPath), root.transform);
                model.name = "Dagger_v01";
                model.transform.SetLocalPositionAndRotation(Vector3.zero, Quaternion.identity);
                // The FBX wraps the mesh in a root node (mesh child rotated by the axis conversion); the hand dagger is the mesh node itself
                // at the slot (local identity), so the mesh node is the visual that takes the released hand rotation.
                var visual = model.GetComponentInChildren<MeshFilter>().transform;
                so.FindProperty("visual").objectReferenceValue = visual;
                so.FindProperty("visualTipAxis").vector3Value = TipAxis(visual.gameObject);
                so.FindProperty("spinDegreesPerSecond").floatValue = events.release.spin_rev_s * 360f;
                so.ApplyModifiedPropertiesWithoutUndo();
                PrefabUtility.SaveAsPrefabAsset(root, KnifeProjectilePath);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(root);
            }
        }

        /// <summary>Blade tip direction in the visual root's space: the axis of the mesh vertex farthest from the grip origin.</summary>
        public static Vector3 TipAxis(GameObject visual)
        {
            Vector3 far = Vector3.zero;
            foreach (var mf in visual.GetComponentsInChildren<MeshFilter>())
                foreach (var v in mf.sharedMesh.vertices)
                {
                    var p = visual.transform.InverseTransformPoint(mf.transform.TransformPoint(v));
                    if (p.sqrMagnitude > far.sqrMagnitude) far = p;
                }
            int axis = Mathf.Abs(far.x) > Mathf.Abs(far.y) ? (Mathf.Abs(far.x) > Mathf.Abs(far.z) ? 0 : 2) : (Mathf.Abs(far.y) > Mathf.Abs(far.z) ? 1 : 2);
            var result = Vector3.zero;
            result[axis] = Mathf.Sign(far[axis]);
            return result;
        }
    }
}
