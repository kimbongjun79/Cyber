# ch_measure.py — CyberHand 계획용 읽기 전용 측정 (blend 저장 없음)
# 사용 (이 폴더의 상위에서):
#   blender -b --factory-startup --disable-autoexec <Combo3_anim_v03.blend> --python tools/ch_measure.py -- <out_dir>
# 출력: <out_dir>/ch_measure.json, <out_dir>/regionmap_*.png
# 메모리 안에서만 액션 할당·프레임 이동을 한다. bpy.ops.wm.save* 호출 없음.
import bpy, bmesh, json, sys, math, os
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
rig = bpy.data.objects["RArm_Rig"]
mesh_ob = bpy.data.objects["RArm_Mesh"]
kat = bpy.data.objects["Katana_Cyber_v01"]
cam = bpy.data.objects["CAM_FP_Anim"]
arm = rig.data
R = {"file": bpy.data.filepath, "blender": bpy.app.version_string}

FINGERS = ["Index", "Middle", "Ring", "Pinky"]
SEGS = ["1_MCP", "2_PIP", "3_DIP"]
TH = ["Thumb_1_CMC.R", "Thumb_2_MCP.R", "Thumb_3_IP.R"]

def mm(x):
    return round(float(x) * 1000.0, 1)

# ---------------------------------------------------------------- rest data
sc.frame_set(0)
me = mesh_ob.data
gname = {g.index: g.name for g in mesh_ob.vertex_groups}
W = []  # per-vertex {group: weight}
for v in me.vertices:
    W.append({gname[g.group]: g.weight for g in v.groups if g.weight > 0})
to_rig = rig.matrix_world.inverted() @ mesh_ob.matrix_world
Vrest = np.array([tuple(to_rig @ v.co) for v in me.vertices])
Nrest = np.array([tuple((to_rig.to_3x3() @ v.normal).normalized()) for v in me.vertices])

def bone_frame(name):
    b = arm.bones[name]
    M = b.matrix_local
    return np.array(M.to_3x3()), np.array(M.translation), b.length

def local(P, name):
    Rm, t, _ = bone_frame(name)
    return (P - t) @ Rm  # columns of Rm = bone axes -> coordinates in bone frame

def dom(i):
    w = W[i]
    return max(w, key=w.get) if w else None

dominant = [dom(i) for i in range(len(W))]

rest = {}
# hand length: wrist pivot (Hand.R head) to farthest middle-finger vertex along hand Y
Hl = local(Vrest, "Hand.R")
mid_tip = [i for i, d in enumerate(dominant) if d == "Middle_3_DIP.R"]
rest["hand_length_wristpivot_to_middle_tip_mm"] = mm(Hl[mid_tip, 1].max())
# palm length: Hand.R head to Middle MCP head along hand Y
mcp_y = (np.array(arm.bones["Middle_1_MCP.R"].head_local) - np.array(arm.bones["Hand.R"].head_local)) @ np.array(arm.bones["Hand.R"].matrix_local.to_3x3())
rest["palm_length_to_middle_MCP_head_mm"] = mm(mcp_y[1])
hand_ids = [i for i, d in enumerate(dominant) if d == "Hand.R"]

def slab(L, ids, axis, c, half):
    s = [i for i in ids if abs(L[i, axis] - c) <= half]
    return s

def ext(L, ids, ax):
    return mm(L[ids, ax].max() - L[ids, ax].min()) if ids else None

allhand = [i for i, d in enumerate(dominant) if d and (d == "Hand.R" or any(d.startswith(f) for f in FINGERS + ["Thumb"]))]
for label, y in [("MCP_line", mcp_y[1]), ("mid_palm", mcp_y[1] * 0.55), ("wrist_pivot", 0.0)]:
    s = slab(Hl, [i for i in range(len(Vrest))] if label == "wrist_pivot" else allhand, 1, y, 0.004)
    s_nothumb = [i for i in s if not (dominant[i] or "").startswith("Thumb")]
    rest[f"hand_section_{label}"] = {"y_mm": mm(y), "width_X_mm(no thumb)": ext(Hl, s_nothumb, 0),
                                       "thickness_Z_mm": ext(Hl, s_nothumb, 2), "n": len(s_nothumb)}
