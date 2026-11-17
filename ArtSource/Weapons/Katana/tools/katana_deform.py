# Katana_Cyber_v01 — VARCO raw mesh -> spec proportions (pure Python; bpy-free core).
# Run inside Blender through the MCP (safe mode: math only) by pasting this file and calling
# deform_points(list_of_(x,y,z)_in_mm) on the raw glTF-imported object coordinates.
# Raw frame (Blender import of Katana_VARCO_raw_A_7b2fb6d7.glb): X = length (pommel -X, tip +X),
# Z = blade plane (spine +Z, edge -Z), Y = thickness.
# Output frame: X = thickness, Y = blade plane (spine +Y, edge -Y), Z = length (tip +Z),
# origin on the handle axis at the right-hand grip point (GRIP_U mm from the pommel end).
import math

# ---- raw measurements (mm, raw frame) ----
HANDLE_LINE = (-0.12313902, -43.12703358)            # z = a*x + b, fitted on wrap slices
BLADE_CUBIC = (-4.88014872e-08, 2.45030090e-04, 1.96361859e-03, -2.44693240e+01)
BLEND_X0, BLEND_X1 = -238.0, -190.0                   # handle line -> blade centre blend
RAW_X = {                                             # part boundaries along raw X
    'pommel': -498.86, 'cap_wrap': -464.0, 'wrap_fuchi': -238.0,
    'fuchi_guard': -226.0, 'guard_blade': -208.6, 'yokote': 452.0, 'tip': 498.86}
RAW_SECTION = {   # (blade-plane extent, thickness extent) of handle parts, mm raw
    'cap': (48.5, 44.0), 'wrap': (49.0, 34.7), 'fuchi': (51.5, 37.5), 'guard': (92.0, 87.2)}
GUARD_CENTER_N = 7.0                                  # guard centre offset from axis (raw)

# ---- target spec (mm) ----
HANDLE_LEN = 242.0
GUARD_T = 8.0
TARGET_SECTION = {'cap': (33.0, 26.0), 'wrap': (32.0, 25.0), 'fuchi': (33.5, 26.5), 'guard': (70.0, 60.0)}
WIDTH_ROOT, WIDTH_YOKOTE = 32.0, 24.0
SPINE_ROOT, SPINE_YOKOTE = 6.0, 3.0                   # mune (back) thickness
SHINOGI_RATIO = 1.15                                  # max (shinogi) thickness / spine thickness
GRIP_U = 186.0


def _poly(c, x):
    r = 0.0
    for k in c:
        r = r * x + k
    return r


def _dpoly(c, x):
    n = len(c) - 1
    r = 0.0
    for i, k in enumerate(c[:-1]):
        r = r * x + k * (n - i)
    return r


def _smooth(t):
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return t * t * (3.0 - 2.0 * t)


def c_raw(x):
    w = _smooth((x - BLEND_X0) / (BLEND_X1 - BLEND_X0))
    return (1.0 - w) * (HANDLE_LINE[0] * x + HANDLE_LINE[1]) + w * _poly(BLADE_CUBIC, x)


def dc_raw(x, h=0.05):
    return (c_raw(x + h) - c_raw(x - h)) / (2.0 * h)


def project(px, pz):
    """Foot point param x* on the raw centre curve and signed normal offset n."""
    xs = px
    for _ in range(6):
        c = c_raw(xs); d = dc_raw(xs)
        f = (px - xs) + (pz - c) * d
        d2 = (dc_raw(xs + 0.05) - dc_raw(xs - 0.05)) / 0.1
        fp = -1.0 - d * d + (pz - c) * d2
        xs = xs - f / fp
    c = c_raw(xs); d = dc_raw(xs)
    inv = 1.0 / math.sqrt(1.0 + d * d)
    n = (-(px - xs) * d + (pz - c)) * inv
    return xs, n


def make_arc_table(x0, x1, step=0.5):
    """Cumulative arc length of the raw centre curve, sampled every `step` mm of raw X."""
    s = [0.0]
    x = x0
    while x < x1 + step:
        a = math.sqrt(1.0 + dc_raw(x) ** 2); b = math.sqrt(1.0 + dc_raw(x + step) ** 2)
        s.append(s[-1] + 0.5 * (a + b) * step)
        x += step
    return (x0, step, s)


def arc_at(table, x):
    x0, step, s = table
    f = (x - x0) / step
    i = int(math.floor(f))
    if i < 0:
        return s[0] + (x - x0)
    if i >= len(s) - 1:
        return s[-1] + (x - (x0 + (len(s) - 1) * step))
    t = f - i
    return s[i] * (1 - t) + s[i + 1] * t


