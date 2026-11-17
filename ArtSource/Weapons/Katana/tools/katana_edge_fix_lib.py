# Katana_Cyber_v01 edge fix, shared helpers (prepended to every katana_edge_fix step; MCP safe mode: no imports
# of project files, so the step scripts are sent as lib + step text).
# Frame: Blender metres, blade plane = (y, z), thickness = x. All helpers below work in millimetres.
import bpy, bmesh, math, bisect, mathutils
from mathutils import Vector

ROOT = 'C:/dev/Cyber/ArtSource/Weapons/Katana/'
Z_GUARD = 64.0          # guard front face (mm)
KISSAKI_Z = 698.0       # z where the edge outline switches from z-bins to the kissaki chord frame


def blade_vert_ids(bm):
    pl = bm.faces.layers.int.get('part_id')
    ids = set()
    for f in bm.faces:
        if f[pl] == 0:
            for v in f.verts:
                ids.add(v.index)
    return ids


def mm(v):
    return (v.co.x * 1000.0, v.co.y * 1000.0, v.co.z * 1000.0)


def _smooth_poly(pts, it):
    # Chaikin-free light smoothing that keeps the end points
    p = [list(q) for q in pts]
    for _ in range(it):
        q = [p[0]]
        for i in range(1, len(p) - 1):
            q.append([0.25 * p[i - 1][k] + 0.5 * p[i][k] + 0.25 * p[i + 1][k] for k in range(2)])
        q.append(p[-1])
        p = q
    return p


def resample(poly, step):
    # poly: list of (y, z); returns evenly spaced polyline
    seg = [0.0]
    for i in range(1, len(poly)):
        seg.append(seg[-1] + math.dist(poly[i - 1], poly[i]))
    L = seg[-1]
    n = max(2, int(round(L / step)) + 1)
    out = []
    j = 0
    for k in range(n):
        s = L * k / (n - 1)
        while j < len(seg) - 2 and seg[j + 1] < s:
            j += 1
        a = (s - seg[j]) / max(1e-9, seg[j + 1] - seg[j])
        out.append((poly[j][0] + a * (poly[j + 1][0] - poly[j][0]), poly[j][1] + a * (poly[j + 1][1] - poly[j][1])))
    return out


def curve_new(pts, side=1):
    """Polyline in the blade plane (y, z), root -> point, with arc-length projection (dict: safe mode has no
    classes). n > 0 is outward, away from the blade body: side = 1 for the cutting edge (-y at the root),
    side = -1 for the back (mune, +y)."""
    c = {'p': [tuple(q) for q in pts], 's': [0.0], 'cell': 4.0, 'grid': {}, 'side': side}
    p = c['p']
    for i in range(1, len(p)):
        c['s'].append(c['s'][-1] + math.dist(p[i - 1], p[i]))
    c['L'] = c['s'][-1]
    cell = c['cell']
    for i in range(len(p) - 1):
        a, b = p[i], p[i + 1]
        for gy in range(int(math.floor(min(a[0], b[0]) / cell)) - 1, int(math.floor(max(a[0], b[0]) / cell)) + 2):
            for gz in range(int(math.floor(min(a[1], b[1]) / cell)) - 1, int(math.floor(max(a[1], b[1]) / cell)) + 2):
                c['grid'].setdefault((gy, gz), []).append(i)
    return c


def curve_outward(c, i):
    a, b = c['p'][i], c['p'][i + 1]
    l = math.dist(a, b)
    t = ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
    # tangent runs root -> point (+z first); cutting side is -y at the root => outward = (-tz, ty)
    return (-t[1] * c['side'], t[0] * c['side'])


def curve_project(c, y, z):
    """-> (s, n, segment). s = arc length from the root, n = signed outward offset (mm)."""
    p, cell = c['p'], c['cell']
    gy, gz = int(math.floor(y / cell)), int(math.floor(z / cell))
    cand = set()
    r = 1
    while not cand and r <= 16:
        for dy in range(-r, r + 1):
            for dz in range(-r, r + 1):
                cand.update(c['grid'].get((gy + dy, gz + dz), ()))
        r += 3
    if not cand:
        cand = range(len(p) - 1)
    best = None
    for i in cand:
        a, b = p[i], p[i + 1]
        ex, ez = b[0] - a[0], b[1] - a[1]
        l2 = ex * ex + ez * ez
        u = ((y - a[0]) * ex + (z - a[1]) * ez) / l2
        u = 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)
        qy, qz = a[0] + u * ex, a[1] + u * ez
        dd = (y - qy) ** 2 + (z - qz) ** 2
        if best is None or dd < best[0]:
            best = (dd, i, u, qy, qz)
    dd, i, u, qy, qz = best
    o = curve_outward(c, i)
    n = (y - qy) * o[0] + (z - qz) * o[1]
    return c['s'][i] + u * (c['s'][i + 1] - c['s'][i]), n, i