# finger segment cross sections (bone local: X width, Z thickness), bone lengths
fing = {}
for f in FINGERS:
    for sgm in SEGS:
        bn = f"{f}_{sgm}.R"
        ids = [i for i, d in enumerate(dominant) if d == bn]
        L = local(Vrest, bn)
        b = arm.bones[bn]
        mid = [i for i in ids if 0.25 * b.length <= L[i, 1] <= 0.75 * b.length]
        fing[bn] = {"bone_len_mm": mm(b.length), "width_mm": ext(L, mid, 0), "thick_mm": ext(L, mid, 2)}
for bn in TH:
    ids = [i for i, d in enumerate(dominant) if d == bn]
    L = local(Vrest, bn)
    b = arm.bones[bn]
    mid = [i for i in ids if 0.25 * b.length <= L[i, 1] <= 0.75 * b.length]
    fing[bn] = {"bone_len_mm": mm(b.length), "width_mm": ext(L, mid, 0), "thick_mm": ext(L, mid, 2)}
rest["finger_segments"] = fing
# fingertip overhang beyond DIP bone tail
for f in FINGERS:
    bn = f"{f}_3_DIP.R"
    ids = [i for i, d in enumerate(dominant) if d == bn]
    L = local(Vrest, bn)
    fing[bn]["tip_beyond_head_mm"] = mm(L[ids, 1].max())

# arm stations: radius extents along forearm / upper arm (in bone frame, X = elbow hinge, Z)
def stations(bn, fracs):
    L = local(Vrest, bn)
    b = arm.bones[bn]
    ids = [i for i, d in enumerate(dominant) if d and (d.startswith("Forearm") or d.startswith("UpperArm"))]
    out = []
    for fr in fracs:
        s = [i for i in ids if abs(L[i, 1] - fr * b.length) <= 0.006]
        out.append({"from_head_mm": mm(fr * b.length), "X_mm": ext(L, s, 0), "Z_mm": ext(L, s, 2), "n": len(s)})
    return out
rest["forearm_sections"] = stations("Forearm.R", [0.1, 0.3, 0.5, 0.7, 0.9])
rest["upperarm_sections"] = stations("UpperArm.R", [0.1, 0.3, 0.5, 0.7, 0.9])

# weight blend zones: along parent bone Y, range where both groups > 0.05
def blend_zone(a, b, frame_bone):
    L = local(Vrest, frame_bone)
    ids = [i for i in range(len(W)) if W[i].get(a, 0) > 0.05 and W[i].get(b, 0) > 0.05]
    if not ids:
        return None
    return {"pair": [a, b], "axis_bone": frame_bone, "y_min_mm": mm(L[ids, 1].min()), "y_max_mm": mm(L[ids, 1].max()), "verts": len(ids)}
zones = []
zones.append(blend_zone("Hand.R", "ForearmTwist_Wrist.R", "Hand.R"))
zones.append(blend_zone("UpperArm.R", "Forearm.R", "Forearm.R"))
zones.append(blend_zone("Forearm.R", "ForearmTwist_Mid.R", "Forearm.R"))
zones.append(blend_zone("ForearmTwist_Mid.R", "ForearmTwist_Wrist.R", "Forearm.R"))
for f in FINGERS:
    zones.append(blend_zone("Hand.R", f"{f}_1_MCP.R", f"{f}_1_MCP.R"))
    zones.append(blend_zone(f"{f}_1_MCP.R", f"{f}_2_PIP.R", f"{f}_2_PIP.R"))
    zones.append(blend_zone(f"{f}_2_PIP.R", f"{f}_3_DIP.R", f"{f}_3_DIP.R"))
zones.append(blend_zone("Hand.R", "Thumb_1_CMC.R", "Thumb_1_CMC.R"))
zones.append(blend_zone("Thumb_1_CMC.R", "Thumb_2_MCP.R", "Thumb_2_MCP.R"))
zones.append(blend_zone("Thumb_2_MCP.R", "Thumb_3_IP.R", "Thumb_3_IP.R"))
rest["weight_blend_zones"] = [z for z in zones if z]
rest["max_influences_per_vertex"] = max(len(w) for w in W)
rest["infl_hist"] = {k: sum(1 for w in W if len(w) == k) for k in range(1, 6)}
R["rest"] = rest

