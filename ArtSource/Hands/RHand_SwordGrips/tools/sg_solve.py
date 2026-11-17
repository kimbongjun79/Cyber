"""Solve the sword-grasp joint values and collision-free closing keys on the evaluated hand mesh against the
real katana mesh.

  blender -b --factory-startup work/sg_base.blend --python tools/sg_solve.py -- THETA_DEG Y0_MM SLIDE_MM [write]

Hand rest space (= RHand_Rig space, rig at identity): fingers +Y, palm normal -Z, thumb/radial -X.
Sword frame in that space: handle axis Z_s = (-cos t, sin t, 0) (blade leaves between thumb and index,
diagonal across the palm by t), spine Y_s = (-sin t, -cos t, 0) (edge toward the fingers), thickness X_s = -Z.

Distances are two-sided: hand vertices against the katana surface AND katana vertices (handle/guard region)
against the hand surface, so neither mesh can poke through the middle of the other's (flat, low-poly) faces.
  palm     : handle lowered onto the flat palm until both distances are >= PALM_GAP
  fingers  : MCP/PIP/DIP flexion (local X) optimised (Nelder-Mead) so each phalanx is CONTACT off the wrap, no
             vertex closer than MIN_GAP in either direction, and >= GUARD_CLEAR off the guard (tsuba)
  thumb    : CMC x/y/z + MCP x + IP x; pad on the closed fingers / handle, no penetration, tip on the far side
  open     : thumb opened off the handle (fingers flat) by >= OPEN_CLEAR
  keys     : closing path in joint space from open to grasp; any segment whose sampled states penetrate is split
             with a via pose (nearest pose to the midpoint with >= VIA_CLEAR clearance), recursively.
Writes tools/grip_solution.json (degrees, pose-bone local XYZ euler; sword matrix in rig space; key lists).
"""
import bpy, os, sys, json, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sg_lib as L

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
THETA = float(argv[0]) if len(argv) > 0 else 14.0
Y0 = float(argv[1]) / 1000 if len(argv) > 1 else 0.064
SLIDE = float(argv[2]) / 1000 if len(argv) > 2 else 0.0
WRITE = 'write' in argv
PALM_GAP = 0.0003
CONTACT = 0.0005
MIN_GAP = 0.0002
GUARD_CLEAR = 0.0015
OPEN_CLEAR = 0.004
VIA_CLEAR = 0.0015
FINGER_END, THUMB_START = 70, 70          # closing timeline (frames of 0..100): fingers 0..70, thumb 70..100
LIMITS = {'MCP': (0.0, 105.0), 'PIP': (0.0, 115.0), 'DIP': (0.0, 90.0)}

rig = bpy.data.objects[L.RIG]
mesh = bpy.data.objects[L.MESH]
sword = bpy.data.objects[L.SWORD]
groups = L.dominant_groups(mesh)
idx_of = {}
for i, g in enumerate(groups):
    idx_of.setdefault(g, []).append(i)
mesh.data.calc_loop_triangles()
HTRIS = [tuple(t.vertices) for t in mesh.data.loop_triangles]
FACE_GROUP = [max(set(groups[i] for i in t), key=[groups[i] for i in t].count) for t in HTRIS]

sco = np.array([v.co[:] for v in sword.data.vertices])
sword.data.calc_loop_triangles()
stris = [tuple(t.vertices) for t in sword.data.loop_triangles]
field = L.SignedField(sco, stris)
# handle + fittings + guard: vertices plus face centroids and edge midpoints (the wrap faces are ~10 mm long, so
# vertices alone would miss a wrap face bulging into a finger between its vertices)
_hz = [t for t in stris if all(-0.19 < sco[i][2] < 0.066 for i in t)]
NEAR = np.vstack([sco[(sco[:, 2] > -0.19) & (sco[:, 2] < 0.066)]] +
                 [np.array([(sco[a] + sco[b] + sco[c]) / 3 for a, b, c in _hz])] +
                 [np.array([(sco[a] + sco[b]) / 2 for a, b, c in _hz]), np.array([(sco[b] + sco[c]) / 2 for a, b, c in _hz]),
                  np.array([(sco[c] + sco[a]) / 2 for a, b, c in _hz])])
GUARD = BVHTree.FromPolygons([Vector(c) for c in sco], [t for t in stris if all(0.0555 <= sco[i][2] <= 0.0645 for i in t)],
                             all_triangles=True)          # tsuba faces (z 56..64 mm)


