# Katana_Cyber_v01 surface fix, step 1: keep the VARCO blade, rebuild the fittings as clean geometry.
# Runs inside Blender through the MCP (safe mode: bpy/bmesh/mathutils/math only). Re-runnable: it always
# starts from the mesh copy 'Katana_Cyber_v01_mesh_PreSurfaceFix' (the pre-fix Katana_Cyber_v01_mesh).
#
# Why: after katana_deform.py the VARCO handle surface was melted folds with a jagged wrap|fuchi part
# boundary, the kashira was lumpy, and the guard plate was ~5.3 mm thick, tilted 2.2-2.6 deg, with a lumpy
# rim and guard 'flaps' climbing the blade root. Texture repaint alone cannot fix that geometry.
#
# * Blade (part 0): VARCO mesh untouched above Z_CUT=66 mm; cut there with one bisect ring and continued
#   straight down to the guard front (z=64) as a 2 mm prism of the same cross-section.
# * Guard (1): rebuilt as an 8 mm plate between z=56 and z=64 whose outline is a 6-harmonic Fourier fit of
#   the VARCO guard outline, scaled to exactly 60 x 70 mm, with 1 mm rim fillets.
# * Handle core: kashira 33x26 with a 4 mm dome end, wrap 32x25 (outer; cord relief lives in the normal
#   map), fuchi 33.5x26.5, 0.5 mm chamfered steps, all coaxial; joins the guard back plate at z=56.
# * New faces get analytic UV_Post islands in millimetres (face attribute 'uv_fix_island' 1..12, 0 =
#   untouched atlas) for katana_surface_fix_uv.py; UV_PreFix keeps the pre-fix UV_Post of the surviving
#   VARCO faces so the old 4K maps can be re-sampled; 'old_tex_ok' = 1 on those faces.
# Units in this file: mm. part_id: 0 blade, 1 guard, 2 fuchi, 3 wrap, 4 kashira.
import bpy, bmesh, math
from mathutils import Vector

OBJ = 'Katana_Cyber_v01'
BACKUP = 'Katana_Cyber_v01_mesh_PreSurfaceFix'
MM = 0.001
TWO_PI = 2.0 * math.pi
Z_POMMEL, Z_CW, Z_WF, STEP = -186.0, -156.3, 45.3, 0.5
Z_GB, Z_GF, Z_CUT = 56.0, 64.0, 66.0
Z_DOME, DOME_D = -182.0, 4.0
ELL = {'cap': (13.0, 16.5), 'wrap': (12.5, 16.0), 'fuchi': (13.25, 16.75)}  # half widths (x, y)
# ELL is the pre-slim build size; the shipped handle is 29 x 22.5 after katana_handle_slim.py (run it after this).
GUARD_X, GUARD_Y, RIM_R = 60.0, 70.0, 1.0
N_AROUND, N_GUARD = 48, 128
DOME_RINGS, WRAP_SEG = 7, 20


def ell_point(A, B, th, z):
    return Vector((A * math.sin(th), B * math.cos(th), z))


def theta_of(p):
    A0, B0 = ELL['wrap']
    return math.atan2(p.x / A0, p.y / B0) % TWO_PI


def arc_table(A, B, n=2048):
    s = [0.0]
    prev = ell_point(A, B, 0.0, 0.0)
    for i in range(1, n + 1):
        p = ell_point(A, B, TWO_PI * i / n, 0.0)
        s.append(s[-1] + (p - prev).length)
        prev = p
    return s


def arc_at(tab, th):
    n = len(tab) - 1
    x = th / TWO_PI * n
    i = int(math.floor(x))
    t = x - i
    base = 0.0
    while i < 0:
        i += n
        base -= tab[n]
    while i >= n:
        i -= n
        base += tab[n]
    return base + tab[i] * (1.0 - t) + tab[i + 1] * t


def axis_angle(p):
    return math.atan2(p.y, p.x) % TWO_PI


