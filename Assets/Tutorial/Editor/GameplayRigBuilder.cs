using CyberArm;
using CyberTutorial;
using UnityEditor;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;

namespace CyberTutorial.EditorTools
{
    /// <summary>
    /// Builds the playable rig shared by every map: the player (CharacterController, CyberArm first-person viewmodel with a
    /// mirrored left arm for the knife throw, base + overlay cameras), the HUD, checkpoints and trigger zones.
    /// Layout follows the CyberArm README §7 (Assets/CyberArm, same for Assets/CyberArm_v08b): the arm rig is authored in player space with the eye 1.6 m above its origin,
    /// so it hangs 1.6 m below the pitch pivot and the cameras ride on its CAM_FP_Anim node.
    /// </summary>
    public static class GameplayRigBuilder
    {
        private const string InputActionsPath = "Assets/InputSystem_Actions.inputactions";
        // Right-arm viewmodel (Assets/CyberArm_v08b/README.md) and the left throwing arm (Assets/DaggerThrow/README.md).
        private const string ArmPrefabPath = "Assets/CyberArm_v08b/Prefabs/CyberArm_v08b_Viewmodel.prefab";
        private const string LeftArmPrefabPath = "Assets/DaggerThrow/Prefabs/LArm_v08b_Dagger.prefab";
        private const string KnifePrefabPath = "Assets/Tutorial/Prefabs/Projectile_Knife.prefab";
        private const float EyeHeight = 1.6f;
        private const float VerticalFov = 60f;

        public static int ViewmodelLayer => RequireLayer("Viewmodel");
        public static int PlayerLayer => RequireLayer("Player");

        /// <summary>Player weapon queries never see the player's own CharacterController (the camera sits inside its capsule).</summary>
        public static LayerMask WeaponMask => ~((1 << ViewmodelLayer) | (1 << LayerMask.NameToLayer("Ignore Raycast")) | (1 << PlayerLayer));

        private static int RequireLayer(string name)
        {
            int layer = LayerMask.NameToLayer(name);
            if (layer < 0) throw new System.InvalidOperationException($"Missing '{name}' layer (Project Settings > Tags and Layers).");
            return layer;
        }

        public struct PlayerRig
        {
            public PlayerMotor Motor;
            public PlayerHealth Health;
            public PlayerWeapons Weapons;
            public Camera WorldCamera;
            public Camera ViewmodelCamera;
        }

