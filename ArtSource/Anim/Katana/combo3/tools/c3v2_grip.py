"""EXPERIMENT (not used for Combo3_keyposes_v02.blend): finger / palm refit when the katana is tilted or rolled in the hand.
Read-only on RArm_SwordRig_v03.blend; never saves a .blend.

Result of the scan (work/v02_gripscan.json): with this procedure the low-poly hand stays free of intersections only at about +4 deg of
tilt; at +8 / +12 deg the katana cuts 35-113 hand triangles (guard against the index finger, palm), at negative tilts the fingers
intersect the palm.  The delivered v02 poses therefore keep the approved grip.  Kept as the evidence of that test.

  scan:  ... --python tools/c3v2_grip.py -- IN.json OUT.json scan "-12,-8,-4,4,8,12" "0,6"      (tilts, rolls in degrees, at the normal pose)

  blender -b --factory-startup --disable-autoexec <RArm_SwordRig_v03.blend> --python tools/c3v2_grip.py -- IN.json OUT.json [POSE_ID ...]

IN = result of c3v2_solve.py.  For every pose with a grip tilt / roll (socket bone offset):
  1. the katana is kept where the solver put it in the world; a small scan finds the smallest palm offset (lift off the palm 0..5 mm,
     slide along the finger axis -12..+12 mm) at which the palm no longer cuts into the handle;
  2. every finger is re-wrapped: per joint (MCP -> PIP -> DIP) the curl is searched by bisection until the clearance of that segment to
     the katana equals its clearance in the approved grip (outer joints opened first); the thumb is only opened if it would touch;
     if triangles still intersect, the katana is lifted one more millimetre and the fingers are wrapped again;
  3. the IK target is snapped to the hand the rig reaches, and clearances / intersections are measured.
Clearance = smallest distance of the segment's vertices to the katana mesh, negative when a vertex is inside the handle (elliptic
cylinder test in katana space).  Poses without a grip change are passed through with the same measurements.
OUT = IN + channels with socket and finger keys + 'grip' measurements.
"""
import bpy, sys, os, json, math, time
import numpy as np
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c3v2_lib as V
L, A, T = V.L, V.A, V.T
pb, rig, ob = L.pb, L.rig, T.ob

args = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT, ONLY = os.path.abspath(args[0]), os.path.abspath(args[1]), args[2:]
sol = json.load(open(SRC, encoding='utf-8'))
ref = V.load_ref()

# ---------------------------------------------------------------- vertex sets: dominant bone of every hand vertex
vg = {g.index: g.name for g in ob.vertex_groups}
DOM = {}
for i, v in enumerate(ob.data.vertices):
    if v.groups:
        DOM.setdefault(vg[max(v.groups, key=lambda g: g.weight).group], []).append(i)
CHAINS = [[f + s for s in ('_1_MCP.R', '_2_PIP.R', '_3_DIP.R')] for f in ('Index', 'Middle', 'Ring', 'Pinky')] + [['Thumb_1_CMC.R', 'Thumb_2_MCP.R', 'Thumb_3_IP.R']]
PALM = np.array(DOM['Hand.R'])
HA, HB, HZ0, HZ1 = 0.0113, 0.0145, -0.187, 0.057          # handle: elliptic cylinder in katana space (probe of the katana mesh)


def clearance(idx, co=None):
    """signed clearance (m) of the vertices idx to the katana in the current evaluated state."""
    if co is None:
        co, _ = T.mesh_eval()
    Mi = np.array(L.sword.matrix_world.inverted())
    P = co[idx]
    K = P @ Mi[:3, :3].T + Mi[:3, 3]
    inside = (K[:, 2] > HZ0) & (K[:, 2] < HZ1) & ((K[:, 0] / HA) ** 2 + (K[:, 1] / HB) ** 2 < 1.0)
    ts = T._bvh(T.sword_eval(), T.SW_TRIS)
    d = np.array([ts.find_nearest(Vector(p))[3] for p in P])
    d[inside] *= -1.0
    return float(d.min())


# ---------------------------------------------------------------- approved grip: baselines and curl axes
V.set_channels(dict(loc=(0, 0, 0), quat=(1, 0, 0, 0), pole=(0, 0, 0)))
co0, _ = T.mesh_eval()
BASE = {b: clearance(np.array(DOM[b]), co0) for ch in CHAINS for b in ch}
BASE['Hand.R'] = clearance(PALM, co0)
CURL = {}
for ch in CHAINS:
    for b in ch:
        best = None
        for ax in range(3):
            for sg in (1.0, -1.0):
                e = [0.0, 0.0, 0.0]
                e[ax] = sg * math.radians(6.0)
                pb[b].rotation_euler = e
                L.update()
                idx = np.array(sum((DOM[q] for q in ch[ch.index(b):]), []))
                c = clearance(idx)
                if best is None or c < best[0]:
                    best = (c, ax, sg)
        pb[b].rotation_euler = (0, 0, 0)
        CURL[b] = (best[1], best[2])
