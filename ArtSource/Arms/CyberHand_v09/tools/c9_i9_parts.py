# v09 final forearm + wrist (exec'd inside c9_anatomy_parts.py after c9_common.py) - concept GPT_I3_IDLE_v4 / GPT_I3_GUARD_v4 / GPT_I3_6VIEW_v3:
# a tapered, flattened, angular shell (wide at the elbow, narrow at the wrist; flat top / bottom faces) of long dark armour plates in two to
# three layers with diagonal zig-zag borders and thin blue light lines in the borders, one hydraulic piston sunk in a channel on the top face
# with a link rod to a hinge on the index-side face of the hand, an angular motor pod with a six-slat blue vent on the side face under the
# piston, and a three-ring wrist module (blue groove ring / plain ring / gear-tooth ring, solid - no ball bearings) with a neck cap and a ball
# socket round the hand's wrist ball; octagonal elbow block.
# Sections (forearm frame, mm; octagon facets centred on az 185 + k*45: 185 top / piston, 140 pod, 95 + 275 wide sides, 5 bottom):
#   A  elbow block, y 26 - 58, twist 0          : octagonal block with blue side slits, round end collar, inner tube (y 48 - 100)
#   B  rotation band / telescoping sleeve        : blue band in the seam (y 58 - 62), turns by half the twist; covers the stretch gap
#   C  wrist section, y 62 - 246, full twist    : start collar, hull (to y 197), plates, piston, pod, three rings (y 198 - 228.5), neck,
#                                                  ball socket
# Radial layering (B turns against A and C): A inner tube r <= 23.4; B sleeve r 24 - 26.4 (y 48 - 112), tail r <= 19.3 (y 110 - 192);
# A / C hull inner >= 27.5 where B passes, C hull inner >= 21.5 near the wrist; C / A cores inside.
# Katana (tools/c9_kmap.py -> evidence/kmap_v09.json, all 16 actions): it passes the wrist section at C az 340 - 70 (Attack3 f30 - 33) -> the
# bottom facets there (320, 5, 50) fall toward the wrist (apothem 23 - 27 at y 190 - 197) and the rings are open over az 352 - 75 (inner hub
# r <= 21.5 only), their ends closed by clamp blocks.
OCT0 = 185.0
OCT = [OCT0 + 45.0 * k for k in range(8)]
C45 = math.cos(math.radians(22.5))
L_PLATE9 = 8                                    # v09 dark satin armour plates (c9_matdef.py layer 8)


def fk(az):
    return int(round((az - OCT0) / 45.0)) % 8


def apA(az, y):
    """A elbow block apothems: wide sides (along the elbow hinge axis), low in the flexion plane (the upper-arm lames reach the block in the
    deep moves6 elbow bends)."""
    k = fk(az)
    return 36.0 if k in (2, 6) else (31.0 if k in (0, 4) else 33.0)


def apC(az, y):
    """C wrist section apothems: strong taper elbow -> wrist, flattened (wide 95 / 275 sides, low top channel, katana-side bottom falls)."""
    k = fk(az)
    if k == 0:
        return float(np.interp(y, [64.0, 204.0], [30.5, 26.5]))
    if k in (2, 6):
        return float(np.interp(y, [64.0, 204.0], [42.0, 30.0]))
    if k in (1, 7):
        return float(np.interp(y, [64.0, 204.0], [38.0, 29.5]))
    if k == 3:
        return float(np.interp(y, [64.0, 140.0, 204.0], [37.0, 31.5, 27.0]))
    if k == 4:
        return float(np.interp(y, [64.0, 140.0, 190.0, 204.0], [33.0, 29.5, 23.5, 23.0]))
    return float(np.interp(y, [64.0, 140.0, 190.0, 204.0], [37.0, 31.0, 24.5, 24.0]))


BREAKS = {3: [140.0], 4: [140.0, 190.0], 5: [140.0, 190.0]}


def poly_inset(O, c):
    """inward offset of a simple CCW polygon (u, y) by c (miter)."""
    O = np.asarray(O, float); n = len(O); out = []
    for i in range(n):
        p0, p1, p2 = O[i - 1], O[i], O[(i + 1) % n]
        e1 = (p1 - p0) / np.linalg.norm(p1 - p0); e2 = (p2 - p1) / np.linalg.norm(p2 - p1)
        n1 = np.array([-e1[1], e1[0]]); n2 = np.array([-e2[1], e2[0]])
        out.append(p1 + c * (n1 + n2) / (1.0 + float(n1 @ n2)))
    return np.array(out)


