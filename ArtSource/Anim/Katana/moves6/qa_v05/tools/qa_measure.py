"""QA 독립 재측정 (읽기 전용; 저장하지 않음).
blender -b --factory-startup --disable-autoexec <blend> --python qa_measure.py -- out.json [step=0.25]

동작마다 3D 보고서와 같은 방식으로 액션을 건다:
  팔 액션 -> RArm_Rig, <동작>_CamFX -> FX_CamShake, <동작>_BodyFX -> FX_Body,
  <동작>_ScabbardProxy -> M6_ScabbardProxy_Mouth, <동작>_SwordParent -> Katana_Cyber_v01 (없으면 초기값 복원).
표본마다 기록:
  칼끝/코등이/칼자루 끝/팔꿈치/손목/어깨 (월드, 카메라 공간), IK 틈(mm), 손 방향 틈(°),
  팔꿈치·손목·비틀기 로컬 각과 한계 여유, 검-손 소켓 상대 변환 편차, 칼·손 화면 노출,
  메시 교차(손/팔 vs 검, 팔 메시 자기 교차). 상상한 칼집 안 칼날 노출은 qa_sheath.py에서 따로 잰다.
"""
import sys, os, json, math
sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(args[0])
STEP = float(args[1]) if len(args) > 1 else 0.25
ONLY = args[2].split(",") if len(args) > 2 else None

scn = bpy.context.scene
rig = bpy.data.objects["RArm_Rig"]
sw = bpy.data.objects["Katana_Cyber_v01"]
arm = bpy.data.objects["RArm_Mesh"]
cam = scn.camera
camfx = bpy.data.objects["FX_CamShake"]
body = bpy.data.objects["FX_Body"]
mouth = bpy.data.objects["M6_ScabbardProxy_Mouth"]
proxy = bpy.data.objects["M6_ScabbardProxy"]
pb = rig.pose.bones
RX, RY = 1280, 720  # 영상 해상도(16:9). 투영은 비율만 쓰므로 1920x1080과 같음

# 초기 상태 저장 (액션 해제 시 복원)
INIT = dict(
    infl={c.name: c.influence for c in sw.constraints},
    mouth=mouth.matrix_basis.copy(), camfx=camfx.matrix_basis.copy(), body=body.matrix_basis.copy(),
)

# ---- 검 메시 기준점 (로컬 Z = 칼 축) ----
SV = np.array([v.co[:] for v in sw.data.vertices], dtype=np.float64)
z = SV[:, 2]
# 코등이(츠바): 로컬 X 반폭이 20 mm를 넘는 유일한 구간 (손잡이·칼날은 X 반폭 12 mm 이하)
wide = np.abs(SV[:, 0]) > 0.02
z_guard_lo, z_guard_hi = float(z[wide].min()), float(z[wide].max())
TIP_I = int(np.argmax(z))
POM_I = int(np.argmin(z))
GUARD_L = Vector((0.0, 0.0, (z_guard_lo + z_guard_hi) / 2))
BLADE = z > z_guard_hi
HANDLE = z < z_guard_lo
GUARDM = ~(BLADE | HANDLE)
SW_TRIS = [tuple(p.vertices) for p in sw.data.polygons]
SW_BVH = BVHTree.FromPolygons([v.co.copy() for v in sw.data.vertices], SW_TRIS)

# 팔 메시 정점 부위 (가장 큰 가중치 그룹)
HANDG = {"Hand.R"} | {n for n in (g.name for g in arm.vertex_groups) if any(k in n for k in ("Index", "Middle", "Ring", "Pinky", "Thumb"))}
vpart = []
for v in arm.data.vertices:
    g = max(v.groups, key=lambda x: x.weight) if v.groups else None
    vpart.append(arm.vertex_groups[g.group].name if g else "")
VPART = vpart
IS_HAND = np.array([p in HANDG for p in vpart])
ARM_TRIS = []
for p in arm.data.polygons:
    vs = list(p.vertices)
    for k in range(1, len(vs) - 1):
        ARM_TRIS.append((vs[0], vs[k], vs[k + 1]))



def mw_np(m):
    return np.array(m, dtype=np.float64)


def project(Pw, cmw_inv, cdata):
    """월드 점 -> (ndc x, ndc y, depth). 화면 안: 0<=x,y<=1, depth>near"""
    P = np.c_[Pw, np.ones(len(Pw))] @ cmw_inv.T
    d = -P[:, 2]
    ty = math.tan(cdata.angle_y / 2)
    tx = ty * RX / RY
    with np.errstate(divide="ignore", invalid="ignore"):
        x = 0.5 + P[:, 0] / (d * tx) / 2
        y = 0.5 + P[:, 1] / (d * ty) / 2
    return x, y, d