L.update()
print('C3GRIP baselines mm', {k: round(v * 1000, 2) for k, v in BASE.items()})
print('C3GRIP curl axes', CURL)


def set_curl(b, a):
    e = [0.0, 0.0, 0.0]
    e[CURL[b][0]] = CURL[b][1] * a
    pb[b].rotation_euler = e


def place(Ms, delta, rho, shift, zshift, phi_pole):
    """katana fixed at world matrix Ms; hand placed for the grip (delta, rho) with the hand moved by -shift along its finger axis and
    -zshift along the palm normal relative to the katana."""
    S = Matrix.Translation((0.0, shift, zshift)) @ V.sih(delta, rho)
    B = V._R0.inverted() @ S @ V._C.inverted()
    q = B.to_quaternion()
    if q.w < 0:
        q.negate()
    pb[V.SOCK].location, pb[V.SOCK].rotation_quaternion = B.to_translation(), q
    L.apply(Ms @ S.inverted(), phi_pole)


def tri_hits():
    k = T.collisions()
    return k['mesh_vs_sword'] + k['arm_vs_sword']


def fit_fingers():
    OPEN, CLOSE = math.radians(-40.0), math.radians(30.0)
    curls = {}
    for ch in CHAINS:
        thumb = 'Thumb' in ch[0]
        for b in ch:
            set_curl(b, math.radians(-12.0) if thumb else OPEN)
        L.update()
        for b in ch:
            idx = np.array(DOM[b])
            tgt = min(max(BASE[b], 0.0001), 0.0015)
            lo, hi = (math.radians(-25.0) if thumb else OPEN), (0.0 if thumb else CLOSE)
            set_curl(b, lo)
            L.update()
            if clearance(idx) < tgt:
                a = lo                          # cannot open far enough: stays at the open end (shows in the report)
            else:
                set_curl(b, hi)
                L.update()
                if clearance(idx) >= tgt:
                    a = 0.0 if thumb else min(hi, math.radians(12.0))     # does not reach the handle: at most 12 deg more curl than approved
                else:
                    for _ in range(10):
                        mid = 0.5 * (lo + hi)
                        set_curl(b, mid)
                        L.update()
                        if clearance(idx) >= tgt:
                            lo = mid
                        else:
                            hi = mid
                    a = lo
            set_curl(b, a)
            L.update()
            curls[b] = a
    return curls


def fit_pose(P, r):
    """katana fixed in the world; palm offset (shift along the finger axis, lift off the palm) by a small scan, then the fingers."""
    p = r['params']
    delta, rho = p[7], p[8]
    for b in V.FINGERS:
        pb[b].rotation_euler = (0, 0, 0)
    Ms = L.sword_matrix(p)
    phi = math.radians(r['swivel'])
    target = 0.0001
    choice = None
    for zs in (0.0, 0.001, 0.002, 0.003, 0.004, 0.005):
        row = []
        for sh in sorted(range(-12, 13, 2), key=abs):
            place(Ms, delta, rho, sh / 1000.0, zs, phi)
            c = clearance(PALM)
            row.append((c, sh))
            if c >= target:
                choice = (sh / 1000.0, zs)
                break
        if choice:
            break
    if choice is None:                       # no clear position: the least bad one of the last row
        choice = (max(row)[1] / 1000.0, 0.005)
    shift, zshift = choice
    for attempt in range(4):
        place(Ms, delta, rho, shift, zshift, phi)
        curls = fit_fingers()
        if tri_hits() == 0:
            break
        zshift += 0.001                      # still touching somewhere: one more millimetre off the palm and wrap again
    Mh = (rig.matrix_world @ pb['Hand.R'].matrix).copy()
    pb[A.IK_HAND].matrix = Mh
    L.update()
    return dict(shift_mm=shift * 1000, zshift_mm=zshift * 1000, curl_deg={b: round(math.degrees(a), 2) for b, a in curls.items()})


