"""Key-pose solver for the 3-hit katana combo (read-only on RArm_SwordRig_v03.blend; never saves a .blend).

  blender -b --factory-startup --disable-autoexec <RArm_SwordRig_v03.blend> --python tools/c3_solve.py -- OUT.json [options] [POSE_ID ...]
options   exact            shortfall analysis instead of a pose (see below)
          grid             also seed every roll x swivel combination (slow, used to confirm that a miss is a real limit)
          prev=FILE.json   second pass: start from FILE's poses and prefer the elbow swivel between the neighbours' swivels
          seed=A.json,B.json  add the poses of earlier results to the start points      rng=N  another random stream
          tipw=N           multiply the sword-tip weight (default 1)   guardw=N  multiply the guard / hand / pommel weights

Normal mode.  For each reference pose (ref/ref_readings.json: screen positions of sword tip / guard / pommel / right hand read
off the reference frames, plus the hints written there) it searches the 7 numbers
    guard screen x, y | guard depth | katana axis heading, elevation | roll of the edge about the axis | elbow swivel
puts the IK_Hand.R target where the approved grip needs it and IK_ElbowPole.R at that swivel, lets the RIG evaluate (IK and
wrist limits: what is measured is what the rig really does) and minimises
    screen error (percent points) of the points that could be read
  + penalties: joint-limit margin under 1 deg (steep under 0.5 deg), arm straighter than 8 deg, elbow above the shoulder, hand closer than 0.25 m
    to the eye, body proxies, mesh / katana intersections
  + weak hints: blade depth sign, blade and edge direction, elbow swivel.
The winner is snapped: the IK target is moved onto the hand the rig actually reached, so the keyed pose has zero IK gaps.
Nothing is forced: where the rig cannot reach a reference position the remaining screen error is what gets reported.

exact mode.  The REQUESTED katana (before the rig's limits) is held on the reference screen points and the search minimises
what the rig then fails to follow: IK turn gap (deg) and reach gap (mm).  The result is the shortfall of the rig for that
reference pose, with the wrist angles the request would need.
"""
import bpy, sys, os, json, math, time
import numpy as np
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c3_lib as L
A, T = L.A, L.T

args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
opt = {a.split('=')[0]: (a.split('=', 1)[1] if '=' in a else True) for a in args[1:] if '=' in a or a in ('exact', 'grid')}
ONLY = [a for a in args[1:] if '=' not in a and a not in ('exact', 'grid')]
EXACT, GRID, PREV = bool(opt.get('exact')), bool(opt.get('grid')), opt.get('prev')
TIPW, GUARDW = float(opt.get('tipw', 1.0)), float(opt.get('guardw', 1.0))
rng = np.random.default_rng(20261111 + int(opt.get('rng', 0)))
SEEDS = [json.load(open(f, encoding='utf-8')) for f in opt['seed'].split(',')] if opt.get('seed') else []
ref = L.load_ref()
prev = json.load(open(PREV, encoding='utf-8')) if PREV else None

L.set_channels(dict(loc=(0, 0, 0), quat=(1, 0, 0, 0), pole=(0, 0, 0)))
N0 = L.measure()
N0_scr = {k: L.scr(N0[k]) for k in ('tip', 'guard', 'hand', 'pommel', 'wrist')}
IDLE = ref['poses'][0]
W_STATUS = dict(tip=dict(read=3.0 * TIPW, est=1.5 * TIPW), guard=dict(read=0.4 * GUARDW, est=0.2 * GUARDW),
                pommel=dict(read=0.3 * GUARDW, est=0.1 * GUARDW), hand=dict(read=0.2 * GUARDW, est=0.1 * GUARDW), elbow=dict(est=0.03))
PTS = ('tip', 'guard', 'pommel', 'hand', 'elbow')


def targets(P):
    """screen targets (percent) with weights for a reference pose."""
    t = {}
    for k in PTS:
        v = P.get(k)
        if v and v[0] is not None:
            x, y, st = v
            if P.get('guard_relative_to_idle') and k in ('guard', 'hand'):
                x, y = N0_scr[k][0] + (x - IDLE[k][0]), N0_scr[k][1] + (y - IDLE[k][1])
            t[k] = (x, y, W_STATUS[k][st])
    return t


