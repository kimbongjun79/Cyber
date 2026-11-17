"""Build the left-hand dagger throw (overlay clip on LArm_Rig only) from a key table, evaluate it, save a NEW file.
  blender -b --factory-startup --disable-autoexec work/LArm_v08b_mirror.blend --python dg_anim.py -- KEYS.json OUT.blend OUT_METRICS.json [noclear]

Scene additions (nothing on the right arm, the katana or the FX layers is changed):
  * Dagger_v01 (appended from ArtSource/Weapons/Dagger/Dagger_v01.blend), collection DG_Dagger.
  * bone Dagger_Grip.L (child of Dagger_Socket.L, no deform): rest = the dagger placement in the fist.  Placement = the katana grip of the
    right hand mirrored: the dagger grip point on the katana contact centroid, dagger +Y on the katana blade direction, dagger finger-groove
    side towards the fingers (dagger +/-Z on the katana edge axis).
  * empty DG_Sheath.L (child of FX_Body): where the dagger waits before the grab (= dagger pose at the grab frame; no sheath mesh, like the
    katana scabbard).
  * dagger states: Child Of 'DG_in_sheath' (DG_Sheath.L), Child Of 'DG_in_hand' (LArm_Rig / Dagger_Grip.L); after the release both are 0 and
    the object's own keys fly it (35 m/s towards the aim point 20 m ahead of the camera, game value Player_Spec 4; no spin).
  * action Dagger_Throw_L on LArm_Rig: IK_Hand.L (loc + quaternion), IK_ElbowPole.L (loc), grip dial; custom props DG_release_frame etc.
Hand orientation per key: the dagger direction 'dir' (+ roll hint 'zhint' for the dagger +Z) is solved to an IK_Hand.L rotation by fixed-point
iteration through the rig (wrist limits included); the residual is reported."""
import sys, os, json, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.kdtree import KDTree
from dg_common import ACTION, GRIP_DIAL, fset, look_at

args = sys.argv[sys.argv.index("--") + 1:]
KEYS = json.load(open(os.path.abspath(args[0]), encoding="utf-8"))
OUT, OUTJ = os.path.abspath(args[1]), os.path.abspath(args[2])
scn = bpy.context.scene
scn.render.fps = 30
L = bpy.data.objects["LArm_Rig"]; R = bpy.data.objects["RArm_Rig"]
DAGGER_BLEND = "C:/dev/Cyber/ArtSource/Weapons/Dagger/Dagger_v01.blend"
M = {"keys_file": os.path.basename(args[0])}

# ---------------------------------------------------------------- static state: right arm idle, FX at rest for the design
for ob in ("FX_CamShake", "FX_Body", "FX_Cyber"):
    o = bpy.data.objects[ob]
    if o.animation_data:
        o.animation_data.action = None
    if ob != "FX_Cyber":
        o.matrix_basis = Matrix.Identity(4)
L.animation_data.action = None
L.constraints["GRIP CLOSE  0=open  1=sword grasp"].eval_time = 1.0
for pb in L.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
scn.frame_set(0); bpy.context.view_layer.update()

# ---------------------------------------------------------------- dagger
with bpy.data.libraries.load(DAGGER_BLEND, link=False) as (src, dst):
    dst.objects = ["Dagger_v01"]
D = dst.objects[0]
col = bpy.data.collections.get("DG_Dagger") or bpy.data.collections.new("DG_Dagger")
if col.name not in scn.collection.children:
    scn.collection.children.link(col)
col.objects.link(D)
DP = np.array([v.co[:] for v in D.data.vertices])
# groove side: the handle face (+Z or -Z) whose extreme profile varies more along the handle
hs = DP[(DP[:, 1] > -0.045) & (DP[:, 1] < 0.045)]
bins = np.linspace(-0.045, 0.045, 31); zmax = []; zmin = []
for i in range(30):
    s = hs[(hs[:, 1] >= bins[i]) & (hs[:, 1] < bins[i + 1])]
    if len(s):
        zmax.append(s[:, 2].max()); zmin.append(s[:, 2].min())
GROOVE_SIGN = -1.0 if np.std(zmin) > np.std(zmax) else 1.0
M["dagger_groove_side"] = "-Z" if GROOVE_SIGN < 0 else "+Z"; M["groove_profile_std_mm"] = [float(np.std(zmin) * 1000), float(np.std(zmax) * 1000)]

