"""Unity hand-off of CyberArm_v08b with every approved motion (read-only on the opened file; nothing is saved).
  blender -b --factory-startup --disable-autoexec CyberArm_v08b_allmotions.blend --python tools/ua_export.py -- OUTDIR
Same method as CyberHand_v06/unity_export_all/tools/ua_export.py (same take names, hierarchy, sockets, FBX settings), applied to v08b:

OUTDIR/fbx/CyberArm_v08b.fbx                model: 6 CA8 game meshes (rigid, one bone per vertex) + RArm_Rig (66 bones incl. the v08b helper bones)
                                            + Katana_Cyber_v01 (child of Katana_HandSlot) + scabbard socket empties + FX hierarchy empties
                                            + CAM_FP_Anim, no animation
OUTDIR/fbx/CyberArm_v08b@<take>.fbx         one take each (16): same hierarchy without meshes / katana / camera; every bone baked per frame
                                            (Mech_* / Mech_Ana_* constraint and driver results included: hydraulic cylinder, hoses, carriages,
                                            vents), the scabbard mouth baked (Draw / Sheathe)
OUTDIR/fx/                                  CamFX / BodyFX tables (copied unchanged from the approved animation exports), CyberFX tables of all
                                            16 takes written here from this file (v08b glow driver)
OUTDIR/textures/                            CA8 normal map (copied) and the katana textures (packed in the file, written as PNG)
OUTDIR/events.json, OUTDIR/materials_urp.json, OUTDIR/evidence/export_log.json
FX layers (FX_CamShake / FX_Body / FX_Cyber) are at rest in every FBX: the effect layers are applied from the tables (as for v06 / combo3).

events.json adds to the v06 content: the Combo3_Attack3 split into hits 1-3 (segment start / impact / end, from the approved key-pose markers
of the file, with the measured katana-tip speed and the measured joins of Recover_After1 / Recover_After2 onto Attack3), the GuardSlam impact
frame and the lengths of the three guard hits."""
import bpy, sys, os, json, math, shutil, csv
import numpy as np
from mathutils import Matrix
OUTD = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
ART = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", ".."))           # .../ArtSource
SRC_C3 = os.path.join(ART, "Anim", "Katana", "combo3", "anim_v04", "unity_export")
SRC_M6 = os.path.join(ART, "Anim", "Katana", "moves6", "anim_v05", "unity_export")
for d in ("fbx", "fx", "textures", "evidence"):
    os.makedirs(os.path.join(OUTD, d), exist_ok=True)
scn = bpy.context.scene; O = bpy.data.objects
rig = O["RArm_Rig"]; kat = O["Katana_Cyber_v01"]; fxc = O["FX_Cyber"]
MESHES = sorted([o for o in bpy.data.collections["CA_CyberArm"].objects if o.type == "MESH"], key=lambda o: o.name)
FXH = ["FX_CamBase", "FX_CamShake", "FX_BodyBase", "FX_Body"]
SCAB = ["M6_ScabbardProxy_Mouth", "M6_ScabbardSocket", "Katana_ScabbardSlot", "Katana_HandSlot"]
TAKES = [("Katana_Attack3", "Combo3_Attack3"), ("Katana_Recover_After1", "Combo3_Recover_After1"), ("Katana_Recover_After2", "Combo3_Recover_After2")] + \
        [(a, a) for a in ("Katana_Dash", "Katana_GuardEnter", "Katana_GuardHold", "Katana_GuardHit", "Katana_GuardHitHeavy", "Katana_GuardHitLeft",
                          "Katana_GuardExit", "Katana_GuardSlam", "Katana_JumpStart", "Katana_JumpAir", "Katana_JumpLand", "Katana_Draw", "Katana_Sheathe")]
LOG = {"file": bpy.data.filepath, "takes": {}, "files": []}
mx = lambda m: np.array([list(r) for r in m], dtype=float)


def setact(ob, a):
    if ob.animation_data is None:
        ob.animation_data_create()
    ob.animation_data.action = a
    if a is not None:
        ob.animation_data.action_slot = a.slots[0]


def fset(f):
    scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))


def fx_rest():
    for n in ("FX_CamShake", "FX_Body", "FX_Cyber", "M6_ScabbardProxy_Mouth"):
        setact(O[n], None)
    O["FX_CamShake"].matrix_basis = Matrix.Identity(4); O["FX_Body"].matrix_basis = Matrix.Identity(4)
    for k in ("CF_Glow", "CF_VentOpen"):
        if k in fxc.keys():
            fxc[k] = 0.0
    m = O["M6_ScabbardProxy_Mouth"]; b = Matrix(json.load(open(os.path.join(os.path.dirname(bpy.data.filepath), "evidence", "build_allmotions.json")))["scabbard_mouth_rest_basis"])
    m.location, m.rotation_quaternion = b.to_translation(), b.to_quaternion()