def ccw(O):
    O = np.asarray(O, float); a = 0.5 * np.sum(O[:, 0] * np.roll(O[:, 1], -1) - np.roll(O[:, 0], -1) * O[:, 1])
    return O if a > 0 else O[::-1].copy()


def facet_solid(azc, apf, O, zb, zt, ch):
    """planar plate on the facet centred at azc (plane: apothem apf(azc, y) along the facet normal; apf linear in y over the plate): outline O
    (u, y; u along tdir), from zb to zt above the plane, top edge chamfer ch -> (V, T) forearm frame, split every 7 mm (u) / 9 mm (y)."""
    O = ccw(O); Oi = poly_inset(O, ch) if ch > 0 else O; n = len(O)
    V = [(u, y, zb) for u, y in O] + [(u, y, zt - ch) for u, y in O] + [(u, y, zt) for u, y in Oi]
    F = [tuple(range(n))[::-1], tuple(range(2 * n, 3 * n))]
    for i in range(n):
        j = (i + 1) % n
        F += [(i, j, n + j, n + i), (n + i, n + j, 2 * n + j, 2 * n + i)]
    V, T = solid(np.array(V, float), F)
    V, T = slice_x(V, T, 7.0); V, T = slice_y(V, T, 9.0)
    nrm = azv(azc, 1.0); td = tdir(azc)
    X = np.array([nrm * (apf(azc, y) + z) + td * u + YD * y for u, y, z in V])
    return X, T


def facet_bar(azc, apf, u0, y0, u1, y1, w, zb, zt):
    """straight bar on the facet plane from (u0, y0) to (u1, y1), width w (light lines, vent slats)."""
    d = np.array([u1 - u0, y1 - y0], float); d /= np.linalg.norm(d); s = np.array([-d[1], d[0]]) * 0.5 * w
    O = [np.array([u0, y0]) + s, np.array([u0, y0]) - s, np.array([u1, y1]) - s, np.array([u1, y1]) + s]
    return facet_solid(azc, apf, O, zb, zt, 0.0)


def oct_ring(apf, y, dap=0.0):
    """16 corner points (x, z) of the chamfered octagon at y (facet apothems apf(az, y) + dap; ~4 mm corner chamfers)."""
    L_ = []
    aps = [apf(c, y) + dap for c in OCT]
    for k, c in enumerate(OCT):
        L_.append((c, aps[k])); L_.append((c + 22.5, 0.5 * (aps[k] + aps[(k + 1) % 8]) / C45 - 0.83))
    pts = []
    for i in range(16):
        (a1, d1), (a2, d2) = L_[i - 1], L_[i]
        n1 = azv(a1, 1.0)[[0, 2]]; n2 = azv(a2, 1.0)[[0, 2]]
        pts.append(np.linalg.solve(np.array([n1, n2]), np.array([d1, d2])))
    return pts


def facet_span(apf, azc, y, gap):
    """usable u range (lo, hi) of facet azc at y: between its two chamfer corners of the actual polygon, minus a gap."""
    k = fk(azc); pts = oct_ring(apf, y); td = tdir(azc)[[0, 2]]
    u0 = float(pts[2 * k] @ td); u1 = float(pts[(2 * k + 1) % 16] @ td)
    return min(u0, u1) + gap, max(u0, u1) - gap


def S(apf, azc, pts, gap=0.9):
    """normalised outline (s in -1 .. 1 across the facet, y) -> (u, y) on the facet at each vertex's y."""
    out = []
    for s, y in pts:
        lo, hi = facet_span(apf, azc, y, gap); out.append((lo + 0.5 * (s + 1.0) * (hi - lo), y))
    return out


