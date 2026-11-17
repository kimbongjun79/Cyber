"""Solve the FIRM sword-grasp joint values on the refined, seated v02 hand (work_v02/fg_base.blend) against the
real katana mesh, and collision-planned closing keys. Writes tools/fg_solution.json.

  blender -b --factory-startup --disable-autoexec work_v02/fg_base.blend --python tools/fg_solve.py -- [write]

What is solved (rigid pose, before the FG_GripConform shape key):
  fingers (MCP flex + MCP ab/adduction [ZYX order], PIP, DIP), one finger at a time, Middle -> Ring -> Index -> Pinky,
  each against the katana and against its already solved neighbour:
    * every phalanx presses PRESS[finger] mm into the katana surface (rigid overlap that the conform shape key turns
      into a flattened pad) - ring/little press most, index least (katana grip: little/ring hold, index guides);
    * neighbour spacing on the pure finger vertices: >= 0.25 mm (hard), pulled towards SPACING[finger];
    * natural DIP/PIP coupling (DIP ~ 0.65 PIP) instead of a straight hooked fingertip;
    * hand-to-guard >= 1.5 mm, joint limits, no self intersection.
  thumb (CMC xyz, MCP, IP) with the fingers fixed:
    * thumb distal pad presses 0.3 mm onto the index/middle middle phalanges (counter-pressure),
    * proximal phalanx (Thumb_2) presses 0.3 mm on the wrap, IP flexed ~35 deg, guard >= 1.5 mm, no thenar fold.
"""
import bpy, os, sys, json, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sg_lib as L
import fg_lib as F

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
WRITE = 'write' in argv
OUT = os.path.join(L.HERE, 'fg_solution.json')
PRESS = {'Pinky': -0.0006, 'Ring': -0.0006, 'Middle': -0.00045, 'Index': -0.0003}
SPACING = {'Pinky': 0.0004, 'Ring': 0.0004, 'Middle': 0.0004, 'Index': 0.0007}
MIN_SPACING = 0.00025
GUARD_CLEAR = 0.0015
THUMB_PRESS = -0.0003
THUMB_IP = 42.0           # flexed thumb IP: the distal pad turns down onto the fingers instead of lying flat
VIA_CLEAR = 0.0012
FINGER_END, THUMB_START = 70, 70
LIMITS = [(0.0, 100.0), (-10.0, 10.0), (0.0, 110.0), (0.0, 85.0)]      # MCP x, MCP z, PIP, DIP
INDEX_MCP_MIN = 62.0       # keep the index at least as wrapped as the approved v01 (62.8 deg)
NEIGHBOUR = {'Middle': None, 'Ring': 'Middle', 'Index': 'Middle', 'Pinky': 'Ring'}

S = F.Scene()
rig, mesh, sword = S.rig, S.mesh, S.sword
L.set_dials(close=1.0, pose=0.0)
F.mute_close(rig)
groups = S.groups
idx_of = S.idx_of
mesh.data.calc_loop_triangles()
HTRIS = [tuple(t.vertices) for t in mesh.data.loop_triangles]
TRI_GROUP = [max(set(groups[i] for i in t), key=[groups[i] for i in t].count) for t in HTRIS]
sco, stris = S.sco, S.stris
field = L.SignedField(sco, stris)
_hz = [t for t in stris if all(-0.19 < sco[i][2] < 0.066 for i in t)]
NEAR = np.vstack([sco[(sco[:, 2] > -0.19) & (sco[:, 2] < 0.066)]] +
                 [np.array([(sco[a] + sco[b] + sco[c]) / 3 for a, b, c in _hz])] +
                 [np.array([(sco[a] + sco[b]) / 2 for a, b, c in _hz])] +
                 [np.array([(sco[c] + sco[a]) / 2 for a, b, c in _hz])])
GUARD = BVHTree.FromPolygons([Vector(c) for c in sco], [t for t in stris if all(0.0555 <= sco[i][2] <= 0.0645 for i in t)],
                             all_triangles=True)