# ---------------------------------------------------------------- regions per polygon
HZ = np.array(arm.bones["Hand.R"].matrix_local.to_3x3())[:, 2]  # palm direction (rest)
FA = arm.bones["Forearm.R"]
FAt, FAh = np.array(FA.tail_local), np.array(FA.head_local)
REG = ["손가락", "엄지", "손등", "손바닥", "손목", "아래팔_손목쪽_손등면", "아래팔_손목쪽_손바닥면",
       "아래팔_팔꿈치쪽_손등면", "아래팔_팔꿈치쪽_손바닥면", "팔꿈치", "위팔", "카타나"]
COL = {"손가락": (1.0, 0.85, 0.2), "엄지": (1.0, 0.55, 0.1), "손등": (0.95, 0.2, 0.2), "손바닥": (0.6, 0.15, 0.4),
       "손목": (0.2, 0.9, 0.9), "아래팔_손목쪽_손등면": (0.2, 0.45, 1.0), "아래팔_손목쪽_손바닥면": (0.15, 0.25, 0.55),
       "아래팔_팔꿈치쪽_손등면": (0.4, 0.8, 0.3), "아래팔_팔꿈치쪽_손바닥면": (0.2, 0.4, 0.15), "팔꿈치": (0.85, 0.85, 0.85),
       "위팔": (0.5, 0.5, 0.5), "카타나": (0.25, 0.25, 0.3)}

def vreg(i):
    w = W[i]
    d = dominant[i]
    if d is None:
        return "위팔"
    if d.startswith(tuple(FINGERS)):
        return "손가락"
    if d.startswith("Thumb"):
        return "엄지"
    # wrist band is decided per polygon below (polygon centre in Hand.R frame)
    if d == "Hand.R":
        return "손등" if Nrest[i] @ HZ < 0 else "손바닥"
    if w.get("UpperArm.R", 0) > 0.05 and (w.get("Forearm.R", 0) > 0.05):
        return "팔꿈치"
    if d == "UpperArm.R":
        return "위팔"
    # forearm: distal half vs proximal half, dorsal vs palmar face (rest normals)
    t = ((Vrest[i] - FAh) @ (FAt - FAh)) / ((FAt - FAh) @ (FAt - FAh))
    side = "손등면" if Nrest[i] @ HZ < 0 else "손바닥면"
    return ("아래팔_손목쪽_" if t >= 0.5 else "아래팔_팔꿈치쪽_") + side

HL_ = local(Vrest, "Hand.R")
vregion = [vreg(i) for i in range(len(W))]
preg = []
for p in me.polygons:
    cnt = {}
    for vi in p.vertices:
        cnt[vregion[vi]] = cnt.get(vregion[vi], 0) + 1
    r = max(cnt, key=cnt.get)
    # wrist band: polygon centre at Hand.R-frame y -40..+16 mm, polygon belongs to hand/forearm (not fingers/thumb)
    yc = float(np.mean(HL_[list(p.vertices), 1]))
    wsum = {}
    for vi in p.vertices:
        for k, v in W[vi].items():
            wsum[k] = wsum.get(k, 0) + v
    pd = max(wsum, key=wsum.get)
    if pd in ("Hand.R", "ForearmTwist_Wrist.R") and -0.040 <= yc <= 0.016:
        r = "손목"
    preg.append(r)
R["region_poly_counts"] = {r: preg.count(r) for r in REG if r != "카타나"}

# ---------------------------------------------------------------- per-frame scan
dg = bpy.context.evaluated_depsgraph_get()
RX, RY = 192, 108
rx, ry = sc.render.resolution_x, sc.render.resolution_y
aspect = rx / ry

def cam_rays(nx, ny):
    cd = cam.data
    fr = [Vector(c) for c in cd.view_frame(scene=sc)]  # tr, br, bl, tl (camera local)
    tr, br, bl, tl = fr
    M = cam.matrix_world
    o = M.translation.copy()
    dirs = []
    for j in range(ny):
        v = (j + 0.5) / ny
        for i in range(nx):
            u = (i + 0.5) / nx
            top = tl.lerp(tr, u)
            bot = bl.lerp(br, u)
            p = top.lerp(bot, v)
            dirs.append(((M @ p) - o).normalized())
    return o, dirs

