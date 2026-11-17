"""Verification of RArm_SwordRig_v01.blend, run on the saved file with Python auto-run disabled.

  blender -b --factory-startup --disable-autoexec RArm_SwordRig_v01.blend --python tools/ra_verify.py -- [quick]

Everything is driven through the saved controls (dial eval_time values, IK_Hand.R / IK_ElbowPole.R pose-bone
transforms), the evaluated depsgraph is measured, nothing is saved.  Writes evidence/RA_verify_log.txt and
evidence/RA_verify.json.
"""
import bpy, os, sys, json, math, hashlib
import numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
QUICK = 'quick' in ARGS
LOG = []
J = {}


def log(*a):
    s = ' '.join(str(x) for x in a)
    print(s)
    LOG.append(s)


rig = bpy.data.objects[A.RIG]
ob = bpy.data.objects[A.MESH]
sword = bpy.data.objects[A.SWORD]
pb = rig.pose.bones
# (SWORD POSE, SWING CHECK, FORWARD VARIANT)
PRESETS = {'normal': (0.0, 0.0, 0.0), 'forward': (1.0, 0.0, 0.0), 'forward_exact': (1.0, 0.0, 1.0),
           'ready': (0.0, 0.5, 0.0), 'finish': (0.0, 1.0, 0.0)}


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def update():
    bpy.context.view_layer.update()


def dials(close=1.0, pose=0.0, check=0.0, variant=0.0):
    rig.constraints[A.DIAL_CLOSE].eval_time = close
    rig.constraints[A.DIAL_POSE].eval_time = pose
    rig.constraints[A.DIAL_CHECK].eval_time = check
    rig.constraints[A.DIAL_VARIANT].eval_time = variant
    update()


def reset_controls():
    for b in (A.IK_HAND, A.IK_POLE):
        pb[b].location = (0, 0, 0)
        pb[b].rotation_quaternion = (1, 0, 0, 0)
        pb[b].rotation_euler = (0, 0, 0)


def wmat(bone):
    return rig.matrix_world @ pb[bone].matrix


def mesh_eval():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.array([v.co[:] for v in me.vertices])
    me.calc_loop_triangles()
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    ev.to_mesh_clear()
    M = np.array(ob.matrix_world)
    return co @ M[:3, :3].T + M[:3, 3], tris


SW_LOCAL = np.array([v.co[:] for v in sword.data.vertices])
sword.data.calc_loop_triangles()
SW_TRIS = [tuple(t.vertices) for t in sword.data.loop_triangles]


def sword_eval():
    M = np.array(sword.matrix_world)
    return SW_LOCAL @ M[:3, :3].T + M[:3, 3]


# vertex classes (rest weights): hand = Hand.R + fingers + wrist twist ring; arm = new arm verts
GNAME = {g.index: g.name for g in ob.vertex_groups}
DOM = []
for v in ob.data.vertices:
    g = max(v.groups, key=lambda e: e.weight) if v.groups else None
    DOM.append(GNAME[g.group] if g else None)
DOM = np.array(DOM, dtype=object)
ARM_GROUPS = {A.UPPER, A.FORE, A.TW_MID}
N_V = len(ob.data.vertices)
RINGS = json.loads(ob['ra_rings'])
HAND_V = np.arange(N_V) < ob['ra_hand_verts']                # v02 hand verts (incl. the wrist stump ring) come first
log('mesh %s: %d verts, %d faces, %d triangles, hand-side verts %d, arm verts %d' % (
    ob.name, N_V, len(ob.data.polygons), sum(len(p.vertices) - 2 for p in ob.data.polygons), HAND_V.sum(), (~HAND_V).sum()))


def tri_split(tris, mask):
    """triangles whose vertices are all in mask / all outside."""
    a = [t for t in tris if all(mask[i] for i in t)]
    b = [t for t in tris if not any(mask[i] for i in t)]
    return a, b


def self_hits(co, tris, ring_gap=None):
    """intersecting triangle pairs that share no vertex."""
    t = BVHTree.FromPolygons([Vector(c) for c in co], tris, all_triangles=True)
    out = []
    for i, j in t.overlap(t):
        if i < j and not (set(tris[i]) & set(tris[j])):
            out.append((i, j))
    return out


def cross_hits(co_a, tris_a, co_b, tris_b):
    a = BVHTree.FromPolygons([Vector(c) for c in co_a], tris_a, all_triangles=True)
    b = BVHTree.FromPolygons([Vector(c) for c in co_b], tris_b, all_triangles=True)
    return a.overlap(b)


def min_dist(points, co_b, tris_b):
    b = BVHTree.FromPolygons([Vector(c) for c in co_b], tris_b, all_triangles=True)
    return min(b.find_nearest(Vector(p))[3] for p in points)


def wrist_local(bone='Hand.R'):
    """rotation of `bone` relative to the Hand.R rest frame inside the posed Forearm.R (3x3)."""
    rest_rel = rig.data.bones[A.FORE].matrix_local.inverted() @ rig.data.bones['Hand.R'].matrix_local
    return (rest_rel.inverted() @ pb[A.FORE].matrix.inverted() @ pb[bone].matrix).to_3x3()


def st_angles(M):
    """the rig's wrist decomposition (ra_lib): twist about Y (swing-twist), then the pure swing as euler A.EULER
    -> (twist, flex X, dev Z, swing angle) degrees."""
    q = M.to_quaternion()
    if q.w < 0:
        q.negate()
    tw = 2 * math.atan2(q.y, q.w)
    S = Matrix.Rotation(-tw, 3, 'Y') @ M
    e = S.to_euler(A.EULER)
    return math.degrees(tw), math.degrees(e.x), math.degrees(e.z), math.degrees(S.to_quaternion().angle)


def wrist_angles():
    """actual Hand.R wrist angles in the rig's decomposition: twist (forearm rotation), flex, dev (deg)."""
    return st_angles(wrist_local())[:3]


def twist_of(bone):
    """Y twist (deg) of a bone relative to its rest in the parent (swing-twist decomposition)."""
    b = rig.data.bones[bone]
    local = (b.parent.matrix_local.inverted() @ b.matrix_local).inverted() @ pb[b.parent.name].matrix.inverted() @ pb[bone].matrix
    q = local.to_quaternion()
    tw = Quaternion((q.w, 0, q.y, 0)).normalized()
    a = 2 * math.degrees(math.atan2(tw.y, tw.w))
    return (a + 180) % 360 - 180