def part_of(x):
    if x < RAW_X['cap_wrap']:
        return 'cap'
    if x < RAW_X['wrap_fuchi']:
        return 'wrap'
    if x < RAW_X['fuchi_guard']:
        return 'fuchi'
    if x < RAW_X['guard_blade']:
        return 'guard'
    return 'blade'


def _interp(xs, ys, x):
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        m = (lo + hi) // 2
        if xs[m] <= x:
            lo = m
        else:
            hi = m
    t = (x - xs[lo]) / (xs[hi] - xs[lo])
    return ys[lo] * (1 - t) + ys[hi] * t


def _movavg(v, r):
    out = []
    for i in range(len(v)):
        a = max(0, i - r); b = min(len(v), i + r + 1)
        seg = [q for q in v[a:b] if q is not None]
        out.append(sum(seg) / len(seg) if seg else None)
    # fill gaps
    last = None
    for i in range(len(out)):
        if out[i] is None:
            out[i] = last
        else:
            last = out[i]
    return out


def deform_points(pts, blade_arc_scale=1.0, radius=4090.0):
    """pts: list of (x, y, z) raw mm. Returns (new_pts, info)."""
    table = make_arc_table(RAW_X['pommel'] - 5.0, RAW_X['tip'] + 5.0)
    proj = []
    for (x, y, z) in pts:
        xs, n = project(x, z)
        proj.append((xs, n, y))
    # --- blade bins on raw param (2 mm): n extents and thickness envelope over h ---
    B0, B1, BS = RAW_X['guard_blade'], RAW_X['tip'], 2.0
    NH = 20
    nb = int((B1 - B0) / BS) + 1
    nmin = [None] * nb; nmax = [None] * nb
    for (xs, n, y) in proj:
        if xs < B0:
            continue
        i = min(nb - 1, int((xs - B0) / BS))
        nmin[i] = n if nmin[i] is None or n < nmin[i] else nmin[i]
        nmax[i] = n if nmax[i] is None or n > nmax[i] else nmax[i]
    nmin_s = _movavg(nmin, 1); nmax_s = _movavg(nmax, 1)
    y_center = -0.13

    bxc = [B0 + (i + 0.5) * BS for i in range(nb)]

    def bin_h(xs, n):
        i = min(nb - 1, max(0, int((xs - B0) / BS)))
        lo = _interp(bxc, nmin_s, xs); hi = _interp(bxc, nmax_s, xs)
        h = (n - lo) / max(1e-6, hi - lo)
        return i, lo, hi, (0.0 if h < 0.0 else (1.0 if h > 1.0 else h))

    env = [[None] * NH for _ in range(nb)]
    for (xs, n, y) in proj:
        if xs < B0:
            continue
        i, lo, hi, h = bin_h(xs, n)
        j = min(NH - 1, max(0, int(h * NH)))
        ay = abs(y - y_center)
        if env[i][j] is None or ay > env[i][j]:
            env[i][j] = ay
    cols = [_movavg([env[i][j] for i in range(nb)], 2) for j in range(NH)]
    env = [[cols[j][i] for j in range(NH)] for i in range(nb)]
    for i in range(nb):                                   # fill empty h-cells along h
        row = env[i]
        last = None
        for j in range(NH):
            if row[j] is None:
                row[j] = last
            else:
                last = row[j]
        last = None
        for j in range(NH - 1, -1, -1):
            if row[j] is None:
                row[j] = last
            else:
                last = row[j]
    envmax = [max(r) for r in env]
    bx = [B0 + (i + 0.5) * BS for i in range(nb)]
    iy = min(nb - 1, int((RAW_X['yokote'] - B0) / BS))
    lo_y, hi_y = nmin_s[iy], nmax_s[iy]
    c_y, k_y = 0.5 * (lo_y + hi_y), WIDTH_YOKOTE / (hi_y - lo_y)
    envmax_y = envmax[iy]

    def env_at(i, h):
        f = h * NH - 0.5
        j = int(math.floor(f))
        if j < 0:
            return env[i][0]
        if j >= NH - 1:
            return env[i][NH - 1]
        t = f - j
        return env[i][j] * (1 - t) + env[i][j + 1] * t

    def half_profile(h, M, S):
        # edge -> shinogi plateau -> spine shoulder -> spine top (half thickness, mm)
        pts_h = (0.0, 0.5, 0.6, 0.9, 1.0)
        pts_t = (0.25, 0.5 * S, 0.5 * S, 0.5 * M, 0.45 * M)
        if h <= 0.0:
            return pts_t[0]
        for k in range(1, 5):
            if h <= pts_h[k]:
                t = (h - pts_h[k - 1]) / (pts_h[k] - pts_h[k - 1])
                return pts_t[k - 1] * (1 - t) + pts_t[k] * t
        return pts_t[4]

    # --- axial maps: raw arc length -> target arc length ---
    keys = ('pommel', 'cap_wrap', 'wrap_fuchi', 'fuchi_guard', 'guard_blade', 'yokote', 'tip')
    sP, sCW, sWF, sFG, sGB, sY, sT = [arc_at(table, RAW_X[k]) for k in keys]
    sP = min(arc_at(table, xs) for (xs, n, y) in proj)      # true pommel end after projection
    sT = max(arc_at(table, xs) for (xs, n, y) in proj)      # true tip
    hs = HANDLE_LEN / (sFG - sP)
    blade_len_target = 700.0 * blade_arc_scale
    bs = blade_len_target / (sT - sGB)
    gs = GUARD_T / (sGB - sFG)
    u_yokote = (sY - sGB) * bs

    def u_of(s):
        if s < sFG:
            return (s - sP) * hs
        if s < sGB:
            return HANDLE_LEN + (s - sFG) * gs
        return HANDLE_LEN + GUARD_T + (s - sGB) * bs

    out = []
    for idx, (xs, n, y) in enumerate(proj):
        s = arc_at(table, xs)
        u = u_of(s)
        part = part_of(xs)
        y0 = y - y_center
        xs_p = xs
        if part == 'guard':
            # verts of the blade root / collar core that pass through the guard keep the
            # neighbouring part's section, so the guard faces meet blade and fuchi without lumps
            r_ell = math.sqrt((n / 26.0) ** 2 + (y0 / 19.0) ** 2)
            if r_ell < 1.05:
                if xs > -217.5:
                    part = 'blade'; xs_p = B0 + 0.5
                else:
                    part = 'fuchi'
        if part != 'blade':
            rs = RAW_SECTION[part]; ts = TARGET_SECTION[part]
            kn = ts[0] / rs[0]; ky = ts[1] / rs[1]
            if part == 'guard':
                n2 = (n - GUARD_CENTER_N) * kn + GUARD_CENTER_N * kn
            else:
                n2 = n * kn
            y2 = y0 * ky
        else:
            sig = u - (HANDLE_LEN + GUARD_T)                # blade-local arc length (mm)
            fr = min(1.0, max(0.0, sig / u_yokote))
            Wt = WIDTH_ROOT + (WIDTH_YOKOTE - WIDTH_ROOT) * fr
            Mt = SPINE_ROOT + (SPINE_YOKOTE - SPINE_ROOT) * fr
            St = SHINOGI_RATIO * Mt
            i, lo, hi, h = bin_h(xs_p, n)
            if xs <= RAW_X['yokote']:
                n2 = (h - 0.5) * Wt
                taper = 1.0
            else:                                          # kissaki: keep generated tip shape
                n2 = (n - c_y) * k_y
                taper = min(1.0, envmax[i] / envmax_y)
            hc = 0.0 if h < 0.0 else (1.0 if h > 1.0 else h)
            e = env_at(i, hc)
            ratio = abs(y0) / e if e and e > 1e-6 else 0.0
            # surface verts sit near ratio 1; generator dents (ratio 0.6-1) are flattened,
            # verts on the edge/spine centre line (ratio ~0) keep their position.
            ratio = ratio / 0.6
            if 0.08 < hc < 0.92:                     # flank: every vertex lies on the surface
                ratio = 1.0
            ratio = 1.0 if ratio > 1.0 else ratio
            y2 = math.copysign(ratio * half_profile(hc, Mt, St) * taper, y0)
        # place on target centreline
        L0 = HANDLE_LEN + GUARD_T
        if u <= L0:
            cx, cz, tx, tz = u, 0.0, 1.0, 0.0
        else:
            phi = (u - L0) / radius
            cx = L0 + radius * math.sin(phi); cz = radius * (1.0 - math.cos(phi))
            tx, tz = math.cos(phi), math.sin(phi)
        nx, nz = -tz, tx
        px = cx + n2 * nx; pz = cz + n2 * nz
        # output frame: X = thickness, Y = blade plane (spine +), Z = length - grip
        out.append((y2, pz, px - GRIP_U))
    info = {'hs': hs, 'gs': gs, 'bs': bs, 'u_yokote': u_yokote, 'yokote_raw_width': hi_y - lo_y,
            'raw_arc': (sP, sCW, sWF, sFG, sGB, sY, sT)}
    return out, info