def take_setup(an):
    """Assign a take exactly as it is exported: arm action, scabbard mouth layer, FX_Cyber layer (Combo3 only); camera / body layers at rest."""
    fx_rest()
    a = bpy.data.actions[an]; setact(rig, a)
    sp = bpy.data.actions.get(an + "_ScabbardProxy")
    if sp:
        setact(O["M6_ScabbardProxy_Mouth"], sp)
    cf = bpy.data.actions.get(an + "_CyberFX")          # Combo3: vents (Mech_VentB / C, driven by FX_Cyber) open as in the v06 export
    if cf:
        setact(fxc, cf)
    return a, sp, cf


def fbx(path, objs, anim, f0=0, f1=0, take=None):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = O["RArm_Rig"]
    scn.frame_start, scn.frame_end = int(f0), int(f1)
    if take:
        scn.name = take                  # the FBX take (AnimStack) is named after the scene
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH", "EMPTY", "CAMERA"}, use_mesh_modifiers=False,
                             mesh_smooth_type="FACE", add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
                             armature_nodetype="NULL", bake_anim=anim, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                             bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0,
                             bake_anim_simplify_factor=0.0, path_mode="STRIP", embed_textures=False, axis_forward="-Z", axis_up="Y",
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", use_custom_props=False)
    LOG["files"].append(os.path.relpath(path, OUTD)); print("UAX", os.path.basename(path), os.path.getsize(path), flush=True)
    return os.path.getsize(path)


# ---- glow drivers of this file (evaluated from their expressions; FX_Cyber custom properties are the variables)
def driver_fn(mat, path_part):
    fc = next(f for f in mat.node_tree.animation_data.drivers if path_part in f.data_path)
    d = fc.driver; vs = [(v.name, v.targets[0].data_path) for v in d.variables]
    return d.expression, (lambda: eval(d.expression, {"__builtins__": {}}, {n: float(eval("fxc" + p)) for n, p in vs}))


ARM_GLOW_MAT = bpy.data.materials["M_CA8_GlowBlue"]; KAT_MAT = kat.material_slots[0].material
ARM_EXPR, arm_glow = driver_fn(ARM_GLOW_MAT, "BSDF")
KAT_EXPR, kat_glow = driver_fn(KAT_MAT, "KG_Glow")
LOG["glow_drivers"] = {"M_CA8_GlowBlue (arm)": ARM_EXPR, KAT_MAT.name + " (katana)": KAT_EXPR, "variables": "b / base = FX_Cyber CF_GlowBase, g = FX_Cyber CF_Glow"}

# =====================================================================================================================================
# A. measurements on the source rig (before the export rig exists): which bones scale, Attack3 split, joins, guard / slam data
# =====================================================================================================================================
# katana tip in katana object space = the mesh vertex farthest from the katana origin
kv = [v.co.copy() for v in kat.data.vertices]
TIP = max(kv, key=lambda c: c.length)
LOG["katana_tip_local_m"] = [round(x, 5) for x in TIP]


def tip_rig():
    return rig.matrix_world.inverted() @ kat.matrix_world @ TIP


def sock_rig():
    return rig.pose.bones["Katana_Socket.R"].matrix.copy()


def pose_all():
    return {b.name: mx(b.matrix) for b in rig.pose.bones}


SCALED = {}                                            # bone -> max |scale - 1| of its armature-space pose matrix over every take frame
for take, an in TAKES:
    a, _, _ = take_setup(an); f0, f1 = (int(round(v)) for v in a.frame_range)
    for i in range(int(round((f1 - f0) * 4)) + 1):
        fset(f0 + i / 4.0)
        for pb in rig.pose.bones:
            s = max(abs(x - 1.0) for x in pb.matrix.to_scale())
            if s > 1e-5:
                SCALED[pb.name] = max(SCALED.get(pb.name, 0.0), s)
LOG["scaled_bones_max_dev"] = {k: round(v, 5) for k, v in sorted(SCALED.items())}

# ---- key-pose markers of the file (scene markers = combo3 approved key poses, action pose markers = moves6)
SM = {m.name: m for m in scn.timeline_markers}


def mtime(name):
    """Key time of a combo3 marker: markers sit on whole frames; the exact (sub-frame) key time is in the marker name (P03_f7.272)."""
    n = next(k for k in SM if k == name or k.startswith(name + "_f"))
    return (float(n.split("_f")[1]) if "_f" in n else float(SM[n].frame)), n


LOG["combo3_markers"] = sorted([[m.frame, m.name] for m in scn.timeline_markers])
LOG["moves6_pose_markers"] = {an: sorted([[m.frame, m.name] for m in bpy.data.actions[an].pose_markers]) for _, an in TAKES[3:]}

