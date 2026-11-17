import bpy, sys, json
import numpy as np
OUT = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["RArm_Rig"]; TFi = rig.data.bones["Forearm.R"].matrix_local.inverted()
pts = []
for on in ("CA8_Hand", "CA8_Fingers"):
    o = bpy.data.objects[on]; me = o.data
    gi = {g.index: g.name for g in o.vertex_groups}
    for v in me.vertices:
        if not v.groups:
            continue
        g = max(v.groups, key=lambda e: e.weight); bn = gi[g.group]
        if bn == "Hand.R" or bn.startswith("Mech_Ana_HT"):
            p = TFi @ v.co
            pts.append([p.x * 1000, p.y * 1000, p.z * 1000])
pts = np.array(pts); keep = pts[:, 1] < 300.0          # hand base region only (forearm y < 300)
json.dump(pts[keep].round(2).tolist(), open(OUT, "w")); print("HANDDUMP", int(keep.sum()), len(pts))
