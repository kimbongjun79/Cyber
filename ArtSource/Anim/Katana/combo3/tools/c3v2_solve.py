"""v02 key-pose solver for the 3-hit katana combo (read-only on RArm_SwordRig_v03.blend; never saves a .blend).

  blender -b --factory-startup --disable-autoexec <RArm_SwordRig_v03.blend> --python tools/c3v2_solve.py -- OUT.json [options] [POSE_ID ...]
options   nogrip           keep the approved grip everywhere (no socket change).  THIS IS HOW THE v02 FILE WAS SOLVED
          gripall          EXPERIMENT: let the katana tilt / roll in the hand in every pose (see the note below)
          maxtilt=N        cap of the grip tilt in degrees (default 15)       maxroll=N  cap of the grip roll (default 10)
          cands=FILE.json  reuse the candidate lists of an earlier run (skips stage 1)
          seed=A.json,...  add the poses of earlier results to the candidates
          sweeps=N         continuity refinement sweeps (default 3)
          lookw=N edgew=N  weights of the blade-facing terms (thin / flat visible; edge side).  Defaults 40 and 2
          shoulder=x,y,z   EXPERIMENT: what the poses would be if the shoulder sat x,y,z metres further right / forward / up
                           (done by moving the camera and the body proxies the other way; the rig itself is not changed)

What changed against v01 (c3_solve.py), following the review of the v01 sheets:
  priority 1  the BLADE LINE on screen (direction guard -> tip in degrees) with the guard / hand / wrist positions and the
              direction of the right forearm; which way the blade FACES (thin line or flat towards the camera, and on which side
              of the blade line the cutting edge is) and the flat normal (palm side) where it could be read
  priority 2  a natural wrist: penalty for flexion / extension, for deviation and forearm rotation near their ends, and for a
              straight arm.  P03 / P04 ask for a straight wrist
  priority 3  the sword-tip position (still a target, but it can no longer buy a wrong blade direction or a wrong hand)
  grip        the solver can let the katana tilt / roll in the hand (socket bone offset, with a penalty).  This was only used as an
              experiment: c3v2_grip.py shows that this low-poly hand stays clean only up to about +4 deg of tilt (beyond that the
              guard cuts the index finger / the fingers intersect), so the delivered poses keep the approved grip (nogrip)
  continuity  the poses are not solved one by one: stage 1 collects several different candidates per pose over the FULL elbow-swivel
              range, stage 2 picks one candidate per pose by dynamic programming over the whole sequence (turn of the upper arm, the
              forearm and the hand, and elbow travel between neighbours), stage 3 refines every pose with its neighbours in the cost
The rig evaluates every trial (IK + wrist limits) and the result is snapped to the hand the rig really reached (no IK gaps).
"""
import bpy, sys, os, json, math, time
import numpy as np
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c3v2_lib as V
L, A, T = V.L, V.A, V.T

args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
opt = {a.split('=')[0]: (a.split('=', 1)[1] if '=' in a else True) for a in args[1:] if '=' in a or a in ('nogrip', 'gripall')}
ONLY = [a for a in args[1:] if '=' not in a and a not in ('nogrip', 'gripall')]
NOGRIP = bool(opt.get('nogrip'))
MAXTILT, MAXROLL = math.radians(float(opt.get('maxtilt', 15))), math.radians(float(opt.get('maxroll', 10)))
SWEEPS = int(opt.get('sweeps', 3))
LOOKW, EDGEW = float(opt.get('lookw', 40.0)), float(opt.get('edgew', 2.0))      # weights of the blade-facing terms
rng = np.random.default_rng(20261112)
ref = V.load_ref()
poses = ref['poses']
if opt.get('shoulder'):          # experiment only: the shoulder moved by this vector (m) relative to the camera = camera and body proxies moved the other way
    sh_ = Vector([float(x) for x in opt['shoulder'].split(',')])
    L.EYE = L.EYE - sh_
    V.EYE = L.EYE
    for nm in ('HEAD_C', 'TORSO_A', 'TORSO_B', 'NECK_A', 'NECK_B'):
        setattr(L, nm, getattr(L, nm) - np.array(sh_))

V.set_channels(dict(loc=(0, 0, 0), quat=(1, 0, 0, 0), pole=(0, 0, 0)))
N0 = V.measure()
N0_scr = {k: L.scr(N0[k]) for k in ('tip', 'guard', 'hand', 'pommel', 'wrist')}
IDLE = poses[0]
WGT = dict(guard=dict(read=1.0, est=0.4, low=0.15), hand=dict(read=0.5, est=0.2, low=0.1), wrist=dict(read=0.5, est=0.25, low=0.1),
           pommel=dict(read=0.8, est=0.4, low=0.15), tip=dict(read=0.5, est=0.2, low=0.06))