def hull(name, bone, y0, y1, apf, th, group, zone, role, layer=None, dy=8.0, extra=()):
    """chamfered-octagon tube y0 .. y1 (outer = facet planes, inner = planes - th), exact corners, rings every ~dy mm + at the apothem kinks."""
    ys = sorted(set([float(v) for v in np.linspace(y0, y1, max(2, int(math.ceil((y1 - y0) / dy)) + 1))] + [e for e in extra if y0 < e < y1]))
    V = []; F = []
    for y in ys:
        for (x, z) in oct_ring(apf, y):
            V.append((x, y, z))
        for (x, z) in oct_ring(apf, y, -th):
            V.append((x, y, z))
    ix = lambda i, j, inner: i * 32 + (16 if inner else 0) + (j % 16)
    for i in range(len(ys) - 1):
        for j in range(16):
            F.append((ix(i, j, 0), ix(i, j + 1, 0), ix(i + 1, j + 1, 0), ix(i + 1, j, 0)))
            F.append((ix(i, j, 1), ix(i + 1, j, 1), ix(i + 1, j + 1, 1), ix(i, j + 1, 1)))
    for i in (0, len(ys) - 1):
        for j in range(16):
            F.append((ix(i, j, 0), ix(i, j, 1), ix(i, j + 1, 1), ix(i, j + 1, 0)))
    V2, T2 = solid(np.array(V, float), F)
    part(name, bone, [(V2, T2, L_FRAME if layer is None else layer)], group, zone, role, y=[y0, y1], thickness=th)


def bolts_on(azc, apf, pts, z):
    out = []
    nrm = azv(azc, 1.0); td = tdir(azc)
    for u, y in pts:
        c = nrm * (apf(azc, y) + z) + td * u + YD * y; out.append(bolt(c, nrm, r=0.75, h=0.55))
    return out


def face_layers(X, T, azc, base):
    """per-face layers of a facet plate: top faces base, chamfers edge light, side walls / undersides gunmetal (dark seams as in the concept)."""
    tri = X[T]; nv = azv(azc, 1.0); n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-12); d = np.abs(n @ nv)
    FL = np.full(len(T), L_FRAME); FL[(d > 0.35) & (d <= 0.95)] = L_EDGE
    FL[(n @ nv) > 0.95] = base
    return FL


def plate(az, apf, pts, zb, zt, ch, gap=0.9, base=None):
    """armour plate from a normalised outline; per-face layers (top dark satin, chamfer edge light, sides gunmetal)."""
    X, T = facet_solid(az, apf, S(apf, az, pts, gap), zb, zt, ch); return (X, T, face_layers(X, T, az, L_PLATE9 if base is None else base))


def glow_line(az, apf, pts, z0=1.15, z1=1.85, w=1.1, gap=0.9):
    """thin blue light line along a normalised polyline on the facet (in a border between two raised plates)."""
    U = S(apf, az, pts, gap); return [(*facet_bar(az, apf, U[i][0], U[i][1], U[i + 1][0], U[i + 1][1], w, z0, z1), L_GLOW) for i in range(len(U) - 1)]


def spans(k, y0, y1):
    """split y0 .. y1 at the apothem kinks of facet k (planar plates)."""
    b = [y0] + [v for v in BREAKS.get(k, []) if y0 < v < y1] + [y1]; return list(zip(b[:-1], b[1:]))


# ================================================================ A: elbow block (y 26 - 58)
hull("Hull_A", "Mech_SleeveA", 26.0, 52.0, apA, 4.2, GA_, "forearm", "octagonal elbow block (wide along the elbow hinge axis)", layer=L_CORE, dy=13.0)
pcs = []
for k, az in enumerate(OCT):
    pcs.append(plate(az, apA, [(-1, 27.5), (1, 27.5), (1, 50.5), (-1, 50.5)], -0.3, 1.0, 0.4))
    if k in (2, 6):
        sg = 1.0 if k == 2 else -1.0
        pcs.append(plate(az, apA, [(-1, 29.0), (1, 29.0), (1, 40.0 + 6.0 * sg), (-1, 40.0 - 6.0 * sg)], 0.8, 2.4, 0.7, gap=2.4))
        pcs += glow_line(az, apA, [(0.0, 31.0), (0.0, 48.5)], z0=0.8, z1=2.7, w=1.6)                       # side slits (elbow-end view)
    elif k in (1, 3, 5, 7):
        pcs.append(plate(az, apA, [(-1, 33.0), (1, 30.0), (1, 47.0), (-1, 49.0)], 0.8, 1.9, 0.6, gap=2.4))
