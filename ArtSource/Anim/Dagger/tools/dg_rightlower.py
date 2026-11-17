"""Right-arm companion clips for the dagger throw (user: "the right arm goes down, the throw is left-hand only").
  blender -b --factory-startup --disable-autoexec Dagger_Throw_v02.blend --python dg_rightlower.py -- OUT.blend OUT_METRICS.json
New actions only (approved keys / clips untouched):
  Katana_ThrowLower           idle (Combo3_Attack3 f0) -> lowered (right arm + katana to the lower right, katana out of the game camera)
                              -> held through release / follow-through -> back to idle; ends exactly on the idle values
  Katana_ThrowLower_FromGuard same, starting from Katana_GuardHold f0 (guard released straight into the lowered pose)
Lowered pose: candidate wrist positions x katana directions solved through the rig (fixed point + Nelder-Mead on the IK_Hand.R rotation, wrist
limits included); picked = least katana on screen, then smallest residual.  Timing follows Dagger_Throw_L v02 (grab f1.643, cock f4.6,
release f6.9, follow-through end f10.7, left return f14.7 -> f21).  Checks every 0.25 frame (left arm + dagger x right arm + katana
intersections, min distance, camera distance, katana x right-arm meshes, right joint ranges)."""
import sys, os, json, math, itertools
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
from dg_common import fset

a = sys.argv[sys.argv.index("--") + 1:]
OUT, OUTJ = os.path.abspath(a[0]), os.path.abspath(a[1])
scn = bpy.context.scene; O = bpy.data.objects
R = O["RArm_Rig"]; L = O["LArm_Rig"]; K = O["Katana_Cyber_v01"]; D = O["Dagger_v01"]; cam = O["CAM_FP_Anim"]
IK = R.pose.bones["IK_Hand.R"]; POLE = R.pose.bones["IK_ElbowPole.R"]
M = {}
for ob in ("FX_CamShake", "FX_Body", "FX_Cyber"):
    o = O[ob]
    if o.animation_data:
        o.animation_data.action = None
    if ob != "FX_Cyber":
        o.matrix_basis = Matrix.Identity(4)
    else:
        o["CF_VentOpen"] = 0.0; o["CF_Glow"] = 0.0
A3 = bpy.data.actions["Combo3_Attack3"]; GH = bpy.data.actions["Katana_GuardHold"]


def chans(act, f):
    return {(fc.data_path, fc.array_index): fc.evaluate(f) for ly in act.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves}


IDLE = chans(A3, 0.0); GUARD = chans(GH, 0.0)
M["channels"] = sorted("%s[%d]" % k for k in IDLE)
# static state for solving: no action, dials of the idle frame
R.animation_data.action = None
for (p, i), v in IDLE.items():
    if p.startswith("constraints["):
        R.path_resolve(p.rsplit(".", 1)[0]).eval_time = v
    elif p.startswith('["'):
        R[p[2:-2]] = v
for pb in R.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
Mw = R.matrix_world.inverted()
SOCK = lambda: R.matrix_world @ R.pose.bones["Katana_Socket.R"].matrix
kme = K.data; KV = [v.co.copy() for v in kme.vertices][::5]
fy = math.tan(cam.data.angle_y / 2); fx = math.tan(cam.data.angle_x / 2); CI = cam.matrix_world.inverted()


def onscreen():
    mw = K.matrix_world; n = 0; vmax = -9
    for v in KV:
        pc = CI @ (mw @ v)
        if pc.z < -0.01:
            u, w = (pc.x / -pc.z) / fx, (pc.y / -pc.z) / fy
            if abs(u) <= 1 and abs(w) <= 1:
                n += 1; vmax = max(vmax, w)
    return n / len(KV), vmax