def run():
    ob = bpy.data.objects[OBJ]
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(bpy.data.meshes[BACKUP])
    uvp = bm.loops.layers.uv['UV_Post']
    uvo = bm.loops.layers.uv.get('UV_PreFix') or bm.loops.layers.uv.new('UV_PreFix')
    for f in bm.faces:
        for l in f.loops:
            l[uvo].uv = l[uvp].uv
    pl = bm.faces.layers.int['part_id']
    isl = bm.faces.layers.int.get('uv_fix_island') or bm.faces.layers.int.new('uv_fix_island')
    okl = bm.faces.layers.int.get('old_tex_ok') or bm.faces.layers.int.new('old_tex_ok')
    dl = bm.verts.layers.deform.verify()
    bevw = bm.edges.layers.float.get('bevel_weight_edge')
    for v in bm.verts:
        v.co *= 1000.0
    for f in bm.faces:
        f[isl] = 0
        f[okl] = 1

    # ---- 1. guard outline from the VARCO guard: Fourier low-pass, exact 60 x 70 ---------------------------
    gv = {v for f in bm.faces if f[pl] == 1 for v in f.verts}
    xs = [v.co.x for v in gv]
    ys = [v.co.y for v in gv]
    gcx, gcy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
    NB = 90
    rmax = [0.0] * NB
    for v in gv:
        a = math.atan2(v.co.y - gcy, v.co.x - gcx) % TWO_PI
        b = int(a / TWO_PI * NB) % NB
        rmax[b] = max(rmax[b], math.hypot(v.co.x - gcx, v.co.y - gcy))
    coef = []
    for k in range(7):
        ck = sum(rmax[i] * math.cos(k * TWO_PI * (i + 0.5) / NB) for i in range(NB)) * 2.0 / NB
        sk = sum(rmax[i] * math.sin(k * TWO_PI * (i + 0.5) / NB) for i in range(NB)) * 2.0 / NB
        coef.append((ck * (0.5 if k == 0 else 1.0), sk))
    outline = []
    for k in range(N_GUARD):
        a = TWO_PI * k / N_GUARD
        r = sum(ck * math.cos(j * a) + sk * math.sin(j * a) for j, (ck, sk) in enumerate(coef))
        outline.append((gcx + r * math.cos(a), gcy + r * math.sin(a)))
    ox = [p[0] for p in outline]
    oy = [p[1] for p in outline]
    cx, cy = 0.5 * (min(ox) + max(ox)), 0.5 * (min(oy) + max(oy))
    sx, sy = GUARD_X / (max(ox) - min(ox)), GUARD_Y / (max(oy) - min(oy))
    outline = [(cx + (x - cx) * sx, cy + (y - cy) * sy) for x, y in outline]
    print('guard outline centre (%.2f, %.2f) harmonics r0 %.2f scale %.4f %.4f' % (cx, cy, coef[0][0], sx, sy))

    # ---- 2. cut the blade at Z_CUT, delete everything below (VARCO handle, guard, blade-root flaps) -----
    top_orig_guard = max(v.co.z for f in bm.faces if f[pl] == 1 for v in f.verts)
    geom = [f for f in bm.faces if min(v.co.z for v in f.verts) < Z_CUT < max(v.co.z for v in f.verts)]
    geom_all = list(set(geom) | {e for f in geom for e in f.edges} | {v for f in geom for v in f.verts})
    bmesh.ops.bisect_plane(bm, geom=geom_all, dist=1e-4, plane_co=(0.0, 0.0, Z_CUT), plane_no=(0.0, 0.0, 1.0))
    for v in bm.verts:
        if abs(v.co.z - Z_CUT) < 1e-4:
            v.co.z = Z_CUT
    dead = [f for f in bm.faces if f.calc_center_median().z < Z_CUT]
    removed = len(dead)
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    left_guard = sum(1 for f in bm.faces if f[pl] != 0)
    bnd = [e for e in bm.edges if e.is_boundary]
    adj = {}
    for e in bnd:
        a, b = e.verts
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    loop = []
    if adj and all(len(n) == 2 for n in adj.values()):
        s = next(iter(adj))
        prev, cur = None, s
        while True:
            loop.append(cur)
            a, b = adj[cur]
            nxt = b if a is prev else a
            if nxt is s:
                break
            prev, cur = cur, nxt
    print('VARCO guard top z %.2f, cut at %.1f: removed %d faces, non-blade faces left %d, boundary verts %d, loop %d'
          % (top_orig_guard, Z_CUT, removed, left_guard, len(adj), len(loop)))
    if left_guard or len(loop) != len(adj) or not loop or any(abs(v.co.z - Z_CUT) > 1e-3 for v in loop):
        bm.free()
        raise RuntimeError('blade cut did not leave one clean loop at Z_CUT')
    # orient the blade loop by angle around the axis, start at the spine (+Y)
    ang = [axis_angle(v.co) for v in loop]
    tot = 0.0
    for i in range(len(loop)):
        tot += (ang[(i + 1) % len(loop)] - ang[i] + math.pi) % TWO_PI - math.pi
    if tot < 0.0:
        loop.reverse()
    k0, best = 0, -1e9
    for i, v in enumerate(loop):
        if v.co.y > best:
            best, k0 = v.co.y, i
    loop = loop[k0:] + loop[:k0]

    new_faces = []

    ref = {}

    def ref_point(mode, c):
        if mode == 'blade':
            return Vector((ref['blade'].x, ref['blade'].y, c.z))
        if mode == 'guard':
            return Vector((cx, cy, 0.5 * (Z_GB + Z_GF)))
        if mode == 'front':
            return Vector((c.x, c.y, c.z - 1.0))
        if mode == 'back':
            return Vector((c.x, c.y, c.z + 1.0))
        return Vector((0.0, 0.0, Z_DOME)) if c.z < Z_DOME else Vector((0.0, 0.0, c.z))

    def add_face(vs, mode, island, part):
        f = bm.faces.new(vs)
        f.normal_update()
        c = f.calc_center_median()
        if f.normal.dot(c - ref_point(mode, c)) < 0.0:
            f.normal_flip()
        f[isl] = island
        f[pl] = part
        f[okl] = 0
        f.smooth = True
        new_faces.append(f)
        return f

    # ---- 3. blade-root prism z=64..66 --------------------------------------------------------------------
    sec_c = Vector((sum(v.co.x for v in loop) / len(loop), sum(v.co.y for v in loop) / len(loop), 0.0))
    low = [bm.verts.new(Vector((v.co.x, v.co.y, Z_GF))) for v in loop]
    ref['blade'] = sec_c

    prism = []
    for i in range(len(loop)):
        j = (i + 1) % len(loop)
        prism.append(add_face((low[i], low[j], loop[j], loop[i]), 'blade', 8, 0))
    cum = [0.0]
    for i in range(1, len(loop) + 1):
        cum.append(cum[-1] + (loop[i % len(loop)].co - loop[i - 1].co).length)
    for i, f in enumerate(prism):
        for l in f.loops:
            k = loop.index(l.vert) if l.vert in loop else low.index(l.vert)
            u = cum[k] if not (i == len(loop) - 1 and k == 0) else cum[-1]
            l[uvp].uv = (u, l.vert.co.z - Z_GF)
    for e in bm.edges:                       # keep the blade's ridge lines crisp down the prism
        if e.verts[0] in low and e.verts[1] in loop or e.verts[1] in low and e.verts[0] in loop:
            fs = e.link_faces
            if len(fs) == 2 and fs[0].normal.angle(fs[1].normal) > math.radians(40.0):
                e.smooth = False

    # ---- 4. guard ---------------------------------------------------------------------------------------
    prof = [(-RIM_R, Z_GB)]
    for k in (1, 2, 3):
        a = -0.5 * math.pi + k * math.pi / 6.0
        prof.append((-RIM_R + RIM_R * math.cos(a), Z_GB + RIM_R + RIM_R * math.sin(a)))
    prof.append((0.0, Z_GF - RIM_R))
    for k in (1, 2, 3):
        a = k * math.pi / 6.0
        prof.append((-RIM_R + RIM_R * math.cos(a), Z_GF - RIM_R + RIM_R * math.sin(a)))
    prof_len = [0.0]
    for i in range(1, len(prof)):
        prof_len.append(prof_len[-1] + math.hypot(prof[i][0] - prof[i - 1][0], prof[i][1] - prof[i - 1][1]))
    o_cum = [0.0]
    for k in range(1, N_GUARD + 1):
        a, b = outline[k - 1], outline[k % N_GUARD]
        o_cum.append(o_cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))

    def gpoint(k, dr, z):
        x, y = outline[k]
        d = Vector((x - cx, y - cy, 0.0))
        r = d.length
        d.normalize()
        return Vector((cx + d.x * (r + dr), cy + d.y * (r + dr), z))

    grings = [[bm.verts.new(gpoint(k, dr, z)) for k in range(N_GUARD)] for dr, z in prof]
    for i in range(len(prof) - 1):
        a, b = grings[i], grings[i + 1]
        for k in range(N_GUARD):
            k1 = (k + 1) % N_GUARD
            half = 0 if k < N_GUARD // 2 else 1
            f = add_face((a[k], a[k1], b[k1], b[k]), 'guard', 11 + half, 1)
            base = 0 if half == 0 else N_GUARD // 2
            for l in f.loops:
                kk = a.index(l.vert) if l.vert in a else b.index(l.vert)
                ii = i if l.vert in a else i + 1
                u = (o_cum[kk] if not (kk == 0 and k == N_GUARD - 1) else o_cum[-1]) - o_cum[base]
                l[uvp].uv = (u, prof_len[ii])

    def zipper(A, B, z_sign, island):
        """Triangulate the planar annulus between ring A (outer) and ring B (inner), both sorted by axis angle."""
        ta = sorted((axis_angle(v.co), v) for v in A)
        tb = sorted((axis_angle(v.co), v) for v in B)
        av = [v for _, v in ta]
        at = [t for t, _ in ta] + [ta[0][0] + TWO_PI]
        bseq = [tb[-1][1]] + [v for _, v in tb]
        bts = [tb[-1][0] - TWO_PI] + [t for t, _ in tb]
        while bts[1] < at[0] - 1e-9:                     # align the inner ring start with the outer one
            bseq = bseq[1:] + [bseq[1]]
            bts = bts[1:] + [bts[1] + TWO_PI]
        i = j = 0
        n, m = len(av), len(bseq) - 1
        fs = []
        mode = 'front' if z_sign > 0 else 'back'
        while i < n or j < m:
            if i == n or (j < m and bts[j + 1] <= at[i + 1]):
                fs.append(add_face((av[i % n], bseq[j + 1], bseq[j]), mode, island, 1))
                j += 1
            else:
                fs.append(add_face((av[i % n], av[(i + 1) % n], bseq[j]), mode, island, 1))
                i += 1
        for f in fs:                                   # two islands per plate (split at the guard centre x)
            if f.calc_center_median().x >= cx:
                f[isl] = island + 4
            for l in f.loops:
                l[uvp].uv = (l.vert.co.x * z_sign, l.vert.co.y)
        return fs

    # ---- 5. handle core ------------------------------------------------------------------------------------
    stations = []
    Ac, Bc = ELL['cap']
    for k in range(1, DOME_RINGS + 1):
        a = k * math.pi / (2.0 * DOME_RINGS)
        g = math.sin(a)
        stations.append((Z_DOME - DOME_D * math.cos(a), (Ac * g, Bc * g), False))
    stations.append((-170.0, ELL['cap'], False))
    stations.append((Z_CW - STEP, ELL['cap'], True))
    for k in range(WRAP_SEG + 1):
        stations.append((Z_CW + (Z_WF - Z_CW) * k / WRAP_SEG, ELL['wrap'], k in (0, WRAP_SEG)))
    stations.append((Z_WF + STEP, ELL['fuchi'], True))
    stations.append((50.5, ELL['fuchi'], False))
    stations.append((Z_GB, ELL['fuchi'], True))
    rings = [[bm.verts.new(ell_point(A, B, TWO_PI * k / N_AROUND, z)) for k in range(N_AROUND)]
             for z, (A, B), _ in stations]
    pole = bm.verts.new(Vector((0.0, 0.0, Z_POMMEL)))

    hfaces = []
    for k in range(N_AROUND):
        hfaces.append(add_face((pole, rings[0][k], rings[0][(k + 1) % N_AROUND]), 'handle', 6, 4))
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(N_AROUND):
            k1 = (k + 1) % N_AROUND
            hfaces.append(add_face((a[k], a[k1], b[k1], b[k]), 'handle', 0, 0))

    zipper(grings[-1], low, 1.0, 9)            # guard front plate <-> blade prism
    zipper(grings[0], rings[-1], -1.0, 10)     # guard back plate <-> fuchi top ring

    # handle labels + analytic UVs
    tabs = {key: arc_table(*ELL[key]) for key in ELL}
    rm = 0.5 * (Ac + Bc)
    dome_s = [0.0]
    prev = Vector((0.0, Z_POMMEL))
    for k in range(DOME_RINGS):
        z, (A, B), _ = stations[k]
        cur = Vector((rm * A / Ac, z))
        dome_s.append(dome_s[-1] + (cur - prev).length)
        prev = cur
    ch_c, ch_f = math.hypot(STEP, ELL['cap'][1] - ELL['wrap'][1]), math.hypot(STEP, ELL['fuchi'][1] - ELL['wrap'][1])

    def v_profile(z):
        v0 = Z_CW - STEP - Z_DOME
        if z <= Z_CW - STEP:
            return z - Z_DOME
        if z <= Z_CW:
            return v0 + (z - (Z_CW - STEP)) * ch_c / STEP
        if z <= Z_WF:
            return v0 + ch_c + (z - Z_CW)
        if z <= Z_WF + STEP:
            return v0 + ch_c + (Z_WF - Z_CW) + (z - Z_WF) * ch_f / STEP
        return v0 + ch_c + (Z_WF - Z_CW) + ch_f + (z - Z_WF - STEP)

    for f in hfaces:
        c = f.calc_center_median()
        part = 4 if c.z < Z_CW else (3 if c.z < Z_WF else 2)
        f[pl] = part
        cth = theta_of(c)
        half = 0 if cth < math.pi else 1
        if c.z < Z_DOME:
            f[isl] = 6
        elif part == 3:
            f[isl] = 1 if half == 0 else 7
        else:
            f[isl] = (2 if part == 2 else 4) + half
        for l in f.loops:
            p = l.vert.co
            t = theta_of(p) if (p.x * p.x + p.y * p.y) > 1e-12 else cth
            t = cth + (t - cth + math.pi) % TWO_PI - math.pi
            if f[isl] == 6:
                kk = 0
                for k in range(DOME_RINGS):
                    if abs(stations[k][0] - p.z) < 1e-4:
                        kk = k
                s = 0.0 if l.vert is pole else dome_s[kk + 1]
                l[uvp].uv = (s * math.sin(t), s * math.cos(t))
            else:
                key = 'wrap' if part == 3 else ('fuchi' if part == 2 else 'cap')
                base = 0.0 if half == 0 else math.pi
                l[uvp].uv = (arc_at(tabs[key], t) - arc_at(tabs[key], base), v_profile(p.z))
    for f in new_faces:
        for l in f.loops:
            l[uvo].uv = (0.0, 0.0)

    # ---- 6. smoothing / seams / weights --------------------------------------------------------------------
    ring_of = {}
    for i, (z, _, sh) in enumerate(stations):
        if sh:
            for v in rings[i]:
                ring_of[v] = i
    low_set, loop_set = set(low), set(loop)
    new_set = set(new_faces)
    for e in bm.edges:
        fs = e.link_faces
        if not any(f in new_set for f in fs):
            continue
        a, b = e.verts
        if bevw:
            e[bevw] = 0.0
        if (a in low_set) != (b in low_set) and (a in loop_set or b in loop_set):
            pass                                   # prism vertical edge: ridge flag set above
        elif a in low_set and b in low_set:
            e.smooth = False                       # blade | guard front
        elif a in ring_of and ring_of.get(b) == ring_of[a]:
            e.smooth = False                       # chamfer steps, fuchi | guard back
        else:
            e.smooth = True                        # cylinders, dome, fillets, plates, blade continuation
        if len(e.link_loops) == 2:
            l1, l2 = e.link_loops
            same = ((l1[uvp].uv - l2.link_loop_next[uvp].uv).length < 1e-6 and
                    (l1.link_loop_next[uvp].uv - l2[uvp].uv).length < 1e-6)
            e.seam = not same
    if 'VG_HardSurface' in ob.vertex_groups:
        gi = ob.vertex_groups['VG_HardSurface'].index
        for v in bm.verts:
            dv = v[dl]
            if {f[pl] for f in v.link_faces} == {3}:
                if gi in dv:
                    del dv[gi]
            else:
                dv[gi] = 1.0

    nonman = sum(1 for e in bm.edges if not e.is_manifold)
    for v in bm.verts:
        v.co *= MM
    bm.to_mesh(me)
    bm.free()
    me.uv_layers.active = me.uv_layers['UV_Post']
    me.uv_layers['UV_Post'].active_render = True
    me.update()
    print('new faces', len(new_faces), 'result verts', len(me.vertices), 'faces', len(me.polygons), 'non-manifold edges', nonman)


run()