part("Plates_A", "Mech_SleeveA", pcs, GA_, "forearm", "armour plates of the elbow block (blue side slits)", nested=True)
pcs = [(*sector(52.0, 58.0, 0.0, 360.0, 28.5, 4.5, naz=64, ny=1), L_FRAME), (*sector(53.6, 56.4, 0.0, 360.0, 33.0, 0.5, naz=64, ny=1), L_EDGE)]
part("EndCollar_A", "Mech_SleeveA", pcs, GA_, "forearm", "end collar of the elbow block (rotary seam, A side)", y=[52, 58])
pcs = [(*sector(48.0, 100.0, 0.0, 360.0, 21.2, 2.2, naz=40, ny=4), L_CORE)]
for yr in (60.0, 76.0, 92.0):
    pcs.append((*sector(yr, yr + 1.6, 0.0, 360.0, 23.0, 0.4, naz=40, ny=1), L_EDGE))
part("Tube_A", "Mech_SleeveA", pcs, GA_, "forearm", "inner tube of the elbow block (seen in the stretch gap behind the B sleeve)", y=[48, 100], r_max=23.4)
core()

# ================================================================ B: rotation band / telescoping sleeve
pcs = [(*sector(48.0, 112.0, 0.0, 360.0, 24.0, 1.8, naz=48, ny=5), L_FRAME)]
for yr in np.arange(54.0, 110.0, 12.0):
    pcs.append((*sector(yr, yr + 2.0, 0.0, 360.0, 25.8, 0.4, naz=48, ny=1), L_EDGE))
pcs.append((*sector(58.6, 61.4, 0.0, 360.0, 25.8, 0.6, naz=48, ny=1), L_GLOW))
pcs.append((*sector(110.0, 192.0, 0.0, 360.0, 16.5, 2.8, naz=40, ny=6), L_FRAME))
pcs.append((*sector(108.0, 114.0, 0.0, 360.0, 18.0, 6.0, naz=40, ny=1), L_EDGE))
part("Sleeve_B", "Mech_SleeveB", pcs, GB_, "forearm", "rotation band (blue, in the seam; turns by half the twist) + telescoping sleeve under A / C",
     y=[48, 192], r_max=26.4)

# ================================================================ C: wrist section (y 62 - 197 shell)
pcs = [(*sector(62.0, 68.0, 0.0, 360.0, 27.2, 6.3, naz=64, ny=1), L_FRAME), (*sector(63.6, 66.4, 0.0, 360.0, 33.5, 0.5, naz=64, ny=1), L_EDGE)]
part("StartCollar_C", "Mech_SleeveC", pcs, GC_, "wrist", "start collar of the wrist section (rotary seam, C side)", y=[62, 68])
hull("Hull_C", "Mech_SleeveC", 68.0, 197.0, apC, 1.6, GC_, "wrist", "tapered flattened octagon hull of the wrist section (dark inner)", layer=L_CORE,
     extra=(140.0, 190.0))
