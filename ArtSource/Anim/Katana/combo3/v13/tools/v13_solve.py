"""v13 pose search (read-only on the opened Combo3_keyposes_v12.blend; never saves a .blend).  Unchanged copy of v09/tools/v9_solve.py (via v10-v12).

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v12.blend --python v13/tools/v13_solve.py -- OUT.json table=v13/table_R1.json poses=R1a,R1b,R1c over=OVER.json candnb=1
  (poses without a file_frame in the table - the recovery in-betweens - are solved in the run; the fixed start / end poses come from the file)
v09 target fields (neighbour states now also carry the hand centre 'H' and the blade middle 'mid'):
  edge_up_max   [deg, w]   first-person screen direction of the cutting edge at the MIDDLE of the blade (guard + tip) / 2, from straight up,
                           + = left (the definition of v08/tools/v8_verify.py 'edge_scr') not above deg:      w * (excess / 5)^2
  edge_up_t     [deg, w]   the same pulled towards deg:                                                         w * (diff / 10)^2
  edge_move_prev [deg, w]  3D angle between the cutting edge and the motion of the blade middle from the PREVIOUS pose (part perpendicular
                           to the blade) not above deg:                                                         w * (excess / 10)^2
  cw            [los_min, sweep_max, w]  hand turn seen on the first-person screen, for previous -> this and this -> next:
                           component of the hand rotation vector along the line of sight eye -> hand (+ = clockwise) at least los_min deg,
                           and the signed screen sweep of the thumb axis (Hand.R +X, slerp in 12 steps, - = clockwise) at most sweep_max deg:
                           w * ((deficit / 10)^2 + (excess / 20)^2)
  margin_min    [deg, w]   smallest joint-limit margin at least deg:                                            w * (deficit / 3)^2
  thumb_scr_t   [deg, w]   screen direction of the thumb axis (Hand.R +X) at the hand centre (0 = right, 90 = up):   w * (diff / 15)^2
"""
"""v08 notes (unchanged):
v08: the v07 file drives the arm-stretch bone scales from RArm_Rig["ARM_STRETCH"]; these four drivers are removed IN MEMORY here so that the
     per-pose 'stretch' can be set directly on the bones (same result as the driver).
v07: ARM STRETCH.  'stretch' (a pose field, default 1.0) is a length-wise pose scale (local Y) on UpperArm.R, Forearm.R, ForearmTwist_Mid.R and
     ForearmTwist_Wrist.R; inherit_scale of Forearm.R, the two twist bones, MCH_WristAim.R and Hand.R is switched to NONE (in memory here, in the
     file by v7_build.py) so that the hand and the katana keep their size.  It is NOT a search parameter: it is fixed per pose by the override.
v07 target fields:
  stretch       value      arm stretch of this pose (stored in the result channels)
  hand_near     [qw, qx, qy, qz, free_deg, w]  hand orientation (world) within free_deg of the given one:   w * (excess / 15)^2
  twist_min     [deg, w]   forearm twist not below deg:                         w * (deficit / 10)^2
  twist_max     [deg, w]   forearm twist not above deg:                         w * (excess / 10)^2
  edge_from     [x, y, z, w]  the cutting edge faces the way the tip came from the given world point (part perpendicular to the blade):
                            w * (angle / 15)^2
  flat3d        [x, y, z, w]  direction of the blade flat normal (as flatN, but also used with ref_off):  w * (angle / 20)^2
  guard_box     [x0, x1, y0, y1, w]  guard inside this screen box (percent), as tip_box
          table=FILE.json   {'poses': [...]}: the pose list of this run instead of slashgrip/ref_readings_v03.json.  Same fields; 'scene_frame' is the
                            NEW frame, 'file_frame' the frame of that pose in the opened file (null = the pose does not exist there: it has to be
                            solved in this run or come from fix=)
v06 target fields (the older ones are listed below):
  edge_scr_t    [deg, w]   first-person screen direction the cutting edge faces (0 = right, 90 = up), seen at 40 % of the blade: w * (diff / 15)^2
  near_prev     [deg, w]   largest of the upper-arm / forearm / hand turns from the PREVIOUS pose above deg:  w * (excess / 15)^2
  between       [wb, wp]   in-between pose: for upper arm, forearm and hand, turn to the previous (a) and to the next pose (b) against the turn
                            previous -> next (ab):  wb * ((a - b) / 15)^2 + wp * (max(0, a + b - ab) / 15)^2
  edge_scr_band [deg, half, w]  the same screen direction of the edge inside deg +- half: w * (excess / 10)^2
options   poses=..        poses that are solved again; every other pose keeps the keys of the opened file (IK controls + dial) as a fixed neighbour
          over=FILE.json  {pose id: {field: value}} merged over slashgrip/ref_readings_v03.json (targets of this run; stored in the result)
          seedch=A.json,..  results (pose -> channels incl. dial) whose poses are applied and turned into start points
          seed=A.json,..    results with 'params'
          seedonly=P10,..   these poses use only the given start points (no global seeds)
          sweeps=N
          fix=A.json,..     results whose 'resolved' poses replace the keys of the opened file for poses that are NOT solved in this run
          cut=P15,..        no continuity cost between these poses and the pose that follows them

Same method and cost as v04/tools/v4_solve.py (its target fields are listed first), plus the fields the v05 review asked for:
  scr_tilt      [deg, w]   first-person screen tilt of the blade line guard -> tip, 0 = straight up, + = leaning LEFT:  w * ((tilt - deg) / 8)^2
  tip_box       [x0, x1, y0, y1, w]  sword tip inside this screen box (percent):   w * (distance outside)^2
  tip_fwd_min   [m, w]     sword tip at least this far in front of the camera:   w * (deficit / 0.05)^2
  seed_hands, seed_dirs    extra start points only (hand centres in m, blade directions); no cost
  ref_off       true: the reference screen readings of this pose are NOT used (guard / tip / hand / wrist / blade line / length / look / edge side)
  elev_t        [deg, w]   blade (guard -> tip) elevation above the horizontal:  w * ((elev - deg) / 5)^2
  head_t        [deg, w]   blade heading (right of forward):                   w * ((head - deg) / 5)^2
  dir, dir_w    blade 3D direction (as before)
  edge3d        [x, y, z, w]  direction the CUTTING EDGE should face in 3D (made perpendicular to the blade): w * (angle / 15)^2
  hand_w        [x, y, z, w]  world position of the hand centre (m):            w * (distance / 0.03)^2
  depth_min     [m, w]     the hand at least this far in front of the eye:      w * (deficit / 0.03)^2
  elbow_max     [deg, w]   elbow flexion above this is penalised:               w * (excess / 10)^2
  dial_t        [value, w] SLASH GRIP dial pulled towards a value:              w * ((dial - value) / 0.25)^2
  comfort_w, target_w      as in v03
"""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', 'slashgrip', 'tools')))
import bpy, json, math, time
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import sl_lib as S
L, A, T, V = S.L, S.A, S.T, S.V
rig, pb = S.rig, S.pb

