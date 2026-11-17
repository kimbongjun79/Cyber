using System;

namespace CyberArm.EditorTools
{
    /// <summary>
    /// One imported CyberArm version: where its unity_export_all lives, which project folder it goes to and which material / glow
    /// contract its materials_urp.json and fx tables follow. The import, prefab and check code is shared by every version.
    /// </summary>
    public sealed class CyberArmProfile
    {
        /// <summary>Glow material driven by one CyberFX column; the material is authored at <see cref="RestStrength"/>.</summary>
        public readonly struct Glow
        {
            public readonly string Material;
            public readonly string Column;
            public readonly float RestStrength;

            public Glow(string material, string column, float restStrength)
            {
                Material = material;
                Column = column;
                RestStrength = restStrength;
            }
        }

        public string Version { get; private set; }
        /// <summary>Base name of the model FBX and of the take FBX (&lt;ModelName&gt;@&lt;take&gt;.fbx).</summary>
        public string ModelName { get; private set; }
        public string Root { get; private set; }
        public string DefaultSource { get; private set; }
        /// <summary>Folder outside Assets for check results (import report, pose check).</summary>
        public string CheckOutput { get; private set; }
        public string PrefabName { get; private set; }
        public string ControllerPath { get; private set; }
        /// <summary>JsonUtility class listing the materials of materials_urp.json (field name = material name).</summary>
        public Type MaterialSetType { get; private set; }
        public Glow[] Glows { get; private set; }

        public string ModelDir => Root + "/Models";
        public string ModelPath => $"{ModelDir}/{ModelName}.fbx";
        public string TextureDir => Root + "/Textures";
        /// <summary>
        /// Takes for this arm exported elsewhere (no effect tables, no katana events, not looping), e.g. the right-arm lowering during the
        /// knife throw. Files &lt;ModelName&gt;@&lt;take&gt;.fbx in <see cref="ExtraSource"/>/fbx.
        /// </summary>
        public string[] ExtraTakes { get; private set; } = Array.Empty<string>();
        public string ExtraSource { get; private set; }

        public string MaterialDir => Root + "/Materials";
        public string DataDir => Root + "/Data";
        public string FxDir => DataDir + "/FX";
        public string EventsPath => DataDir + "/events.json";
        public string MaterialsJsonPath => DataDir + "/materials_urp.json";
        public string PrefabPath => $"{Root}/Prefabs/{PrefabName}.prefab";
        public string TakePath(string take) => $"{ModelDir}/{ModelName}@{take}.fbx";

        /// <summary>v06 (Assets/CyberArm, README there). Glow: M_CA6_Teal and the katana both follow emission_strength (rest 1.5).</summary>
        public static readonly CyberArmProfile V06 = new()
        {
            Version = "v06",
            ModelName = "CyberArm_v06",
            Root = "Assets/CyberArm",
            DefaultSource = "C:/dev/Cyber/ArtSource/Arms/CyberHand_v06/unity_export_all",
            CheckOutput = "C:/dev/Cyber/ArtSource/Arms/CyberHand_v06/unity_check",
            PrefabName = "CyberArm_Viewmodel",
            ControllerPath = "Assets/CyberArm/Animation/CyberArm_Viewmodel.controller",
            MaterialSetType = typeof(CyberArmAssetBuilder.MaterialSet),
            Glows = new[]
            {
                new Glow("M_CA6_Teal", "emission_strength", 1.5f),
                new Glow("M_Katana_Cyber_v01_CA", "emission_strength", 1.5f),
            },
        };

        /// <summary>
        /// v08b (Assets/CyberArm_v08b, README there). Glow (materials_urp.json note): M_CA8_GlowBlue follows emission_strength (rest 2.5),
        /// the katana keeps the v06 driver in katana_emission_strength (rest 1.5).
        /// </summary>
        public static readonly CyberArmProfile V08b = new()
        {
            Version = "v08b",
            ModelName = "CyberArm_v08b",
            Root = "Assets/CyberArm_v08b",
            DefaultSource = "C:/dev/Cyber/ArtSource/Arms/CyberHand_v08b/unity_export_all",
            CheckOutput = "C:/dev/Cyber/ArtSource/Arms/CyberHand_v08b/unity_check",
            PrefabName = "CyberArm_v08b_Viewmodel",
            ControllerPath = "Assets/CyberArm_v08b/Animation/CyberArm_v08b_Viewmodel.controller",
            MaterialSetType = typeof(CyberArmAssetBuilder.MaterialSetV08b),
            Glows = new[]
            {
                new Glow("M_CA8_GlowBlue", "emission_strength", 2.5f),
                new Glow("M_Katana_Cyber_v01_CA", "katana_emission_strength", 1.5f),
            },
            // Right arm lowered while the left arm throws the dagger (ArtSource/Anim/Dagger/unity_export/MANIFEST.md).
            ExtraTakes = new[] { "Katana_ThrowLower", "Katana_ThrowLower_FromGuard" },
            ExtraSource = "C:/dev/Cyber/ArtSource/Anim/Dagger/unity_export",
        };
    }
}