pcs = []
for k, az in enumerate(OCT):
    if k == 0:                                                                                   # top face: piston channel walls
        for side in (-1.0, 1.0):
            def wall(y, side=side):
                lo, hi = facet_span(apC, az, y, 0.9); return (7.6, hi) if side > 0 else (lo, -7.6)
            a0, a1 = wall(70.0); b0, b1 = wall(195.0)
            O = [(a0, 70.0 + (6.0 if side < 0 else 0.0)), (a1, 70.0 + (0.0 if side < 0 else 6.0)), (b1, 195.0), (b0, 195.0)]
            X, T = facet_solid(az, apC, O, -0.3, 4.2, 1.2); pcs.append((X, T, face_layers(X, T, az, L_PLATE9)))
            u_in = 7.1 * side
            pcs.append((*facet_bar(az, apC, u_in, 108.0, u_in, 191.0, 0.8, -0.2, 0.6), L_GLOW))   # light line along the channel floor
        continue
    for (y0, y1) in spans(k, 70.0, 195.0):                                                       # base layer
        pcs.append(plate(az, apC, [(-1, y0 + 0.6), (1, y0 + 0.6), (1, y1 - 0.6), (-1, y1 - 0.6)], -0.3, 1.3, 0.4))
    if k in (2, 6):                                                                              # wide sides: two big plates, diagonal zig-zag border
        m = 1.0 if k == 2 else -1.0
        pcs.append(plate(az, apC, ([(-1, 72.0), (1, 72.0), (1, 124.0), (0.1, 146.0), (-1, 170.0)] if m > 0 else
                                   [(-1, 72.0), (1, 72.0), (1, 170.0), (-0.1, 146.0), (-1, 124.0)]), 1.1, 2.9, 0.8))
        pcs.append(plate(az, apC, ([(1, 130.0), (1, 193.0), (-1, 193.0), (-1, 176.0), (0.1, 152.0)] if m > 0 else
                                   [(-1, 130.0), (-0.1, 152.0), (1, 176.0), (1, 193.0), (-1, 193.0)]), 1.1, 2.9, 0.8))
        pcs += glow_line(az, apC, ([(1, 127.0), (0.1, 149.0), (-1, 173.0)] if m > 0 else [(-1, 127.0), (-0.1, 149.0), (1, 173.0)]))
        pcs.append(plate(az, apC, ([(-0.7, 84.0), (0.6, 84.0), (0.6, 110.0), (-0.7, 120.0)] if m > 0 else
                                   [(0.7, 84.0), (-0.6, 84.0), (-0.6, 110.0), (0.7, 120.0)]), 2.7, 4.1, 0.8, gap=1.6))
        pcs += [(*b, L_EDGE) for b in bolts_on(az, apC, [(0.0, 76.0), (0.0, 189.0)], 2.9)]
    elif k == 1:                                                                                 # 230: diagonal border plates
        pcs.append(plate(az, apC, [(-1, 72.0), (1, 72.0), (1, 104.0), (-1, 120.0)], 1.1, 2.9, 0.8))
        pcs.append(plate(az, apC, [(-1, 126.0), (1, 110.0), (1, 193.0), (-1, 193.0)], 1.1, 2.9, 0.8))
        pcs += glow_line(az, apC, [(-1, 123.0), (1, 107.0)])
        pcs.append(plate(az, apC, [(-0.6, 146.0), (0.7, 136.0), (0.7, 182.0), (-0.6, 182.0)], 2.7, 4.0, 0.8, gap=1.6))
    elif k == 7:                                                                                 # 140: pod face - plates before / after the pod
        pcs.append(plate(az, apC, [(-1, 72.0), (1, 72.0), (1, 100.0), (-1, 106.0)], 1.1, 2.9, 0.8))
        pcs.append(plate(az, apC, [(-1, 182.0), (1, 180.0), (1, 193.0), (-1, 193.0)], 1.1, 2.9, 0.8))
    elif k == 4:                                                                                 # bottom: long plates + recess panel
        for (y0, y1) in spans(k, 74.0, 195.0):
            pcs.append(plate(az, apC, [(-1, y0 + 2.0), (1, y0 + 2.0), (1, y1 - 2.0), (-1, y1 - 2.0)], 1.1, 2.5, 0.7, gap=1.6))
        pcs.append(plate(az, apC, [(-0.55, 84.0), (0.55, 84.0), (0.55, 134.0), (-0.55, 134.0)], 2.1, 2.7, 0.3, gap=1.6, base=L_CAV))
    else:                                                                                        # 320 / 50: plates follow the kinks
        sg = 1.0 if k == 3 else -1.0
        for (y0, y1) in spans(k, 72.0, 195.0):
            pcs.append(plate(az, apC, [(-1, y0 + 2.0 + max(0, 4 * sg)), (1, y0 + 2.0 + max(0, -4 * sg)), (1, y1 - 2.0), (-1, y1 - 2.0)], 1.1, 2.6, 0.7,
                             gap=1.4))
part("Plates_C", "Mech_SleeveC", pcs, GC_, "wrist", "long dark armour plates of the wrist section (2-3 layers, diagonal zig-zag borders with blue "
     "light lines), piston channel walls, bottom recess", nested=True)

# motor pod on the side face under the piston (facet 140): angular box sunk in the plates, six-slat blue vent
POD_AZ = OCT[7]
Opod = [(-10.0, 112.0), (6.0, 110.0), (10.0, 114.0), (10.0, 174.0), (6.5, 178.0), (-10.0, 178.0)]
pcs = [(*facet_solid(POD_AZ, apC, Opod, -0.3, 7.6, 1.6), L_FRAME),
       (*facet_solid(POD_AZ, apC, [(-7.2, 140.0), (7.2, 140.0), (7.2, 171.0), (-7.2, 171.0)], 6.9, 7.8, 0.3), L_CAV)]
for yv in np.linspace(143.5, 167.5, 6):
    pcs.append((*facet_bar(POD_AZ, apC, -5.6, yv, 5.6, yv, 1.6, 6.9, 7.9), L_GLOW))