def solve(wrist, d, pole):
    POLE.matrix = Mw @ Matrix.Translation(Vector(pole)); bpy.context.view_layer.update()
    tgt = Vector(d).normalized()

    def apply(q):
        IK.matrix = Mw @ (Matrix.Translation(Vector(wrist)) @ q.to_matrix().to_4x4()); bpy.context.view_layer.update()
        return tgt.angle(SOCK().to_3x3().col[1].normalized()) + 0.02 * math.radians(R["IK turn gap (deg)"])
    best = None
    for q0 in (Quaternion(), Quaternion((1, 0, 0), math.pi / 2), Quaternion((1, 0, 0), -math.pi / 2), Quaternion((0, 0, 1), math.pi / 2), Quaternion((1, 0, 0), math.pi)):
        f = lambda v: apply((Quaternion(Vector(v).normalized(), Vector(v).length) if Vector(v).length > 1e-9 else Quaternion()) @ q0)
        pts = [np.zeros(3)] + [np.eye(3)[i] * 0.6 for i in range(3)]; vals = [f(p) for p in pts]
        for it in range(220):
            o = np.argsort(vals); pts = [pts[i] for i in o]; vals = [vals[i] for i in o]
            c = np.mean(pts[:-1], 0); xr = c + (c - pts[-1]); fr = f(xr)
            if fr < vals[0]:
                xe = c + 2 * (c - pts[-1]); fe = f(xe); pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
            elif fr < vals[-2]:
                pts[-1], vals[-1] = xr, fr
            else:
                xc = c + 0.5 * (pts[-1] - c); fc_ = f(xc)
                if fc_ < vals[-1]:
                    pts[-1], vals[-1] = xc, fc_
                else:
                    pts = [pts[0] + 0.5 * (p - pts[0]) for p in pts]; vals = [f(p) for p in pts]
            if max(vals) - min(vals) < 1e-7:
                break
        i = int(np.argmin(vals)); v = Vector(pts[i]); q = (Quaternion(v.normalized(), v.length) if v.length > 1e-9 else Quaternion()) @ q0
        if best is None or vals[i] < best[0]:
            best = (vals[i], q)
    apply(best[1])
    frac, vmax = onscreen()
    return {"wrist": list(wrist), "dir": list(d), "pole": list(pole), "residual_deg": math.degrees(tgt.angle(SOCK().to_3x3().col[1].normalized())),
            "turn_gap_deg": R["IK turn gap (deg)"], "reach_gap_mm": R["IK reach gap (mm)"], "katana_on_screen": frac, "katana_top_v": vmax,
            "ik_loc": list(IK.location), "ik_q": list(IK.rotation_quaternion), "pole_loc": list(POLE.location)}


CANDS = []
REST_REL = (R.data.bones["Forearm.R"].matrix_local.inverted() @ R.data.bones["MCH_WristAim.R"].matrix_local).to_3x3()
LCO = None


def joint_pose(wrist, pole, tw, fx_, dv):
    """anatomical key (as the left-arm keys): MCH_WristAim.R local = Ry(twist) Rx(flex) Rz(dev) on the forearm."""
    POLE.matrix = Mw @ Matrix.Translation(Vector(pole)); IK.matrix = Mw @ Matrix.Translation(Vector(wrist)); bpy.context.view_layer.update()
    FW = (R.matrix_world @ R.pose.bones["Forearm.R"].matrix).to_3x3().normalized()
    q = (FW @ REST_REL @ Matrix.Rotation(math.radians(tw), 3, "Y") @ Matrix.Rotation(math.radians(fx_), 3, "X") @ Matrix.Rotation(math.radians(dv), 3, "Z")).to_quaternion()
    IK.matrix = Mw @ (Matrix.Translation(Vector(wrist)) @ q.to_matrix().to_4x4()); bpy.context.view_layer.update()
    kc = [K.matrix_world @ v for v in KV]
    return {"wrist": list(wrist), "pole": list(pole), "joint": [tw, fx_, dv], "turn_gap_deg": R["IK turn gap (deg)"], "reach_gap_mm": R["IK reach gap (mm)"],
            "katana_on_screen": onscreen()[0], "katana_min_x": min(p.x for p in kc), "katana_min_z": min(p.z for p in kc),
            "ik_loc": list(IK.location), "ik_q": list(IK.rotation_quaternion), "pole_loc": list(POLE.location)}