def sword_matrix(theta, y0, depth, slide):
    t = math.radians(theta)
    Z = Vector((-math.cos(t), math.sin(t), 0))
    Y = Vector((-math.sin(t), -math.cos(t), 0))
    X = Y.cross(Z)
    o = Vector((0, y0, depth)) - Z * slide
    M = Matrix.Identity(4)
    for i, v in enumerate((X, Y, Z, o)):
        M.col[i][:3] = v
    return M


class Frame:
    """Evaluated hand + both distance directions for one sword placement."""

    def __init__(self, M):
        self.M = M
        A = np.array(M.inverted())
        self.Ainv = A
        Mn = np.array(M)
        self.near_rig = NEAR @ Mn[:3, :3].T + Mn[:3, 3]

    def eval(self):
        co, _ = L.eval_coords(mesh, 'LOCAL')
        self.co = co
        self.cs = co @ self.Ainv[:3, :3].T + self.Ainv[:3, 3]
        self.hbvh = BVHTree.FromPolygons([Vector(c) for c in co], HTRIS, all_triangles=True)   # closed hand mesh
        return self

    def hand_to_sword(self, group):
        return field.sd_many(self.cs[idx_of[group]], 0.03)

    def sword_to_hand(self, group, pad=0.006):
        """signed distance to the (closed) hand surface of the katana samples near one bone group.
        Returns (all, own): all nearby samples (for penetration), and only those whose nearest hand face belongs to
        this group (for this phalanx's contact, so a neighbouring finger's face cannot stand in for it)."""
        pts = self.co[idx_of[group]]
        lo, hi = pts.min(0) - pad, pts.max(0) + pad
        m = np.all((self.near_rig > lo) & (self.near_rig < hi), axis=1)
        out, own = [pad], [pad]
        for p in self.near_rig[m]:
            hit = self.hbvh.find_nearest(Vector(p), 0.03)
            if hit[0] is None:
                continue
            d = min(pad, hit[3]) if (Vector(p) - hit[0]).dot(hit[1]) >= 0 else -hit[3]
            out.append(d)
            if FACE_GROUP[hit[2]] == group:
                own.append(d)
        return np.array(out), np.array(own)

    def link(self, group):
        a = self.hand_to_sword(group)
        b, own = self.sword_to_hand(group)
        return min(a.min(), own.min()), a, b

    def clear(self, group):
        """penetration-safe clearance of one group: min over its vertices and every nearby katana sample."""
        _, a, b = self.link(group)
        return float(min(a.min(), b.min()))

    def guard(self, group):
        out = []
        for p in self.cs[idx_of[group]]:
            hit = GUARD.find_nearest(Vector(p), 0.02)
            out.append(0.02 if hit[0] is None else hit[3])
        return np.array(out)

    def selfx(self):
        return len(L.self_overlaps(self.co, HTRIS))


def gap_penalty(d1, d2, dg):
    return 1e8 * (float(np.sum(np.maximum(0, MIN_GAP - d1) ** 2)) + float(np.sum(np.maximum(0, MIN_GAP - d2) ** 2))
                  + float(np.sum(np.maximum(0, GUARD_CLEAR - dg) ** 2)))


def set_rot(bone, xyz):
    rig.pose.bones[bone].rotation_euler = [math.radians(a) for a in xyz]


def apply(pose):
    for b, r in pose.items():
        set_rot(b, r)
    bpy.context.view_layer.update()


def reset_pose():
    for pb in rig.pose.bones:
        pb.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()


def nelder_mead(f, x0, scale, iters=220, tol=1e-9):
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
        fr = f(xr)
        if fr < vals[0]:
            xe = c + 2 * (c - pts[-1])
            fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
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


def place_handle(theta, y0, slide):
    reset_pose()
    lo, hi = -0.06, 0.0
    for _ in range(36):
        mid = (lo + hi) / 2
        fr = Frame(sword_matrix(theta, y0, mid, slide)).eval()
        d = fr.clear('Hand.R')
        if d < PALM_GAP:
            hi = mid
        else:
            lo = mid
    return lo


# ------------------------------------------------------------------ fingers
def finger_cost(fr, bones, a):
    kinds = ('MCP', 'PIP', 'DIP')
    pen_lim = 0.0
    for j in range(3):
        lo, hi = LIMITS[kinds[j]]
        pen_lim += max(0, lo - a[j]) ** 2 + max(0, a[j] - hi) ** 2
        set_rot(bones[j], (a[j], 0, 0))
    bpy.context.view_layer.update()
    fr.eval()
    cost = pen_lim * 10.0
    mins = []
    for b in bones:
        m, d1, d2 = fr.link(b)
        mins.append(m)
        cost += gap_penalty(d1, d2, fr.guard(b))
        cost += 1e6 * (m - CONTACT) ** 2
    cost += 1e-3 * ((a[1] - 1.1 * a[0]) ** 2 + (a[2] - 0.7 * a[1]) ** 2)
    return cost, mins


