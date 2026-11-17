"""QA independent measurement (read-only; never saves).
blender -b --factory-startup --disable-autoexec Combo3_anim_v01.blend --python q_measure.py -- OUT.json STEP
Uses only bpy/mathutils (no production libraries).
Per sample: dial, ARM_STRETCH, hand->katana relative matrix, IK request vs achieved hand (turn/reach gap), forearm twist,
wrist flex/dev (Hand.R vs ForearmTwist_Wrist.R, rest-corrected), elbow flexion, arm length ratio, tip/guard world + FP screen %,
blade edge direction vs blade velocity, frustum visibility of arm/katana, triangle overlaps arm-katana and arm self (non-adjacent).
"""
import bpy, sys, json, math
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view

args = sys.argv[sys.argv.index('--') + 1:]
OUT, STEP = args[0], float(args[1])
scn = bpy.context.scene
rig = bpy.data.objects['RArm_Rig']
arm = bpy.data.objects['RArm_Mesh']
kat = bpy.data.objects['Katana_Cyber_v01']
cam = bpy.data.objects['CAM_FP_Fixed_VFOV60']
P = rig.pose.bones
DIAL = rig.constraints['SLASH GRIP 0=approved 1=slash']

# ---------- katana geometry analysis (local space, rigid) ----------
kv = [v.co.copy() for v in kat.data.vertices]
n = len(kv)
c = sum(kv, Vector()) / n
# principal axis via power iteration on covariance
C = Matrix(((0, 0, 0), (0, 0, 0), (0, 0, 0)))
for v in kv:
    d = v - c
    for i in range(3):
        for j in range(3):
            C[i][j] += d[i] * d[j]
ax = Vector((0.3, 0.5, 0.8))
for _ in range(100):
    ax = (C @ ax).normalized()
proj = [(v - c).dot(ax) for v in kv]
lo, hi = min(proj), max(proj)
# cross-section radius histogram along axis -> guard = widest slice
NB = 200
rad = [0.0] * NB
for v, p in zip(kv, proj):
    b = min(NB - 1, int((p - lo) / (hi - lo) * NB))
    r = ((v - c) - ax * p).length
    rad[b] = max(rad[b], r)
gb = max(range(NB), key=lambda b: rad[b])
gpos = lo + (gb + 0.5) / NB * (hi - lo)
if hi - gpos < gpos - lo:   # tip is the farther end from the guard
    ax = -ax
    proj = [-p for p in proj]
    lo, hi = -hi, -lo
    gpos = -gpos
tip_i = max(range(n), key=lambda i: proj[i])
pommel_i = min(range(n), key=lambda i: proj[i])
TIP_L = kv[tip_i].copy()
GUARD_L = c + ax * gpos
BL = hi - gpos   # blade length from guard
# blade slices: centroid and widest direction
def slice_info(t):
    p0 = gpos + t * BL
    pts = [v for v, p in zip(kv, proj) if abs(p - p0) < BL * 0.01]
    cen = sum(pts, Vector()) / len(pts)
    return p0, cen, pts
# chord from guard to tip; the mid-blade centroid lies off the chord toward the CONVEX side of the curve.
# A katana's edge (ha) is on the convex side (sori bends the tip toward the spine), so edge = +offset.
chord = (TIP_L - GUARD_L).normalized()
_, cen50, pts50 = slice_info(0.5)
off = (cen50 - GUARD_L) - chord * (cen50 - GUARD_L).dot(chord)
convex_dir = off.normalized()
# thickness heuristic: in the 50% slice, width direction = farthest point pair; edge = thinner end
def perp(v):
    return v - chord * v.dot(chord)
far = max(pts50, key=lambda q: perp(q - cen50).length)
wdir = perp(far - cen50).normalized()
side_pos = [q for q in pts50 if perp(q - cen50).dot(wdir) > 0.6 * perp(far - cen50).length]
far2 = min(pts50, key=lambda q: perp(q - cen50).dot(wdir))
side_neg = [q for q in pts50 if perp(q - cen50).dot(wdir) < 0.6 * perp(far2 - cen50).dot(wdir)]
tdir = chord.cross(wdir).normalized()
def thick(ps):
    if not ps:
        return 0.0
    ts = [perp(q - cen50).dot(tdir) for q in ps]
    return max(ts) - min(ts)