for wrist in ((0.28, 0.08, 1.06), (0.32, 0.05, 1.10), (0.30, 0.18, 1.05)):
    for pole in ((0.62, -0.15, 0.95), (0.70, 0.10, 1.10)):
        for tw in (-75, -50, -25, 0, 25, 50, 75):
            for fx_ in (-45, -20, 0, 20):
                for dv in (-15, 0, 15, 30):
                    CANDS.append(joint_pose(wrist, pole, tw, fx_, dv))
ok = [c for c in CANDS if c["katana_on_screen"] == 0 and c["turn_gap_deg"] < 1.0 and c["reach_gap_mm"] < 0.1 and c["katana_min_x"] > 0.0]
M["candidates_total"] = len(CANDS); M["candidates_ok"] = len(ok)
QI = Quaternion([IDLE[('pose.bones["IK_Hand.R"].rotation_quaternion', i)] for i in range(4)])
QG = Quaternion([GUARD[('pose.bones["IK_Hand.R"].rotation_quaternion', i)] for i in range(4)])
LI = Vector([IDLE[('pose.bones["IK_Hand.R"].location', i)] for i in range(3)]); LG = Vector([GUARD[('pose.bones["IK_Hand.R"].location', i)] for i in range(3)])
PI_ = Vector([IDLE[('pose.bones["IK_ElbowPole.R"].location', i)] for i in range(3)]); PG = Vector([GUARD[('pose.bones["IK_ElbowPole.R"].location', i)] for i in range(3)])


def sweep_min_x(c, q0, l0, p0):
    """katana min x along the linear (key-space) blend start -> lowered, 9 samples: the blade must stay right of the left arm."""
    q1 = Quaternion(c["ik_q"]); q1 = q1 if q1.dot(q0) >= 0 else -q1
    worst = 9.0
    for k in range(9):
        t = k / 8.0
        q = Quaternion([q0[i] * (1 - t) + q1[i] * t for i in range(4)]).normalized()
        IK.location = l0.lerp(Vector(c["ik_loc"]), t); IK.rotation_quaternion = q; POLE.location = p0.lerp(Vector(c["pole_loc"]), t)
        bpy.context.view_layer.update()
        worst = min(worst, min((K.matrix_world @ v).x for v in KV))
    return worst


ok.sort(key=lambda c: QI.rotation_difference(Quaternion(c["ik_q"])).angle)
ok = ok[:14]
for c in ok:
    c["sweep_min_x_from_idle"] = sweep_min_x(c, QI, LI, PI_); c["sweep_min_x_from_guard"] = sweep_min_x(c, QG, LG, PG)
    print("SWEEP", c["joint"], c["wrist"], round(c["sweep_min_x_from_idle"], 3), round(c["sweep_min_x_from_guard"], 3), flush=True)
ok.sort(key=lambda c: -min(c["sweep_min_x_from_idle"], c["sweep_min_x_from_guard"]))
CANDS = ok or sorted(CANDS, key=lambda c: (c["katana_on_screen"], c["turn_gap_deg"]))
print("PICK", len(ok), json.dumps({k: v for k, v in CANDS[0].items() if k not in ("ik_loc", "ik_q", "pole_loc")}), flush=True)
LOW = CANDS[0]; M["candidates_top"] = CANDS[:10]; M["lowered"] = LOW