args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
opt = {a.split('=')[0]: (a.split('=', 1)[1] if '=' in a else True) for a in args[1:]}
RESOLVE = str(opt['poses']).split(',')
SEEDONLY = str(opt.get('seedonly', '')).split(',') if opt.get('seedonly') else []
SWEEPS = int(opt.get('sweeps', 3))
MAXDIAL, DIALW, LOOKW, EDGEW = 1.0, 1.5, 40.0, 2.0
rng = np.random.default_rng(20261113)
ref = json.load(open(S.REF3, encoding='utf-8'))
if opt.get('table'):
    ref = dict(poses=json.load(open(opt['table'], encoding='utf-8'))['poses'])
over = json.load(open(opt['over'], encoding='utf-8')) if opt.get('over') else {}
for P in ref['poses']:
    for k, v in over.get(P['id'], {}).items():
        if v is None:
            P.pop(k, None)
        else:
            P[k] = v
poses = ref['poses']
scn = bpy.context.scene
dial = rig.constraints[S.DIAL_SLASH]
STRETCH_BONES = (A.UPPER, A.FORE, 'ForearmTwist_Mid.R', 'ForearmTwist_Wrist.R')
for n_ in (A.FORE, 'ForearmTwist_Mid.R', 'ForearmTwist_Wrist.R', 'MCH_WristAim.R', 'Hand.R'):
    rig.data.bones[n_].inherit_scale = 'NONE'
for n_ in STRETCH_BONES:
    try:
        pb[n_].driver_remove('scale', 1)
    except Exception:
        pass
CUR = dict(s=1.0)


def set_stretch(s):
    s = float(s)
    if abs(s - CUR['s']) > 1e-9 or True:
        for n_ in STRETCH_BONES:
            pb[n_].scale = (1.0, s, 1.0)
        CUR['s'] = s



FILE = {}
for P in poses:
    if P.get('file_frame', P['scene_frame']) is None:
        FILE[P['id']] = None
        continue
    scn.frame_set(P.get('file_frame', P['scene_frame']))
    L.update()
    ch = L.get_channels()
    ch['dial'] = round(float(dial.eval_time), 4)
    ch['stretch'] = float(rig.get('ARM_STRETCH', 1.0))
    FILE[P['id']] = ch
for f_ in (str(opt['fix']).split(',') if opt.get('fix') else []):
    for k_, v_ in json.load(open(f_, encoding='utf-8')).items():
        if isinstance(v_, dict) and v_.get('resolved') and v_.get('channels') and k_ not in RESOLVE:
            FILE[k_] = dict(v_['channels'])
            print('V5S fixed neighbour %s taken from %s' % (k_, f_))
CUT = str(opt['cut']).split(',') if opt.get('cut') else []
rig.animation_data.action = None
dial.eval_time = 0.0
L.set_channels(dict(loc=(0, 0, 0), quat=(1, 0, 0, 0), pole=(0, 0, 0)))
N0 = V.measure()
N0_scr = {k: L.scr(N0[k]) for k in ('tip', 'guard', 'hand', 'pommel', 'wrist')}
IDLE = poses[0]
WGT = dict(guard=dict(read=1.0, est=0.4, low=0.15), hand=dict(read=0.5, est=0.2, low=0.1), wrist=dict(read=0.5, est=0.25, low=0.1),
           pommel=dict(read=0.8, est=0.4, low=0.15), tip=dict(read=0.6, est=0.25, low=0.08))
W_FORE = dict(read=0.02, est=0.01, low=0.004)
W_ANG, W_LEN, COMFORT, ARM_CLEAR = 0.16, 40.0, 3.0, 0.003
_rest = np.array([v.co[:] for v in S.ob.data.vertices])
_wr = np.array(rig.data.bones['Hand.R'].head_local)
NEAR_ARM = np.nonzero((~T.HAND_RIGID) & (np.linalg.norm(_rest - _wr, axis=1) < 0.22))[0]
_sih = {}


def sih_of(s):
    k = round(max(0.0, min(MAXDIAL, float(s))), 2)
    if k not in _sih:
        dial.eval_time = k
        L.update()
        _sih[k] = ((rig.matrix_world @ pb['Hand.R'].matrix).inverted() @ S.sword.matrix_world).copy()
    return k, _sih[k]


def set_params(p):
    k, M = sih_of(p[7])
    dial.eval_time = k
    L.apply(L.sword_matrix(p) @ M.inverted(), p[6])
    return k