th_pos, th_neg = thick(side_pos), thick(side_neg)
edge_thick = wdir if th_pos < th_neg else -wdir
EDGE_L = (convex_dir - chord * convex_dir.dot(chord)).normalized()
GEOM = dict(n_verts=n, axis_local=list(ax), tip_local=list(TIP_L), guard_local=list(GUARD_L), blade_len_m=BL, total_len_m=hi - lo,
            chord_local=list(chord), curvature_offset_mm=off.length * 1000, edge_from_curvature_local=list(EDGE_L),
            edge_from_thickness_local=list(edge_thick), edge_methods_agree_deg=math.degrees(EDGE_L.angle(edge_thick)),
            width_mm=perp(far - cen50).length * 1000 - perp(far2 - cen50).dot(wdir) * 1000, thick_pos_mm=th_pos * 1000, thick_neg_mm=th_neg * 1000)
blade_pts_L = [GUARD_L + chord * (BL * t) for t in (0.5, 0.9)]
blade_vert_idx = [i for i in range(n) if proj[i] > gpos + 0.02]

# rest data
ub, fb = rig.data.bones['UpperArm.R'], rig.data.bones['Forearm.R']
REST_LEN = ub.length + fb.length
lim = [cn for cn in P['Hand.R'].constraints if cn.type == 'LIMIT_ROTATION'][0]
LIMITS = dict(flex=[math.degrees(lim.min_x), math.degrees(lim.max_x)], dev=[math.degrees(lim.min_z), math.degrees(lim.max_z)], twist=[-80.0, 80.0],
              use=[lim.use_limit_x, lim.use_limit_y, lim.use_limit_z], owner_space=lim.owner_space)


def local_rot(child, parent):
    """child pose matrix relative to parent pose matrix, corrected by rest offset -> pure pose rotation."""
    rest = parent.bone.matrix_local.inverted() @ child.bone.matrix_local
    m = (parent.matrix @ rest).inverted() @ child.matrix
    return m.to_quaternion()


def twist_about_y(q):
    # swing-twist decomposition, twist about local Y
    t = Quaternion((q.w, 0.0, q.y, 0.0))
    if t.magnitude < 1e-9:
        return 0.0
    t.normalize()
    a = 2.0 * math.degrees(math.atan2(t.y, t.w))
    return (a + 180.0) % 360.0 - 180.0


def scr(p):
    v = world_to_camera_view(scn, cam, p)
    return [v.x * 100.0, (1.0 - v.y) * 100.0, v.z]


def visible_frac(pts):
    k = 0
    for p in pts:
        v = world_to_camera_view(scn, cam, p)
        if v.z > cam.data.clip_start and 0 <= v.x <= 1 and 0 <= v.y <= 1:
            k += 1
    return k / max(1, len(pts))


def set_f(f):
    fi = math.floor(f)
    scn.frame_set(int(fi), subframe=f - fi)


def kat_world_pts(f):
    set_f(f)
    M = kat.matrix_world.copy()
    return [M @ p for p in blade_pts_L]


def tri_mesh(ob, dg):
    oe = ob.evaluated_get(dg)
    me = oe.to_mesh()
    M = oe.matrix_world
    V = [M @ v.co for v in me.vertices]
    me.calc_loop_triangles()
    T = [tuple(t.vertices) for t in me.loop_triangles]
    oe.to_mesh_clear()
    return V, T


