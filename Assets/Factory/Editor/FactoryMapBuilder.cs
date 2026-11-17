using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace CyberFactory.EditorTools
{
    /// <summary>
    /// Builds the automated trade factory map (docs/Factory_Map_Design.md) into Assets/Scenes/Factory_Map.unity:
    /// geometry, materials, lights, post-processing and design markers only — no player, enemies or gameplay scripts.
    /// Route: A inbound dock → B auto-sort line → C foundry → D stack yard → E logistics core (goal).
    /// Collision is simple boxes (same layout as the grey-box); visuals are procedural chamfered meshes with generated PBR textures.
    /// Re-running overwrites the scene, Assets/Factory/Materials and Assets/Factory/Generated.
    /// </summary>
    public static partial class FactoryMapBuilder
    {
        private const string Root = "Assets/Factory";
        private const string MaterialDir = Root + "/Materials";
        private const string GeneratedDir = Root + "/Generated";
        private const string MeshAssetPath = GeneratedDir + "/FactoryMeshes.asset";
        private const string PostProfilePath = GeneratedDir + "/FactoryPostProfile.asset";
        public const string ScenePath = "Assets/Scenes/Factory_Map.unity";

        private static Material floorMat, wallMat, panelMat, roofMat, metalMat, machineMat, hazardMat, shutterMat;
        private static Material containerRedMat, containerTealMat, containerGreyMat, podMat, pipeMat, catwalkMat, moltenMat;
        private static Material frameMat, rubberMat, glassMat, tankMat, railMat, ductMat, armMat, screenMat, coneMat;
        private static Material paintYellowMat;
        private static Material neonCyanMat, neonMagentaMat, neonYellowMat, neonOrangeMat, neonWhiteMat, goalMat;

        private static readonly Dictionary<Material, (float uv, float chamfer)> matInfo = new();
        private static readonly Dictionary<string, Mesh> storedMeshes = new();
        private static readonly Dictionary<string, Mesh> tempMeshes = new();
        private static bool meshAssetCreated;

        private static Transform roofGroup, lightGroup, markerGroup, enemyGroup;

        /// <summary>
        /// Horizontal scale of the layout. All coordinates in the zone builders are written in design units (the original
        /// block-out metres); <see cref="B"/> and <see cref="W"/> turn them into world metres. Heights and prop sizes are not scaled.
        /// </summary>
        private const float K = 1.3f;

        /// <summary>Design-space position → world position.</summary>
        private static Vector3 W(Vector3 p) => new Vector3(p.x * K, p.y, p.z * K);

        private static readonly Color White = new Color(0.85f, 0.92f, 1f);
        private static readonly Color Cyan = new Color(0.1f, 0.9f, 1f);
        private static readonly Color Magenta = new Color(1f, 0.15f, 0.7f);
        private static readonly Color Orange = new Color(1f, 0.45f, 0.1f);
        private static readonly Color Yellow = new Color(1f, 0.8f, 0.1f);

        [MenuItem("Tools/Factory/Build Factory Map Scene")]
        public static void BuildAll()
        {
            if (EditorApplication.isPlaying) throw new System.InvalidOperationException("Stop Play mode first.");
            if (EditorSceneManager.GetActiveScene().isDirty)
                throw new System.InvalidOperationException("The open scene has unsaved changes; save or discard them first.");

            EnsureFolder(Root);
            EnsureFolder(MaterialDir);
            EnsureFolder(GeneratedDir);
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            AssetDatabase.DeleteAsset(MeshAssetPath);
            meshAssetCreated = false;
            storedMeshes.Clear();
            tempMeshes.Clear();
            matInfo.Clear();
            signMats.Clear();

            ConfigurePipeline();
            BuildTextures();
            BuildMaterials();

            // Enclosed building: almost no sky light. Bounce comes from the lightmaps and light probes.
            RenderSettings.ambientMode = AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.06f, 0.07f, 0.09f);
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.Linear;
            RenderSettings.fogColor = new Color(0.03f, 0.06f, 0.09f);
            RenderSettings.fogStartDistance = 18f;
            RenderSettings.fogEndDistance = 110f;

            var env = new GameObject("Environment").transform;
            roofGroup = Group(env, "Roof");
            lightGroup = new GameObject("Lights").transform;
            markerGroup = new GameObject("Markers").transform;
            enemyGroup = new GameObject("Enemies").transform;

            BuildDock(env);
            BuildSortLine(env);
            BuildFoundry(env);
            BuildStackYard(env);
            BuildCore(env);

            var lamps = Group(env, "CeilingLamps");
            HighBays(lamps, "HighBay_A", -10f, 10f, 0f, 24f, 8f, 4f);
            HighBays(lamps, "HighBay_B", -18f, 18f, 32f, 76f, 12f, 6f);
            HighBays(lamps, "HighBay_C", 22f, 54f, 52f, 84f, 14f, 5f);
            HighBays(lamps, "HighBay_D", 26f, 56f, 90f, 122f, 12f, 6f);
            HighBays(lamps, "HighBay_E", -12f, 18f, 96f, 126f, 10f, 4f);
            PointLight("Corridor_AB", new Vector3(0f, 3.8f, 28f), White, 10f, 3f);
            PointLight("Corridor_BC", new Vector3(20f, 4.2f, 67f), White, 10f, 3f);
            PointLight("Corridor_CD", new Vector3(41f, 4.2f, 87f), White, 10f, 3f);
            PointLight("Corridor_DE", new Vector3(22f, 4.2f, 111f), White, 10f, 3f);

            ApplyStaticSetup(env);

            BuildPostProcessing();
            BuildReflectionProbes();
            BuildLightProbes();

            BuildGameplay();

            foreach (var m in tempMeshes.Values) Object.DestroyImmediate(m);
            tempMeshes.Clear();

            EditorSceneManager.SaveScene(scene, ScenePath);
            // Scene-view only: hide the roofs so the layout is visible from above (they still render in the Game view).
            SceneVisibilityManager.instance.Hide(roofGroup.gameObject, true);
            AssetDatabase.SaveAssets();
        }

        // ---------------------------------------------------------------- zones

        /// <summary>A — inbound dock (start). x[-10,10] z[0,24] h8.</summary>
        private static void BuildDock(Transform env)
        {
            var g = Group(env, "A_InboundDock");
            Box(g, "Floor", B(-10.5f, 10.5f, -0.5f, 0f, -0.5f, 24.5f), floorMat);
            Box(g, "Wall_S", B(-10.5f, 10.5f, 0f, 8f, -0.5f, 0f), wallMat);
            Box(g, "Wall_W", B(-10.5f, -10f, 0f, 8f, 0f, 24f), wallMat);
            Box(g, "Wall_E", B(10f, 10.5f, 0f, 8f, 0f, 24f), wallMat);
            WallAlongX(g, "Wall_N", 24f, 24.5f, -10.5f, 10.5f, 0f, 8f, -3f, 3f, 4.5f);
            Box(roofGroup, "Roof_A", B(-10.5f, 10.5f, 8f, 8.5f, -0.5f, 24.5f), roofMat);

            Box(g, "Shutter_Closed", B(-4f, 4f, 0f, 5f, 0f, 0.15f), shutterMat);
            Box(g, "Shutter_Frame_L", B(-4.5f, -4f, 0f, 5.6f, 0f, 0.3f), machineMat);
            Box(g, "Shutter_Frame_R", B(4f, 4.5f, 0f, 5.6f, 0f, 0.3f), machineMat);
            Box(g, "Shutter_Frame_Top", B(-4.5f, 4.5f, 5f, 5.6f, 0f, 0.3f), machineMat);
            Neon(g, "Shutter_Hazard", B(-4f, 4f, 4.9f, 5f, 0.15f, 0.2f), neonYellowMat);
            Sign(g, "Sign_Inbound", new Vector3(0f, 6.5f, 0.05f), Vector3.forward, 0.8f, "INBOUND 07", Yellow);
            Sign(g, "Sign_Customs", new Vector3(9.95f, 5.2f, 8f), Vector3.left, 0.7f, "MATERIEL INTAKE", Magenta);
            Sign(g, "Sign_Auto", new Vector3(-9.95f, 5.2f, 7f), Vector3.right, 0.6f, "AUTO ARMS PLANT", Cyan);
            FloorSign(g, "Floor_Dock", new Vector3(0f, 0.02f, 7.5f), 0f, 1.3f, "DOCK 07", Cyan);

            Container(g, "Container_A1", new Vector3(-6.5f, 0f, 10f), 0f, containerRedMat);
            Container(g, "Container_A2", new Vector3(6f, 0f, 14f), 90f, containerTealMat);
            Pod(g, "Pod_A1", new Vector3(1f, 0f, 8f), new Vector3(1.5f, 1f, 1.5f), 15f);
            Pod(g, "Pod_A2", new Vector3(-2f, 0f, 17f), new Vector3(1.5f, 1f, 1.5f), -10f, neonMagentaMat);
            Pod(g, "Pod_A3", new Vector3(5f, 0f, 6f), new Vector3(1.5f, 1f, 1.5f), 0f);
            PipeRun(g, "Pipe_A", new Vector3(-10f, 7.2f, 6.2f), new Vector3(10f, 7.2f, 6.2f), 0.2f, pipeMat);
            PipeRun(g, "Pipe_B", new Vector3(-10f, 7.2f, 18.2f), new Vector3(10f, 7.2f, 18.2f), 0.2f, pipeMat);
            PipeRun(g, "Pipe_C", new Vector3(9.7f, 6.2f, 0f), new Vector3(9.7f, 6.2f, 24f), 0.12f, pipeMat);
            Duct(g, "Duct_A", -7f, 7.2f, 0f, 24f);
            Trusses(g, "Trusses_A", -10f, 10f, 0f, 24f, 8f, 3f, 9f, 15f, 21f);
            Drone(g, "Drone_A", new Vector3(4.5f, 5.4f, 9f), 200f);
            FloorLine(g, "Lane_W", B(-3.06f, -2.94f, 0.003f, 0.012f, 2f, 24f), paintYellowMat);
            FloorLine(g, "Lane_E", B(2.94f, 3.06f, 0.003f, 0.012f, 2f, 24f), paintYellowMat);
            Gate(g, "Gate_A_N", true, 24f, -1f, -3f, 3f, 4.5f, "ASSEMBLY >", Cyan);
            Neon(g, "Strip_W", B(-9.97f, -9.94f, 2.5f, 2.58f, 0f, 24f), neonMagentaMat);
            Neon(g, "Strip_E", B(9.94f, 9.97f, 2.5f, 2.58f, 0f, 24f), neonMagentaMat);

            var c = Group(env, "Corridor_AB");
            Box(c, "Floor", B(-3.5f, 3.5f, -0.5f, 0f, 24.5f, 31.5f), floorMat);
            Box(c, "Wall_W", B(-3.5f, -3f, 0f, 4.5f, 24.5f, 31.5f), wallMat);
            Box(c, "Wall_E", B(3f, 3.5f, 0f, 4.5f, 24.5f, 31.5f), wallMat);
            Box(roofGroup, "Roof_AB", B(-3.5f, 3.5f, 4.5f, 5f, 24.5f, 31.5f), roofMat);
            Neon(c, "Strip_W", B(-2.99f, -2.96f, 1.1f, 1.18f, 24.5f, 31.5f), neonCyanMat);
            Neon(c, "Strip_E", B(2.96f, 2.99f, 1.1f, 1.18f, 24.5f, 31.5f), neonCyanMat);
            Neon(c, "Strip_Top", B(-0.6f, 0.6f, 4.46f, 4.5f, 24.5f, 31.5f), neonWhiteMat);

            HangingLamp(g, "A_Main", new Vector3(0f, 6.4f, 12f), 8f, 22f, 9f, true);
            PointLight("A_Door", new Vector3(0f, 4f, 22f), Cyan, 10f, 5f);
            PointLight("A_Shutter", new Vector3(0f, 4f, 2.5f), Yellow, 9f, 3f);
            PointLight("AB_Corridor", new Vector3(0f, 3.5f, 28f), Cyan, 9f, 4f);

            // ---- tactics: overhead gantry (y 3.8) reached from the container roofs; parapets hide a player from the floor, the open
            // centre is the drop onto the door guard. Cover every 5–7 m from the start to the door.
            Box(g, "Gantry_Deck", B(-10f, 10f, 3.5f, 3.8f, 15.4f, 16.8f), catwalkMat);
            Box(g, "Gantry_Parapet_W", B(-10f, -3f, 3.8f, 4.7f, 16.7f, 16.8f), panelMat);
            Box(g, "Gantry_Parapet_E", B(3f, 10f, 3.8f, 4.7f, 16.7f, 16.8f), panelMat);
            Railing(g, "Gantry_Rail_S", B(-10f, 10f, 3.8f, 4.8f, 15.4f, 15.48f));
            Neon(g, "Gantry_DropEdge", B(-3f, 3f, 3.46f, 3.5f, 16.76f, 16.8f), neonCyanMat);
            Column(g, "Column_A_W", new Vector3(-3.6f, 0f, 16.1f), 3.5f);
            Column(g, "Column_A_E", new Vector3(3.6f, 0f, 16.1f), 3.5f);
            Barrier(g, "Barrier_A1", new Vector3(-2.5f, 0f, 5.5f), 20f);
            Barrier(g, "Barrier_A2", new Vector3(3.2f, 0f, 11.3f), 0f);
            MachineBlock(g, "Machine_A1", new Vector3(-2.2f, 0f, 12.5f), 180f);
            AmmoCrate(g, "Crate_A1", new Vector3(-4.2f, 0f, 20.6f), 70f);
            AmmoCrate(g, "Crate_A2", new Vector3(4f, 0f, 21.2f), -60f);
            Pod(g, "Pod_A4", new Vector3(-6.5f, 0f, 3.8f), new Vector3(1.6f, 1.1f, 1.6f), 25f);
            AmmoCrate(g, "Crate_A3", new Vector3(7.5f, 0f, 3.2f), 90f);
            CrateStack(g, "CrateStack_A", new Vector3(-6.6f, 0f, 19.4f), 90f);
            FloorSign(g, "Floor_A_Bay1", new Vector3(-6.5f, 0.02f, 6.3f), 0f, 0.9f, "BAY 01", Yellow);
            FloorSign(g, "Floor_A_Bay2", new Vector3(6.5f, 0.02f, 10.2f), 0f, 0.9f, "BAY 02", Yellow);
            Conduits(g, "Conduits_A_W", false, -10f, 1f, 2f, 22f, 4f, 4.4f);
            Conduits(g, "Conduits_A_E", false, 10f, -1f, 3f, 23f, 4f, 4.4f);

            Enemy("A1", EnemyKind.Android, new Vector3(0.8f, 0f, 18.6f), 190f);
            Enemy("A2", EnemyKind.Turret, new Vector3(-6.5f, 2.6f, 10f), 150f);
        }

        /// <summary>B — auto-sort line. x[-18,18] z[32,76] h12. Two belts, robot arms, assembly cells, upper catwalk flank; exit east.</summary>
        private static void BuildSortLine(Transform env)
        {
            var g = Group(env, "B_AssemblyLine");
            Box(g, "Floor", B(-18.5f, 18.5f, -0.5f, 0f, 31.5f, 76.5f), floorMat);
            WallAlongX(g, "Wall_S", 31.5f, 32f, -18.5f, 18.5f, 0f, 12f, -3f, 3f, 4.5f);
            Box(g, "Wall_W", B(-18.5f, -18f, 0f, 12f, 32f, 76f), wallMat);
            Box(g, "Wall_N", B(-18.5f, 18.5f, 0f, 12f, 76f, 76.5f), wallMat);
            WallAlongZ(g, "Wall_E", 18f, 18.5f, 32f, 76f, 0f, 12f, 64f, 70f, 5f);
            Box(roofGroup, "Roof_B", B(-18.5f, 18.5f, 12f, 12.5f, 31.5f, 76.5f), roofMat);

            foreach (float x in new[] { -8f, 8f })
            {
                string side = x < 0f ? "W" : "E";
                Conveyor(g, $"Conveyor_{side}", x, 38f, 70f);
                Neon(g, $"Conveyor_{side}_EdgeA", B(x - 1f, x - 0.94f, 1f, 1.03f, 38f, 70f), neonYellowMat);
                Neon(g, $"Conveyor_{side}_EdgeB", B(x + 0.94f, x + 1f, 1f, 1.03f, 38f, 70f), neonYellowMat);
                FloorLine(g, $"Conveyor_{side}_LineA", B(x - 1.4f, x - 1.28f, 0.003f, 0.012f, 37f, 71f), paintYellowMat);
                FloorLine(g, $"Conveyor_{side}_LineB", B(x + 1.28f, x + 1.4f, 0.003f, 0.012f, 37f, 71f), paintYellowMat);
                float outer = x < 0f ? x - 3.5f : x + 3.5f;
                foreach (float z in new[] { 44f, 54f, 64f })
                    RobotArm(g, $"RobotArm_{side}_{z:0}", new Vector3(outer, 0f, z), x);
                // Products riding the belts: unpowered androids on the west line, finished sentry turrets on the east line.
                foreach (float z in new[] { 41f, 49.5f, 59f })
                {
                    if (x < 0f) BeltAndroid(g, $"Product_Android_{z:0}", new Vector3(x, 1f, z));
                    else BeltTurret(g, $"Product_Turret_{z:0}", new Vector3(x, 1f, z), z * 37f);
                }
                Drone(g, $"Drone_B_{side}", new Vector3(x, 7.6f, x < 0f ? 47f : 62f), x < 0f ? 0f : 180f);
            }
            AssemblyCell(g, "AssemblyCell_S", B(-2.5f, 2.5f, 0f, 4f, 43f, 47f));
            AssemblyCell(g, "AssemblyCell_N", B(-2.5f, 2.5f, 0f, 4f, 59f, 63f));
            Tank(g, "Tank_SE", new Vector3(14f, 0f, 37f), 1.6f, 12f);
            Tank(g, "Tank_N", new Vector3(0f, 0f, 72.5f), 1.6f, 12f);

            // Upper flank route (y 5): ramp by the west wall → west deck → cross deck → east deck above the exit.
            // The ramp comes in from the hall floor, not along the wall, so the west wall stays free for wall runs.
            Ramp(g, "Catwalk_Ramp", new Vector3(-9.6f, 0f, 46f), new Vector3(-15f, 5f, 46f), 3f, catwalkMat);
            Box(g, "Catwalk_W", B(-18f, -15f, 4.7f, 5f, 44f, 72f), catwalkMat);
            Box(g, "Catwalk_Cross", B(-15f, 15f, 4.7f, 5f, 55f, 57f), catwalkMat);
            Box(g, "Catwalk_E", B(15f, 18f, 4.7f, 5f, 55f, 72f), catwalkMat);
            Box(g, "Catwalk_W_Parapet", B(-15.12f, -15f, 5f, 6.1f, 47.4f, 55f), panelMat); // solid: hides a player from the floor
            Railing(g, "Rail_W_N", B(-15.1f, -15f, 5f, 6f, 57f, 72f));
            // Railing gaps = drop points onto the guards standing below.
            Railing(g, "Rail_Cross_S_W", B(-15f, -6f, 5f, 6f, 54.9f, 55f));
            Railing(g, "Rail_Cross_S_E", B(6f, 15f, 5f, 6f, 54.9f, 55f));
            Neon(g, "Cross_DropEdge", B(-6f, 6f, 4.66f, 4.7f, 54.96f, 55f), neonCyanMat);
            Railing(g, "Rail_Cross_N", B(-15f, 15f, 5f, 6f, 57f, 57.1f));
            Railing(g, "Rail_E_S", B(15f, 15.1f, 5f, 6f, 57f, 63f));
            Railing(g, "Rail_E_N", B(15f, 15.1f, 5f, 6f, 70f, 72f));
            foreach (float z in new[] { 44f, 58f, 71.7f })
            {
                Box(g, $"Support_W_{z:0}", B(-15.3f, -15f, 0f, 4.7f, z, z + 0.3f), frameMat);
                Box(g, $"Support_E_{z:0}", B(15f, 15.3f, 0f, 4.7f, Mathf.Max(z, 55f), Mathf.Max(z, 55f) + 0.3f), frameMat);
            }
            Box(g, "Support_Cross_W", B(-4.2f, -3.8f, 0f, 4.7f, 55.8f, 56.2f), frameMat);
            Box(g, "Support_Cross_E", B(3.8f, 4.2f, 0f, 4.7f, 55.8f, 56.2f), frameMat);
            Neon(g, "Catwalk_Cross_Edge", B(-15f, 15f, 4.66f, 4.7f, 54.96f, 55f), neonCyanMat);

            Pod(g, "Pod_B1", new Vector3(-4f, 0f, 40f), new Vector3(1.6f, 1.1f, 1.6f), 10f);
            Pod(g, "Pod_B2", new Vector3(3.5f, 0f, 51f), new Vector3(1.6f, 1.1f, 1.6f), -20f, neonMagentaMat);
            Pod(g, "Pod_B3", new Vector3(-3f, 0f, 66.5f), new Vector3(1.6f, 1.1f, 1.6f), 0f);
            Pod(g, "Pod_B4", new Vector3(13f, 0f, 61f), new Vector3(1.6f, 1.1f, 1.6f), 30f, neonYellowMat);
            Pod(g, "Pod_B5", new Vector3(-13.5f, 0f, 50f), new Vector3(1.6f, 1.1f, 1.6f), 0f);
            // ---- tactics: entry screen (read the hall unseen), high cover islands, low cover every 5–7 m along the centre aisle.
            GlassScreen(g, "Screen_B_Entry", new Vector3(0f, 0f, 35.4f), 180f, 5f);
            Column(g, "Column_B_SW", new Vector3(-5.6f, 0f, 35.4f), 12f);
            Column(g, "Column_B_SE", new Vector3(5.6f, 0f, 35.4f), 12f);
            StandbyBay(g, "StandbyBay_B_W", new Vector3(-13.2f, 0f, 38.5f), 0f);
            StandbyBay(g, "StandbyBay_B_E", new Vector3(13.5f, 0f, 47f), 0f);
            MachineBlock(g, "Machine_B_S1", new Vector3(-9f, 0f, 34.8f), 0f);
            MachineBlock(g, "Machine_B_S2", new Vector3(9f, 0f, 34.8f), 0f);
            MachineBlock(g, "Machine_B_N", new Vector3(10.5f, 0f, 73.3f), 180f);
            Barrier(g, "Barrier_B1", new Vector3(0f, 0f, 49.6f), 0f);
            Barrier(g, "Barrier_B2", new Vector3(-5f, 0f, 71.5f), 0f);
            Barrier(g, "Barrier_B3", new Vector3(5.5f, 0f, 72f), 0f);
            AmmoCrate(g, "Crate_B1", new Vector3(4.2f, 0f, 64.5f), 30f);
            AmmoCrate(g, "Crate_B2", new Vector3(-13f, 0f, 68.5f), 0f);
            AmmoCrate(g, "Crate_B3", new Vector3(-10f, 0f, 73.2f), 90f);
            AmmoCrate(g, "Crate_B4", new Vector3(13.2f, 0f, 55f), 0f);
            CrateStack(g, "CrateStack_B_W", new Vector3(-13f, 0f, 62.5f), 0f);
            CrateStack(g, "CrateStack_B_NE", new Vector3(12.8f, 0f, 72f), 90f);
            Barrier(g, "Barrier_B4", new Vector3(13.5f, 0f, 42.3f), 90f);
            FloorSign(g, "Floor_B_Cell1", new Vector3(0f, 0.02f, 41.2f), 0f, 0.8f, "CELL 01", Yellow);
            FloorSign(g, "Floor_B_Cell2", new Vector3(0f, 0.02f, 57.6f), 0f, 0.8f, "CELL 02", Yellow);
            FloorSign(g, "Floor_B_Exit", new Vector3(13f, 0.02f, 67f), 90f, 1f, "FORGE >", Orange);
            Conduits(g, "Conduits_B_W", false, -18f, 1f, 34f, 74f, 5f, 4.4f);
            Conduits(g, "Conduits_B_E", false, 18f, -1f, 34f, 62f, 5f, 4.4f);
            Conduits(g, "Conduits_B_N", true, 76f, -1f, -16f, 16f, 4f, 5.6f);
            Prop(g, "Kiosk_B", new Vector3(0f, 0f, 53f), new Vector3(1.2f, 2.6f, 1.2f), 0f, machineMat);
            Sign(g, "Kiosk_B_Sign", new Vector3(0f, 1.9f, 52.38f), Vector3.back, 0.35f, "LINE 02", Cyan);

            PipeRun(g, "Pipe_W1", new Vector3(-17.7f, 8.2f, 32f), new Vector3(-17.7f, 8.2f, 76f), 0.22f, pipeMat);
            PipeRun(g, "Pipe_W2", new Vector3(-17.75f, 8.8f, 32f), new Vector3(-17.75f, 8.8f, 76f), 0.14f, pipeMat);
            PipeRun(g, "Pipe_N", new Vector3(-18f, 7.2f, 75.7f), new Vector3(18f, 7.2f, 75.7f), 0.22f, pipeMat);
            Duct(g, "Duct_B", 12f, 10.9f, 32f, 76f);
            Trusses(g, "Trusses_B", -18f, 18f, 32f, 76f, 12f, 36f, 44f, 52f, 60f, 68f);
            Neon(g, "Strip_W", B(-17.97f, -17.94f, 3f, 3.08f, 32f, 76f), neonCyanMat);
            Neon(g, "Strip_N", B(-18f, 18f, 6f, 6.08f, 75.94f, 75.97f), neonMagentaMat);
            Sign(g, "Sign_N", new Vector3(8f, 9f, 75.9f), Vector3.back, 1.3f, "ANDROID ASSEMBLY 02", Yellow); // clear of the tank's feed pipe
            Sign(g, "Sign_W", new Vector3(-17.9f, 6.6f, 60f), Vector3.right, 0.6f, "UNITS PER HOUR 98", Cyan);
            Sign(g, "Sign_E", new Vector3(17.9f, 8.5f, 45f), Vector3.left, 0.7f, "NO HUMAN ACCESS", Magenta);
            FloorSign(g, "Floor_B", new Vector3(0f, 0.02f, 36f), 0f, 1.3f, "LINE 02", Cyan);
            Gate(g, "Gate_B_S", true, 32f, 1f, -3f, 3f, 4.5f, "DOCK 07", Cyan);
            Gate(g, "Gate_B_E", false, 18f, -1f, 64f, 70f, 5f, "FORGE >", Orange);

            var c = Group(env, "Corridor_BC");
            Box(c, "Floor", B(18.5f, 21.5f, -0.5f, 0f, 63.5f, 70.5f), floorMat);
            Box(c, "Wall_S", B(18.5f, 21.5f, 0f, 5f, 63.5f, 64f), wallMat);
            Box(c, "Wall_N", B(18.5f, 21.5f, 0f, 5f, 70f, 70.5f), wallMat);
            Box(roofGroup, "Roof_BC", B(18.5f, 21.5f, 5f, 5.5f, 63.5f, 70.5f), roofMat);

            HangingLamp(g, "B_SW", new Vector3(-8f, 9.5f, 45f), 12f, 24f, 9f, true);
            HangingLamp(g, "B_SE", new Vector3(8f, 9.5f, 45f), 12f, 24f, 9f, false);
            HangingLamp(g, "B_NW", new Vector3(-8f, 9.5f, 65f), 12f, 24f, 9f, false);
            HangingLamp(g, "B_NE", new Vector3(8f, 9.5f, 65f), 12f, 24f, 9f, true);
            PointLight("B_Cell_S", new Vector3(0f, 5.2f, 45f), Magenta, 10f, 5f);
            PointLight("B_Cell_N", new Vector3(0f, 5.2f, 61f), Magenta, 10f, 5f);
            PointLight("B_Exit", new Vector3(16f, 3.5f, 67f), Orange, 10f, 4f);
            PointLight("B_Under_W", new Vector3(-16.5f, 3.5f, 60f), Cyan, 9f, 3f);

            Enemy("B1", EnemyKind.Android, new Vector3(-4.5f, 0f, 44f), 180f);
            Enemy("B2", EnemyKind.Android, new Vector3(4.5f, 0f, 54f), 200f);
            Enemy("B3", EnemyKind.Turret, new Vector3(0f, 0f, 67f), 180f);
            Enemy("B4", EnemyKind.Android, new Vector3(-16.5f, 5f, 62f), 160f);
            Enemy("B5", EnemyKind.GunDrone, new Vector3(10f, 5f, 56f), 230f);
            Enemy("B6", EnemyKind.Android, new Vector3(13.4f, 0f, 67f), 250f);
        }

        /// <summary>C — foundry. x[22,54] z[52,84] h14 over a molten pit (y -5). Pillar hop across, or the long ledge around; exit north.</summary>
        private static void BuildFoundry(Transform env)
        {
            var g = Group(env, "C_Foundry");
            Box(g, "Molten_Pit", B(21.5f, 54.5f, -5.5f, -5f, 51.5f, 84.5f), moltenMat);
            Box(g, "Ledge_W", B(22f, 28f, -5f, 0f, 52f, 72f), floorMat);
            Box(g, "Ledge_S", B(28f, 54f, -5f, 0f, 52f, 58f), floorMat);
            Box(g, "Ledge_E", B(48f, 54f, -5f, 0f, 58f, 84f), floorMat);
            Box(g, "Ledge_N", B(34f, 48f, -5f, 0f, 78f, 84f), floorMat);
            foreach (var (name, x, z) in new[] { ("Pillar_1", 33f, 65f), ("Pillar_2", 40f, 71f) })
            {
                Box(g, name, B(x - 1.5f, x + 1.5f, -5f, 0f, z - 1.5f, z + 1.5f), machineMat);
                Neon(g, name + "_Band", B(x - 1.52f, x + 1.52f, -0.5f, -0.4f, z - 1.52f, z + 1.52f), neonOrangeMat);
                FloorLine(g, name + "_Top", B(x - 1.3f, x + 1.3f, 0.003f, 0.012f, z - 1.3f, z + 1.3f), hazardMat);
            }
            Neon(g, "Rim_W", B(27.9f, 28f, 0f, 0.03f, 58f, 72f), neonOrangeMat);
            Neon(g, "Rim_S", B(28f, 48f, 0f, 0.03f, 57.9f, 58f), neonOrangeMat);
            Neon(g, "Rim_E", B(48f, 48.1f, 0f, 0.03f, 58f, 78f), neonOrangeMat);
            Neon(g, "Rim_N", B(34f, 48f, 0f, 0.03f, 78f, 78.1f), neonOrangeMat);
            FloorLine(g, "Hazard_W", B(27.3f, 27.9f, 0.003f, 0.012f, 58f, 72f), hazardMat);
            FloorLine(g, "Hazard_S", B(28f, 48f, 0.003f, 0.012f, 57.3f, 57.9f), hazardMat);
            FloorLine(g, "Hazard_E", B(48.1f, 48.7f, 0.003f, 0.012f, 58f, 78f), hazardMat);
            FloorLine(g, "Hazard_N", B(34f, 48f, 0.003f, 0.012f, 78.1f, 78.7f), hazardMat);

            WallAlongZ(g, "Wall_W", 21.5f, 22f, 52f, 84f, -5f, 14f, 64f, 70f, 5f);
            Box(g, "Wall_S", B(21.5f, 54.5f, -5f, 14f, 51.5f, 52f), wallMat);
            Box(g, "Wall_E", B(54f, 54.5f, -5f, 14f, 52f, 84f), wallMat);
            WallAlongX(g, "Wall_N", 84f, 84.5f, 21.5f, 54.5f, -5f, 14f, 38f, 44f, 5f);
            Box(roofGroup, "Roof_C", B(21.5f, 54.5f, 14f, 14.5f, 51.5f, 84.5f), roofMat);

            foreach (var (name, x0) in new[] { ("Furnace_S1", 30f), ("Furnace_S2", 42f) })
            {
                Box(g, name, B(x0, x0 + 6f, 0f, 8f, 52f, 53.5f), machineMat);
                Neon(g, name + "_Glow", B(x0 + 1f, x0 + 5f, 2f, 4f, 53.5f, 53.53f), neonOrangeMat);
                Box(g, name + "_Hood", B(x0 + 0.5f, x0 + 5.5f, 4.2f, 4.6f, 53.5f, 54.1f), frameMat);
                Neon(g, name + "_Slit", B(x0 + 0.8f, x0 + 5.2f, 6f, 6.15f, 53.5f, 53.53f), neonOrangeMat);
                PipeRun(g, name + "_Stack", new Vector3(x0 + 3f, 8f, 52.8f), new Vector3(x0 + 3f, 14f, 52.8f), 0.45f, tankMat);
            }
            Chimney(g, "Chimney_E", new Vector3(51.6f, 0f, 70.6f), 1.1f, 10f, 14f);
            Crucible(g, "Crucible", B(36f, 40f, 6f, 9f, 62f, 66f), 14f);
            Box(g, "Gantry", B(22f, 54f, 11f, 11.6f, 67.5f, 68.5f), hazardMat);

            AmmoCrate(g, "Crate_C1", new Vector3(26.8f, 0f, 62.6f), 0f, neonOrangeMat);
            AmmoCrate(g, "Crate_C2", new Vector3(45f, 0f, 55.5f), 20f, neonOrangeMat);
            AmmoCrate(g, "Crate_C3", new Vector3(50.5f, 0f, 62f), 0f, neonOrangeMat);
            AmmoCrate(g, "Crate_C4", new Vector3(50f, 0f, 81.2f), -15f, neonOrangeMat);
            AmmoCrate(g, "Crate_C5", new Vector3(36.5f, 0f, 81.5f), 0f, neonOrangeMat);
            Cannon(g, "Cannon_C_East", new Vector3(50.6f, 0f, 76f), 0f);

            // ---- tactics: entry screen on the west ledge; a service walkway (y 4.6) over the south ledge reached by a ramp next to
            // the entrance — overlook with a solid parapet at its west end, railing gap above the furnace guard.
            GlassScreen(g, "Screen_C_Entry", new Vector3(24.6f, 0f, 67f), 270f, 4.4f);
            Ramp(g, "FurnaceWalk_Ramp", new Vector3(24.6f, 0f, 61.5f), new Vector3(24.6f, 4.6f, 56.2f), 2.6f, catwalkMat);
            Box(g, "FurnaceWalk_W", B(22f, 28f, 4.3f, 4.6f, 52f, 56.2f), catwalkMat);
            Box(g, "FurnaceWalk", B(28f, 54f, 4.3f, 4.6f, 53.5f, 56.2f), catwalkMat);
            Box(g, "FurnaceWalk_Parapet", B(26.2f, 28f, 4.6f, 5.6f, 56.1f, 56.2f), panelMat);
            Railing(g, "FurnaceWalk_Rail_W", B(28f, 37f, 4.6f, 5.6f, 56.1f, 56.2f));
            Railing(g, "FurnaceWalk_Rail_E", B(43f, 54f, 4.6f, 5.6f, 56.1f, 56.2f));
            Neon(g, "FurnaceWalk_DropEdge", B(37f, 43f, 4.26f, 4.3f, 56.16f, 56.2f), neonCyanMat);
            Barrier(g, "Barrier_C1", new Vector3(34.5f, 0f, 56.5f), 0f);
            Barrier(g, "Barrier_C2", new Vector3(49.8f, 0f, 57.3f), 0f);
            Barrier(g, "Barrier_C3", new Vector3(41f, 0f, 79.6f), 0f);
            MachineBlock(g, "Machine_C_N", new Vector3(46.3f, 0f, 80.8f), 180f);
            FloorSign(g, "Floor_C_Exit", new Vector3(41f, 0.02f, 81.8f), 0f, 0.9f, "ARSENAL", Cyan);
            Conduits(g, "Conduits_C_E", false, 54f, -1f, 55f, 82f, 4.5f, 6f);
            Conduits(g, "Conduits_C_N", true, 84f, -1f, 24f, 36f, 4f, 6f);
            PipeRun(g, "Pipe_E", new Vector3(53.7f, 9f, 52f), new Vector3(53.7f, 9f, 84f), 0.25f, pipeMat);
            PipeRun(g, "Pipe_W", new Vector3(22.3f, 9f, 52f), new Vector3(22.3f, 9f, 84f), 0.25f, pipeMat);
            Trusses(g, "Trusses_C", 22f, 54f, 52f, 84f, 14f, 56f, 62f, 74f, 80f);
            Sign(g, "Sign_E", new Vector3(53.9f, 7f, 62f), Vector3.left, 0.9f, "CAUTION MOLTEN", Orange);
            Sign(g, "Sign_S", new Vector3(39f, 10.5f, 52.1f), Vector3.forward, 1.1f, "BARREL FORGE 03", Orange);
            Gate(g, "Gate_C_W", false, 22f, 1f, 64f, 70f, 5f, "< ASSEMBLY", Cyan);
            Gate(g, "Gate_C_N", true, 84f, -1f, 38f, 44f, 5f, "ARSENAL >", Cyan);

            var c = Group(env, "Corridor_CD");
            Box(c, "Floor", B(37.5f, 44.5f, -0.5f, 0f, 84.5f, 89.5f), floorMat);
            Box(c, "Wall_W", B(37.5f, 38f, 0f, 5f, 84.5f, 89.5f), wallMat);
            Box(c, "Wall_E", B(44f, 44.5f, 0f, 5f, 84.5f, 89.5f), wallMat);
            Box(roofGroup, "Roof_CD", B(37.5f, 44.5f, 5f, 5.5f, 84.5f, 89.5f), roofMat);
            Neon(c, "Strip_Top", B(40.4f, 41.6f, 4.96f, 5f, 84.5f, 89.5f), neonWhiteMat);

            PointLight("C_Pit_A", new Vector3(38f, -2f, 68f), Orange, 30f, 16f);
            PointLight("C_Pit_B", new Vector3(28f, -2f, 78f), Orange, 22f, 12f);
            PointLight("C_Pit_C", new Vector3(44f, -2f, 62f), Orange, 18f, 8f);
            HangingLamp(g, "C_South", new Vector3(38f, 10f, 56f), 14f, 22f, 6f, true);
            HangingLamp(g, "C_East", new Vector3(51f, 10f, 74f), 14f, 22f, 6f, false);
            PointLight("C_Exit", new Vector3(41f, 3.5f, 82f), Cyan, 10f, 5f);

            Enemy("C1", EnemyKind.Android, new Vector3(40f, 0f, 57.1f), 270f);
            Enemy("C2", EnemyKind.Turret, new Vector3(51f, 0f, 66f), 270f);
            Enemy("C3", EnemyKind.GunDrone, new Vector3(40f, 0f, 71f), 230f);
            Enemy("C4", EnemyKind.Android, new Vector3(44f, 0f, 81f), 200f);
        }

        /// <summary>D — automated stack yard. x[26,56] z[90,122] h12. Container lanes with a rooftop route; exit west.</summary>
        private static void BuildStackYard(Transform env)
        {
            var g = Group(env, "D_Arsenal");
            Box(g, "Floor", B(25.5f, 56.5f, -0.5f, 0f, 89.5f, 122.5f), floorMat);
            WallAlongX(g, "Wall_S", 89.5f, 90f, 25.5f, 56.5f, 0f, 12f, 38f, 44f, 5f);
            Box(g, "Wall_E", B(56f, 56.5f, 0f, 12f, 90f, 122f), wallMat);
            Box(g, "Wall_N", B(25.5f, 56.5f, 0f, 12f, 122f, 122.5f), wallMat);
            WallAlongZ(g, "Wall_W", 25.5f, 26f, 90f, 122f, 0f, 12f, 108f, 114f, 5f);
            Box(roofGroup, "Roof_D", B(25.5f, 56.5f, 12f, 12.5f, 89.5f, 122.5f), roofMat);

            Container(g, "Container_D1", new Vector3(33f, 0f, 97f), 90f, containerRedMat);
            Container(g, "Container_D1_Top", new Vector3(33f, 2.6f, 97f), 90f, containerGreyMat);
            Container(g, "Container_D2", new Vector3(48f, 0f, 97f), 90f, containerTealMat);
            Container(g, "Container_D3", new Vector3(41f, 0f, 104f), 0f, containerGreyMat);
            Container(g, "Container_D3_Top", new Vector3(41f, 2.6f, 104f), 0f, containerRedMat);
            Container(g, "Container_D4", new Vector3(52f, 0f, 106f), 0f, containerRedMat);
            Container(g, "Container_D5", new Vector3(52f, 0f, 113f), 0f, containerTealMat);
            Container(g, "Container_D45_Top", new Vector3(52f, 2.6f, 109.5f), 0f, containerGreyMat);
            Container(g, "Container_D6", new Vector3(34f, 0f, 118f), 90f, containerTealMat);
            Container(g, "Container_D7", new Vector3(45f, 0f, 117f), 90f, containerGreyMat);
            Container(g, "Container_D7_Top", new Vector3(45f, 2.6f, 117f), 90f, containerRedMat);
            Container(g, "Container_D8", new Vector3(30f, 0f, 103f), 0f, containerGreyMat);
            Rack(g, "Rack_E", B(51.3f, 52.8f, 0f, 8f, 92.3f, 95.6f));

            // Stacker crane: beam across the yard, trolley, spreader and a container in transit (all above head height).
            Box(g, "Crane_Beam", B(26f, 56f, 9.5f, 10.2f, 105f, 106f), hazardMat);
            Box(g, "Crane_Rail_S", B(26f, 56f, 10.2f, 10.5f, 104.6f, 104.8f), frameMat);
            Box(g, "Crane_Rail_N", B(26f, 56f, 10.2f, 10.5f, 106.2f, 106.4f), frameMat);
            Box(g, "Crane_Trolley", B(45.5f, 48.5f, 8.6f, 9.5f, 104.6f, 106.4f), machineMat);
            Neon(g, "Crane_Trolley_Light", B(45.6f, 48.4f, 8.56f, 8.6f, 105.3f, 105.7f), neonYellowMat);
            Box(g, "Crane_Spreader", B(43.9f, 50.1f, 8.2f, 8.38f, 104.2f, 106.8f), frameMat);
            foreach (float x in new[] { 44.5f, 49.5f })
            foreach (float z in new[] { 104.6f, 106.4f })
                PipeRun(g, $"Crane_Cable_{x:0}_{z:0}", new Vector3(x, 8.38f, z), new Vector3(x, 8.6f, z), 0.04f, rubberMat);
            Cannon(g, "Cannon_InTransit", new Vector3(47f, 6.1f, 105.5f), 90f);

            AmmoCrate(g, "Crate_D1", new Vector3(37f, 0f, 93f), 0f);
            AmmoCrate(g, "Crate_D2", new Vector3(45f, 0f, 101.5f), 25f, neonMagentaMat);
            AmmoCrate(g, "Crate_D3", new Vector3(36f, 0f, 110f), 0f);
            AmmoCrate(g, "Crate_D4", new Vector3(29f, 0f, 117f), -20f, neonYellowMat);
            AmmoCrate(g, "Crate_D5", new Vector3(48.2f, 0f, 110.3f), 0f);
            // Finished cannons lie in the open floor as long high cover (none against a wall).
            Cannon(g, "Cannon_D_Mid", new Vector3(44f, 0f, 110.3f), 90f);
            Cannon(g, "Cannon_D_Exit", new Vector3(32f, 0f, 110f), 0f);

            // ---- tactics: entry screen; plank bridges join the container roofs into an upper route that passes over the floor guards.
            GlassScreen(g, "Screen_D_Entry", new Vector3(41f, 0f, 93.3f), 180f, 5f);
            Ramp(g, "RoofBridge_1", new Vector3(35f, 5.25f, 97.4f), new Vector3(41f, 5.25f, 102f), 1.6f, catwalkMat);
            Ramp(g, "RoofBridge_2", new Vector3(41.6f, 5.25f, 105.6f), new Vector3(51.4f, 5.25f, 108.6f), 1.6f, catwalkMat);
            Ramp(g, "RoofBridge_3", new Vector3(41.2f, 5.25f, 106f), new Vector3(44f, 5.25f, 116.2f), 1.6f, catwalkMat);
            StandbyBay(g, "StandbyBay_D", new Vector3(29.5f, 0f, 95.5f), 0f);
            Barrier(g, "Barrier_D1", new Vector3(39f, 0f, 107.5f), 90f);
            Barrier(g, "Barrier_D2", new Vector3(46.5f, 0f, 114.5f), 0f);
            Barrier(g, "Barrier_D3", new Vector3(46f, 0f, 99.8f), 0f);
            CrateStack(g, "CrateStack_D_W", new Vector3(33.5f, 0f, 113.4f), 0f);
            CrateStack(g, "CrateStack_D_N", new Vector3(41f, 0f, 117.8f), 90f);
            CrateStack(g, "CrateStack_D_SE", new Vector3(48f, 0f, 93.5f), 0f);
            Column(g, "Column_D_W", new Vector3(36f, 0f, 107.8f), 12f);
            Column(g, "Column_D_E", new Vector3(48.6f, 0f, 116.4f), 12f);
            FloorSign(g, "Floor_D_Row1", new Vector3(33f, 0.02f, 100.4f), 0f, 0.9f, "ROW 01", Yellow);
            FloorSign(g, "Floor_D_Row2", new Vector3(45f, 0.02f, 113.6f), 0f, 0.9f, "ROW 02", Yellow);
            FloorSign(g, "Floor_D_Exit", new Vector3(30f, 0.02f, 107f), 270f, 1f, "COMMAND >", Cyan);
            Conduits(g, "Conduits_D_E", false, 56f, -1f, 92f, 120f, 4.5f, 3.8f);
            Conduits(g, "Conduits_D_N", true, 122f, -1f, 28f, 54f, 4.5f, 3.8f);
            Conduits(g, "Conduits_D_W", false, 26f, 1f, 92f, 106f, 4.5f, 5.5f);
            Drone(g, "Drone_D1", new Vector3(37f, 7.4f, 100f), 90f);
            Drone(g, "Drone_D2", new Vector3(40f, 8f, 114f), 250f);

            FloorLine(g, "Lane_NS_A", B(40.94f, 41.06f, 0.003f, 0.012f, 90f, 100.5f), paintYellowMat);
            FloorLine(g, "Lane_EW_A", B(26f, 54f, 0.003f, 0.012f, 110.94f, 111.06f), paintYellowMat);
            FloorSign(g, "Floor_D", new Vector3(41f, 0.02f, 96.3f), 0f, 1.3f, "ARSENAL 04", Cyan);
            PipeRun(g, "Pipe_N", new Vector3(26f, 8.5f, 121.7f), new Vector3(56f, 8.5f, 121.7f), 0.22f, pipeMat);
            Duct(g, "Duct_D", 30f, 10.9f, 90f, 122f);
            Trusses(g, "Trusses_D", 26f, 56f, 90f, 122f, 12f, 94f, 100f, 112f, 118f);
            Neon(g, "Strip_E", B(55.94f, 55.97f, 4f, 4.08f, 100f, 122f), neonMagentaMat);
            Neon(g, "Strip_N", B(26f, 56f, 4f, 4.08f, 121.94f, 121.97f), neonMagentaMat);
            Sign(g, "Sign_N", new Vector3(41f, 6.4f, 121.9f), Vector3.back, 1.2f, "ARSENAL 04", Yellow);
            Sign(g, "Sign_E", new Vector3(55.9f, 9.5f, 110f), Vector3.left, 0.7f, "LIVE ORDNANCE", Magenta);
            Gate(g, "Gate_D_S", true, 90f, 1f, 38f, 44f, 5f, "FORGE", Orange);
            Gate(g, "Gate_D_W", false, 26f, 1f, 108f, 114f, 5f, "< COMMAND", Cyan);

            var c = Group(env, "Corridor_DE");
            Box(c, "Floor", B(18.5f, 25.5f, -0.5f, 0f, 107.5f, 114.5f), floorMat);
            Box(c, "Wall_S", B(18.5f, 25.5f, 0f, 5f, 107.5f, 108f), wallMat);
            Box(c, "Wall_N", B(18.5f, 25.5f, 0f, 5f, 114f, 114.5f), wallMat);
            Box(roofGroup, "Roof_DE", B(18.5f, 25.5f, 5f, 5.5f, 107.5f, 114.5f), roofMat);
            Neon(c, "Strip_S", B(18.5f, 25.5f, 1.1f, 1.18f, 108.01f, 108.04f), neonCyanMat);
            Neon(c, "Strip_N", B(18.5f, 25.5f, 1.1f, 1.18f, 113.96f, 113.99f), neonCyanMat);
            Neon(c, "Strip_Top", B(18.5f, 25.5f, 4.96f, 5f, 110.4f, 111.6f), neonWhiteMat);

            HangingLamp(g, "D_South", new Vector3(41f, 9.6f, 97f), 12f, 24f, 8f, true);
            HangingLamp(g, "D_North", new Vector3(38f, 9.6f, 114f), 12f, 24f, 8f, true);
            PointLight("D_East", new Vector3(50f, 5f, 101f), Magenta, 12f, 5f);
            PointLight("D_Exit", new Vector3(29f, 3.5f, 111f), Cyan, 10f, 5f);
            PointLight("DE_Corridor", new Vector3(22f, 3.5f, 111f), Cyan, 9f, 4f);

            Enemy("D1", EnemyKind.Android, new Vector3(40.5f, 0f, 100.4f), 180f);
            Enemy("D2", EnemyKind.Turret, new Vector3(33f, 5.2f, 97f), 150f);
            Enemy("D3", EnemyKind.Android, new Vector3(47f, 0f, 104.5f), 210f);
            Enemy("D4", EnemyKind.Turret, new Vector3(52f, 5.2f, 109.5f), 230f);
            Enemy("D5", EnemyKind.Android, new Vector3(38f, 0f, 114f), 160f);
            Enemy("D6", EnemyKind.GunDrone, new Vector3(31f, 0f, 113.6f), 90f);
            Enemy("D7", EnemyKind.Android, new Vector3(50f, 0f, 118.5f), 200f);
        }

        /// <summary>E — logistics core (goal). x[-12,18] z[96,126] h10. Holo core column, server walls, consoles, raised platform with the lift.</summary>
        private static void BuildCore(Transform env)
        {
            var g = Group(env, "E_CommandCore");
            Box(g, "Floor", B(-12.5f, 18.5f, -0.5f, 0f, 95.5f, 126.5f), floorMat);
            WallAlongZ(g, "Wall_E", 18f, 18.5f, 96f, 126f, 0f, 10f, 108f, 114f, 5f);
            Box(g, "Wall_W", B(-12.5f, -12f, 0f, 10f, 96f, 126f), wallMat);
            Box(g, "Wall_S", B(-12.5f, 18.5f, 0f, 10f, 95.5f, 96f), wallMat);
            Box(g, "Wall_N", B(-12.5f, 18.5f, 0f, 10f, 126f, 126.5f), wallMat);
            Box(roofGroup, "Roof_E", B(-12.5f, 18.5f, 10f, 10.5f, 95.5f, 126.5f), roofMat);

            // Radii follow the layout scale so the light slits (placed in design units) stay on the column surface.
            Cyl(g, "Core_Column", new Vector3(6f, 0f, 111f), 2.5f * K, 10f, machineMat, 32);
            foreach (float y in new[] { 2f, 5f, 8f }) Cyl(g, $"Core_Ring_{y:0}", new Vector3(6f, y, 111f), 2.62f * K, 0.14f, neonMagentaMat, 32, false);
            Cyl(g, "Core_Collar_Top", new Vector3(6f, 9.3f, 111f), 3f * K, 0.7f, frameMat, 32, false);
            Cyl(g, "Core_Collar_Base", new Vector3(6f, 0f, 111f), 2.8f * K, 0.18f, frameMat, 32, false);
            for (int i = 0; i < 8; i++)
            {
                float a = i * Mathf.PI / 4f + 0.2f;
                var p = new Vector3(6f + Mathf.Cos(a) * 2.53f, 0f, 111f + Mathf.Sin(a) * 2.53f);
                Neon(g, $"Core_Slit_{i}", B(p.x - 0.05f, p.x + 0.05f, 0.3f, 9.2f, p.z - 0.05f, p.z + 0.05f), neonCyanMat);
            }
            FloorLine(g, "Core_FloorRing", B(2.6f, 9.4f, 0.003f, 0.012f, 107.6f, 114.4f), hazardMat);

            ServerRacks(g, "Racks_S", B(-8f, 4f, 0f, 4.5f, 96f, 97.5f), 1f);
            ServerRacks(g, "Racks_N", B(-8f, 4f, 0f, 4.5f, 124.5f, 126f), -1f);
            Console(g, "Console_1", new Vector3(0f, 0f, 102f), 0f);
            Console(g, "Console_2", new Vector3(0f, 0f, 120f), 180f);
            Console(g, "Console_3", new Vector3(11f, 0f, 101f), 40f);
            Console(g, "Console_4", new Vector3(11f, 0f, 121f), 140f);

            Box(g, "Platform", B(-12f, -3f, 0f, 1.5f, 103f, 119f), machineMat);
            Ramp(g, "Platform_Ramp", new Vector3(1.5f, 0f, 111f), new Vector3(-3f, 1.5f, 111f), 6f, catwalkMat);
            Neon(g, "Platform_Edge", B(-3.04f, -3f, 1.44f, 1.5f, 103f, 119f), neonYellowMat);
            FloorLine(g, "Platform_Hazard", B(-3.7f, -3.05f, 1.503f, 1.512f, 103f, 119f), hazardMat);
            Console(g, "Console_P1", new Vector3(-6f, 1.5f, 105f), 270f);
            Console(g, "Console_P2", new Vector3(-6f, 1.5f, 117f), 270f);
            Box(g, "Lift_Back", B(-12f, -11.6f, 1.5f, 6f, 108f, 114f), panelMat);
            Box(g, "Lift_Post_S", B(-11.6f, -9f, 1.5f, 6f, 107.6f, 108f), machineMat);
            Box(g, "Lift_Post_N", B(-11.6f, -9f, 1.5f, 6f, 114f, 114.4f), machineMat);
            Box(g, "Lift_Top", B(-12f, -9f, 6f, 6.4f, 107.6f, 114.4f), machineMat);
            Neon(g, "Lift_Pad", B(-11.5f, -9f, 1.5f, 1.53f, 108f, 114f), neonCyanMat);
            Neon(g, "Lift_Strip_S", B(-9.04f, -9f, 1.6f, 5.9f, 107.75f, 107.85f), neonCyanMat);
            Neon(g, "Lift_Strip_N", B(-9.04f, -9f, 1.6f, 5.9f, 114.15f, 114.25f), neonCyanMat);
            Sign(g, "Sign_Extract", new Vector3(-8.95f, 6.9f, 111f), Vector3.right, 0.8f, "EXTRACT", Cyan, 4f);
            // Off the room's centre line: the two columns would stand in front of them.
            Sign(g, "Sign_S", new Vector3(-2f, 7f, 96.1f), Vector3.forward, 0.9f, "COMMAND CORE", Magenta);
            Sign(g, "Sign_N", new Vector3(-2f, 7f, 125.9f), Vector3.back, 0.7f, "DEFENSE GRID ONLINE", Cyan);
            Trusses(g, "Trusses_E", -12f, 18f, 96f, 126f, 10f, 100f, 104f, 118f, 122f);
            PipeRun(g, "Pipe_S", new Vector3(-12f, 6f, 96.3f), new Vector3(18f, 6f, 96.3f), 0.18f, pipeMat);
            PipeRun(g, "Pipe_N", new Vector3(-12f, 6f, 125.7f), new Vector3(18f, 6f, 125.7f), 0.18f, pipeMat);
            Gate(g, "Gate_E_E", false, 18f, -1f, 108f, 114f, 5f, "COMMAND CORE", Magenta);
            // ---- tactics: entry screen; a ramp up to the top of the south server wall (y 4.5) — overlook, and a jump down onto
            // the platform guards from the flank. Cover in front of the door and on both sides of the platform ramp.
            GlassScreen(g, "Screen_E_Entry", new Vector3(15.3f, 0f, 111f), 90f, 5f);
            Ramp(g, "RackTop_Ramp", new Vector3(9.6f, 0f, 96.9f), new Vector3(3.9f, 4.5f, 96.9f), 1.7f, catwalkMat);
            // From the rack top a flank walkway runs out over the platform: the drop onto the goal guards.
            Box(g, "Flank_Walk_Link", B(-10f, -8f, 4.2f, 4.5f, 96f, 97.5f), catwalkMat);
            Box(g, "Flank_Walk", B(-10f, -8.2f, 4.2f, 4.5f, 97.5f, 106.6f), catwalkMat);
            Railing(g, "Flank_Walk_Rail", B(-10f, -9.92f, 4.5f, 5.5f, 97.5f, 106.6f));
            Neon(g, "Flank_Walk_DropEdge", B(-8.24f, -8.2f, 4.16f, 4.2f, 103f, 106.6f), neonCyanMat);
            Box(g, "Flank_Walk_Post", B(-9.3f, -9f, 1.5f, 4.2f, 106.2f, 106.5f), frameMat);
            StandbyBay(g, "StandbyBay_E_S", new Vector3(15f, 0f, 101f), 0f);
            StandbyBay(g, "StandbyBay_E_N", new Vector3(15f, 0f, 121f), 0f);
            Barrier(g, "Barrier_E1", new Vector3(11.5f, 0f, 109f), 90f);
            Barrier(g, "Barrier_E2", new Vector3(11.5f, 0f, 113.2f), 90f);
            MachineBlock(g, "Machine_E_S", new Vector3(-0.5f, 0f, 107.2f), 90f);
            MachineBlock(g, "Machine_E_N", new Vector3(-0.5f, 0f, 114.8f), 90f);
            Column(g, "Column_E_S", new Vector3(6f, 0f, 102.5f), 10f);
            Column(g, "Column_E_N", new Vector3(6f, 0f, 119.5f), 10f);
            MachineBlock(g, "Machine_E_SE", new Vector3(10.5f, 0f, 98.7f), 180f);
            MachineBlock(g, "Machine_E_NE", new Vector3(10.5f, 0f, 123.3f), 0f);
            CrateStack(g, "CrateStack_E", new Vector3(6f, 0f, 122.8f), 0f);
            FloorSign(g, "Floor_E_Core", new Vector3(13.2f, 0.02f, 111f), 270f, 1f, "COMMAND", Magenta);
            Conduits(g, "Conduits_E_E_S", false, 18f, -1f, 98f, 106f, 4f, 5.5f);
            Conduits(g, "Conduits_E_E_N", false, 18f, -1f, 116f, 124f, 4f, 5.5f);

            HangingLamp(g, "E_South", new Vector3(0f, 8f, 104f), 10f, 20f, 6f, true);
            HangingLamp(g, "E_North", new Vector3(0f, 8f, 118f), 10f, 20f, 6f, false);
            PointLight("E_Core_E", new Vector3(10.5f, 5f, 111f), Magenta, 14f, 8f);
            PointLight("E_Core_W", new Vector3(1.5f, 5f, 111f), Magenta, 12f, 5f);
            PointLight("E_Goal", new Vector3(-9f, 4.5f, 111f), Cyan, 12f, 8f);

            Enemy("E1", EnemyKind.Android, new Vector3(12f, 0f, 105f), 60f);
            Enemy("E2", EnemyKind.Android, new Vector3(12f, 0f, 117f), 120f);
            Enemy("E3", EnemyKind.Turret, new Vector3(2.5f, 0f, 105.5f), 90f);
            Enemy("E4", EnemyKind.Android, new Vector3(-6f, 1.5f, 108f), 90f);
            Enemy("E5", EnemyKind.Android, new Vector3(-6f, 1.5f, 114f), 90f);
            Enemy("E6", EnemyKind.GunDrone, new Vector3(-1f, 0f, 111f), 90f);
            GoalMarker(new Vector3(-10.25f, 1.5f, 111f));
        }

        // ---------------------------------------------------------------- markers, lights, post, probes

        private enum EnemyKind { Android, Turret, GunDrone }

        /// <summary>
        /// Places one enemy under the non-static <c>Enemies</c> root. Android = the security robot prefab (rig, animator, shooter
        /// behaviour; owned by the enemy work). Turret and gun drone are models with a collider only — no behaviour yet.
        /// </summary>
        private static void Enemy(string id, EnemyKind kind, Vector3 position, float yaw)
        {
            position = W(position);
            var rotation = Quaternion.Euler(0f, yaw, 0f);
            switch (kind)
            {
                case EnemyKind.Android:
                {
                    var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(EnemyAndroidPrefabPath);
                    if (prefab == null) throw new System.InvalidOperationException("Missing enemy prefab " + EnemyAndroidPrefabPath);
                    var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, enemyGroup);
                    go.name = $"Enemy_Android_{id}";
                    go.transform.SetPositionAndRotation(position, rotation);
                    // Instance override only (the prefab keeps AlwaysAnimate): state machines keep running off-screen, bones are not posed.
                    foreach (var animator in go.GetComponentsInChildren<Animator>()) animator.cullingMode = AnimatorCullingMode.CullUpdateTransforms;
                    break;
                }
                case EnemyKind.Turret:
                {
                    var root = RootAt(enemyGroup, $"Enemy_Turret_{id}", position, yaw);
                    Collide(root, new Vector3(0f, 0.85f, 0f), new Vector3(1.3f, 1.7f, 1.3f));
                    PropModel(root, "turret", Vector3.zero, new Vector3(0f, 1.7f, 0f));
                    break;
                }
                case EnemyKind.GunDrone:
                {
                    var root = RootAt(enemyGroup, $"Enemy_GunDrone_{id}", position + Vector3.up * 2.8f, yaw);
                    var sphere = root.AddComponent<SphereCollider>();
                    sphere.radius = 0.7f;
                    PropModel(root, "gundrone", new Vector3(0f, -0.45f, 0f), new Vector3(0f, 0f, 1.5f));
                    break;
                }
            }
        }

        private static void GoalMarker(Vector3 position)
        {
            Visual(markerGroup, PrimitiveType.Cylinder, "Goal", W(position) + Vector3.up * 2.2f, new Vector3(0.8f, 2.2f, 0.8f), goalMat);
        }

        /// <summary>Baked fill light at a design-space position; the range grows with the layout scale.</summary>
        private static void PointLight(string name, Vector3 position, Color color, float range, float intensity) =>
            PointLightAt(name, W(position), color, range * K, intensity);

        private static void PointLightAt(string name, Vector3 worldPosition, Color color, float range, float intensity)
        {
            var light = new GameObject("Light_" + name).AddComponent<Light>();
            light.transform.SetParent(lightGroup, false);
            light.transform.position = worldPosition;
            light.type = LightType.Point;
            light.lightmapBakeType = LightmapBakeType.Baked; // coloured fill: free at runtime
            light.color = color;
            light.range = range;
            light.intensity = intensity * 3f; // authored values are relative; scaled for the dark PBR albedo
            light.shadows = LightShadows.None;
        }

        /// <summary>
        /// PC render pipeline, tuned for integrated GPUs: Forward+, shadows for the few real-time spots, no opaque-texture copy,
        /// medium soft shadows, and a half-resolution depth-only SSAO (the stock depth-normals SSAO re-renders the scene and was
        /// the largest single frame cost). Shared project assets.
        /// </summary>
        private static void ConfigurePipeline()
        {
            if (GraphicsSettings.currentRenderPipeline is not UniversalRenderPipelineAsset rp) return;
            var so = new SerializedObject(rp);
            so.FindProperty("m_AdditionalLightShadowsSupported").boolValue = true;
            so.FindProperty("m_AdditionalLightsShadowmapResolution").intValue = 2048;
            so.FindProperty("m_RequireOpaqueTexture").boolValue = false;
            so.FindProperty("m_SoftShadowQuality").intValue = 2; // medium
            so.FindProperty("m_ShadowDistance").floatValue = 45f;
            var rendererList = so.FindProperty("m_RendererDataList");
            so.ApplyModifiedPropertiesWithoutUndo();
            if (rendererList.arraySize > 0 && rendererList.GetArrayElementAtIndex(0).objectReferenceValue is ScriptableRendererData data)
            {
                var rso = new SerializedObject(data);
                var mode = rso.FindProperty("m_RenderingMode");
                if (mode != null)
                {
                    mode.intValue = (int)RenderingMode.ForwardPlus;
                    rso.ApplyModifiedPropertiesWithoutUndo();
                }
                foreach (var feature in data.rendererFeatures)
                {
                    if (feature == null || !feature.name.Contains("AmbientOcclusion")) continue;
                    var fso = new SerializedObject(feature);
                    fso.FindProperty("m_Settings.Source").intValue = 0;        // depth (no depth-normals prepass)
                    fso.FindProperty("m_Settings.NormalSamples").intValue = 0; // low
                    fso.FindProperty("m_Settings.Downsample").boolValue = true;
                    fso.FindProperty("m_Settings.AfterOpaque").boolValue = true;
                    fso.FindProperty("m_Settings.Samples").intValue = 2;       // low
                    fso.FindProperty("m_Settings.BlurQuality").intValue = 1;   // medium
                    fso.FindProperty("m_Settings.Intensity").floatValue = 0.7f;
                    fso.FindProperty("m_Settings.Radius").floatValue = 0.45f;
                    fso.FindProperty("m_Settings.Falloff").floatValue = 60f;
                    fso.ApplyModifiedPropertiesWithoutUndo();
                }
            }
        }

        private static void BuildPostProcessing()
        {
            AssetDatabase.DeleteAsset(PostProfilePath);
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(profile, PostProfilePath);
            T Add<T>() where T : VolumeComponent
            {
                var c = profile.Add<T>(true);
                c.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                AssetDatabase.AddObjectToAsset(c, profile);
                return c;
            }
            var bloom = Add<Bloom>();
            bloom.threshold.Override(1f);
            bloom.intensity.Override(0.75f);
            bloom.scatter.Override(0.72f);
            bloom.downscale.Override(BloomDownscaleMode.Quarter);
            bloom.maxIterations.Override(4);
            bloom.highQualityFiltering.Override(false);
            Add<Tonemapping>().mode.Override(TonemappingMode.ACES);
            var color = Add<ColorAdjustments>();
            color.postExposure.Override(0.9f);
            color.contrast.Override(12f);
            color.saturation.Override(8f);
            var vignette = Add<Vignette>();
            vignette.intensity.Override(0.28f);
            vignette.smoothness.Override(0.4f);
            Add<WhiteBalance>().temperature.Override(-6f);
            Add<ChromaticAberration>().intensity.Override(0.05f);
            EditorUtility.SetDirty(profile);

            var volume = new GameObject("Post Volume").AddComponent<Volume>();
            volume.isGlobal = true;
            volume.sharedProfile = profile;
        }

        private static void BuildReflectionProbes()
        {
            var probes = new GameObject("Reflection Probes").transform;
            void Probe(string name, Bounds b)
            {
                var probe = new GameObject("Probe_" + name).AddComponent<ReflectionProbe>();
                probe.transform.SetParent(probes, false);
                probe.transform.position = b.center;
                probe.size = b.size;
                probe.mode = ReflectionProbeMode.Baked;
                probe.resolution = 256;
                probe.boxProjection = true;
                probe.hdr = true;
                probe.intensity = 1f;
                probe.clearFlags = ReflectionProbeClearFlags.SolidColor;
                probe.backgroundColor = Color.black;
            }
            Probe("A", B(-10f, 10f, 0f, 8f, 0f, 31f));
            Probe("B", B(-18f, 18f, 0f, 12f, 32f, 76f));
            Probe("C", B(18.5f, 54f, -5f, 14f, 52f, 89f));
            Probe("D", B(26f, 56f, 0f, 12f, 90f, 122f));
            Probe("E", B(-12f, 25.5f, 0f, 10f, 96f, 126f));
        }

        // ---------------------------------------------------------------- mesh store

        private static float UvScale(Material mat) => matInfo.TryGetValue(mat, out var i) ? i.uv : 1f;
        private static float Chamfer(Material mat) => matInfo.TryGetValue(mat, out var i) ? i.chamfer : 0.02f;

        private static void StoreMesh(Mesh mesh)
        {
            if (!meshAssetCreated)
            {
                AssetDatabase.CreateAsset(mesh, MeshAssetPath);
                meshAssetCreated = true;
            }
            else
            {
                AssetDatabase.AddObjectToAsset(mesh, MeshAssetPath);
            }
        }

        private static Mesh Stored(string key, System.Func<Mesh> make)
        {
            if (storedMeshes.TryGetValue(key, out var mesh)) return mesh;
            mesh = make();
            mesh.name = key;
            StoreMesh(mesh);
            storedMeshes[key] = mesh;
            return mesh;
        }

        private static Mesh Temp(string key, System.Func<Mesh> make)
        {
            if (tempMeshes.TryGetValue(key, out var mesh)) return mesh;
            mesh = make();
            tempMeshes[key] = mesh;
            return mesh;
        }

        private static string V(Vector3 v) => $"{v.x:F3},{v.y:F3},{v.z:F3}";

        private static Mesh StoredBox(Vector3 size, float chamfer, float uv, Vector3 uvOrigin) =>
            Stored($"Box|{V(size)}|{chamfer:F3}|{uv:F3}|{V(uvOrigin)}", () => FactoryMeshGen.ChamferBox(size, chamfer, uv, uvOrigin));

        private static Mesh StoredCylinder(float radius, float height, int segments) =>
            Stored($"Cyl|{radius:F3}|{height:F3}|{segments}", () => FactoryMeshGen.Cylinder(radius, height, segments, 0f, 1f));

        private static Mesh StoredQuad(float width, float height) =>
            Stored($"Quad|{width:F3}|{height:F3}", () => FactoryMeshGen.Quad(width, height, 1f, 1f));

        private static Mesh StoredLightCone() => Stored("LightCone", () => FactoryMeshGen.LightCone(0.45f, 3.2f, 6f, 24));

        private static Mesh TempBox(Vector3 size, float chamfer, float uv) =>
            Temp($"Box|{V(size)}|{chamfer:F3}|{uv:F3}", () => FactoryMeshGen.ChamferBox(size, chamfer, uv, Vector3.zero));

        private static Mesh TempCylinder(float radius, float height, int segments, float bevel, float uv) =>
            Temp($"Cyl|{radius:F3}|{height:F3}|{segments}|{bevel:F3}|{uv:F3}", () => FactoryMeshGen.Cylinder(radius, height, segments, bevel, uv));

        private static Mesh TempQuad(float width, float height, float uRepeat, float vRepeat) =>
            Temp($"Quad|{width:F3}|{height:F3}|{uRepeat:F3}|{vRepeat:F3}", () => FactoryMeshGen.Quad(width, height, uRepeat, vRepeat));

        // ---------------------------------------------------------------- geometry helpers

        /// <summary>Axis-aligned bounds from design-space extents (x and z scaled by <see cref="K"/>, y in metres).</summary>
        private static Bounds B(float x0, float x1, float y0, float y1, float z0, float z1)
        {
            var b = new Bounds();
            b.SetMinMax(new Vector3(x0 * K, y0, z0 * K), new Vector3(x1 * K, y1, z1 * K));
            return b;
        }

        private static Transform Group(Transform parent, string name)
        {
            var t = new GameObject(name).transform;
            t.SetParent(parent, false);
            return t;
        }

        /// <summary>Axis-aligned structural box: chamfered mesh with world-space UVs (textures line up across neighbours) + box collider.</summary>
        private static GameObject Box(Transform parent, string name, Bounds b, Material mat)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.position = b.center;
            go.AddComponent<MeshFilter>().sharedMesh = StoredBox(b.size, Chamfer(mat), UvScale(mat), b.center);
            go.AddComponent<MeshRenderer>().sharedMaterial = mat;
            go.AddComponent<BoxCollider>().size = b.size;
            return go;
        }

        /// <summary>Box standing on <paramref name="basePosition"/> (bottom centre), rotated around y.</summary>
        private static void Prop(Transform parent, string name, Vector3 basePosition, Vector3 size, float yaw, Material mat)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(W(basePosition) + Vector3.up * (size.y * 0.5f), Quaternion.Euler(0f, yaw, 0f));
            go.AddComponent<MeshFilter>().sharedMesh = StoredBox(size, Chamfer(mat), UvScale(mat), Vector3.zero);
            go.AddComponent<MeshRenderer>().sharedMaterial = mat;
            go.AddComponent<BoxCollider>().size = size;
        }

        /// <summary>Walkable slab from the low point to the high point (both on the top surface, centre line).</summary>
        private static void Ramp(Transform parent, string name, Vector3 low, Vector3 high, float width, Material mat)
        {
            const float thickness = 0.3f;
            low = W(low);
            high = W(high);
            Vector3 dir = high - low;
            var rotation = Quaternion.LookRotation(dir.normalized, Vector3.up);
            var size = new Vector3(width, thickness, dir.magnitude);
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation((low + high) * 0.5f - rotation * Vector3.up * (thickness * 0.5f), rotation);
            go.AddComponent<MeshFilter>().sharedMesh = StoredBox(size, Chamfer(mat), UvScale(mat), Vector3.zero);
            go.AddComponent<MeshRenderer>().sharedMaterial = mat;
            go.AddComponent<BoxCollider>().size = size;
        }

        private static void Cyl(Transform parent, string name, Vector3 basePosition, float radius, float height, Material mat, int segments, bool collider = true)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.position = W(basePosition);
            go.AddComponent<MeshFilter>().sharedMesh = Stored($"CylV|{radius:F3}|{height:F3}|{segments}|{UvScale(mat):F3}",
                () => FactoryMeshGen.Cylinder(radius, height, segments, Mathf.Min(0.05f, height * 0.2f), UvScale(mat)));
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = mat;
            if (collider) go.AddComponent<MeshCollider>().sharedMesh = StoredCylinder(radius, height, 16);
        }

        /// <summary>Emissive strip or panel: renderer only, no collider, no shadow.</summary>
        private static void Neon(Transform parent, string name, Bounds b, Material mat)
        {
            var go = Box(parent, name, b, mat);
            Object.DestroyImmediate(go.GetComponent<Collider>());
            go.GetComponent<Renderer>().shadowCastingMode = ShadowCastingMode.Off;
        }

        /// <summary>Painted floor marking: thin slab just above the floor, no collider.</summary>
        private static void FloorLine(Transform parent, string name, Bounds b, Material mat) => Neon(parent, name, b, mat);

        /// <summary>Wall running along x (thickness z0..z1) with a door opening d0..d1 up to doorHeight above y 0.</summary>
        private static void WallAlongX(Transform parent, string name, float z0, float z1, float xa, float xb, float yBase, float yTop, float d0, float d1, float doorHeight)
        {
            Box(parent, name + "_A", B(xa, d0, yBase, yTop, z0, z1), wallMat);
            Box(parent, name + "_B", B(d1, xb, yBase, yTop, z0, z1), wallMat);
            Box(parent, name + "_Lintel", B(d0, d1, doorHeight, yTop, z0, z1), wallMat);
            if (yBase < 0f) Box(parent, name + "_Sill", B(d0, d1, yBase, 0f, z0, z1), wallMat);
        }

        /// <summary>Wall running along z (thickness x0..x1) with a door opening d0..d1 up to doorHeight above y 0.</summary>
        private static void WallAlongZ(Transform parent, string name, float x0, float x1, float za, float zb, float yBase, float yTop, float d0, float d1, float doorHeight)
        {
            Box(parent, name + "_A", B(x0, x1, yBase, yTop, za, d0), wallMat);
            Box(parent, name + "_B", B(x0, x1, yBase, yTop, d1, zb), wallMat);
            Box(parent, name + "_Lintel", B(x0, x1, doorHeight, yTop, d0, d1), wallMat);
            if (yBase < 0f) Box(parent, name + "_Sill", B(x0, x1, yBase, 0f, d0, d1), wallMat);
        }

        /// <summary>Renderer-only primitive (collider removed); used for design markers.</summary>
        private static GameObject Visual(Transform parent, PrimitiveType type, string name, Vector3 localPosition, Vector3 localScale, Material mat)
        {
            var go = GameObject.CreatePrimitive(type);
            go.name = name;
            Object.DestroyImmediate(go.GetComponent<Collider>());
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPosition;
            go.transform.localScale = localScale;
            var renderer = go.GetComponent<Renderer>();
            renderer.sharedMaterial = mat;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            return go;
        }

        // ---------------------------------------------------------------- textures & materials

        private static void BuildTextures()
        {
            FactoryTextureGen.Queue("Grate", 256, 3f, FactoryTextureGen.Grate, false);
            FactoryTextureGen.Queue("Slats", 512, 4f, FactoryTextureGen.Slats, false);
            FactoryTextureGen.Queue("Hazard", 256, 1f, FactoryTextureGen.Hazard, false);
            FactoryTextureGen.Queue("Screen", 512, 0f, FactoryTextureGen.Screen, true);
            FactoryTextureGen.Queue("Molten", 512, 0f, FactoryTextureGen.MoltenNoise, false, false);
            FactoryTextureGen.QueueGradient();
            FactoryTextureGen.Flush();
        }

        private static void BuildMaterials()
        {
            BuildPropAssets();
            var floor = ExternalSet(FactoryTextureGen.Dir + "/ScanFloor", 2048, 2048);
            var wall = ExternalSet(FactoryTextureGen.Dir + "/ScanWall", 2048, 2048);
            var steel = ExternalSet(FactoryTextureGen.Dir + "/ScanSteel", 1024, 1024);
            var grate = FactoryTextureGen.Load("Grate");
            var slats = FactoryTextureGen.Load("Slats");
            var hazard = FactoryTextureGen.Load("Hazard");
            var screen = FactoryTextureGen.Load("Screen");

            // Scanned-look tiling sets (4 m tiles for the building shell, 2 m for steel).
            floorMat = Pbr("Fac_Floor", floor, new Color(1f, 1f, 1f), 0.25f, 0.02f);
            wallMat = Pbr("Fac_Wall", wall, new Color(0.8f, 0.82f, 0.85f), 0.25f, 0.04f);
            panelMat = Pbr("Fac_Panel", wall, new Color(0.42f, 0.45f, 0.5f), 0.5f, 0.03f);
            // Painted cladding, not bare steel: a metallic roof has no diffuse term and stays black under baked light.
            roofMat = Pbr("Fac_Roof", wall, new Color(0.5f, 0.52f, 0.56f), 0.25f, 0.02f);
            metalMat = Pbr("Fac_Metal", steel, new Color(0.95f, 0.97f, 1f), 0.5f, 0.02f);
            machineMat = Pbr("Fac_Machine", steel, new Color(0.36f, 0.4f, 0.44f), 0.5f, 0.05f);
            ductMat = Pbr("Fac_Duct", steel, new Color(0.7f, 0.72f, 0.75f), 0.5f, 0.03f);
            tankMat = Pbr("Fac_Tank", steel, new Color(0.62f, 0.66f, 0.68f), 0.5f, 0.03f);
            podMat = Pbr("Fac_Pod", steel, new Color(0.9f, 0.86f, 0.76f), 0.5f, 0.05f);
            armMat = Pbr("Fac_Arm", steel, new Color(1f, 0.5f, 0.12f), 0.5f, 0.04f);
            catwalkMat = Pbr("Fac_Catwalk", grate, new Color(0.8f, 0.85f, 0.9f), 1f, 0.02f);
            hazardMat = Pbr("Fac_Hazard", hazard, Color.white, 1f, 0.02f);
            shutterMat = Pbr("Fac_Shutter", slats, new Color(0.45f, 0.5f, 0.55f), 1f, 0.01f);
            // The container model is painted pale grey; the variants are tints of the same textures.
            containerRedMat = PropTint("container", "Red", new Color(0.85f, 0.32f, 0.25f));
            containerTealMat = PropTint("container", "Teal", new Color(0.3f, 0.7f, 0.72f));
            containerGreyMat = propMats["container"];
            screenMat = Pbr("Fac_Screen", screen, Color.white, 1f, 0f, new Color(2.2f, 2.2f, 2.2f));

            rubberMat = Plain("Fac_Rubber", new Color(0.035f, 0.035f, 0.04f), 0f, 0.35f, 0.01f);
            frameMat = Plain("Fac_Frame", new Color(0.09f, 0.1f, 0.12f), 0.8f, 0.55f, 0.03f);
            railMat = Plain("Fac_Rail", new Color(0.85f, 0.6f, 0.05f), 0.4f, 0.5f, 0.01f);
            pipeMat = Plain("Fac_Pipe", new Color(0.55f, 0.33f, 0.18f), 0.9f, 0.6f, 0f);
            paintYellowMat = Plain("Fac_PaintYellow", new Color(0.8f, 0.6f, 0.05f), 0f, 0.45f, 0f);
            glassMat = Plain("Fac_Glass", new Color(0.5f, 0.8f, 0.88f, 0.09f), 0f, 0.95f, 0f);
            MakeTransparent(glassMat);

            neonCyanMat = Plain("Fac_NeonCyan", new Color(0f, 0.05f, 0.06f), 0f, 0.5f, 0f, new Color(0.3f, 3.6f, 4.2f));
            neonMagentaMat = Plain("Fac_NeonMagenta", new Color(0.06f, 0f, 0.04f), 0f, 0.5f, 0f, new Color(4.2f, 0.35f, 2.6f));
            neonYellowMat = Plain("Fac_NeonYellow", new Color(0.06f, 0.05f, 0f), 0f, 0.5f, 0f, new Color(3.8f, 2.6f, 0.2f));
            // Kept low and red-heavy: ACES pushes bright orange toward yellow.
            neonOrangeMat = Plain("Fac_NeonOrange", new Color(0.06f, 0.02f, 0f), 0f, 0.5f, 0f, new Color(2.2f, 0.32f, 0.015f));
            neonWhiteMat = Plain("Fac_NeonWhite", new Color(0.1f, 0.1f, 0.1f), 0f, 0.5f, 0f, new Color(4f, 4.4f, 5f));
            // Markers are design aids: bright enough to find, below the bloom threshold.
            goalMat = Plain("Fac_MarkerGoal", new Color(0f, 0.08f, 0.1f), 0f, 0.3f, 0f, new Color(0.3f, 1.6f, 1.9f));

            moltenMat = SaveMaterial("Fac_Molten", Shader.Find("Factory/Molten"));
            moltenMat.SetTexture("_MainTex", FactoryTextureGen.Load("Molten").albedo);
            moltenMat.SetColor("_Hot", new Color(4.5f, 0.9f, 0.05f));
            moltenMat.SetColor("_Dark", new Color(0.1f, 0.012f, 0f));
            matInfo[moltenMat] = (0.08f, 0f);
            EditorUtility.SetDirty(moltenMat);

            var gradient = AssetDatabase.LoadAssetAtPath<Texture2D>(FactoryTextureGen.QueueGradient());
            coneMat = HoloMaterial("Fac_LightCone", gradient, new Color(0.022f, 0.027f, 0.035f), 0f, 0f);
        }

        private static Material SaveMaterial(string name, Shader shader)
        {
            if (shader == null) throw new System.InvalidOperationException("Shader missing for material " + name);
            string path = $"{MaterialDir}/{name}.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat == null)
            {
                mat = new Material(shader);
                AssetDatabase.CreateAsset(mat, path);
            }
            mat.shader = shader;
            return mat;
        }

        private static Material Lit(string name, Color color, float metallic, float smoothness, Color? emission)
        {
            var mat = SaveMaterial(name, Shader.Find("Universal Render Pipeline/Lit"));
            mat.SetColor("_BaseColor", color);
            mat.SetFloat("_Metallic", metallic);
            mat.SetFloat("_Smoothness", smoothness);
            mat.SetTexture("_BaseMap", null);
            mat.SetTexture("_BumpMap", null);
            mat.SetTexture("_MetallicGlossMap", null);
            mat.SetTexture("_OcclusionMap", null);
            mat.SetTexture("_EmissionMap", null);
            mat.DisableKeyword("_NORMALMAP");
            mat.DisableKeyword("_METALLICSPECGLOSSMAP");
            // Opaque defaults (a previous build may have left the asset transparent).
            mat.SetFloat("_Surface", 0f);
            mat.SetFloat("_SrcBlend", (float)BlendMode.One);
            mat.SetFloat("_DstBlend", (float)BlendMode.Zero);
            mat.SetFloat("_ZWrite", 1f);
            mat.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.SetOverrideTag("RenderType", "Opaque");
            mat.renderQueue = -1;
            if (emission.HasValue)
            {
                mat.EnableKeyword("_EMISSION");
                mat.SetColor("_EmissionColor", emission.Value);
                mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive;
            }
            else
            {
                mat.DisableKeyword("_EMISSION");
                mat.SetColor("_EmissionColor", Color.black);
                mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.EmissiveIsBlack;
            }
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Material Plain(string name, Color color, float metallic, float smoothness, float chamfer, Color? emission = null)
        {
            var mat = Lit(name, color, metallic, smoothness, emission);
            matInfo[mat] = (1f, chamfer);
            return mat;
        }

        /// <summary>Textured PBR material. <paramref name="uv"/> = texture tiles per metre; smoothness comes from the mask alpha.</summary>
        private static Material Pbr(string name, FactoryTextureGen.Set set, Color tint, float uv, float chamfer, Color? emission = null)
        {
            var mat = Lit(name, tint, 1f, 1f, emission);
            mat.SetTexture("_BaseMap", set.albedo);
            if (set.normal != null)
            {
                mat.SetTexture("_BumpMap", set.normal);
                mat.SetFloat("_BumpScale", 1f);
                mat.EnableKeyword("_NORMALMAP");
            }
            if (set.mask != null)
            {
                mat.SetTexture("_MetallicGlossMap", set.mask);
                mat.SetFloat("_SmoothnessTextureChannel", 0f);
                mat.EnableKeyword("_METALLICSPECGLOSSMAP");
            }
            if (emission.HasValue && set.emission != null) mat.SetTexture("_EmissionMap", set.emission);
            matInfo[mat] = (uv, chamfer);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void MakeTransparent(Material mat)
        {
            mat.SetFloat("_Surface", 1f);
            mat.SetFloat("_Blend", 0f);
            mat.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
            mat.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
            mat.SetFloat("_ZWrite", 0f);
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.SetOverrideTag("RenderType", "Transparent");
            mat.renderQueue = (int)RenderQueue.Transparent;
            EditorUtility.SetDirty(mat);
        }

        private static Material HoloMaterial(string name, Texture2D texture, Color hdrColor, float scan, float flicker)
        {
            var mat = SaveMaterial(name, Shader.Find("Factory/Holo"));
            mat.SetTexture("_MainTex", texture);
            mat.SetColor("_Color", hdrColor);
            mat.SetFloat("_Scan", scan);
            mat.SetFloat("_Flicker", flicker);
            matInfo[mat] = (1f, 0f);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path)) return;
            int slash = path.LastIndexOf('/');
            AssetDatabase.CreateFolder(path.Substring(0, slash), path.Substring(slash + 1));
        }
    }
}