pcs.append((*facet_solid(POD_AZ, apC, [(-8.0, 117.0), (8.0, 117.0), (8.0, 134.0), (-8.0, 134.0)], 7.3, 8.1, 0.4), L_EDGE))
pcs += [(*b, L_EDGE) for b in bolts_on(POD_AZ, apC, [(-7.4, 114.5), (7.4, 115.5), (-7.4, 175.0), (7.0, 175.0)], 7.6)]
part("Pod_C", "Mech_SleeveC", pcs, GC_, "wrist", "angular motor pod with a six-slat blue vent on the side face under the piston", az=POD_AZ, y=[110, 178])

# hydraulic piston: barrel + mount on C (fixed on the piston line), rod on the rod end bone, link rod, hinge bracket on the hand
q = SLDR[0]; R0 = np.array(q["p"]); H0 = np.array(q["target"][2]); AX = YD
td = tdir(HYD_AZ); rd = azv(HYD_AZ, 1.0); BY0, BY1, RB_ = 104.0, 176.0, 6.2
B0 = P(HYD_AZ, HYD_R, BY0); B1 = P(HYD_AZ, HYD_R, BY1)
pcs = [(*cyl(B0, B1, RB_, 24, cap0=True, cap1=False), L_FRAME),
       (*ring(B1 - AX * 4.0, B1, RB_ + 0.7, 3.15, 24), L_EDGE),
       (*ring(P(HYD_AZ, HYD_R, 158.0), P(HYD_AZ, HYD_R, 160.0), RB_ + 0.35, RB_ - 0.8, 24), L_GLOW),
       (*ring(P(HYD_AZ, HYD_R, 163.0), P(HYD_AZ, HYD_R, 165.0), RB_ + 0.35, RB_ - 0.8, 24), L_GLOW),
       (*ring(B0, B0 + AX * 3.0, RB_ + 0.5, 4.0, 24), L_EDGE),
       (*sphere(B0 - AX * 1.0, 4.6, 2), L_FRAME)]
pcs.append((*box_at(P(HYD_AZ, 31.0, 100.0), rd, td, YD, 3.0, 4.6, 4.0), L_FRAME))                 # mount block on the channel floor
for s_ in (-1.0, 1.0):
    pcs.append((*box_at(P(HYD_AZ, 34.6, 100.0) + td * s_ * 5.6, rd, td, YD, 4.6, 0.8, 3.6), L_FRAME))   # clevis cheeks
pcs.append((*cyl(P(HYD_AZ, 35.8, 100.0) - td * 7.0, P(HYD_AZ, 35.8, 100.0) + td * 7.0, 1.4, 12, step=1e3), L_BRIGHT))
part("Hyd_Barrel", "Mech_SleeveC", pcs, GC_, "wrist", "hydraulic piston barrel (blue rings) + clevis mount in the top channel", y=[96, BY1], r=RB_)
LROD = 66.0
pcs = [(*cyl(R0 - AX * LROD, R0 - AX * 4.2, 2.8, 16, step=4.0), L_BRIGHT),
       (*cyl(R0 - AX * 4.6, R0 - AX * 1.0, 3.5, 16), L_EDGE),
       (*cyl(R0 - td * 2.4, R0 + td * 2.4, 3.5, 16), L_FRAME),
       (*cyl(R0 - td * 4.9, R0 + td * 4.9, 1.3, 10, step=1e3), L_BRIGHT)]
part("Hyd_Rod", "Mech_Ana_Hyd", pcs, GC_, "wrist", "chrome piston rod + rod end (slides on the piston line)", length=LROD)
d_ = (H0 - R0) / np.linalg.norm(H0 - R0); up = azv(HYD_AZ, 1.0); sd = np.cross(d_, up); sd /= np.linalg.norm(sd); up = np.cross(sd, d_)
pcs = []
for s_ in (-1.0, 1.0):
    o = sd * s_ * 3.4
    pcs.append((*beam(R0 + o - d_ * 1.0, H0 + o + d_ * 1.0, up, 0.7, 2.0), L_FRAME))
    for c_ in (R0, H0):
        pcs.append((*cyl(c_ + sd * s_ * 2.7, c_ + sd * s_ * 4.4, 3.1, 14, step=1e3), L_EDGE))