def set_state(ch):
    set_stretch(ch.get('stretch', 1.0))
    dial.eval_time = ch.get('dial', 0.0)
    L.set_channels(ch)


def params_of_state():
    """the solver parameters of the pose that is evaluated now (inverse of c3_lib.sword_matrix + swivel + dial)."""
    m = V.measure()
    g = L.scr(m['guard'])
    z = m['axis']
    r = z.cross(Vector((0, 0, 1)))
    r = Vector((1, 0, 0)) if r.length < 1e-4 else r.normalized()
    u = r.cross(z)
    return [g[0], g[1], g[2], math.atan2(z.x, z.y), math.asin(max(-1.0, min(1.0, z.z))), math.atan2(m['edge'].dot(r), m['edge'].dot(u)), math.radians(m['swivel']), float(dial.eval_time)]


def arm_clear():
    co = S.eval_world()
    return float(S.sd_many(S.to_katana(co[NEAR_ARM]), 0.03).min())


def targets(P):
    t = {}
    if P.get('ref_off'):
        return t
    for k in ('tip', 'guard', 'pommel', 'hand', 'wrist'):
        v = P.get(k)
        if v and v[0] is not None:
            x, y, st = v
            if P.get('guard_relative_to_idle') and k in ('guard', 'hand'):
                x, y = N0_scr[k][0] + (x - IDLE[k][0]), N0_scr[k][1] + (y - IDLE[k][1])
            w = WGT[k][st] * float((P.get('target_w') or {}).get(k, 1.0))
            if w > 0:
                t[k] = (x, y, w)
    return t


def _wq(bone):
    return list((rig.matrix_world @ pb[bone].matrix).to_quaternion())


def state_of(m, s=0.0):
    return dict(twist=m['ang']['twist'], swivel=m['swivel'], elbow=m['ang']['elbow'], E=L.vec(m['elbow']), W=L.vec(m['wrist']),
                hq=list(m['Mh'].to_quaternion()), fq=_wq(A.FORE), uq=_wq(A.UPPER), dial=s, tip=L.vec(m['tip']),
                H=L.vec(m['hand']), mid=L.vec((m['guard'] + m['tip']) * 0.5))


def _qang(a, b):
    d = math.degrees(Quaternion(a).rotation_difference(Quaternion(b)).angle)
    return min(d, 360.0 - d)


def scr_ang_at(p, d):
    """screen direction (0 = right, 90 = up) of the world direction d seen at the world point p, or None."""
    a, b = L.scr(Vector(p)), L.scr(Vector(p) + Vector(d) * 0.02)
    if a is None or b is None:
        return None
    return V.scr_angle(a, b)


def edge_up(m):
    """v8_verify 'edge_scr': screen direction of the edge at the blade middle, from straight up, + = left."""
    s_ = scr_ang_at((m['guard'] + m['tip']) * 0.5, m['edge'])
    return None if s_ is None else V.ang_diff(s_, 90.0)


THUMB = Vector((1.0, 0.0, 0.0))


def turn_sense(a, b, steps=12):
    """(rotation component along the line of sight in deg, + = clockwise; thumb screen sweep in deg, - = clockwise) for hand states a -> b."""
    qa, qb = Quaternion(a['hq']), Quaternion(b['hq'])
    if qa.dot(qb) < 0:
        qb.negate()
    d = qb @ qa.inverted()
    ang = d.angle if d.angle <= math.pi else d.angle - 2.0 * math.pi
    ha, hb = Vector(a['H']), Vector(b['H'])
    los = ((ha + hb) * 0.5 - L.EYE).normalized()
    tot, prev = 0.0, None
    for j in range(steps + 1):
        t = j / steps
        s_ = scr_ang_at(ha.lerp(hb, t), qa.slerp(qb, t).to_matrix() @ THUMB)
        if prev is not None and s_ is not None:
            tot += V.ang_diff(s_, prev)
        prev = s_
    return math.degrees(ang) * float(d.axis.dot(los)), tot




def pair_cost(a, b, df):
    c = 0.006 * max(0.0, _qang(a['uq'], b['uq']) - min(35.0 * df, 90.0)) ** 2
    c += 0.006 * max(0.0, _qang(a['fq'], b['fq']) - min(45.0 * df, 100.0)) ** 2
    c += 0.004 * max(0.0, _qang(a['hq'], b['hq']) - min(70.0 * df, 150.0)) ** 2
    dE = (Vector(a['E']) - Vector(b['E'])).length
    dW = (Vector(a['W']) - Vector(b['W'])).length
    c += 2000.0 * max(0.0, dE - 0.7 * dW - 0.06) ** 2
    return c


def iso_len(a, b):
    return math.hypot((b[0] - a[0]) * 16.0, (b[1] - a[1]) * 9.0)