W_FORE = dict(read=0.02, est=0.01, low=0.004)          # per degree^2 of the forearm screen direction
W_ANG = 0.16                                           # per degree^2 of the blade screen direction (5 deg = 2 %p of guard error)


def targets(P):
    t = {}
    for k in ('tip', 'guard', 'pommel', 'hand', 'wrist'):
        v = P.get(k)
        if v and v[0] is not None:
            x, y, st = v
            if P.get('guard_relative_to_idle') and k in ('guard', 'hand'):
                x, y = N0_scr[k][0] + (x - IDLE[k][0]), N0_scr[k][1] + (y - IDLE[k][1])
            t[k] = (x, y, WGT[k][st])
    return t


def _wq(bone):
    return list((L.rig.matrix_world @ L.pb[bone].matrix).to_quaternion())


def state_of(m):
    return dict(twist=m['ang']['twist'], swivel=m['swivel'], elbow=m['ang']['elbow'], E=L.vec(m['elbow']), W=L.vec(m['wrist']),
                hq=list(m['Mh'].to_quaternion()), fq=_wq(A.FORE), uq=_wq(A.UPPER))


def _qang(a, b):
    d = math.degrees(Quaternion(a).rotation_difference(Quaternion(b)).angle)
    return min(d, 360.0 - d)


def pair_cost(a, b, df):
    """continuity between two neighbouring poses (df = frames between them): how far the upper arm, the forearm (both including their
    roll, so an elbow that flips to the other side or a forearm that spins shows up even when the arm is almost straight) and the hand
    turn, and how far the elbow travels compared with the wrist."""
    c = 0.006 * max(0.0, _qang(a['uq'], b['uq']) - min(35.0 * df, 90.0)) ** 2
    c += 0.006 * max(0.0, _qang(a['fq'], b['fq']) - min(45.0 * df, 100.0)) ** 2
    c += 0.004 * max(0.0, _qang(a['hq'], b['hq']) - min(70.0 * df, 150.0)) ** 2
    dE = (Vector(a['E']) - Vector(b['E'])).length
    dW = (Vector(a['W']) - Vector(b['W'])).length
    c += 2000.0 * max(0.0, dE - 0.7 * dW - 0.06) ** 2
    return c


def cost(p, P, tg, nb=(), detail=False):
    V.set_params(p)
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
    if P.get('look'):                 # which way the blade FACES: seen as a thin line (edge-on) or with its flat towards the camera
        r = V.flat_visibility(m)
        c['look'] = LOOKW * max(0.0, r - 0.3) ** 2 if P['look'] == 'thin' else LOOKW * max(0.0, 0.85 - r) ** 2
    if P.get('edge_scr'):             # which side of the blade line the cutting edge is on (screen angle, weight)
        ea = V.edge_scr_angle(m)
        c['edge_scr'] = 30.0 if ea is None else EDGEW * P['edge_scr'][1] * (V.ang_diff(ea, P['edge_scr'][0]) / 25.0) ** 2
    if P.get('flatN'):
        n = Vector(P['flatN'][:3])
        n = n - m['chord'] * n.dot(m['chord'])
        if n.length > 0.2:
            c['flatN'] = P['flatN'][3] * (math.degrees(m['flat'].angle(n.normalized())) / 20.0) ** 2
    a = m['ang']
    c['comfort'] = (3.0 * (a['flex'] / 15.0) ** 2 if P.get('wrist_straight') else 2.0 * (a['flex'] / 30.0) ** 2) + (max(0.0, a['dev'] - 25.0) / 8.0) ** 2 + (max(0.0, -10.0 - a['dev']) / 8.0) ** 2 + (max(0.0, abs(a['twist']) - 70.0) / 8.0) ** 2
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
    if len(p) > 7:
        c['grip'] = (math.degrees(p[7]) / 8.0) ** 2 + (math.degrees(p[8]) / 6.0) ** 2
        over = max(0.0, abs(p[7]) - MAXTILT) + max(0.0, abs(p[8]) - MAXROLL)
        if over > 0:
            c['grip'] += 5000.0 * over ** 2 + 5.0
    st = state_of(m)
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
    for d in np.linspace(0.2, 0.62, 9):
        dirs = []
        if g:
            G = L.EYE + L.ray(g[0], g[1]) * d
            for key in ('tip',):
                if key in tg:
                    dirs += [(q - G).normalized() for q in _roots(G, L.ray(tg[key][0], tg[key][1]), L.CHORD_LEN)]
            for key in ('blade_to', 'exit'):
                if P.get(key):
                    r = L.ray(*P[key])
                    dirs += [((L.EYE + r * t) - G).normalized() for t in (0.12, 0.25, 0.45, 0.8, 1.3)]
            if 'pommel' in tg:
                dirs += [(G - q).normalized() for q in _roots(G, L.ray(tg['pommel'][0], tg['pommel'][1]), HL)]
        if P.get('dir'):
            dirs.append(Vector(P['dir']).normalized())
        dirs += [Vector(rng.normal(size=3)).normalized() for _ in range(2)]
        for z in dirs:
            az, el = math.atan2(z.x, z.y), math.asin(max(-1.0, min(1.0, z.z)))
            for rho in ROLLS:
                for phi in SWIVS:
                    if g:
                        gx, gy = g[0], g[1]
                    elif 'hand' in tg:
                        gx, gy = tg['hand'][0] + rng.normal() * 8.0, tg['hand'][1] + rng.normal() * 8.0
                    else:
                        gx, gy = rng.uniform(0, 100), rng.uniform(40, 110)
                    out.append(np.array([gx, gy, d, az, el, rho + rng.normal() * 0.15, phi + rng.normal() * 0.2, 0.0, 0.0]))
    return out