def scr_terms(c, pts, P, tg, Ms):
    """screen-space terms for the world points `pts` of a katana at world matrix Ms."""
    s = {k: (L.scr(pts[k]) if k in pts else None) for k in PTS}
    for k, (x, y, w) in tg.items():
        if k not in pts:
            continue
        # far off (or behind the camera) the percent error is replaced by the angle between the two view rays, so the search still has a slope
        far = 400.0 + 0.3 * math.degrees((pts[k] - L.EYE).angle(L.ray(x, y))) ** 2
        c['scr_' + k] = w * (far if s[k] is None else min(far, (s[k][0] - x) ** 2 + (s[k][1] - y) ** 2))
    if P.get('exit'):
        poly = L.blade_screen(dict(Ms=Ms))
        c['exit'] = 400.0 if len(poly) < 2 else 0.5 * L.pt_polyline_dist(P['exit'], poly) ** 2
    if P['tip'][2] in ('off', 'none') and s['tip'] is not None:          # the tip must be outside the frame
        ins = min(s['tip'][0], 100 - s['tip'][0], s['tip'][1], 100 - s['tip'][1])
        if ins > -2:
            c['tip_inside'] = (ins + 2) ** 2
    dz = pts['tip'].y - pts['guard'].y
    if P.get('depth') == 'away' and dz < 0.15:
        c['depth'] = 40.0 * (0.15 - dz) ** 2
    if P.get('depth') == 'toward' and dz > -0.10:
        c['depth'] = 40.0 * (dz + 0.10) ** 2
    chord = (pts['tip'] - pts['guard']).normalized()
    if P.get('dir'):
        c['dir'] = 0.5 * (math.degrees(chord.angle(Vector(P['dir']).normalized())) / 15.0) ** 2
    if P.get('edge'):
        e = Vector(P['edge'])
        e = e - chord * e.dot(chord)
        if e.length > 0.2:
            edge = (Ms.to_3x3() @ Vector((0, -1, 0))).normalized()
            c['edge'] = P.get('edge_w', 0.3) * (math.degrees(edge.angle(e.normalized())) / 20.0) ** 2
    return s


def cost(p, P, tg, detail=False, coll=False):
    L.set_params(p)
    m = L.measure()
    c = {}
    if EXACT:
        Ms = L.sword_matrix(p)
        pts = dict(tip=Ms @ L.TIP_L, guard=Ms @ L.GUARD_L, pommel=Ms @ L.POMMEL_L, hand=(Ms @ L.SIH_INV) @ L.HC_LOCAL)
        tgx = {k: (x, y, w * 20.0) for k, (x, y, w) in tg.items() if k != 'elbow'}
        s = scr_terms(c, pts, P, tgx, Ms)
        c['gap'] = 1.0 * m['turn_deg'] + 0.2 * m['gap_mm']
    else:
        pts = {k: m[k] for k in PTS}
        s = scr_terms(c, pts, P, tg, m['Ms'])
        # the request may overshoot what the rig can do (the rig clamps, and the pose is snapped afterwards): only a mild pull back
        c['gap'] = 0.05 * m['gap_mm'] + 0.2 * m['turn_deg']
        c['margin'] = sum(30.0 * (1.0 - v) ** 2 + (2000.0 * (0.5 - v) ** 2 if v < 0.5 else 0.0) for v in m['margin'].values() if v < 1.0)
        if m['ang']['elbow'] < 8.0:
            c['straight'] = 5.0 * (8.0 - m['ang']['elbow']) ** 2 + (30.0 * (6.0 - m['ang']['elbow']) ** 2 if m['ang']['elbow'] < 6.0 else 0.0)
    up = m['elbow'].z - L.S.z
    if up > 0.03:
        c['elbow_high'] = 3000.0 * (up - 0.03) ** 2
    hd = m['hand'].y - L.EYE.y
    if hd < 0.25:
        c['near'] = 3000.0 * (0.25 - hd) ** 2
    bc, who = L.body_clearance(m)
    if bc < 0.01:
        c['body'] = 2.0e5 * (0.01 - bc) ** 2
    c['swivel'] = P.get('_swivel_w', 0.0005) * (m['swivel'] - P.get('_swivel_pref', 75.0)) ** 2
    if coll:
        k = T.collisions()
        n = k['self_all'] + k['arm_vs_hand'] + k['mesh_vs_sword'] + k['arm_vs_sword']
        if n:
            c['collide'] = 5.0 + 2.0 * n
    tot = sum(c.values())
    return (tot, c, m, s) if detail else tot


def _roots(G, r, length):
    """points on the view ray r (from the eye) at `length` from G: |EYE + t r - G| = length."""
    a, b, cc = r.dot(r), -2 * r.dot(G - L.EYE), (G - L.EYE).length_squared - length ** 2
    disc = b * b - 4 * a * cc
    return [L.EYE + r * t for t in ((-b + sg * math.sqrt(max(disc, 0.0))) / (2 * a) for sg in (1, -1)) if t > 0.02]