M_SW = rig.matrix_world.inverted() @ sword.matrix_world          # katana in rig space (pose 0)
A_SW = np.array(M_SW.inverted())
NEAR_RIG = NEAR @ np.array(M_SW)[:3, :3].T + np.array(M_SW)[:3, 3]
FIN_GROUPS = [b for f in ('Index', 'Middle', 'Ring', 'Pinky') for b in L.FINGERS[f]]


class Frame:
    def eval(self):
        co, _ = L.eval_coords(mesh, 'LOCAL')
        self.co = co
        self.cs = co @ A_SW[:3, :3].T + A_SW[:3, 3]
        self.hbvh = BVHTree.FromPolygons([Vector(c) for c in co], HTRIS, all_triangles=True)
        return self

    def hand_to_sword(self, group):
        return field.sd_many(self.cs[idx_of[group]], 0.03)

    def sword_to_hand(self, group, pad=0.006):
        pts = self.co[idx_of[group]]
        lo, hi = pts.min(0) - pad, pts.max(0) + pad
        m = np.all((NEAR_RIG > lo) & (NEAR_RIG < hi), axis=1)
        out, own = [pad], [pad]
        for p in NEAR_RIG[m]:
            hit = self.hbvh.find_nearest(Vector(p), 0.03)
            if hit[0] is None:
                continue
            d = min(pad, hit[3]) if (Vector(p) - hit[0]).dot(hit[1]) >= 0 else -hit[3]
            out.append(d)
            if TRI_GROUP[hit[2]] == group:
                own.append(d)
        return np.array(out), np.array(own)

    def link(self, group):
        a = self.hand_to_sword(group)
        b, own = self.sword_to_hand(group)
        return min(a.min(), own.min()), a, b

    def deepest(self, group):
        """contact depth of one phalanx: its own vertices vs the katana, and the katana samples whose nearest hand
        face belongs to this phalanx (a neighbouring part's face cannot stand in for it - e.g. the seated palm)."""
        return float(self.link(group)[0])

    def guard(self, group):
        out = []
        for p in self.cs[idx_of[group]]:
            hit = GUARD.find_nearest(Vector(p), 0.02)
            out.append(0.02 if hit[0] is None else hit[3])
        return np.array(out)

    def surface_sd(self, verts, tri_groups):
        """signed distance of the given vertices to the triangles of the given bone groups."""
        tris = [t for t, g in zip(HTRIS, TRI_GROUP) if g in tri_groups]
        bvh = BVHTree.FromPolygons([Vector(c) for c in self.co], tris, all_triangles=True)
        out = []
        for i in verts:
            p = Vector(self.co[i])
            hit = bvh.find_nearest(p, 0.03)
            if hit[0] is None:
                out.append(0.03)
            else:
                out.append(hit[3] if (p - hit[0]).dot(hit[1]) >= 0 else -hit[3])
        return np.array(out)

    def selfx(self, regions=None):
        pairs = L.self_overlaps(self.co, HTRIS)
        if regions is None:
            return len(pairs)
        return sum(1 for i, j in pairs if TRI_GROUP[i] in regions or TRI_GROUP[j] in regions)


fr = Frame()


def set_rot(bone, xyz):
    pb = rig.pose.bones[bone]
    pb.rotation_mode = 'ZYX' if bone in F.MCP_ZYX else 'XYZ'
    pb.rotation_euler = [math.radians(a) for a in xyz]


def apply(pose):
    for b, r in pose.items():
        set_rot(b, r)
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


def spacing(finger, nb):
    """min signed distance between the pure vertices of finger and the triangles of its neighbour (both ways),
    per phalanx level."""
    out = []
    for lvl in range(3):
        a = fr.surface_sd(S.pure(L.FINGERS[finger][lvl]), set(L.FINGERS[nb]))
        b = fr.surface_sd(S.pure(L.FINGERS[nb][lvl]), set(L.FINGERS[finger]))
        out.append(float(min(a.min(), b.min())))
    return out


