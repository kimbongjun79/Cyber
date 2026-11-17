using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace CyberFactory.EditorTools
{
    /// <summary>
    /// External art for the factory map and the bake steps that make it cheap at runtime:
    /// VARCO 3D props (processed in Blender to LOD0-2, see ArtSource/Factory/tools/process_props.py), scanned-look tiling
    /// textures, lightmaps + light probes, occlusion culling.
    /// </summary>
    public static partial class FactoryMapBuilder
    {
        private const string PropDir = Root + "/Props";
        private const string PropPrefabDir = PropDir + "/Prefabs";

        /// <summary>Yaw (degrees) that turns each imported model so its front faces local −z / its long side lies as the builder expects.</summary>
        private static readonly Dictionary<string, float> PropYaw = new()
        {
            { "container", 0f }, { "pod", 0f }, { "robotarm", 0f }, { "tank", 0f },
            { "console", 270f }, { "server", 270f }, { "crucible", 0f }, { "drone", 0f },
            { "turret", 0f }, { "gundrone", 0f }, { "cannon", 0f }, { "ammocrate", 0f },
            { AndroidUnit, 0f },
        };

        /// <summary>Unpowered android product: the security robot enemy in rest pose, de-rigged and decimated (ArtSource/Factory/tools/process_android_unit.py).</summary>
        private const string AndroidUnit = "android_unit";
        private const string RobotBodyMaterialPath = "Assets/Tutorial/Enemies/SecurityRobot/Materials/M_SecurityRobot_Body.mat";
        private const string EnemyAndroidPrefabPath = "Assets/Tutorial/Prefabs/Enemy_BasicShooter.prefab";

        private static readonly Dictionary<string, GameObject> propPrefabs = new();
        private static readonly Dictionary<string, Material> propMats = new();

        // ---------------------------------------------------------------- textures

        /// <summary>Applies importer settings to an external PBR set (<c>_Albedo</c>, <c>_Normal</c>, <c>_Mask</c>: R metallic, G occlusion, A smoothness) and loads it.</summary>
        private static FactoryTextureGen.Set ExternalSet(string basePath, int albedoSize, int detailSize)
        {
            Texture2D Import(string suffix, bool normal, bool srgb, int size)
            {
                string path = basePath + suffix;
                var importer = AssetImporter.GetAtPath(path) as TextureImporter;
                if (importer == null) throw new System.InvalidOperationException("Missing texture " + path);
                importer.textureType = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
                importer.sRGBTexture = srgb;
                importer.wrapMode = TextureWrapMode.Repeat;
                importer.anisoLevel = 8;
                importer.mipmapEnabled = true;
                importer.streamingMipmaps = false; // small texture set: load everything up front, no pop-in or upload hitches
                importer.maxTextureSize = size;
                importer.textureCompression = TextureImporterCompression.Compressed;
                importer.alphaSource = TextureImporterAlphaSource.FromInput;
                importer.alphaIsTransparency = false;
                if (EditorUtility.IsDirty(importer)) importer.SaveAndReimport();
                return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            }
            return new FactoryTextureGen.Set
            {
                albedo = Import("_Albedo.png", false, true, albedoSize),
                normal = Import("_Normal.png", true, false, detailSize),
                mask = Import("_Mask.png", false, false, detailSize),
            };
        }

        // ---------------------------------------------------------------- VARCO props

        /// <summary>Imports the prop FBXs, builds one instanced material per prop (plus tint variants) and one LOD prefab per prop.</summary>
        private static void BuildPropAssets()
        {
            propPrefabs.Clear();
            propMats.Clear();
            EnsureFolder(PropPrefabDir);
            foreach (string name in PropYaw.Keys)
            {
                string modelPath = $"{PropDir}/Models/{name}.fbx";
                var importer = AssetImporter.GetAtPath(modelPath) as ModelImporter;
                if (importer == null) throw new System.InvalidOperationException("Missing prop model " + modelPath + " (run the Blender scripts in ArtSource/Factory/tools).");
                importer.materialImportMode = ModelImporterMaterialImportMode.None;
                importer.importNormals = ModelImporterNormals.Calculate;
                importer.normalSmoothingAngle = 50f;
                importer.importTangents = ModelImporterTangents.CalculateMikk;
                importer.importAnimation = false;
                importer.animationType = ModelImporterAnimationType.None;
                importer.importCameras = false;
                importer.importLights = false;
                importer.isReadable = false;
                importer.meshCompression = ModelImporterMeshCompression.Medium;
                importer.generateSecondaryUV = false; // props are lit by light probes, not lightmaps
                if (EditorUtility.IsDirty(importer)) importer.SaveAndReimport();

                Material body, visor = null;
                if (name == AndroidUnit)
                {
                    // Same textures as the enemy robot (own copy with instancing; the enemy's material is left untouched). Visor: unlit glass, powered off.
                    string copyPath = $"{MaterialDir}/Prop_{AndroidUnit}.mat";
                    if (AssetDatabase.LoadAssetAtPath<Material>(copyPath) == null && !AssetDatabase.CopyAsset(RobotBodyMaterialPath, copyPath))
                        throw new System.InvalidOperationException("Missing enemy robot material " + RobotBodyMaterialPath);
                    body = AssetDatabase.LoadAssetAtPath<Material>(copyPath);
                    body.enableInstancing = true;
                    EditorUtility.SetDirty(body);
                    visor = Plain($"Prop_{AndroidUnit}_Visor", new Color(0.02f, 0.02f, 0.025f), 0f, 0.85f, 0f);
                    visor.enableInstancing = true;
                }
                else
                {
                    body = PropMaterial("Prop_" + name, ExternalSet($"{PropDir}/Textures/{name}", 2048, 1024), Color.white);
                }
                propMats[name] = body;

                var model = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
                var instance = (GameObject)PrefabUtility.InstantiatePrefab(model);
                var lods = new List<LOD>();
                float[] heights = { 0.3f, 0.1f, 0.015f }; // screen-height thresholds; below the last one the prop is culled
                for (int i = 0; i < heights.Length; i++)
                {
                    var t = instance.transform.Find($"{name}_LOD{i}");
                    if (t == null) throw new System.InvalidOperationException($"{modelPath}: missing {name}_LOD{i}");
                    var r = t.GetComponent<MeshRenderer>();
                    var mesh = t.GetComponent<MeshFilter>().sharedMesh;
                    var mats = new Material[mesh.subMeshCount];
                    int largest = 0;
                    for (int s = 1; s < mats.Length; s++)
                        if (mesh.GetIndexCount(s) > mesh.GetIndexCount(largest)) largest = s;
                    for (int s = 0; s < mats.Length; s++) mats[s] = s == largest || visor == null ? body : visor;
                    r.sharedMaterials = mats;
                    r.receiveGI = ReceiveGI.LightProbes;
                    r.shadowCastingMode = i == 2 ? ShadowCastingMode.Off : ShadowCastingMode.On;
                    lods.Add(new LOD(heights[i], new Renderer[] { r }));
                }
                var group = instance.GetComponent<LODGroup>();
                if (group == null) group = instance.AddComponent<LODGroup>();
                group.fadeMode = LODFadeMode.None;
                group.SetLODs(lods.ToArray());
                group.RecalculateBounds();
                propPrefabs[name] = PrefabUtility.SaveAsPrefabAsset(instance, $"{PropPrefabDir}/{name}.prefab");
                Object.DestroyImmediate(instance);
            }
        }

        private static Material PropMaterial(string name, FactoryTextureGen.Set set, Color tint)
        {
            var mat = Pbr(name, set, tint, 1f, 0f);
            mat.SetTexture("_OcclusionMap", set.mask);
            mat.SetFloat("_OcclusionStrength", 1f);
            mat.enableInstancing = true;
            EditorUtility.SetDirty(mat);
            return mat;
        }

        /// <summary>Same textures as prop <paramref name="prop"/>, multiplied by <paramref name="tint"/> (painted variants).</summary>
        private static Material PropTint(string prop, string suffix, Color tint)
        {
            var src = propMats[prop];
            var set = new FactoryTextureGen.Set
            {
                albedo = (Texture2D)src.GetTexture("_BaseMap"),
                normal = (Texture2D)src.GetTexture("_BumpMap"),
                mask = (Texture2D)src.GetTexture("_MetallicGlossMap"),
            };
            return PropMaterial($"Prop_{prop}_{suffix}", set, tint);
        }

        /// <summary>
        /// Places prop model <paramref name="prop"/> under <paramref name="root"/> with its bottom centre at <paramref name="basePos"/>,
        /// stretched to <paramref name="size"/> (root-local x, y, z). A zero component keeps the model's proportion on that axis
        /// (relative to the largest given ratio).
        /// </summary>
        private static GameObject PropModel(GameObject root, string prop, Vector3 basePos, Vector3 size, float yaw = 0f, Material material = null)
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(propPrefabs[prop]);
            go.name = "Model";
            go.transform.SetParent(root.transform, false);
            float modelYaw = PropYaw[prop];
            Vector3 native = go.transform.Find(prop + "_LOD0").GetComponent<MeshFilter>().sharedMesh.bounds.size;
            bool swap = Mathf.Abs(Mathf.DeltaAngle(modelYaw, 90f)) < 1f || Mathf.Abs(Mathf.DeltaAngle(modelYaw, 270f)) < 1f;
            // Target size expressed in the model's own axes.
            Vector3 target = swap ? new Vector3(size.z, size.y, size.x) : size;
            var ratio = new Vector3(target.x / native.x, target.y / native.y, target.z / native.z);
            float uniform = Mathf.Max(ratio.x, Mathf.Max(ratio.y, ratio.z));
            if (target.x <= 0f) ratio.x = uniform;
            if (target.y <= 0f) ratio.y = uniform;
            if (target.z <= 0f) ratio.z = uniform;
            go.transform.localPosition = basePos;
            go.transform.localRotation = Quaternion.Euler(0f, yaw + modelYaw, 0f);
            go.transform.localScale = ratio;
            if (material != null)
                foreach (var r in go.GetComponentsInChildren<MeshRenderer>()) r.sharedMaterial = material;
            return go;
        }

        // ---------------------------------------------------------------- static flags, lightmap UVs, probes

        /// <summary>
        /// Structure → static-batched, lightmapped occluders. Small detail and props → light-probe lit, no static batching
        /// (props keep GPU instancing + LODs). Everything contributes to the bake.
        /// </summary>
        private static void ApplyStaticSetup(Transform env)
        {
            var unwrapped = new HashSet<Mesh>();
            foreach (var t in env.GetComponentsInChildren<Transform>())
            {
                var flags = StaticEditorFlags.OccludeeStatic | StaticEditorFlags.ReflectionProbeStatic;
                var renderer = t.GetComponent<MeshRenderer>();
                var filter = t.GetComponent<MeshFilter>();
                if (renderer != null && filter != null && filter.sharedMesh != null)
                {
                    bool prop = t.GetComponentInParent<LODGroup>() != null;
                    bool surface = renderer.sharedMaterials.All(m => m != null && m.shader.name == "Universal Render Pipeline/Lit" && m.renderQueue < (int)RenderQueue.Transparent && m.GetFloat("_Surface") < 0.5f);
                    Vector3 s = renderer.bounds.size;
                    bool large = Mathf.Max(s.x, Mathf.Max(s.y, s.z)) >= 2.5f && s.x * s.y + s.y * s.z + s.x * s.z >= 3f;
                    if (!prop) flags |= StaticEditorFlags.BatchingStatic;
                    if (surface) flags |= StaticEditorFlags.ContributeGI;
                    if (surface && !prop && large && t.GetComponent<Collider>() != null) flags |= StaticEditorFlags.OccluderStatic;
                    if (surface && !prop && large)
                    {
                        renderer.receiveGI = ReceiveGI.Lightmaps;
                        if (unwrapped.Add(filter.sharedMesh))
                        {
                            Unwrapping.GenerateSecondaryUVSet(filter.sharedMesh);
                            EditorUtility.SetDirty(filter.sharedMesh);
                        }
                    }
                    else
                    {
                        renderer.receiveGI = ReceiveGI.LightProbes;
                    }
                    // Thin trim never needs to be in a shadow map.
                    if (!prop && Mathf.Max(s.x, Mathf.Max(s.y, s.z)) < 0.6f) renderer.shadowCastingMode = ShadowCastingMode.Off;
                }
                GameObjectUtility.SetStaticEditorFlags(t.gameObject, flags);
            }
        }

        /// <summary>Light probes on a 4 m grid at three heights in every room and corridor, skipping points inside geometry.</summary>
        private static void BuildLightProbes()
        {
            Physics.SyncTransforms();
            var points = new List<Vector3>();
            void Fill(Bounds b)
            {
                for (float x = b.min.x + 1f; x <= b.max.x - 1f + 0.01f; x += 4f)
                for (float z = b.min.z + 1f; z <= b.max.z - 1f + 0.01f; z += 4f)
                foreach (float y in new[] { b.min.y + 0.6f, b.min.y + 3f, Mathf.Min(b.min.y + 7f, b.max.y - 1f) })
                {
                    var p = new Vector3(x, y, z);
                    if (!Physics.CheckSphere(p, 0.25f, ~0, QueryTriggerInteraction.Ignore)) points.Add(p);
                }
            }
            Fill(B(-10f, 10f, 0f, 8f, 0f, 32f));
            Fill(B(-18f, 18f, 0f, 12f, 32f, 76f));
            Fill(B(18f, 54f, 0f, 14f, 52f, 84f));
            Fill(B(34f, 46f, -5f, 0f, 58f, 78f)); // inside the pit
            Fill(B(26f, 56f, 0f, 12f, 84f, 122f));
            Fill(B(-12f, 26f, 0f, 10f, 96f, 126f));
            var group = new GameObject("Light Probes").AddComponent<LightProbeGroup>();
            group.probePositions = points.Distinct().ToArray();
        }

        // ---------------------------------------------------------------- bakes

        /// <summary>
        /// Bakes lightmaps (GPU progressive, baked-indirect mixed lighting), light probes, reflection probes and occlusion culling
        /// for the open factory scene, then saves it. Runs asynchronously; watch the Unity progress bar.
        /// </summary>
        [MenuItem("Tools/Factory/Bake Lighting and Occlusion")]
        public static void BakeLighting()
        {
            var scene = EditorSceneManager.GetActiveScene();
            if (scene.path != ScenePath) throw new System.InvalidOperationException("Open " + ScenePath + " first.");
            if (Lightmapping.isRunning) throw new System.InvalidOperationException("A bake is already running.");

            var settings = new LightingSettings
            {
                name = "FactoryLighting",
                bakedGI = true,
                realtimeGI = false,
                mixedBakeMode = MixedLightingMode.IndirectOnly,
                lightmapper = LightingSettings.Lightmapper.ProgressiveGPU,
                directSampleCount = 32,
                indirectSampleCount = 256,
                environmentSampleCount = 32,
                maxBounces = 3,
                lightmapResolution = 8f,
                lightmapPadding = 2,
                lightmapMaxSize = 2048,
                lightmapCompression = LightmapCompression.HighQuality,
                directionalityMode = LightmapsMode.CombinedDirectional,
                ao = true,
                aoMaxDistance = 1.5f,
                aoExponentIndirect = 1.2f,
                filteringMode = LightingSettings.FilterMode.Auto,
                denoiserTypeDirect = LightingSettings.DenoiserType.OpenImage,
                denoiserTypeIndirect = LightingSettings.DenoiserType.OpenImage,
                denoiserTypeAO = LightingSettings.DenoiserType.OpenImage,
                albedoBoost = 2.5f, // the map is dark painted metal; extra bounce keeps unlit corners readable
                indirectScale = 1.8f,
            };
            string settingsPath = $"{GeneratedDir}/FactoryLighting.lighting";
            AssetDatabase.DeleteAsset(settingsPath);
            AssetDatabase.CreateAsset(settings, settingsPath);
            Lightmapping.lightingSettings = settings;

            Lightmapping.bakeCompleted -= OnBakeCompleted;
            Lightmapping.bakeCompleted += OnBakeCompleted;
            Lightmapping.BakeAsync();
        }

        private static void OnBakeCompleted()
        {
            Lightmapping.bakeCompleted -= OnBakeCompleted;
            var scene = EditorSceneManager.GetActiveScene();
            if (scene.path != ScenePath) return;
            // After the light bake: the bake's scene save would otherwise drop freshly computed occlusion data.
            StaticOcclusionCulling.smallestOccluder = 3f;
            StaticOcclusionCulling.smallestHole = 0.5f;
            StaticOcclusionCulling.backfaceThreshold = 100f;
            StaticOcclusionCulling.Compute();
            // Re-bake the reflection probes now that the lightmaps exist: the probes baked inside the light bake can come out
            // black (captured before the baked lighting is applied), which turns every metal surface black.
            foreach (var probe in Object.FindObjectsByType<ReflectionProbe>(FindObjectsSortMode.None))
                Lightmapping.BakeReflectionProbe(probe, $"{GeneratedDir}/{probe.name}.exr");
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            AssetDatabase.SaveAssets();
        }
    }
}