def bvh_world(ob):
    oe = ob.evaluated_get(dg)
    m = oe.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(m)
    bm.transform(ob.matrix_world)
    bm.faces.ensure_lookup_table()
    t = BVHTree.FromBMesh(bm)
    areas = [f.calc_area() for f in bm.faces]
    cents = [f.calc_center_median() for f in bm.faces]
    bm.free()
    oe.to_mesh_clear()
    return t, areas, cents

def cover(nx, ny, want_img=False):
    tm, _, _ = bvh_world(mesh_ob)
    tk, _, _ = bvh_world(kat)
    o, dirs = cam_rays(nx, ny)
    cnt = {r: 0 for r in REG}
    img = np.zeros((ny, nx, 4), dtype=np.float32) if want_img else None
    if want_img:
        img[..., :3] = 0.08
        img[..., 3] = 1
    for k, d in enumerate(dirs):
        hm = tm.ray_cast(o, d)
        hk = tk.ray_cast(o, d)
        r = None
        nrm = None
        if hm[0] is not None and (hk[0] is None or hm[3] < hk[3]):
            r = preg[hm[2]]; nrm = hm[1]
        elif hk[0] is not None:
            r = "카타나"; nrm = hk[1]
        if r:
            cnt[r] += 1
            if want_img:
                sh = 0.35 + 0.65 * abs(nrm.dot(d))
                j, i = divmod(k, nx)
                img[ny - 1 - j, i, :3] = [c * sh for c in COL[r]]
    tot = nx * ny
    return {r: round(100.0 * c / tot, 3) for r, c in cnt.items()}, img

def save_img(img, path):
    ny, nx = img.shape[:2]
    im = bpy.data.images.new("ch_tmp", nx, ny, alpha=True, float_buffer=False)
    im.pixels.foreach_set(img.ravel())
    im.file_format = "PNG"
    im.filepath_raw = path
    im.save(filepath=path)
    print("SAVED", path, os.path.exists(path))
    bpy.data.images.remove(im)

def cam_px_per_mm(world_pt):
    # vertical pixels per mm for a surface facing the camera at this point (pinhole, VFOV from camera data)
    cl = cam.matrix_world.inverted() @ world_pt
    depth = -cl.z
    if depth <= 1e-6:
        return None, None
    vfov = cam.data.angle_y
    return depth, (ry / 2) / math.tan(vfov / 2) / (depth * 1000)

def qrel(child, parent):
    pc, pp = rig.pose.bones[child], rig.pose.bones[parent]
    rest_rel = arm.bones[parent].matrix_local.inverted() @ arm.bones[child].matrix_local
    pose_rel = pp.matrix.to_quaternion().to_matrix().to_4x4().inverted() @ pc.matrix.to_quaternion().to_matrix().to_4x4()
    return (rest_rel.to_quaternion().inverted() @ pose_rel.to_quaternion())

def swing_twist_y(q):
    # twist about local Y
    tw = Vector((q.w, 0, q.y, 0))
    n = tw.length
    if n < 1e-9:
        return 0.0
    ang = 2 * math.atan2(q.y, q.w)
    ang = (ang + math.pi) % (2 * math.pi) - math.pi
    return math.degrees(ang)

# piston anchors (bone local, m): posterior(extensor) side = -Z of Forearm rest frame
def piston_len():
    ua = rig.pose.bones["UpperArm.R"]; fa = rig.pose.bones["Forearm.R"]
    # anchor A on upper arm: 70 mm before elbow, 32 mm toward posterior (forearm-rest -Z expressed in upper arm frame)
    zpost_rig = -np.array(arm.bones["Forearm.R"].matrix_local.to_3x3())[:, 2]
    ua_R = np.array(arm.bones["UpperArm.R"].matrix_local.to_3x3())
    fa_R = np.array(arm.bones["Forearm.R"].matrix_local.to_3x3())
    zp_ua = Vector(zpost_rig @ ua_R); zp_fa = Vector(zpost_rig @ fa_R)
    a_loc = Vector((0, arm.bones["UpperArm.R"].length - 0.070, 0)) + zp_ua * 0.032
    b_loc = Vector((0, 0.060, 0)) + zp_fa * 0.032
    a_loc_f = Vector((0, arm.bones["UpperArm.R"].length - 0.070, 0)) - zp_ua * 0.032
    b_loc_f = Vector((0, 0.060, 0)) - zp_fa * 0.032
    A = ua.matrix @ a_loc; B = fa.matrix @ b_loc
    Af = ua.matrix @ a_loc_f; Bf = fa.matrix @ b_loc_f
    return (A - B).length, (Af - Bf).length