def cost(p, P, tg, nb=(), detail=False):
    set_stretch(P.get('stretch', 1.0))
    s_dial = set_params(p)
    m = V.measure()
    c = {}
    s = {k: L.scr(m[k]) for k in ('tip', 'guard', 'pommel', 'hand', 'wrist')}
    ro = bool(P.get('ref_off'))
    for k, (x, y, w) in tg.items():
        far = 400.0 + 0.3 * math.degrees((m[k] - L.EYE).angle(L.ray(x, y))) ** 2
        c['scr_' + k] = w * (far if s[k] is None else min(far, (s[k][0] - x) ** 2 + (s[k][1] - y) ** 2))
    if not ro:
        rb, bs = V.ref_blade(P), V.blade_scr(m)
        wa = float(P.get('blade_ang_w', 1.0))
        if rb and wa > 0:
            if bs is None:
                c['blade_ang'] = 300.0 * wa
            else:
                c['blade_ang'] = wa * W_ANG * V.ang_diff(V.scr_angle(bs[0], bs[1]), V.scr_angle(rb[0], rb[1])) ** 2
                if rb[2] == 'tip' and P.get('blade_len_w', 1.0) > 0:
                    c['blade_len'] = P.get('blade_len_w', 1.0) * W_LEN * (math.log(max(iso_len(bs[0], bs[1]), 1e-3) / max(iso_len(rb[0], rb[1]), 1e-3)) ** 2 if bs[2] == 1.0 else 4.0)
        if P.get('exit'):
            poly = L.blade_screen(m)
            c['exit'] = 200.0 if len(poly) < 2 else 0.3 * L.pt_polyline_dist(P['exit'], poly) ** 2
        if P['tip'][2] == 'off' and s['tip'] is not None:
            ins = min(s['tip'][0], 100 - s['tip'][0], s['tip'][1], 100 - s['tip'][1])
            if ins > -2:
                c['tip_inside'] = 0.5 * (ins + 2) ** 2
        if P.get('fore') and P.get('wrist'):
            fp = L.scr(m['wrist'] + (m['elbow'] - m['wrist']) * 0.5)
            c['fore'] = 20.0 if (fp is None or s['wrist'] is None) else W_FORE[P['fore'][2]] * V.ang_diff(V.scr_angle(fp, s['wrist']), V.scr_angle(P['fore'], P['wrist'])) ** 2
        dz = m['tip'].y - m['guard'].y
        dw = P.get('depth_w', 40.0)
        if P.get('depth') == 'away' and dz < 0.15:
            c['depth'] = dw * (0.15 - dz) ** 2
        if P.get('depth') == 'toward' and dz > -0.10:
            c['depth'] = dw * (dz + 0.10) ** 2
        if P.get('look'):
            r = V.flat_visibility(m)
            c['look'] = LOOKW * max(0.0, r - 0.3) ** 2 if P['look'] == 'thin' else LOOKW * max(0.0, 0.85 - r) ** 2
        if P.get('edge_scr'):
            ea = V.edge_scr_angle(m)
            c['edge_scr'] = 30.0 if ea is None else EDGEW * P['edge_scr'][1] * (V.ang_diff(ea, P['edge_scr'][0]) / 25.0) ** 2
        if P.get('flatN'):
            n = Vector(P['flatN'][:3])
            n = n - m['chord'] * n.dot(m['chord'])
            if n.length > 0.2:
                c['flatN'] = P['flatN'][3] * (math.degrees(m['flat'].angle(n.normalized())) / 20.0) ** 2
    if P.get('dir'):
        c['dir'] = P.get('dir_w', 0.5) * (math.degrees(m['chord'].angle(Vector(P['dir']).normalized())) / 15.0) ** 2
    if P.get('flat3d'):
        n_ = Vector(P['flat3d'][:3])
        n_ = n_ - m['chord'] * n_.dot(m['chord'])
        if n_.length > 0.2:
            c['flat3d'] = P['flat3d'][3] * (math.degrees(m['flat'].angle(n_.normalized())) / 20.0) ** 2
    ch_ = m['chord']
    if P.get('elev_t'):
        c['elev_t'] = P['elev_t'][1] * ((math.degrees(math.asin(max(-1.0, min(1.0, ch_.z)))) - P['elev_t'][0]) / 5.0) ** 2
    if P.get('head_t'):
        c['head_t'] = P['head_t'][1] * (V.ang_diff(math.degrees(math.atan2(ch_.x, ch_.y)), P['head_t'][0]) / 5.0) ** 2
    if P.get('edge3d'):
        e = Vector(P['edge3d'][:3])
        e = e - ch_ * e.dot(ch_)
        if e.length > 0.1:
            c['edge3d'] = P['edge3d'][3] * (math.degrees(m['edge'].angle(e.normalized())) / 15.0) ** 2
    if P.get('edge_scr_t'):
        ea_ = V.edge_scr_angle(m)
        c['edge_scr_t'] = 60.0 * P['edge_scr_t'][1] if ea_ is None else P['edge_scr_t'][1] * (V.ang_diff(ea_, P['edge_scr_t'][0]) / 15.0) ** 2
    if P.get('edge_scr_band'):
        ea_ = V.edge_scr_angle(m)
        cb_, hw_, wb_ = P['edge_scr_band']
        c['edge_scr_band'] = 60.0 * wb_ if ea_ is None else wb_ * (max(0.0, abs(V.ang_diff(ea_, cb_)) - hw_) / 10.0) ** 2
    if P.get('hand_near'):
        hn = P['hand_near']
        t_ = _qang(list(m['Mh'].to_quaternion()), hn[:4])
        if t_ > hn[4]:
            c['hand_near'] = hn[5] * ((t_ - hn[4]) / 15.0) ** 2
    if P.get('twist_min') and m['ang']['twist'] < P['twist_min'][0]:
        c['twist_min'] = P['twist_min'][1] * ((P['twist_min'][0] - m['ang']['twist']) / 10.0) ** 2
    if P.get('twist_max') and m['ang']['twist'] > P['twist_max'][0]:
        c['twist_max'] = P['twist_max'][1] * ((m['ang']['twist'] - P['twist_max'][0]) / 10.0) ** 2
    if P.get('edge_from'):
        v_ = m['tip'] - Vector(P['edge_from'][:3])
        v_ = v_ - ch_ * v_.dot(ch_)
        if v_.length > 1e-4:
            c['edge_from'] = P['edge_from'][3] * (math.degrees(m['edge'].angle(v_.normalized())) / 15.0) ** 2
    if P.get('scr_tilt'):
        if s['guard'] is None or s['tip'] is None:
            c['scr_tilt'] = 300.0
        else:
            c['scr_tilt'] = P['scr_tilt'][1] * ((V.ang_diff(V.scr_angle(s['guard'], s['tip']), 90.0) - P['scr_tilt'][0]) / 8.0) ** 2
    if P.get('tip_box'):
        x0, x1, y0, y1, wb = P['tip_box']
        c['tip_box'] = wb * (400.0 if s['tip'] is None else min(400.0, max(0.0, x0 - s['tip'][0], s['tip'][0] - x1) ** 2 + max(0.0, y0 - s['tip'][1], s['tip'][1] - y1) ** 2))
    if P.get('guard_box'):
        x0, x1, y0, y1, wb = P['guard_box']
        c['guard_box'] = wb * (400.0 if s['guard'] is None else min(400.0, max(0.0, x0 - s['guard'][0], s['guard'][0] - x1) ** 2 + max(0.0, y0 - s['guard'][1], s['guard'][1] - y1) ** 2))
    if P.get('tip_fwd_min'):
        d_ = P['tip_fwd_min'][0] - (m['tip'].y - L.EYE.y)
        if d_ > 0:
            c['tip_fwd_min'] = P['tip_fwd_min'][1] * (d_ / 0.05) ** 2
    if P.get('hand_w'):
        c['hand_w'] = P['hand_w'][3] * ((m['hand'] - Vector(P['hand_w'][:3])).length / 0.03) ** 2
    hd = m['hand'].y - L.EYE.y
    if P.get('depth_min') and hd < P['depth_min'][0]:
        c['depth_min'] = P['depth_min'][1] * ((P['depth_min'][0] - hd) / 0.03) ** 2
    a = m['ang']
    if P.get('dial_t'):
        c['dial_t'] = P['dial_t'][1] * ((s_dial - P['dial_t'][0]) / 0.25) ** 2
    if P.get('elbow_max') and a['elbow'] > P['elbow_max'][0]:
        c['elbow_max'] = P['elbow_max'][1] * ((a['elbow'] - P['elbow_max'][0]) / 10.0) ** 2
    c['comfort'] = COMFORT * P.get('comfort_w', 1.0) * ((3.0 * (a['flex'] / 15.0) ** 2 if P.get('wrist_straight') else 2.0 * (a['flex'] / 30.0) ** 2) + (max(0.0, a['dev'] - 25.0) / 8.0) ** 2
                                                         + (max(0.0, -10.0 - a['dev']) / 8.0) ** 2 + (max(0.0, abs(a['twist']) - 70.0) / 8.0) ** 2)
    c['gap'] = 0.05 * m['gap_mm'] + 0.2 * m['turn_deg']
    c['margin'] = sum(30.0 * (1.0 - v) ** 2 + (2000.0 * (0.5 - v) ** 2 if v < 0.5 else 0.0) for v in m['margin'].values() if v < 1.0)
    if a['elbow'] < 15.0:
        c['straight'] = 0.2 * (15.0 - a['elbow']) ** 2 + (30.0 * (6.0 - a['elbow']) ** 2 if a['elbow'] < 6.0 else 0.0)
    up = m['elbow'].z - L.S.z
    if up > 0.05:
        c['elbow_high'] = 2000.0 * (up - 0.05) ** 2
    if hd < 0.22:
        c['near'] = 3000.0 * (0.22 - hd) ** 2
    bc, who = L.body_clearance(m)
    if bc < 0.01:
        c['body'] = 2.0e5 * (0.01 - bc) ** 2
    c['dial'] = DIALW * s_dial ** 2
    if s_dial > 0.12:
        ac = arm_clear()
        if ac < ARM_CLEAR:
            c['arm_katana'] = 4.0 + 3.0e6 * (ARM_CLEAR - ac) ** 2
    st = state_of(m, s_dial)
    for other, df, *_ in nb:
        c['cont'] = c.get('cont', 0.0) + P.get('cont_w', 1.0) * pair_cost(st, other, df)
    prev = [o[0] for o in nb if len(o) > 2 and o[2] == 'prev']
    nxt = [o[0] for o in nb if len(o) > 2 and o[2] == 'next']
    if P.get('near_prev') and prev:
        t_ = max(_qang(st[k_], prev[0][k_]) for k_ in ('uq', 'fq', 'hq'))
        if t_ > P['near_prev'][0]:
            c['near_prev'] = P['near_prev'][1] * ((t_ - P['near_prev'][0]) / 15.0) ** 2
    if P.get('between') and prev and nxt:
        bal = pth = 0.0
        for k_ in ('uq', 'fq', 'hq'):
            ta, tb, tab = _qang(st[k_], prev[0][k_]), _qang(st[k_], nxt[0][k_]), _qang(prev[0][k_], nxt[0][k_])
            bal += ((ta - tb) / 15.0) ** 2
            pth += (max(0.0, ta + tb - tab) / 15.0) ** 2
        c['between'] = P['between'][0] * bal + P['between'][1] * pth
    if P.get('edge_up_max') or P.get('edge_up_t'):
        eu = edge_up(m)
        if P.get('edge_up_max'):
            c['edge_up_max'] = 60.0 * P['edge_up_max'][1] if eu is None else P['edge_up_max'][1] * (max(0.0, eu - P['edge_up_max'][0]) / 5.0) ** 2
        if P.get('edge_up_t'):
            c['edge_up_t'] = 60.0 * P['edge_up_t'][1] if eu is None else P['edge_up_t'][1] * (V.ang_diff(eu, P['edge_up_t'][0]) / 10.0) ** 2
    if P.get('edge_move_prev') and prev:
        v_ = Vector(st['mid']) - Vector(prev[0]['mid'])
        v_ = v_ - m['chord'] * v_.dot(m['chord'])
        if v_.length > 1e-4:
            e_ = math.degrees(m['edge'].angle(v_.normalized()))
            c['edge_move_prev'] = P['edge_move_prev'][1] * (max(0.0, e_ - P['edge_move_prev'][0]) / 10.0) ** 2
    if P.get('cw'):
        lm, sm, wc = P['cw']
        cc_ = 0.0
        for a_, b_ in ([(prev[0], st)] if prev else []) + ([(st, nxt[0])] if nxt else []):
            lo_, sw_ = turn_sense(a_, b_)
            cc_ += (max(0.0, lm - lo_) / 10.0) ** 2 + (max(0.0, sw_ - sm) / 20.0) ** 2
        c['cw'] = wc * cc_
    if P.get('thumb_scr_t'):
        ta_ = scr_ang_at(m['hand'], m['Mh'].to_3x3() @ THUMB)
        c['thumb_scr_t'] = 60.0 * P['thumb_scr_t'][1] if ta_ is None else P['thumb_scr_t'][1] * (V.ang_diff(ta_, P['thumb_scr_t'][0]) / 15.0) ** 2
    if P.get('margin_min'):
        mm_ = min(m['margin'].values())
        if mm_ < P['margin_min'][0]:
            c['margin_min'] = P['margin_min'][1] * ((P['margin_min'][0] - mm_) / 3.0) ** 2
    tot = sum(c.values())
    return (tot, c, m, s, st) if detail else tot


