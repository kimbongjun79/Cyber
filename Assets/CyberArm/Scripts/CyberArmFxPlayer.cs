using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

namespace CyberArm
{
    /// <summary>
    /// Plays the effect-layer tables of a CyberArm export (unity_export_all/fx, copied to &lt;import root&gt;/Data/FX) on top of the Animator:
    ///  - CamFX  -> FX_CamShake (camera root: moves the camera and the arm together),
    ///  - BodyFX -> FX_Body (arm/body recoil about FX_BodyBase),
    ///  - CyberFX glow columns -> HDR emission of the glow materials. v06: emission_strength drives M_CA6_Teal and the katana
    ///    (<see cref="glowMaterials"/>, rest 1.5). v08b: emission_strength drives M_CA8_GlowBlue (rest 2.5) and
    ///    katana_emission_strength the katana (rest 1.5) (<see cref="glowChannels"/>).
    /// The table row is chosen from the Animator's current clip on layer 0 (crossfades use the current state only).
    /// Values are Blender local channels; they are converted by conjugating with the Blender-to-Unity basis change (see Convert),
    /// which reproduces the Blender evaluation of the effect layers (checked against Blender: Tools/CyberArm/Check Poses).
    /// </summary>
    [DefaultExecutionOrder(100)]
    public class CyberArmFxPlayer : MonoBehaviour
    {
        public const float Fps = 30f;

        [Serializable]
        public class TakeTables
        {
            public string take;
            public TextAsset camFx;
            public TextAsset bodyFx;
            public TextAsset cyberFx;
        }

        /// <summary>Glow material driven by one CyberFX column; the material's emission colour is authored at <see cref="restStrength"/>.</summary>
        [Serializable]
        public class GlowChannel
        {
            public Material material;
            public string column = "emission_strength";
            public float restStrength = RestGlowStrength;
        }

        /// <summary>Animator clip that plays a frame range of a take (Dash loop split).</summary>
        [Serializable]
        public class ClipSegment
        {
            public string clip;
            public string take;
            public float startFrame;
        }

        [SerializeField] private Animator animator;
        [SerializeField] private Transform camShake;
        [SerializeField] private Transform body;
        [Tooltip("v06 contract: materials following emission_strength with rest strength 1.5.")]
        [SerializeField] private Material[] glowMaterials;
        [Tooltip("Materials following a named CyberFX column with their own rest strength (v08b and later).")]
        [SerializeField] private GlowChannel[] glowChannels;
        [SerializeField] private TakeTables[] takes;
        [SerializeField] private ClipSegment[] segments;
        [SerializeField] private bool applyCamFx = true;
        [SerializeField] private bool applyBodyFx = true;
        [SerializeField] private bool applyGlow = true;

        // Blender world -> Unity model-root space: (x, y, z)_unity = (x, z, y)_blender (measured on the imported FBX: Hand.R rest
        // Blender (0.2669, 0.4250, 1.4111) -> Unity (0.2669, 1.4111, 0.4250)). Blender +Y (player forward) is Unity +Z.
        public static readonly Matrix4x4 BlenderToUnity = new Matrix4x4(
            new Vector4(1f, 0f, 0f, 0f), new Vector4(0f, 0f, 1f, 0f), new Vector4(0f, 1f, 0f, 0f), new Vector4(0f, 0f, 0f, 1f));
        // Blender world rotation of the effect-layer parents (fx_tables_combo3.json cam_base_world = Rx(90); FX_BodyBase is axis aligned).
        private static readonly Matrix4x4 CamBaseBlender = BlenderEulerXyz(new Vector3(90f, 0f, 0f));
        private static readonly Matrix4x4 BodyBaseBlender = Matrix4x4.identity;

        /// <summary>Blender world vector (point relative to the model origin, or direction) in Unity model-root space.</summary>
        public static Vector3 BlenderToUnityVector(Vector3 blender) => BlenderToUnity.MultiplyVector(blender);

        private static readonly int EmissionColorId = Shader.PropertyToID("_EmissionColor");

        private class Table
        {
            public float firstFrame;
            public float step;
            public Dictionary<string, float[]> columns;
        }

        private struct GlowSlot
        {
            public Renderer renderer;
            public int index;
            public Color restLinear;
            public string column;
            public float restStrength;
        }

        private readonly Dictionary<string, (Table cam, Table body, Table cyber)> tables = new();
        private readonly Dictionary<string, ClipSegment> segmentByClip = new();
        private readonly List<GlowSlot> glowSlots = new();
        private MaterialPropertyBlock block;
        private Vector3 camRestPos, bodyRestPos;
        private Quaternion camRestRot, bodyRestRot;
        private Matrix4x4 camBasis, bodyBasis;
        private float[] lastGlow = Array.Empty<float>();
        private bool initialized;