# ---- katana tip speed (rig space, 0.25 f) over Attack3 and GuardSlam
SPEED = {}
for an in ("Combo3_Attack3", "Katana_GuardSlam"):
    a, _, _ = take_setup(an); f0, f1 = a.frame_range; prev = None; rows = []
    for i in range(int(round((f1 - f0) * 4)) + 1):
        f = f0 + i / 4.0; fset(f); p = tip_rig()
        if prev is not None:
            rows.append([round(f - 0.125, 3), round((p - prev).length * 1000.0 * 4.0, 1)])      # mm per frame, centred between samples
        prev = p
    SPEED[an] = rows


def speed_peak(an, a, b):
    r = max((x for x in SPEED[an] if a <= x[0] <= b), key=lambda x: x[1]); return {"frame": r[0], "mm_per_frame": r[1]}


# ---- Attack3 split (approved key poses; names from KEYPOSES_REPORT_v10 §3, execution intervals from ANIM_REPORT_v04 table 1-1)
HITS = [
    {"hit": 1, "segment": ["P00", "P05"], "windup": ["P01", "P02"], "execution": ["P02", "P05"], "impact_pose": "P03", "contact_window": ["P03", "P04"],
     "end_branch": "BRANCH_1hit_to_Recover_After1", "recover_take": "Katana_Recover_After1",
     "impact_basis": "P03 = '1타 베기 (접촉 무렵)' (KEYPOSES_REPORT_v10 §3); P03->P03b->P04 '접촉 통과 등속' (ANIM_REPORT_v01 §2.1); "
                     "contact window P03 (접촉) -> P04 (1타 베기 통과)"},
    {"hit": 2, "segment": ["P05", "P10"], "hold_before": "H05", "execution": ["H05", "P10"], "impact_pose": "P09", "contact_window": ["P08", "P09"],
     "end_branch": "BRANCH_2hit_to_Recover_After2", "recover_take": "Katana_Recover_After2",
     "impact_basis": "P09 = '2타 베기 (접촉 무렵)' (KEYPOSES_REPORT_v10 §3; KEYPOSES_REPORT_v06 'P09 (접촉)'); contact window P08 ('2타 베기 시작') -> P09. "
                     "The measured tip-speed peak of the hit-2 execution (f16.6) lies between P06b (1->2 연결 중간, f16.506) and P07 (2타 준비, f16.832), "
                     "i.e. before the cut start P08 (f17.559)"},
    {"hit": 3, "segment": ["P10", "H19"], "hold_before": "H10", "execution": ["P12", "P15"], "impact_pose": "P13", "contact_window": ["P13", "P14"],
     "end_branch": None, "recover_take": None,
     "impact_basis": "contact poses of hit 3 = P13 (f29) and P14 (f30) (KEYPOSES_REPORT_v07: '접촉 포즈 P03·P09·P13·P14'); P13 = '3타 베기 (칼날 전방 통과)' "
                     "(v10 §3) is the first contact pose and coincides with the measured tip-speed peak; contact window P13 -> P14"}]
split = []
for h in HITS:
    s0, s0n = mtime(h["segment"][0]); s1, s1n = mtime(h["segment"][1])
    e0, e0n = mtime(h["execution"][0]); e1, e1n = mtime(h["execution"][1])
    ip, ipn = mtime(h["impact_pose"]); c0, _ = mtime(h["contact_window"][0]); c1, _ = mtime(h["contact_window"][1])
    row = {"hit": h["hit"], "segment_start_frame": s0, "segment_end_frame": s1, "segment_markers": [s0n, s1n],
           "execution_frames": [e0, e1], "execution_markers": [e0n, e1n],
           "impact_frame": ip, "impact_marker": ipn, "impact_event_frame": int(round(ip)), "impact_time_s": round(ip / 30.0, 4),
           "contact_window_frames": [c0, c1], "tip_speed_peak_in_execution": speed_peak("Combo3_Attack3", e0, e1),
           "tip_speed_at_impact_mm_per_frame": min(SPEED["Combo3_Attack3"], key=lambda x: abs(x[0] - ip))[1], "impact_basis": h["impact_basis"]}
    if "hold_before" in h:
        row["hold_before_execution"] = list(mtime(h["hold_before"]))
    if h["end_branch"]:
        row["branch_marker"] = [h["end_branch"], SM[h["end_branch"]].frame]
        row["recover_take"] = h["recover_take"]
    if h["hit"] == 3:
        row["idle_reached"] = list(mtime("P19")); row["clip_end"] = list(mtime("H19"))
        row["recovery_keys"] = [list(mtime(n)) for n in ("H15", "P16", "P17", "P18", "P19")]
    split.append(row)