        public static PlayerRig BuildPlayer(Vector3 position, float yaw)
        {
            int viewmodelLayer = ViewmodelLayer;
            var knifePrefab = AssetDatabase.LoadAssetAtPath<GameObject>(KnifePrefabPath);
            if (knifePrefab == null) throw new System.InvalidOperationException("Missing " + KnifePrefabPath + " (Tools/Tutorial/Build Blockout Scene creates it).");

            var player = new GameObject("Player") { layer = PlayerLayer };
            player.transform.SetPositionAndRotation(position, Quaternion.Euler(0f, yaw, 0f));
            var cc = player.AddComponent<CharacterController>();
            cc.height = 1.8f;
            cc.radius = 0.35f;
            cc.center = new Vector3(0f, 0.9f, 0f);
            cc.stepOffset = 0.35f;
            cc.slopeLimit = 50f;
            cc.skinWidth = 0.04f;

            var pivot = Child(player.transform, "CameraPivot", new Vector3(0f, EyeHeight, 0f));
            var roll = Child(pivot, "CameraRoll", Vector3.zero);
            var anchor = Child(roll, "ArmAnchor", new Vector3(0f, -EyeHeight, 0f));

            var right = BuildRightArm(anchor);
            var left = BuildLeftArm(anchor);

            var camGo = new GameObject("PlayerCamera") { tag = "MainCamera" };
            camGo.transform.SetParent(Find(right.transform, "CAM_FP_Anim"), false);
            // CAM_FP_Anim imports with its own axes (forward = -X); the camera looks along the rig's +Z.
            camGo.transform.rotation = anchor.rotation;
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = VerticalFov;
            cam.nearClipPlane = 0.1f;
            cam.farClipPlane = 400f;
            cam.cullingMask = ~(1 << viewmodelLayer);
            camGo.AddComponent<AudioListener>();
            var baseData = cam.GetUniversalAdditionalCameraData();
            baseData.renderType = CameraRenderType.Base;

            var vmCamGo = new GameObject("ViewmodelCamera");
            vmCamGo.transform.SetParent(camGo.transform, false);
            var vmCam = vmCamGo.AddComponent<Camera>();
            vmCam.fieldOfView = VerticalFov;
            // README §7: the katana comes within 0.084 m of the eye (GuardHitHeavy), so the overlay keeps the authored 0.01 m.
            vmCam.nearClipPlane = 0.01f;
            vmCam.farClipPlane = 5f;
            vmCam.cullingMask = 1 << viewmodelLayer;
            var vmData = vmCam.GetUniversalAdditionalCameraData();
            vmData.renderType = CameraRenderType.Overlay;
            baseData.cameraStack.Add(vmCam);

            var motor = player.AddComponent<PlayerMotor>();
            var mso = new SerializedObject(motor);
            mso.FindProperty("actions").objectReferenceValue = AssetDatabase.LoadAssetAtPath<InputActionAsset>(InputActionsPath);
            mso.FindProperty("cameraPivot").objectReferenceValue = pivot;
            mso.FindProperty("cameraRoll").objectReferenceValue = roll;
            mso.ApplyModifiedPropertiesWithoutUndo();

            var health = player.AddComponent<PlayerHealth>();

            var viewmodel = player.AddComponent<PlayerViewmodel>();
            var vso = new SerializedObject(viewmodel);
            vso.FindProperty("motor").objectReferenceValue = motor;
            vso.FindProperty("rightArm").objectReferenceValue = right.GetComponent<Animator>();
            vso.FindProperty("leftArm").objectReferenceValue = left;
            vso.FindProperty("viewmodelCamera").objectReferenceValue = vmCamGo.transform;
            vso.ApplyModifiedPropertiesWithoutUndo();

            var weapons = player.AddComponent<PlayerWeapons>();
            var wso = new SerializedObject(weapons);
            wso.FindProperty("motor").objectReferenceValue = motor;
            wso.FindProperty("viewmodel").objectReferenceValue = viewmodel;
            wso.FindProperty("aim").objectReferenceValue = camGo.transform;
            wso.FindProperty("hitMask").intValue = WeaponMask;
            wso.FindProperty("knifePrefab").objectReferenceValue = knifePrefab.GetComponent<KnifeProjectile>();
            wso.ApplyModifiedPropertiesWithoutUndo();

            var hso = new SerializedObject(health);
            hso.FindProperty("weapons").objectReferenceValue = weapons;
            hso.ApplyModifiedPropertiesWithoutUndo();

            return new PlayerRig { Motor = motor, Health = health, Weapons = weapons, WorldCamera = cam, ViewmodelCamera = vmCam };
        }

        /// <summary>Right arm (katana; the cameras ride on its CAM_FP_Anim) under <paramref name="anchor"/>.</summary>
        private static GameObject BuildRightArm(Transform anchor)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(ArmPrefabPath);
            if (prefab == null) throw new System.InvalidOperationException("Missing " + ArmPrefabPath);
            var right = (GameObject)PrefabUtility.InstantiatePrefab(prefab, anchor);
            right.name = "Arm_Right";
            return right;
        }