def solve_fingers(fr):
    sol, worst = {}, 0.0
    for finger in ('Index', 'Middle', 'Ring', 'Pinky'):
        bones = L.FINGERS[finger]
        best = None
        for start in ((60, 70, 50), (80, 85, 55), (90, 95, 30), (90, 65, 32), (95, 75, 40)):
            x, v = nelder_mead(lambda a: finger_cost(fr, bones, a)[0], start, (12, 12, 12))
            if best is None or v < best[1]:
                best = (x, v)
        x = best[0]
        _, mins = finger_cost(fr, bones, x)
        for j in range(3):
            sol[bones[j]] = (float(x[j]), 0.0, 0.0)
        worst = max(worst, max(abs(m - CONTACT) for m in mins))
        print('  %-6s MCP %6.1f PIP %6.1f DIP %6.1f  phalanx gap mm %s  cost %.3f' % (
            finger, x[0], x[1], x[2], [round(float(m) * 1000, 2) for m in mins], best[1]))
    return sol, worst


# ------------------------------------------------------------------ thumb
FIN_GROUPS = [b for f in ('Index', 'Middle', 'Ring', 'Pinky') for b in L.FINGERS[f]]


def thumb_vs_fingers(fr):
    """signed distance of thumb vertices to the finger + palm surface (both fixed while the thumb moves)."""
    tb = L.FINGERS['Thumb']
    ftris = [t for t in HTRIS if all(groups[i] in FIN_GROUPS for i in t)]
    bvh = BVHTree.FromPolygons([Vector(c) for c in fr.co], ftris, all_triangles=True)
    out = []
    for i in (i for b in tb for i in idx_of[b]):
        p = Vector(fr.co[i])
        hit = bvh.find_nearest(p, 0.02)
        if hit[0] is None:
            out.append(0.02)
        else:
            out.append(hit[3] if (p - hit[0]).dot(hit[1]) >= 0 else -hit[3])
    return np.array(out)


def solve_thumb(fr, fingers_sol):
    tb = L.FINGERS['Thumb']
    apply(fingers_sol)
    tip_v = idx_of[tb[2]]

    def cost(p):
        cx, cy, cz, m, ip = p
        set_rot(tb[0], (cx, cy, cz)); set_rot(tb[1], (m, 0, 0)); set_rot(tb[2], (ip, 0, 0))
        bpy.context.view_layer.update()
        fr.eval()
        c_ = 0.0
        for b in tb:
            _, d1, d2 = fr.link(b)
            c_ += gap_penalty(d1, d2, fr.guard(b))
        df = thumb_vs_fingers(fr)
        c_ += 1e8 * float(np.sum(np.maximum(0, MIN_GAP - df) ** 2))
        dm = fr.link(tb[1])[0]
        c_ += 1e6 * (dm - CONTACT) ** 2
        n_tip = len(tip_v)
        dtf = df[-n_tip:]
        c_ += 1e6 * (min(fr.link(tb[2])[0], dtf.min()) - CONTACT) ** 2
        tipc = fr.cs[tip_v].mean(0)
        c_ += 1e4 * max(0.0, 0.004 - tipc[0]) ** 2
        c_ += 1e-6 * (cx ** 2 + cy ** 2 + cz ** 2) + 1e-4 * ((m - 30) ** 2 + (ip - 25) ** 2)
        c_ += 0.5 * fr.selfx()
        lim = [(-20, 70), (-40, 40), (-50, 50), (-10, 80), (-10, 80)]
        c_ += 10 * sum(max(0, lo - v) ** 2 + max(0, v - hi) ** 2 for v, (lo, hi) in zip(p, lim))
        return c_

    best = None
    for start in ((16, -13, -5, 30, 29), (30, 0, -20, 30, 20), (20, 15, 0, 20, 10)):
        x, v = nelder_mead(cost, start, (10, 10, 10, 10, 10), iters=300)
        if best is None or v < best[1]:
            best = (x, v)
    x = best[0]
    cost(x)
    rep = {b: round(float(fr.link(b)[0]) * 1000, 2) for b in tb}
    rf = round(float(thumb_vs_fingers(fr).min()) * 1000, 2)
    print('  Thumb  CMC (%.1f %.1f %.1f) MCP %.1f IP %.1f  sword gap mm %s  finger gap mm %s  cost %.4f' % (
        x[0], x[1], x[2], x[3], x[4], rep, rf, best[1]))
    return {tb[0]: (float(x[0]), float(x[1]), float(x[2])), tb[1]: (float(x[3]), 0.0, 0.0), tb[2]: (float(x[4]), 0.0, 0.0)}