# ---- joins: Recover_After1/2 f0 vs Attack3 at the branch frame (and the first 1.5 f, where both carry the same overshoot), idle pose
def hand_and_pose(an, f):
    take_setup(an); fset(f); return sock_rig(), pose_all(), tip_rig()


def diff(A, B):
    (sa, pa, ta), (sb, pb_, tb) = A, B
    q = sa.to_quaternion().rotation_difference(sb.to_quaternion())
    return {"hand_socket_mm": round((sa.to_translation() - sb.to_translation()).length * 1000, 4), "hand_rot_deg": round(math.degrees(abs(q.angle)), 4),
            "tip_mm": round((ta - tb).length * 1000, 4), "all_bones_matrix_maxdiff": float(max(np.abs(pa[k] - pb_[k]).max() for k in pa))}


joins = {}
for h in split[:2]:
    bf = float(h["branch_marker"][1]); rt = dict(TAKES)[h["recover_take"]]
    per = [{"t": t, **diff(hand_and_pose("Combo3_Attack3", bf + t), hand_and_pose(rt, t))} for t in (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5)]
    joins[h["recover_take"]] = {"joins_attack3_at_frame": bf, "recover_frame": 0, "marker": h["branch_marker"][0],
                                "pose": "P05 (1타 끝)" if h["hit"] == 1 else "P10 (2타 끝)", "diff_at_join": per[0], "diff_first_1p5_frames": per}
idle = {"Attack3_f0_vs_Attack3_f45": diff(hand_and_pose("Combo3_Attack3", 0), hand_and_pose("Combo3_Attack3", 45)),
        "Attack3_f0_vs_Recover_After1_f12": diff(hand_and_pose("Combo3_Attack3", 0), hand_and_pose("Combo3_Recover_After1", 12)),
        "Attack3_f0_vs_Recover_After2_f12": diff(hand_and_pose("Combo3_Attack3", 0), hand_and_pose("Combo3_Recover_After2", 12))}

# ---- guard: hit lengths, start / end = GuardHold pose; slam impact
gh0 = hand_and_pose("Katana_GuardHold", 0)
guard = {}
for an in ("Katana_GuardHit", "Katana_GuardHitHeavy", "Katana_GuardHitLeft"):
    a = bpy.data.actions[an]; f0, f1 = (int(round(v)) for v in a.frame_range)
    guard[an] = {"frames": [f0, f1], "keys": f1 - f0 + 1, "seconds": round((f1 - f0) / 30.0, 4),
                 "pose_markers": sorted([[m.frame, m.name] for m in a.pose_markers]),
                 "start_vs_GuardHold_f0": diff(hand_and_pose(an, f0), gh0), "end_vs_GuardHold_f0": diff(hand_and_pose(an, f1), gh0)}
guard_links = {"GuardEnter_end_vs_GuardHold_f0": diff(hand_and_pose("Katana_GuardEnter", 11), gh0),
               "GuardExit_f0_vs_GuardHold_f0": diff(hand_and_pose("Katana_GuardExit", 0), gh0),
               "GuardSlam_f0_vs_GuardHold_f0": diff(hand_and_pose("Katana_GuardSlam", 0), gh0)}
sl = bpy.data.actions["Katana_GuardSlam"]; slm = {m.name: m.frame for m in sl.pose_markers}
slam = {"take": "Katana_GuardSlam", "frames": [0, 21], "impact_frame": slm["S4"], "impact_pose": "S4", "impact_time_s": round(slm["S4"] / 30.0, 4),
        "pose_markers": sorted([[m.frame, m.name] for m in sl.pose_markers]),
        "anticipation": ["SA", slm["SA"]], "end_pose": ["S5", slm["S5"]], "back_to_idle": ["IDLE", slm["IDLE"]],
        "tip_speed_peak_S2_to_S4": speed_peak("Katana_GuardSlam", slm["S2"], slm["S4"]),
        "tip_speed_peak_SA_to_S2": speed_peak("Katana_GuardSlam", slm["SA"], slm["S2"]),
        "impact_basis": "moves6 ANIM_REPORT_v01 §3: '임팩트 S4 f8 -> 제동 -> 오버슈트·반동 f10.4–12.2'; m6a_design.json SL overshoot key pose Kp = S4; "
                        "S4 stays at f8 in v02–v05 (v02 moved only S3 f7 -> f6.5)",
        "starts_from": "GuardHold pose (GHOLD f0)"}
LOG["speed"] = SPEED