        /// <summary>
        /// Left throwing arm under <paramref name="anchor"/> (same rig space as the right arm, eye 1.6 m above its origin). It carries the
        /// dagger and is hidden except while throwing.
        /// </summary>
        private static DaggerThrowArm BuildLeftArm(Transform anchor)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(LeftArmPrefabPath);
            if (prefab == null) throw new System.InvalidOperationException("Missing " + LeftArmPrefabPath + " (Tools/DaggerThrow/Import From Source).");
            var left = (GameObject)PrefabUtility.InstantiatePrefab(prefab, anchor);
            left.name = "Arm_Left";
            left.SetActive(false);
            return left.GetComponent<DaggerThrowArm>();
        }

        /// <summary>
        /// Swaps the arms of an existing player without rebuilding anything else: the left arm always becomes the current throwing arm;
        /// with <paramref name="right"/> the right arm becomes the current arm prefab and the cameras (with their components) move to its
        /// CAM_FP_Anim. Every other object, reference and override in the scene stays as it is.
        /// </summary>
        public static string ReplaceArms(PlayerViewmodel viewmodel, bool right)
        {
            var vso = new SerializedObject(viewmodel);
            var oldRight = ((Animator)vso.FindProperty("rightArm").objectReferenceValue).gameObject;
            var anchor = oldRight.transform.parent;
            var oldLeft = anchor.Find("Arm_Left");
            var report = new System.Text.StringBuilder();

            var left = BuildLeftArm(anchor);
            if (oldLeft != null)
            {
                left.transform.SetSiblingIndex(oldLeft.GetSiblingIndex());
                report.Append($"left {PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(oldLeft.gameObject)} -> {LeftArmPrefabPath}");
                Object.DestroyImmediate(oldLeft.gameObject);
            }
            vso.FindProperty("leftArm").objectReferenceValue = left;

            if (right)
            {
                var camera = Find(oldRight.transform, "PlayerCamera");
                var cameraLocalRotation = camera.localRotation;
                var newRight = BuildRightArm(anchor);
                newRight.transform.SetSiblingIndex(oldRight.transform.GetSiblingIndex());
                camera.SetParent(Find(newRight.transform, "CAM_FP_Anim"), false);
                camera.SetLocalPositionAndRotation(Vector3.zero, cameraLocalRotation);
                vso.FindProperty("rightArm").objectReferenceValue = newRight.GetComponent<Animator>();
                report.Append($"; right {PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(oldRight)} -> {ArmPrefabPath}");
                Object.DestroyImmediate(oldRight);
            }
            vso.ApplyModifiedProperties();
            EditorUtility.SetDirty(viewmodel);
            return report.ToString();
        }

        [MenuItem("Tools/Tutorial/Replace Player Arms (active scene, keeps everything else)")]
        private static void ReplaceArmsMenu() => ReplaceArmsInScene(true);

        [MenuItem("Tools/Tutorial/Replace Player Left Arm Only (active scene)")]
        private static void ReplaceLeftArmMenu() => ReplaceArmsInScene(false);

        private static void ReplaceArmsInScene(bool right)
        {
            var vm = Object.FindFirstObjectByType<PlayerViewmodel>();
            if (vm == null) throw new System.InvalidOperationException("No PlayerViewmodel in the open scenes.");
            Debug.Log("Replaced player arms: " + ReplaceArms(vm, right));
            UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(vm.gameObject.scene);
        }

        public static TutorialHUD BuildHud(PlayerRig rig)
        {
            var canvasGo = new GameObject("HUD");
            var canvas = canvasGo.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            var scaler = canvasGo.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, 1080f);
            scaler.matchWidthOrHeight = 0.5f;
            var root = canvasGo.transform;

            var red = new Color(1f, 0.1f, 0.1f, 0f);
            var lowHealth = Panel(root, "LowHealthOverlay", Vector2.zero, Vector2.one, Vector2.zero, Vector2.zero, red);
            var front = Panel(root, "Damage_Front", new Vector2(0f, 1f), Vector2.one, new Vector2(0f, -70f), Vector2.zero, red);
            var back = Panel(root, "Damage_Back", Vector2.zero, new Vector2(1f, 0f), Vector2.zero, new Vector2(0f, 70f), red);
            var left = Panel(root, "Damage_Left", Vector2.zero, new Vector2(0f, 1f), Vector2.zero, new Vector2(70f, 0f), red);
            var right = Panel(root, "Damage_Right", new Vector2(1f, 0f), Vector2.one, new Vector2(-70f, 0f), Vector2.zero, red);

            var crosshair = Label(root, "Crosshair", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(-30f, -30f), new Vector2(30f, 30f), 36, TextAnchor.MiddleCenter);
            crosshair.text = "+";

            var healthText = Label(root, "HealthText", Vector2.zero, Vector2.zero, new Vector2(40f, 30f), new Vector2(600f, 90f), 40, TextAnchor.LowerLeft);
            var throwText = Label(root, "ThrowText", new Vector2(1f, 0f), new Vector2(1f, 0f), new Vector2(-900f, 80f), new Vector2(-40f, 125f), 28, TextAnchor.LowerRight);
            var moveText = Label(root, "MoveText", new Vector2(1f, 0f), new Vector2(1f, 0f), new Vector2(-900f, 125f), new Vector2(-40f, 165f), 26, TextAnchor.LowerRight);
            var weaponText = Label(root, "WeaponText", new Vector2(1f, 0f), new Vector2(1f, 0f), new Vector2(-900f, 30f), new Vector2(-40f, 80f), 36, TextAnchor.LowerRight);
            var runText = Label(root, "RunText", new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(40f, -80f), new Vector2(600f, -30f), 28, TextAnchor.UpperLeft);

            var hintPanel = Panel(root, "HintPanel", new Vector2(0.5f, 1f), new Vector2(0.5f, 1f), new Vector2(-700f, -190f), new Vector2(700f, -90f), new Color(0f, 0f, 0f, 0.55f));
            var hintText = Label(hintPanel.transform, "HintText", Vector2.zero, Vector2.one, new Vector2(20f, 8f), new Vector2(-20f, -8f), 28, TextAnchor.MiddleCenter);

            var toastText = Label(root, "ToastText", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(-600f, 120f), new Vector2(600f, 180f), 32, TextAnchor.MiddleCenter);
            toastText.color = new Color(0.4f, 1f, 0.5f);

            var wallRunBar = Panel(root, "WallRunBar", new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(-200f, 150f), new Vector2(200f, 162f), new Color(0.2f, 0.9f, 1f, 0.9f));
            wallRunBar.rectTransform.pivot = new Vector2(0f, 0.5f);
            wallRunBar.rectTransform.anchoredPosition = new Vector2(-200f, 156f);
            wallRunBar.rectTransform.sizeDelta = new Vector2(400f, 12f);
            wallRunBar.gameObject.SetActive(false);

            var centerPanel = Panel(root, "CenterPanel", Vector2.zero, Vector2.one, Vector2.zero, Vector2.zero, new Color(0f, 0f, 0f, 0.6f));
            var centerText = Label(centerPanel.transform, "CenterText", Vector2.zero, Vector2.one, Vector2.zero, Vector2.zero, 44, TextAnchor.MiddleCenter);

            var hud = canvasGo.AddComponent<TutorialHUD>();
            var so = new SerializedObject(hud);
            so.FindProperty("health").objectReferenceValue = rig.Health;
            so.FindProperty("weapons").objectReferenceValue = rig.Weapons;
            so.FindProperty("motor").objectReferenceValue = rig.Motor;
            so.FindProperty("healthText").objectReferenceValue = healthText;
            so.FindProperty("weaponText").objectReferenceValue = weaponText;
            so.FindProperty("throwText").objectReferenceValue = throwText;
            so.FindProperty("runText").objectReferenceValue = runText;
            so.FindProperty("moveText").objectReferenceValue = moveText;
            so.FindProperty("hintText").objectReferenceValue = hintText;
            so.FindProperty("toastText").objectReferenceValue = toastText;
            so.FindProperty("centerText").objectReferenceValue = centerText;
            so.FindProperty("damageFront").objectReferenceValue = front;
            so.FindProperty("damageBack").objectReferenceValue = back;
            so.FindProperty("damageLeft").objectReferenceValue = left;
            so.FindProperty("damageRight").objectReferenceValue = right;
            so.FindProperty("lowHealthOverlay").objectReferenceValue = lowHealth;
            so.FindProperty("wallRunBar").objectReferenceValue = wallRunBar.rectTransform;
            so.ApplyModifiedPropertiesWithoutUndo();

            healthText.text = "체력 ■■■";
            weaponText.text = "카타나";
            throwText.text = "[Q] 단검 3";
            hintText.text = "안내";
            return hud;
        }

        /// <summary>Checkpoint whose arrival area is a world-axis box centred on the spawn point.</summary>
        public static Checkpoint BuildBoxCheckpoint(Transform parent, string name, int section, string label, Vector3 spawn, float spawnYaw, Vector3 boxSize)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(spawn, Quaternion.Euler(0f, spawnYaw, 0f));
            var cp = go.AddComponent<Checkpoint>();
            var so = new SerializedObject(cp);
            so.FindProperty("section").intValue = section;
            so.FindProperty("label").stringValue = label;
            so.FindProperty("boxSize").vector3Value = boxSize;
            so.ApplyModifiedPropertiesWithoutUndo();
            return cp;
        }

        public static void BuildZone(Transform parent, string name, TutorialZoneKind kind, Bounds area, string hint)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.position = area.center;
            go.layer = LayerMask.NameToLayer("Ignore Raycast");
            var box = go.AddComponent<BoxCollider>();
            box.isTrigger = true;
            box.size = area.size;
            var zone = go.AddComponent<TutorialZone>();
            var so = new SerializedObject(zone);
            so.FindProperty("kind").enumValueIndex = (int)kind;
            so.FindProperty("hint").stringValue = hint ?? string.Empty;
            so.ApplyModifiedPropertiesWithoutUndo();
        }

        public static TutorialFlow BuildFlow(PlayerRig rig, TutorialHUD hud, System.Collections.Generic.IReadOnlyList<Checkpoint> checkpoints)
        {
            var flow = new GameObject("TutorialFlow").AddComponent<TutorialFlow>();
            var so = new SerializedObject(flow);
            so.FindProperty("motor").objectReferenceValue = rig.Motor;
            so.FindProperty("health").objectReferenceValue = rig.Health;
            so.FindProperty("weapons").objectReferenceValue = rig.Weapons;
            so.FindProperty("hud").objectReferenceValue = hud;
            var cpProp = so.FindProperty("checkpoints");
            cpProp.arraySize = checkpoints.Count;
            for (int i = 0; i < checkpoints.Count; i++) cpProp.GetArrayElementAtIndex(i).objectReferenceValue = checkpoints[i];
            so.ApplyModifiedPropertiesWithoutUndo();
            return flow;
        }

        private static Transform Child(Transform parent, string name, Vector3 localPosition)
        {
            var t = new GameObject(name).transform;
            t.SetParent(parent, false);
            t.localPosition = localPosition;
            return t;
        }

        private static Transform Find(Transform root, string name)
        {
            foreach (var t in root.GetComponentsInChildren<Transform>(true))
                if (t.name == name) return t;
            throw new System.InvalidOperationException($"'{name}' not found under {root.name}");
        }

        private static Image Panel(Transform parent, string name, Vector2 anchorMin, Vector2 anchorMax, Vector2 offsetMin, Vector2 offsetMax, Color color)
        {
            var go = new GameObject(name, typeof(RectTransform), typeof(Image));
            go.transform.SetParent(parent, false);
            var rt = (RectTransform)go.transform;
            rt.anchorMin = anchorMin;
            rt.anchorMax = anchorMax;
            rt.offsetMin = offsetMin;
            rt.offsetMax = offsetMax;
            var image = go.GetComponent<Image>();
            image.color = color;
            image.raycastTarget = false;
            return image;
        }

        private static Text Label(Transform parent, string name, Vector2 anchorMin, Vector2 anchorMax, Vector2 offsetMin, Vector2 offsetMax, int size, TextAnchor alignment)
        {
            var go = new GameObject(name, typeof(RectTransform), typeof(Text), typeof(Outline));
            go.transform.SetParent(parent, false);
            var rt = (RectTransform)go.transform;
            rt.anchorMin = anchorMin;
            rt.anchorMax = anchorMax;
            rt.offsetMin = offsetMin;
            rt.offsetMax = offsetMax;
            var text = go.GetComponent<Text>();
            text.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            text.fontSize = size;
            text.alignment = alignment;
            text.color = Color.white;
            text.raycastTarget = false;
            text.horizontalOverflow = HorizontalWrapMode.Wrap;
            text.verticalOverflow = VerticalWrapMode.Overflow;
            go.GetComponent<Outline>().effectColor = new Color(0f, 0f, 0f, 0.8f);
            return text;
        }
    }
}
