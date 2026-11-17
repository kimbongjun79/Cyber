using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace CyberFactory.EditorTools
{
    /// <summary>
    /// Generates the tiling PBR texture sets (albedo / normal / metallic-smoothness mask / emission) and pixel-font sign textures
    /// used by the factory materials. Everything is drawn in code, so there are no third-party texture licences involved.
    /// Files are cached under Assets/Factory/Textures; bump <see cref="Version"/> to force regeneration.
    /// </summary>
    internal static class FactoryTextureGen
    {
        internal const string Dir = "Assets/Factory/Textures";
        private const string Version = "v2";

        public struct Set
        {
            public Texture2D albedo, normal, mask, emission;
        }

        public struct Px
        {
            public float height, metallic, smooth;
            public Color albedo, emission;
        }

        public delegate Px PixelFunc(float u, float v);

        private static readonly List<(string path, int kind)> pending = new(); // kind: 0 albedo, 1 normal, 2 mask, 3 emission, 4 sign

        // ------------------------------------------------------------ noise

        private static float Hash(int x, int y, int seed)
        {
            unchecked
            {
                uint h = (uint)(x * 374761393 + y * 668265263 + seed * 1442695041);
                h = (h ^ (h >> 13)) * 1274126177u;
                h ^= h >> 16;
                return (h & 0xFFFFFF) / 16777215f;
            }
        }

        private static int Mod(int a, int m) => ((a % m) + m) % m;

        /// <summary>Tileable value noise; x/y are in lattice units, wrapping at periodX/periodY.</summary>
        private static float VNoise(float x, float y, int periodX, int periodY, int seed)
        {
            int x0 = Mathf.FloorToInt(x), y0 = Mathf.FloorToInt(y);
            float fx = x - x0, fy = y - y0;
            fx = fx * fx * (3f - 2f * fx);
            fy = fy * fy * (3f - 2f * fy);
            int xa = Mod(x0, periodX), xb = Mod(x0 + 1, periodX), ya = Mod(y0, periodY), yb = Mod(y0 + 1, periodY);
            float a = Mathf.Lerp(Hash(xa, ya, seed), Hash(xb, ya, seed), fx);
            float b = Mathf.Lerp(Hash(xa, yb, seed), Hash(xb, yb, seed), fx);
            return Mathf.Lerp(a, b, fy);
        }

        private static float Fbm(float u, float v, int period, int octaves, int seed)
        {
            float amp = 0.5f, sum = 0f, norm = 0f;
            int p = period;
            for (int o = 0; o < octaves; o++)
            {
                sum += amp * VNoise(u * p, v * p, p, p, seed + o * 17);
                norm += amp;
                amp *= 0.5f;
                p *= 2;
            }
            return sum / norm;
        }

        private static float Frac(float x) => x - Mathf.Floor(x);
        private static float Smooth(float a, float b, float x) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, x));

        // ------------------------------------------------------------ pixel functions

        /// <summary>Steel grating, one tile = 1 m.</summary>
        public static Px Grate(float u, float v)
        {
            float bx = Mathf.Abs(Frac(u * 10f) - 0.5f) * 2f, by = Mathf.Abs(Frac(v * 10f) - 0.5f) * 2f;
            float bar = Mathf.Max(Smooth(0.5f, 0.68f, bx), Smooth(0.5f, 0.68f, by));
            float n = Fbm(u, v, 8, 3, 31);
            float val = Mathf.Lerp(0.03f, 0.4f + (n - 0.5f) * 0.15f, bar);
            return new Px { height = bar, albedo = new Color(val, val, val * 1.04f), metallic = 0.9f, smooth = Mathf.Lerp(0.2f, 0.55f, bar) };
        }

        private static Px Ribs(float along, float across, int seed)
        {
            float t = Mathf.Abs(Frac(along * 8f) - 0.5f) * 2f;
            float rib = Smooth(0.3f, 0.7f, t);
            float streak = VNoise(along * 48f, across * 3f, 48, 3, seed);
            float fine = Fbm(along, across, 64, 2, seed + 4);
            float chip = Smooth(0.72f, 0.8f, fine);
            float val = 0.8f + (streak - 0.5f) * 0.22f + (rib - 0.5f) * 0.06f;
            Color c = Color.Lerp(new Color(val, val, val), new Color(0.3f, 0.17f, 0.1f), chip * 0.6f);
            return new Px { height = rib, albedo = c, metallic = 0.35f, smooth = Mathf.Clamp01(0.45f - chip * 0.25f + (streak - 0.5f) * 0.1f) };
        }

        /// <summary>Roller-shutter slats (horizontal ribs), one tile = 1 m.</summary>
        public static Px Slats(float u, float v) => Ribs(v, u, 43);

        /// <summary>Worn yellow/black hazard paint, one tile = 1 m.</summary>
        public static Px Hazard(float u, float v)
        {
            bool yellow = Frac((u + v) * 4f) < 0.5f;
            float fine = Fbm(u, v, 32, 3, 51);
            Color c = yellow ? new Color(0.95f, 0.7f, 0.04f) : new Color(0.04f, 0.04f, 0.045f);
            c = Color.Lerp(c, new Color(0.28f, 0.28f, 0.3f), Smooth(0.62f, 0.75f, fine) * 0.8f);
            return new Px { height = yellow ? 0.6f : 0.5f, albedo = c, metallic = 0.3f, smooth = 0.35f + (fine - 0.5f) * 0.2f };
        }

        /// <summary>Console display: grid, bar chart and text-like rows, all in the emission map.</summary>
        public static Px Screen(float u, float v)
        {
            Color c = new Color(0.01f, 0.05f, 0.06f);
            if (Frac(u * 16f) < 0.04f || Frac(v * 8f) < 0.06f) c = new Color(0.02f, 0.14f, 0.17f);
            if (v > 0.84f) c = u < 0.45f ? new Color(0.1f, 0.9f, 1f) : new Color(0.03f, 0.2f, 0.24f);
            if (u < 0.5f && v > 0.12f && v < 0.78f)
            {
                int bar = Mathf.FloorToInt(u * 24f);
                float bh = 0.12f + Hash(bar, 0, 71) * 0.6f;
                if (Frac(u * 24f) > 0.25f && v < bh) c = Hash(bar, 1, 73) > 0.8f ? new Color(1f, 0.2f, 0.6f) : new Color(0.1f, 0.85f, 1f);
            }
            if (u > 0.56f && u < 0.96f && v > 0.12f && v < 0.78f)
            {
                int row = Mathf.FloorToInt(v * 20f);
                float len = 0.15f + Hash(row, 2, 79) * 0.25f;
                bool glyph = Hash(Mathf.FloorToInt(u * 90f), row, 83) > 0.35f;
                if (Frac(v * 20f) > 0.35f && u < 0.56f + len && glyph) c = Hash(row, 3, 89) > 0.85f ? new Color(1f, 0.8f, 0.1f) : new Color(0.5f, 0.95f, 1f);
            }
            return new Px { height = 0.5f, albedo = new Color(0.01f, 0.012f, 0.015f), metallic = 0f, smooth = 0.9f, emission = c };
        }

        /// <summary>Greyscale crack/heat pattern sampled twice by the Factory/Molten shader.</summary>
        public static Px MoltenNoise(float u, float v)
        {
            float n = Fbm(u, v, 4, 5, 97);
            float cracks = Mathf.Pow(1f - Mathf.Abs(n * 2f - 1f), 3f);
            float blobs = Fbm(u, v, 2, 3, 99);
            float val = Mathf.Clamp01(cracks * 0.75f + blobs * 0.35f);
            return new Px { height = val, albedo = new Color(val, val, val), metallic = 0f, smooth = 0.5f };
        }

        // ------------------------------------------------------------ building

        /// <summary>Generates (or loads from cache) one PBR set. Call <see cref="Flush"/> before using the returned textures.</summary>
        public static void Queue(string name, int size, float normalStrength, PixelFunc func, bool emission, bool normalAndMask = true)
        {
            Directory.CreateDirectory(Dir);
            string basePath = $"{Dir}/{name}_{Version}";
            if (File.Exists(basePath + "_Albedo.png")) return;

            var px = new Px[size * size];
            for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
                px[y * size + x] = func((x + 0.5f) / size, (y + 0.5f) / size);

            var albedo = new Color[size * size];
            var normal = new Color[size * size];
            var mask = new Color[size * size];
            var emis = new Color[size * size];
            for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
            {
                int i = y * size + x;
                float hl = px[y * size + Mod(x - 1, size)].height, hr = px[y * size + Mod(x + 1, size)].height;
                float hd = px[Mod(y - 1, size) * size + x].height, hu = px[Mod(y + 1, size) * size + x].height;
                var n = new Vector3((hl - hr) * normalStrength, (hd - hu) * normalStrength, 1f).normalized;
                normal[i] = new Color(n.x * 0.5f + 0.5f, n.y * 0.5f + 0.5f, n.z * 0.5f + 0.5f, 1f);
                Color a = px[i].albedo;
                a.a = 1f;
                albedo[i] = a;
                mask[i] = new Color(px[i].metallic, px[i].metallic, px[i].metallic, px[i].smooth);
                Color e = px[i].emission;
                e.a = 1f;
                emis[i] = e;
            }
            Save(basePath + "_Albedo.png", size, size, albedo, 0);
            if (normalAndMask)
            {
                Save(basePath + "_Normal.png", size, size, normal, 1);
                Save(basePath + "_Mask.png", size, size, mask, 2);
            }
            if (emission) Save(basePath + "_Emission.png", size, size, emis, 3);
        }

        public static Set Load(string name)
        {
            string basePath = $"{Dir}/{name}_{Version}";
            return new Set
            {
                albedo = AssetDatabase.LoadAssetAtPath<Texture2D>(basePath + "_Albedo.png"),
                normal = AssetDatabase.LoadAssetAtPath<Texture2D>(basePath + "_Normal.png"),
                mask = AssetDatabase.LoadAssetAtPath<Texture2D>(basePath + "_Mask.png"),
                emission = AssetDatabase.LoadAssetAtPath<Texture2D>(basePath + "_Emission.png"),
            };
        }

        private static void Save(string path, int w, int h, Color[] pixels, int kind)
        {
            var tex = new Texture2D(w, h, TextureFormat.RGBA32, false, kind != 0 && kind != 3);
            tex.SetPixels(pixels);
            File.WriteAllBytes(path, tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
            pending.Add((path, kind));
        }

        /// <summary>Imports everything written since the last call and applies the right importer settings per map type.</summary>
        public static void Flush()
        {
            if (pending.Count == 0) return;
            AssetDatabase.Refresh();
            foreach (var (path, kind) in pending)
            {
                var importer = (TextureImporter)AssetImporter.GetAtPath(path);
                importer.textureType = kind == 1 ? TextureImporterType.NormalMap : TextureImporterType.Default;
                importer.sRGBTexture = kind == 0 || kind == 3 || kind == 4;
                importer.wrapMode = kind == 4 ? TextureWrapMode.Clamp : TextureWrapMode.Repeat;
                importer.anisoLevel = 8;
                importer.filterMode = FilterMode.Trilinear;
                importer.mipmapEnabled = true;
                importer.npotScale = TextureImporterNPOTScale.None;
                importer.alphaSource = TextureImporterAlphaSource.FromInput;
                importer.alphaIsTransparency = kind == 4;
                importer.maxTextureSize = 2048;
                importer.SaveAndReimport();
            }
            pending.Clear();
        }

        // ------------------------------------------------------------ pixel-font signs

        private static readonly Dictionary<char, string> Font = new()
        {
            { 'A', "01110100011000111111100011000110001" }, { 'B', "11110100011000111110100011000111110" },
            { 'C', "01110100011000010000100001000101110" }, { 'D', "11110100011000110001100011000111110" },
            { 'E', "11111100001000011110100001000011111" }, { 'F', "11111100001000011110100001000010000" },
            { 'G', "01110100011000010111100011000101111" }, { 'H', "10001100011000111111100011000110001" },
            { 'I', "01110001000010000100001000010001110" }, { 'J', "00111000100001000010000101001001100" },
            { 'K', "10001100101010011000101001001010001" }, { 'L', "10000100001000010000100001000011111" },
            { 'M', "10001110111010110101100011000110001" }, { 'N', "10001110011010110011100011000110001" },
            { 'O', "01110100011000110001100011000101110" }, { 'P', "11110100011000111110100001000010000" },
            { 'Q', "01110100011000110001101011001001101" }, { 'R', "11110100011000111110101001001010001" },
            { 'S', "01111100001000001110000010000111110" }, { 'T', "11111001000010000100001000010000100" },
            { 'U', "10001100011000110001100011000101110" }, { 'V', "10001100011000110001100010101000100" },
            { 'W', "10001100011000110101101011101110001" }, { 'X', "10001100010101000100010101000110001" },
            { 'Y', "10001100010101000100001000010000100" }, { 'Z', "11111000010001000100010001000011111" },
            { '0', "01110100011001110101110011000101110" }, { '1', "00100011000010000100001000010001110" },
            { '2', "01110100010000100010001000100011111" }, { '3', "11110000010000101110000010000111110" },
            { '4', "00010001100101010010111110001000010" }, { '5', "11111100001111000001000011000101110" },
            { '6', "00110010001000011110100011000101110" }, { '7', "11111000010001000100010000100001000" },
            { '8', "01110100011000101110100011000101110" }, { '9', "01110100011000101111000010001001100" },
            { '-', "00000000000000011111000000000000000" }, { '>', "10000010000010000010001000100010000" },
            { '<', "00001000100010001000001000001000001" }, { '/', "00001000010001000100010001000010000" },
            { '.', "00000000000000000000000000000000100" }, { ' ', "00000000000000000000000000000000000" },
        };

        /// <summary>White pixel-font text with alpha, framed top and bottom. Returns the asset path (texture aspect = sign aspect).</summary>
        public static string QueueSign(string text)
        {
            Directory.CreateDirectory(Dir);
            string safe = text.Replace(' ', '_').Replace('>', 'R').Replace('<', 'L').Replace('/', 'S').Replace('.', 'D');
            string path = $"{Dir}/SignHD_{safe}_{Version}.png";
            if (File.Exists(path)) return path;

            const int scale = 16, pad = 3; // 16 px per LED dot: the 2-px dot gaps survive mip-mapping instead of breaking the glyphs up
            int cols = text.Length * 6 - 1 + pad * 2, rows = 7 + pad * 2;
            int w = cols * scale, h = rows * scale;
            var px = new Color[w * h];
            for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                int cxp = x / scale, cyp = rows - 1 - y / scale; // cell coordinates, top-left origin
                bool on = cyp == 0 || cyp == rows - 1; // frame bars
                int tx = cxp - pad, ty = cyp - pad;
                if (tx >= 0 && ty >= 0 && ty < 7 && tx < text.Length * 6 - 1 && tx % 6 < 5)
                {
                    string glyph = Font.TryGetValue(text[tx / 6], out var g) ? g : Font[' '];
                    on = glyph[ty * 5 + tx % 6] == '1';
                }
                // Leave a 1-px gap inside each cell so the glyphs read as LED dots.
                bool gap = x % scale >= scale - 2 || y % scale < 2;
                px[y * w + x] = new Color(1f, 1f, 1f, on && !gap ? 1f : 0f);
            }
            Save(path, w, h, px, 4);
            return path;
        }

        /// <summary>Vertical alpha gradient used by the light-cone material.</summary>
        public static string QueueGradient()
        {
            Directory.CreateDirectory(Dir);
            string path = $"{Dir}/Gradient_{Version}.png";
            if (File.Exists(path)) return path;
            const int w = 4, h = 64;
            var px = new Color[w * h];
            for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                float t = (y + 0.5f) / h; // uv.y: 0 top of the cone → 1 bottom
                px[y * w + x] = new Color(1f, 1f, 1f, Mathf.Pow(1f - t, 1.6f));
            }
            Save(path, w, h, px, 4);
            return path;
        }
    }
}