def _roots(G, r, length):
    a, b, cc = r.dot(r), -2 * r.dot(G - L.EYE), (G - L.EYE).length_squared - length ** 2
    disc = b * b - 4 * a * cc
    return [L.EYE + r * t for t in ((-b + sg * math.sqrt(max(disc, 0.0))) / (2 * a) for sg in (1, -1)) if t > 0.02]


ROLLS = np.linspace(-math.pi, math.pi, 8, endpoint=False)
SWIVS = np.radians(np.arange(-180.0, 180.0, 40.0))


def seeds(P, tg):
    out = []
    g = tg.get('guard')
    spots = []
    if g:
        spots = [(g[0], g[1], d) for d in np.linspace(0.2, 0.62, 8)]
    elif P.get('hand_w') or P.get('seed_hands'):
        for h in ([Vector(P['hand_w'][:3])] if P.get('hand_w') else []) + [Vector(x) for x in P.get('seed_hands', [])]:
            for dx in (-0.06, 0.0, 0.06):
                for dz in (-0.05, 0.0, 0.05):
                    for dy in (-0.05, 0.0, 0.04):
                        q = L.scr(h + Vector((dx, dy, dz)))
                        if q:
                            spots.append(q)
    else:
        spots = [(rng.uniform(10, 90), rng.uniform(40, 100), d) for d in np.linspace(0.25, 0.6, 8)]
    for gx, gy, d in spots:
        dirs = []
        if g and 'tip' in tg:
            G = L.EYE + L.ray(gx, gy) * d
            dirs += [(q - G).normalized() for q in _roots(G, L.ray(tg['tip'][0], tg['tip'][1]), L.CHORD_LEN)]
        if P.get('dir'):
            dirs.append(Vector(P['dir']).normalized())
        dirs += [Vector(x).normalized() for x in P.get('seed_dirs', [])]
        if P.get('elev_t'):
            for hd_ in ([P['head_t'][0]] if P.get('head_t') else [0.0, 12.0, 24.0, 36.0]):
                el, az = math.radians(P['elev_t'][0]), math.radians(hd_)
                dirs.append(Vector((math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el))))
        if not dirs:
            dirs = [Vector(rng.normal(size=3)).normalized() for _ in range(3)]
        for z in dirs:
            az, el = math.atan2(z.x, z.y), math.asin(max(-1.0, min(1.0, z.z)))
            for rho in ROLLS:
                for phi in SWIVS:
                    for sd in (0.0, 0.6, 1.0):
                        out.append(np.array([gx, gy, d, az, el, rho + rng.normal() * 0.15, phi + rng.normal() * 0.2, sd]))
    return out