def sample(f, heavy=True):
    set_f(f)
    dg = bpy.context.evaluated_depsgraph_get()
    Mw = rig.matrix_world
    H = Mw @ P['Hand.R'].matrix
    IK = Mw @ P['IK_Hand.R'].matrix
    K = kat.matrix_world.copy()
    rel = H.inverted() @ K
    rq = rel.to_quaternion()
    tw = twist_about_y(local_rot(P['ForearmTwist_Wrist.R'], P['Forearm.R']))
    wq = local_rot(P['Hand.R'], P['ForearmTwist_Wrist.R'])
    we = wq.to_euler('XYZ')
    sh = Mw @ P['UpperArm.R'].head
    el = Mw @ P['Forearm.R'].head
    wr = Mw @ P['Forearm.R'].tail
    elbow_flex = math.degrees((el - sh).angle(wr - el))
    tip = K @ TIP_L
    guard = K @ GUARD_L
    r = dict(f=round(f, 4), dial=float(DIAL.eval_time), stretch=float(rig['ARM_STRETCH']),
             rel_t_mm=[x * 1000 for x in rel.translation], rel_q=list(rq), rel_scale=list(rel.to_scale()),
             turn_gap_deg=math.degrees(IK.to_quaternion().rotation_difference(H.to_quaternion()).angle),
             reach_gap_mm=(IK.translation - H.translation).length * 1000,
             twist=tw, flex=math.degrees(we.x), dev=math.degrees(we.z), wrist_y=math.degrees(we.y), elbow_flex=elbow_flex,
             arm_len_ratio=((el - sh).length + (wr - el).length) / REST_LEN,
             upper_scale_y=float(P['UpperArm.R'].scale.y), fore_scale_y=float(P['Forearm.R'].scale.y),
             tip=list(tip), guard=list(guard), tip_scr=scr(tip), guard_scr=scr(guard), hand_q=list(H.to_quaternion()), hand_t=list(H.translation),
             elbow=list(el), wrist=list(wr), shoulder=list(sh))
    if heavy:
        AV, AT = tri_mesh(arm, dg)
        KV = [K @ v for v in kv]
        KT = []
        for poly in kat.data.polygons:
            vs = poly.vertices
            for i in range(1, len(vs) - 1):
                KT.append((vs[0], vs[i], vs[i + 1]))
        ta = BVHTree.FromPolygons(AV, AT, all_triangles=True)
        tk = BVHTree.FromPolygons(KV, KT, all_triangles=True)
        r['arm_vs_katana_pairs'] = len(ta.overlap(tk))
        selfp = 0
        for i, j in ta.overlap(ta):
            if i < j and not (set(AT[i]) & set(AT[j])):
                selfp += 1
        r['arm_self_pairs'] = selfp
        # min distance blade vertices (beyond guard) -> arm surface
        md = 1e9
        for i in blade_vert_idx[::7]:
            hit = ta.find_nearest(KV[i])
            if hit[0] is not None:
                md = min(md, hit[3])
        r['blade_to_arm_min_mm'] = md * 1000
        # all katana verts min distance to arm (signed by nearest normal; negative = inside)
        sd = 1e9
        for i in range(0, n, 5):
            hit = ta.find_nearest(KV[i])
            if hit[0] is not None:
                s = (KV[i] - hit[0]).dot(hit[1])
                d = hit[3] if s >= 0 else -hit[3]
                sd = min(sd, d)
        r['katana_to_arm_signed_min_mm'] = sd * 1000
        r['vis_arm'] = visible_frac(AV[::3])
        r['vis_katana'] = visible_frac(KV[::40])
    # edge vs motion
    h = 0.05
    a0 = kat_world_pts(f - h)
    a1 = kat_world_pts(f + h)
    set_f(f)
    K = kat.matrix_world.copy()
    R3 = K.to_3x3().normalized()
    edge_w = (R3 @ EDGE_L).normalized()
    chord_w = (R3 @ chord).normalized()
    flat_w = chord_w.cross(edge_w).normalized()
    em = []
    for k_ in range(len(blade_pts_L)):
        v = (a1[k_] - a0[k_]) / (2 * h)  # m / frame
        vp = v - chord_w * v.dot(chord_w)
        if vp.length < 1e-6:
            em.append(None)
            continue
        ang = math.degrees(edge_w.angle(vp))
        em.append(dict(speed_mm_per_f=vp.length * 1000, edge_vs_motion_deg=ang, flat_share=abs(vp.normalized().dot(flat_w))))
    r['edge_motion'] = em
    # screen-space edge vs screen motion at 90% point
    p9 = K @ blade_pts_L[1]
    s0, s1 = scr(a0[1]), scr(a1[1])
    se = scr(p9 + edge_w * 0.05)
    sp = scr(p9)
    r['scr_edge_vec'] = [se[0] - sp[0], se[1] - sp[1]]
    r['scr_motion_vec'] = [s1[0] - s0[0], s1[1] - s0[1]]
    return r


res = dict(geom=GEOM, limits=LIMITS, rest_len_m=REST_LEN, render=[scn.render.resolution_x, scn.render.resolution_y], cam_sensor_fit=cam.data.sensor_fit,
           cam_angle_v_deg=math.degrees(cam.data.angle_y), actions={})
specs = args[2:] or ['Combo3_Attack3', 'Combo3_Recover_After1', 'Combo3_Recover_After2']
for name in specs:
    a = bpy.data.actions[name]
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]
    F0, F1 = a.frame_range
    m = int(round((F1 - F0) / STEP))
    rows = []
    for i in range(m + 1):
        f = F0 + i * STEP
        rows.append(sample(f, heavy=True))
    res['actions'][name] = rows
    print('QM', name, len(rows))
    sys.stdout.flush()
json.dump(res, open(OUT, 'w', encoding='utf-8'), indent=0)
print('QMEASURE_DONE dirty=%s' % bpy.data.is_dirty)
