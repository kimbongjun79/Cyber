"""Forearm size profile (read-only): rest pose, game meshes (CA*_ without High), every vertex whose dominant bone is a forearm bone
(Forearm.R and its children, Mech_Sleeve*, Mech_Ana_P* / H* / Hyd*), in the Forearm.R rest frame; per 10 mm slab of y (0 .. 240 mm): X extent (width),
Z extent (thickness) and the largest distance from the forearm axis.  Vertex based (the v08b / v07 / v08 meshes are subdivided every <= 6 mm;
v05 parts may have longer faces, so its values can read slightly low).
  blender -b --factory-startup --disable-autoexec <CyberArm.blend> --python tools/c9_profile.py -- OUT.json"""
import bpy, sys, json
import numpy as np
OUT = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["RArm_Rig"]; RB = rig.data.bones
FB = {b.name for b in RB if b.name in ("Forearm.R", "ForearmTwist_Mid.R", "ForearmTwist_Wrist.R") or b.name.startswith(("Mech_Sleeve", "Mech_Ana_P", "Mech_Ana_H_", "Mech_Ana_Hyd"))}
Minv = np.linalg.inv(np.array(RB["Forearm.R"].matrix_local))
P = []
for o in bpy.data.objects:
    if o.type != "MESH" or not o.name.split("_")[0].startswith("CA") or "High" in o.name or not o.users_collection:
        continue
    names = {g.index: g.name for g in o.vertex_groups}; M = np.array(o.matrix_world)
    for v in o.data.vertices:
        if v.groups and names[max(v.groups, key=lambda g: g.weight).group] in FB:
            P.append((Minv @ (np.linalg.inv(np.array(rig.matrix_world)) @ (M @ np.array([*v.co, 1.0]))))[:3] * 1000.0)
P = np.array(P); out = {"file": bpy.data.filepath, "vertices": int(len(P)), "slabs": []}
for y0 in range(0, 240, 10):
    m = (P[:, 1] >= y0) & (P[:, 1] < y0 + 10)
    if m.any():
        Q = P[m]; out["slabs"].append({"y": [y0, y0 + 10], "width_x": round(float(Q[:, 0].max() - Q[:, 0].min()), 1),
                                       "thick_z": round(float(Q[:, 2].max() - Q[:, 2].min()), 1), "r_max": round(float(np.hypot(Q[:, 0], Q[:, 2]).max()), 1)})
json.dump(out, open(OUT, "w"), indent=1)
print("PROFILE", OUT, max(s["r_max"] for s in out["slabs"]))