# ---------------------------------------------------------------- grip placement (mirror of the katana grip measured on the right hand)
G = json.load(open("C:/dev/Cyber/ArtSource/Anim/Dagger/evidence/katana_grip_probe.json"))
S = Vector((-1, 1, 1))
c_L = Vector(G["contact_centroid_socket"]) * S
b_L = (Vector(G["blade_dir_socket"]) * S).normalized()
e_L = (Vector(G["edge_dir_socket"]) * S).normalized()
# finger side in the L socket frame: centroid of the four finger chains (grip closed, rest arm) relative to the grip point
dg = bpy.context.evaluated_depsgraph_get()
sockM = L.matrix_world @ L.pose.bones["Dagger_Socket.L"].matrix
fing = [L.matrix_world @ L.pose.bones[n].tail for n in ("Index_2_PIP.L", "Middle_2_PIP.L", "Ring_2_PIP.L", "Pinky_2_PIP.L")]
fc = sockM.inverted() @ (sum(fing, Vector()) / 4)
side = fc - c_L; side -= b_L * side.dot(b_L)
zax = e_L if side.dot(e_L) > 0 else -e_L                    # +Z direction (socket frame) pointing at the fingers
if GROOVE_SIGN < 0:
    zax = -zax                                               # put the dagger's groove face (-Z) on the fingers
xax = b_L.cross(zax).normalized(); zax = xax.cross(b_L).normalized()
Gm = Matrix((xax, b_L, zax)).transposed().to_4x4(); Gm.translation = c_L
GOFF = Vector(KEYS.get("grip_offset_mm", (0, 0, 0))) / 1000.0  # fit search (tools/dg_grip_fit.py): offset in the dagger axes
Gm = Gm @ Matrix.Translation(GOFF)
M["grip_offset_mm"] = list(GOFF * 1000)
M["grip_in_socket"] = [list(r) for r in Gm]
bpy.ops.object.select_all(action="DESELECT"); bpy.context.view_layer.objects.active = L; L.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
eb = L.data.edit_bones.get("Dagger_Grip.L") or L.data.edit_bones.new("Dagger_Grip.L")
sk = L.data.edit_bones["Dagger_Socket.L"]
eb.parent = sk; eb.use_deform = False; eb.use_connect = False
eb.head = (0, 0, 0); eb.tail = (0, 0.05, 0)
eb.matrix = sk.matrix @ Gm; eb.length = 0.05
bpy.ops.object.mode_set(mode="OBJECT")
for c in list(D.constraints):
    D.constraints.remove(c)
D.parent = None; D.matrix_world = Matrix.Identity(4)
sheath = bpy.data.objects.get("DG_Sheath.L") or bpy.data.objects.new("DG_Sheath.L", None)
if sheath.name not in col.objects:
    col.objects.link(sheath)
sheath.empty_display_type = "ARROWS"; sheath.empty_display_size = 0.05
sheath.parent = bpy.data.objects["FX_Body"]; sheath.matrix_parent_inverse = bpy.data.objects["FX_Body"].matrix_world.inverted()
c1 = D.constraints.new("CHILD_OF"); c1.name = "DG_in_sheath"; c1.target = sheath; c1.set_inverse_pending = False
c2 = D.constraints.new("CHILD_OF"); c2.name = "DG_in_hand"; c2.target = L; c2.subtarget = "Dagger_Grip.L"; c2.set_inverse_pending = False
for c in (c1, c2):
    c.inverse_matrix = Matrix.Identity(4)

# ---------------------------------------------------------------- action
old = bpy.data.actions.get(ACTION)
if old:
    bpy.data.actions.remove(old)
act = bpy.data.actions.new(ACTION); act.use_fake_user = True
L.animation_data.action = act
slot = act.slots.new(id_type="OBJECT", name="LArm_Rig"); L.animation_data.action_slot = slot
IK = L.pose.bones["IK_Hand.L"]; POLE = L.pose.bones["IK_ElbowPole.L"]
GRIPB = L.pose.bones["Dagger_Grip.L"]


def grip_world():
    return L.matrix_world @ GRIPB.matrix


def dagger_target(d, zh):
    y = Vector(d).normalized(); z = Vector(zh); z = (z - y * z.dot(y)).normalized(); x = y.cross(z)
    return Matrix((x, y, z)).transposed()


