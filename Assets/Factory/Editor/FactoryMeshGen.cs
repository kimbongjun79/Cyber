using System.Collections.Generic;
using UnityEngine;

namespace CyberFactory.EditorTools
{
    /// <summary>Procedural meshes for the factory kit: chamfered boxes, bevelled cylinders, quads and light cones. UVs are in metres × uvScale.</summary>
    internal static class FactoryMeshGen
    {
        private static readonly List<Vector3> verts = new();
        private static readonly List<Vector3> normals = new();
        private static readonly List<Vector2> uvs = new();
        private static readonly List<int> tris = new();

        private static void Begin()
        {
            verts.Clear();
            normals.Clear();
            uvs.Clear();
            tris.Clear();
        }

        private static Mesh End(string name)
        {
            var mesh = new Mesh { name = name };
            mesh.SetVertices(verts);
            mesh.SetNormals(normals);
            mesh.SetUVs(0, uvs);
            mesh.SetTriangles(tris, 0);
            mesh.RecalculateBounds();
            mesh.RecalculateTangents();
            return mesh;
        }

        private static Vector2 PlanarUV(Vector3 p, Vector3 normal, float scale)
        {
            float ax = Mathf.Abs(normal.x), ay = Mathf.Abs(normal.y), az = Mathf.Abs(normal.z);
            if (ay >= ax && ay >= az) return new Vector2(p.x, p.z) * scale;
            if (ax >= az) return new Vector2(p.z, p.y) * scale;
            return new Vector2(p.x, p.y) * scale;
        }

        /// <summary>Flat-shaded convex polygon; winding is fixed up so the face points along <paramref name="outward"/>.</summary>
        private static void Poly(Vector3 outward, Vector3 uvOrigin, float uvScale, params Vector3[] pts)
        {
            Vector3 normal = Vector3.Cross(pts[1] - pts[0], pts[2] - pts[0]).normalized;
            bool flip = Vector3.Dot(normal, outward) < 0f;
            if (flip) normal = -normal;
            int b = verts.Count;
            foreach (var p in pts)
            {
                verts.Add(p);
                normals.Add(normal);
                uvs.Add(PlanarUV(p + uvOrigin, normal, uvScale));
            }
            for (int i = 1; i < pts.Length - 1; i++)
            {
                tris.Add(b);
                tris.Add(flip ? b + i + 1 : b + i);
                tris.Add(flip ? b + i : b + i + 1);
            }
        }

        /// <summary>Box centred on the origin with chamfered edges. <paramref name="uvOrigin"/> shifts the planar UVs (world position for seamless static walls).</summary>
        public static Mesh ChamferBox(Vector3 size, float chamfer, float uvScale, Vector3 uvOrigin)
        {
            Begin();
            Vector3 h = size * 0.5f;
            float c = Mathf.Min(chamfer, Mathf.Min(h.x, Mathf.Min(h.y, h.z)) * 0.45f);

            for (int axis = 0; axis < 3; axis++)
            for (int s = -1; s <= 1; s += 2)
            {
                int u = (axis + 1) % 3, w = (axis + 2) % 3;
                Vector3 Corner(float su, float sw)
                {
                    var p = Vector3.zero;
                    p[axis] = s * h[axis];
                    p[u] = su * (h[u] - c);
                    p[w] = sw * (h[w] - c);
                    return p;
                }
                var o = Vector3.zero;
                o[axis] = s;
                Poly(o, uvOrigin, uvScale, Corner(-1, -1), Corner(1, -1), Corner(1, 1), Corner(-1, 1));
            }

            if (c > 0.0005f)
            {
                for (int a = 0; a < 3; a++)
                for (int sa = -1; sa <= 1; sa += 2)
                for (int sb = -1; sb <= 1; sb += 2)
                {
                    int b = (a + 1) % 3, w = (a + 2) % 3;
                    Vector3 Edge(bool onA, float sw)
                    {
                        var p = Vector3.zero;
                        p[a] = sa * (onA ? h[a] : h[a] - c);
                        p[b] = sb * (onA ? h[b] - c : h[b]);
                        p[w] = sw * (h[w] - c);
                        return p;
                    }
                    var o = Vector3.zero;
                    o[a] = sa;
                    o[b] = sb;
                    Poly(o, uvOrigin, uvScale, Edge(true, -1), Edge(false, -1), Edge(false, 1), Edge(true, 1));
                }

                for (int sx = -1; sx <= 1; sx += 2)
                for (int sy = -1; sy <= 1; sy += 2)
                for (int sz = -1; sz <= 1; sz += 2)
                {
                    Poly(new Vector3(sx, sy, sz), uvOrigin, uvScale,
                        new Vector3(sx * h.x, sy * (h.y - c), sz * (h.z - c)),
                        new Vector3(sx * (h.x - c), sy * h.y, sz * (h.z - c)),
                        new Vector3(sx * (h.x - c), sy * (h.y - c), sz * h.z));
                }
            }
            return End("ChamferBox");
        }