def grip_report():
    co, _ = T.mesh_eval()
    m = V.measure()
    k = T.collisions()
    cl = {b: clearance(np.array(DOM[b]), co) * 1000 for ch in CHAINS for b in ch}
    cl['Hand.R'] = clearance(PALM, co) * 1000
    dev = {b: cl[b] - BASE[b] * 1000 for b in cl}
    return dict(grip_rot_deg=m['grip_rot_deg'], grip_shift_mm=m['grip_shift_mm'], clearance_mm={b: round(v, 3) for b, v in cl.items()},
                clearance_change_mm={b: round(v, 3) for b, v in dev.items()}, max_gap_increase_mm=max(dev.values()), min_clearance_mm=min(cl.values()),
                penetrating_segments=[b for b, v in cl.items() if v < 0], collisions=k)


if ONLY and ONLY[0] == 'scan':
    # how far the grip can change cleanly: tilt x roll at the normal pose, fingers re-wrapped by the same procedure
    V.set_channels(dict(loc=(0, 0, 0), quat=(1, 0, 0, 0), pole=(0, 0, 0)))
    m0 = V.measure()
    base_p = [L.scr(m0['guard'])[0], L.scr(m0['guard'])[1], m0['guard'].y - L.EYE.y]
    Ms0 = m0['Ms'].copy()
    res = []
    for dd in [float(x) for x in ONLY[1].split(',')]:
        for rr in [float(x) for x in ONLY[2].split(',')]:
            for b in V.FINGERS:
                pb[b].rotation_euler = (0, 0, 0)
            delta, rho = math.radians(dd), math.radians(rr)
            choice = None
            for zs in (0.0, 0.001, 0.002, 0.003, 0.004, 0.005):
                for sh in sorted(range(-12, 13, 2), key=abs):
                    place(Ms0, delta, rho, sh / 1000.0, zs, math.radians(m0['swivel']))
                    if clearance(PALM) >= 0.0001:
                        choice = (sh / 1000.0, zs)
                        break
                if choice:
                    break
            shift, zshift = choice or (0.0, 0.005)
            for attempt in range(4):
                place(Ms0, delta, rho, shift, zshift, math.radians(m0['swivel']))
                fit_fingers()
                if tri_hits() == 0:
                    break
                zshift += 0.001
            g = grip_report()
            res.append(dict(tilt=dd, roll=rr, shift_mm=shift * 1000, zshift_mm=zshift * 1000, **g))
            print('C3GRIP scan tilt %+5.1f roll %+5.1f: shift %+.0f mm lift %.0f mm | katana hits %d, self %d | min clearance %.2f mm, largest gap increase %.2f mm (%s)' % (
                dd, rr, shift * 1000, zshift * 1000, g['collisions']['mesh_vs_sword'], g['collisions']['self_all'], g['min_clearance_mm'], g['max_gap_increase_mm'],
                max(g['clearance_change_mm'], key=g['clearance_change_mm'].get)))
            sys.stdout.flush()
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=1)
    raise SystemExit(0)
out = json.load(open(OUT, encoding='utf-8')) if (ONLY and os.path.exists(OUT)) else {}
for P in ref['poses']:
    if ONLY and P['id'] not in ONLY:
        continue
    r = dict(sol[P['id']])
    t0 = time.time()
    p = r.get('params')
    if p and (abs(p[7]) > 1e-6 or abs(p[8]) > 1e-6):
        info = fit_pose(P, r)
        r['channels'] = V.get_channels()
    else:
        info = dict(shift_mm=0.0, zshift_mm=0.0, curl_deg={})
        V.set_channels(r['channels'])
    g = grip_report()
    g.update(info)
    r['grip'] = g
    m = V.measure()
    r['screen'] = {q: (list(L.scr(m[q])) if L.scr(m[q]) else None) for q in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')}
    r['angles'], r['margin'], r['swivel'] = m['ang'], m['margin'], m['swivel']
    r['gap_mm'], r['turn_deg'] = m['gap_mm'], m['turn_deg']
    out[P['id']] = r
    print('C3GRIP %s rot %.1f deg shift %.1f mm (+z %.1f) | min clearance %.2f mm, largest gap increase %.2f mm, penetrating %s | coll %s | gap %.3f mm %.3f deg margin %.1f | %.0fs' % (
        P['id'], g['grip_rot_deg'], g['shift_mm'], g['zshift_mm'], g['min_clearance_mm'], g['max_gap_increase_mm'], g['penetrating_segments'],
        [g['collisions'][q] for q in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')], m['gap_mm'], m['turn_deg'], min(m['margin'].values()), time.time() - t0))
    sys.stdout.flush()
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print('C3GRIP_DONE dirty=%s' % bpy.data.is_dirty)