def near_stats(x, y, d, dist, n_sword):
    """화면(시야 각뿔) 안 정점의 카메라 깊이(뷰 z, 평면 클리핑 기준)와 거리. 깊이 0 이상만."""
    inside = (d > 0) & (x >= 0) & (x <= 1) & (y >= 0) & (y <= 1)
    if not inside.any():
        return dict(n_in=0)
    di = d[inside]; k = int(np.argmin(np.where(inside, d, 1e9)))
    return dict(n_in=int(inside.sum()), min_depth=round(float(di.min()), 4), min_dist=round(float(dist[inside].min()), 4),
                min_part="sword" if k < n_sword else "arm",
                n_depth_lt={str(t): int((di < t).sum()) for t in (0.01, 0.05, 0.1, 0.2, 0.3)},
                n_sword_lt03=int(((d < 0.3) & inside)[:n_sword].sum()), n_arm_lt03=int(((d < 0.3) & inside)[n_sword:].sum()))


def vis_stats(x, y, d, sel):
    front = (d > cam.data.clip_start) & sel
    inside = front & (x >= 0) & (x <= 1) & (y >= 0) & (y <= 1)
    n_in = int(inside.sum())
    n_sel = int(sel.sum())
    out = dict(n_in=n_in)
    if n_in:
        out.update(bbox_px=[round(float(x[inside].min() * RX), 1), round(float((1 - y[inside].max()) * RY), 1),
                            round(float(x[inside].max() * RX), 1), round(float((1 - y[inside].min()) * RY), 1)],
                   straddle=bool(n_in < n_sel))
    return out


def bone_w(name, tail=False):
    b = pb[name]
    return rig.matrix_world @ (b.tail if tail else b.head)


def local_rot(child, parent):
    """제약 적용 후 child의 부모 기준 로컬 회전(휴식 자세 기준)"""
    c, p = pb[child], pb[parent]
    rest_rel = p.bone.matrix_local.inverted() @ c.bone.matrix_local
    loc = (p.matrix @ rest_rel).inverted() @ c.matrix
    return loc.to_quaternion()


def rot_angle(m1, m2):
    q = m1.to_quaternion().rotation_difference(m2.to_quaternion())
    a = math.degrees(q.angle)
    return min(a, 360 - a)


def assign(ob, act):
    if ob.animation_data is None:
        ob.animation_data_create()
    ob.animation_data.action = act
    if act is not None and hasattr(ob.animation_data, "action_slot") and act.slots:
        ob.animation_data.action_slot = act.slots[0]


def setup(an):
    A = bpy.data.actions
    assign(rig, A[an])
    for ob, suf, key in ((camfx, "_CamFX", "camfx"), (body, "_BodyFX", "body"), (mouth, "_ScabbardProxy", "mouth")):
        a = A.get(an + suf)
        assign(ob, a)
        if a is None:
            ob.matrix_basis = INIT[key]
    a = A.get(an + "_SwordParent")
    assign(sw, a)
    if a is None:
        for c in sw.constraints:
            c.influence = INIT["infl"][c.name]