def finger_cost(finger, a, report=False):
    bones = L.FINGERS[finger]
    pen = sum(max(0, lo - v) ** 2 + max(0, v - hi) ** 2 for v, (lo, hi) in zip(a, LIMITS)) * 10.0
    if finger == 'Index':
        pen += 10.0 * max(0.0, INDEX_MCP_MIN - a[0]) ** 2
    apply(finger_pose(bones, a))
    fr.eval()
    cost = pen
    deep = []
    for b in bones:
        d = fr.deepest(b)
        deep.append(d)
        cost += 1e6 * (d - PRESS[finger]) ** 2 + 1e8 * max(0.0, (PRESS[finger] - 0.0004) - d) ** 2
        dg = fr.guard(b)
        cost += 1e8 * float(np.sum(np.maximum(0, GUARD_CLEAR - dg) ** 2))
    sp = None
    nb = NEIGHBOUR[finger]
    if nb:
        sp = spacing(finger, nb)
        for lvl, s in enumerate(sp):
            if lvl > 0:          # proximal level: the shared web makes the signed value meaningless; self-x below
                cost += 1e8 * max(0.0, MIN_SPACING - s) ** 2
                cost += 3e5 * (s - SPACING[finger]) ** 2
    cost += 0.5 * fr.selfx(set(bones))
    cost += 2e-3 * (a[3] - 0.65 * a[2]) ** 2 + 2e-3 * a[1] ** 2
    if report:
        return cost, deep, sp
    return cost


def solve_fingers(start_pose):
    sol = {}
    for finger in ('Middle', 'Ring', 'Index', 'Pinky'):
        bones = L.FINGERS[finger]
        g = [start_pose[bones[0]][0], 0.0, start_pose[bones[1]][0], start_pose[bones[2]][0]]
        z0 = {'Index': 6.0, 'Middle': 0.0, 'Ring': -3.0, 'Pinky': -6.0}[finger]
        best = None
        for st in ((g[0], z0, g[1 + 1], g[3]), (g[0] + 4, z0, g[2] - 8, g[2] * 0.6), (g[0] - 4, z0, g[2] - 15, g[2] * 0.7),
                   (g[0] + 6, z0, g[2] - 20, 55)):
            x, v = nelder_mead(lambda a: finger_cost(finger, a), st, (6, 4, 8, 8), iters=240)
            if best is None or v < best[1]:
                best = (x, v)
        x = best[0]
        c, deep, sp = finger_cost(finger, x, report=True)
        sol.update({b: tuple(float(v) for v in r) for b, r in finger_pose(bones, x).items()})
        print('  %-6s MCP %6.1f (z %+5.1f) PIP %6.1f DIP %6.1f  deepest mm %s  spacing vs %s mm %s  cost %.3f' % (
            finger, x[0], x[1], x[2], x[3], [round(d * 1000, 2) for d in deep], NEIGHBOUR[finger],
            sp and [round(s * 1000, 2) for s in sp], c))
    return sol


# ------------------------------------------------------------------ thumb
def thumb_cost(p, report=False):
    tb = L.FINGERS['Thumb']
    cx, cy, cz, m, ip = p
    set_rot(tb[0], (cx, cy, cz)); set_rot(tb[1], (m, 0, 0)); set_rot(tb[2], (ip, 0, 0))
    bpy.context.view_layer.update()
    fr.eval()
    c = 0.0
    for b in tb:
        c += 1e8 * float(np.sum(np.maximum(0, GUARD_CLEAR - fr.guard(b)) ** 2))
    d_cmc = fr.deepest(tb[0])
    d_mcp = fr.deepest(tb[1])
    d_ip_sw = fr.deepest(tb[2])
    c += 1e8 * max(0.0, -0.0001 - d_cmc) ** 2
    c += 1e6 * (d_mcp - THUMB_PRESS) ** 2 + 1e8 * max(0.0, THUMB_PRESS - 0.0003 - d_mcp) ** 2
    c += 1e8 * max(0.0, THUMB_PRESS - 0.0003 - d_ip_sw) ** 2
    # thumb vs fingers: whole thumb not deeper than the press; distal pad presses on index/middle middle phalanges
    allv = [i for b in tb for i in idx_of[b]]
    dv = fr.surface_sd(allv, set(FIN_GROUPS))
    c += 1e8 * float(np.sum(np.maximum(0, (THUMB_PRESS - 0.0003) - dv) ** 2))
    tip = fr.surface_sd(idx_of[tb[2]], {'Index_2_PIP.R', 'Middle_2_PIP.R', 'Index_3_DIP.R'})
    c += 1e6 * (float(tip.min()) - THUMB_PRESS) ** 2
    sx = fr.selfx({tb[0], tb[1], tb[2], 'Hand.R'})
    c += 0.5 * sx
    c += 1e-2 * (ip - THUMB_IP) ** 2 + 1e-4 * (m - 45) ** 2 + 1e-5 * (cx ** 2 + cy ** 2 + cz ** 2)
    lim = [(-20, 70), (-40, 40), (-50, 50), (-10, 80), (-10, 80)]
    c += 10 * sum(max(0, lo - v) ** 2 + max(0, v - hi) ** 2 for v, (lo, hi) in zip(p, lim))
    if report:
        return c, dict(cmc=d_cmc, mcp=d_mcp, ip_vs_sword=d_ip_sw, thumb_vs_fingers_min=float(dv.min()),
                       tip_on_index_middle=float(tip.min()), selfx=sx)
    return c