# ---------------------------------------------------------------- actions
def build(name, start):
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name); act.use_fake_user = True
    slot = act.slots.new(id_type="OBJECT", name="RArm_Rig"); cb = act.layers.new("L").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    low = dict(IDLE)
    for i in range(3):
        low[('pose.bones["IK_Hand.R"].location', i)] = LOW["ik_loc"][i]; low[('pose.bones["IK_ElbowPole.R"].location', i)] = LOW["pole_loc"][i]
    q = Quaternion(LOW["ik_q"]); qs = Quaternion([IDLE[('pose.bones["IK_Hand.R"].rotation_quaternion', i)] for i in range(4)])
    if q.dot(qs) < 0:
        q = -q
    for i in range(4):
        low[('pose.bones["IK_Hand.R"].rotation_quaternion', i)] = q[i]
    keys = ([(0.0, start), (1.643, start)] if start is IDLE else [(0.0, start), (1.643, IDLE)]) + [(4.6, low), (10.7, low), (21.0, IDLE)]
    for (p, i) in IDLE:
        fc = cb.fcurves.new(p, index=i)
        for f, vals in keys:
            v = vals[(p, i)]
            if p.endswith("rotation_quaternion") and vals is GUARD:
                gq = Quaternion([GUARD[(p, j)] for j in range(4)]); v = (gq if gq.dot(q) >= 0 else -gq)[i]
            kp = fc.keyframe_points.insert(f, v); kp.interpolation = "BEZIER"; kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
        fc.update()
    act.frame_range = (0, 21); act.use_frame_range = True
    act["DG_sync"] = "Dagger_Throw_L v02: grab 1.643, lowered from 4.6, release 6.9, raise 10.7 -> 21 (= idle Combo3_Attack3 f0)"
    return act


ACTS = {"Katana_ThrowLower": build("Katana_ThrowLower", IDLE), "Katana_ThrowLower_FromGuard": build("Katana_ThrowLower_FromGuard", GUARD)}
end = chans(ACTS["Katana_ThrowLower"], 21.0); M["end_vs_idle_maxdiff"] = max(abs(end[k] - IDLE[k]) for k in IDLE)
end2 = chans(ACTS["Katana_ThrowLower_FromGuard"], 21.0); M["end_vs_idle_maxdiff_fromguard"] = max(abs(end2[k] - IDLE[k]) for k in IDLE)
st2 = chans(ACTS["Katana_ThrowLower_FromGuard"], 0.0); M["fromguard_start_vs_guard_f0_maxdiff"] = max(abs(abs(st2[k]) - abs(GUARD[k])) for k in GUARD)


# ---------------------------------------------------------------- checks
def bvh_of(objs):
    co, tr, off, lab = [], [], 0, []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        oe = o.evaluated_get(dg); me = oe.to_mesh(); me.calc_loop_triangles(); mw = o.matrix_world
        c = [mw @ v.co for v in me.vertices]; co += c; tr += [tuple(i + off for i in t.vertices) for t in me.loop_triangles]; lab += [o.name] * len(me.loop_triangles)
        off += len(c); oe.to_mesh_clear()
    return BVHTree.FromPolygons([tuple(p) for p in co], tr, all_triangles=True), np.array([list(p) for p in co]), lab


LM = [o for o in bpy.data.collections["LA_LeftArm"].objects if o.type == "MESH"]; RM = [o for o in bpy.data.collections["CA_CyberArm"].objects if o.type == "MESH"]
RLIM = {"flex": (-56.87, 23.6), "dev": (-18.6, 35.0), "twist": (-78.63, 79.33), "elbow_flex_max": 115.6}


def leul(c, p):
    m = (R.pose.bones[p].matrix.inverted() @ R.pose.bones[c].matrix).to_3x3(); rest = (R.data.bones[p].matrix_local.inverted() @ R.data.bones[c].matrix_local).to_3x3()
    return (rest.inverted() @ m).to_euler("XYZ")