def sample(an, t):
    f = math.floor(t)
    scn.frame_set(int(f), subframe=t - f)
    dg = bpy.context.evaluated_depsgraph_get()
    swm = sw.matrix_world.copy()
    cmw = cam.matrix_world.copy()
    cinv = mw_np(cmw.inverted())
    tip = swm @ Vector(SV[TIP_I]); pom = swm @ Vector(SV[POM_I]); grd = swm @ GUARD_L
    elbow = bone_w("Forearm.R"); wrist = bone_w("Hand.R"); sh = bone_w("UpperArm.R")
    ikh = bone_w("IK_Hand.R")
    hand_m = rig.matrix_world @ pb["Hand.R"].matrix
    aim_m = rig.matrix_world @ pb["MCH_WristAim.R"].matrix
    sock_m = rig.matrix_world @ pb["Katana_Socket.R"].matrix
    ya = (hand_m.to_3x3() @ Vector((0, 1, 0))).normalized(); yb = (aim_m.to_3x3() @ Vector((0, 1, 0))).normalized()
    fa = local_rot("Forearm.R", "UpperArm.R").to_euler("XYZ")
    wr = local_rot("Hand.R", "ForearmTwist_Wrist.R").to_euler("XYZ")
    tw = local_rot("ForearmTwist_Wrist.R", "Forearm.R").to_euler("YXZ")
    rel = sock_m.inverted() @ swm
    # 화면 노출
    Pw = (np.c_[SV, np.ones(len(SV))] @ mw_np(swm).T)[:, :3]
    x, y, d = project(Pw, cinv, cam.data)
    ev = arm.evaluated_get(dg)
    me = ev.to_mesh()
    AV = np.array([(ev.matrix_world @ v.co)[:] for v in me.vertices])
    ev.to_mesh_clear()
    ax, ay, ad = project(AV, cinv, cam.data)
    # 교차 (검 로컬 공간)
    swinv = swm.inverted()
    AL = [swinv @ Vector(p) for p in AV]
    abvh = BVHTree.FromPolygons(AL, ARM_TRIS)
    pairs = abvh.overlap(SW_BVH)
    hit_hand = sum(1 for i, _ in pairs if any(IS_HAND[v] for v in ARM_TRIS[i]))
    hit_parts = sorted({VPART[ARM_TRIS[i][0]] for i, _ in pairs})
    # 팔 자기 교차 (정점 공유 삼각형 제외)
    sbvh = BVHTree.FromPolygons([Vector(p) for p in AV], ARM_TRIS)
    self_pairs = [(i, j) for i, j in sbvh.overlap(sbvh) if i < j and not (set(ARM_TRIS[i]) & set(ARM_TRIS[j]))]
    self_parts = sorted({tuple(sorted((VPART[ARM_TRIS[i][0]], VPART[ARM_TRIS[j][0]]))) for i, j in self_pairs})
    c3 = lambda v: [round(float(a), 6) for a in v]
    cam_inv_m = cmw.inverted()
    return dict(
        t=t,
        tip=c3(tip), guard=c3(grd), pommel=c3(pom), elbow=c3(elbow), wrist=c3(wrist), shoulder=c3(sh),
        tip_c=c3(cam_inv_m @ tip), guard_c=c3(cam_inv_m @ grd), elbow_c=c3(cam_inv_m @ elbow),
        elbow_rig=c3(rig.matrix_world.inverted() @ elbow), body_inv_elbow=c3(body.matrix_world.inverted() @ elbow),
        hand_q=c3(hand_m.to_quaternion()), sock_rel_t=c3(rel.to_translation()), sock_rel_q=c3(rel.to_quaternion()),
        infl={c.name: round(c.influence, 4) for c in sw.constraints},
        ik_gap_mm=round((wrist - ikh).length * 1000, 4),
        aim_axis_gap_deg=round(math.degrees(ya.angle(yb, 0.0)), 4), aim_full_gap_deg=round(rot_angle(hand_m, aim_m), 4),
        elbow_x_deg=round(math.degrees(fa.x), 3), elbow_yz_deg=[round(math.degrees(fa.y), 3), round(math.degrees(fa.z), 3)],
        wrist_xyz_deg=[round(math.degrees(a), 3) for a in wr], twist_y_deg=round(math.degrees(tw.y), 3),
        vis_blade=vis_stats(x, y, d, BLADE), vis_handle=vis_stats(x, y, d, HANDLE), vis_guard=vis_stats(x, y, d, GUARDM),
        vis_sword=vis_stats(x, y, d, np.ones(len(SV), bool)),
        vis_hand=vis_stats(ax, ay, ad, IS_HAND), vis_arm=vis_stats(ax, ay, ad, ~IS_HAND),
        near=near_stats(np.r_[x, ax], np.r_[y, ay], np.r_[d, ad], np.r_[np.linalg.norm(Pw - np.array(cmw.translation), axis=1), np.linalg.norm(AV - np.array(cmw.translation), axis=1)], len(SV)),
        hit_sword_pairs=len(pairs), hit_sword_hand=hit_hand, hit_sword_parts=hit_parts,
        self_pairs=len(self_pairs), self_parts=[list(p) for p in self_parts],
        camfx_rot_deg=[round(math.degrees(a), 4) for a in camfx.matrix_world.to_euler()],
    )


LIMITS = dict(
    elbow_x=[math.degrees(pb["Forearm.R"].ik_min_x), math.degrees(pb["Forearm.R"].ik_max_x)],
    wrist=[(math.degrees(c.min_x), math.degrees(c.max_x), math.degrees(c.min_z), math.degrees(c.max_z)) for c in pb["Hand.R"].constraints if c.type == "LIMIT_ROTATION"],
)
res = dict(file=bpy.data.filepath, step=STEP, limits=LIMITS,
           sword=dict(tip_local=SV[TIP_I].tolist(), pommel_local=SV[POM_I].tolist(), guard_local=list(GUARD_L), z_guard=[float(z_guard_lo), float(z_guard_hi)],
                      n_blade=int(BLADE.sum()), n_handle=int(HANDLE.sum()), n_guard=int(GUARDM.sum())),
           proxy_hidden=dict(hide_render=proxy.hide_render, hide_viewport=proxy.hide_viewport, visible_get=proxy.visible_get()),
           actions={})
# 팔 액션 = Katana_* 중 연출·칼집·부모 층이 아닌 것 (v04: 기존 11 + 새 가드 8)
ACTS = sorted(a.name for a in bpy.data.actions if a.name.startswith("Katana_")
              and not a.name.endswith(("_CamFX", "_BodyFX", "_ScabbardProxy", "_SwordParent")))
for an in ACTS:
    if ONLY and an not in ONLY:
        continue
    setup(an)
    a, b = bpy.data.actions[an].frame_range
    if an == "Katana_Draw":
        a = -1.0
    n = int(round((b - a) / STEP))
    rows = [sample(an, a + i * STEP) for i in range(n + 1)]
    res["actions"][an] = dict(range=[a, b], samples=rows)
    print("QA_MEASURE", an, len(rows), flush=True)
res["dirty_after"] = bpy.data.is_dirty
json.dump(res, open(OUT, "w", encoding="utf-8"), indent=0)
print("QA_MEASURE_DONE dirty=%s (저장 안 함)" % bpy.data.is_dirty)
