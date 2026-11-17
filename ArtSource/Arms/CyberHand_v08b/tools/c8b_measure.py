"""Silhouette size of an arm file by true cross sections (read-only), rest pose, game meshes (CA3_ / CA4_ / CA8_):
  fingers: the triangles bound to each finger bone (rigid parts, one bone per vertex) cut by planes across the bone at y = 40 / 50 / 60 %
           of its length; width = X extent, thickness = Z extent of the section polylines (maximum over the three planes);
  hand:    Hand.R triangles, planes y = 30 / 45 / 60 mm;
  forearm: all triangles in the Forearm.R rest frame, planes y = 135 (mid forearm), 215 (wrist cuff), 240 (wrist ring); max radius too.
(v04 measured vertices in a slab; panels with long faces have no vertices mid-span, so v05 measures edge / plane intersections and v03 /
 v04 are re-measured with the same script.)
  blender -b --factory-startup --disable-autoexec <CyberArm_v0X.blend> --python tools/c8b_measure.py -- OUT.json"""
import bpy, sys, json
import numpy as np
OUT = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["RArm_Rig"]; RB = rig.data.bones
meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name.split("_")[0] in ("CA3", "CA4", "CA5", "CA6", "CA7", "CA8") and "High" not in o.name and o.users_collection]
TRI = {}; ALL = []
for o in meshes:
    me = o.data; me.calc_loop_triangles(); M = np.array(o.matrix_world); names = {g.index: g.name for g in o.vertex_groups}
    V = np.array([(M @ np.array([*v.co, 1.0]))[:3] for v in me.vertices])
    dom = [names[max(v.groups, key=lambda g: g.weight).group] if v.groups else None for v in me.vertices]
    T = np.array([tuple(t.vertices) for t in me.loop_triangles])
    for t in T:
        TRI.setdefault(dom[t[0]], []).append(V[t])
    ALL.append(V[T])
ALL = np.concatenate(ALL)


def section(tris_world, Minv, y):
    """points where triangle edges cross the plane y (local mm)."""
    P = (tris_world @ Minv[:3, :3].T + Minv[:3, 3]) * 1000.0
    out = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        pa, pb = P[:, a], P[:, b]; da, db = pa[:, 1] - y, pb[:, 1] - y
        m = (da * db) < 0
        t = da[m] / (da[m] - db[m]); out.append(pa[m] + (pb[m] - pa[m]) * t[:, None])
    return np.concatenate(out) if out else np.zeros((0, 3))


res = {"file": bpy.data.filepath, "method": "triangle-edge / plane intersections", "bones": {}, "forearm_sections": {}}
for b in RB:
    if b.name not in TRI or not any(b.name.startswith(c) for c in ("Index", "Middle", "Ring", "Pinky", "Thumb", "Hand")):
        continue
    Mi = np.linalg.inv(np.array(rig.matrix_world @ b.matrix_local)); L = b.length * 1000.0
    ys = (30.0, 45.0, 60.0) if b.name == "Hand.R" else (0.4 * L, 0.5 * L, 0.6 * L)
    tr = np.array(TRI[b.name]); best = None
    for y in ys:
        S = section(tr, Mi, y)
        if len(S):
            w, t = float(np.ptp(S[:, 0])), float(np.ptp(S[:, 2]))
            best = (max(best[0], w), max(best[1], t), min(best[2], S[:, 2].min()), max(best[3], S[:, 2].max())) if best else (w, t, S[:, 2].min(), S[:, 2].max())
    res["bones"][b.name] = {"mid_width_mm": round(best[0], 2), "mid_thickness_mm": round(best[1], 2), "back_z_mm": round(float(best[2]), 2),
                            "palm_z_mm": round(float(best[3]), 2), "planes_y_mm": [round(y, 1) for y in ys]}
Fi = np.linalg.inv(np.array(rig.matrix_world @ RB["Forearm.R"].matrix_local))
for nm, y in {"mid_forearm_y135": 135.0, "wrist_cuff_y215": 215.0, "wrist_ring_y240": 240.0}.items():
    S = section(ALL, Fi, y)
    res["forearm_sections"][nm] = {"width_mm": round(float(np.ptp(S[:, 0])), 2), "thickness_mm": round(float(np.ptp(S[:, 2])), 2),
                                   "max_radius_mm": round(float(np.sqrt(S[:, 0] ** 2 + S[:, 2] ** 2).max()), 2)}
json.dump(res, open(OUT, "w"), indent=1)
print("C5MEAS", len(res["bones"]), json.dumps(res["forearm_sections"]))
