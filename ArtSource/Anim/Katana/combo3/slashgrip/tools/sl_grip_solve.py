"""Solve the SLASH GRIP: where the katana sits in the hand and how every finger joint wraps it, for a list of dial values.
Read-only on the opened .blend (Combo3_keyposes_v02.blend); never saves a .blend.

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v02.blend --python slashgrip/tools/sl_grip_solve.py -- OUT.json [options]
options   tilt=DEG          grip tilt of the full slash grip (dial 1); the approved grip is 0
          keys=0.25,0.5,..  dial values to solve (the last one should be 1)
          sp=MM,MM,..       candidates: shift of the handle line across the palm, + = towards the finger tips / little-finger side
          slide=MM,MM,..    candidates: katana moved along its axis towards the tip (hand further from the guard)
          roll=DEG,..  pitch=DEG,..   candidates (default 0)
          start=FILE.json   start the finger search from an earlier result (same keys)
          quick             fewer Nelder-Mead starts (for the placement scan)

Model.  The dial value s scales the grip parameters linearly (tilt, roll, pitch, slide, shift); the lift off the palm (sz) is found
per key so that the rigid palm (shape key FG_GripConform muted = the state the slash dial uses, see sl_build.py) clears the handle by
PALM_GAP.  Finger joints are ABSOLUTE angles (the SG close constraints are muted while solving): MCP flex x + spread z (ZYX), PIP x,
DIP x; thumb CMC xyz, MCP x, IP x.  One finger at a time (Middle, Ring, Index, Pinky, Thumb) with Nelder-Mead on
    contact      every phalanx should just touch the katana (two-sided distance, target TOUCH); distal / middle weigh more than
                 proximal; no phalanx may be closer than MIN_CLEAR (hard penalty)
    guard        every finger vertex at least GUARD_CLEAR from the guard
    neighbours   pure finger vertices at least MIN_SPACING from the neighbouring finger
    hand         no new self intersections (finger / palm / thumb)
    shape        DIP ~ 0.65 PIP, small spread, joint limits, small change from the previous key
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math, json, time
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree
import sl_lib as S
L, A, T, V = S.L, S.A, S.T, S.V
pb, rig, ob = S.pb, S.rig, S.ob

args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
opt = {a.split('=')[0]: (a.split('=', 1)[1] if '=' in a else True) for a in args[1:]}
TILT = float(opt.get('tilt', 30.0))
KEYS = [float(x) for x in str(opt.get('keys', '0.25,0.5,0.75,1')).split(',')]
C_SP = [float(x) for x in str(opt.get('sp', '0')).split(',')]
C_SLIDE = [float(x) for x in str(opt.get('slide', '0')).split(',')]
C_ROLL = [float(x) for x in str(opt.get('roll', '0')).split(',')]
C_PITCH = [float(x) for x in str(opt.get('pitch', '0')).split(',')]
QUICK = bool(opt.get('quick'))
START = json.load(open(opt['start'], encoding='utf-8')) if opt.get('start') else None

TOUCH = 0.00015            # contact target (m): surfaces just touching        (dial 1; see clear_for)
MIN_CLEAR = 0.00006
W_PREV = 4e-4              # weight of staying near the previous key / the interpolation target (per degree^2)
LOCAL = False              # True: one local search from the given start only (dense in-between keys)


def clear_for(s):
    """clearances of the dense keys (option 'fill' / 'repair'): at least 0.25 mm to the katana (target 0.35 mm), 0.4 mm between fingers and
    between thumb and fingers - a little air so that the linear blend between keys and the float rounding of the stored keys do not turn
    a grazing contact into an intersection (a 0.06 - 0.09 mm contact showed 4 triangle hits in some arm poses and none in others).
    The first multi-start search of the slash grip (no 'fill' / 'repair') uses touching values (0.06 / 0.15 / 0.25 mm); the delivered
    dial-1 key is that result re-solved with these clearances ('repair=1')."""
    global TOUCH, MIN_CLEAR, MIN_SPACING, TF_CLEAR
    TOUCH, MIN_CLEAR, MIN_SPACING, TF_CLEAR = (0.00035, 0.00025, 0.0004, 0.0004) if LOCAL else (0.00015, 0.00006, 0.00025, 0.00025)


PALM_GAP = 0.00012
GUARD_CLEAR = 0.0015
MIN_SPACING = 0.00025
TF_CLEAR = 0.00025         # thumb <-> finger surfaces, both directions, every vertex
LIMITS = [(0.0, 105.0), (-18.0, 18.0), (0.0, 112.0), (0.0, 85.0)]           # MCP x, MCP z, PIP, DIP
THUMB_LIM = [(-20, 70), (-40, 40), (-50, 50), (-10, 80), (-10, 80)]
NEIGHBOUR = {'Middle': None, 'Ring': 'Middle', 'Index': 'Middle', 'Pinky': 'Ring'}
W_PH = {'Index': (0.15, 1.0, 1.0), 'Middle': (0.3, 1.0, 1.0), 'Ring': (0.1, 0.5, 1.0), 'Pinky': (0.1, 0.5, 1.0)}
MCP_ZYX = ('Index_1_MCP.R', 'Middle_1_MCP.R', 'Ring_1_MCP.R', 'Pinky_1_MCP.R')

scn = bpy.context.scene
scn.frame_set(0)
kb_rel = S.ensure_release_key()          # in memory only: the palm state the slash dial uses (FG_GripConform palm wrap released)
RELEASE_END = float(opt.get('release_end', min(KEYS)))

# approved absolute joint angles (degrees) = SG_GripClose at its last key
act = bpy.data.actions['SG_GripClose']
APPROVED = {}
for fc in (fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves):
    b = fc.data_path.split('"')[1]
    APPROVED.setdefault(b, [0.0, 0.0, 0.0])[fc.array_index] = math.degrees(fc.keyframe_points[-1].co[1])
for b in S.FINGER_BONES:
    assert pb[b].rotation_mode == ('ZYX' if b in MCP_ZYX else 'XYZ'), (b, pb[b].rotation_mode)


def mute_close(m):
    for b in S.FINGER_BONES:
        pb[b].constraints['SG close (driven by GRIP CLOSE)'].mute = m


def set_abs(pose):
    for b, r in pose.items():
        pb[b].rotation_euler = [math.radians(a) for a in r]


# katana samples near the hand, hand triangles and the two-sided contact measurements: sl_meas.py
import sl_meas as M
HTRIS, HTRI_GROUP, PURE, FIN_GROUPS = M.HTRIS, M.HTRI_GROUP, M.PURE, M.FIN_GROUPS
print('SLG katana near samples %d, hand tris %d' % (len(M.NEAR), len(HTRIS)))
fr = M.Frame()


def nelder_mead(f, x0, scale, iters=220, tol=1e-7):
    n = len(x0)
    pts = [np.array(x0, float)]
    for i in range(n):
        p = np.array(x0, float)
        p[i] += scale[i]
        pts.append(p)
    vals = [f(p) for p in pts]
    for _ in range(iters):
        order = np.argsort(vals)
        pts = [pts[i] for i in order]
        vals = [vals[i] for i in order]
        if abs(vals[-1] - vals[0]) < tol:
            break
        c = np.mean(pts[:-1], axis=0)
        xr = c + (c - pts[-1])
        fr_ = f(xr)
        if fr_ < vals[0]:
            xe = c + 2 * (c - pts[-1])
            fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr_ else (xr, fr_)
        elif fr_ < vals[-2]:
            pts[-1], vals[-1] = xr, fr_
        else:
            xc = c + 0.5 * (pts[-1] - c)
            fc = f(xc)
            if fc < vals[-1]:
                pts[-1], vals[-1] = xc, fc
            else:
                for i in range(1, len(pts)):
                    pts[i] = pts[0] + 0.5 * (pts[i] - pts[0])
                    vals[i] = f(pts[i])
    i = int(np.argmin(vals))
    return pts[i], vals[i]


def finger_pose(bones, a):
    return {bones[0]: (a[0], 0.0, a[1]), bones[1]: (a[2], 0.0, 0.0), bones[2]: (a[3], 0.0, 0.0)}


def huber(x_mm, k=1.0):
    ax = abs(x_mm)
    return ax * ax if ax <= k else k * (2 * ax - k)


def spacing(finger, nb):
    out = []
    for lvl in range(3):
        a = fr.surface_sd(PURE[S.FINGERS[finger][lvl]], set(S.FINGERS[nb]))
        b = fr.surface_sd(PURE[S.FINGERS[nb][lvl]], set(S.FINGERS[finger]))
        out.append(float(min(a.min(), b.min())))
    return out


def finger_cost(finger, a, prev=None, report=False):
    bones = S.FINGERS[finger]
    cost = sum(max(0, lo - v) ** 2 + max(0, v - hi) ** 2 for v, (lo, hi) in zip(a, LIMITS)) * 10.0
    set_abs(finger_pose(bones, a))
    fr.eval()
    deep = []
    # the finger against the palm and the thumb base (signed distance of its pure distal / middle vertices)
    pal = float(fr.surface_sd(np.concatenate([PURE[bones[1]], PURE[bones[2]]]), {'Hand.R', 'Thumb_1_CMC.R'}).min())
    tip_pal = float(fr.surface_sd(PURE[bones[2]], {'Hand.R', 'Thumb_1_CMC.R'}).min())
    for i, (b, w) in enumerate(zip(bones, W_PH[finger])):
        d = fr.deepest(b)
        deep.append(d)
        rest = min(d, tip_pal) if i == 2 else d          # a finger tip that cannot reach the handle closes onto the palm instead of floating
        cost += w * huber((rest - TOUCH) * 1000.0) + 4000.0 * max(0.0, (MIN_CLEAR - d) * 1000.0) ** 2
        cost += 400.0 * float(np.sum(np.maximum(0, (GUARD_CLEAR - fr.guard(b)) * 1000.0) ** 2))
    sp = None
    nb = NEIGHBOUR[finger]
    if nb:
        sp = spacing(finger, nb)
        for lvl, s in enumerate(sp):
            if lvl > 0:
                cost += 2000.0 * max(0.0, (MIN_SPACING - s) * 1000.0) ** 2
                cost += 0.05 * min((s * 1000.0 - 0.6) ** 2, 9.0) + 0.03 * max(0.0, s * 1000.0 - 3.0) ** 2
    cost += 2000.0 * max(0.0, (0.0002 - pal) * 1000.0) ** 2
    sx = fr.selfx(set(bones))
    cost += 25.0 * sx + 5.0 * fr.tri_hits(set(bones))
    if LOCAL:
        # margin against grazing self contacts (finger / neighbour finger / palm): also clean half a degree more / less bent
        for dq in (0.6, -0.6):
            set_abs(finger_pose(bones, (a[0] + dq, a[1], a[2] + dq, a[3] + dq)))
            fr.eval()
            cost += 25.0 * fr.selfx(set(bones))
        set_abs(finger_pose(bones, a))
        fr.eval()
    cost += 1e-2 * (a[3] - 0.6 * a[2]) ** 2 + 1.5e-2 * a[1] ** 2
    if prev is not None:
        cost += W_PREV * float(np.sum((np.array(a) - np.array(prev)) ** 2))
    if report:
        return cost, deep, sp, sx, pal
    return cost


def solve_finger(finger, start, prev=None):
    g = list(start)
    starts = [g, (g[0] - 12, g[1], g[2] + 6, g[3]), (g[0] + 8, g[1], g[2] - 10, g[3] + 5)]
    if LOCAL:
        starts = [g]
    elif not QUICK:
        starts += [(g[0] - 25, g[1], g[2] + 10, g[3] + 10), (g[0] + 4, g[1] + 6, g[2], g[3]), (g[0] + 4, g[1] - 6, g[2], g[3]), (max(g[0] - 40, 5), g[1], 100, 45),
                   (100, 0, 95, 55), (88, 0, 102, 60)]
    best = None
    for st in starts:
        x, v = nelder_mead(lambda a: finger_cost(finger, a, prev), st, (3, 2, 3, 3) if LOCAL else (7, 4, 8, 8), iters=160 if (QUICK or LOCAL) else 260)
        if best is None or v < best[1]:
            best = (x, v)
    x = [float(q) for q in best[0]]
    c, deep, sp, sx, pal = finger_cost(finger, x, prev, report=True)
    return x, dict(cost=float(c), deepest_mm=[round(d * 1000, 3) for d in deep], spacing_mm=sp and [round(s * 1000, 2) for s in sp], selfx=sx, palm_mm=round(pal * 1000, 2))


def thumb_pose(p):
    tb = S.FINGERS['Thumb']
    return {tb[0]: (p[0], p[1], p[2]), tb[1]: (p[3], 0.0, 0.0), tb[2]: (p[4], 0.0, 0.0)}


def thumb_cost(p, prev=None, report=False):
    tb = S.FINGERS['Thumb']
    set_abs(thumb_pose(p))
    fr.eval()
    c = 10.0 * sum(max(0, lo - v) ** 2 + max(0, v - hi) ** 2 for v, (lo, hi) in zip(p, THUMB_LIM))
    deep = [fr.deepest(b) for b in tb]
    for b, d in zip(tb, deep):
        c += 4000.0 * max(0.0, (MIN_CLEAR - d) * 1000.0) ** 2
        c += 400.0 * float(np.sum(np.maximum(0, (GUARD_CLEAR - fr.guard(b)) * 1000.0) ** 2))
    thumb_v = np.concatenate([S.IDX[b] for b in tb[1:]])
    fing_v = np.concatenate([PURE['Index_1_MCP.R']] + [S.IDX[b] for b in FIN_GROUPS[1:6]])     # index + middle finger vertices (index base: pure only, the web is shared skin)
    dv = fr.surface_sd(thumb_v, set(FIN_GROUPS))                                   # thumb vertices -> finger surfaces
    dr = fr.surface_sd(fing_v, {tb[1], tb[2]})                                     # index / middle vertices -> thumb surface
    tf = min(float(dv.min()), float(dr.min()))
    c += 4000.0 * max(0.0, (TF_CLEAR - tf) * 1000.0) ** 2
    tipf = float(fr.surface_sd(PURE[tb[2]], set(FIN_GROUPS)).min())
    rest = min(deep[2], tipf)                           # the distal pad rests on the katana or on a finger
    c += 1.0 * huber((rest - max(TOUCH, TF_CLEAR + 0.00005)) * 1000.0)
    c += 0.3 * huber((min(deep[1], float(fr.surface_sd(PURE[tb[1]], set(FIN_GROUPS)).min())) - max(TOUCH, TF_CLEAR + 0.00005)) * 1000.0)
    sx = fr.selfx({tb[0], tb[1], tb[2]})
    c += 25.0 * sx + 5.0 * fr.tri_hits({tb[0], tb[1], tb[2]})
    if LOCAL:
        # margin against a grazing fold: the thumb must also be free of self intersections half a degree more / less bent
        # (a key that only just clears flips with the float rounding of the stored keys)
        for dq in (0.6, -0.6):
            set_abs(thumb_pose((p[0], p[1], p[2], p[3] + dq, p[4] + dq)))
            fr.eval()
            c += 25.0 * fr.selfx({tb[0], tb[1], tb[2]})
        set_abs(thumb_pose(p))
        fr.eval()
    c += 2e-3 * (p[4] - 35.0) ** 2 + 5e-4 * (p[3] - 45.0) ** 2 + 2e-4 * ((p[0] - APPROVED[tb[0]][0]) ** 2 + (p[1] - APPROVED[tb[0]][1]) ** 2 + (p[2] - APPROVED[tb[0]][2]) ** 2)
    if prev is not None:
        c += W_PREV * float(np.sum((np.array(p) - np.array(prev)) ** 2))
    if report:
        return c, dict(deepest_mm=[round(d * 1000, 3) for d in deep], thumb_vs_fingers_mm=round(tf * 1000, 2), tip_rest_mm=round(rest * 1000, 2), selfx=sx)
    return c


def solve_thumb(start, prev=None):
    g = list(start)
    starts = [g, (g[0], g[1] + 8, g[2], g[3] - 8, g[4]), (g[0] + 6, g[1], g[2] - 8, g[3], g[4] - 8)]
    if LOCAL:
        starts = [g]
    elif not QUICK:
        starts += [(g[0] - 6, g[1] - 8, g[2] + 8, g[3] + 6, g[4]), (g[0], g[1], g[2], 30, 30), (g[0] + 10, g[1] + 10, g[2] + 10, g[3] - 15, 25)]
    best = None
    for st in starts:
        x, v = nelder_mead(lambda a: thumb_cost(a, prev), st, (3, 3, 3, 3, 3) if LOCAL else (7, 7, 7, 8, 8), iters=200 if (QUICK or LOCAL) else 320)
        if best is None or v < best[1]:
            best = (x, v)
    x = [float(q) for q in best[0]]
    c, rep = thumb_cost(x, prev, report=True)
    rep['cost'] = float(c)
    return x, rep


def approved_abs():
    return {b: tuple(APPROVED[b]) for b in S.FINGER_BONES}


def vec_of(pose, finger):
    bones = S.FINGERS[finger]
    if finger == 'Thumb':
        return [pose[bones[0]][0], pose[bones[0]][1], pose[bones[0]][2], pose[bones[1]][0], pose[bones[2]][0]]
    return [pose[bones[0]][0], pose[bones[0]][2], pose[bones[1]][0], pose[bones[2]][0]]


def open_hand_pose(base, amount=1.0):
    """fingers lifted off the handle (for the palm-only clearance search)."""
    p = dict(base)
    for f in ('Index', 'Middle', 'Ring', 'Pinky'):
        b = S.FINGERS[f]
        p[b[0]] = (max(base[b[0]][0] - 45.0 * amount, 0.0), 0.0, base[b[0]][2])
        p[b[1]] = (max(base[b[1]][0] - 30.0 * amount, 0.0), 0.0, 0.0)
    tb = S.FINGERS['Thumb']
    p[tb[0]] = (base[tb[0]][0], base[tb[0]][1] + 25.0 * amount, base[tb[0]][2])
    p[tb[1]] = (base[tb[1]][0] - 35.0 * amount, 0.0, 0.0)
    return p


def grip_at(s, place, sz):
    th = math.radians(74.0 - TILT * s)             # handle axis from the finger axis at this dial value
    nx, ny = -math.cos(th), math.sin(th)           # normal of the handle line in the palm plane (towards finger tips / little-finger side)
    sp = place['sp'] * s
    return dict(tilt=math.radians(TILT * s), roll=math.radians(place['roll'] * s), pitch=math.radians(place['pitch'] * s), slide=place['slide'] * s,
                sx=sp * nx, sy=sp * ny, sz=sz)


def palm_clear():
    fr.eval()
    return fr.deepest('Hand.R')


def find_lift(s, place):
    """smallest lift off the palm (m) at which the rigid palm + thumb base clear the handle by PALM_GAP (fingers opened)."""
    lo, hi = 0.0, 0.008
    S.set_socket(grip_at(s, place, lo))
    c0 = palm_clear()
    if opt.get('diag'):
        idx = S.IDX['Hand.R']
        sdv = S.sd_many(fr.ck[idx], 0.03)
        Mi = np.array((rig.matrix_world @ pb['Hand.R'].matrix).inverted())
        hl = fr.co[idx] @ Mi[:3, :3].T + Mi[:3, 3]
        for j in np.argsort(sdv)[:8]:
            print('SLG     lift diag s %.2f: palm vert %d hand-space mm (%.1f, %.1f, %.1f) sd %.2f mm' % (s, idx[j], hl[j][0] * 1000, hl[j][1] * 1000, hl[j][2] * 1000, sdv[j] * 1000))
    if c0 >= PALM_GAP:
        return 0.0
    S.set_socket(grip_at(s, place, hi))
    if palm_clear() < PALM_GAP:
        return hi
    for _ in range(12):
        mid = 0.5 * (lo + hi)
        S.set_socket(grip_at(s, place, mid))
        if palm_clear() >= PALM_GAP:
            hi = mid
        else:
            lo = mid
    return hi


def solve_key(s, place, start_pose, prev_pose=None, log=True):
    clear_for(s)
    kb_rel.value = min(1.0, s / RELEASE_END)
    set_abs(open_hand_pose(approved_abs()))
    sz = find_lift(s, place)
    g = grip_at(s, place, sz)
    S.set_socket(g)
    pose = dict(start_pose)
    # global search: everything a little open, then finger by finger.  Local correction (dense keys): every finger stays at the target while
    # the others are corrected (opening the thumb from a slash-grip target pushes its base into the index finger)
    set_abs(pose if LOCAL else open_hand_pose(pose, 0.6))
    rep = {}
    for f in ('Middle', 'Ring', 'Index', 'Pinky'):
        x, r = solve_finger(f, vec_of(start_pose, f), None if prev_pose is None else vec_of(prev_pose, f))
        pose.update(finger_pose(S.FINGERS[f], x))
        set_abs(pose_subset(pose, f))
        rep[f] = r
        if log:
            print('SLG   s %.2f %-6s MCP %6.1f (z %+5.1f) PIP %6.1f DIP %5.1f | %s' % (s, f, x[0], x[1], x[2], x[3], r))
            sys.stdout.flush()
    x, r = solve_thumb(vec_of(start_pose, 'Thumb'), None if prev_pose is None else vec_of(prev_pose, 'Thumb'))
    pose.update(thumb_pose(x))
    rep['Thumb'] = r
    if log:
        print('SLG   s %.2f Thumb  CMC (%.1f %.1f %.1f) MCP %.1f IP %.1f | %s' % (s, x[0], x[1], x[2], x[3], x[4], r))
    set_abs(pose)
    fr.eval()
    ho = S.hand_sword_overlaps(fr.ck)
    so = S.self_overlaps(fr.co)
    sdv = S.sd_many(fr.ck[np.nonzero(S.HAND_V)[0]])
    hit_regions = {}
    for ti, _ in ho:
        hit_regions[S.TRI_GROUP[ti]] = hit_regions.get(S.TRI_GROUP[ti], 0) + 1
    tot = dict(cost=sum(v['cost'] for v in rep.values()), lift_mm=sz * 1000, mesh_vs_sword=len(ho), self=len(so), min_hand_sd_mm=float(sdv.min()) * 1000,
               palm_mm=fr.deepest('Hand.R') * 1000, thumb_base_mm=fr.deepest('Thumb_1_CMC.R') * 1000,
               guard_min_mm=float(S.guard_dist(fr.ck[np.nonzero(S.HAND_V)[0]]).min()) * 1000, hit_regions=hit_regions)
    if log and ho:
        print('SLG   s %.2f katana/mesh triangle hits by bone group: %s' % (s, hit_regions))
    return dict(s=s, grip=g, pose={b: list(v) for b, v in pose.items()}, report=rep, total=tot)


def pose_subset(pose, finger):
    return {b: pose[b] for b in S.FINGERS[finger]}


# ================================================================ run
kb_rel.value = 1.0
mute_close(True)
set_abs(approved_abs())
S.set_socket(S.G0)
fr.eval()
base = dict(palm=fr.deepest('Hand.R') * 1000, deepest={b: round(fr.deepest(b) * 1000, 3) for b in S.FINGER_BONES}, mesh_vs_sword=len(S.hand_sword_overlaps(fr.ck)), self=len(S.self_overlaps(fr.co)))
print('SLG approved grip with the palm wrap released (SL_ReleasePalmWrap 1): palm %.3f mm, phalanx depths %s, tri hits %d, self %d' % (base['palm'], base['deepest'], base['mesh_vs_sword'], base['self']))
t00 = time.time()
results = []
if opt.get('repair'):
    # extra keys at given dial values of an existing dense result (where the blend between two keys still showed a self intersection):
    # each starts from the blend of its two neighbouring keys and is corrected locally
    src = json.load(open(opt['from'], encoding='utf-8'))
    bp = src['best']
    place = dict(sp=bp['sp_mm'] / 1000.0, slide=bp['slide_mm'] / 1000.0, roll=bp['roll'], pitch=bp['pitch'])
    TILT = float(src['tilt'])
    RELEASE_END = float(src['release_end'])
    LOCAL, W_PREV = True, float(opt.get('anchorw', 5e-3))
    keys = sorted(src['keys'], key=lambda k: k['s'])
    zero = dict(s=0.0, pose={b: list(v) for b, v in approved_abs().items()})
    for s in [float(x) for x in str(opt['repair']).split(',')]:
        allk = [zero] + keys
        same = [k for k in keys if abs(k['s'] - s) < 1e-6]
        if same and s >= 0.999:
            a = b = same[0]                                                # the end key: re-solved from itself with the dense-key clearances
            tgt = {bn: tuple(same[0]['pose'][bn]) for bn in S.FINGER_BONES}
            keys = [k for k in keys if abs(k['s'] - s) > 1e-6]
        else:
            if same:
                keys = [k for k in keys if abs(k['s'] - s) > 1e-6]            # an existing key at this value is solved again
                allk = [zero] + keys
            a = max((k for k in allk if k['s'] < s), key=lambda k: k['s'])
            b = min((k for k in allk if k['s'] > s), key=lambda k: k['s'])
            t = (s - a['s']) / (b['s'] - a['s'])
            tgt = {bn: tuple(a['pose'][bn][j] * (1 - t) + b['pose'][bn][j] * t for j in range(3)) for bn in S.FINGER_BONES}
        k = solve_key(s, place, tgt, tgt, log=bool(opt.get('verbose')))
        # a finger whose local search did not reach the clearance (the tightly wrapped index at dial 1): take its target again and open it
        # just far enough (1 deg MCP + 0.5 deg PIP + 0.5 deg DIP per step, bisection) - deterministic, stays next to the solved wrap
        for fn in ('Middle', 'Ring', 'Index', 'Pinky'):
            rp = k['report'][fn]
            if rp['cost'] > 50.0 or min(rp['deepest_mm']) < MIN_CLEAR * 1000.0 - 0.01:
                bones = S.FINGERS[fn]
                x0 = vec_of(tgt, fn)

                def clear_at(tq):
                    aq = [x0[0] - 1.0 * tq, x0[1], x0[2] - 0.5 * tq, x0[3] - 0.5 * tq]
                    set_abs(finger_pose(bones, aq))
                    fr.eval()
                    return min(fr.deepest(bq) for bq in bones), aq

                lo_, hi_ = 0.0, 1.0
                while clear_at(hi_)[0] < MIN_CLEAR + 2e-5 and hi_ < 16.0:
                    hi_ *= 2.0
                for _ in range(14):
                    mid_ = 0.5 * (lo_ + hi_)
                    if clear_at(mid_)[0] >= MIN_CLEAR + 2e-5:
                        hi_ = mid_
                    else:
                        lo_ = mid_
                cq, aq = clear_at(hi_)
                c_, deep_, sp_, sx_, pal_ = finger_cost(fn, aq, None, report=True)
                k['pose'].update({bq: list(v) for bq, v in finger_pose(bones, aq).items()})
                k['report'][fn] = dict(cost=float(c_), deepest_mm=[round(dq * 1000, 3) for dq in deep_], spacing_mm=sp_ and [round(q * 1000, 2) for q in sp_], selfx=sx_,
                                       palm_mm=round(pal_ * 1000, 2), opened_from_target_deg=round(hi_, 3))
                print('SLG   s %.2f %s opened %.2f steps from its target -> MCP %.1f PIP %.1f DIP %.1f, gaps %s mm, spacing %s' % (s, fn, hi_, aq[0], aq[2], aq[3], k['report'][fn]['deepest_mm'], k['report'][fn]['spacing_mm']))
        set_abs({bq: tuple(v) for bq, v in k['pose'].items()})
        fr.eval()
        k['total'].update(mesh_vs_sword=len(S.hand_sword_overlaps(fr.ck)), self=len(S.self_overlaps(fr.co)), min_hand_sd_mm=float(S.sd_many(fr.ck[M.HAND_IDX]).min()) * 1000)
        k['repair_between'] = [a['s'], b['s']]
        k['max_dev_from_blend_deg'] = max(abs(k['pose'][bn][j] - tgt[bn][j]) for bn in S.FINGER_BONES for j in range(3))
        keys = sorted(keys + [k], key=lambda q: q['s'])
        tt = k['total']
        print('SLG repair s %.3f (between %.2f and %.2f) | lift %.2f mm | tri hits %d self %d | min sd %.3f guard %.2f mm | max dev from blend %.1f deg' % (
            s, a['s'], b['s'], tt['lift_mm'], tt['mesh_vs_sword'], tt['self'], tt['min_hand_sd_mm'], tt['guard_min_mm'], k['max_dev_from_blend_deg']))
        sys.stdout.flush()
    out_d = dict(src)
    out_d['keys'] = keys
    out_d['repaired'] = sorted(set(src.get('repaired', []) + [float(x) for x in str(opt['repair']).split(',')]))
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out_d, f, indent=1)
    print('SLG_DONE repair %.0fs dirty=%s' % (time.time() - t00, bpy.data.is_dirty))
elif opt.get('fill'):
    # dense keys between the approved grip (dial 0) and a solved slash grip (dial 1): every in-between key starts from the straight blend
    # of the two joint sets and is corrected locally (contact / clearance), staying near the blend -> one smooth path for the dial
    src = json.load(open(opt['from'], encoding='utf-8'))
    bp = src['best']
    place = dict(sp=bp['sp_mm'] / 1000.0, slide=bp['slide_mm'] / 1000.0, roll=bp['roll'], pitch=bp['pitch'])
    TILT = float(src['tilt'])
    k1 = [k for k in src['keys'] if abs(k['s'] - 1.0) < 1e-9][0]
    pose1 = {b: tuple(v) for b, v in k1['pose'].items()}
    pose0 = approved_abs()
    step = float(opt['fill'])
    nstep = int(round(1.0 / step))
    RELEASE_END = step
    LOCAL, W_PREV = True, float(opt.get('anchorw', 2e-3))
    keys = []
    for i in range(1, nstep):
        s = round(i * step, 6)
        tgt = {b: tuple(pose0[b][j] * (1 - s) + pose1[b][j] * s for j in range(3)) for b in S.FINGER_BONES}
        k = solve_key(s, place, tgt, tgt, log=bool(opt.get('verbose')))
        k['blend_target'] = {b: list(v) for b, v in tgt.items()}
        k['max_dev_from_blend_deg'] = max(abs(k['pose'][b][j] - tgt[b][j]) for b in S.FINGER_BONES for j in range(3))
        keys.append(k)
        t = k['total']
        ph = {b: v for f in ('Index', 'Middle', 'Ring', 'Pinky') for b, v in zip(S.FINGERS[f], k['report'][f]['deepest_mm'])}
        print('SLG fill s %.2f tilt %.1f | lift %.2f mm | tri hits %d self %d | min sd %.3f palm %.3f guard %.2f mm | max dev from blend %.1f deg | closest phalanx %.2f mm' % (
            s, TILT * s, t['lift_mm'], t['mesh_vs_sword'], t['self'], t['min_hand_sd_mm'], t['palm_mm'], t['guard_min_mm'], k['max_dev_from_blend_deg'], min(ph.values())))
        sys.stdout.flush()
    keys.append(k1)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(dict(approved=APPROVED, base=base, best=bp, keys=keys, tilt=TILT, release_end=RELEASE_END, fill_step=step, source=os.path.basename(opt['from'])), f, indent=1)
    print('SLG_DONE fill %.0fs dirty=%s' % (time.time() - t00, bpy.data.is_dirty))
else:
    for sp in C_SP:
        for sl in C_SLIDE:
            for ro in C_ROLL:
                for pi in C_PITCH:
                    place = dict(sp=sp / 1000.0, slide=sl / 1000.0, roll=ro, pitch=pi)
                    t0 = time.time()
                    keys = []
                    prev = approved_abs()
                    for i, s in enumerate(KEYS):
                        start = {b: tuple(v) for b, v in START['keys'][i]['pose'].items()} if START else prev
                        k = solve_key(s, place, start, prev)
                        keys.append(k)
                        prev = {b: tuple(v) for b, v in k['pose'].items()}
                        t = k['total']
                        print('SLG place sp %+.0f slide %+.0f roll %+.0f pitch %+.0f | s %.2f tilt %.1f | cost %.2f lift %.2f mm | tri hits %d self %d | min sd %.3f palm %.3f thumb base %.3f guard %.2f mm' % (
                            sp, sl, ro, pi, s, TILT * s, t['cost'], t['lift_mm'], t['mesh_vs_sword'], t['self'], t['min_hand_sd_mm'], t['palm_mm'], t['thumb_base_mm'], t['guard_min_mm']))
                        sys.stdout.flush()
                    results.append(dict(tilt=TILT, place=dict(sp_mm=sp, slide_mm=sl, roll=ro, pitch=pi), keys=keys, total_cost=sum(k['total']['cost'] for k in keys), seconds=time.time() - t0))
                    with open(OUT, 'w', encoding='utf-8') as f:
                        json.dump(dict(approved=APPROVED, base=base, results=results), f, indent=1)
    best = min(results, key=lambda r: r['total_cost'] + 50.0 * sum(k['total']['mesh_vs_sword'] + k['total']['self'] for k in r['keys']))
    print('SLG best place', best['place'], 'cost %.2f' % best['total_cost'])
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(dict(approved=APPROVED, base=base, results=results, best=best['place'], keys=best['keys'], tilt=TILT, release_end=RELEASE_END), f, indent=1)
    print('SLG_DONE %.0fs dirty=%s' % (time.time() - t00, bpy.data.is_dirty))