def elbow_flex():
    u = (pb[A.UPPER].tail - pb[A.UPPER].head).normalized()
    f = (pb[A.FORE].tail - pb[A.FORE].head).normalized()
    return math.degrees(u.angle(f))


def swivel():
    S, E, W = Vector(pb[A.UPPER].head), Vector(pb[A.FORE].head), Vector(pb[A.FORE].tail)
    a = (W - S).normalized()
    d0 = (Vector((0, 0, -1)) - a * (-a.z)).normalized()
    l0 = d0.cross(a)
    if l0.x < 0:
        l0 = -l0
    r = E - S - a * (E - S).dot(a)
    return math.degrees(math.atan2(r.dot(l0), r.dot(d0)))


def ndc(P):
    c = Vector(P) - A.EYE
    return (c.x / (c.y * A.TAN_H), c.z / (c.y * A.TAN_V)) if c.y > 1e-3 else (float('nan'), float('nan'))


TIP_Z = float(SW_LOCAL[:, 2].max())


def _ang(rad):
    """quaternion rotation_difference angle (0..360) -> smallest angle in degrees."""
    d = math.degrees(rad)
    return min(d, 360 - d)


def state():
    """everything measured in the current evaluated state."""
    W = Vector(pb['Hand.R'].head)
    T = Vector(pb[A.IK_HAND].head)
    tw, fx, dv = wrist_angles()
    rtw, rfx, rdv, rsw = st_angles(wrist_local(A.WRIST_AIM))
    Ms = sword.matrix_world
    blade = (Ms.to_3x3() @ Vector((0, 0, 1))).normalized()
    edge = (Ms.to_3x3() @ Vector((0, -1, 0))).normalized()
    tip = Ms @ Vector((0, 0, TIP_Z))
    return dict(wrist=list(W), target=list(T), ik_gap_mm=(W - T).length * 1000,
                orient_gap_deg=_ang(wmat('Hand.R').to_quaternion().rotation_difference(wmat(A.IK_HAND).to_quaternion()).angle),
                hand_q=list(wmat('Hand.R').to_quaternion()),
                readout_gap_mm=rig[A.READ_GAP], readout_orient_deg=rig[A.READ_TURN],
                elbow=list(pb[A.FORE].head), elbow_flex=elbow_flex(), swivel=swivel(),
                twist=tw, flex=fx, dev=dv, req_twist=rtw, req_flex=rfx, req_dev=rdv, req_swing=rsw,
                twist_mid=twist_of(A.TW_MID), twist_wrist=twist_of(A.TW_WRIST),
                upper_len=(pb[A.UPPER].tail - pb[A.UPPER].head).length, fore_len=(pb[A.FORE].tail - pb[A.FORE].head).length,
                blade=list(blade), blade_vs_cam_fwd_deg=math.degrees(blade.angle(Vector((0, 1, 0)))),
                edge=list(edge), tip=list(tip), tip_ndc=ndc(tip), wrist_ndc=ndc(W), elbow_ndc=ndc(pb[A.FORE].head),
                reach=(W - A.SHOULDER).length)


def qstep(a, b):
    """angle (deg) between two orientations given as quaternion lists."""
    return _ang(Quaternion(a).rotation_difference(Quaternion(b)).angle)


def collisions(tag):
    co, tris = mesh_eval()
    sc = sword_eval()
    hand_t, arm_t = tri_split(tris, HAND_V)
    arm_mask = ~HAND_V
    arm_tris_any = [t for t in tris if any(arm_mask[i] for i in t)]
    res = dict(
        self_all=len(self_hits(co, tris)),
        hand_self=len(self_hits(co, hand_t)),
        arm_vs_hand=len(cross_hits(co, arm_t, co, hand_t)),
        mesh_vs_sword=len(cross_hits(co, tris, sc, SW_TRIS)),
        arm_vs_sword=len(cross_hits(co, arm_tris_any, sc, SW_TRIS)),
        min_arm_to_sword_mm=min_dist(co[arm_mask], sc, SW_TRIS) * 1000,
        min_hand_to_sword_mm=min_dist(co[HAND_V], sc, SW_TRIS) * 1000)
    return res, co


def fmt_state(s):
    return ('wrist cam %s  gap %.2f mm / %.2f deg (read-outs %.2f / %.2f)  elbow flex %.1f  swivel %.1f  '
            'Hand twist %+.1f flex %+.1f dev %+.1f  (twist bones mid %+.1f wrist %+.1f)  bone lengths %.4f/%.4f  '
            'blade %s (%.2f deg from camera forward)  tip screen (%.2f, %.2f)  wrist screen (%.2f, %.2f)  reach %.3f m' % (
                tuple(round(x, 3) for x in (Vector(s['wrist']) - A.EYE)), s['ik_gap_mm'], s['orient_gap_deg'], s['readout_gap_mm'],
                s['readout_orient_deg'], s['elbow_flex'], s['swivel'], s['twist'], s['flex'], s['dev'], s['twist_mid'],
                s['twist_wrist'], s['upper_len'], s['fore_len'], tuple(round(x, 3) for x in s['blade']), s['blade_vs_cam_fwd_deg'],
                s['tip_ndc'][0], s['tip_ndc'][1], s['wrist_ndc'][0], s['wrist_ndc'][1], s['reach']))


# ============================================================================================ 1. file / UI / drivers
log('=== file')
log('file', bpy.data.filepath)
log('python auto-run (use_scripts_auto_execute)', bpy.context.preferences.filepaths.use_scripts_auto_execute)
log('scene', bpy.context.scene.name, 'active object', bpy.context.view_layer.objects.active.name, 'mode', rig.mode,
    'active bone', rig.data.bones.active.name if rig.data.bones.active else None,
    'selected bones', [p.name for p in pb if p.select])
log('properties tabs', sorted({a.spaces.active.context for s in bpy.data.screens for a in s.areas if a.type == 'PROPERTIES'}))
drv = list(rig.animation_data.drivers) + (list(ob.data.shape_keys.animation_data.drivers) if ob.data.shape_keys.animation_data else [])
log('drivers %d, types %s, all valid %s, python expressions %d' % (
    len(drv), sorted({d.driver.type for d in drv}), all(d.driver.is_valid for d in drv),
    sum(1 for d in drv if d.driver.type == 'SCRIPTED')))