STEP0 = np.array([2.0, 2.0, 0.03, math.radians(6), math.radians(6), math.radians(12), math.radians(12), 0.15])


def clampp(q):
    q[7] = max(0.0, min(MAXDIAL, q[7]))
    return q


def refine(p, P, tg, nb=(), rounds=8):
    best = clampp(np.array(p, dtype=float))
    cb = cost(best, P, tg, nb)
    step = STEP0.copy()
    for _ in range(rounds):
        improved, n = True, 0
        while improved and n < 6:
            improved = False
            n += 1
            for i in range(8):
                for sg in (1.0, -1.0):
                    q = best.copy()
                    q[i] += sg * step[i]
                    clampp(q)
                    c = cost(q, P, tg, nb)
                    if c < cb - 1e-9:
                        best, cb, improved = q, c, True
            for _k in range(14):
                q = clampp(best + rng.normal(size=8) * step * 0.7)
                c = cost(q, P, tg, nb)
                if c < cb - 1e-9:
                    best, cb, improved = q, c, True
        step *= 0.5
    best[7] = round(best[7], 2)
    return best, cost(best, P, tg, nb)


def distinct(p, others, tol=2.5):
    return all(np.linalg.norm((np.array(p) - np.array(o)) / STEP0) > tol for o in others)


