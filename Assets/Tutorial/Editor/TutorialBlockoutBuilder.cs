using CyberTutorial;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace CyberTutorial.EditorTools
{
    /// <summary>
    /// Builds the grey-box tutorial map from docs/Tutorial_Map_Flow.md (S → M → P → CP1 → I → CP2 → G/H → F → E)
    /// into Assets/Scenes/Tutorial_Blockout.unity, plus the reusable prefabs and materials under Assets/Tutorial.
    /// Re-running overwrites only these generated assets. Coordinates are metres; corridor x ∈ [-6, 6], progress along +z.
    /// </summary>
    public static class TutorialBlockoutBuilder
    {
        private const string Root = "Assets/Tutorial";
        private const string MaterialDir = Root + "/Materials";
        private const string PrefabDir = Root + "/Prefabs";
        public const string ScenePath = "Assets/Scenes/Tutorial_Blockout.unity";

        // Materials
        private static Material floorMat, wallMat, coverMat, highCoverMat, rampMat;
        private static Material targetMat, targetHitMat;
        private static Material cpOffMat, cpOnMat, exitMat, gunMat;

        [MenuItem("Tools/Tutorial/Build Blockout Scene")]
        public static void BuildAll()
        {
            EnsureFolder(Root);
            EnsureFolder(MaterialDir);
            EnsureFolder(PrefabDir);
            BuildMaterials();
            // The enemy prefab (robot, Animator required) is owned by the enemy production work; the builder only places it.
            if (AssetDatabase.LoadAssetAtPath<GameObject>($"{PrefabDir}/Enemy_BasicShooter.prefab") == null)
                throw new System.InvalidOperationException($"Missing {PrefabDir}/Enemy_BasicShooter.prefab — create it with the enemy integration first.");
            BuildTargetPrefab();
            BuildKnifePrefab();
            AssetDatabase.SaveAssets();
            BuildScene();
            AddSceneToBuildSettings();
            AssetDatabase.SaveAssets();
        }

        // ---------------------------------------------------------------- materials

        private static void BuildMaterials()
        {
            floorMat = Lit("Tut_Floor", new Color(0.52f, 0.53f, 0.55f));
            wallMat = Lit("Tut_Wall", new Color(0.40f, 0.42f, 0.45f));
            coverMat = Lit("Tut_CoverLow", new Color(0.30f, 0.33f, 0.37f));
            highCoverMat = Lit("Tut_CoverHigh", new Color(0.22f, 0.24f, 0.28f));
            tierMats = new[]
            {
                floorMat,
                Lit("Tut_Tier2", new Color(0.47f, 0.50f, 0.55f)),
                Lit("Tut_Tier3", new Color(0.42f, 0.46f, 0.53f)),
                Lit("Tut_Tier4", new Color(0.37f, 0.42f, 0.51f)),
                Lit("Tut_Core", new Color(0.32f, 0.38f, 0.50f)),
            };
            rampMat = Lit("Tut_Ramp", new Color(0.55f, 0.52f, 0.45f));
            targetMat = Lit("Tut_Target", new Color(0.85f, 0.85f, 0.80f));
            targetHitMat = Lit("Tut_TargetHit", new Color(1f, 0.55f, 0.1f), new Color(1.2f, 0.6f, 0.1f));
            cpOffMat = Lit("Tut_CheckpointOff", new Color(0.10f, 0.30f, 0.12f));
            cpOnMat = Lit("Tut_CheckpointOn", new Color(0.2f, 1f, 0.3f), new Color(0.3f, 1.6f, 0.4f));
            exitMat = Lit("Tut_Exit", new Color(0.2f, 0.9f, 1f), new Color(0.2f, 1.4f, 1.8f));
            gunMat = Lit("Tut_Gun", new Color(0.12f, 0.12f, 0.13f));
        }

        private static Material Lit(string name, Color color, Color? emission = null) =>
            SaveMaterial(name, "Universal Render Pipeline/Lit", color, emission);

        private static Material Unlit(string name, Color color) =>
            SaveMaterial(name, "Universal Render Pipeline/Unlit", color, null);

        private static Material SaveMaterial(string name, string shader, Color color, Color? emission)
        {
            string path = $"{MaterialDir}/{name}.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat == null)
            {
                mat = new Material(Shader.Find(shader));
                AssetDatabase.CreateAsset(mat, path);
            }
            mat.shader = Shader.Find(shader);
            mat.SetColor("_BaseColor", color);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 0.2f);
            if (emission.HasValue)
            {
                mat.EnableKeyword("_EMISSION");
                mat.SetColor("_EmissionColor", emission.Value);
                mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
            }
            else
            {
                mat.DisableKeyword("_EMISSION");
            }
            EditorUtility.SetDirty(mat);
            return mat;
        }

        // ---------------------------------------------------------------- prefabs

        private static PracticeTarget BuildTargetPrefab()
        {
            var root = new GameObject("PracticeTarget");
            Visual(root.transform, PrimitiveType.Cube, "Stand", new Vector3(0f, 0.5f, 0f), new Vector3(0.1f, 1f, 0.1f), gunMat);
            var pivot = new GameObject("Pivot").transform;
            pivot.SetParent(root.transform, false);
            pivot.localPosition = new Vector3(0f, 1f, 0f);
            var face = GameObject.CreatePrimitive(PrimitiveType.Cube);
            face.name = "Face";
            face.transform.SetParent(pivot, false);
            face.transform.localPosition = new Vector3(0f, 0.4f, 0f);
            face.transform.localScale = new Vector3(0.8f, 0.8f, 0.08f);
            var faceRenderer = face.GetComponent<Renderer>();
            faceRenderer.sharedMaterial = targetMat;

            var target = root.AddComponent<PracticeTarget>();
            var so = new SerializedObject(target);
            so.FindProperty("face").objectReferenceValue = faceRenderer;
            so.FindProperty("idleMaterial").objectReferenceValue = targetMat;
            so.FindProperty("hitMaterial").objectReferenceValue = targetHitMat;
            so.FindProperty("pivot").objectReferenceValue = pivot;
            so.ApplyModifiedPropertiesWithoutUndo();
            return SavePrefab(root, "PracticeTarget").GetComponent<PracticeTarget>();
        }

        private static KnifeProjectile BuildKnifePrefab()
        {
            var root = new GameObject("Projectile_Knife");
            root.AddComponent<KnifeProjectile>();
            var knife = SavePrefab(root, "Projectile_Knife").GetComponent<KnifeProjectile>();
            // Visual = the dagger model (Assets/DaggerThrow), set up by its importer (grip origin, tip axis, spin from events.json).
            DaggerThrow.EditorTools.DaggerThrowAssetBuilder.UpdateKnifeProjectile();
            return knife;
        }

        private static T LoadPrefab<T>(string name) where T : Component =>
            AssetDatabase.LoadAssetAtPath<GameObject>($"{PrefabDir}/{name}.prefab").GetComponent<T>();

        private static GameObject SavePrefab(GameObject instance, string name)
        {
            var prefab = PrefabUtility.SaveAsPrefabAsset(instance, $"{PrefabDir}/{name}.prefab");
            Object.DestroyImmediate(instance);
            return prefab;
        }

        // ---------------------------------------------------------------- scene

        // Circular tiered arena: tier k is an annulus [TierIn, TierOut] whose top is TierTop. Inner tiers are higher;
        // index 4 is the central core (exit). Angles θ are degrees clockwise from +z (the practice corridor and gate are at θ = 0).
        private static readonly float[] TierTop = { 0f, 4.5f, 9f, 13.5f, 18f };
        private static readonly float[] TierIn = { 30f, 21f, 13f, 6f, 0f };
        private static readonly float[] TierOut = { 42f, 30f, 21f, 13f, 6f };
        private static readonly int[] TierSegments = { 64, 56, 44, 32, 20 };
        // Tangential ramps from tier k to k+1 (k = 0..2): centre angle and length. Tier 3 → core uses a radial ramp at θ = 0.
        private static readonly float[] RampAngle = { 180f, 0f, 180f };
        private static readonly float[] RampLength = { 14f, 14f, 12f };
        private const float RampWidth = 3.5f;
        // Bunker angle past each ramp top for tiers 2–4.
        private static readonly float[] BunkerOffset = { 12f, 14f, 22f };
        private const float OuterWallRadius = 42f;
        private const float GateHalfAngle = 9f;
        private const float PerchDetectRange = 60f;

        private static Material[] tierMats;

        private static void BuildScene()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            // NewScene(Single) unloads unused assets, so reload materials and prefabs by path afterwards.
            BuildMaterials();
            var enemyPrefab = LoadPrefab<EnemyShooter>("Enemy_BasicShooter");
            var targetPrefab = LoadPrefab<PracticeTarget>("PracticeTarget");
            RenderSettings.ambientMode = AmbientMode.Skybox;

            var sun = new GameObject("Directional Light").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.intensity = 1.3f;
            sun.shadows = LightShadows.Soft;
            sun.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
            RenderSettings.sun = sun;

            var env = new GameObject("Environment").transform;
            BuildCorridor(env);
            BuildTiers(env);
            BuildCover(env);
            foreach (var t in env.GetComponentsInChildren<Transform>())
                GameObjectUtility.SetStaticEditorFlags(t.gameObject, StaticEditorFlags.BatchingStatic | StaticEditorFlags.OccluderStatic | StaticEditorFlags.OccludeeStatic);

            var rig = GameplayRigBuilder.BuildPlayer(new Vector3(0f, 0.05f, 100f), 180f);
            var hud = GameplayRigBuilder.BuildHud(rig);

            // Checkpoints: start, corridor gate (ring entry), then one per tier, each spawning inside a roofed bunker.
            var zones = new GameObject("Zones").transform;
            var checkpoints = new System.Collections.Generic.List<Checkpoint>
            {
                BuildCheckpoint(zones, "CP0_Start", 0, "출발", new Vector3(0f, 0.05f, 100f), 180f, -1000f, 0f, 1000f, new Vector3(-5.2f, 0f, 102f)),
                BuildCheckpoint(zones, "CP1_Gate", 1, "1층 외곽", new Vector3(0f, 0.05f, 47f), 180f, 0f, OuterWallRadius, 48f, new Vector3(-5.2f, 0f, 46f)),
            };
            var bunkers = Group(env, "SpawnBunkers");
            for (int k = 1; k <= 3; k++)
            {
                // Bunker on tier k just past the top of the ramp from tier k-1.
                float topAngle = RampTopAngle(k - 1);
                // Offset past the ramp landing so the bunker never blocks stepping off it (smaller tiers need a larger angle).
                float angle = topAngle + BunkerOffset[k - 1];
                float radius = TierOut[k] - 2.5f;
                BuildBunker(bunkers, $"Bunker_Tier{k + 1}", angle, radius, TierTop[k]);
                checkpoints.Add(BuildCheckpoint(zones, $"CP{k + 1}_Tier{k + 1}", k + 1, $"{k + 1}층",
                    Polar(angle, radius, TierTop[k] + 0.05f), angle + 180f, TierTop[k], 0f, TierOut[k], Polar(angle + 4f, radius + 1f, TierTop[k])));
            }

            Zone(zones, "Hint_DoubleJump", TutorialZoneKind.Hint, Bounds(-6f, 6f, 0f, 6f, 90f, 104f),
                "3.8 m 벽 — Space를 두 번 눌러 더블 점프로 넘으세요. 공중에서 모서리에 닿으면 자동으로 올라섭니다.");
            Zone(zones, "Hint_Dash", TutorialZoneKind.Hint, Bounds(-6f, 6f, -2.5f, 6f, 72f, 86f),
                "10 m 구덩이 — Ctrl 대시(공중 1회), 더블 점프, 또는 양옆 벽달리기로 건너세요. 모든 벽을 달릴 수 있습니다. 떨어지면 왼쪽 경사로.");
            Zone(zones, "Hint_Weapons", TutorialZoneKind.Hint, Bounds(-6f, 6f, 0f, 4f, 48f, 72f),
                "무기 연습 — 좌클릭 카타나 3단 베기 · 우클릭 누르고 있기 가드 · 가드 중 좌클릭 내려찍기 · Q 왼손 단검 투척. G로 걷기 전환.");
            Zone(zones, "Hint_Arena", TutorialZoneKind.Hint, Bounds(-8f, 8f, 0f, 4f, 30f, 47f),
                "원형 전장 — 외곽부터 돌며 적을 처치하고 경사로·벽달리기·더블 점프로 안쪽 높은 층으로. 위층일수록 엄폐물은 적고 적은 많습니다. 아래층 감시탑은 위층의 당신도 노립니다.");
            Zone(zones, "KillFall", TutorialZoneKind.KillFall, Bounds(-80f, 80f, -40f, -25f, -80f, 130f), null);
            Zone(zones, "Exit", TutorialZoneKind.Exit, Bounds(-4f, 4f, TierTop[4], TierTop[4] + 3f, -4f, 4f), null);

            var practice = new GameObject("PracticeTargets").transform;
            Place(targetPrefab, practice, "Target_Katana", new Vector3(-3f, 0f, 68f), 0f);
            Place(targetPrefab, practice, "Target_Knife", new Vector3(-4f, 0f, 58f), 0f);

            BuildEnemies(enemyPrefab);

            GameplayRigBuilder.BuildFlow(rig, hud, checkpoints);

            EditorSceneManager.SaveScene(scene, ScenePath);
        }

        /// <summary>Movement and weapon practice corridor outside the ring, along +z from the gate (z 42) to the start (z 104).</summary>
        private static void BuildCorridor(Transform env)
        {
            var corridor = Group(env, "PracticeCorridor");
            Box(corridor, "Floor_Gate_Practice", Bounds(-6f, 6f, -0.5f, 0f, 40f, 72f), floorMat);
            Box(corridor, "Floor_Pit", Bounds(-6f, 6f, -2.5f, -2f, 72f, 82f), floorMat);
            Box(corridor, "Floor_Start", Bounds(-6f, 6f, -0.5f, 0f, 82f, 104f), floorMat);
            Box(corridor, "Pit_NearFace", Bounds(-6f, 6f, -2.5f, -0.5f, 71.6f, 72f), wallMat);
            Box(corridor, "Pit_FarFace", Bounds(-6f, 6f, -2.5f, -0.5f, 82f, 82.4f), wallMat);
            Box(corridor, "Wall_Left", Bounds(-6.5f, -6f, -2.5f, 7f, 42f, 104f), wallMat);
            Box(corridor, "Wall_Right", Bounds(6f, 6.5f, -2.5f, 7f, 42f, 104f), wallMat);
            Box(corridor, "Wall_Back", Bounds(-6.5f, 6.5f, 0f, 7f, 104f, 104.5f), wallMat);
            Box(corridor, "DoubleJump_Wall_3.8m", Bounds(-6f, 6f, 0f, 3.8f, 86f, 90f), rampMat);
            Ramp(corridor, "Pit_ReturnRamp", new Vector3(-4.8f, -1f, 78.25f), new Vector3(2f, 0.3f, 7.76f), Quaternion.Euler(-14.9f, 0f, 0f));
            // 4 m: blocks the ring's ground shooters and the high perch lines into the gate spawn (still double-jumpable).
            Box(corridor, "Gate_SpawnShield", Bounds(-4f, 4f, 0f, 4f, 43.5f, 44f), highCoverMat);
        }

        private static void BuildTiers(Transform env)
        {
            var tiers = Group(env, "Tiers");
            Ring(Group(tiers, "Tier1_Outer"), "T1", TierIn[0], TierOut[0], -0.5f, TierTop[0], TierSegments[0], tierMats[0], 0f);
            for (int k = 1; k <= 4; k++)
                Ring(Group(tiers, $"Tier{k + 1}" + (k == 4 ? "_Core" : string.Empty)), $"T{k + 1}", TierIn[k], TierOut[k], -0.5f, TierTop[k], TierSegments[k], tierMats[k], 0f);
            Ring(Group(env, "OuterWall"), "OuterWall", OuterWallRadius, OuterWallRadius + 0.6f, 0f, 7f, 72, wallMat, GateHalfAngle);

            var ramps = Group(env, "Ramps");
            for (int k = 0; k < 3; k++)
            {
                float rise = TierTop[k + 1] - TierTop[k];
                float radius = TierIn[k] + RampWidth * 0.5f;
                float pitch = Mathf.Atan2(rise, RampLength[k]) * Mathf.Rad2Deg;
                float length = Mathf.Sqrt(rise * rise + RampLength[k] * RampLength[k]);
                Ramp(ramps, $"Ramp_T{k + 1}_to_T{k + 2}", Polar(RampAngle[k], radius, TierTop[k] + rise * 0.5f),
                    new Vector3(RampWidth, 0.3f, length), Quaternion.Euler(-pitch, RampAngle[k] + 90f, 0f));
                // Landing: a solid block that starts where the ramp ends (never overhangs the ramp, or the player's head hits it),
                // wide enough to cover the straight ramp's outward bulge and to overlap the upper tier's edge.
                float landingRadius = TierIn[k] + 2.5f;
                float landingAngle = RampTopAngle(k) + Mathf.Rad2Deg * 3f / landingRadius;
                PolarBox(ramps, $"Ramp_T{k + 1}_Landing", landingAngle, landingRadius, TierTop[k], new Vector3(6f, TierTop[k + 1] - TierTop[k], 6f), floorMat);
            }
            float coreRise = TierTop[4] - TierTop[3];
            float coreRun = TierOut[3] - TierIn[3] - 0.5f;
            Ramp(ramps, "Ramp_T4_to_Core", Polar(0f, TierIn[3] + coreRun * 0.5f, TierTop[3] + coreRise * 0.5f),
                new Vector3(3f, 0.3f, Mathf.Sqrt(coreRise * coreRise + coreRun * coreRun)),
                Quaternion.Euler(-Mathf.Atan2(coreRise, coreRun) * Mathf.Rad2Deg, 180f, 0f));

            var towers = Group(env, "PerchTowers");
            PolarBox(towers, "Perch_T1_E", 90f, 39f, 0f, new Vector3(3f, 9f, 3f), highCoverMat);
            PolarBox(towers, "Perch_T1_W", 270f, 39f, 0f, new Vector3(3f, 9f, 3f), highCoverMat);
            PolarBox(towers, "Perch_T2_NW", 300f, 27.5f, TierTop[1], new Vector3(2.5f, 9f, 2.5f), highCoverMat);

            var beacon = Visual(env, PrimitiveType.Cylinder, "ExitBeacon", new Vector3(0f, TierTop[4] + 7f, 0f), new Vector3(0.8f, 7f, 0.8f), exitMat);
            beacon.GetComponent<Renderer>().shadowCastingMode = ShadowCastingMode.Off;
        }

        /// <summary>Cover thins out with height: tier 1 has 12 low + 6 high, tier 4 only 2 low.</summary>
        private static void BuildCover(Transform env)
        {
            var cover = Group(env, "Cover");
            var low = new Vector3(2.5f, 1f, 0.5f);
            var high = new Vector3(1.2f, 2.5f, 1.2f);
            void Low(int tier, float a, float r) => PolarBox(cover, $"T{tier + 1}_Low_{a:0}", a, r, TierTop[tier], low, coverMat);
            void High(int tier, float a, float r) => PolarBox(cover, $"T{tier + 1}_High_{a:0}", a, r, TierTop[tier], high, highCoverMat);

            foreach (var (a, r) in new[] { (25f, 36f), (40f, 33f), (60f, 38f), (80f, 34f), (100f, 37f), (135f, 33f), (160f, 38f), (215f, 34f), (230f, 38f), (260f, 33f), (285f, 37f), (335f, 35f) }) Low(0, a, r);
            foreach (var (a, r) in new[] { (50f, 36f), (120f, 35f), (170f, 35f), (195f, 37f), (240f, 36f), (305f, 35f) }) High(0, a, r);
            foreach (var (a, r) in new[] { (215f, 24f), (235f, 24f), (265f, 27f), (330f, 24f), (30f, 27f), (75f, 24f), (140f, 26f) }) Low(1, a, r);
            // The straight ramps bulge ~1 m outward at their ends; keep cover clear of them.
            foreach (var (a, r) in new[] { (250f, 25.5f), (15f, 27.8f), (110f, 25.5f) }) High(1, a, r);
            foreach (var (a, r) in new[] { (45f, 17f), (100f, 18f), (150f, 18f), (235f, 18f), (280f, 16f) }) Low(2, a, r);
            High(2, 130f, 17f);
            foreach (var (a, r) in new[] { (250f, 10f), (110f, 10f) }) Low(3, a, r);
        }

        /// <summary>
        /// Enemy count grows with height: tier 1 → 4 (2 on perches), tier 2 → 5 (1 perch), tier 3 → 6, tier 4 → 7.
        /// Perch shooters stand above their tier and overlook the upper tiers. No shooter has a line into a bunker's open side.
        /// </summary>
        private static void BuildEnemies(EnemyShooter prefab)
        {
            var root = new GameObject("Enemies").transform;
            var tierGroups = new Transform[4];
            for (int k = 0; k < 4; k++) tierGroups[k] = Group(root, $"Tier{k + 1}");
            void Ground(int tier, float a, float r) =>
                Enemy(prefab, tierGroups[tier], $"Enemy_T{tier + 1}_{a:0}", tier + 1, Polar(a, r, TierTop[tier]), a, 0f);

            foreach (var (a, r) in new[] { (45f, 36f), (250f, 37f) }) Ground(0, a, r);
            Enemy(prefab, tierGroups[0], "Enemy_T1_Perch_E", 1, Polar(90f, 39f, 9f), 270f, PerchDetectRange);
            Enemy(prefab, tierGroups[0], "Enemy_T1_Perch_W", 1, Polar(270f, 39f, 9f), 90f, PerchDetectRange);
            foreach (var (a, r) in new[] { (230f, 25.5f), (275f, 24f), (40f, 24f), (100f, 27f) }) Ground(1, a, r);
            Enemy(prefab, tierGroups[1], "Enemy_T2_Perch_NW", 2, Polar(300f, 27.5f, TierTop[1] + 9f), 120f, PerchDetectRange);
            foreach (var (a, r) in new[] { (50f, 16f), (90f, 18f), (135f, 15f), (200f, 19f), (240f, 17f), (280f, 15f) }) Ground(2, a, r);
            foreach (var (a, r) in new[] { (255f, 11.5f), (275f, 9f), (300f, 11f), (330f, 9f), (30f, 11f), (70f, 9f), (110f, 11f) }) Ground(3, a, r);
        }

        /// <summary>
        /// Roofed spawn shelter on a tier, door facing the centre. Lower-tier perches are outside/below the outer wall,
        /// and shooters on the higher tier look down too steeply to pass under the roof overhang into the doorway.
        /// </summary>
        private static void BuildBunker(Transform parent, string name, float angle, float radius, float y)
        {
            var g = Group(parent, name);
            const float half = 1.8f, h = 2.6f, t = 0.3f, overhang = 0.6f;
            BunkerPart(g, "Outer", angle, radius, y, new Vector3(0f, h * 0.5f, half), new Vector3(2f * half + t, h, t));
            BunkerPart(g, "SideA", angle, radius, y, new Vector3(half, h * 0.5f, 0f), new Vector3(t, h, 2f * half + t));
            BunkerPart(g, "SideB", angle, radius, y, new Vector3(-half, h * 0.5f, 0f), new Vector3(t, h, 2f * half + t));
            BunkerPart(g, "Roof", angle, radius, y, new Vector3(0f, h + t * 0.5f, -overhang * 0.5f), new Vector3(2f * half + t, t, 2f * half + t + overhang));
        }

        private static void BunkerPart(Transform parent, string name, float angle, float radius, float y, Vector3 local, Vector3 size)
        {
            var rot = Quaternion.Euler(0f, angle, 0f);
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(Polar(angle, radius, y) + rot * local, rot);
            go.transform.localScale = size;
            go.GetComponent<Renderer>().sharedMaterial = highCoverMat;
        }

        private static float RampTopAngle(int k) =>
            RampAngle[k] + Mathf.Rad2Deg * (RampLength[k] * 0.5f) / (TierIn[k] + RampWidth * 0.5f);

        private static Vector3 Polar(float angle, float radius, float y)
        {
            float a = angle * Mathf.Deg2Rad;
            return new Vector3(Mathf.Sin(a) * radius, y, Mathf.Cos(a) * radius);
        }

        /// <summary>Box standing on <paramref name="y"/>, oriented so local z is radial and local x tangential.</summary>
        private static GameObject PolarBox(Transform parent, string name, float angle, float radius, float y, Vector3 size, Material mat)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(Polar(angle, radius, y + size.y * 0.5f), Quaternion.Euler(0f, angle, 0f));
            go.transform.localScale = size;
            go.GetComponent<Renderer>().sharedMaterial = mat;
            return go;
        }

        /// <summary>Annulus approximated by <paramref name="segments"/> boxes; segments within ±<paramref name="gapHalfAngle"/> of θ = 0 are left out.</summary>
        private static void Ring(Transform parent, string prefix, float rIn, float rOut, float y0, float y1, int segments, Material mat, float gapHalfAngle)
        {
            float step = 360f / segments;
            float width = 2f * rOut * Mathf.Tan(Mathf.PI / segments) + 0.05f;
            for (int i = 0; i < segments; i++)
            {
                float angle = (i + 0.5f) * step;
                float signed = Mathf.DeltaAngle(0f, angle);
                if (gapHalfAngle > 0f && Mathf.Abs(signed) < gapHalfAngle) continue;
                PolarBox(parent, $"{prefix}_{i:00}", angle, (rIn + rOut) * 0.5f, y0, new Vector3(width, y1 - y0, rOut - rIn), mat);
            }
        }

        private static Checkpoint BuildCheckpoint(Transform parent, string name, int section, string label, Vector3 spawn, float spawnYaw,
            float minHeight, float minRadius, float maxRadius, Vector3 beaconPosition)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(spawn, Quaternion.Euler(0f, spawnYaw, 0f));

            var spawnPoint = new GameObject("SpawnPoint").transform;
            spawnPoint.SetParent(go.transform, false);

            var beacon = Visual(go.transform, PrimitiveType.Cylinder, "Beacon", Vector3.zero, new Vector3(0.35f, 1.2f, 0.35f), cpOffMat);
            beacon.transform.position = beaconPosition + Vector3.up * 1.2f;

            var cp = go.AddComponent<Checkpoint>();
            var so = new SerializedObject(cp);
            so.FindProperty("section").intValue = section;
            so.FindProperty("label").stringValue = label;
            so.FindProperty("minHeight").floatValue = minHeight;
            so.FindProperty("minRadius").floatValue = minRadius;
            so.FindProperty("maxRadius").floatValue = maxRadius;
            so.FindProperty("spawnPoint").objectReferenceValue = spawnPoint;
            so.FindProperty("beacon").objectReferenceValue = beacon.GetComponent<Renderer>();
            so.FindProperty("inactiveMaterial").objectReferenceValue = cpOffMat;
            so.FindProperty("activeMaterial").objectReferenceValue = cpOnMat;
            so.ApplyModifiedPropertiesWithoutUndo();
            return cp;
        }

        private static void Zone(Transform parent, string name, TutorialZoneKind kind, Bounds area, string hint) =>
            GameplayRigBuilder.BuildZone(parent, name, kind, area, hint);

        private static void Place(PracticeTarget prefab, Transform parent, string name, Vector3 position, float yaw)
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab.gameObject, parent);
            go.name = name;
            go.transform.SetPositionAndRotation(position, Quaternion.Euler(0f, yaw, 0f));
        }

        /// <param name="detectRange">Overrides the prefab sight range when &gt; 0 (perch shooters).</param>
        private static void Enemy(EnemyShooter prefab, Transform parent, string name, int section, Vector3 position, float yaw, float detectRange)
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab.gameObject, parent);
            go.name = name;
            go.transform.SetPositionAndRotation(position, Quaternion.Euler(0f, yaw, 0f));
            var so = new SerializedObject(go.GetComponent<EnemyShooter>());
            so.FindProperty("section").intValue = section;
            if (detectRange > 0f) so.FindProperty("detectRange").floatValue = detectRange;
            so.ApplyModifiedPropertiesWithoutUndo();
        }

        // ---------------------------------------------------------------- primitives

        private static Bounds Bounds(float x0, float x1, float y0, float y1, float z0, float z1)
        {
            var b = new Bounds();
            b.SetMinMax(new Vector3(x0, y0, z0), new Vector3(x1, y1, z1));
            return b;
        }

        private static Transform Group(Transform parent, string name)
        {
            var t = new GameObject(name).transform;
            t.SetParent(parent, false);
            return t;
        }

        private static GameObject Box(Transform parent, string name, Bounds b, Material mat)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.position = b.center;
            go.transform.localScale = b.size;
            go.GetComponent<Renderer>().sharedMaterial = mat;
            return go;
        }

        private static void Ramp(Transform parent, string name, Vector3 center, Vector3 size, Quaternion rotation)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(center, rotation);
            go.transform.localScale = size;
            go.GetComponent<Renderer>().sharedMaterial = rampMat;
        }

        /// <summary>Renderer-only primitive (collider removed).</summary>
        private static GameObject Visual(Transform parent, PrimitiveType type, string name, Vector3 localPosition, Vector3 localScale, Material mat)
        {
            var go = GameObject.CreatePrimitive(type);
            go.name = name;
            Object.DestroyImmediate(go.GetComponent<Collider>());
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPosition;
            go.transform.localScale = localScale;
            go.GetComponent<Renderer>().sharedMaterial = mat;
            return go;
        }

        private static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path)) return;
            int slash = path.LastIndexOf('/');
            AssetDatabase.CreateFolder(path.Substring(0, slash), path.Substring(slash + 1));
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
