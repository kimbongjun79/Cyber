"""v03 pose search with the SLASH GRIP dial (read-only on the opened work file slashgrip/work/sl_rig_base*.blend; never saves a .blend).

  blender -b --factory-startup --disable-autoexec slashgrip/work/BASE.blend --python slashgrip/tools/sl_pose_solve.py -- OUT.json [options]
options   poses=P04,P05,..   poses that are solved again (default P04,P05,P06,P09,P10,P11); every other pose keeps its v02 keys
                             and the approved grip, and only takes part as a fixed neighbour
          seed=A.json,...    add the poses of earlier results (v02 params or v03 results) to the candidates
          cands=FILE.json    reuse the candidate lists of an earlier run
          sweeps=N           refinement sweeps with the neighbours in the cost (default 3)
          maxdial=X          cap of the dial (default 1)
          dialw=X            cost of using the slash grip: X * dial^2 (default 1.5)

Same method as tools/c3v2_solve.py (v02) with these differences:
  * one more parameter per pose: the SLASH GRIP dial value s (0 = approved grip, 1 = slash grip).  The katana is placed in the world as
    before (guard on screen, handle direction, roll) and the hand is put where the dial's grip puts it (the hand-katana relation is read
    from the rig itself for every dial value, quantised to 0.01)
  * priority 1  blade line on screen AND how far it lies forward: the screen length of guard -> tip against the reference (log ratio),
                with which way the blade faces / the edge side as in v02
    priority 2  guard / hand / wrist positions (as v02)
    priority 3  natural wrist (v02 terms x3)
    priority 4  sword tip (weights of v02 x1.2)
  * the katana handle may not touch the forearm: mesh distance of the wrist / forearm vertices to the katana >= 3 mm
The rig evaluates every trial (IK + wrist limits); results are snapped to the hand the rig really reached (no IK gaps).
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, json, math, time
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import sl_lib as S
L, A, T, V = S.L, S.A, S.T, S.V
rig, pb = S.rig, S.pb

args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
opt = {a.split('=')[0]: (a.split('=', 1)[1] if '=' in a else True) for a in args[1:]}
RESOLVE = str(opt.get('poses', 'P04,P05,P06,P09,P10,P11')).split(',')
SEEDONLY = str(opt.get('seedonly', '')).split(',') if opt.get('seedonly') else []     # poses whose candidates are ONLY the given seeds (a chosen solution family), refined
SWEEPS = int(opt.get('sweeps', 3))
MAXDIAL = float(opt.get('maxdial', 1.0))
DIALW = float(opt.get('dialw', 1.5))
LOOKW, EDGEW = 40.0, 2.0
rng = np.random.default_rng(20261112)
ref = json.load(open(opt['ref'] if opt.get('ref') else S.REF3, encoding='utf-8'))
poses = ref['poses']
scn = bpy.context.scene
dial = rig.constraints[S.DIAL_SLASH]

# ---------------------------------------------------------------- the v02 keys of every pose (read from the file), then the action is
# detached IN MEMORY so that trial poses are not overwritten by animation (nothing is saved)
V02 = {}
for P in poses:
    scn.frame_set(P['scene_frame'])
    L.update()
    V02[P['id']] = L.get_channels()
rig.animation_data.action = None
dial.eval_time = 0.0
L.set_channels(dict(loc=(0, 0, 0), quat=(1, 0, 0, 0), pole=(0, 0, 0)))
N0 = V.measure()
N0_scr = {k: L.scr(N0[k]) for k in ('tip', 'guard', 'hand', 'pommel', 'wrist')}
IDLE = poses[0]
print('SLP normal pose: tip %s guard %s' % ([round(x, 2) for x in N0_scr['tip'][:2]], [round(x, 2) for x in N0_scr['guard'][:2]]))

WGT = dict(guard=dict(read=1.0, est=0.4, low=0.15), hand=dict(read=0.5, est=0.2, low=0.1), wrist=dict(read=0.5, est=0.25, low=0.1),
           pommel=dict(read=0.8, est=0.4, low=0.15), tip=dict(read=0.6, est=0.25, low=0.08))
W_FORE = dict(read=0.02, est=0.01, low=0.004)
W_ANG = 0.16
W_LEN = 40.0
COMFORT = 3.0
ARM_CLEAR = 0.003

# wrist / forearm vertices that could meet the handle (not rigid with the hand), within 0.22 m of the wrist at rest
_rest = np.array([v.co[:] for v in S.ob.data.vertices])
_wr = np.array(rig.data.bones['Hand.R'].head_local)
NEAR_ARM = np.nonzero((~T.HAND_RIGID) & (np.linalg.norm(_rest - _wr, axis=1) < 0.22))[0]
print('SLP forearm / wrist vertices checked against the katana: %d' % len(NEAR_ARM))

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
    dial.eval_time = ch.get('dial', 0.0)
    L.set_channels(ch)


def arm_clear():
    co = S.eval_world()
    return float(S.sd_many(S.to_katana(co[NEAR_ARM]), 0.03).min())


def targets(P):
    t = {}
    for k in ('tip', 'guard', 'pommel', 'hand', 'wrist'):
        v = P.get(k)
        if v and v[0] is not None:
            x, y, st = v
            if P.get('guard_relative_to_idle') and k in ('guard', 'hand'):
                x, y = N0_scr[k][0] + (x - IDLE[k][0]), N0_scr[k][1] + (y - IDLE[k][1])
            t[k] = (x, y, WGT[k][st] * float((P.get('target_w') or {}).get(k, 1.0)))
    return t


def _wq(bone):
    return list((rig.matrix_world @ pb[bone].matrix).to_quaternion())


def state_of(m, s=0.0):
    return dict(twist=m['ang']['twist'], swivel=m['swivel'], elbow=m['ang']['elbow'], E=L.vec(m['elbow']), W=L.vec(m['wrist']),
                hq=list(m['Mh'].to_quaternion()), fq=_wq(A.FORE), uq=_wq(A.UPPER), dial=s)


def _qang(a, b):
    d = math.degrees(Quaternion(a).rotation_difference(Quaternion(b)).angle)
    return min(d, 360.0 - d)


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
    s_dial = set_params(p)
    m = V.measure()
    c = {}
    s = {k: L.scr(m[k]) for k in ('tip', 'guard', 'pommel', 'hand', 'wrist')}
    for k, (x, y, w) in tg.items():
        far = 400.0 + 0.3 * math.degrees((m[k] - L.EYE).angle(L.ray(x, y))) ** 2
        c['scr_' + k] = w * (far if s[k] is None else min(far, (s[k][0] - x) ** 2 + (s[k][1] - y) ** 2))
    rb = V.ref_blade(P)
    bs = V.blade_scr(m)
    if rb:
        if bs is None:
            c['blade_ang'] = 300.0
        else:
            c['blade_ang'] = W_ANG * V.ang_diff(V.scr_angle(bs[0], bs[1]), V.scr_angle(rb[0], rb[1])) ** 2
            if rb[2] == 'tip':                         # how far the blade lies forward: screen length against the reference
                if bs[2] == 1.0:
                    c['blade_len'] = W_LEN * math.log(max(iso_len(bs[0], bs[1]), 1e-3) / max(iso_len(rb[0], rb[1]), 1e-3)) ** 2
                else:
                    c['blade_len'] = W_LEN * 4.0
    if P.get('exit'):
        poly = L.blade_screen(m)
        c['exit'] = 200.0 if len(poly) < 2 else 0.3 * L.pt_polyline_dist(P['exit'], poly) ** 2
    if P['tip'][2] == 'off' and s['tip'] is not None:
        ins = min(s['tip'][0], 100 - s['tip'][0], s['tip'][1], 100 - s['tip'][1])
        if ins > -2:
            c['tip_inside'] = 0.5 * (ins + 2) ** 2
    if P.get('fore') and P.get('wrist'):
        fp = L.scr(m['wrist'] + (m['elbow'] - m['wrist']) * 0.5)
        if fp is None or s['wrist'] is None:
            c['fore'] = 20.0
        else:
            c['fore'] = W_FORE[P['fore'][2]] * V.ang_diff(V.scr_angle(fp, s['wrist']), V.scr_angle(P['fore'], P['wrist'])) ** 2
    dz = m['tip'].y - m['guard'].y
    dw = P.get('depth_w', 40.0)
    if P.get('depth') == 'away' and dz < 0.15:
        c['depth'] = dw * (0.15 - dz) ** 2
    if P.get('depth') == 'toward' and dz > -0.10:
        c['depth'] = dw * (dz + 0.10) ** 2
    if P.get('dir'):
        c['dir'] = P.get('dir_w', 0.5) * (math.degrees(m['chord'].angle(Vector(P['dir']).normalized())) / 15.0) ** 2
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
    a = m['ang']
    c['comfort'] = COMFORT * P.get('comfort_w', 1.0) * ((3.0 * (a['flex'] / 15.0) ** 2 if P.get('wrist_straight') else 2.0 * (a['flex'] / 30.0) ** 2) + (max(0.0, a['dev'] - 25.0) / 8.0) ** 2
                                                         + (max(0.0, -10.0 - a['dev']) / 8.0) ** 2 + (max(0.0, abs(a['twist']) - 70.0) / 8.0) ** 2)
    c['gap'] = 0.05 * m['gap_mm'] + 0.2 * m['turn_deg']
    c['margin'] = sum(30.0 * (1.0 - v) ** 2 + (2000.0 * (0.5 - v) ** 2 if v < 0.5 else 0.0) for v in m['margin'].values() if v < 1.0)
    if a['elbow'] < 15.0:
        c['straight'] = 0.2 * (15.0 - a['elbow']) ** 2 + (30.0 * (6.0 - a['elbow']) ** 2 if a['elbow'] < 6.0 else 0.0)
    up = m['elbow'].z - L.S.z
    if up > 0.05:
        c['elbow_high'] = 2000.0 * (up - 0.05) ** 2
    hd = m['hand'].y - L.EYE.y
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
    for other, df in nb:
        c['cont'] = c.get('cont', 0.0) + pair_cost(st, other, df)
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
    HL = (L.GUARD_L - L.POMMEL_L).length
    for d in np.linspace(0.2, 0.62, 8):
        dirs = []
        if g:
            G = L.EYE + L.ray(g[0], g[1]) * d
            if 'tip' in tg:
                dirs += [(q - G).normalized() for q in _roots(G, L.ray(tg['tip'][0], tg['tip'][1]), L.CHORD_LEN)]
            for key in ('blade_to', 'exit'):
                if P.get(key):
                    r = L.ray(*P[key])
                    dirs += [((L.EYE + r * t) - G).normalized() for t in (0.12, 0.25, 0.45, 0.8, 1.3)]
            if 'pommel' in tg:
                dirs += [(G - q).normalized() for q in _roots(G, L.ray(tg['pommel'][0], tg['pommel'][1]), HL)]
        if P.get('dir'):
            dirs.append(Vector(P['dir']).normalized())
        dirs += [Vector(rng.normal(size=3)).normalized() for _ in range(1)]
        for z in dirs:
            # handle axis from the wanted chord: the chord leans 5.8 deg from the axis; the search refines it
            az, el = math.atan2(z.x, z.y), math.asin(max(-1.0, min(1.0, z.z)))
            for rho in ROLLS:
                for phi in SWIVS:
                    for sd in (0.0, 0.6, 1.0):
                        if g:
                            gx, gy = g[0], g[1]
                        elif 'hand' in tg:
                            gx, gy = tg['hand'][0] + rng.normal() * 8.0, tg['hand'][1] + rng.normal() * 8.0
                        else:
                            gx, gy = rng.uniform(0, 100), rng.uniform(40, 110)
                        out.append(np.array([gx, gy, d, az, el, rho + rng.normal() * 0.15, phi + rng.normal() * 0.2, min(sd, MAXDIAL)]))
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
                q = best.copy()
                q += rng.normal(size=8) * step * 0.7
                clampp(q)
                c = cost(q, P, tg, nb)
                if c < cb - 1e-9:
                    best, cb, improved = q, c, True
        step *= 0.5
    best[7] = round(best[7], 2)
    return best, cost(best, P, tg, nb)


def distinct(p, others, tol=2.5):
    return all(np.linalg.norm((np.array(p) - np.array(o)) / STEP0) > tol for o in others)


def candidates(P, tg, extra=()):
    sd = seeds(P, tg) + [np.array(e, dtype=float) for e in extra]
    cs = sorted(((cost(p, P, tg), j) for j, p in enumerate(sd)))
    top = [len(sd) - 1 - i for i in range(len(extra))]           # the given seeds are always refined
    for c, j in cs:
        if distinct(sd[j], [sd[k] for k in top], 4.0):
            top.append(j)
        if len(top) >= 18 + len(extra):
            break
    out = []
    for j in top:
        p, c = refine(sd[j], P, tg)
        if distinct(p, [o[0] for o in out], 3.0):
            out.append((p, c))
    out.sort(key=lambda x: x[1])
    keep = [o for o in out if o[1] < out[0][1] + 80.0][:7]
    res = []
    for p, c in keep:
        tot, cd, m, s, st = cost(p, P, tg, detail=True)
        res.append(dict(p=[float(x) for x in p], cost=float(tot), state=st))
    return res


def snap():
    Mh = (rig.matrix_world @ pb['Hand.R'].matrix).copy()
    pb[A.IK_HAND].matrix = Mh
    pb[A.IK_HAND].scale = (1, 1, 1)
    L.update()
    ch = L.get_channels()
    ch['dial'] = round(dial.eval_time, 4)
    return ch


def report(P, ch, tg, p=None, cd=None):
    set_state(ch)
    m = V.measure()
    k = T.collisions()
    bc, who = L.body_clearance(m)
    s = {q: L.scr(m[q]) for q in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')}
    rb, bs = V.ref_blade(P), V.blade_scr(m)
    r = dict(id=P['id'], channels=ch, dial=ch.get('dial', 0.0), screen={q: (list(v) if v else None) for q, v in s.items()},
             world={q: L.vec(m[q]) for q in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')},
             angles=m['ang'], margin=m['margin'], swivel=m['swivel'], reach=m['reach'], gap_mm=m['gap_mm'], turn_deg=m['turn_deg'],
             chord=L.vec(m['chord']), edge=L.vec(m['edge']), flat=L.vec(m['flat']), blade_fore_deg=m['blade_fore_deg'],
             grip_rot_deg=m['grip_rot_deg'], flat_visibility=V.flat_visibility(m), body_clear_m=bc, body_clear_part=who, collisions=k,
             blade_angle_rig=(V.scr_angle(bs[0], bs[1]) if bs else None), blade_angle_ref=(V.scr_angle(rb[0], rb[1]) if rb else None),
             length_ratio=(iso_len(bs[0], bs[1]) / max(iso_len(rb[0], rb[1]), 1e-6) if (rb and bs and rb[2] == 'tip' and bs[2] == 1.0) else None),
             arm_katana_clear_mm=arm_clear() * 1000.0, state=state_of(m, ch.get('dial', 0.0)), cost=cd)
    if p is not None:
        r['params'] = [float(x) for x in p]
    return r


t00 = time.time()
TG = {P['id']: targets(P) for P in poses}
# ------------------------------------------------------------------------------------------------ stage 1: candidates
CAND = json.load(open(opt['cands'], encoding='utf-8')) if opt.get('cands') else {}
extra = {}
for f in (opt['seed'].split(',') if opt.get('seed') else []):
    for k, v in json.load(open(f, encoding='utf-8')).items():
        if isinstance(v, dict) and v.get('params'):
            q = list(v['params'])
            if len(q) == 9:                      # v02 format: (.., grip tilt rad, grip roll rad) -> dial from the tilt
                q = q[:7] + [max(0.0, min(MAXDIAL, math.degrees(q[7]) / 32.0))]
            extra.setdefault(k, []).append((q + [0.0])[:8])
        if isinstance(v, dict) and v.get('params_list'):
            for q in v['params_list']:
                extra.setdefault(k, []).append((list(q) + [0.0])[:8])
for P in poses:
    pid = P['id']
    if pid not in RESOLVE:
        ch = dict(V02[pid])
        ch['dial'] = 0.0
        set_state(ch)
        CAND[pid] = [dict(p=None, ch=ch, cost=0.0, state=state_of(V.measure(), 0.0))]
        continue
    if pid in CAND and CAND[pid] and CAND[pid][0].get('p') is not None:
        for c_ in CAND[pid]:
            c_['cost'] = float(cost(c_['p'], P, TG[pid]))
            c_['state'] = state_of(V.measure(), round(c_['p'][7], 2))
        continue
    t0 = time.time()
    if pid in SEEDONLY and extra.get(pid):
        CAND[pid] = []
        for e_ in extra[pid]:
            p_, c_ = refine(np.array(e_, dtype=float), P, TG[pid])
            tot_, cd_, m_, s_, st_ = cost(p_, P, TG[pid], detail=True)
            CAND[pid].append(dict(p=[float(x) for x in p_], cost=float(tot_), state=st_))
    else:
        CAND[pid] = candidates(P, TG[pid], extra.get(pid, ()))
    print('SLP cand %s: %d candidates, costs %s, dial %s, swivel %s, twist %s (%.0fs)' % (
        pid, len(CAND[pid]), [round(c['cost'], 1) for c in CAND[pid]], [round(c['p'][7], 2) for c in CAND[pid]], [round(c['state']['swivel']) for c in CAND[pid]],
        [round(c['state']['twist']) for c in CAND[pid]], time.time() - t0))
    for c_ in CAND[pid]:
        tot_, cd_, m_, s_, st_ = cost(c_['p'], P, TG[pid], detail=True)
        print('SLP    cand %s cost %.1f dial %.2f | chord head %+.0f elev %+.0f | fore head %+.0f elev %+.0f | tw %+.0f fx %+.0f dv %+.0f el %.0f sw %+.0f | tip %s | %s' % (
            pid, tot_, c_['p'][7], math.degrees(math.atan2(m_['chord'].x, m_['chord'].y)), math.degrees(math.asin(m_['chord'].z)),
            math.degrees(math.atan2(m_['fore_dir'].x, m_['fore_dir'].y)), math.degrees(math.asin(m_['fore_dir'].z)),
            m_['ang']['twist'], m_['ang']['flex'], m_['ang']['dev'], m_['ang']['elbow'], m_['swivel'], s_['tip'] and [round(x, 1) for x in s_['tip'][:2]],
            {k: round(v, 1) for k, v in cd_.items() if v > 1.0}))
    sys.stdout.flush()
    with open(OUT.replace('.json', '_cands.json'), 'w', encoding='utf-8') as f:
        json.dump(CAND, f, indent=1)

# ------------------------------------------------------------------------------------------------ stage 2: one chain through the candidates
n = len(poses)
df = [poses[i + 1]['scene_frame'] - poses[i]['scene_frame'] for i in range(n - 1)]
best = [[c['cost'] for c in CAND[poses[0]['id']]]]
back = []
for i in range(1, n):
    cur, bk = [], []
    for c in CAND[poses[i]['id']]:
        opts = [best[-1][j] + pair_cost(o['state'], c['state'], df[i - 1]) for j, o in enumerate(CAND[poses[i - 1]['id']])]
        j = int(np.argmin(opts))
        cur.append(opts[j] + c['cost'])
        bk.append(j)
    best.append(cur)
    back.append(bk)
idx = [int(np.argmin(best[-1]))]
for i in range(n - 2, -1, -1):
    idx.append(back[i][idx[-1]])
idx.reverse()
print('SLP chain picks', {poses[i]['id']: idx[i] for i in range(n) if poses[i]['id'] in RESOLVE}, 'total %.1f' % min(best[-1]))
cur = [dict(CAND[poses[i]['id']][idx[i]]) for i in range(n)]

# ------------------------------------------------------------------------------------------------ stage 3: refine with the neighbours in the cost
for sweep in range(SWEEPS):
    for i, P in enumerate(poses):
        if P['id'] not in RESOLVE:
            continue
        nb = []
        if i > 0:
            nb.append((cur[i - 1]['state'], df[i - 1]))
        if i < n - 1:
            nb.append((cur[i + 1]['state'], df[i]))
        tg = TG[P['id']]
        trial = [cur[i]['p']] + [c['p'] for c in CAND[P['id']]]
        sc = sorted(((cost(q, P, tg, nb), k) for k, q in enumerate(trial)))
        p, c = refine(trial[sc[0][1]], P, tg, nb, rounds=6)
        tot, cd, m, s, st = cost(p, P, tg, nb, detail=True)
        cur[i] = dict(p=[float(x) for x in p], cost=float(tot), state=st, cd={k: round(v, 3) for k, v in cd.items()})
    print('SLP sweep %d total %.1f' % (sweep, sum(c['cost'] for c in cur)))
    sys.stdout.flush()

# ------------------------------------------------------------------------------------------------ snap, report
res = {}
for i, P in enumerate(poses):
    tg = TG[P['id']]
    if P['id'] not in RESOLVE:
        res[P['id']] = report(P, cur[i]['ch'], tg)
        res[P['id']]['resolved'] = False
        continue
    set_params(cur[i]['p'])
    ch = snap()
    r = report(P, ch, tg, cur[i]['p'], cur[i].get('cd'))
    r['resolved'] = True
    res[P['id']] = r
    a = r['angles']
    print('SLP %s cost %6.1f dial %.2f | guard %s tip %s | blade ang ref %s rig %s len ratio %s | tw %+4.0f fx %+4.0f dv %+4.0f el %3.0f sw %+4.0f | margin %.1f | blade-forearm %3.0f | arm-katana %.1f mm | coll %s | %s' % (
        P['id'], cur[i]['cost'], r['dial'], r['screen']['guard'] and [round(x, 1) for x in r['screen']['guard'][:2]], r['screen']['tip'] and [round(x, 1) for x in r['screen']['tip'][:2]],
        None if r['blade_angle_ref'] is None else round(r['blade_angle_ref']), None if r['blade_angle_rig'] is None else round(r['blade_angle_rig']),
        None if r['length_ratio'] is None else round(r['length_ratio'], 2),
        a['twist'], a['flex'], a['dev'], a['elbow'], r['swivel'], min(r['margin'].values()), r['blade_fore_deg'], r['arm_katana_clear_mm'],
        [r['collisions'][k] for k in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')], {k: v for k, v in (cur[i].get('cd') or {}).items() if v > 0.5}))
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print('SLP_DONE %.0fs dirty=%s (nothing saved)' % (time.time() - t00, bpy.data.is_dirty))