def solve_thumb(v01):
    tb = L.FINGERS['Thumb']
    g = [*v01[tb[0]], v01[tb[1]][0], v01[tb[2]][0]]
    best = None
    for st in (g, (14, -21, -9, 45, 45), (12, -15, -15, 48, 42), (g[0], g[1] + 8, g[2], g[3] - 6, 40), (9, -21, -9, 50, 40)):
        x, v = nelder_mead(thumb_cost, st, (8, 8, 8, 8, 8), iters=300)
        print('    thumb start %s -> %.4f' % ([round(a, 1) for a in st], v))
        if best is None or v < best[1]:
            best = (x, v)
    x = best[0]
    c, rep = thumb_cost(x, report=True)
    print('  Thumb  CMC (%.1f %.1f %.1f) MCP %.1f IP %.1f  %s  cost %.4f' % (
        x[0], x[1], x[2], x[3], x[4], {k: round(v * 1000, 2) if isinstance(v, float) else v for k, v in rep.items()}, c))
    return {tb[0]: (float(x[0]), float(x[1]), float(x[2])), tb[1]: (float(x[3]), 0.0, 0.0), tb[2]: (float(x[4]), 0.0, 0.0)}


# ------------------------------------------------------------------ closing paths (as sg_solve, rigid clearance)
def clearance(bones, extra=None, allow=0.0):
    fr.eval()
    d = min(fr.deepest(b) for b in bones)
    if extra == 'thumb':
        dv = fr.surface_sd([i for b in bones for i in idx_of[b]], set(FIN_GROUPS))
        d = min(d, float(dv.min()), min(float(fr.guard(b).min()) for b in bones) - GUARD_CLEAR + 0.0002)
        if fr.selfx(set(bones) | {'Hand.R'}):
            d = min(d, -0.001)
    return d


def lerp_pose(a, b, t):
    return {k: tuple(a[k][i] + (b[k][i] - a[k][i]) * t for i in range(3)) for k in a}


def segment_ok(a, b, bones, extra, limit, n=12):
    worst = 1.0
    for k in range(n + 1):
        apply(lerp_pose(a, b, k / n))
        worst = min(worst, clearance(bones, extra))
    return worst >= limit, worst


def plan(a, b, bones, extra, limit, depth=0):
    """poses from a to b whose straight joint-space segments never go deeper than `limit` (the press the final
    pose itself has; the FG_GripConform key is already ramped in when the phalanges arrive)."""
    ok, worst = segment_ok(a, b, bones, extra, limit)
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
        c = clearance(bones, extra)
        return 1e7 * max(0.0, VIA_CLEAR - c) ** 2 + 1e-4 * float(np.sum((x - x0) ** 2))

    x, _ = nelder_mead(cost, x0, [8.0] * len(x0), iters=250)
    via = unpack(x)
    apply(via)
    print('    via pose depth %d: clearance %.2f mm (straight segment worst %.2f mm)' % (depth, clearance(bones, extra) * 1000, worst * 1000))
    left = plan(a, via, bones, extra, limit, depth + 1)
    right = plan(via, b, bones, extra, limit, depth + 1)
    return left[:-1] + right