        /// <summary>Rest emission_strength of the v06 tables (CF_GlowBase 1 x 1.5, CF_Glow 0); the v06 glow materials are authored at this value.</summary>
        public const float RestGlowStrength = 1.5f;

        public bool FxEnabled
        {
            get => applyCamFx || applyBodyFx || applyGlow;
            set
            {
                applyCamFx = applyBodyFx = applyGlow = value;
                if (!value) ResetToRest();
            }
        }

        public string CurrentTake { get; private set; }
        public float CurrentFrame { get; private set; }
        /// <summary>Glow strength of the first glow slot found on the renderers.</summary>
        public float CurrentGlow { get; private set; } = RestGlowStrength;

        private void Awake() => Init();

        /// <summary>Parses the tables and records the rest pose / conversion bases. Must run while FX_CamShake / FX_Body are at rest.</summary>
        private void Init()
        {
            if (initialized) return;
            initialized = true;
            block = new MaterialPropertyBlock();
            foreach (var t in takes)
                tables[t.take] = (Parse(t.camFx), Parse(t.bodyFx), Parse(t.cyberFx));
            foreach (var s in segments)
                segmentByClip[s.clip] = s;

            camRestPos = camShake.localPosition; camRestRot = camShake.localRotation;
            bodyRestPos = body.localPosition; bodyRestRot = body.localRotation;
            camBasis = Basis(camShake.parent, CamBaseBlender);
            bodyBasis = Basis(body.parent, BodyBaseBlender);

            foreach (var r in GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                {
                    if (glowMaterials != null && Array.IndexOf(glowMaterials, mats[i]) >= 0)
                        AddSlot(r, i, "emission_strength", RestGlowStrength);
                    if (glowChannels == null) continue;
                    foreach (var c in glowChannels)
                        if (c.material == mats[i]) AddSlot(r, i, c.column, c.restStrength);
                }
            }
            lastGlow = new float[glowSlots.Count];
            Array.Fill(lastGlow, float.NaN);
            CurrentGlow = glowSlots.Count > 0 ? glowSlots[0].restStrength : RestGlowStrength;
        }

        private void AddSlot(Renderer r, int index, string column, float rest)
        {
            var mat = r.sharedMaterials[index];
            glowSlots.Add(new GlowSlot { renderer = r, index = index, restLinear = mat.GetColor(EmissionColorId).linear, column = column, restStrength = rest });
        }

        private void OnDisable() => ResetToRest();

        private void LateUpdate()
        {
            // A take without effect tables (e.g. the knife-throw lowering) plays with the layers at rest instead of freezing the last values.
            if (Resolve(out var take, out float frame)) ApplyAt(take, frame);
            else if (initialized) ResetToRest();
        }

        /// <summary>Applies the tables of <paramref name="take"/> at <paramref name="frame"/> (30 fps take frame). Also used by the editor pose check.</summary>
        public bool ApplyAt(string take, float frame)
        {
            Init();
            if (!tables.TryGetValue(take, out var t)) return false;
            CurrentTake = take; CurrentFrame = frame;
            if (applyCamFx && t.cam != null)
            {
                // CamFX: pitch / yaw / roll = FX_CamShake Blender local Euler (rx, -ry, -rz); z_m = local location z (moves6 only).
                float pitch = Sample(t.cam, "pitch_deg", frame), yaw = Sample(t.cam, "yaw_deg", frame), roll = Sample(t.cam, "roll_deg", frame);
                float z = Sample(t.cam, "z_m", frame);
                Apply(camShake, camBasis, camRestPos, camRestRot, new Vector3(pitch, -yaw, -roll), new Vector3(0f, 0f, z));
            }
            if (applyBodyFx && t.body != null)
            {
                Apply(body, bodyBasis, bodyRestPos, bodyRestRot,
                    new Vector3(Sample(t.body, "rx_deg", frame), Sample(t.body, "ry_deg", frame), Sample(t.body, "rz_deg", frame)),
                    new Vector3(Sample(t.body, "x_m", frame), Sample(t.body, "y_m", frame), Sample(t.body, "z_m", frame)));
            }
            if (applyGlow && t.cyber != null)
                SetGlow(t.cyber, frame);
            return true;
        }

        /// <summary>Puts FX_CamShake / FX_Body back to rest and the glow to its rest strength.</summary>
        public void ResetToRest()
        {
            if (camShake == null || block == null) return;
            camShake.SetLocalPositionAndRotation(camRestPos, camRestRot);
            body.SetLocalPositionAndRotation(bodyRestPos, bodyRestRot);
            SetGlow(null, 0f);
        }