FRAMES = {"Combo3_Attack3": (0, 45), "Combo3_Recover_After1": (0, 11), "Combo3_Recover_After2": (0, 11)}
fxc = bpy.data.objects["FX_CamShake"]; fxb = bpy.data.objects["FX_Body"]

def assign(ob, act_name):
    ad = ob.animation_data or ob.animation_data_create()
    a = bpy.data.actions[act_name]
    ad.action = a
    try:
        if ad.action_slot is None and len(a.slots):
            ad.action_slot = a.slots[0]
    except AttributeError:
        pass

c_slash = rig.constraints["SLASH GRIP 0=approved 1=slash"]
c_close = rig.constraints["GRIP CLOSE  0=open  1=sword grasp"]
scan = {}
img_frames = {("Combo3_Attack3", f) for f in (0, 5, 16, 17, 19, 30, 39)}
for an, (f0, f1) in FRAMES.items():
    assign(rig, an); assign(fxc, an + "_CamFX"); assign(fxb, an + "_BodyFX")
    rows = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        st = float(rig.get("ARM_STRETCH", 1.0))
        ua = rig.pose.bones["UpperArm.R"].matrix.to_3x3().col[1].normalized()
        fa = rig.pose.bones["Forearm.R"].matrix.to_3x3().col[1].normalized()
        elbow = math.degrees(ua.angle(fa))
        qh = qrel("Hand.R", "ForearmTwist_Wrist.R")
        e = qh.to_euler("XYZ")
        tw = swing_twist_y(qrel("ForearmTwist_Wrist.R", "Forearm.R"))
        pl, plf = piston_len()
        cov, _ = cover(RX, RY)
        dist = {}
        for lab, bn, at in (("wrist_pivot", "Hand.R", "head"), ("middle_MCP", "Middle_1_MCP.R", "head"), ("elbow", "Forearm.R", "head"), ("forearm_mid", "ForearmTwist_Mid.R", "head")):
            p = rig.matrix_world @ getattr(rig.pose.bones[bn], at)
            dpt, ppm = cam_px_per_mm(p)
            dist[lab] = {"depth_mm": mm(dpt) if dpt else None, "px_per_mm_1080p": round(ppm, 3) if ppm else None}
        rows.append({"f": f, "ARM_STRETCH": round(st, 4), "SLASH_GRIP": round(c_slash.eval_time, 3), "GRIP_CLOSE": round(c_close.eval_time, 3),
                     "elbow_flex_deg": round(elbow, 2), "wrist_flex_X_deg": round(math.degrees(e.x), 2), "wrist_dev_Z_deg": round(math.degrees(e.z), 2),
                     "forearm_twist_deg": round(tw, 2), "piston_posterior_mm": mm(pl), "piston_anterior_mm": mm(plf), "cover_pct": cov, "dist": dist})
        if (an, f) in img_frames:
            _, img = cover(640, 360, True)
            save_img(img, os.path.join(OUT, f"regionmap_{an.replace('Combo3_', '')}_f{f:02d}.png"))
    scan[an] = rows
R["scan"] = scan

# stretch: edge length ratio per region at the max-stretch frame vs rest-pose-at-same-frame-with-stretch1? -> vs undeformed rest
best = max(((an, r["f"], r["ARM_STRETCH"]) for an, rows in scan.items() for r in rows), key=lambda x: x[2])
assign(rig, best[0]); assign(fxc, best[0] + "_CamFX"); assign(fxb, best[0] + "_BodyFX")
sc.frame_set(best[1]); dg = bpy.context.evaluated_depsgraph_get()
oe = mesh_ob.evaluated_get(dg); m = oe.to_mesh()
Vp = np.array([tuple(v.co) for v in m.vertices]); oe.to_mesh_clear()
Vr = np.array([tuple(v.co) for v in me.vertices])
er = {}
for ed in me.edges:
    a, b = ed.vertices
    lr = np.linalg.norm(Vr[a] - Vr[b]); lp = np.linalg.norm(Vp[a] - Vp[b])
    if lr < 1e-6:
        continue
    r = vregion[a] if vregion[a] == vregion[b] else vregion[a] + "|" + vregion[b]
    er.setdefault(r, []).append(lp / lr)