log('rig object constraints (dials)', [(c.name, round(c.eval_time, 3)) for c in rig.constraints])
for b in (A.UPPER, A.FORE, A.WRIST_AIM, A.TW_MID, A.TW_WRIST, 'Hand.R', A.PRE_HAND, A.PRE_POLE, A.IK_HAND, A.IK_POLE):
    log('  bone %-22s parent %-18s deform %d constraints %s' % (b, rig.data.bones[b].parent.name if rig.data.bones[b].parent else None,
                                                            rig.data.bones[b].use_deform, [c.name for c in pb[b].constraints]))
log('Hand.R wrist limit constraint', [(c.name, c.euler_order, c.use_legacy_behavior, [round(math.degrees(x), 1) for x in (c.min_x, c.max_x, c.min_z, c.max_z)])
                                      for c in pb['Hand.R'].constraints if c.type == 'LIMIT_ROTATION'])
log('drivers by type', {t: sum(1 for d in drv if d.driver.type == t) for t in sorted({d.driver.type for d in drv})})
old = [b.name for b in rig.data.bones if b.name == 'Forearm_Stump.R'] + [c.name for p in pb for c in p.constraints if c.name.startswith('SG pose')]
log('old SWORD POSE bone constraints / Forearm_Stump.R left over:', old or 'none')
log('bone collections', [(c.name, c.is_visible, [b.name for b in c.bones][:4]) for c in rig.data.collections_all])
J['file'] = dict(path=bpy.data.filepath, autorun=bpy.context.preferences.filepaths.use_scripts_auto_execute, drivers=len(drv),
                 valid=all(d.driver.is_valid for d in drv), mode=rig.mode, active_bone=rig.data.bones.active.name)
log('source hashes (must equal evidence/source_hashes_before.txt):')
for p in A.PROTECTED:
    log('  %s  %s' % (sha(p), os.path.relpath(p, A.ART)))

# ============================================================================================ 2. mesh
log('=== mesh')
import bmesh
bm = bmesh.new()
bm.from_mesh(ob.data)
log('boundary edges %d, non-manifold edges %d, faces quads %d tris %d ngons %d' % (
    sum(1 for e in bm.edges if e.is_boundary), sum(1 for e in bm.edges if not e.is_manifold),
    sum(1 for f in bm.faces if len(f.verts) == 4), sum(1 for f in bm.faces if len(f.verts) == 3),
    sum(1 for f in bm.faces if len(f.verts) > 4)))
uvl = bm.loops.layers.uv.active
hand_uv = np.array([l[uvl].uv[:] for f in bm.faces for l in f.loops if all(HAND_V[v.index] for v in f.verts)])
arm_uv = np.array([l[uvl].uv[:] for f in bm.faces for l in f.loops if not all(HAND_V[v.index] for v in f.verts)])
log('UV %s: hand islands u %.3f..%.3f v %.3f..%.3f | arm island u %.3f..%.3f v %.3f..%.3f | overlap of the two boxes: %s' % (
    ob.data.uv_layers.active.name, *hand_uv[:, 0].min(0, keepdims=True), hand_uv[:, 0].max(), hand_uv[:, 1].min(), hand_uv[:, 1].max(),
    arm_uv[:, 0].min(), arm_uv[:, 0].max(), arm_uv[:, 1].min(), arm_uv[:, 1].max(),
    not (hand_uv[:, 0].max() < arm_uv[:, 0].min() or arm_uv[:, 0].max() < hand_uv[:, 0].min())))
bm.free()
wsum = np.array([sum(g.weight for g in v.groups) for v in ob.data.vertices])
log('weights: verts without weights %d, weight sum min %.3f max %.3f' % ((wsum == 0).sum(), wsum.min(), wsum.max()))
log('shape keys', [(k.name, round(k.value, 3)) for k in ob.data.shape_keys.key_blocks],
    'arm verts moved by FG_GripConform: %d' % sum(1 for i, (a, b) in enumerate(zip(ob.data.shape_keys.key_blocks[0].data, ob.data.shape_keys.key_blocks[1].data))
                                                if not HAND_V[i] and (a.co - b.co).length > 1e-7))
log('materials', [m.name for m in ob.data.materials], 'modifiers', [(m.type, m.object.name, m.use_deform_preserve_volume) for m in ob.modifiers])
log('rings', RINGS)

# ============================================================================================ 3. presets
log('=== the four presets (GRIP CLOSE 1, controls at their preset = no user offsets)')
reset_controls()
J['presets'] = {}
for name, (sp, ck, var) in PRESETS.items():
    dials(1.0, sp, ck, var)
    s = state()
    c, co = collisions(name)
    s.update(c)
    J['presets'][name] = s
    log('%-8s SWORD POSE %.1f SWING CHECK %.1f | %s' % (name, sp, ck, fmt_state(s)))
    log('         collisions: mesh self %d (hand-only %d, arm vs hand %d), mesh vs katana %d (arm part %d), '
        'min arm->katana %.1f mm, min hand->katana %.3f mm' % (c['self_all'], c['hand_self'], c['arm_vs_hand'], c['mesh_vs_sword'],
                                                              c['arm_vs_sword'], c['min_arm_to_sword_mm'], c['min_hand_to_sword_mm']))

DESIGN = json.load(open(os.path.join(A.WORK, 'design.json')))['res']
log('=== comparison candidates (not presets): IK_Hand.R / IK_ElbowPole.R set to a design target with SWORD POSE 0')
J['candidates'] = {}
for name in [n for n in DESIGN if n not in PRESETS]:
    reset_controls()
    dials(1.0, 0.0, 0.0)
    r = DESIGN[name]
    Sx, Ex, Wx = A.SHOULDER, Vector(r['E']), Vector(r['W'])
    ax_ = (Wx - Sx).normalized()
    pole = Ex + (Ex - (Sx + ax_ * (Ex - Sx).dot(ax_))).normalized() * 0.35
    Ht = Matrix(r['H']).to_4x4()
    Ht.translation = Wx
    pb[A.IK_HAND].matrix = Ht
    update()
    pb[A.IK_POLE].matrix = Matrix.Translation(pole) @ rig.data.bones[A.IK_POLE].matrix_local.to_3x3().to_4x4()
    update()
    s = state()
    c, _ = collisions(name)
    s.update(c)
    J['candidates'][name] = s
    log('%-14s | %s' % (name, fmt_state(s)))
    log('               collisions: mesh self %d, mesh vs katana %d, min arm->katana %.1f mm' % (
        c['self_all'], c['mesh_vs_sword'], c['min_arm_to_sword_mm']))