part("Hyd_Link", "Mech_Ana_Hyd_L", pcs, GC_, "wrist", "link rod: twin flat bars rod end -> hinge on the index side of the hand", length=HYD_L)
hb = azv(HINGE[0], 1.0); ht = tdir(HINGE[0])
pcs = [(*box_at(P(HINGE[0], 38.8, HINGE[2]), hb, ht, YD, 2.8, 2.2, 3.6), L_FRAME),
       (*box_at(P(HINGE[0], 42.6, HINGE[2]), hb, ht, YD, 1.8, 2.2, 3.6), L_FRAME),
       (*cyl(H0 - sd * 2.3, H0 + sd * 2.3, 3.5, 16), L_FRAME),
       (*cyl(H0 - sd * 4.9, H0 + sd * 4.9, 1.3, 10, step=1e3), L_BRIGHT)]
part("Hyd_Hinge", "Hand.R", pcs, GH_, "hand", "link hinge bracket on the index-side face of the hand")
allow("HydLink~Rod", "Mech_Ana_Hyd", "Mech_Ana_Hyd_L", f2arm(R0) * MM, 8.0)
allow("HydLink~Hand", "Mech_Ana_Hyd_L", "Hand.R", f2arm(H0) * MM, 9.0)          # hinge bracket = clevis, every corner within 8.2 mm

# three-ring wrist module (on C, turns with the hand): inner hub (closed), blue groove ring, plain ring, gear-tooth ring; the three rings are
# open over the katana side (az 352 .. 75), the open ends closed by two clamp blocks.  The stack ends at y 228.5: the hand (dorsal plate,
# little-finger tendon) reaches y 232 at r 28 - 32 in the deepest wrist bends (tools/c9_handdump.py -> evidence/hand_pts_v09.json, swept over
# the 16 actions' hand-to-wrist-section transforms).
RZ0, RZ1 = 75.0, 352.0


def band_c(y0, y1, r_out, n=72):
    return sector(y0 - 7.0, y1 - 7.0, RZ0, RZ1, 21.2, r_out - 21.2, naz=n, ny=1)


def revolve(prof, seg=32):
    """closed solid of revolution about the forearm axis from a closed profile [(rho, y), ...]."""
    n = len(prof); V = []
    for k in range(seg):
        a = 2.0 * math.pi * k / seg
        for rho, y in prof:
            V.append((-math.sin(a) * rho, y, -math.cos(a) * rho))
    F = [((k * n + i), (k * n + (i + 1) % n), (((k + 1) % seg) * n + (i + 1) % n), (((k + 1) % seg) * n + i)) for k in range(seg) for i in range(n)]
    return solid(np.array(V, float), F)


def socket_profile(ro=13.0, ri=9.4, th_max=64.0, rho_in=4.0, y_base=233.5, rho_base=10.0):
    """ball socket concentric with the wrist pivot (y 250): outer sphere ro, inner sphere ri (> the hand's wrist ball r 8.5), open above
    th_max (polar angle from -y), on a stem down to the neck cap at y_base."""
    th0 = math.degrees(math.asin(rho_base / ro)); th1 = math.degrees(math.asin(rho_in / ri))
    out = [(rho_in, y_base), (rho_base, y_base)]
    out += [(ro * math.sin(math.radians(t)), 250.0 - ro * math.cos(math.radians(t))) for t in np.linspace(th0, th_max, 6)]
    out += [(ri * math.sin(math.radians(t)), 250.0 - ri * math.cos(math.radians(t))) for t in np.linspace(th_max, th1, 6)]
    return out


pcs = [(*sector(194.0, 229.5, 0.0, 360.0, 16.0, 5.5, naz=48, ny=2), L_CORE),
       (*band_c(205.0, 208.0, 30.5), L_FRAME), (*band_c(208.0, 211.6, 28.6), L_FRAME), (*band_c(211.6, 213.2, 30.5), L_FRAME),
       (*band_c(213.2, 214.5, 29.4), L_FRAME), (*sector(201.3, 204.3, RZ0 + 1.0, RZ1 - 1.0, 28.55, 0.6, naz=72, ny=1), L_GLOW),
       (*sector(229.5, 233.5, 0.0, 360.0, 10.0, 13.0, naz=48, ny=1), L_FRAME),                 # neck cap toward the hand (r <= 23: the hand
       (*sector(230.2, 231.4, 0.0, 360.0, 22.9, 0.5, naz=48, ny=1), L_EDGE),                  # reaches y 236 at r 20 - 24)
       (*sector(233.4, 234.0, 0.0, 360.0, 10.0, 1.6, naz=48, ny=1), L_BRIGHT),
       (*revolve(socket_profile()), L_FRAME)]