STEP0 = np.array([2.0, 2.0, 0.03, math.radians(6), math.radians(6), math.radians(12), math.radians(12), math.radians(4), math.radians(4)])


def refine(p, P, tg, nb=(), rounds=8):
    free = 9 if ((P.get('grip_free') or opt.get('gripall')) and not NOGRIP) else 7
    best = np.array(p, dtype=float)
    cb = cost(best, P, tg, nb)
    step = STEP0.copy()
    for _ in range(rounds):
        improved, n = True, 0
        while improved and n < 6:
            improved = False
            n += 1
            for i in range(free):
                for sg in (1.0, -1.0):
                    q = best.copy()
                    q[i] += sg * step[i]
                    c = cost(q, P, tg, nb)
                    if c < cb - 1e-9:
                        best, cb, improved = q, c, True
            for _k in range(14):
                q = best.copy()
                q[:free] += rng.normal(size=free) * step[:free] * 0.7
                c = cost(q, P, tg, nb)
                if c < cb - 1e-9:
                    best, cb, improved = q, c, True
        step *= 0.5
    return best, cb


def distinct(p, others, tol=2.5):
    return all(np.linalg.norm((np.array(p)[:7] - np.array(o)[:7]) / STEP0[:7]) > tol for o in others)


def candidates(P, tg, extra=()):
    sd = seeds(P, tg) + [np.array(e, dtype=float) for e in extra]
    cs = sorted(((cost(p, P, tg), j) for j, p in enumerate(sd)))
    top = []
    for c, j in cs:
        if distinct(sd[j], [sd[k] for k in top], 4.0):
            top.append(j)
        if len(top) >= 18:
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
    Mh = (L.rig.matrix_world @ L.pb['Hand.R'].matrix).copy()
    L.pb[A.IK_HAND].matrix = Mh
    L.pb[A.IK_HAND].scale = (1, 1, 1)
    L.update()
    return V.get_channels()