reset_controls()
dials(1.0, 0.0, 0.0)

# ============================================================================================ 4. grip preservation vs v02
log('=== grip preservation vs v02 (evaluated vertices and katana in the posed Hand.R space)')
ref = np.load(os.path.join(A.WORK, 'v02_hand_ref.npz'))
T = Matrix(json.loads(rig['ra_rebase_matrix_from_v02_rig_space']))
rest_new = np.array([v.co[:] for v in ob.data.vertices])
rest_v02 = ref['rest'] @ np.array(T)[:3, :3].T + np.array(T)[:3, 3]
from mathutils.kdtree import KDTree
kd = KDTree(N_V)
for i, c in enumerate(rest_new):
    kd.insert(c, i)
kd.balance()
match = np.array([kd.find(Vector(c))[1] for c in rest_v02])
mdist = np.array([kd.find(Vector(c))[2] for c in rest_v02])
kept = mdist < 1e-6
log('v02 verts matched in the new mesh: %d / %d (the %d unmatched are the removed wrist cap interior)' % (kept.sum(), len(kept), (~kept).sum()))
stump_w = ref['w_stump']
J['grip'] = {}
for name, (sp, ck) in (('normal', (0.0, 0.0)), ('forward', (1.0, 0.0))):
    for close in (0.0, 0.5, 0.7, 1.0):
        dials(close, sp, ck)
        H = np.array(wmat('Hand.R'))
        Hi = np.linalg.inv(H)
        co, tris = mesh_eval()
        loc = co @ Hi[:3, :3].T + Hi[:3, 3]
        key = 'p%d_c%03d' % (0 if name == 'normal' else 1, round(close * 100))
        d = np.linalg.norm(loc[match[kept]] - ref[key + '_hand'][kept], axis=1) * 1000
        pure = kept & (stump_w == 0)
        dp = np.linalg.norm(loc[match[pure]] - ref[key + '_hand'][pure], axis=1) * 1000
        sw_rel = Hi @ np.array(sword.matrix_world)
        dsw = np.abs(sw_rel - ref[key + '_sword']).max()
        J['grip'][key] = dict(max_all_mm=float(d.max()), max_no_wrist_mm=float(dp.max()), sword_rel=float(dsw))
        log('  %-7s GRIP CLOSE %.2f: hand verts without wrist weight (%d) max %.4f mm | wrist-blend verts max %.2f mm | '
            'katana in Hand.R space max matrix diff %.2g' % (name, close, pure.sum(), dp.max(), d.max(), dsw))
dials(1.0, 0.0, 0.0)

# ============================================================================================ 5. controls actually move things
log('=== controls: move the IK target / pole and the end pose follows (normal preset as the base)')
J['controls'] = {}
dials(1.0, 0.0, 0.0)
base = state()
for axis, vec in (('x', (1, 0, 0)), ('y', (0, 1, 0)), ('z', (0, 0, 1))):
    for amt in (-0.06, 0.06):
        reset_controls()
        # a world offset expressed in the IK_Hand.R rest axes (its parent PRESET_Hand.R carries only the preset)
        pb[A.IK_HAND].location = rig.data.bones[A.IK_HAND].matrix_local.to_3x3().inverted() @ (Vector(vec) * amt)
        update()
        s = state()
        moved = (Vector(s['wrist']) - Vector(base['wrist']))
        J['controls']['IK_Hand world %s %+.2f' % (axis, amt)] = dict(wrist_moved=list(moved), gap=s['ik_gap_mm'])
        log('  IK_Hand.R moved world %s %+.2f m -> wrist moved (%.4f, %.4f, %.4f) m, gap %.2f mm, elbow flex %.1f, swivel %.1f' % (
            axis, amt, *moved, s['ik_gap_mm'], s['elbow_flex'], s['swivel']))