def solve_key(k):
    """(no action assigned) set IK_Hand.L location (wrist) and rotation so the dagger matches k['dir'] / k['zhint'].
    Fixed-point iteration on the IK rotation, then Nelder-Mead on a rotation vector if the residual stays > 0.5 deg (wrist limits)."""
    Mw = L.matrix_world.inverted()
    POLE.matrix = Mw @ Matrix.Translation(Vector(k["pole"]))
    bpy.context.view_layer.update()
    if "joint" in k:                                          # anatomical key: MCH_WristAim.L local = Ry(twist) Rx(flex) Rz(dev) on the forearm
        IK.matrix = Mw @ Matrix.Translation(Vector(k["wrist"])); bpy.context.view_layer.update()
        FW = (L.matrix_world @ L.pose.bones["Forearm.L"].matrix).to_3x3().normalized()
        rest_rel = (L.data.bones["Forearm.L"].matrix_local.inverted() @ L.data.bones["MCH_WristAim.L"].matrix_local).to_3x3()
        tw, fx, dv = [math.radians(x) for x in k["joint"]]
        q = (FW @ rest_rel @ Matrix.Rotation(tw, 3, "Y") @ Matrix.Rotation(fx, 3, "X") @ Matrix.Rotation(dv, 3, "Z")).to_quaternion()
        IK.matrix = Mw @ (Matrix.Translation(Vector(k["wrist"])) @ q.to_matrix().to_4x4()); bpy.context.view_layer.update()
        cur = grip_world().to_3x3().normalized()
        return (float("nan"), float("nan"), IK.location.copy(), IK.rotation_quaternion.copy(), POLE.location.copy(), list(cur.col[1]))
    tgt = dagger_target(k["dir"], k["zhint"])
    wt = k.get("roll_weight", 0.35)

    def apply(q):
        IK.matrix = Mw @ (Matrix.Translation(Vector(k["wrist"])) @ q.to_matrix().to_4x4())
        bpy.context.view_layer.update()
        cur = grip_world().to_3x3().normalized()
        ed = Vector(k["dir"]).normalized().angle(cur.col[1])
        et = (tgt @ cur.inverted()).to_quaternion().angle
        return ed + wt * et, cur

    q = Quaternion(k.get("_q", (1, 0, 0, 0)))
    for it in range(20):
        _, cur = apply(q)
        err = (tgt @ cur.inverted()).to_quaternion()
        if err.angle < 1e-4:
            break
        q = (err @ q).normalized()
    best, _ = apply(q)
    if best > math.radians(0.5):
        base = q.copy()
        f = lambda v: apply((Quaternion(Vector(v).normalized(), Vector(v).length) if Vector(v).length > 1e-9 else Quaternion()) @ base)[0]
        pts = [np.zeros(3)] + [np.eye(3)[i] * 0.4 for i in range(3)]
        vals = [f(p) for p in pts]
        for it in range(260):                                  # Nelder-Mead
            o = np.argsort(vals); pts = [pts[i] for i in o]; vals = [vals[i] for i in o]
            c = np.mean(pts[:-1], 0); xr = c + (c - pts[-1]); fr = f(xr)
            if fr < vals[0]:
                xe = c + 2 * (c - pts[-1]); fe = f(xe)
                pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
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
        i = int(np.argmin(vals)); v = Vector(pts[i])
        q = (Quaternion(v.normalized(), v.length) if v.length > 1e-9 else Quaternion()) @ base
    _, cur = apply(q)
    k["_q"] = list(q)
    return (math.degrees((tgt @ cur.inverted()).to_quaternion().angle), math.degrees(Vector(k["dir"]).normalized().angle(cur.col[1])),
            IK.location.copy(), IK.rotation_quaternion.copy(), POLE.location.copy(), list(cur.col[1]))


def grip_at(f):
    gk = KEYS["grip"]
    for (f0, v0), (f1, v1) in zip(gk, gk[1:]):
        if f0 <= f <= f1:
            return v0 + (v1 - v0) * (f - f0) / max(1e-9, f1 - f0)
    return gk[-1][1]


KS = KEYS["keys"]
L.animation_data.action = None
for pb in L.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
res = []; SOL = []
for k in KS:
    L.constraints["GRIP CLOSE  0=open  1=sword grasp"].eval_time = grip_at(k["f"])
    tot, dirr, loc, rq, pl, got = solve_key(k)
    res.append({"f": k["f"], "name": k.get("name"), "residual_total_deg": tot, "residual_dir_deg": dirr, "achieved_dir": got})
    SOL.append((k["f"], loc, rq, pl))
M["key_residuals"] = res
for i in range(1, len(SOL)):                                  # quaternion sign continuity
    if SOL[i][2].dot(SOL[i - 1][2]) < 0:
        SOL[i] = (SOL[i][0], SOL[i][1], -SOL[i][2], SOL[i][3])