def candidates(P, tg, extra=(), only=False, nb=()):
    sd = ([] if only else seeds(P, tg)) + [np.array(e, dtype=float) for e in extra]
    cs = sorted(((cost(p, P, tg, nb), j) for j, p in enumerate(sd)))
    top = [len(sd) - 1 - i for i in range(len(extra))]
    for c, j in cs:
        if distinct(sd[j], [sd[k] for k in top], 4.0):
            top.append(j)
        if len(top) >= 16 + len(extra):
            break
    out = []
    for j in top:
        p, c = refine(sd[j], P, tg, nb)
        if distinct(p, [o[0] for o in out], 3.0):
            out.append((p, c))
    out.sort(key=lambda x: x[1])
    res = []
    for p, c in [o for o in out if o[1] < out[0][1] + 80.0][:7]:
        tot, cd, m, s, st = cost(p, P, tg, nb, detail=True)
        res.append(dict(p=[float(x) for x in p], cost=float(tot), state=st))
    return res


def snap():
    Mh = (rig.matrix_world @ pb['Hand.R'].matrix).copy()
    pb[A.IK_HAND].matrix = Mh
    pb[A.IK_HAND].scale = (1, 1, 1)
    L.update()
    ch = L.get_channels()
    ch['dial'] = round(dial.eval_time, 4)
    ch['stretch'] = CUR['s']
    return ch


def describe(m):
    ch_, f = m['chord'], m['fore_dir']
    return dict(chord_head=math.degrees(math.atan2(ch_.x, ch_.y)), chord_elev=math.degrees(math.asin(max(-1, min(1, ch_.z)))),
                fore_head=math.degrees(math.atan2(f.x, f.y)), fore_elev=math.degrees(math.asin(max(-1, min(1, f.z)))))