def curve_at(c, s):
    """-> ((y, z), outward unit vector) at arc length s."""
    p, ss = c['p'], c['s']
    if s <= 0.0:
        i = 0
    elif s >= c['L']:
        i = len(p) - 2
    else:
        lo, hi = 0, len(ss) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if ss[mid] <= s:
                lo = mid
            else:
                hi = mid
        i = min(lo, len(p) - 2)
    a, b = p[i], p[i + 1]
    u = (s - ss[i]) / max(1e-9, ss[i + 1] - ss[i])
    return (a[0] + u * (b[0] - a[0]), a[1] + u * (b[1] - a[1])), curve_outward(c, i)


def rough_edge(P, tip):
    """P: list of (x, y, z) mm of blade verts. Returns a rough cutting-edge polyline root(z=64) -> point."""
    body = {}
    for x, y, z in P:
        if Z_GUARD - 0.01 <= z < KISSAKI_Z + 5.0:
            k = int((z - Z_GUARD) // 6.0)
            if k not in body or y < body[k][0]:
                body[k] = (y, z)
    pts = [body[k] for k in sorted(body)]
    pts = [(y, z) for (y, z) in pts if z < KISSAKI_Z]
    a = pts[-1]
    ch = (tip[0] - a[0], tip[1] - a[1])
    L = math.hypot(*ch)
    u = (ch[0] / L, ch[1] / L)
    o = (-u[1], u[0])
    kb = {}
    for x, y, z in P:
        if z < KISSAKI_Z - 2.0:
            continue
        t = (y - a[0]) * u[0] + (z - a[1]) * u[1]
        if t <= 0.5 or t >= L - 0.5:
            continue
        nn = (y - a[0]) * o[0] + (z - a[1]) * o[1]
        k = int(t // 5.0)
        if k not in kb or nn > kb[k][0]:
            kb[k] = (nn, y, z)
    pts += [(kb[k][1], kb[k][2]) for k in sorted(kb)]
    pts.append(tip)
    return curve_new(resample(_smooth_poly(pts, 6), 1.0))


def rough_back(P, z_end):
    """Rough back (mune) outline root(z=64) -> z_end: farthest +y blade vertex per 6 mm of z."""
    body = {}
    for x, y, z in P:
        if Z_GUARD - 0.01 <= z < z_end:
            k = int((z - Z_GUARD) // 6.0)
            if k not in body or y > body[k][0]:
                body[k] = (y, z)
    pts = [body[k] for k in sorted(body)]
    return curve_new(resample(_smooth_poly(pts, 6), 1.0), side=-1)


def refine_edge(R, P, kappa=0.1, sel=0.12, sigma=3.0, step=1.0):
    """Upper envelope of the blade outline relative to rough curve R -> smooth Curve2D through the edge verts."""
    TN = []
    for x, y, z in P:
        t, n, i = curve_project(R, y, z)
        if n > -4.0:
            TN.append((t, n))
    TN.sort()
    ts = [q[0] for q in TN]
    N = int(R['L'] / step) + 1
    env = []
    for k in range(N):
        t = k * step
        lo, hi = bisect.bisect_left(ts, t - 3.0), bisect.bisect_right(ts, t + 3.0)
        m = None
        for tv, nv in TN[lo:hi]:
            e = nv - kappa * (tv - t) ** 2
            if m is None or e > m:
                m = e
        env.append(m)
    tips = []
    for tv, nv in TN:
        k = min(N - 1, max(0, int(round(tv / step))))
        if env[k] is not None and nv > env[k] - sel:
            tips.append((tv, nv))
    tips.sort()
    tt = [q[0] for q in tips]
    out = []
    for k in range(N):
        t = k * step
        lo, hi = bisect.bisect_left(tt, t - 3 * sigma), bisect.bisect_right(tt, t + 3 * sigma)
        sw = swt = swn = swtt = swtn = 0.0
        for tv, nv in tips[lo:hi]:
            w = math.exp(-0.5 * ((tv - t) / sigma) ** 2)
            dt = tv - t
            sw += w; swt += w * dt; swn += w * nv; swtt += w * dt * dt; swtn += w * dt * nv
        det = sw * swtt - swt * swt
        n0 = (swn * swtt - swt * swtn) / det if abs(det) > 1e-9 else (swn / sw if sw else 0.0)
        (py, pz), o = curve_at(R, t)
        out.append((py + n0 * o[0], pz + n0 * o[1]))
    return curve_new(out, R['side']), len(tips)