        /// <summary>Cylinder along +y with its base at y = 0, optional bevel on both rims. Smooth around, flat caps.</summary>
        public static Mesh Cylinder(float radius, float height, int segments, float bevel, float uvScale)
        {
            Begin();
            bevel = Mathf.Min(bevel, Mathf.Min(radius, height * 0.5f) * 0.45f);
            var profile = new List<Vector2>(); // (radius, y)
            if (bevel > 0.0005f)
            {
                profile.Add(new Vector2(radius - bevel, 0f));
                profile.Add(new Vector2(radius, bevel));
                profile.Add(new Vector2(radius, height - bevel));
                profile.Add(new Vector2(radius - bevel, height));
            }
            else
            {
                profile.Add(new Vector2(radius, 0f));
                profile.Add(new Vector2(radius, height));
            }

            for (int k = 0; k < profile.Count - 1; k++)
            {
                Vector2 p0 = profile[k], p1 = profile[k + 1];
                // Normal of the profile segment in (radial, y) space.
                Vector2 d = (p1 - p0).normalized;
                Vector2 pn = new Vector2(d.y, -d.x);
                int b = verts.Count;
                for (int i = 0; i <= segments; i++)
                {
                    float a = i * Mathf.PI * 2f / segments;
                    float cs = Mathf.Cos(a), sn = Mathf.Sin(a);
                    var nrm = new Vector3(cs * pn.x, pn.y, sn * pn.x).normalized;
                    verts.Add(new Vector3(cs * p0.x, p0.y, sn * p0.x));
                    normals.Add(nrm);
                    uvs.Add(new Vector2(a * radius, p0.y) * uvScale);
                    verts.Add(new Vector3(cs * p1.x, p1.y, sn * p1.x));
                    normals.Add(nrm);
                    uvs.Add(new Vector2(a * radius, p1.y) * uvScale);
                }
                for (int i = 0; i < segments; i++)
                {
                    int i0 = b + i * 2, i1 = i0 + 1, i2 = i0 + 2, i3 = i0 + 3;
                    Vector3 outward = normals[i0];
                    Tri(i0, i1, i2, outward);
                    Tri(i2, i1, i3, outward);
                }
            }

            Cap(profile[0].x, 0f, Vector3.down, segments, uvScale);
            Cap(profile[profile.Count - 1].x, height, Vector3.up, segments, uvScale);
            return End("Cylinder");
        }

        private static void Cap(float radius, float y, Vector3 normal, int segments, float uvScale)
        {
            int b = verts.Count;
            verts.Add(new Vector3(0f, y, 0f));
            normals.Add(normal);
            uvs.Add(Vector2.zero);
            for (int i = 0; i <= segments; i++)
            {
                float a = i * Mathf.PI * 2f / segments;
                var p = new Vector3(Mathf.Cos(a) * radius, y, Mathf.Sin(a) * radius);
                verts.Add(p);
                normals.Add(normal);
                uvs.Add(new Vector2(p.x, p.z) * uvScale);
            }
            for (int i = 0; i < segments; i++) Tri(b, b + 1 + i, b + 2 + i, normal);
        }

        private static void Tri(int i0, int i1, int i2, Vector3 outward)
        {
            Vector3 n = Vector3.Cross(verts[i1] - verts[i0], verts[i2] - verts[i0]);
            tris.Add(i0);
            if (Vector3.Dot(n, outward) >= 0f)
            {
                tris.Add(i1);
                tris.Add(i2);
            }
            else
            {
                tris.Add(i2);
                tris.Add(i1);
            }
        }

        /// <summary>Quad in the XY plane facing −z (like Unity's Quad), UVs 0..uRepeat / 0..vRepeat.</summary>
        public static Mesh Quad(float width, float height, float uRepeat, float vRepeat)
        {
            Begin();
            float hw = width * 0.5f, hh = height * 0.5f;
            verts.Add(new Vector3(-hw, -hh, 0f));
            verts.Add(new Vector3(-hw, hh, 0f));
            verts.Add(new Vector3(hw, hh, 0f));
            verts.Add(new Vector3(hw, -hh, 0f));
            uvs.Add(new Vector2(0f, 0f));
            uvs.Add(new Vector2(0f, vRepeat));
            uvs.Add(new Vector2(uRepeat, vRepeat));
            uvs.Add(new Vector2(uRepeat, 0f));
            for (int i = 0; i < 4; i++) normals.Add(Vector3.back);
            Tri(0, 1, 2, Vector3.back);
            Tri(0, 2, 3, Vector3.back);
            return End("Quad");
        }

        /// <summary>Open frustum hanging from y = 0 down to −height; uv.y runs 0 (top) → 1 (bottom) for an alpha fade.</summary>
        public static Mesh LightCone(float topRadius, float bottomRadius, float height, int segments)
        {
            Begin();
            for (int i = 0; i <= segments; i++)
            {
                float a = i * Mathf.PI * 2f / segments;
                float cs = Mathf.Cos(a), sn = Mathf.Sin(a);
                var nrm = new Vector3(cs, 0.3f, sn).normalized;
                verts.Add(new Vector3(cs * topRadius, 0f, sn * topRadius));
                normals.Add(nrm);
                uvs.Add(new Vector2((float)i / segments, 0f));
                verts.Add(new Vector3(cs * bottomRadius, -height, sn * bottomRadius));
                normals.Add(nrm);
                uvs.Add(new Vector2((float)i / segments, 1f));
            }
            for (int i = 0; i < segments; i++)
            {
                int i0 = i * 2;
                Tri(i0, i0 + 1, i0 + 2, normals[i0]);
                Tri(i0 + 2, i0 + 1, i0 + 3, normals[i0]);
            }
            return End("LightCone");
        }
    }
}
