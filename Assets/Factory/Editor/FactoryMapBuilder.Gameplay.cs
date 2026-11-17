using System.Collections.Generic;
using CyberTutorial;
using CyberTutorial.EditorTools;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace CyberFactory.EditorTools
{
    /// <summary>
    /// Playable layer of the factory map: player rig, HUD, one checkpoint per room (behind each entry screen), the molten-pit
    /// kill volume, the lift exit and the run flow. None of it is static, so it can be rebuilt without re-baking the lighting.
    /// </summary>
    public static partial class FactoryMapBuilder
    {
        private const string GameplayRootName = "Gameplay";
        // Design-space spawn points: the start, then 0.9–1 m behind the armoured glass of each room's entry screen.
        private static readonly (string name, string label, Vector3 spawn, float yaw)[] CheckpointSpots =
        {
            ("CP0_Dock", "자재 반입 도크", new Vector3(0f, 0f, 3f), 0f),
            ("CP1_Assembly", "안드로이드 조립 라인", new Vector3(0f, 0f, 34.4f), 0f),
            ("CP2_Foundry", "포신 주조장", new Vector3(23.6f, 0f, 67f), 90f),
            ("CP3_Arsenal", "병기고", new Vector3(41f, 0f, 92.3f), 0f),
            ("CP4_Core", "지휘 코어", new Vector3(16.3f, 0f, 111f), 270f),
        };

        [MenuItem("Tools/Factory/Rebuild Player and Gameplay")]
        public static void RebuildGameplay()
        {
            var scene = EditorSceneManager.GetActiveScene();
            if (scene.path != ScenePath) throw new System.InvalidOperationException("Open " + ScenePath + " first.");
            BuildGameplay();
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
        }

        private static void BuildGameplay()
        {
            foreach (string old in new[] { "Player", "HUD", "TutorialFlow", GameplayRootName, "Preview Camera", "PlayerStart" })
            {
                var go = GameObject.Find(old);
                if (go != null) Object.DestroyImmediate(go);
            }

            var rig = GameplayRigBuilder.BuildPlayer(W(CheckpointSpots[0].spawn) + Vector3.up * 0.05f, CheckpointSpots[0].yaw);
            var cam = rig.WorldCamera;
            cam.farClipPlane = 160f; // fog ends at 110 m
            cam.allowHDR = true;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.01f, 0.015f, 0.025f);
            var camData = cam.GetUniversalAdditionalCameraData();
            camData.renderPostProcessing = true;
            camData.antialiasing = AntialiasingMode.FastApproximateAntialiasing; // SMAA's three full-screen passes are too dear on integrated GPUs
            // The arm is drawn by the overlay camera, which ends the stack: post-processing has to be on there as well.
            var armData = rig.ViewmodelCamera.GetUniversalAdditionalCameraData();
            armData.renderPostProcessing = true;
            armData.antialiasing = AntialiasingMode.FastApproximateAntialiasing;

            var warmup = new SerializedObject(cam.gameObject.AddComponent<FactoryWarmup>());
            var points = warmup.FindProperty("viewPoints");
            var roomCentres = new[]
            {
                new Vector3(0f, 3f, 12f), new Vector3(0f, 4f, 54f), new Vector3(38f, 4f, 68f), new Vector3(41f, 4f, 106f), new Vector3(3f, 4f, 111f),
                new Vector3(0f, 2f, 28f), new Vector3(20f, 2f, 67f), new Vector3(41f, 2f, 87f), new Vector3(22f, 2f, 111f),
            };
            points.arraySize = roomCentres.Length;
            for (int i = 0; i < roomCentres.Length; i++) points.GetArrayElementAtIndex(i).vector3Value = W(roomCentres[i]);
            warmup.ApplyModifiedPropertiesWithoutUndo();

            var hud = GameplayRigBuilder.BuildHud(rig);

            var root = new GameObject(GameplayRootName).transform;
            var checkpoints = new List<Checkpoint>();
            for (int i = 0; i < CheckpointSpots.Length; i++)
            {
                var (name, label, spawn, yaw) = CheckpointSpots[i];
                checkpoints.Add(GameplayRigBuilder.BuildBoxCheckpoint(root, name, i, label, W(spawn) + Vector3.up * 0.05f, yaw, new Vector3(4.5f, 3.5f, 4.5f)));
            }

            GameplayRigBuilder.BuildZone(root, "Hint_Controls", TutorialZoneKind.Hint, B(-5f, 5f, 0f, 3f, 0.5f, 7f),
                "WASD 이동 · Shift 달리기 · G 걷기 전환 · Space 점프(공중 1회 더) · Ctrl 대시 · 벽을 향해 달리며 점프하면 벽타기\n좌클릭 3단 베기 · 우클릭 누르고 있기 가드 · 가드 중 좌클릭 내려찍기 · Q 왼손 단검");
            // Molten pit: the trigger top is 1.8 m below the ledges, so standing on a ledge or pillar never touches it.
            GameplayRigBuilder.BuildZone(root, "KillFall_MoltenPit", TutorialZoneKind.KillFall, B(21.5f, 54.5f, -5f, -1.8f, 51.5f, 84.5f), null);
            GameplayRigBuilder.BuildZone(root, "Exit_Lift", TutorialZoneKind.Exit, B(-11.5f, -9.2f, 1.5f, 4.5f, 108.2f, 113.8f), null);

            // Respawning at a room's checkpoint resets that room's androids and every later room's.
            foreach (var shooter in Object.FindObjectsByType<EnemyShooter>(FindObjectsSortMode.None))
            {
                int room = shooter.name.Length > 0 ? shooter.name[shooter.name.LastIndexOf('_') + 1] - 'A' : -1;
                if (room < 0 || room >= CheckpointSpots.Length) throw new System.InvalidOperationException("Enemy name without a room letter: " + shooter.name);
                var so = new SerializedObject(shooter);
                so.FindProperty("section").intValue = room;
                so.ApplyModifiedPropertiesWithoutUndo();
            }

            GameplayRigBuilder.BuildFlow(rig, hud, checkpoints).transform.SetParent(root, false);
        }
    }
}
