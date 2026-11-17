# ch_rings.py — 팔 링 단면과 손목 웨이트 분포 (읽기 전용, 저장 없음)
# blender -b --factory-startup --disable-autoexec <RArm_SwordRig_v03.blend|Combo3_anim_v03.blend> --python tools/ch_rings.py -- <out.json>
import bpy, json, sys
import numpy as np

out = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["RArm_Rig"]; ob = bpy.data.objects["RArm_Mesh"]; arm = rig.data; me = ob.data
gname = {g.index: g.name for g in ob.vertex_groups}
W = [{gname[g.group]: g.weight for g in v.groups if g.weight > 0} for v in me.vertices]
to_rig = rig.matrix_world.inverted() @ ob.matrix_world
V = np.array([tuple(to_rig @ v.co) for v in me.vertices])

def local(name):
    b = arm.bones[name]; Rm = np.array(b.matrix_local.to_3x3()); t = np.array(b.matrix_local.translation)
    return (V - t) @ Rm

def rings(name, ids):
    L = local(name); res = []
    ys = np.round(L[ids, 1] * 1000).astype(int)
    for y in sorted(set(ys)):
        s = [i for i, yy in zip(ids, ys) if abs(yy - y) <= 1]
        if len(s) < 12:
            continue
        res.append({"y_mm": int(y), "n": len(s), "X_mm": round(float(np.ptp(L[s, 0])) * 1000, 1), "Z_mm": round(float(np.ptp(L[s, 2])) * 1000, 1)})
    # dedupe neighbours
    ded = []
    for r in res:
        if ded and abs(ded[-1]["y_mm"] - r["y_mm"]) <= 2:
            if r["n"] > ded[-1]["n"]:
                ded[-1] = r
            continue
        ded.append(r)
    return ded

armids = [i for i, w in enumerate(W) if any(k.startswith(("Forearm", "UpperArm")) for k in w)]
handish = [i for i, w in enumerate(W) if "Hand.R" in w]
R = {"forearm_frame_rings": rings("Forearm.R", armids), "upperarm_frame_rings": rings("UpperArm.R", armids)}
# wrist: verts that have both Hand.R and any forearm group
Lh = local("Hand.R")
mix = [i for i, w in enumerate(W) if "Hand.R" in w and any(k.startswith("Forearm") for k in w)]
R["wrist_mixed_verts"] = len(mix)
if mix:
    R["wrist_mixed_y_range_mm(Hand frame)"] = [round(float(Lh[mix, 1].min()) * 1000, 1), round(float(Lh[mix, 1].max()) * 1000, 1)]
    R["wrist_mixed_hand_weight_range"] = [round(min(W[i]["Hand.R"] for i in mix), 3), round(max(W[i]["Hand.R"] for i in mix), 3)]
    R["wrist_mixed_groups"] = sorted({k for i in mix for k in W[i]})
# surface area by dominant group (rest, mm^2) and hand/forearm/upper-arm totals
area = {}
for p in me.polygons:
    s = {}
    for vi in p.vertices:
        for k, w in W[vi].items():
            s[k] = s.get(k, 0) + w
    d = max(s, key=s.get)
    key = "fingers+thumb" if d.startswith(("Index", "Middle", "Ring", "Pinky", "Thumb")) else d
    sc = (to_rig.to_3x3().determinant()) ** (2 / 3)
    area[key] = area.get(key, 0) + p.area * sc * 1e6
R["surface_area_mm2_by_dominant_group"] = {k: round(v) for k, v in sorted(area.items())}
R["surface_area_mm2_total"] = round(sum(area.values()))
# hand profile along Hand.R Y (wrist pivot = 0): X width / Z thickness of hand + proximal finger/thumb verts within +-5 mm
prof = []
hp = [i for i, w in enumerate(W) if w and max(w, key=w.get) in ("Hand.R", "Index_1_MCP.R", "Middle_1_MCP.R", "Ring_1_MCP.R", "Pinky_1_MCP.R")]
for y in range(0, 121, 10):
    s = [i for i in hp if abs(Lh[i, 1] * 1000 - y) <= 5]
    if len(s) >= 6:
        prof.append({"y_mm": y, "n": len(s), "width_X_mm": round(float(np.ptp(Lh[s, 0])) * 1000, 1),
                     "thick_Z_mm": round(float(np.ptp(Lh[s, 2])) * 1000, 1),
                     "Z_range_mm(+palm)": [round(float(Lh[s, 2].min()) * 1000, 1), round(float(Lh[s, 2].max()) * 1000, 1)]})
R["hand_profile_no_thumb"] = prof
# all-groups histogram near wrist plane
near = [i for i in range(len(V)) if -0.05 <= Lh[i, 1] <= 0.02]
R["near_wrist_groups"] = {}
for i in near:
    key = "+".join(sorted(W[i]))
    R["near_wrist_groups"][key] = R["near_wrist_groups"].get(key, 0) + 1
R["wrist_ring_sections_hand_frame"] = rings("Hand.R", near)
json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("RINGS_DONE")