def report(P, ch, tg, p=None, cd=None):
    V.set_channels(ch)
    m = V.measure()
    st = T.state()
    k = T.collisions()
    bc, who = L.body_clearance(m)
    s = {q: L.scr(m[q]) for q in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')}
    rb, bs = V.ref_blade(P), V.blade_scr(m)
    r = dict(id=P['id'], channels=ch, screen={q: (list(v) if v else None) for q, v in s.items()},
             world={q: L.vec(m[q]) for q in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')},
             angles=m['ang'], margin=m['margin'], swivel=m['swivel'], reach=m['reach'], gap_mm=m['gap_mm'], turn_deg=m['turn_deg'],
             chord=L.vec(m['chord']), edge=L.vec(m['edge']), flat=L.vec(m['flat']), blade_fore_deg=m['blade_fore_deg'],
             grip_rot_deg=m['grip_rot_deg'], flat_visibility=V.flat_visibility(m), body_clear_m=bc, body_clear_part=who, collisions=k,
             blade_angle_rig=(V.scr_angle(bs[0], bs[1]) if bs else None), blade_angle_ref=(V.scr_angle(rb[0], rb[1]) if rb else None),
             state=state_of(m), cost=cd)
    if p is not None:
        r['params'] = [float(x) for x in p]
        r['grip_tilt_deg'], r['grip_roll_deg'] = math.degrees(p[7]), math.degrees(p[8])
    return r


t00 = time.time()
TG = {P['id']: targets(P) for P in poses}
FIX = dict(loc=[0, 0, 0], quat=[1, 0, 0, 0], pole=[0, 0, 0])
# ------------------------------------------------------------------------------------------------ stage 1: candidates
if opt.get('cands'):
    CAND = json.load(open(opt['cands'], encoding='utf-8'))
    for P in poses:                                   # states are measured again (the stored ones may come from an older run)
        for c_ in CAND.get(P['id'], []):
            if c_['p'] is not None:
                c_['cost'] = float(cost(c_['p'], P, targets(P)))
                c_['state'] = state_of(V.measure())
else:
    CAND = {}
extra = {}
for f in (opt['seed'].split(',') if opt.get('seed') else []):
    for k, v in json.load(open(f, encoding='utf-8')).items():
        if v.get('params'):
            extra.setdefault(k, []).append((v['params'] + [0.0, 0.0])[:9])
for P in poses:
    if P.get('fixed') == 'normal':
        V.set_channels(FIX)
        CAND[P['id']] = [dict(p=None, cost=0.0, state=state_of(V.measure()))]
        continue
    if P['id'] in CAND and not (ONLY and P['id'] in ONLY):
        continue
    t0 = time.time()
    CAND[P['id']] = candidates(P, TG[P['id']], extra.get(P['id'], ()))
    print('C3V2 cand %s: %d candidates, costs %s, swivel %s, twist %s (%.0fs)' % (
        P['id'], len(CAND[P['id']]), [round(c['cost'], 1) for c in CAND[P['id']]], [round(c['state']['swivel']) for c in CAND[P['id']]],
        [round(c['state']['twist']) for c in CAND[P['id']]], time.time() - t0))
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
print('C3V2 chain picks', {poses[i]['id']: idx[i] for i in range(n)}, 'total %.1f' % min(best[-1]))
cur = [CAND[poses[i]['id']][idx[i]] for i in range(n)]

# ------------------------------------------------------------------------------------------------ stage 3: refine with the neighbours in the cost
for sweep in range(SWEEPS):
    for i, P in enumerate(poses):
        if P.get('fixed') == 'normal':
            continue
        nb = []
        if i > 0:
            nb.append((cur[i - 1]['state'], df[i - 1]))
        if i < n - 1:
            nb.append((cur[i + 1]['state'], df[i]))
        tg = TG[P['id']]
        # every candidate of this pose is tried again against the present neighbours
        trial = [cur[i]['p']] + [c['p'] for c in CAND[P['id']]]
        sc = sorted(((cost(q, P, tg, nb), k) for k, q in enumerate(trial)))
        p, c = refine(trial[sc[0][1]], P, tg, nb, rounds=6)
        tot, cd, m, s, st = cost(p, P, tg, nb, detail=True)
        cur[i] = dict(p=[float(x) for x in p], cost=float(tot), state=st, cd={k: round(v, 3) for k, v in cd.items()})
    print('C3V2 sweep %d total %.1f' % (sweep, sum(c['cost'] for c in cur)))
    sys.stdout.flush()

# ------------------------------------------------------------------------------------------------ snap, report
res = {}
for i, P in enumerate(poses):
    tg = TG[P['id']]
    if P.get('fixed') == 'normal':
        res[P['id']] = report(P, FIX, tg)
        continue
    V.set_params(cur[i]['p'])
    ch = snap()
    r = report(P, ch, tg, cur[i]['p'], cur[i].get('cd'))
    res[P['id']] = r
    a = r['angles']
    print('C3V2 %s cost %6.1f | guard %s tip %s | blade ang ref %s rig %s | tw %+4.0f fx %+4.0f dv %+4.0f el %3.0f sw %+4.0f | margin %.1f | grip tilt %+.1f roll %+.1f | blade-forearm %3.0f | coll %s | %s' % (
        P['id'], cur[i]['cost'], r['screen']['guard'] and [round(x, 1) for x in r['screen']['guard'][:2]], r['screen']['tip'] and [round(x, 1) for x in r['screen']['tip'][:2]],
        None if r['blade_angle_ref'] is None else round(r['blade_angle_ref']), None if r['blade_angle_rig'] is None else round(r['blade_angle_rig']),
        a['twist'], a['flex'], a['dev'], a['elbow'], r['swivel'], min(r['margin'].values()), r['grip_tilt_deg'], r['grip_roll_deg'], r['blade_fore_deg'],
        [r['collisions'][k] for k in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')], {k: v for k, v in (cur[i].get('cd') or {}).items() if v > 0.5}))
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print('C3V2_DONE %.0fs dirty=%s' % (time.time() - t00, bpy.data.is_dirty))