part("Ring1_C", "Mech_SleeveC", pcs, GC_, "wrist", "wrist module: inner hub + blue groove ring + neck cap + ball socket round the hand's wrist ball",
     y=[194, 246])
pcs = [(*band_c(215.3, 216.3, 29.6), L_EDGE), (*band_c(216.3, 223.7, 30.6), L_EDGE), (*band_c(223.7, 224.7, 29.6), L_EDGE)]
part("Ring2_C", "Mech_SleeveC", pcs, GC_, "wrist", "wrist module: plain ring", y=[208.3, 217.7])
s_t = 360.0 / 48.0


def gear_r(y, a):
    u = (a % s_t) / s_t; tip = 31.2 if y < 227.5 else 30.4
    if 0.3 <= u <= 0.7:
        return tip
    if 0.22 <= u < 0.3 or 0.7 < u <= 0.78:
        return 0.5 * (29.4 + tip)
    return 29.4


pcs = [(*sector(218.5, 227.5, RZ0, RZ1, 21.2, lambda y, a: gear_r(218.6, a) - 21.2, naz=int((RZ1 - RZ0) / s_t) * 8, ny=1), L_BRIGHT),
       (*sector(227.5, 228.5, RZ0, RZ1, 21.2, lambda y, a: gear_r(228.0, a) - 21.2, naz=int((RZ1 - RZ0) / s_t) * 8, ny=1), L_BRIGHT)]
part("Ring3_C", "Mech_SleeveC", pcs, GC_, "wrist", "wrist module: gear-tooth ring (48 teeth, r 31.2)", y=[218.5, 228.5], teeth=48)
pcs = []
for az, sg in ((RZ0, 1.0), (RZ1, -1.0)):                                                         # clamp blocks closing the open ring ends
    a_in = az + sg * 4.0; rr = azv(a_in, 1.0); tt = tdir(a_in)
    pcs.append((*box_at(P(a_in, 26.0, 213.2), rr, tt, YD, 4.6, 4.2, 15.4), L_FRAME))
    pcs.append((*box_at(P(az - sg * 0.4, 25.6, 213.2), rr, tt, YD, 3.6, 0.5, 13.6), L_EDGE))
    for yb in (203.0, 223.0):
        pcs.append((*bolt(P(a_in, 30.5, yb), rr, r=1.0, h=0.7), L_BRIGHT))
part("RingClamp_C", "Mech_SleeveC", pcs, GC_, "wrist", "clamp blocks closing the open ends of the three rings (katana side)")
if "Wrist_Ring" in PARTS:                       # the VARCO gimbal is replaced by the ring module
    del PARTS["Wrist_Ring"]
LOG["notes"].append("v09: Wrist_Ring (v03 VARCO gimbal) removed - replaced by the three-ring wrist module")

# slider-crank evidence over every sampled pose: rod end travel on the piston line, link length residual
HA = np.append(q["H_arm"] * MM, 1.0); TA = np.append(q["T_arm"] * MM, 1.0); ys, res, offl = [], [], []
TFi = np.linalg.inv(M_np(TFA))
for ps in POSES:
    Rw = (ps["W"]["Mech_Ana_Hyd"] @ HA)[:3]; Tw = (ps["W"]["Mech_Ana_Hyd_T"] @ TA)[:3]
    res.append(float(np.linalg.norm(Rw - Tw)) / MM - HYD_L)
    Rc = TFi @ np.linalg.inv(ps["W"]["Mech_SleeveC"]) @ np.append(Rw, 1.0); Rc = Rc[:3] / MM
    ys.append(float(Rc[1])); offl.append(float(np.linalg.norm(Rc - P(HYD_AZ, HYD_R, Rc[1]))))
ANA_LOG["slider_Mech_Ana_Hyd"] = {"rod_end_y_range_mm": [round(min(ys), 2), round(max(ys), 2)], "rest_y": round(HYD_Y0, 2),
                                  "link_length_residual_mm": [round(min(res), 3), round(max(res), 3)], "off_line_max_mm": round(max(offl), 3),
                                  "barrel_y": [BY0, BY1], "rod_length": LROD, "rod_back_end_min_y": round(min(ys) - LROD, 1),
                                  "rod_in_barrel_at_max_mm": round(BY1 - (max(ys) - LROD), 1)}
ANA_LOG["forearm_v09"] = FA