reset_controls()
for ax, ang in (('X', 30), ('Z', -20), ('Y', -40)):
    reset_controls()
    pb[A.IK_HAND].rotation_mode = 'QUATERNION'
    pb[A.IK_HAND].rotation_quaternion = Quaternion(Vector({'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}[ax]), math.radians(ang))
    update()
    s = state()
    log('  IK_Hand.R turned %+d deg about its %s -> blade %s (%.1f deg from preset blade), Hand twist/flex/dev %+.1f/%+.1f/%+.1f, orient gap %.2f deg' % (
        ang, ax, tuple(round(x, 3) for x in s['blade']), math.degrees(Vector(s['blade']).angle(Vector(base['blade']))),
        s['twist'], s['flex'], s['dev'], s['orient_gap_deg']))
reset_controls()
for amt in (0.10, -0.10):
    reset_controls()
    pb[A.IK_POLE].location = (amt, 0, 0)
    update()
    s = state()
    log('  IK_ElbowPole.R moved local X %+.2f m -> elbow moved %.1f mm, swivel %.1f (base %.1f), wrist moved %.3f mm' % (
        amt, (Vector(s['elbow']) - Vector(base['elbow'])).length * 1000, s['swivel'], base['swivel'],
        (Vector(s['wrist']) - Vector(base['wrist'])).length * 1000))
reset_controls()

# offsets survive a preset change and come back: manual offset + SWORD POSE switch
pb[A.IK_HAND].location = (0.0, 0.0, 0.03)
update()
w_off = Vector(state()['wrist'])
dials(1.0, 1.0, 0.0)
w_fwd_off = Vector(state()['wrist'])
dials(1.0, 0.0, 0.0)
log('  manual offset kept across SWORD POSE 0 -> 1 -> 0: wrist back to the same place within %.4f mm (no fight with the preset)' % (
    (Vector(state()['wrist']) - w_off).length * 1000))
reset_controls()
update()

# ============================================================================================ 6. ROM / stability sweeps
log('=== reach: IK_Hand.R pushed away from the shoulder along the shoulder->wrist line (normal preset)')
J['reach'] = []
dials(1.0, 0.0, 0.0)
S = A.SHOULDER
W0 = Vector(base['wrist'])
a = (W0 - S).normalized()
Lr = rig.data.bones[A.IK_HAND].matrix_local.to_3x3().inverted()
prev_el = None
for dd in (0.0, 0.02, 0.04, 0.06, 0.08, 0.10, 0.15, 0.25):
    pb[A.IK_HAND].location = Lr @ (a * dd)
    update()
    s = state()
    J['reach'].append(dict(push=dd, dist=(W0 + a * dd - S).length, gap=s['ik_gap_mm'], readout=s['readout_gap_mm'], flex=s['elbow_flex'],
                           swivel=s['swivel'], lens=(s['upper_len'], s['fore_len'])))
    log('  target %.3f m from shoulder (arm %.3f): gap %.1f mm (read-out %.1f), elbow flex %.1f, swivel %.1f, bone lengths %.4f/%.4f' % (
        (W0 + a * dd - S).length, A.REACH, s['ik_gap_mm'], s['readout_gap_mm'], s['elbow_flex'], s['swivel'], s['upper_len'], s['fore_len']))
reset_controls()

log('=== near-straight singularity: target 0.540 -> 0.600 m from the shoulder in 2 mm steps; elbow must stay on the pole side')
J['straight'] = []
els = []
for k in range(31):
    dist = 0.54 + 0.002 * k
    pb[A.IK_HAND].location = Lr @ (a * (dist - (W0 - S).length))
    update()
    s = state()
    els.append((dist, s['swivel'], s['elbow_flex'], Vector(s['elbow'])))
J['straight'] = [dict(dist=d, swivel=sv, flex=f) for d, sv, f, e in els]
jumps = [abs(els[i + 1][1] - els[i][1]) for i in range(len(els) - 1) if els[i + 1][2] > 0.5]
log('  swivel range %.1f..%.1f deg, largest step-to-step swivel change %.2f deg (where flexion > 0.5 deg), flexion %.2f -> %.2f deg, '
    'max elbow step %.2f mm' % (min(e[1] for e in els), max(e[1] for e in els), max(jumps) if jumps else 0, els[0][2], els[-1][2],
                                max((els[i + 1][3] - els[i][3]).length for i in range(len(els) - 1)) * 1000))
reset_controls()

log('=== pole sweep: IK_ElbowPole.R moved on a circle around the shoulder-wrist line (normal preset)')
dials(1.0, 0.0, 0.0)
E0 = Vector(base['elbow'])
P0 = Vector(pb[A.IK_POLE].head)
foot = S + a * (P0 - S).dot(a)
rad = (P0 - foot)
Lp = rig.data.bones[A.IK_POLE].matrix_local.to_3x3().inverted()
sw = []
for k in range(0, 360, 15):
    q = Quaternion(a, math.radians(k))
    P = foot + q @ rad
    pb[A.IK_POLE].location = Lp @ (P - P0)
    update()
    s = state()
    sw.append((k, s['swivel'], s['ik_gap_mm']))
steps = [((sw[(i + 1) % len(sw)][1] - sw[i][1] + 180) % 360 - 180) for i in range(len(sw))]
log('  pole angle -> elbow swivel: %s' % ', '.join('%d:%.1f' % (k, v) for k, v, g in sw))
log('  swivel follows the pole monotonically: step min %.1f max %.1f deg (15 deg pole steps), wrist gap max %.2f mm' % (
    min(steps), max(steps), max(g for k, v, g in sw)))
J['pole_sweep'] = sw
reset_controls()

HC = int(ob['ra_hand_verts'])
NSEG = 26
RING_IDX = {j: np.arange(HC + j * NSEG, HC + (j + 1) * NSEG) for j in range(len(RINGS))}
vg_tw = ob.vertex_groups[A.TW_WRIST].index
STUMP_RING = np.array([v.index for v in ob.data.vertices if v.index < HC and any(g.group == vg_tw and g.weight > 0.999 for g in v.groups)])
ARM_IDX = np.arange(HC, N_V)


def arm_katana():
    co, tris = mesh_eval()
    sc = sword_eval()
    arm_mask = ~HAND_V
    arm_tris = [t for t in tris if any(arm_mask[i] for i in t)]
    return len(cross_hits(co, arm_tris, sc, SW_TRIS)), min_dist(co[arm_mask], sc, SW_TRIS) * 1000


log('=== wrist / forearm-rotation range: IK_Hand.R turned about its local axes (normal preset, 20 deg table)')
log('    columns: turn deg | requested twist, flex, dev, swing | Hand.R twist, flex, dev | orientation gap deg (read-out) | '
    'twist bones mid, wrist | arm-katana hits, min mm')
J['wrist_rom'] = []
AXES = {'X': (1, 0, 0), 'Z': (0, 0, 1), 'Y': (0, 1, 0)}
dials(1.0, 0.0, 0.0)
for ax in ('X', 'Z', 'Y'):
    row = []
    for ang in range(-160, 161, 20):
        pb[A.IK_HAND].rotation_quaternion = Quaternion(Vector(AXES[ax]), math.radians(ang))
        update()
        s = state()
        hits, md = arm_katana()
        row.append((ang, round(s['req_twist'], 1), round(s['req_flex'], 1), round(s['req_dev'], 1), round(s['req_swing'], 1),
                    round(s['twist'], 1), round(s['flex'], 1), round(s['dev'], 1), round(s['orient_gap_deg'], 1),
                    round(s['readout_orient_deg'], 1), round(s['twist_mid'], 1), round(s['twist_wrist'], 1), hits, round(md, 1)))
    J['wrist_rom'].append((ax, row))
    log('  about IK_Hand.R %s:' % ax)
    for r in row:
        log('     %+4d | %+6.1f %+6.1f %+6.1f %5.1f | %+6.1f %+6.1f %+6.1f | %5.1f (%5.1f) | %+6.1f %+6.1f | %d %.1f' % r)
    reset_controls()

log('=== wrist over-limit continuity: IK_Hand.R turned -180..+180 deg in 1 deg steps about 7 local axes, at 3 presets')
log('    rate = hand turn / request turn between neighbouring samples.  Every 1 deg step whose hand turn exceeds 3 deg is')
log('    re-sampled in 0.05 deg sub-steps: a JUMP is a sub-step hand turn > 2 deg (a discontinuity, not just a fast turn).')
log('    Expected jumps only at the swing-twist singular requests: requested forearm twist crossing +-180 deg, or the')
log('    requested finger axis pointing (almost) straight back along the forearm (requested swing >= 165 deg).')
J['wrist_stability'] = []
SWEEP_AXES = {'X': (1, 0, 0), 'Z': (0, 0, 1), 'Y': (0, 1, 0), 'X+Z': (1, 0, 1), 'X-Z': (1, 0, -1), 'Y+Z': (0, 1, 1), 'X+Y': (1, 1, 0)}


def turn_sample(axis, ang):
    pb[A.IK_HAND].rotation_quaternion = Quaternion(axis, math.radians(ang))
    update()
    s = state()
    return dict(ang=ang, q=s['hand_q'], gap=s['orient_gap_deg'], rd=s['readout_orient_deg'], rtw=s['req_twist'], rsw=s['req_swing'],
                rdv=s['req_dev'], tw=s['twist'], fx=s['flex'], dv=s['dev'], pos=s['ik_gap_mm'])


def sweep_continuity(axis, angles):
    """returns rows, per-step rates, and the jumps found by sub-step refinement."""
    rows = [turn_sample(axis, ang) for ang in angles]
    rates, jumps = [], []
    for i in range(1, len(rows)):
        a_, b_ = rows[i - 1], rows[i]
        st = qstep(a_['q'], b_['q'])
        da = b_['ang'] - a_['ang']
        rates.append((st / da, max(a_['rsw'], b_['rsw']), max(a_['gap'], b_['gap'])))
        if st > 3.0 * da:
            sub = [a_] + [turn_sample(axis, a_['ang'] + da * j / 20) for j in range(1, 20)] + [b_]
            k = max(range(1, 21), key=lambda j: qstep(sub[j - 1]['q'], sub[j]['q']))
            sst = qstep(sub[k - 1]['q'], sub[k]['q'])
            if sst > 2.0:
                s0, s1 = sub[k - 1], sub[k]
                sing = abs(s0['rtw'] - s1['rtw']) > 180 or max(s0['rsw'], s1['rsw']) >= 165
                jumps.append(dict(at=round(s1['ang'], 2), hand_jump=round(sst, 1), req_twist=(round(s0['rtw'], 1), round(s1['rtw'], 1)),
                                  req_swing=round(max(s0['rsw'], s1['rsw']), 1), past_limit=round(min(s0['gap'], s1['gap']), 1),
                                  singular=sing))
    return rows, rates, jumps


regular_jumps = 0
all_rates = []
for preset in ('normal', 'forward', 'forward_exact'):
    sp, ck, var = PRESETS[preset]
    dials(1.0, sp, ck, var)
    for ax, v in SWEEP_AXES.items():
        rows, rates, jumps = sweep_continuity(Vector(v).normalized(), list(range(-180, 181)))
        all_rates += rates
        reg = [j for j in jumps if not j['singular']]
        regular_jumps += len(reg)
        inl = [r for r in rows if r['gap'] < 0.5]
        J['wrist_stability'].append(dict(preset=preset, axis=ax, jumps=jumps, in_limit=len(inl),
                                         max_gap=max(r['gap'] for r in rows), readout_err=max(abs(r['rd'] - r['gap']) for r in rows),
                                         wrist_pos_gap_mm=max(r['pos'] for r in rows),
                                         max_rate_swing_le_120=max([r[0] for r in rates if r[1] <= 120], default=0),
                                         twist=(min(r['tw'] for r in rows), max(r['tw'] for r in rows)),
                                         flex=(min(r['fx'] for r in rows), max(r['fx'] for r in rows)),
                                         dev=(min(r['dv'] for r in rows), max(r['dv'] for r in rows))))
        log('  %-13s axis %-3s: in-limit %3d/361, max turn gap %5.1f deg (read-out error max %.2f), wrist position gap max %.2f mm'
            ' | actual twist %+.1f..%+.1f flex %+.1f..%+.1f dev %+.1f..%+.1f | max rate (requested swing <=120 / all) %.2f / %.2f'
            ' | jumps: %s' % (
                preset, ax, len(inl), max(r['gap'] for r in rows), max(abs(r['rd'] - r['gap']) for r in rows),
                max(r['pos'] for r in rows), min(r['tw'] for r in rows), max(r['tw'] for r in rows), min(r['fx'] for r in rows),
                max(r['fx'] for r in rows), min(r['dv'] for r in rows), max(r['dv'] for r in rows),
                max([r[0] for r in rates if r[1] <= 120], default=0), max(r[0] for r in rates),
                ', '.join('%+.2f deg: hand %.1f deg, req twist %+.1f->%+.1f, req swing %.1f, %.1f deg past the limits%s' % (
                    j['at'], j['hand_jump'], *j['req_twist'], j['req_swing'], j['past_limit'],
                    ' [singular]' if j['singular'] else ' [REGULAR]') for j in jumps) or 'none'))
    reset_controls()
rate_bins = {}
for lo, hi in ((0, 90), (90, 120), (120, 150), (150, 170), (170, 181)):
    rr = [r[0] for r in all_rates if lo <= r[1] < hi]
    rate_bins['%d-%d' % (lo, hi)] = (len(rr), max(rr) if rr else 0.0)
gap_bins = {}
for lo, hi in ((0, 0.5), (0.5, 30), (30, 60), (60, 99), (99, 181)):
    rr = [r[0] for r in all_rates if lo <= r[2] < hi]
    gap_bins['%g-%g' % (lo, hi)] = (len(rr), max(rr) if rr else 0.0)
all_jumps = [j for s in J['wrist_stability'] for j in s['jumps']]
log('  max hand/request turn rate by requested swing (deg: samples, max rate): %s' % {k: (n, round(m, 2)) for k, (n, m) in rate_bins.items()})
log('  max hand/request turn rate by turn gap (deg past the limits: samples, max rate): %s' % {k: (n, round(m, 2)) for k, (n, m) in gap_bins.items()})
log('  jumps (discontinuities) in all sweeps: %d, the closest to the limits is %.1f deg past them; outside the singular requests '
    '(twist crossing +-180 / swing >= 165): %d' % (len(all_jumps), min(j['past_limit'] for j in all_jumps) if all_jumps else float('nan'),
                                                    regular_jumps))
J['wrist_regular_jumps'] = regular_jumps
J['wrist_min_jump_past_limit'] = min(j['past_limit'] for j in all_jumps) if all_jumps else None
J['wrist_rate_bins'] = dict(swing=rate_bins, gap=gap_bins)

# the reported defect: a deviation request far past the ulnar / radial limit (old rig: euler branch change, hand snap)
log('=== deviation request far past its limit (IK_Hand.R about local Z, 1 deg steps -150..+150, normal preset)')
dials(1.0, 0.0, 0.0)
rows, rates, jumps = sweep_continuity(Vector((0, 0, 1)), list(range(-150, 151)))
log('  requested dev %+.1f..%+.1f deg -> actual dev %+.1f..%+.1f; max rate %.2f (requested swing <= 120: %.2f); turn gap max '
    '%.1f deg (read-out %.1f); jumps: %s' % (
        min(r['rdv'] for r in rows), max(r['rdv'] for r in rows), min(r['dv'] for r in rows), max(r['dv'] for r in rows),
        max(r[0] for r in rates), max([r[0] for r in rates if r[1] <= 120], default=0), max(r['gap'] for r in rows),
        max(r['rd'] for r in rows), jumps or 'none'))
for r in rows[::15]:
    log('     %+4d: requested dev %+6.1f (swing %5.1f)  actual dev %+6.1f  turn gap %5.1f (read-out %5.1f)' % (
        r['ang'], r['rdv'], r['rsw'], r['dv'], r['gap'], r['rd']))
J['dev_fine'] = dict(max_rate=max(r[0] for r in rates), jumps=jumps)
reset_controls()

log('=== forearm twist distribution: IK_Hand.R turned about the forearm axis (pure forearm-rotation request, normal preset)')
dials(1.0, 0.0, 0.0)
reset_controls()
co0, _ = mesh_eval()
s0 = state()
J['twist'] = []
for ang in (-60, -30, 30, 60):
    reset_controls()
    update()
    F0 = (Vector(s0['wrist']) - Vector(s0['elbow'])).normalized()
    Mw = pb[A.IK_HAND].matrix.copy()
    R = Matrix.Rotation(math.radians(ang), 4, F0)
    newM = Matrix.Translation(Mw.translation) @ R @ Matrix.Translation(-Mw.translation) @ Mw
    pb[A.IK_HAND].matrix = newM
    update()
    s = state()
    co, _ = mesh_eval()
    Fc = (Vector(s['wrist']) - Vector(s['elbow'])).normalized()
    out = []
    for label, ids in [('stump(0.035)', STUMP_RING)] + [('%s %.3f' % (RINGS[j][0], RINGS[j][1]), RING_IDX[j]) for j in range(5)]:
        angs = []
        for i in ids:
            p0 = Vector(co0[i]) - Vector(s0['wrist'])
            p1 = Vector(co[i]) - Vector(s['wrist'])
            p0 -= F0 * p0.dot(F0)
            p1 -= Fc * p1.dot(Fc)
            p0 = F0.rotation_difference(Fc) @ p0
            angs.append(math.degrees(math.atan2(Fc.dot(p0.cross(p1)), p0.dot(p1))))
        out.append((label, round(float(np.mean(angs)), 1)))
    J['twist'].append(dict(request=ang, hand_twist=s['twist'], mid=s['twist_mid'], wrist=s['twist_wrist'], rings=out,
                           forearm_swing=math.degrees(F0.angle(Fc))))
    log('  request %+d deg: Hand twist %+.1f (preset %+.1f), ForearmTwist mid %+.1f wrist %+.1f, forearm axis moved %.2f deg | '
        'ring rotation about the forearm axis: %s' % (ang, s['twist'], s0['twist'], s['twist_mid'], s['twist_wrist'],
                                                     math.degrees(F0.angle(Fc)), ', '.join('%s %+.1f' % r for r in out)))
reset_controls()

log('=== elbow flexion sweep (target pulled towards the shoulder on the shoulder-wrist line, normal preset)')
log('    elbow ring (e2) radius about the joint centre vs the preset: mean / inner-side min / outer-side max; arm self-hits')
J['elbow'] = []
reset_controls()
update()
e2 = [j for j, r in enumerate(RINGS) if r[0] == 'e2'][0]


def elbow_ring_stats(co, s):
    E = Vector(s['elbow'])
    u = (E - S).normalized()
    f = (Vector(s['wrist']) - E).normalized()
    inner = (f - u).normalized()
    P = co[RING_IDX[e2]] - np.array(E)
    r = np.linalg.norm(P, axis=1)
    side = P @ np.array(inner)
    return r.mean(), r[np.argmax(side)], r[np.argmin(side)]


ref_stats = elbow_ring_stats(co0, s0)
for flex in list(range(30, 101, 10)) + list(range(105, 146, 5)) + [150]:
    d = math.sqrt(A.L_UP ** 2 + A.L_FORE ** 2 + 2 * A.L_UP * A.L_FORE * math.cos(math.radians(flex)))
    reset_controls()
    pb[A.IK_HAND].location = Lr @ ((S + a * d) - W0)
    update()
    s = state()
    co, tris = mesh_eval()
    m, ri, ro = elbow_ring_stats(co, s)
    hits = self_hits(co, tris)
    arm_self = [h for h in hits if not (all(HAND_V[i] for i in tris[h[0]]) and all(HAND_V[i] for i in tris[h[1]]))]
    J['elbow'].append(dict(request=flex, flex=s['elbow_flex'], mean=m / ref_stats[0], inner=ri / ref_stats[1], outer=ro / ref_stats[2],
                           arm_self=len(arm_self), gap=s['ik_gap_mm']))
    log('  request %3d -> elbow flex %5.1f (gap %.1f mm): ring radius mean x%.2f inner x%.2f outer x%.2f, arm self-hits %d' % (
        flex, s['elbow_flex'], s['ik_gap_mm'], m / ref_stats[0], ri / ref_stats[1], ro / ref_stats[2], len(arm_self)))
reset_controls()

# ============================================================================================ 7. diagnostic transitions
log('=== dial transitions (GRIP CLOSE 1, no user offsets, dial step 0.025 / 0.05)')
log('    per step: wrist / turn gap, elbow swivel and its change, hand orientation change, collisions; "re-eval" = wrist')
log('    change when the same dial values are evaluated a second time (driver ordering check, must be 0)')
J['transitions'] = []
n40 = [x / 40 for x in range(41)]
n20h = [x / 40 for x in range(21)]
SWEEPS = [('SWORD POSE view', [(1.0, x, 0.0, 0.0) for x in n40], 1),
          ('SWORD POSE exact', [(1.0, x, 0.0, 1.0) for x in n40], 1),
          ('SWING CHECK (POSE 0)', [(1.0, 0.0, x, 0.0) for x in n40], 2),
          ('SWING CHECK (POSE 1 view)', [(1.0, 1.0, x, 0.0) for x in n20h], 2),
          ('SWING CHECK (POSE 1 exact)', [(1.0, 1.0, x, 1.0) for x in n20h], 2),
          ('VARIANT (POSE 0.5)', [(1.0, 0.5, 0.0, x / 20) for x in range(21)], 3),
          ('VARIANT (POSE 0.75)', [(1.0, 0.75, 0.0, x / 20) for x in range(21)], 3),
          ('VARIANT (POSE 1)', [(1.0, 1.0, 0.0, x / 20) for x in range(21)], 3),
          ('SWING CHECK fine (POSE 1 exact)', [(1.0, 1.0, x / 400, 1.0) for x in range(101)], 2)]
J['transition_summary'] = []
for label, seq, di in SWEEPS:
    if QUICK:
        seq = seq[::2]
    prev = None
    rows = []
    for c, p, k, var in seq:
        dials(c, p, k, var)
        s = state()
        update()
        reeval = (Vector(pb['Hand.R'].head) - Vector(s['wrist'])).length * 1000
        col, _ = collisions(label)
        el_step = (Vector(s['elbow']) - Vector(prev['elbow'])).length * 1000 if prev else 0.0
        sw_step = abs((s['swivel'] - prev['swivel'] + 180) % 360 - 180) if prev else 0.0
        h_step = qstep(s['hand_q'], prev['hand_q']) if prev else 0.0
        s.update(col, label=label, dial=(c, p, k, var)[di], elbow_step_mm=el_step, swivel_step=sw_step, hand_step=h_step, reeval_mm=reeval)
        J['transitions'].append(s)
        rows.append(s)
        log('  %-26s %.3f: gap %.2f mm / %.2f deg, elbow flex %5.1f swivel %6.1f (step %4.1f deg, %3.0f mm), hand step %4.1f deg, '
            'wrist tw/fx/dv %+.0f/%+.0f/%+.0f, blade %5.1f deg from cam fwd, self %d, arm-hand %d, mesh-katana %d, min arm-katana '
            '%.0f mm, re-eval %.3f mm' % (
                label, s['dial'], s['ik_gap_mm'], s['orient_gap_deg'], s['elbow_flex'], s['swivel'], sw_step, el_step, h_step,
                s['twist'], s['flex'], s['dev'], s['blade_vs_cam_fwd_deg'], col['self_all'], col['arm_vs_hand'],
                col['mesh_vs_sword'], col['min_arm_to_sword_mm'], reeval))
        prev = s
    summ = dict(label=label, n=len(rows), max_gap_mm=max(r['ik_gap_mm'] for r in rows), max_turn_gap=max(r['orient_gap_deg'] for r in rows),
                max_swivel_step=max(r['swivel_step'] for r in rows), max_elbow_step_mm=max(r['elbow_step_mm'] for r in rows),
                max_hand_step=max(r['hand_step'] for r in rows), swivel=(min(r['swivel'] for r in rows), max(r['swivel'] for r in rows)),
                hits=sum(r['self_all'] + r['arm_vs_hand'] + r['mesh_vs_sword'] for r in rows),
                min_arm_katana=min(r['min_arm_to_sword_mm'] for r in rows), max_reeval_mm=max(r['reeval_mm'] for r in rows),
                changed_steps=sum(1 for r in rows[1:] if r['hand_step'] > 1e-3 or r['elbow_step_mm'] > 1e-3))
    J['transition_summary'].append(summ)
    log('  SUMMARY %-26s %2d steps: max gap %.2f mm / %.2f deg, swivel %.1f..%.1f (max step %.1f deg), max elbow step %.0f mm, '
        'max hand step %.1f deg, steps that move anything %d, collisions %d, min arm-katana %.0f mm, re-eval max %.4f mm' % (
            label, summ['n'], summ['max_gap_mm'], summ['max_turn_gap'], *summ['swivel'], summ['max_swivel_step'],
            summ['max_elbow_step_mm'], summ['max_hand_step'], summ['changed_steps'], summ['hits'], summ['min_arm_katana'],
            summ['max_reeval_mm']))
dials(1.0, 0.0, 0.0)

# ============================================================================================ 8. GRIP CLOSE still works with the arm
log('=== GRIP CLOSE sweep at each preset (hand self / hand-katana overlaps)')
for name, (sp, ck, var) in PRESETS.items():
    worst = []
    for close in ([0.0, 0.5, 0.7, 0.85, 1.0] if QUICK else [x / 10 for x in range(11)] + [0.85]):
        dials(close, sp, ck, var)
        co, tris = mesh_eval()
        hand_t, _ = tri_split(tris, HAND_V)
        sc = sword_eval()
        worst.append((close, len(self_hits(co, hand_t)), len(cross_hits(co, hand_t, sc, SW_TRIS))))
    log('  %-8s (close, hand self-hits, hand-katana hits): %s' % (name, worst))
dials(1.0, 0.0, 0.0)

with open(os.path.join(A.EVID, 'RA_verify_log.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(LOG) + '\n')


def _js(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, Vector):
        return list(o)
    return str(o)


with open(os.path.join(A.EVID, 'RA_verify.json'), 'w') as f:
    json.dump(J, f, indent=1, default=_js)
print('wrote', os.path.join(A.EVID, 'RA_verify_log.txt'))