        private bool Resolve(out string take, out float frame)
        {
            take = null; frame = 0f;
            if (animator == null || !animator.isActiveAndEnabled) return false;
            var clips = animator.GetCurrentAnimatorClipInfo(0);
            if (clips.Length == 0) return false;
            var clip = clips[0].clip;
            var state = animator.GetCurrentAnimatorStateInfo(0);
            float n = state.normalizedTime;
            n = clip.isLooping ? n - Mathf.Floor(n) : Mathf.Clamp01(n);
            frame = n * clip.length * Fps;
            if (segmentByClip.TryGetValue(clip.name, out var seg))
            {
                take = seg.take; frame += seg.startFrame;
            }
            else take = clip.name;
            return tables.ContainsKey(take);
        }

        /// <summary>Glow of every slot from its column of <paramref name="cyber"/> at <paramref name="frame"/> (rest strength when null or missing).</summary>
        private void SetGlow(Table cyber, float frame)
        {
            for (int i = 0; i < glowSlots.Count; i++)
            {
                var s = glowSlots[i];
                float strength = cyber == null ? s.restStrength : Sample(cyber, s.column, frame, s.restStrength);
                if (i == 0) CurrentGlow = strength;
                if (Mathf.Approximately(lastGlow[i], strength)) continue;
                lastGlow[i] = strength;
                s.renderer.GetPropertyBlock(block, s.index);
                block.SetColor(EmissionColorId, (s.restLinear * (strength / s.restStrength)).gamma);
                s.renderer.SetPropertyBlock(block, s.index);
            }
        }

        /// <summary>
        /// Basis A taking a Blender vector in the FX parent's local space to the Unity parent's local space:
        /// A = (Unity parent rotation in model-root space)^T * BlenderToUnity * (Blender parent world rotation).
        /// A rotation R in Blender parent space becomes A R A^T in Unity (conjugation also flips the handedness of the angles).
        /// </summary>
        private Matrix4x4 Basis(Transform parent, Matrix4x4 blenderParent)
        {
            var unityParent = Matrix4x4.Rotate(Quaternion.Inverse(transform.rotation) * parent.rotation);
            return unityParent.transpose * BlenderToUnity * blenderParent;
        }

        private static void Apply(Transform target, Matrix4x4 a, Vector3 restPos, Quaternion restRot, Vector3 blenderEulerDeg, Vector3 blenderLocation)
        {
            var r = a * BlenderEulerXyz(blenderEulerDeg) * a.transpose;
            target.SetLocalPositionAndRotation(restPos + a.MultiplyVector(blenderLocation), r.rotation * restRot);
        }

        /// <summary>Blender Euler XYZ (degrees): R = Rz * Ry * Rx, right-handed rotation matrices.</summary>
        public static Matrix4x4 BlenderEulerXyz(Vector3 deg)
        {
            return Axis(2, deg.z * Mathf.Deg2Rad) * Axis(1, deg.y * Mathf.Deg2Rad) * Axis(0, deg.x * Mathf.Deg2Rad);
        }

        private static Matrix4x4 Axis(int axis, float rad)
        {
            float c = Mathf.Cos(rad), s = Mathf.Sin(rad);
            var m = Matrix4x4.identity;
            int i = (axis + 1) % 3, j = (axis + 2) % 3;
            m[i, i] = c; m[i, j] = -s;
            m[j, i] = s; m[j, j] = c;
            return m;
        }

        private static float Sample(Table table, string column, float frame, float fallback = 0f)
        {
            if (!table.columns.TryGetValue(column, out var values) || values.Length == 0) return fallback;
            float x = (frame - table.firstFrame) / table.step;
            if (x <= 0f) return values[0];
            int i = Mathf.FloorToInt(x);
            if (i >= values.Length - 1) return values[^1];
            return Mathf.Lerp(values[i], values[i + 1], x - i);
        }

        private static Table Parse(TextAsset csv)
        {
            if (csv == null) return null;
            var lines = csv.text.Split(new[] { '\n', '\r' }, StringSplitOptions.RemoveEmptyEntries);
            var header = lines[0].Split(',');
            var data = new float[header.Length][];
            for (int c = 0; c < header.Length; c++) data[c] = new float[lines.Length - 1];
            for (int row = 1; row < lines.Length; row++)
            {
                var cells = lines[row].Split(',');
                for (int c = 0; c < header.Length; c++)
                    data[c][row - 1] = float.Parse(cells[c], CultureInfo.InvariantCulture);
            }
            var table = new Table { columns = new Dictionary<string, float[]>() };
            for (int c = 0; c < header.Length; c++) table.columns[header[c].Trim()] = data[c];
            var frames = table.columns["frame"];
            table.firstFrame = frames[0];
            table.step = frames.Length > 1 ? frames[1] - frames[0] : 1f;
            return table;
        }
    }
}
