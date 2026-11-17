"""발도·납도: 상상한 칼집 안 칼날이 화면에 보이는지 (읽기 전용; 저장 안 함).
blender -b --factory-startup --disable-autoexec <blend> --python qa_sheath.py -- out.json

상상한 칼집 = 납도 끝(Sheathe f19, 부모=칼집 소켓)에서 칼날이 놓인 자리를 칼집 입구(M6_ScabbardProxy_Mouth) 로컬 공간에
고정한 관(칼날 중심선 + 반지름 25 mm). 입구는 매 표본의 M6_ScabbardProxy_Mouth 변환을 따른다.
"""
import sys, os, json, math
sys.dont_write_bytecode = True
import bpy
import numpy as np

OUT = sys.argv[sys.argv.index("--") + 1]
R_TUBE = 0.025
scn = bpy.context.scene
A = bpy.data.actions
rig = bpy.data.objects["RArm_Rig"]; sw = bpy.data.objects["Katana_Cyber_v01"]; arm = bpy.data.objects["RArm_Mesh"]
camfx = bpy.data.objects["FX_CamShake"]; body = bpy.data.objects["FX_Body"]; mouth = bpy.data.objects["M6_ScabbardProxy_Mouth"]
proxy = bpy.data.objects["M6_ScabbardProxy"]; cam = scn.camera
SV = np.array([v.co[:] for v in sw.data.vertices]); z = SV[:, 2]
wide = np.abs(SV[:, 0]) > 0.02
zg_hi = z[wide].max(); BLADE = z > zg_hi
# 칼날 중심선(검 로컬): z 구간별 정점 평균
edges = np.linspace(zg_hi, z.max(), 60)
CL = np.array([SV[BLADE & (z >= a) & (z <= b)].mean(0) for a, b in zip(edges[:-1], edges[1:])])


def assign(ob, act):
    if ob.animation_data is None:
        ob.animation_data_create()
    ob.animation_data.action = act
    if act is not None and act.slots:
        ob.animation_data.action_slot = act.slots[0]


def setup(an):
    assign(rig, A[an]); assign(camfx, A.get(an + "_CamFX")); assign(body, A.get(an + "_BodyFX"))
    assign(mouth, A.get(an + "_ScabbardProxy")); assign(sw, A.get(an + "_SwordParent"))


def M(m):
    return np.array(m, dtype=np.float64)


def tf(m, P):
    return (np.c_[P, np.ones(len(P))] @ m.T)[:, :3]


def proj(Pw):
    ci = M(cam.matrix_world.inverted())
    P = tf(ci, Pw); d = -P[:, 2]
    ty = math.tan(cam.data.angle_y / 2); tx = ty * 16 / 9
    x = 0.5 + P[:, 0] / (d * tx) / 2; y = 0.5 + P[:, 1] / (d * ty) / 2
    return (d > cam.data.clip_start) & (x >= 0) & (x <= 1) & (y >= 0) & (y <= 1), x, y


def setf(t):
    f = math.floor(t); scn.frame_set(int(f), subframe=t - f)


# 기준: 납도 f19 (칼집 부모)에서 칼날 중심선을 입구 로컬로
setup("Katana_Sheathe"); setf(19.0)
mouth_inv = M(mouth.matrix_world.inverted())
CL_mouth = tf(mouth_inv @ M(sw.matrix_world), CL)
proxy_mouth = tf(mouth_inv @ M(proxy.matrix_world), np.array([v.co[:] for v in proxy.data.vertices]))
ref = dict(centerline_len_m=float(np.sum(np.linalg.norm(np.diff(CL_mouth, axis=0), axis=1))),
           centerline_start_mouth_local=CL_mouth[0].tolist(), centerline_end_mouth_local=CL_mouth[-1].tolist(),
           proxy_bbox_mouth_local=[proxy_mouth.min(0).tolist(), proxy_mouth.max(0).tolist()])
# 중심선을 촘촘히 (선분 위 점들)
dense = np.concatenate([np.linspace(a, b, 8, endpoint=False) for a, b in zip(CL_mouth[:-1], CL_mouth[1:])] + [CL_mouth[-1:]])

res = dict(ref=ref, actions={})
for an, a, b in (("Katana_Draw", -1.0, 20.0), ("Katana_Sheathe", 0.0, 19.0)):
    setup(an); rows = []
    for i in range(int((b - a) / 0.25) + 1):
        t = a + i * 0.25; setf(t)
        Pw = tf(M(sw.matrix_world), SV)
        Pm = tf(M(mouth.matrix_world.inverted()), Pw[BLADE])
        # 중심선까지 최소 거리
        dmin = np.min(np.linalg.norm(Pm[:, None, :] - dense[None, :, :], axis=2), axis=1)
        insc = dmin <= R_TUBE
        vis, x, y = proj(Pw)
        visb = vis[BLADE]
        tube_w = tf(M(mouth.matrix_world), dense)
        tv, _, _ = proj(tube_w)
        mv, _, _ = proj(M(mouth.matrix_world)[:3, 3][None, :])
        rows.append(dict(t=t, blade_in_sc=int(insc.sum()), blade_in_sc_onscreen=int((insc & visb).sum()),
                         blade_out_sc_onscreen=int((~insc & visb).sum()), scabbard_axis_onscreen=int(tv.sum()), mouth_onscreen=bool(mv[0]),
                         infl={c.name: round(c.influence, 3) for c in sw.constraints}))
    res["actions"][an] = rows
    print("QA_SHEATH", an, len(rows), flush=True)
json.dump(res, open(OUT, "w", encoding="utf-8"), indent=0)
print("QA_SHEATH_DONE dirty=%s" % bpy.data.is_dirty)