def seeds(P, tg):
    out = []
    g = tg.get('guard')
    for d in np.linspace(0.16, 0.62, 12):
        dirs = []
        if g:
            G = L.EYE + L.ray(g[0], g[1]) * d
            if 'tip' in tg:
                dirs += [(q - G).normalized() for q in _roots(G, L.ray(tg['tip'][0], tg['tip'][1]), L.CHORD_LEN)]
            elif P.get('exit'):
                r = L.ray(*P['exit'])
                dirs += [((L.EYE + r * t) - G).normalized() for t in (0.15, 0.3, 0.5, 0.8, 1.2)]
            if 'pommel' in tg:
                dirs += [(G - q).normalized() for q in _roots(G, L.ray(tg['pommel'][0], tg['pommel'][1]), (L.GUARD_L - L.POMMEL_L).length)]
        if P.get('dir'):
            dirs.append(Vector(P['dir']).normalized())
        dirs += [Vector(rng.normal(size=3)).normalized() for _ in range(4)]
        for z in dirs:
            az, el = math.atan2(z.x, z.y), math.asin(max(-1.0, min(1.0, z.z)))
            if g and GRID:           # exhaustive: every roll x swivel for this guard depth and blade direction
                for rho in np.linspace(-math.pi, math.pi, 30, endpoint=False):
                    for phi in np.radians(np.arange(0.0, 181.0, 12.0)):
                        out.append(np.array([g[0], g[1], d, az, el, rho, phi]))
            for _ in range(18):
                if g:
                    gx, gy = g[0] + rng.normal() * 2.0, g[1] + rng.normal() * 2.0
                elif 'hand' in tg:
                    gx, gy = tg['hand'][0] + rng.normal() * 8.0, tg['hand'][1] + rng.normal() * 8.0
                else:
                    gx, gy = rng.uniform(0, 100), rng.uniform(40, 110)
                out.append(np.array([gx, gy, d, az + rng.normal() * 0.12, el + rng.normal() * 0.12, rng.uniform(-math.pi, math.pi),
                                     rng.uniform(math.radians(10), math.radians(165))]))
    return out


STEP0 = np.array([2.0, 2.0, 0.03, math.radians(6), math.radians(6), math.radians(12), math.radians(12)])


def refine(p, P, tg, rounds=9, coll=False):
    best, cb = np.array(p, dtype=float), cost(p, P, tg, coll=coll)
    step = STEP0.copy()
    for _ in range(rounds):
        improved = True
        n = 0
        while improved and n < 6:
            improved = False
            n += 1
            for i in range(7):
                for sg in (1.0, -1.0):
                    q = best.copy()
                    q[i] += sg * step[i]
                    c = cost(q, P, tg, coll=coll)
                    if c < cb - 1e-9:
                        best, cb, improved = q, c, True
            for _k in range(14):
                q = best + rng.normal(size=7) * step * 0.7
                c = cost(q, P, tg, coll=coll)
                if c < cb - 1e-9:
                    best, cb, improved = q, c, True
        step *= 0.5
    return best, cb


def snap():
    """move the IK target onto the hand the rig reached (zero reach / turn gap) and return the keyed channels."""
    Mh = (L.rig.matrix_world @ L.pb['Hand.R'].matrix).copy()
    L.pb[A.IK_HAND].matrix = Mh
    L.pb[A.IK_HAND].scale = (1, 1, 1)
    L.update()
    return L.get_channels()