L.animation_data.action = act; L.animation_data.action_slot = slot
cb = act.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)


def fcurve(path, idx, group):
    fc = cb.fcurves.find(path, index=idx) or cb.fcurves.new(path, index=idx)
    if fc.group is None:
        g = cb.groups.get(group) or cb.groups.new(group); fc.group = g
    return fc


for f, loc, rq, pl in SOL:
    for i in range(3):
        fcurve('pose.bones["IK_Hand.L"].location', i, "IK_Hand.L").keyframe_points.insert(f, loc[i])
        fcurve('pose.bones["IK_ElbowPole.L"].location', i, "IK_ElbowPole.L").keyframe_points.insert(f, pl[i])
    for i in range(4):
        fcurve('pose.bones["IK_Hand.L"].rotation_quaternion', i, "IK_Hand.L").keyframe_points.insert(f, rq[i])
for gf, gv in KEYS["grip"]:
    fcurve(GRIP_DIAL, 0, "Grip").keyframe_points.insert(gf, gv)
for fc in cb.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = KEYS.get("interp", "BEZIER")
        kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    fc.update()
F_REL = KEYS["release_frame"]; F_GRAB = KEYS["grab_frame"]; F_END = KEYS["end_frame"]
act.frame_range = (0, F_END); act.use_frame_range = True
scn.frame_start, scn.frame_end = 0, int(math.ceil(F_END))
act["DG_grab_frame"] = F_GRAB; act["DG_release_frame"] = F_REL; act["DG_release_time_s"] = F_REL / 30.0; act["DG_length_s"] = F_END / 30.0

# ---------------------------------------------------------------- dagger states
fset(scn, F_GRAB); bpy.context.view_layer.update()
sheath.matrix_world = grip_world()
cam = bpy.data.objects["CAM_FP_Anim"]
D.animation_data_create(); da = bpy.data.actions.new("Dagger_Throw_Dagger"); da.use_fake_user = True
D.animation_data.action = da; ds = da.slots.new(id_type="OBJECT", name="Dagger_v01"); D.animation_data.action_slot = ds


def key_inf(c, f, v):
    c.influence = v; D.keyframe_insert('constraints["%s"].influence' % c.name, frame=f)


for c, seq in ((c1, [(0, 1.0), (F_GRAB, 0.0)]), (c2, [(0, 0.0), (F_GRAB, 1.0), (F_REL, 0.0)])):
    for f, v in seq:
        key_inf(c, f, v)
D.matrix_basis = Matrix.Identity(4)
D.keyframe_insert("location", frame=0); D.keyframe_insert("rotation_quaternion", frame=0) if D.rotation_mode == "QUATERNION" else None
D.rotation_mode = "QUATERNION"; D.keyframe_insert("rotation_quaternion", frame=0)
fset(scn, F_REL); bpy.context.view_layer.update()
p0 = grip_world().translation.copy(); held_rot = grip_world().to_3x3().normalized()
aim = cam.matrix_world @ Vector((0, 0, -20.0))
v = (aim - p0).normalized() * KEYS.get("speed_mps", 35.0)
SPIN = KEYS.get("spin_rev_s", 2.5)                            # forward tumble: starts from the held orientation (no pop at release)
spin_axis = held_rot.col[1].cross(v).normalized()
M["release"] = {"frame": F_REL, "time_s": F_REL / 30.0, "grip_point_world": list(p0), "aim_point": list(aim),
                "velocity_dir": list(v.normalized()), "speed_mps": v.length, "held_dir": list(held_rot.col[1]),
                "held_vs_flight_dir_deg": math.degrees(held_rot.col[1].angle(v)), "spin_rev_s": SPIN, "spin_axis_world": list(spin_axis),
                "flight_start_rot_equals_held": True}
# object keys during flight (world = basis when both influences are 0); one key per 0.25 frame up to the clip end, linear
t_end = F_END
f = F_REL
while f <= t_end + 1e-6:
    t = (f - F_REL) / 30.0
    D.location = p0 + v * t
    D.rotation_quaternion = (Matrix.Rotation(2 * math.pi * SPIN * t, 3, spin_axis) @ held_rot).to_quaternion()
    D.keyframe_insert("location", frame=f); D.keyframe_insert("rotation_quaternion", frame=f)
    f += 0.25