def report(P, ch, tg, p=None, cd=None):
    set_state(ch)
    m = V.measure()
    k = T.collisions()
    s = {q: L.scr(m[q]) for q in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')}
    ea = V.edge_scr_angle(m)
    r = dict(id=P['id'], channels=ch, dial=ch.get('dial', 0.0), screen={q: (list(v) if v else None) for q, v in s.items()},
             world={q: L.vec(m[q]) for q in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')}, angles=m['ang'], margin=m['margin'], swivel=m['swivel'],
             gap_mm=m['gap_mm'], turn_deg=m['turn_deg'], chord=L.vec(m['chord']), edge=L.vec(m['edge']), flat=L.vec(m['flat']), blade_fore_deg=m['blade_fore_deg'],
             flat_visibility=V.flat_visibility(m), collisions=k, arm_katana_clear_mm=arm_clear() * 1000.0, hand_depth=m['hand'].y - L.EYE.y,
             edge_scr_angle=ea, edge_side_error=(V.ang_diff(ea, P['edge_scr'][0]) if (ea is not None and P.get('edge_scr')) else None),
             state=state_of(m, ch.get('dial', 0.0)), cost=cd, **describe(m))
    if p is not None:
        r['params'] = [float(x) for x in p]
    return r


t00 = time.time()
TG = {P['id']: targets(P) for P in poses}
extra = {}
for f in (opt['seed'].split(',') if opt.get('seed') else []):
    for k, v in json.load(open(f, encoding='utf-8')).items():
        if isinstance(v, dict) and v.get('params'):
            extra.setdefault(k, []).append((list(v['params']) + [0.0])[:8])
for f in (opt['seedch'].split(',') if opt.get('seedch') else []):
    for k, v in json.load(open(f, encoding='utf-8')).items():
        if isinstance(v, dict) and v.get('channels') and k in RESOLVE:
            set_state(v['channels'])
            q = params_of_state()
            extra.setdefault(k, []).append(q)
            for d_el in (opt.get('seed_el', '') and [float(x) for x in str(opt['seed_el']).split(',')] or []):
                q2 = list(q)
                q2[4] += math.radians(d_el)
                extra[k].append(q2)


def fixed_nb(i):
    """v09 option candnb=1: the neighbours of pose i that are NOT solved in this run, as fixed states, for the candidate search."""
    out = []
    for j, kind in ((i - 1, 'prev'), (i + 1, 'next')):
        if 0 <= j < len(poses) and poses[j]['id'] not in RESOLVE and FILE.get(poses[j]['id']) is not None:
            if (kind == 'prev' and poses[j]['id'] in CUT) or (kind == 'next' and poses[i]['id'] in CUT):
                continue
            ch_ = FILE[poses[j]['id']]
            set_state(ch_)
            out.append((state_of(V.measure(), ch_.get('dial', 0.0)), abs(poses[i]['scene_frame'] - poses[j]['scene_frame']), kind))
    return out


CAND = {}
for P in poses:
    pid = P['id']
    if pid not in RESOLVE:
        set_state(FILE[pid])
        CAND[pid] = [dict(p=None, ch=FILE[pid], cost=0.0, state=state_of(V.measure(), FILE[pid]['dial']))]
        continue
    t0 = time.time()
    CAND[pid] = candidates(P, TG[pid], extra.get(pid, ()), only=pid in SEEDONLY, nb=fixed_nb(poses.index(P)) if opt.get('candnb') else ())
    print('V4S cand %s: %d candidates (%.0fs)' % (pid, len(CAND[pid]), time.time() - t0))
    for c_ in CAND[pid]:
        tot_, cd_, m_, s_, st_ = cost(c_['p'], P, TG[pid], fixed_nb(poses.index(P)) if opt.get('candnb') else (), detail=True)
        d_ = describe(m_)
        print('V4S    cand %s cost %.1f dial %.2f | chord head %+.0f elev %+.0f | fore head %+.0f elev %+.0f | tw %+.0f fx %+.0f dv %+.0f el %.0f sw %+.0f | tip %s hand depth %.2f | %s' % (
            pid, tot_, c_['p'][7], d_['chord_head'], d_['chord_elev'], d_['fore_head'], d_['fore_elev'], m_['ang']['twist'], m_['ang']['flex'], m_['ang']['dev'], m_['ang']['elbow'], m_['swivel'],
            s_['tip'] and [round(x, 1) for x in s_['tip'][:2]], m_['hand'].y - L.EYE.y, {k: round(v, 1) for k, v in cd_.items() if v > 1.0}))
    sys.stdout.flush()
    with open(OUT.replace('.json', '_cands.json'), 'w', encoding='utf-8') as f:
        json.dump({k: v for k, v in CAND.items() if k in RESOLVE}, f, indent=1)

n = len(poses)
df = [poses[i + 1]['scene_frame'] - poses[i]['scene_frame'] for i in range(n - 1)]
best = [[c['cost'] for c in CAND[poses[0]['id']]]]
back = []
for i in range(1, n):
    cur, bk = [], []
    for c in CAND[poses[i]['id']]:
        opts = [best[-1][j] + (0.0 if poses[i - 1]['id'] in CUT else pair_cost(o['state'], c['state'], df[i - 1])) for j, o in enumerate(CAND[poses[i - 1]['id']])]
        j = int(np.argmin(opts))
        cur.append(opts[j] + c['cost'])
        bk.append(j)
    best.append(cur)
    back.append(bk)
idx = [int(np.argmin(best[-1]))]
for i in range(n - 2, -1, -1):
    idx.append(back[i][idx[-1]])
idx.reverse()
cur = [dict(CAND[poses[i]['id']][idx[i]]) for i in range(n)]
for sweep in range(SWEEPS):
    for i, P in enumerate(poses):
        if P['id'] not in RESOLVE:
            continue
        nb = []
        if i > 0 and poses[i - 1]['id'] not in CUT:
            nb.append((cur[i - 1]['state'], df[i - 1], 'prev'))
        if i < n - 1 and P['id'] not in CUT:
            nb.append((cur[i + 1]['state'], df[i], 'next'))
        tg = TG[P['id']]
        trial = [cur[i]['p']] + [c['p'] for c in CAND[P['id']]]
        sc = sorted(((cost(q, P, tg, nb), k) for k, q in enumerate(trial)))
        p, c = refine(trial[sc[0][1]], P, tg, nb, rounds=6)
        tot, cd, m, s, st = cost(p, P, tg, nb, detail=True)
        cur[i] = dict(p=[float(x) for x in p], cost=float(tot), state=st, cd={k: round(v, 3) for k, v in cd.items()})
    print('V4S sweep %d total %.1f' % (sweep, sum(c['cost'] for c in cur)))
    sys.stdout.flush()

res = {}
for i, P in enumerate(poses):
    tg = TG[P['id']]
    if P['id'] not in RESOLVE:
        res[P['id']] = report(P, cur[i]['ch'], tg)
        res[P['id']]['resolved'] = False
        continue
    set_stretch(P.get('stretch', 1.0))
    set_params(cur[i]['p'])
    ch = snap()
    r = report(P, ch, tg, cur[i]['p'], cur[i].get('cd'))
    r['resolved'] = True
    r['targets_used'] = {k: v for k, v in P.items() if k not in ('note',)}
    res[P['id']] = r
    a = r['angles']
    print('V4S %s cost %6.1f dial %.2f | guard %s tip %s | chord head %+.0f elev %+.0f | fore head %+.0f elev %+.0f | tw %+4.0f fx %+4.0f dv %+4.0f el %3.0f sw %+4.0f | margin %.1f | edge err %s | depth %.2f | coll %s | %s' % (
        P['id'], cur[i]['cost'], r['dial'], r['screen']['guard'] and [round(x, 1) for x in r['screen']['guard'][:2]], r['screen']['tip'] and [round(x, 1) for x in r['screen']['tip'][:2]],
        r['chord_head'], r['chord_elev'], r['fore_head'], r['fore_elev'], a['twist'], a['flex'], a['dev'], a['elbow'], r['swivel'], min(r['margin'].values()),
        None if r['edge_side_error'] is None else round(r['edge_side_error']), r['hand_depth'],
        [r['collisions'][k] for k in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')], {k: v for k, v in (cur[i].get('cd') or {}).items() if v > 0.5}))
for i, P in enumerate(poses):
    if P['id'] not in RESOLVE:
        continue
    st_ = res[P['id']]['state']
    set_state(res[P['id']]['channels'])
    m_ = V.measure()
    msg = 'V9S %s edge_up %s hand_scr %s thumb_scr %s' % (P['id'], None if edge_up(m_) is None else round(edge_up(m_), 1), [round(x, 1) for x in L.scr(m_['hand'])[:2]] if L.scr(m_['hand']) else None,
                                                  None if scr_ang_at(m_['hand'], m_['Mh'].to_3x3() @ THUMB) is None else round(scr_ang_at(m_['hand'], m_['Mh'].to_3x3() @ THUMB)))
    for j, kind in ((i - 1, 'from'), (i + 1, 'to')):
        if 0 <= j < len(poses):
            o_ = res[poses[j]['id']]['state']
            a_, b_ = (o_, st_) if kind == 'from' else (st_, o_)
            lo_, sw_ = turn_sense(a_, b_)
            msg += ' | %s %s: hand %.0f los %+.1f thumb sweep %+.0f' % (kind, poses[j]['id'], _qang(a_['hq'], b_['hq']), lo_, sw_)
            if kind == 'from':
                v_ = Vector(st_['mid']) - Vector(o_['mid'])
                v_ = v_ - m_['chord'] * v_.dot(m_['chord'])
                if v_.length > 1e-4:
                    msg += ' edge-move %.1f' % math.degrees(m_['edge'].angle(v_.normalized()))
    print(msg)
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print('V4S_DONE %.0fs dirty=%s (nothing saved)' % (time.time() - t00, bpy.data.is_dirty))