# =====================================================================================================================================
# B. export rig.  RArm_Rig stretches UpperArm.R / Forearm.R / ForearmTwist_Mid.R / ForearmTwist_Wrist.R by bone scale (ARM_STRETCH) and
# their children do not inherit scale (inherit_scale NONE); the v08b helper bones Mech_Ana_H_0/H_1/Bic/TriS scale through Stretch To.
# FBX / Unity always inherit the parent's scale, so children of a scaling bone would come out sheared.  As in the v06 export the FBX
# carries a copy of the rig in which every child of a bone that scales in any take (measured above, SCALED) hangs from its nearest
# non-scaling ancestor (= Shoulder_Root.R for the arm chain); each bone copies the original bone's transform (Copy Transforms, world
# space), so the baked keys reproduce the Blender evaluation.  Bone names, rest matrices and the rest of the hierarchy are unchanged.
# =====================================================================================================================================
rig.name = "RArm_Rig_src"
exr = rig.copy(); exr.data = rig.data.copy(); exr.name = "RArm_Rig"; exr.data.name = "RArm_Rig_export"
scn.collection.objects.link(exr)
exr.animation_data_clear()
for c in list(exr.constraints):
    exr.constraints.remove(c)
for o in bpy.context.selected_objects:
    o.select_set(False)
exr.select_set(True); bpy.context.view_layer.objects.active = exr
bpy.ops.object.mode_set(mode="EDIT")
moved = []
EB = exr.data.edit_bones
for eb in EB:
    if eb.parent and eb.parent.name in SCALED:
        p = eb.parent
        while p is not None and p.name in SCALED:
            p = p.parent
        moved.append([eb.name, eb.parent.name, p.name]); eb.use_connect = False; eb.parent = p
bpy.ops.object.mode_set(mode="OBJECT")
for b in exr.data.bones:
    b.inherit_scale = "FULL"
for pb in exr.pose.bones:
    for c in list(pb.constraints):
        pb.constraints.remove(c)
    pb.matrix_basis = Matrix.Identity(4)
    c = pb.constraints.new("COPY_TRANSFORMS"); c.target = rig; c.subtarget = pb.name
scaled_with_children = sorted({b.parent.name for b in exr.data.bones if b.parent and b.parent.name in SCALED})
LOG["export_rig"] = {"reparented": moved, "scaled_bones_with_children_after": scaled_with_children,
                     "rest_maxdiff": float(max(np.abs(np.array(exr.data.bones[b.name].matrix_local) - np.array(b.matrix_local)).max() for b in rig.data.bones))}
hs = O["Katana_HandSlot"]; hw = hs.matrix_world.copy()
for m in MESHES:
    m.parent = exr
    for md in m.modifiers:
        if md.type == "ARMATURE":
            md.object = exr
hs.parent = exr; hs.parent_type = "BONE"; hs.parent_bone = "Katana_Socket.R"; bpy.context.view_layer.update(); hs.matrix_world = hw

# ---- model FBX: katana re-parented in memory under Katana_HandSlot (same world matrix -> identity local)
fx_rest(); setact(rig, None); rig["ARM_STRETCH"] = 1.0
for pb in rig.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
scn.frame_set(0)
w = kat.matrix_world.copy(); kat.parent = O["Katana_HandSlot"]; kat.parent_type = "OBJECT"; kat.matrix_parent_inverse = Matrix.Identity(4)
kat.matrix_basis = Matrix.Identity(4); bpy.context.view_layer.update()
LOG["katana_reparent_maxdiff"] = float(np.abs(np.array(kat.matrix_world) - np.array(w)).max())
model_objs = [O[n] for n in FXH + SCAB + ["RArm_Rig", "CAM_FP_Anim"]] + MESHES + [kat]
LOG["model"] = {"fbx": "fbx/CyberArm_v08b.fbx", "objects": [o.name for o in model_objs],
                "mesh_tris": {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in MESHES + [kat]},
                "size_bytes": fbx(os.path.join(OUTD, "fbx", "CyberArm_v08b.fbx"), model_objs, False)}