R["max_stretch_frame"] = {"action": best[0], "frame": best[1], "ARM_STRETCH": best[2],
                          "edge_ratio_by_region": {k: {"p50": round(float(np.percentile(v, 50)), 3), "p95": round(float(np.percentile(v, 95)), 3), "max": round(float(np.max(v)), 3), "n": len(v)} for k, v in sorted(er.items()) if len(v) >= 4}}

# grip contact at Attack3 f0 (SLASH 0) and the first frame with SLASH_GRIP >= 0.99
def contact(an, f):
    assign(rig, an); assign(fxc, an + "_CamFX"); assign(fxb, an + "_BodyFX")
    sc.frame_set(f); dg2 = bpy.context.evaluated_depsgraph_get()
    tk, _, _ = bvh_world(kat)
    oe = mesh_ob.evaluated_get(dg2); mm_ = oe.to_mesh()
    bm = bmesh.new(); bm.from_mesh(mm_); bm.transform(mesh_ob.matrix_world); bm.faces.ensure_lookup_table()
    kinv = kat.matrix_world.inverted()
    res = {}
    zs = []
    for fc in bm.faces:
        c = fc.calc_center_median()
        loc, n, idx, d = tk.find_nearest(c)
        if loc is None or d > 0.003:
            continue
        # region by dominant bone of the face
        cnt = {}
        for v in fc.verts:
            dd = dominant[v.index] or "?"
            cnt[dd] = cnt.get(dd, 0) + 1
        bn = max(cnt, key=cnt.get)
        key = bn.replace(".R", "")
        a = fc.calc_area() * 1e6
        r = res.setdefault(key, {"area_le1mm_mm2": 0.0, "area_le3mm_mm2": 0.0})
        r["area_le3mm_mm2"] += a
        if d <= 0.001:
            r["area_le1mm_mm2"] += a
        zs.append(round((kinv @ loc).z * 1000, 1))
    bm.free(); oe.to_mesh_clear()
    for r in res.values():
        r["area_le1mm_mm2"] = round(r["area_le1mm_mm2"], 1); r["area_le3mm_mm2"] = round(r["area_le3mm_mm2"], 1)
    return {"action": an, "frame": f, "by_bone": res,
            "katana_local_z_range_mm": [min(zs), max(zs)] if zs else None,
            "total_le1mm_mm2": round(sum(v["area_le1mm_mm2"] for v in res.values()), 1),
            "total_le3mm_mm2": round(sum(v["area_le3mm_mm2"] for v in res.values()), 1)}
slash_f = next((r["f"] for r in scan["Combo3_Attack3"] if r["SLASH_GRIP"] >= 0.99), None)
R["contact"] = [contact("Combo3_Attack3", 0)]
if slash_f is not None:
    R["contact"].append(contact("Combo3_Attack3", slash_f))

# summaries
summ = {}
for an, rows in scan.items():
    s = {}
    for k in ["ARM_STRETCH", "SLASH_GRIP", "elbow_flex_deg", "wrist_flex_X_deg", "wrist_dev_Z_deg", "forearm_twist_deg", "piston_posterior_mm", "piston_anterior_mm"]:
        vals = [r[k] for r in rows]
        s[k] = [min(vals), max(vals)]
    cv = {}
    for reg in REG:
        vals = [r["cover_pct"][reg] for r in rows]
        cv[reg] = {"mean": round(sum(vals) / len(vals), 2), "max": max(vals), "frames_visible(>0.2%)": sum(1 for v in vals if v > 0.2), "frames": len(vals)}
    s["cover_pct"] = cv
    summ[an] = s
R["summary"] = summ
R["camera"] = {"name": cam.name, "res": [rx, ry], "ray_grid": [RX, RY], "lens_mm": cam.data.lens, "sensor_fit": cam.data.sensor_fit}
json.dump(R, open(os.path.join(OUT, "ch_measure.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("CH_MEASURE_DONE", os.path.join(OUT, "ch_measure.json"))
