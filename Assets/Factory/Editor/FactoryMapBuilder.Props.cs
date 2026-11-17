using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace CyberFactory.EditorTools
{
    /// <summary>
    /// Composite props for the factory map. Each prop is a root object carrying the gameplay colliders (simple boxes, same
    /// footprint as the grey-box) plus detailed visual parts that are baked into one multi-material mesh.
    /// </summary>
    public static partial class FactoryMapBuilder
    {
        // ---------------------------------------------------------------- part helpers

        private static GameObject RootAt(Transform parent, string name, Vector3 position, float yaw = 0f)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(position, Quaternion.Euler(0f, yaw, 0f));
            return go;
        }

        private static void Collide(GameObject root, Vector3 center, Vector3 size)
        {
            var box = root.AddComponent<BoxCollider>();
            box.center = center;
            box.size = size;
        }

        private static Transform Parts(GameObject root)
        {
            var t = root.transform.Find("__parts");
            if (t == null)
            {
                t = new GameObject("__parts").transform;
                t.SetParent(root.transform, false);
            }
            return t;
        }

        private static void AddPart(GameObject root, Mesh mesh, Material mat, Vector3 position, Quaternion rotation)
        {
            var go = new GameObject("p");
            go.transform.SetParent(Parts(root), false);
            go.transform.localPosition = position;
            go.transform.localRotation = rotation;
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            go.AddComponent<MeshRenderer>().sharedMaterial = mat;
        }

        /// <summary>Part: chamfered box (local centre, size).</summary>
        private static void PB(GameObject root, Material mat, Vector3 center, Vector3 size, float chamfer = 0.02f, Quaternion? rot = null)
        {
            AddPart(root, TempBox(size, chamfer, UvScale(mat)), mat, center, rot ?? Quaternion.identity);
        }

        /// <summary>Part: cylinder starting at <paramref name="basePos"/> and extending <paramref name="length"/> along <paramref name="axis"/>.</summary>
        private static void PC(GameObject root, Material mat, Vector3 basePos, float radius, float length, Vector3 axis, int segments = 16, float bevel = 0f)
        {
            AddPart(root, TempCylinder(radius, length, segments, bevel, UvScale(mat)), mat, basePos, Quaternion.FromToRotation(Vector3.up, axis.normalized));
        }

        /// <summary>Part: textured quad facing local −z before <paramref name="rot"/>.</summary>
        private static void PQ(GameObject root, Material mat, Vector3 center, Quaternion rot, float width, float height, float uRepeat = 1f, float vRepeat = 1f)
        {
            AddPart(root, TempQuad(width, height, uRepeat, vRepeat), mat, center, rot);
        }

        /// <summary>Merges all parts of <paramref name="root"/> into one mesh (one sub-mesh per material) stored in the generated mesh asset.</summary>
        private static void Bake(GameObject root)
        {
            var parts = root.transform.Find("__parts");
            if (parts == null) return;
            var groups = new Dictionary<Material, List<CombineInstance>>();
            var order = new List<Material>();
            Matrix4x4 toRoot = root.transform.worldToLocalMatrix;
            foreach (var filter in parts.GetComponentsInChildren<MeshFilter>())
            {
                var mat = filter.GetComponent<MeshRenderer>().sharedMaterial;
                if (!groups.TryGetValue(mat, out var list))
                {
                    list = new List<CombineInstance>();
                    groups[mat] = list;
                    order.Add(mat);
                }
                list.Add(new CombineInstance { mesh = filter.sharedMesh, transform = toRoot * filter.transform.localToWorldMatrix });
            }

            var subs = new List<CombineInstance>();
            foreach (var mat in order)
            {
                var sub = new Mesh { indexFormat = IndexFormat.UInt32 };
                sub.CombineMeshes(groups[mat].ToArray(), true, true);
                subs.Add(new CombineInstance { mesh = sub, transform = Matrix4x4.identity });
            }
            var final = new Mesh { name = root.name, indexFormat = IndexFormat.UInt32 };
            final.CombineMeshes(subs.ToArray(), false, false);
            final.RecalculateBounds();
            foreach (var s in subs) Object.DestroyImmediate(s.mesh);
            Object.DestroyImmediate(parts.gameObject);

            StoreMesh(final);
            root.AddComponent<MeshFilter>().sharedMesh = final;
            root.AddComponent<MeshRenderer>().sharedMaterials = order.ToArray();
        }

        // ---------------------------------------------------------------- logistics props

        /// <summary>ISO-style shipping container (VARCO model), 2.5 × 2.6 × 6 m, long axis = local z.</summary>
        private static GameObject Container(Transform parent, string name, Vector3 basePos, float yaw, Material paint)
        {
            var root = RootAt(parent, name, W(basePos), yaw);
            Collide(root, new Vector3(0f, 1.3f, 0f), new Vector3(2.5f, 2.6f, 6f));
            PropModel(root, "container", Vector3.zero, new Vector3(2.5f, 2.6f, 6f), 0f, paint);
            // Tracking tag on each long side.
            foreach (int sx in new[] { -1, 1 })
                PB(root, neonCyanMat, new Vector3(sx * 1.26f, 2.05f, -2.1f), new Vector3(0.02f, 0.12f, 0.5f), 0f);
            Bake(root);
            return root;
        }

        /// <summary>Cargo pod riding an AGV cart (VARCO model); used as low cover. The collider is the full <paramref name="size"/> box.</summary>
        private static void Pod(Transform parent, string name, Vector3 basePos, Vector3 size, float yaw, Material stripe = null)
        {
            var root = RootAt(parent, name, W(basePos), yaw);
            Collide(root, new Vector3(0f, size.y * 0.5f, 0f), size);
            PropModel(root, "pod", Vector3.zero, size);
            PB(root, stripe != null ? stripe : neonCyanMat, new Vector3(0f, size.y + 0.012f, -size.z * 0.3f), new Vector3(0.3f, 0.02f, 0.06f), 0f);
            Bake(root);
        }

        /// <summary>Munitions crate on a pallet (VARCO model), 1.3 × 1.25 × 2 m low cover, long axis = local z.</summary>
        private static void AmmoCrate(Transform parent, string name, Vector3 basePos, float yaw, Material stripe = null)
        {
            var size = new Vector3(1.3f, 1.25f, 2f);
            var root = RootAt(parent, name, W(basePos), yaw);
            Collide(root, new Vector3(0f, size.y * 0.5f, 0f), size);
            PropModel(root, "ammocrate", Vector3.zero, size);
            PB(root, stripe != null ? stripe : neonCyanMat, new Vector3(0f, size.y + 0.012f, -size.z * 0.3f), new Vector3(0.3f, 0.02f, 0.06f), 0f);
            Bake(root);
        }

        /// <summary>Finished heavy rail cannon on its transport cradle (VARCO model), about 1.7 × 2 × 5.4 m, barrel along local z.</summary>
        private static void Cannon(Transform parent, string name, Vector3 basePos, float yaw)
        {
            var root = RootAt(parent, name, W(basePos), yaw);
            Collide(root, new Vector3(0f, 1f, 0f), new Vector3(1.7f, 2f, 5.4f));
            PropModel(root, "cannon", Vector3.zero, new Vector3(0f, 0f, 5.4f));
        }

        /// <summary>Unpowered android product standing on a jig on the belt (arms along the belt). Box collider.</summary>
        private static void BeltAndroid(Transform parent, string name, Vector3 basePos)
        {
            var root = RootAt(parent, name, W(basePos));
            Collide(root, new Vector3(0f, 1f, 0f), new Vector3(0.7f, 2f, 2.2f));
            PB(root, frameMat, new Vector3(0f, 0.04f, 0f), new Vector3(0.9f, 0.08f, 0.9f), 0.02f);
            PB(root, neonMagentaMat, new Vector3(0f, 0.085f, 0f), new Vector3(0.5f, 0.012f, 0.5f), 0f);
            PropModel(root, AndroidUnit, new Vector3(0f, 0.08f, 0f), new Vector3(0f, 1.9f, 0f), 90f);
            Bake(root);
        }

        /// <summary>Finished sentry turret riding the belt (product, not an enemy). Box collider.</summary>
        private static void BeltTurret(Transform parent, string name, Vector3 basePos, float yaw)
        {
            var root = RootAt(parent, name, W(basePos), yaw);
            Collide(root, new Vector3(0f, 0.7f, 0f), new Vector3(1.2f, 1.4f, 1.2f));
            PropModel(root, "turret", Vector3.zero, new Vector3(0f, 1.4f, 0f));
        }

        /// <summary>
        /// Free-standing standby bay: a lit spine wall with two unpowered androids docked on each side (four units).
        /// High cover, 1.9 × 2.6 × 5.4 m, long axis = local z. Stands clear of the walls so wall runs stay open.
        /// </summary>
        private static void StandbyBay(Transform parent, string name, Vector3 basePos, float yaw)
        {
            var root = RootAt(parent, name, W(basePos), yaw);
            Collide(root, new Vector3(0f, 1.3f, 0f), new Vector3(1.9f, 2.6f, 5.4f));
            PB(root, machineMat, new Vector3(0f, 0.09f, 0f), new Vector3(1.9f, 0.18f, 5.4f), 0.04f);
            PB(root, hazardMat, new Vector3(0f, 0.1f, 0f), new Vector3(1.92f, 0.08f, 5.42f), 0.005f);
            PB(root, panelMat, new Vector3(0f, 1.35f, 0f), new Vector3(0.22f, 2.34f, 5.2f), 0.03f);
            PB(root, frameMat, new Vector3(0f, 2.52f, 0f), new Vector3(1.5f, 0.16f, 5.4f), 0.03f);
            foreach (int side in new[] { -1, 1 })
            {
                PB(root, neonWhiteMat, new Vector3(side * 0.6f, 2.43f, 0f), new Vector3(0.12f, 0.03f, 4.8f), 0f); // down-light bar over each row
                foreach (float z in new[] { -1.3f, 1.3f })
                {
                    PB(root, neonCyanMat, new Vector3(side * 0.115f, 1.3f, z), new Vector3(0.02f, 1.9f, 0.5f), 0f);          // back-light panel
                    PB(root, frameMat, new Vector3(side * 0.3f, 1.55f, z), new Vector3(0.4f, 0.1f, 0.5f), 0.02f);            // shoulder clamp
                    PB(root, neonMagentaMat, new Vector3(side * 0.52f, 0.185f, z), new Vector3(0.5f, 0.012f, 0.5f), 0f);     // dock pad
                    PropModel(root, AndroidUnit, new Vector3(side * 0.5f, 0.18f, z), new Vector3(0f, 1.95f, 0f), side > 0 ? 90f : -90f).name = $"Unit_{side}_{z:0}";
                }
                foreach (float z in new[] { -2.66f, 0f, 2.66f })
                    PB(root, frameMat, new Vector3(side * 0.42f, 1.35f, z), new Vector3(0.64f, 2.34f, 0.08f), 0.02f);         // dividers
            }
            Bake(root);
        }

        /// <summary>Three munitions crates stacked two-and-one: high cover 2.7 × 2.5 × 2 m with a 1.25 m step on each side (a way up).</summary>
        private static void CrateStack(Transform parent, string name, Vector3 basePos, float yaw)
        {
            var root = RootAt(parent, name, W(basePos), yaw);
            Collide(root, new Vector3(0f, 0.625f, 0f), new Vector3(2.7f, 1.25f, 2f));
            Collide(root, new Vector3(0f, 1.875f, 0f), new Vector3(2f, 1.25f, 1.3f));
            var crate = new Vector3(1.3f, 1.25f, 2f);
            PropModel(root, "ammocrate", new Vector3(-0.68f, 0f, 0f), crate).name = "Crate_L";
            PropModel(root, "ammocrate", new Vector3(0.68f, 0f, 0f), crate).name = "Crate_R";
            PropModel(root, "ammocrate", new Vector3(0f, 1.25f, 0f), crate, 90f).name = "Crate_Top";
        }

        /// <summary>Concrete traffic barrier, 3 × 0.95 × 0.6 m low cover, long axis = local x.</summary>
        private static void Barrier(Transform parent, string name, Vector3 basePos, float yaw)
        {
            var root = RootAt(parent, name, W(basePos), yaw);
            Collide(root, new Vector3(0f, 0.475f, 0f), new Vector3(3f, 0.95f, 0.6f));
            PB(root, floorMat, new Vector3(0f, 0.2f, 0f), new Vector3(3f, 0.4f, 0.6f), 0.05f);
            PB(root, floorMat, new Vector3(0f, 0.66f, 0f), new Vector3(3f, 0.58f, 0.34f), 0.05f);
            PB(root, hazardMat, new Vector3(0f, 0.3f, 0f), new Vector3(3.01f, 0.14f, 0.61f), 0.005f);
            Bake(root);
        }

        /// <summary>Machine cabinet with a status screen: high cover of the given size (default 2.2 × 2.4 × 1.6 m), screen on the local −z face.</summary>
        private static void MachineBlock(Transform parent, string name, Vector3 basePos, float yaw, Vector3? size = null)
        {
            Vector3 s = size ?? new Vector3(2.2f, 2.4f, 1.6f);
            var root = RootAt(parent, name, W(basePos), yaw);
            Collide(root, new Vector3(0f, s.y * 0.5f, 0f), s);
            PB(root, machineMat, new Vector3(0f, s.y * 0.5f, 0f), s, 0.06f);
            PB(root, hazardMat, new Vector3(0f, 0.12f, 0f), new Vector3(s.x + 0.02f, 0.2f, s.z + 0.02f), 0.005f);
            PB(root, panelMat, new Vector3(0f, s.y * 0.6f, -s.z * 0.5f - 0.02f), new Vector3(s.x * 0.8f, s.y * 0.5f, 0.06f), 0.02f);
            PQ(root, screenMat, new Vector3(0f, s.y * 0.62f, -s.z * 0.5f - 0.056f), Quaternion.identity, s.x * 0.6f, s.y * 0.3f);
            PB(root, neonMagentaMat, new Vector3(0f, s.y + 0.01f, 0f), new Vector3(s.x * 0.7f, 0.02f, 0.08f), 0f);
            foreach (int sx in new[] { -1, 1 })
                PB(root, frameMat, new Vector3(sx * (s.x * 0.5f + 0.02f), s.y * 0.5f, 0f), new Vector3(0.06f, s.y * 0.7f, s.z * 0.5f), 0.01f);
            Bake(root);
        }

        /// <summary>Structural steel column to the ceiling, 0.9 × 0.9 m: breaks long sightlines and gives a body-width of high cover.</summary>
        private static void Column(Transform parent, string name, Vector3 basePos, float ceilingY)
        {
            var root = RootAt(parent, name, W(basePos));
            Collide(root, new Vector3(0f, ceilingY * 0.5f, 0f), new Vector3(0.9f, ceilingY, 0.9f));
            PB(root, panelMat, new Vector3(0f, ceilingY * 0.5f, 0f), new Vector3(0.8f, ceilingY, 0.8f), 0.04f);
            PB(root, hazardMat, new Vector3(0f, 0.6f, 0f), new Vector3(0.9f, 1.2f, 0.9f), 0.03f);
            PB(root, frameMat, new Vector3(0f, ceilingY - 0.3f, 0f), new Vector3(1.3f, 0.6f, 1.3f), 0.05f);
            PB(root, neonYellowMat, new Vector3(0f, 1.24f, 0f), new Vector3(0.92f, 0.04f, 0.92f), 0f);
            Bake(root);
        }

        /// <summary>
        /// Observation post just inside a room entrance: 1.1 m solid base with armoured smoked glass up to 3 m (<paramref name="width"/>
        /// along local x), short solid wings and a canopy on the local +z side (the door side). The colliders cover the glass, so
        /// enemy sight rays — also from catwalks and drones — stop at it while the player looks through: a place to read the room unseen.
        /// </summary>
        private static void GlassScreen(Transform parent, string name, Vector3 centerPos, float yaw, float width)
        {
            var root = RootAt(parent, name, W(centerPos), yaw);
            Collide(root, new Vector3(0f, 1.5f, 0f), new Vector3(width, 3f, 0.35f));
            Collide(root, new Vector3(0f, 3.07f, 1.05f), new Vector3(width, 0.14f, 2.1f));
            PB(root, machineMat, new Vector3(0f, 0.55f, 0f), new Vector3(width, 1.1f, 0.35f), 0.04f);
            PB(root, hazardMat, new Vector3(0f, 0.12f, 0f), new Vector3(width + 0.02f, 0.2f, 0.37f), 0.005f);
            PB(root, glassMat, new Vector3(0f, 2.03f, 0f), new Vector3(width - 0.3f, 1.86f, 0.06f), 0f);
            PB(root, frameMat, new Vector3(0f, 3.07f, 1.05f), new Vector3(width, 0.14f, 2.1f), 0.03f);
            PB(root, neonCyanMat, new Vector3(0f, 2.99f, 1.05f), new Vector3(width - 1f, 0.02f, 0.1f), 0f);
            foreach (int sx in new[] { -1, 1 })
            {
                float x = sx * (width * 0.5f - 0.15f);
                Collide(root, new Vector3(x, 1.5f, 0.75f), new Vector3(0.3f, 3f, 1.5f));
                PB(root, frameMat, new Vector3(x, 1.5f, 0f), new Vector3(0.3f, 3f, 0.4f), 0.03f);
                PB(root, machineMat, new Vector3(x, 1.5f, 0.8f), new Vector3(0.24f, 3f, 1.4f), 0.03f);
            }
            PB(root, neonCyanMat, new Vector3(0f, 1.115f, -0.18f), new Vector3(width - 0.7f, 0.03f, 0.02f), 0f);
            Bake(root);
        }

        /// <summary>
        /// Wall dressing without colliders (never blocks a wall run): vertical conduits with junction boxes along a wall.
        /// <paramref name="face"/> is the wall's inner face coordinate, <paramref name="inward"/> ±1 points into the room, a0..a1 the run along the wall (design units).
        /// </summary>
        private static void Conduits(Transform parent, string name, bool wallAlongX, float face, float inward, float a0, float a1, float spacing, float height)
        {
            var root = RootAt(parent, name, Vector3.zero);
            int i = 0;
            for (float a = a0; a <= a1 + 0.01f; a += spacing, i++)
            {
                Vector3 p = wallAlongX ? new Vector3(a * K, 0f, face * K + inward * 0.06f) : new Vector3(face * K + inward * 0.06f, 0f, a * K);
                Vector3 along = wallAlongX ? Vector3.right : Vector3.forward;
                PC(root, pipeMat, p - along * 0.09f, 0.03f, height, Vector3.up, 6);
                PC(root, frameMat, p + along * 0.09f, 0.04f, height, Vector3.up, 6);
                PB(root, i % 2 == 0 ? machineMat : panelMat, p + Vector3.up * (i % 3 == 0 ? 1.5f : 3.4f), wallAlongX ? new Vector3(0.5f, 0.6f, 0.1f) : new Vector3(0.1f, 0.6f, 0.5f), 0.015f);
            }
            Bake(root);
            root.GetComponent<MeshRenderer>().shadowCastingMode = ShadowCastingMode.Off;
        }

        /// <summary>Belt conveyor along z (design units): belt top at 1 m, width 2 design units. One box collider.</summary>
        private static void Conveyor(Transform parent, string name, float x, float z0, float z1)
        {
            float len = (z1 - z0) * K;
            var root = RootAt(parent, name, W(new Vector3(x, 0f, (z0 + z1) * 0.5f)));
            root.transform.localScale = new Vector3(K, 1f, 1f); // parts below are authored 2 m wide
            Collide(root, new Vector3(0f, 0.5f, 0f), new Vector3(2f, 1f, len));
            PB(root, rubberMat, new Vector3(0f, 0.955f, 0f), new Vector3(1.66f, 0.07f, len - 0.3f), 0.01f);
            foreach (int s in new[] { -1, 1 })
            {
                PB(root, frameMat, new Vector3(s * 0.91f, 0.82f, 0f), new Vector3(0.18f, 0.34f, len), 0.03f);
                PB(root, panelMat, new Vector3(s * 0.96f, 0.36f, 0f), new Vector3(0.05f, 0.56f, len - 0.6f), 0.01f);
                PB(root, hazardMat, new Vector3(s * 0.985f, 0.1f, 0f), new Vector3(0.03f, 0.2f, len), 0.005f);
                for (float z = -len * 0.5f + 0.4f; z <= len * 0.5f - 0.3f; z += 4f)
                    PB(root, frameMat, new Vector3(s * 0.86f, 0.33f, z), new Vector3(0.16f, 0.66f, 0.16f), 0.02f);
                PC(root, metalMat, new Vector3(-0.84f, 0.86f, s * (len * 0.5f - 0.14f)), 0.13f, 1.68f, Vector3.right, 14, 0.01f);
            }
            for (float z = -len * 0.5f + 2f; z <= len * 0.5f - 2f; z += 8f)
                PB(root, machineMat, new Vector3(0f, 0.36f, z), new Vector3(1.5f, 0.5f, 0.9f), 0.05f); // drive units under the belt
            Bake(root);
        }

        /// <summary>Six-axis robot arm (VARCO model) on a pedestal at the station, facing the belt at <paramref name="beltX"/>, with a control cabinet behind it.</summary>
        private static void RobotArm(Transform parent, string name, Vector3 stationPos, float beltX)
        {
            float dir = Mathf.Sign(beltX - stationPos.x);
            var root = RootAt(parent, name, W(stationPos));
            Collide(root, new Vector3(0f, 1.1f, 0f), new Vector3(1.3f, 2.2f, 1.3f));
            PropModel(root, "robotarm", Vector3.zero, new Vector3(0f, 3.4f, 0f), dir > 0f ? 90f : -90f);
            // Control cabinet on the station's outer side.
            PB(root, panelMat, new Vector3(-dir * 1.0f, 0.7f, 0f), new Vector3(0.3f, 1.4f, 0.8f), 0.03f);
            PQ(root, screenMat, new Vector3(-dir * 1.155f, 1.0f, 0f), Quaternion.LookRotation(new Vector3(dir, 0f, 0f)), 0.6f, 0.4f);
            Bake(root);
        }

        /// <summary>Glass-walled automated assembly cell filling <paramref name="b"/> (one box collider).</summary>
        private static void AssemblyCell(Transform parent, string name, Bounds b)
        {
            Vector3 s = b.size;
            var root = RootAt(parent, name, new Vector3(b.center.x, b.min.y, b.center.z));
            Collide(root, new Vector3(0f, s.y * 0.5f, 0f), s);
            PB(root, machineMat, new Vector3(0f, 0.2f, 0f), new Vector3(s.x, 0.4f, s.z), 0.05f);
            PB(root, hazardMat, new Vector3(0f, 0.3f, 0f), new Vector3(s.x + 0.02f, 0.14f, s.z + 0.02f), 0.005f);
            PB(root, machineMat, new Vector3(0f, s.y - 0.2f, 0f), new Vector3(s.x, 0.4f, s.z), 0.05f);
            foreach (int sx in new[] { -1, 1 })
            foreach (int sz in new[] { -1, 1 })
                PB(root, frameMat, new Vector3(sx * (s.x * 0.5f - 0.15f), s.y * 0.5f, sz * (s.z * 0.5f - 0.15f)), new Vector3(0.3f, s.y - 0.8f, 0.3f), 0.03f);
            float glassH = s.y - 0.8f;
            foreach (int sz in new[] { -1, 1 })
                PB(root, glassMat, new Vector3(0f, s.y * 0.5f, sz * (s.z * 0.5f - 0.08f)), new Vector3(s.x - 0.6f, glassH, 0.04f), 0f);
            foreach (int sx in new[] { -1, 1 })
                PB(root, glassMat, new Vector3(sx * (s.x * 0.5f - 0.08f), s.y * 0.5f, 0f), new Vector3(0.04f, glassH, s.z - 0.6f), 0f);
            // Machine core inside.
            PB(root, panelMat, new Vector3(0f, 1.5f, 0f), new Vector3(s.x * 0.5f, 2.2f, s.z * 0.5f), 0.06f);
            PB(root, neonMagentaMat, new Vector3(0f, 2.2f, 0f), new Vector3(s.x * 0.5f + 0.03f, 0.1f, s.z * 0.5f + 0.03f), 0f);
            PB(root, neonMagentaMat, new Vector3(0f, 1.0f, 0f), new Vector3(s.x * 0.5f + 0.03f, 0.04f, s.z * 0.5f + 0.03f), 0f);
            PC(root, armMat, new Vector3(0f, 2.6f, 0f), 0.2f, 0.75f, Vector3.up, 12, 0.02f);
            PB(root, armMat, new Vector3(0.5f, 3.0f, 0f), new Vector3(1.2f, 0.16f, 0.2f), 0.03f);
            // Vent stacks on the roof.
            foreach (int sx in new[] { -1, 1 })
                PC(root, frameMat, new Vector3(sx * s.x * 0.25f, s.y, 0f), 0.3f, 0.35f, Vector3.up, 14, 0.03f);
            Bake(root);
        }

        /// <summary>Process tank (VARCO model) of the given body radius with a feed pipe up to <paramref name="ceilingY"/>. Cylinder collider as tall as the model.</summary>
        private static void Tank(Transform parent, string name, Vector3 basePos, float radius, float ceilingY)
        {
            var root = RootAt(parent, name, W(basePos));
            var model = PropModel(root, "tank", Vector3.zero, new Vector3(radius * 2f, 0f, 0f));
            float height = model.GetComponent<LODGroup>().GetLODs()[0].renderers[0].bounds.size.y;
            var col = new GameObject("Collider");
            col.transform.SetParent(root.transform, false);
            col.AddComponent<MeshCollider>().sharedMesh = StoredCylinder(radius, height, 16);
            PC(root, pipeMat, new Vector3(0f, height - 0.3f, 0f), 0.2f, ceilingY - height + 0.3f, Vector3.up, 12);
            Bake(root);
        }

        /// <summary>Exhaust stack: ribbed cylinder with a stepped top and a pipe up to <paramref name="ceilingY"/>. Mesh collider.</summary>
        private static void Chimney(Transform parent, string name, Vector3 basePos, float radius, float height, float ceilingY)
        {
            var root = RootAt(parent, name, W(basePos));
            var col = new GameObject("Collider");
            col.transform.SetParent(root.transform, false);
            col.AddComponent<MeshCollider>().sharedMesh = StoredCylinder(radius, height, 16);
            float body = height * 0.86f;
            PC(root, tankMat, Vector3.zero, radius, body, Vector3.up, 28, 0.08f);
            PC(root, frameMat, Vector3.zero, radius + 0.12f, 0.25f, Vector3.up, 28, 0.04f);
            foreach (float k in new[] { 0.2f, 0.52f, 0.84f })
                PC(root, frameMat, new Vector3(0f, body * k, 0f), radius + 0.05f, 0.12f, Vector3.up, 28, 0.02f);
            PC(root, tankMat, new Vector3(0f, body, 0f), radius * 0.82f, height * 0.08f, Vector3.up, 28, 0.06f);
            PC(root, tankMat, new Vector3(0f, body + height * 0.08f, 0f), radius * 0.5f, height * 0.06f, Vector3.up, 20, 0.05f);
            PC(root, pipeMat, new Vector3(0f, height, 0f), 0.2f, ceilingY - height, Vector3.up, 12);
            PC(root, frameMat, new Vector3(0f, height + 0.6f, 0f), 0.27f, 0.08f, Vector3.up, 12);
            PB(root, neonCyanMat, new Vector3(0f, body * 0.5f, -radius - 0.02f), new Vector3(0.1f, body * 0.5f, 0.03f), 0f);
            PB(root, frameMat, new Vector3(0f, body * 0.5f, -radius - 0.01f), new Vector3(0.22f, body * 0.56f, 0.03f), 0.005f);
            Bake(root);
        }

        /// <summary>Post-and-bar railing occupying the thin box <paramref name="b"/> (collider = b).</summary>
        private static void Railing(Transform parent, string name, Bounds b)
        {
            bool alongX = b.size.x >= b.size.z;
            float len = alongX ? b.size.x : b.size.z;
            float h = b.size.y;
            var root = RootAt(parent, name, new Vector3(b.center.x, b.min.y, b.center.z), alongX ? 90f : 0f);
            Collide(root, new Vector3(0f, h * 0.5f, 0f), new Vector3(0.1f, h, len));
            PB(root, railMat, new Vector3(0f, h - 0.03f, 0f), new Vector3(0.07f, 0.07f, len), 0.015f);
            PB(root, railMat, new Vector3(0f, h * 0.5f, 0f), new Vector3(0.04f, 0.04f, len), 0.01f);
            PB(root, frameMat, new Vector3(0f, 0.07f, 0f), new Vector3(0.02f, 0.14f, len), 0f);
            int posts = Mathf.Max(2, Mathf.RoundToInt(len / 1.5f) + 1);
            for (int i = 0; i < posts; i++)
                PB(root, railMat, new Vector3(0f, h * 0.5f, -len * 0.5f + 0.04f + (len - 0.08f) * i / (posts - 1)), new Vector3(0.06f, h, 0.06f), 0.01f);
            Bake(root);
        }

        /// <summary>Straight pipe with flanges every 3 m (visual only).</summary>
        private static void PipeRun(Transform parent, string name, Vector3 from, Vector3 to, float radius, Material mat)
        {
            from = W(from);
            to = W(to);
            Vector3 d = to - from;
            var root = RootAt(parent, name, from);
            PC(root, mat, Vector3.zero, radius, d.magnitude, d, 12);
            Vector3 n = d.normalized;
            for (float t = 1.5f; t < d.magnitude; t += 3f)
                PC(root, frameMat, n * t, radius * 1.4f, 0.08f, d, 12);
            Bake(root);
        }

        /// <summary>Ceiling I-beams across the room (along x) at the given z positions, plus two long runners.</summary>
        private static void Trusses(Transform parent, string name, float x0, float x1, float z0, float z1, float ceilingY, params float[] zs)
        {
            var root = RootAt(parent, name, new Vector3((x0 + x1) * 0.5f * K, ceilingY, 0f));
            float len = (x1 - x0) * K;
            z0 *= K;
            z1 *= K;
            for (int i = 0; i < zs.Length; i++) zs[i] *= K;
            foreach (float z in zs)
            {
                PB(root, frameMat, new Vector3(0f, -0.3f, z), new Vector3(len, 0.5f, 0.08f), 0.01f);
                PB(root, frameMat, new Vector3(0f, -0.03f, z), new Vector3(len, 0.06f, 0.32f), 0.01f);
                PB(root, frameMat, new Vector3(0f, -0.57f, z), new Vector3(len, 0.06f, 0.32f), 0.01f);
            }
            foreach (float k in new[] { 0.25f, 0.75f })
                PB(root, frameMat, new Vector3(-len * 0.5f + len * k, -0.75f, (z0 + z1) * 0.5f), new Vector3(0.2f, 0.3f, z1 - z0), 0.02f);
            Bake(root);
        }

        /// <summary>Rectangular air duct under the ceiling along z (visual only).</summary>
        private static void Duct(Transform parent, string name, float x, float y, float z0, float z1)
        {
            var root = RootAt(parent, name, W(new Vector3(x, y, (z0 + z1) * 0.5f)));
            float len = (z1 - z0) * K;
            PB(root, ductMat, Vector3.zero, new Vector3(1.2f, 0.7f, len), 0.04f);
            for (float z = -len * 0.5f + 2f; z < len * 0.5f; z += 4f)
            {
                PB(root, frameMat, new Vector3(0f, 0f, z), new Vector3(1.28f, 0.78f, 0.1f), 0.01f);
                PC(root, frameMat, new Vector3(0f, 0.35f, z), 0.02f, 0.6f, Vector3.up, 6);
            }
            Bake(root);
        }

        /// <summary>
        /// Rows of high-bay ceiling lamps over a room: emissive panels (one merged mesh) and baked point lights, so the
        /// general factory lighting costs nothing at runtime.
        /// </summary>
        private static void HighBays(Transform parent, string name, float x0, float x1, float z0, float z1, float ceilingY, float intensity)
        {
            x0 *= K; x1 *= K; z0 *= K; z1 *= K;
            var root = RootAt(parent, name, new Vector3(0f, ceilingY, 0f));
            int nx = Mathf.Max(1, Mathf.RoundToInt((x1 - x0) / 9f)), nz = Mathf.Max(1, Mathf.RoundToInt((z1 - z0) / 9f));
            for (int ix = 0; ix < nx; ix++)
            for (int iz = 0; iz < nz; iz++)
            {
                float x = x0 + (ix + 0.5f) * (x1 - x0) / nx, z = z0 + (iz + 0.5f) * (z1 - z0) / nz;
                PB(root, frameMat, new Vector3(x, -0.45f, z), new Vector3(0.5f, 0.9f, 0.5f), 0.03f);
                PB(root, frameMat, new Vector3(x, -0.95f, z), new Vector3(1.3f, 0.14f, 1.3f), 0.04f);
                PB(root, neonWhiteMat, new Vector3(x, -1.03f, z), new Vector3(1.1f, 0.03f, 1.1f), 0f);
                PointLightAt($"{name}_{ix}_{iz}", new Vector3(x, ceilingY - 1.6f, z), White, Mathf.Max(18f, ceilingY * 2f), intensity);
            }
            Bake(root);
        }

        /// <summary>Hanging lamp: housing + emissive panel + shadow-less fill, a downward spot and a faint light cone.</summary>
        private static void HangingLamp(Transform parent, string name, Vector3 position, float ceilingY, float range, float intensity, bool shadows)
        {
            position = W(position);
            var root = RootAt(parent, "Lamp_" + name, position);
            PC(root, frameMat, new Vector3(-0.5f, 0.16f, 0f), 0.025f, ceilingY - position.y - 0.16f, Vector3.up, 6);
            PC(root, frameMat, new Vector3(0.5f, 0.16f, 0f), 0.025f, ceilingY - position.y - 0.16f, Vector3.up, 6);
            PB(root, frameMat, new Vector3(0f, 0.1f, 0f), new Vector3(1.7f, 0.18f, 0.62f), 0.05f);
            PB(root, neonWhiteMat, new Vector3(0f, 0.005f, 0f), new Vector3(1.5f, 0.03f, 0.46f), 0f);
            Bake(root);

            var spot = new GameObject("Spot").AddComponent<Light>();
            spot.transform.SetParent(root.transform, false);
            spot.transform.localPosition = new Vector3(0f, -0.1f, 0f);
            spot.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
            spot.type = LightType.Spot;
            // Shadow-casting key lamps stay real-time (direct light + shadows on moving characters); the rest are baked.
            spot.lightmapBakeType = shadows ? LightmapBakeType.Mixed : LightmapBakeType.Baked;
            spot.spotAngle = 140f;
            spot.innerSpotAngle = 80f;
            spot.color = White;
            spot.range = range;
            spot.intensity = intensity * 9f;
            spot.shadows = shadows ? LightShadows.Soft : LightShadows.None;
            spot.shadowStrength = 0.85f;

            var fill = new GameObject("Fill").AddComponent<Light>();
            fill.transform.SetParent(root.transform, false);
            fill.transform.localPosition = new Vector3(0f, -0.3f, 0f);
            fill.type = LightType.Point;
            fill.lightmapBakeType = LightmapBakeType.Baked;
            fill.color = White;
            fill.range = range * 0.8f;
            fill.intensity = intensity * 1.6f;
            fill.shadows = LightShadows.None;

            var cone = new GameObject("Cone");
            cone.transform.SetParent(root.transform, false);
            cone.AddComponent<MeshFilter>().sharedMesh = StoredLightCone();
            var renderer = cone.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = coneMat;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
        }

        /// <summary>Hovering cargo drone carrying a parcel (VARCO model, visual only), about 1.8 m long.</summary>
        private static void Drone(Transform parent, string name, Vector3 position, float yaw)
        {
            var root = RootAt(parent, name, W(position), yaw);
            PropModel(root, "drone", new Vector3(0f, -0.6f, 0f), new Vector3(0f, 0f, 1.8f));
        }

        /// <summary>Scanner gate framing a door: two posts and a lintel protruding into the room, neon on the inner faces, zone sign above.</summary>
        private static void Gate(Transform parent, string name, bool wallAlongX, float face, float inward, float d0, float d1, float doorHeight, string text, Color signColor)
        {
            // Local frame: +x along the wall, +z into the room.
            face *= K; d0 *= K; d1 *= K;
            Vector3 origin = wallAlongX ? new Vector3((d0 + d1) * 0.5f, 0f, face) : new Vector3(face, 0f, (d0 + d1) * 0.5f);
            Vector3 into = wallAlongX ? new Vector3(0f, 0f, inward) : new Vector3(inward, 0f, 0f);
            var root = new GameObject(name);
            root.transform.SetParent(parent, false);
            root.transform.SetPositionAndRotation(origin, Quaternion.LookRotation(into));
            float half = (d1 - d0) * 0.5f;
            foreach (int s in new[] { -1, 1 })
            {
                PB(root, machineMat, new Vector3(s * (half + 0.3f), (doorHeight + 0.7f) * 0.5f, 0.2f), new Vector3(0.6f, doorHeight + 0.7f, 0.4f), 0.05f);
                PB(root, hazardMat, new Vector3(s * (half + 0.3f), 0.25f, 0.2f), new Vector3(0.62f, 0.5f, 0.42f), 0.01f);
                PB(root, neonCyanMat, new Vector3(s * (half + 0.3f), doorHeight * 0.5f + 0.4f, 0.41f), new Vector3(0.1f, doorHeight - 0.9f, 0.02f), 0f);
                PB(root, neonCyanMat, new Vector3(s * (half - 0.005f), doorHeight * 0.5f, 0.2f), new Vector3(0.02f, doorHeight - 0.3f, 0.12f), 0f);
            }
            PB(root, machineMat, new Vector3(0f, doorHeight + 0.35f, 0.2f), new Vector3(half * 2f + 1.2f, 0.7f, 0.4f), 0.05f);
            PB(root, neonCyanMat, new Vector3(0f, doorHeight + 0.005f, 0.2f), new Vector3(half * 2f - 0.2f, 0.02f, 0.12f), 0f);
            Bake(root);
            Vector3 signPos = origin + into * 0.45f + Vector3.up * (doorHeight + 0.35f);
            SignAt(parent, name + "_Sign", signPos, into, 0.42f, text, signColor, 3.5f);
        }

        /// <summary>Automated shelf rack filling <paramref name="b"/> with pods on each level (one box collider).</summary>
        private static void Rack(Transform parent, string name, Bounds b)
        {
            Vector3 s = b.size;
            var root = RootAt(parent, name, new Vector3(b.center.x, b.min.y, b.center.z));
            Collide(root, new Vector3(0f, s.y * 0.5f, 0f), s);
            int bays = Mathf.Max(1, Mathf.RoundToInt(s.z / 3f));
            for (int i = 0; i <= bays; i++)
            foreach (int sx in new[] { -1, 1 })
                PB(root, railMat, new Vector3(sx * (s.x * 0.5f - 0.06f), s.y * 0.5f, -s.z * 0.5f + 0.06f + (s.z - 0.12f) * i / bays), new Vector3(0.12f, s.y, 0.12f), 0.015f);
            int levels = Mathf.FloorToInt(s.y / 2f);
            for (int l = 0; l < levels; l++)
            {
                float y = 0.15f + l * 2f;
                PB(root, frameMat, new Vector3(0f, y, 0f), new Vector3(s.x, 0.1f, s.z), 0.015f);
                for (int i = 0; i < bays; i++)
                {
                    float z = -s.z * 0.5f + (i + 0.5f) * s.z / bays;
                    PB(root, podMat, new Vector3(0f, y + 0.75f, z), new Vector3(s.x * 0.8f, 1.3f, s.z / bays * 0.75f), 0.06f);
                    PB(root, (l + i) % 3 == 0 ? neonMagentaMat : neonCyanMat, new Vector3(-s.x * 0.4f - 0.01f, y + 0.3f, z), new Vector3(0.02f, 0.08f, 0.5f), 0f);
                }
            }
            Bake(root);
        }

        /// <summary>Operator console (VARCO model), 3 × 1.2 × 1 m; the operator stands on the local −z side.</summary>
        private static void Console(Transform parent, string name, Vector3 basePos, float yaw)
        {
            var root = RootAt(parent, name, W(basePos), yaw);
            Collide(root, new Vector3(0f, 0.6f, 0f), new Vector3(3f, 1.2f, 1f));
            PropModel(root, "console", Vector3.zero, new Vector3(3f, 1.45f, 1f));
            PB(root, neonCyanMat, new Vector3(0f, 0.06f, -0.52f), new Vector3(2.6f, 0.03f, 0.02f), 0f);
            Bake(root);
        }

        /// <summary>Server rack wall filling <paramref name="b"/> with rack cabinets (VARCO model); <paramref name="frontZ"/> is +1/−1 for the side the doors face.</summary>
        private static void ServerRacks(Transform parent, string name, Bounds b, float frontZ)
        {
            Vector3 s = b.size;
            var root = RootAt(parent, name, new Vector3(b.center.x, b.min.y, b.center.z));
            Collide(root, new Vector3(0f, s.y * 0.5f, 0f), s);
            int units = Mathf.Max(1, Mathf.RoundToInt(s.x / (s.y * 0.38f))); // one cabinet is about 0.38 × its height wide
            float w = s.x / units;
            for (int i = 0; i < units; i++)
                PropModel(root, "server", new Vector3(-s.x * 0.5f + (i + 0.5f) * w, 0f, 0f), new Vector3(w, s.y, s.z), frontZ > 0f ? 180f : 0f).name = $"Model_{i}";
            PB(root, neonCyanMat, new Vector3(0f, s.y + 0.01f, frontZ * (s.z * 0.5f - 0.05f)), new Vector3(s.x, 0.03f, 0.06f), 0f);
            Bake(root);
        }

        /// <summary>Hanging foundry ladle (VARCO model) above the pit; box collider b covers the bucket, cables run to the ceiling.</summary>
        private static void Crucible(Transform parent, string name, Bounds b, float ceilingY)
        {
            var root = RootAt(parent, name, new Vector3(b.center.x, b.min.y, b.center.z));
            Collide(root, new Vector3(0f, b.size.y * 0.5f, 0f), b.size);
            var model = PropModel(root, "crucible", Vector3.zero, new Vector3(0f, 0f, b.size.z));
            float top = model.GetComponent<LODGroup>().GetLODs()[0].renderers[0].bounds.size.y;
            PC(root, rubberMat, new Vector3(0f, top - 0.1f, 0f), 0.06f, ceilingY - b.min.y - top + 0.1f, Vector3.up, 8);
            Bake(root);
        }

        // ---------------------------------------------------------------- signs

        private static readonly Dictionary<string, Material> signMats = new();

        private static Material SignMaterial(string text, Color color, float intensity)
        {
            string key = text + "|" + ColorUtility.ToHtmlStringRGB(color);
            if (signMats.TryGetValue(key, out var cached)) return cached;
            string texPath = FactoryTextureGen.QueueSign(text);
            FactoryTextureGen.Flush();
            var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            string safe = System.IO.Path.GetFileNameWithoutExtension(texPath);
            // Weak scanlines and flicker: at a distance strong ones alias with the LED-dot pattern and the text breaks up.
            var mat = HoloMaterial($"Fac_{safe}_{ColorUtility.ToHtmlStringRGB(color)}", tex, color * intensity, 0.08f, 0.04f);
            signMats[key] = mat;
            return mat;
        }

        /// <summary>Holographic pixel-font sign: quad centred at the design-space point <paramref name="center"/>, readable from the <paramref name="facing"/> side.</summary>
        private static void Sign(Transform parent, string name, Vector3 center, Vector3 facing, float height, string text, Color color, float intensity = 3f) =>
            SignAt(parent, name, W(center), facing, height, text, color, intensity);

        private static void SignAt(Transform parent, string name, Vector3 center, Vector3 facing, float height, string text, Color color, float intensity)
        {
            var mat = SignMaterial(text, color, intensity);
            var tex = (Texture2D)mat.GetTexture("_MainTex");
            float width = height * tex.width / tex.height;
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(center, Quaternion.LookRotation(-facing));
            go.AddComponent<MeshFilter>().sharedMesh = StoredQuad(width, height);
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = mat;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
        }

        /// <summary>Projected floor marking, text top pointing along <paramref name="yaw"/>.</summary>
        private static void FloorSign(Transform parent, string name, Vector3 center, float yaw, float height, string text, Color color)
        {
            var mat = SignMaterial(text, color, 1.2f);
            var tex = (Texture2D)mat.GetTexture("_MainTex");
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(W(center), Quaternion.Euler(90f, yaw, 0f));
            go.AddComponent<MeshFilter>().sharedMesh = StoredQuad(height * tex.width / tex.height, height);
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = mat;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
        }
    }
}