def report(P, ch, tg, c=None):
    L.set_channels(ch)
    m = L.measure()
    st = T.state()
    k = T.collisions()
    bc, who = L.body_clearance(m)
    s = {q: L.scr(m[q]) for q in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')}
    return dict(id=P['id'], channels=ch, screen={q: (list(v) if v else None) for q, v in s.items()},
                world={q: L.vec(m[q]) for q in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')},
                angles=m['ang'], margin=m['margin'], swivel=m['swivel'], reach=m['reach'], gap_mm=m['gap_mm'], turn_deg=m['turn_deg'],
                readout_gap_mm=st['readout_gap_mm'], readout_turn_deg=st['readout_turn_deg'],
                chord=L.vec(m['chord']), edge=L.vec(m['edge']), axis=L.vec(m['axis']), body_clear_m=bc, body_clear_part=who,
                collisions=k, targets={q: list(v) for q, v in tg.items()}, cost=c)


def report_exact(P, p, tg, cd):
    L.set_params(p)
    m = L.measure()
    Ms = L.sword_matrix(p)
    req = dict(tip=Ms @ L.TIP_L, guard=Ms @ L.GUARD_L, pommel=Ms @ L.POMMEL_L, hand=(Ms @ L.SIH_INV) @ L.HC_LOCAL)
    tw, fx, dv, _ = T.st_angles(T.wrist_local(A.WRIST_AIM))          # the wrist the request asks for (before the limits)
    rq = dict(twist=tw, flex=fx, dev=dv)
    over = {k: max(0.0, L.LIMS[k][0] - v, v - L.LIMS[k][1]) for k, v in rq.items()}
    return dict(id=P['id'], params=[float(x) for x in p], turn_gap_deg=m['turn_deg'], reach_gap_mm=m['gap_mm'],
                requested_wrist=rq, over_limit_deg=over, achieved_wrist=m['ang'], swivel=m['swivel'], reach_request_m=((Ms @ L.SIH_INV).translation - L.S).length,
                request_screen={q: (list(L.scr(v)) if L.scr(v) else None) for q, v in req.items()},
                achieved_screen={q: (list(L.scr(m[q])) if L.scr(m[q]) else None) for q in ('tip', 'guard', 'pommel', 'hand')},
                targets={q: list(v) for q, v in tg.items()}, cost={k: round(v, 4) for k, v in cd.items()})


res = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) and ONLY else {}
poses = ref['poses']
for i, P in enumerate(poses):
    if ONLY and P['id'] not in ONLY:
        continue
    t0 = time.time()
    tg = targets(P)
    if P.get('fixed') == 'normal':
        if not EXACT:
            res[P['id']] = report(P, dict(loc=[0, 0, 0], quat=[1, 0, 0, 0], pole=[0, 0, 0]), tg)
            print('C3SOLVE %s fixed normal' % P['id'])
        continue
    if prev:                         # second pass: prefer the elbow swivel between the neighbours' first-pass swivels
        nb = [prev[q['id']]['swivel'] for q in (poses[i - 1], poses[i + 1]) if q['id'] in prev]
        P['_swivel_pref'], P['_swivel_w'] = float(np.mean(nb)), 0.003
    sd = seeds(P, tg)
    for q in SEEDS + ([prev] if prev else []):          # earlier results join the start points and are re-scored with this cost
        if P['id'] in q and q[P['id']].get('params'):
            sd.append(np.array(q[P['id']]['params']))
    cs = sorted(((cost(p, P, tg), j) for j, p in enumerate(sd)))
    top = []
    for c, j in cs:                  # distinct starts
        if all(np.linalg.norm((sd[j] - sd[k]) / STEP0) > 2.5 for k in top):
            top.append(j)
        if len(top) >= 14:
            break
    cand = sorted((refine(sd[j], P, tg) for j in top), key=lambda x: x[1])
    if EXACT:
        p, c = cand[0]
        tot, cd, m, s = cost(p, P, tg, detail=True)
        r = report_exact(P, p, tg, cd)
        res[P['id']] = r
        print('C3EXACT %s turn gap %.1f deg  reach gap %.1f mm | request wrist tw %.0f fx %.0f dv %.0f over %s | screen residual %.2f' % (
            P['id'], r['turn_gap_deg'], r['reach_gap_mm'], r['requested_wrist']['twist'], r['requested_wrist']['flex'], r['requested_wrist']['dev'],
            {k: round(v, 1) for k, v in r['over_limit_deg'].items() if v > 0.05}, sum(v for k, v in cd.items() if k.startswith('scr_') or k in ('exit', 'tip_inside')) / 20.0))
    else:
        best = None
        for p, c in cand[:6]:
            tot, cd, m, s = cost(p, P, tg, detail=True, coll=True)
            if 'collide' not in cd:
                best = (p, tot, cd)
                break
        if best is None:             # every candidate intersects: refine the best one with the intersection test in the loop
            p, c = refine(cand[0][0], P, tg, rounds=6, coll=True)
            tot, cd, m, s = cost(p, P, tg, detail=True, coll=True)
            best = (p, tot, cd)
        p, tot, cd = best
        L.set_params(p)
        ch = snap()
        r = report(P, ch, tg, {k: round(v, 4) for k, v in cd.items()})
        r['params'] = [float(x) for x in p]
        r['n_seeds'], r['seconds'] = len(sd), time.time() - t0
        res[P['id']] = r
        print('C3SOLVE %s cost %.2f %s | tip %s guard %s | gap %.3f mm %.3f deg | margins %s | swivel %.0f | body %.3f %s | coll %s | %.0fs' % (
            P['id'], tot, {k: round(v, 2) for k, v in cd.items() if v > 0.01}, r['screen']['tip'] and [round(x, 1) for x in r['screen']['tip'][:2]],
            r['screen']['guard'] and [round(x, 1) for x in r['screen']['guard'][:2]], r['gap_mm'], r['turn_deg'],
            {k: round(v, 1) for k, v in r['margin'].items()}, r['swivel'], r['body_clear_m'], r['body_clear_part'],
            [r['collisions'][k] for k in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')], time.time() - t0))
    sys.stdout.flush()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print('C3SOLVE_DONE dirty=%s' % bpy.data.is_dirty)