qs = [fc for fc in da.layers[0].strips[0].channelbag(ds).fcurves if fc.data_path == "rotation_quaternion"]
n = len(qs[0].keyframe_points)                                # quaternion sign continuity of the flight keys
for i in range(1, n):
    if sum(qs[j].keyframe_points[i].co[1] * qs[j].keyframe_points[i - 1].co[1] for j in range(4)) < 0:
        for j in range(4):
            qs[j].keyframe_points[i].co[1] *= -1
# hold identity basis before release (constant) so the Child Of states are exact
for fc in da.layers[0].strips[0].channelbag(ds).fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = "CONSTANT" if fc.data_path.startswith("constraints") or kp.co[0] < F_REL - 1e-6 else "LINEAR"
    fc.update()
# just before the release the basis must still be identity: add an identity key a hair before it
D.location = (0, 0, 0); D.rotation_quaternion = (1, 0, 0, 0)
D.keyframe_insert("location", frame=0); D.keyframe_insert("rotation_quaternion", frame=0)
for fc in da.layers[0].strips[0].channelbag(ds).fcurves:
    for kp in fc.keyframe_points:
        if kp.co[0] < F_REL - 1e-6:
            kp.interpolation = "CONSTANT"
    fc.update()

# ---------------------------------------------------------------- per 0.25 frame motion table
rows = []
cam_inv = cam.matrix_world.inverted()


def screen(p):
    pc = cam_inv @ p
    if pc.z >= -1e-6:
        return None
    fy = math.tan(cam.data.angle_y / 2); fx = math.tan(cam.data.angle_x / 2)
    return (0.5 + 0.5 * (pc.x / -pc.z) / fx, 0.5 + 0.5 * (pc.y / -pc.z) / fy)


def local_euler(child, parent):
    m = (L.pose.bones[parent].matrix.inverted() @ L.pose.bones[child].matrix).to_3x3()
    rest = (L.data.bones[parent].matrix_local.inverted() @ L.data.bones[child].matrix_local).to_3x3()
    return (rest.inverted() @ m).to_euler("XYZ")


f = 0.0
while f <= F_END + 1e-6:
    fset(scn, f); bpy.context.view_layer.update()
    W = L.matrix_world
    wr = W @ L.pose.bones["Hand.L"].head; el = W @ L.pose.bones["Forearm.L"].head; sh = W @ L.pose.bones["UpperArm.L"].head
    gw = D.matrix_world; tip = gw @ Vector((0, 0.227, 0)); gp = gw.translation
    he = local_euler("Hand.L", "ForearmTwist_Wrist.L")
    tw = local_euler("ForearmTwist_Wrist.L", "Forearm.L")
    ua, fa = (el - sh), (wr - el)
    rows.append({"f": round(f, 2), "wrist": [round(x, 4) for x in wr], "elbow": [round(x, 4) for x in el], "grip": [round(x, 4) for x in gp],
                 "tip": [round(x, 4) for x in tip], "dir": [round(x, 4) for x in gw.to_3x3().col[1].normalized()],
                 "elbow_angle_deg": round(math.degrees(math.pi - ua.angle(fa)), 2),
                 "wrist_flex_deg": round(math.degrees(he.x), 2), "wrist_dev_deg": round(math.degrees(he.z), 2),
                 "twist_deg": round(math.degrees(tw.y), 2),
                 "ik_reach_gap_mm": round(L["IK reach gap (mm)"], 3), "ik_turn_gap_deg": round(L["IK turn gap (deg)"], 3),
                 "grip_dial": round(L.constraints["GRIP CLOSE  0=open  1=sword grasp"].eval_time, 3),
                 "in_hand": round(D.constraints["DG_in_hand"].influence, 2), "in_sheath": round(D.constraints["DG_in_sheath"].influence, 2),
                 "scr_wrist": screen(wr), "scr_grip": screen(gp), "scr_tip": screen(tip)})
    f += 0.25
M["rows"] = rows
# speeds
for i in range(1, len(rows)):
    rows[i]["wrist_speed_mps"] = round((Vector(rows[i]["wrist"]) - Vector(rows[i - 1]["wrist"])).length / (0.25 / 30), 2)
    rows[i]["grip_speed_mps"] = round((Vector(rows[i]["grip"]) - Vector(rows[i - 1]["grip"])).length / (0.25 / 30), 2)
L["DG_note"] = "Dagger_Throw_L: left arm overlay clip, see ArtSource/Anim/Dagger/DAGGER_REPORT.md"
scn.frame_set(0)
json.dump(M, open(OUTJ, "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("DG_ANIM_DONE", json.dumps({"res": res, "release": M["release"], "groove": M["dagger_groove_side"]}))