L.animation_data.action = bpy.data.actions["Dagger_Throw_L"]
CHK = {}
for name, act in ACTS.items():
    R.animation_data.action = act; R.animation_data.action_slot = act.slots[0]
    rows = []; tot = 0; kat = 0; near = 0; mind = 9.0; camR = 9.0; camL = 9.0; jr = []; vis = []
    for i in range(0, 21 * 4 + 1):
        f = i / 4.0; fset(scn, f)
        lb, lco, ll = bvh_of(LM + [D]); rb, rco, rl = bvh_of(RM + [K]); kb, _, _ = bvh_of([K]); rmb, _, _ = bvh_of(RM)
        n = len(lb.overlap(rb)); k = len(kb.overlap(rmb)); tot += n; kat += k
        lo_, hi_ = rco.min(0) - 0.03, rco.max(0) + 0.03; sel = lco[np.all((lco > lo_) & (lco < hi_), axis=1)]
        d = min([rb.find_nearest(Vector(p.tolist()))[3] for p in sel[::2]] or [9.0]); mind = min(mind, d); near += d < 0.01
        cp = cam.matrix_world.translation; camR = min(camR, rb.find_nearest(cp)[3]); camL = min(camL, lb.find_nearest(cp)[3])
        he = leul("Hand.R", "ForearmTwist_Wrist.R"); tw = leul("ForearmTwist_Wrist.R", "Forearm.R")
        ua = R.pose.bones["UpperArm.R"].matrix.to_3x3().col[1]; fa = R.pose.bones["Forearm.R"].matrix.to_3x3().col[1]
        jr.append({"f": f, "flex": math.degrees(he.x), "dev": math.degrees(he.z), "twist": math.degrees(tw.y), "elbow_flex": math.degrees(ua.angle(fa)),
                   "turn_gap": R["IK turn gap (deg)"], "reach_gap": R["IK reach gap (mm)"]})
        vis.append({"f": f, "katana_on_screen": round(onscreen()[0], 3)})
        rows.append({"f": f, "left_x_right": n, "katana_x_rightarm": k, "min_dist_mm": round(d * 1000, 1)})
    J = {k: [round(min(r[k] for r in jr), 2), round(max(r[k] for r in jr), 2)] for k in ("flex", "dev", "twist", "elbow_flex", "turn_gap", "reach_gap")}
    CHK[name] = {"left_x_right_total": tot, "katana_x_rightarm_total": kat, "samples": len(rows), "samples_closer_than_10mm": near,
                 "min_dist_mm": round(mind * 1000, 1), "camera_to_right_mm": round(camR * 1000, 1), "camera_to_left_mm": round(camL * 1000, 1),
                 "joints": J, "joints_inside_approved": J["flex"][0] >= RLIM["flex"][0] - 0.05 and J["flex"][1] <= RLIM["flex"][1] + 0.05 and J["dev"][0] >= RLIM["dev"][0] - 0.05
                 and J["dev"][1] <= RLIM["dev"][1] + 0.05 and J["twist"][0] >= RLIM["twist"][0] and J["twist"][1] <= RLIM["twist"][1] and J["elbow_flex"][1] <= RLIM["elbow_flex_max"],
                 "katana_on_screen_by_frame": [v for v in vis if v["f"] == int(v["f"])], "rows": rows, "joint_rows": jr}
    print("CHK", name, json.dumps({k: v for k, v in CHK[name].items() if k not in ("rows", "joint_rows", "katana_on_screen_by_frame")}), flush=True)
    print("VIS", name, [(v["f"], v["katana_on_screen"]) for v in vis if v["f"] == int(v["f"])], flush=True)
M["check"] = CHK; M["approved_right_envelope"] = RLIM
R.animation_data.action = A3; R.animation_data.action_slot = A3.slots[0]
scn.frame_set(0)
json.dump(M, open(OUTJ, "w"), indent=1, default=float)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("DG_RL_DONE", json.dumps({k: M[k] for k in ("end_vs_idle_maxdiff", "end_vs_idle_maxdiff_fromguard", "fromguard_start_vs_guard_f0_maxdiff")}))