# ---- takes (+ CyberFX tables of every take from this file's FX_Cyber layer and glow drivers)
take_objs = [O[n] for n in FXH + SCAB + ["RArm_Rig"]]
cyber_rows = {}
for take, an in TAKES:
    a, sp, cf = take_setup(an)
    f0, f1 = (int(round(v)) for v in a.frame_range)
    for step, suf in ((1.0, ""), (0.25, "_q")):
        rows = ["frame,CF_VentOpen,CF_Glow,emission_strength,ARM_STRETCH,katana_emission_strength"]
        for i in range(int(round((f1 - f0) / step)) + 1):
            f = f0 + i * step; fset(f)
            rows.append("%.2f,%.4f,%.4f,%.4f,%.4f,%.4f" % (f, fxc["CF_VentOpen"], fxc["CF_Glow"], arm_glow(), rig["ARM_STRETCH"], kat_glow()))
        p = os.path.join(OUTD, "fx", "%s_CyberFX%s.csv" % (an, suf)); open(p, "w").write("\n".join(rows) + "\n"); LOG["files"].append("fx/" + os.path.basename(p))
        cyber_rows[an + suf] = len(rows) - 1
    md = 0.0                                             # export rig vs source rig over the take (armature space, every whole frame)
    for f in range(f0, f1 + 1):
        scn.frame_set(f)
        md = max(md, max(float(np.abs(np.array(exr.pose.bones[b.name].matrix) - np.array(b.matrix)).max()) for b in rig.pose.bones))
    # The exporter writes the static node transforms (FBX default Lcl values) from the frame current at export time.  v06 used the first
    # unstretched frame of the take; in v08b the Stretch To helper bones (Mech_Ana_Bic / TriS / H_0 / H_1) are never at scale 1 inside a take
    # (e.g. GuardExit f0 Mech_Ana_Bic Y scale 0.816), and a scaled default left the re-imported scale keys divided by that default (first
    # export: pose error up to 0.21).  So the default is the rest pose: the export rig's Copy Transforms influence is keyed 0 at f0-1 and
    # 1 from f0 (CONSTANT), the export runs with f0-1 current; the baked range f0..f1 is unaffected (influence 1 there).
    for pb in exr.pose.bones:
        c = pb.constraints[0]
        c.influence = 0.0; c.keyframe_insert("influence", frame=f0 - 1)
        c.influence = 1.0; c.keyframe_insert("influence", frame=f0)
    ia = exr.animation_data.action
    for fc in [fc for lay in ia.layers for st in lay.strips for cb in st.channelbags for fc in cb.fcurves]:
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"
    scn.frame_set(f0 - 1)
    rest_dev = max(float(np.abs(np.array(pb.matrix) - np.array(exr.data.bones[pb.name].matrix_local)).max()) for pb in exr.pose.bones)
    md_on = 0.0
    path = os.path.join(OUTD, "fbx", "CyberArm_v08b@%s.fbx" % take)
    size = fbx(path, take_objs, True, f0, f1, take)
    for f in range(f0, f1 + 1):                          # the influence keys do not change the baked range
        scn.frame_set(f)
        md_on = max(md_on, max(float(np.abs(np.array(exr.pose.bones[b.name].matrix) - np.array(b.matrix)).max()) for b in rig.pose.bones))
    exr.animation_data.action = None; bpy.data.actions.remove(ia)
    for pb in exr.pose.bones:
        pb.constraints[0].influence = 1.0
    LOG["takes"][take] = {"action": an, "frames": [f0, f1], "keys": f1 - f0 + 1, "seconds": round((f1 - f0) / 30.0, 4),
                          "scabbard_layer": sp.name if sp else None, "cyberfx_layer": cf.name if cf else None, "fbx": "fbx/" + os.path.basename(path),
                          "export_rig_vs_source_maxdiff": md, "export_rig_vs_source_maxdiff_with_influence_keys": md_on,
                          "static_frame": f0 - 1, "static_pose": "rest", "static_pose_vs_rest_maxdiff": rest_dev, "size_bytes": size}
LOG["cyberfx_rows"] = cyber_rows

# ---- FX tables: copy unchanged + compare with the effect layers stored in this file
copied = []
for src, pref in ((SRC_C3, "Combo3_"), (SRC_M6, "Katana_")):
    for fn in sorted(os.listdir(src)):
        if fn.endswith(".csv") and fn.startswith(pref):
            shutil.copy2(os.path.join(src, fn), os.path.join(OUTD, "fx", fn)); copied.append(fn)
shutil.copy2(os.path.join(SRC_C3, "fx_tables.json"), os.path.join(OUTD, "fx", "fx_tables_combo3.json"))
shutil.copy2(os.path.join(SRC_M6, "fx_tables.json"), os.path.join(OUTD, "fx", "fx_tables_moves6.json"))
LOG["fx_copied"] = copied
cmp = {}
for take, an in TAKES:
    for suf, ob in (("_CamFX", "FX_CamShake"), ("_BodyFX", "FX_Body")):
        p = os.path.join(OUTD, "fx", "%s%s_q.csv" % (an, suf))
        fa = bpy.data.actions.get(an + suf)
        if not (os.path.exists(p) and fa):
            cmp[an + suf] = "missing"; continue
        setact(O[ob], fa); o = O[ob]; md = 0.0; n = 0
        for row in csv.DictReader(open(p)):
            f = float(row["frame"]); fset(f)
            r = [math.degrees(v) for v in o.rotation_euler]; l = list(o.location)
            if suf == "_CamFX":
                got = [r[0], -r[1], -r[2]] + ([l[2]] if "z_m" in row else [])          # combo3 tables have no z column
                ref = [float(row[k]) for k in ("pitch_deg", "yaw_deg", "roll_deg", "z_m") if k in row]
            else:
                got = r + l; ref = [float(row[k]) for k in ("rx_deg", "ry_deg", "rz_deg", "x_m", "y_m", "z_m")]
            md = max(md, max(abs(x - y) for x, y in zip(got, ref))); n += 1
        cmp[an + suf] = {"rows": n, "max_abs_diff": round(md, 7)}
        setact(O[ob], None)