def solve_thumb_open(fr, grip):
    """Opened thumb: >= OPEN_CLEAR off the katana and >= 2 mm off the closed fingers (it waits there while the
    fingers close), and the straight joint-space path from it to the grasp thumb stays collision free."""
    tb = L.FINGERS['Thumb']
    reset_pose()
    apply({b: grip[b] for b in FIN_GROUPS})
    g = [*grip[tb[0]], grip[tb[1]][0], grip[tb[2]][0]]

    def set5(p):
        set_rot(tb[0], p[0:3]); set_rot(tb[1], (p[3], 0, 0)); set_rot(tb[2], (p[4], 0, 0))
        bpy.context.view_layer.update()
        fr.eval()

    def thumb_clear(p):
        set5(p)
        return min(min(fr.clear(b) for b in tb), float(thumb_vs_fingers(fr).min()))

    def cost(p):
        set5(p)
        c_ = 0.0
        for b in tb:
            c_ += 1e7 * float(np.sum(np.maximum(0, OPEN_CLEAR - fr.hand_to_sword(b)) ** 2))
            c_ += 1e7 * float(np.sum(np.maximum(0, OPEN_CLEAR - fr.sword_to_hand(b, pad=0.01)[0]) ** 2))
        c_ += 1e7 * float(np.sum(np.maximum(0, 0.002 - thumb_vs_fingers(fr)) ** 2))
        c_ += 0.5 * fr.selfx()                              # no thenar fold self intersection in the opened thumb
        for k in range(1, 6):
            q = [a + (b_ - a) * k / 6 for a, b_ in zip(p, g)]
            c_ += 1e7 * max(0.0, 0.0003 - thumb_clear(q)) ** 2
        return c_ + 1e-4 * (p[3] ** 2 + p[4] ** 2) + 1e-6 * (p[0] ** 2 + p[1] ** 2 + p[2] ** 2)

    best = None
    for start in ((g[0], g[1], g[2], 0, 0), (g[0] - 10, g[1], g[2] - 10, -5, 0), (-13, -5, -15, -3, 0), (g[0] + 10, g[1], g[2], 0, 0)):
        x, v = nelder_mead(cost, start, (8, 8, 8, 8, 8), iters=260)
        print('    open start %s -> cost %.4f' % (start, v))
        if best is None or v < best[1]:
            best = (x, v)
    x = best[0]
    worst_path = min(thumb_clear([a + (b_ - a) * k / 12 for a, b_ in zip(x, g)]) for k in range(13))
    set5(x)
    clear = min(fr.clear(b) for b in tb)
    fclear = float(thumb_vs_fingers(fr).min())
    print('  Thumb open CMC (%.1f %.1f %.1f) MCP %.1f IP %.1f  sword clearance %.2f mm  closed-finger clearance %.2f mm  '
          'straight path to grasp worst %.2f mm' % (x[0], x[1], x[2], x[3], x[4], clear * 1000, fclear * 1000, worst_path * 1000))
    reset_pose()
    return {tb[0]: (float(x[0]), float(x[1]), float(x[2])), tb[1]: (float(x[3]), 0.0, 0.0), tb[2]: (float(x[4]), 0.0, 0.0)}


# ------------------------------------------------------------------ closing paths
def clearance(fr, bones, extra=None):
    """min two-sided distance of the given bones to the sword (thumb: also vs fingers, guard and thenar self
    intersection, reported as -1 mm when the hand mesh intersects itself)."""
    fr.eval()
    d = min(fr.clear(b) for b in bones)
    if extra == 'thumb':
        d = min(d, float(thumb_vs_fingers(fr).min()), min(float(fr.guard(b).min()) for b in bones) - GUARD_CLEAR + MIN_GAP)
        if fr.selfx():
            d = min(d, -0.001)
    return d


def lerp_pose(a, b, t):
    return {k: tuple(a[k][i] + (b[k][i] - a[k][i]) * t for i in range(3)) for k in a}