def close_keys(grip, opn):
    keys = {}
    zero = {b: (0.0, 0.0, 0.0) for b in FIN_GROUPS}
    apply({**zero, **opn})
    for finger in ('Index', 'Middle', 'Ring', 'Pinky'):
        bones = L.FINGERS[finger]
        a = {b: (0.0, 0.0, 0.0) for b in bones}
        b_ = {b: grip[b] for b in bones}
        apply(b_)
        limit = min(PRESS[finger] - 0.0003, clearance(bones) - 0.0001)   # never deeper than the grasp itself
        apply(a)
        print('  path', finger, 'limit %.2f mm' % (limit * 1000))
        path = plan(a, b_, bones, None, limit)
        dist = [0.0]
        for p, q in zip(path, path[1:]):
            dist.append(dist[-1] + math.sqrt(sum((p[k][i] - q[k][i]) ** 2 for k in p for i in range(3))))
        for bone in bones:
            keys[bone] = [(round(FINGER_END * d / dist[-1], 3), list(p[bone])) for d, p in zip(dist, path)] + [(100.0, list(grip[bone]))]
        apply(b_)
    tb = L.FINGERS['Thumb']
    a = {b: opn[b] for b in tb}
    b_ = {b: grip[b] for b in tb}
    apply(b_)
    limit = min(THUMB_PRESS - 0.0003, clearance(tb, 'thumb') - 0.0001)
    apply(a)
    print('  path Thumb (fingers closed) limit %.2f mm' % (limit * 1000))
    path = plan(a, b_, tb, 'thumb', limit)
    dist = [0.0]
    for p, q in zip(path, path[1:]):
        dist.append(dist[-1] + math.sqrt(sum((p[k][i] - q[k][i]) ** 2 for k in p for i in range(3))))
    for bone in tb:
        keys[bone] = [(0.0, list(opn[bone]))] + [(round(THUMB_START + (100 - THUMB_START) * d / dist[-1], 3), list(p[bone]))
                                                for d, p in zip(dist, path)]
    return keys


v01 = json.load(open(L.SOLUTION))
start = {b: tuple(v) for b, v in v01['grip_deg'].items()}
apply(start)
fr.eval()
print('v01 grasp on the seated v02 mesh: deepest per bone mm',
      {b: round(fr.deepest(b) * 1000, 2) for b in L.FINGER_BONES})
FCACHE = os.path.join(L.ROOT, 'work_v02', 'fg_fingers_cache.json')
if 'reuse' in argv and os.path.exists(FCACHE):
    fs = {b: tuple(v) for b, v in json.load(open(FCACHE)).items()}
    print('fingers reused from', FCACHE)
else:
    fs = solve_fingers(start)
    json.dump(fs, open(FCACHE, 'w'), indent=1)
apply(fs)
ts = solve_thumb(start)
grip = {**fs, **ts}
apply(grip)
fr.eval()
print('self intersections at firm grasp (rigid):', fr.selfx())
if WRITE:
    opn = {b: tuple(v) for b, v in v01['open_deg'].items()}
    keys = close_keys(grip, opn)
    json.dump({'source': 'fg_solve.py on work_v02/fg_base.blend', 'press_mm': {k: v * 1000 for k, v in PRESS.items()},
               'spacing_target_mm': {k: v * 1000 for k, v in SPACING.items()}, 'thumb_press_mm': THUMB_PRESS * 1000,
               'mcp_rotation_mode': 'ZYX (x = flexion applied after z = ab/adduction)',
               'grip_deg': {b: list(v) for b, v in grip.items()}, 'open_deg': {b: list(v) for b, v in opn.items()},
               'close_keys': keys}, open(OUT, 'w'), indent=1)
    print('wrote', OUT)