LOG["fx_tables_vs_file"] = cmp
# Combo3 CyberFX: the v06 tables (same Combo3_*_CyberFX layers) vs the ones written here: CF_VentOpen / CF_Glow / ARM_STRETCH must agree
v6 = os.path.join(ART, "Arms", "CyberHand_v06", "unity_export_all", "fx")
cyc = {}
for an in ("Combo3_Attack3", "Combo3_Recover_After1", "Combo3_Recover_After2"):
    A = list(csv.DictReader(open(os.path.join(v6, an + "_CyberFX_q.csv")))); B = list(csv.DictReader(open(os.path.join(OUTD, "fx", an + "_CyberFX_q.csv"))))
    cyc[an] = {"rows": [len(A), len(B)], "max_abs_diff_vent_glow_stretch": max(abs(float(x[k]) - float(y[k])) for x, y in zip(A, B) for k in ("CF_VentOpen", "CF_Glow", "ARM_STRETCH"))}
LOG["cyberfx_combo3_vs_v06_tables"] = cyc

# ---- textures
tex = {}
for img in bpy.data.images:
    if img.name in ("Render Result", "Viewer Node"):
        continue
    dst = os.path.join(OUTD, "textures", img.name + ".png")
    if img.packed_file:
        img.filepath_raw = dst; img.file_format = "PNG"; img.save(filepath=dst)
        tex[img.name] = {"file": "textures/" + os.path.basename(dst), "source": "packed in CyberArm_v08b.blend", "size": list(img.size), "colorspace": img.colorspace_settings.name}
    elif img.filepath:
        src = bpy.path.abspath(img.filepath); shutil.copy2(src, dst)
        tex[img.name] = {"file": "textures/" + os.path.basename(dst), "source": os.path.relpath(src, ART), "size": list(img.size), "colorspace": img.colorspace_settings.name}
LOG["textures"] = tex


# ---- materials -> URP Lit
def node_inputs(mat):
    b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    links = {(l.to_node.name, l.to_socket.name): l.from_node for l in mat.node_tree.links}
    def tex_of(sock):
        n = links.get((b.name, sock))
        while n is not None and n.type != "TEX_IMAGE":
            ins = [l.from_node for l in mat.node_tree.links if l.to_node == n]
            n = ins[0] if ins else None
        return n.image.name if n is not None else None
    return b, tex_of


def srgb_hex(c):
    enc = lambda x: 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
    return "#" + "".join("%02X" % int(round(max(0.0, min(1.0, enc(x))) * 255)) for x in c)


fxc["CF_GlowBase"], fxc["CF_Glow"] = 1.0, 0.0                       # rest values of the glow drivers
mats = {}
for o in MESHES + [kat]:
    for s in o.material_slots:
        m = s.material
        if not m or m.name in mats:
            continue
        b, tex_of = node_inputs(m)
        rough = b.inputs["Roughness"].default_value
        em_col = list(b.inputs["Emission Color"].default_value[:3]); em_str = b.inputs["Emission Strength"].default_value
        drv = [f.driver.expression for f in (m.node_tree.animation_data.drivers if m.node_tree.animation_data else [])]
        rest = arm_glow() if m == ARM_GLOW_MAT else (kat_glow() if m == KAT_MAT else None)
        mats[m.name] = {"used_by": sorted({x.name for x in MESHES + [kat] if any(ss.material == m for ss in x.material_slots)}),
                        "base_color_linear": [round(x, 4) for x in b.inputs["Base Color"].default_value[:3]],
                        "base_color_texture": tex_of("Base Color"), "metallic": round(b.inputs["Metallic"].default_value, 4),
                        "metallic_roughness_texture": tex_of("Metallic") or tex_of("Roughness"),
                        "roughness": round(rough, 4), "smoothness": round(1.0 - rough, 4), "normal_texture": tex_of("Normal"),
                        "emission_color_linear": [round(x, 4) for x in em_col], "emission_strength_blender": round(em_str, 4),
                        "emission_texture": tex_of("Emission Color"), "emission_driver": drv}
        if rest is not None:
            mats[m.name]["emission_rest_strength"] = round(rest, 4)
        if m == ARM_GLOW_MAT:
            mats[m.name]["emission_color_srgb_hex"] = srgb_hex(em_col)
            mats[m.name]["emission_hdr_rest_linear"] = [round(x * rest, 4) for x in em_col]