def segment_ok(fr, a, b, bones, extra, limit, n=12):
    worst = 1.0
    for k in range(n + 1):
        apply(lerp_pose(a, b, k / n))
        worst = min(worst, clearance(fr, bones, extra))
    return worst >= limit, worst


def plan(fr, a, b, bones, extra, limit, depth=0):
    """list of poses from a to b (inclusive) whose straight joint-space segments stay >= limit off the sword."""
    ok, worst = segment_ok(fr, a, b, bones, extra, limit)
    if ok or depth >= 3:
        if not ok:
            print('    segment still at %.2f mm after max depth' % (worst * 1000))
        return [a, b]
    mid = lerp_pose(a, b, 0.5)
    keys = list(mid.keys())
    x0 = np.array([v for k in keys for v in mid[k]])

    def unpack(x):
        return {k: tuple(x[3 * i:3 * i + 3]) for i, k in enumerate(keys)}

    def cost(x):
        apply(unpack(x))
        c = clearance(fr, bones, extra)
        return 1e7 * max(0.0, VIA_CLEAR - c) ** 2 + 1e-4 * float(np.sum((x - x0) ** 2))

    x, _ = nelder_mead(cost, x0, [8.0] * len(x0), iters=250)
    via = unpack(x)
    apply(via)
    print('    via pose depth %d: clearance %.2f mm (straight segment worst %.2f mm)' % (
        depth, clearance(fr, bones, extra) * 1000, worst * 1000))
    left = plan(fr, a, via, bones, extra, limit, depth + 1)
    right = plan(fr, via, b, bones, extra, limit, depth + 1)
    return left[:-1] + right


def close_keys(fr, grip, opn):
    keys = {}
    zero = {b: (0.0, 0.0, 0.0) for b in FIN_GROUPS}
    apply({**zero, **opn})
    for finger in ('Index', 'Middle', 'Ring', 'Pinky'):
        bones = L.FINGERS[finger]
        a = {b: (0.0, 0.0, 0.0) for b in bones}
        b_ = {b: grip[b] for b in bones}
        print('  path', finger)
        path = plan(fr, a, b_, bones, None, 0.0)
        # frames spread by joint-space distance between 0 and FINGER_END
        dist = [0.0]
        for p, q in zip(path, path[1:]):
            dist.append(dist[-1] + math.sqrt(sum((p[k][i] - q[k][i]) ** 2 for k in p for i in range(3))))
        for bone in bones:
            keys[bone] = [(round(FINGER_END * d / dist[-1], 3), list(p[bone])) for d, p in zip(dist, path)] + [(100.0, list(grip[bone]))]
        apply(b_)
    tb = L.FINGERS['Thumb']
    a = {b: opn[b] for b in tb}
    b_ = {b: grip[b] for b in tb}
    print('  path Thumb (fingers closed)')
    path = plan(fr, a, b_, tb, 'thumb', 0.0)
    dist = [0.0]
    for p, q in zip(path, path[1:]):
        dist.append(dist[-1] + math.sqrt(sum((p[k][i] - q[k][i]) ** 2 for k in p for i in range(3))))
    for bone in tb:
        keys[bone] = [(0.0, list(opn[bone]))] + [(round(THUMB_START + (100 - THUMB_START) * d / dist[-1], 3), list(p[bone]))
                                                for d, p in zip(dist, path)]
    return keys


depth = place_handle(THETA, Y0, SLIDE)
M = sword_matrix(THETA, Y0, depth, SLIDE)
fr = Frame(M)
print('handle theta %.1f y0 %.1f mm depth %.2f mm slide %.1f mm' % (THETA, Y0 * 1000, depth * 1000, SLIDE * 1000))
fs, worst = solve_fingers(fr)
print('  worst finger contact error %.2f mm' % (worst * 1000))
if WRITE:
    ts = solve_thumb(fr, fs)
    grip = dict(fs, **ts)
    opn = solve_thumb_open(fr, grip)
    keys = close_keys(fr, grip, opn)
    out = {'theta_deg': THETA, 'y0_m': Y0, 'depth_m': depth, 'slide_m': SLIDE,
           'contact_m': CONTACT, 'min_gap_m': MIN_GAP, 'guard_clear_m': GUARD_CLEAR, 'palm_gap_m': PALM_GAP,
           'sword_matrix_rig': [list(r) for r in M], 'grip_deg': grip, 'open_deg': opn, 'close_keys': keys}
    with open(L.SOLUTION, 'w') as f:
        json.dump(out, f, indent=1)
    print('wrote', L.SOLUTION)