json.dump({"note": "URP Lit: Base Map colour = base_color_linear (linear; Unity colour pickers are sRGB - convert, or set via script in linear), "
                   "Metallic / Smoothness = values below (smoothness = 1 - roughness; source alpha of the metallic map if a texture is given), "
                   "Normal Map = normal_texture (OpenGL +Y, import as Normal map), Emission = HDR colour x strength.  v08b arm glow M_CA8_GlowBlue: "
                   "colour linear (0.028, 0.198, 1.0) = sRGB #2F7BFF, strength = CF_GlowBase*2.5 + CF_Glow*6 (driver 'b*2.5 + g*6.0'; rest 2.5) = "
                   "fx/<action>_CyberFX.csv emission_strength.  Katana glow keeps the v06 driver CF_GlowBase*1.5 + CF_Glow*6 (rest 1.5) = "
                   "fx/<action>_CyberFX.csv katana_emission_strength.  Blender strength 1 ~ Unity intensity 0 EV (tune by eye, not checked in Unity).  "
                   "Chrome (M_CA8_BrightMetal) needs a reflection probe.",
           "materials": mats}, open(os.path.join(OUTD, "materials_urp.json"), "w"), indent=1, ensure_ascii=False)
LOG["materials"] = sorted(mats)

# ---- events
ev = json.load(open(os.path.join(SRC_M6, "events.json")))
json.dump({"fps": 30, "take_names": {t: a for t, a in TAKES},
           "sword_parent": [{"take": "Katana_Draw", "frame": 0, "katana_parent": "Katana_HandSlot", "from": "Katana_ScabbardSlot",
                             "note": "the take starts with the katana already in the hand (moves6: hand influence 1 from f0; scabbard only before f0)"},
                            {"take": "Katana_Sheathe", "frame": 19, "katana_parent": "Katana_ScabbardSlot", "from": "Katana_HandSlot",
                             "note": "moves6: Child Of hand 1 -> 0 between f18 and f19; from f19 the katana stays in the scabbard"}],
           "reparent_rule": "Set Katana_Cyber_v01.parent = <slot> with localPosition = 0, localRotation = identity, localScale = 1 "
                            "(both slots are placed at the katana origin; worldPositionStays = false)",
           "loops": ev["loops"], "loop_note": "inclusive frame ranges of the take to loop (moves6 v05 events.json)",
           "attack3_split": {
               "take": "Katana_Attack3", "frames": [0, 45],
               "note": "One clip, three cuts in order.  Frames are take frames (30 fps; the FBX key at frame f is the Blender frame f).  "
                       "segment = the part of Attack3 to play for that hit; a hit with no further input ends at segment_end_frame and continues with its "
                       "recover_take from frame 0 (the poses are equal there, see recover_joins); with input the clip simply plays on into the next "
                       "segment.  impact_frame = key time of the approved contact key pose (marker name carries the sub-frame time), "
                       "impact_event_frame = nearest whole frame for an AnimationEvent.  execution_frames = cut start -> cut end keys "
                       "(Combo3 ANIM_REPORT_v04 table 1-1).  Idle = Attack3 f0 (P00) = Recover end f12 = Attack3 f43-45 (P19 / H19).",
               "hits": split},
           "recover_joins": joins, "idle_pose_checks": idle,
           "guard_slam": slam,
           "guard_hits": {"note": "guard hits A / B (heavy) / C (from the left): start and end in the GuardHold pose; return to Katana_GuardHold after the take",
                          **guard, "links": guard_links},
           "measure_note": "tip = katana vertex farthest from its origin, rig space, 0.25 f samples, FX layers at rest; diffs: hand socket position / rotation, "
                           "katana tip, max abs difference of every bone's armature-space matrix",
           "source_events": "Anim/Katana/moves6/anim_v05/unity_export/events.json; combo3 key-pose markers of CyberArm_v08b.blend (= Combo3_anim_v04.blend)"},
          open(os.path.join(OUTD, "events.json"), "w"), indent=1, ensure_ascii=False)
json.dump(LOG, open(os.path.join(OUTD, "evidence", "export_log.json"), "w"), indent=1)
print("UAX_DONE dirty=%s" % bpy.data.is_dirty, json.dumps({k: LOG[k] for k in ("scaled_bones_max_dev", "export_rig", "fx_tables_vs_file", "cyberfx_combo3_vs_v06_tables")})[:4000])
print("UAX_TAKES", json.dumps({t: [v["export_rig_vs_source_maxdiff"], v["static_frame"]] for t, v in LOG["takes"].items()}))
