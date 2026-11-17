# v09 ideas: shared geometry helpers for tools/c9_i<N>_parts.py (exec'd inside c9_anatomy_parts.py, after the helper bones exist).
# Forearm frame (Forearm.R rest, mm): y 0 elbow -> 250 hand head (= wrist pivot); azimuth az as azv(): az 0 = -Z.  At rest the hand frame is
# the forearm frame turned 90 deg about y (hand x = forearm z, hand z = -forearm x), so hand-mounted parts are also written in forearm-frame
# coordinates (bone "Hand.R", TF = TFA); the dorsal side of the hand is forearm az ~270, the palm az ~90.
# Rotation-safe layering of the three forearm bones (A twists 0, B half, C fully; A-C up to 79 deg): overlap along y is separated radially:
#     y 93 - 150   A parts r >= 28.5, B parts r <= 28.2 ;  y 140 - 200   B parts r >= 24.2, C parts r <= 21.4 (cylinders / hoses / core inside)
# Katana map (work/kmap.py, Attack3 + GuardEnter / Hold / HitHeavy): the hilt passes the wrist at forearm az 0 - 90 (C: 0 - 11 mm at r 22 - 34,
# hand: 0 - 6 mm at hand az 105 - 195 = forearm az 15 - 105); free (> 20 mm): forearm az 105 - 330.
# Game camera azimuth about the forearm: guard A 174 / B 203 / C 233, Combo3 f0 205 / 167 / 130 -> silhouette edges in the guard at az ~113 / ~293.

def P(az, r, y):
    return np.array([0.0, y, 0.0]) + azv(az, r)


def tdir(az):
    a = math.radians(az); return np.array([-math.cos(a), 0.0, math.sin(a)])


YD = np.array([0.0, 1.0, 0.0])


def sector(y0, y1, az0, az1, rin, t, naz=None, ny=None):
    """curved panel / beam between azimuths az0 < az1 and y0 < y1: inner radius rin(y, az), thickness t(y, az) (callables or numbers) ->
    closed solid (V, T).  Grid ~5 mm so no triangle is long (contact tests locate hits by triangle)."""
    fr = rin if callable(rin) else (lambda y, a, v=rin: v); ft = t if callable(t) else (lambda y, a, v=t: v)
    naz = naz or max(2, int(math.ceil(math.radians(az1 - az0) * 30.0 / 5.0))); ny = ny or max(1, int(math.ceil((y1 - y0) / 5.0)))
    ys = np.linspace(y0, y1, ny + 1); azs = np.linspace(az0, az1, naz + 1); W = naz + 1
    Vi = [P(a, fr(y, a), y) for y in ys for a in azs]; Vo = [P(a, fr(y, a) + ft(y, a), y) for y in ys for a in azs]
    V = np.array(Vi + Vo); N = len(Vi); ix = lambda i, j: i * W + j; F = []
    for i in range(ny):
        for j in range(naz):
            F += [(ix(i, j), ix(i, j + 1), ix(i + 1, j + 1), ix(i + 1, j)), (N + ix(i, j), N + ix(i + 1, j), N + ix(i + 1, j + 1), N + ix(i, j + 1))]
    for j in range(naz):
        F += [(ix(0, j), N + ix(0, j), N + ix(0, j + 1), ix(0, j + 1)), (ix(ny, j), ix(ny, j + 1), N + ix(ny, j + 1), N + ix(ny, j))]
    for i in range(ny):
        F += [(ix(i, 0), ix(i + 1, 0), N + ix(i + 1, 0), N + ix(i, 0)), (ix(i, naz), N + ix(i, naz), N + ix(i + 1, naz), ix(i + 1, naz))]
    return solid(V, F)


def slice_y(V, T, step):
    V2, T2 = slice_x(V[:, [1, 0, 2]], T, step); return V2[:, [1, 0, 2]], T2


def surf_strip(az0, y0, az1, y1, w, r_in, t):
    """straight member lying on the cylinder r_in (a helix in 3D): from (az0, y0) to (az1, y1), width w, radial depth t (flat frame + twrap)."""
    R = r_in; V, T = strip((math.radians(az0) * R, y0), (math.radians(az1) * R, y1), w, 0.0, t)
    V, T = slice_x(V, T, 3.0); V, T = slice_y(V, T, 5.0)
    return twrap(V, R, lambda y: np.full(np.shape(y), R)), T


def poly_r(R, n, ph=0.0):
    """polar radius of a regular n-gon with apothem R (flats centred on ph + k*360/n deg)."""
    s = 360.0 / n
    return lambda y, a: R / math.cos(math.radians(((a - ph + 0.5 * s) % s) - 0.5 * s))


def bolt(c, n, r=1.25, h=0.9):
    n = np.asarray(n, float); n = n / np.linalg.norm(n); return cyl(c - n * 0.3, c + n * h, r, 6, step=1e3)


def beam(p0, p1, up, hw, hh):
    """straight box beam p0 -> p1, half width hw (across), half height hh (along `up`)."""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); d = (p1 - p0) / np.linalg.norm(p1 - p0)
    u = np.asarray(up, float); u = u - d * u.dot(d); u /= np.linalg.norm(u); s = np.cross(d, u)
    return box_at(0.5 * (p0 + p1), u, s, d, hh, hw, 0.5 * float(np.linalg.norm(p1 - p0)))


def edge_tube(pts, r, seg=10):
    """tube along a polyline (rolled plate edge / cable run), split ~4 mm."""
    pts = [np.asarray(p, float) for p in pts]; out = []
    for p0, p1 in zip(pts[:-1], pts[1:]):
        out.append(cyl(p0, p1, r, seg, step=4.0))
    for p in pts[1:-1]:
        out.append(sphere(p, r, 1))
    return merge(*out)


def gear_ring(y0, y1, r_root, r_tip, teeth, ph=0.0, r_in=None, tooth_frac=0.45):
    """spur ring gear around the forearm axis (external teeth): body r_in .. r_root, trapezoid teeth to r_tip."""
    s = 360.0 / teeth
    def rf(y, a):
        u = ((a - ph) % s) / s
        if u < 0.5 * (1 - tooth_frac) - 0.08 or u > 0.5 * (1 + tooth_frac) + 0.08:
            return r_root
        if 0.5 * (1 - tooth_frac) <= u <= 0.5 * (1 + tooth_frac):
            return r_tip
        return 0.5 * (r_root + r_tip)
    ri = r_in if r_in is not None else r_root - 2.0
    return sector(y0, y1, 0.0, 360.0, ri, lambda y, a: rf(y, a) - ri, naz=teeth * 6, ny=max(1, int(math.ceil((y1 - y0) / 4.0))))


def disc_gear(c, axis, r_root, r_tip, teeth, half_w, r_hole=0.0):
    """small spur gear (pinion) centred at c, axis `axis`, face width 2*half_w (arm or forearm coordinates)."""
    c = np.asarray(c, float); ax = np.asarray(axis, float); ax /= np.linalg.norm(ax)
    t = np.array([1.0, 0, 0]) if abs(ax[0]) < 0.9 else np.array([0, 0, 1.0]); u = np.cross(ax, t); u /= np.linalg.norm(u); w = np.cross(ax, u)
    n = teeth * 4; ang = np.linspace(0, 2 * np.pi, n, endpoint=False); rr = np.array([r_tip if (k % 4) in (1, 2) else r_root for k in range(n)])
    ring = lambda h, rad: [c + ax * h + rad[k] * (math.cos(ang[k]) * u + math.sin(ang[k]) * w) for k in range(n)]
    V = ring(-half_w, rr) + ring(half_w, rr) + [c - ax * half_w, c + ax * half_w]; F = []
    for k in range(n):
        j = (k + 1) % n; F += [(k, j, n + j, n + k), (2 * n, j, k), (2 * n + 1, n + k, n + j)]
    return solid(np.array(V), F)


FA = {}                                            # part log: role, bone, geometry


def part(name, bone, pieces, group, zone, role, nested=False, TF=None, **geo):
    add_ana(name, bone, TFA if TF is None else TF, pieces, group, zone, nested=nested)
    FA[name] = dict(role=role, bone=bone, **geo)


GA_, GB_, GC_, GH_ = "CA8_Forearm", "CA8_Forearm", "CA8_Wrist", "CA8_Hand"
WRIST = np.array([0.0, 250.0, 0.0])                # wrist pivot (Hand.R head), forearm frame


def f2arm(p):
    """forearm-frame mm -> armature rest mm."""
    return np.array((TFA @ Vector((p[0] * MM, p[1] * MM, p[2] * MM)))[:]) / MM


def drange(bone_a, pa_arm, bone_b, pb_arm):
    """min / max distance (mm) between a point on bone_a and a point on bone_b (armature rest mm) over every sampled pose."""
    A = np.append(np.asarray(pa_arm) * MM, 1.0); B = np.append(np.asarray(pb_arm) * MM, 1.0); D = []
    for ps in POSES:
        D.append(float(np.linalg.norm((ps["W"][bone_a] @ A)[:3] - (ps["W"][bone_b] @ B)[:3])) / MM)
    return min(D), max(D)


def piston3(q, rb, rm, rr, group, zone, role, ball=None, ov=6.0):
    """3-stage piston geometry on the bones of a PIST entry (c9_anatomy_rig.py): barrel (<name>_PB) closed at the a end, middle sleeve
    (<name>_PM), rod (<name>_PR) with ball ends; lengths from the distance range over all poses so that the stages never hit the end caps /
    balls (Dmin) and still overlap by >= ov mm (Dmax)."""
    n = q["name"]; A = q["A_arm"]; B = q["B_arm"]; ba, bb = q["a"][0], q["b"][0]
    Dmin, Dmax = drange(ba, A, bb, B); D0 = float(np.linalg.norm(B - A)); d = (B - A) / D0
    ball = ball or rb * 0.75; cap = ball + 2.0
    Lb = Dmin - ball - 3.0; Lr = Dmin - cap - 1.5; Lm = Dmin - 2.0 * cap - 2.0
    cover = min(Lb - (Dmax / 2 - Lm / 2), (Dmax / 2 + Lm / 2) - (Dmax - Lr))
    I4 = Matrix.Identity(4); pm = 0.5 * (A + B)
    part(n + "_Barrel", n + "_PB", [(*cyl(A + d * cap, A + d * Lb, rb, 20, cap0=True, cap1=False), L_PLATE), (*sphere(A, ball, 2), L_EDGE),
                                    (*cyl(A, A + d * (cap + 0.2), ball * 0.55, 10), L_BRIGHT), (*ring(A + d * (Lb - 2.4), A + d * Lb, rb + 0.7, rm + 0.4, 20), L_EDGE),
                                    (*ring(A + d * (Lb - 4.4), A + d * (Lb - 3.0), rb + 0.4, rb - 0.6, 20), L_GLOW),
                                    (*ring(A + d * cap, A + d * (cap + 2.5), rb + 0.6, rb - 0.8, 20), L_EDGE)], group, zone, role + " (barrel)", TF=I4, r=rb, length=round(Lb - cap, 1))
    part(n + "_Mid", n + "_PM", [(*cyl(pm - d * 0.5 * Lm, pm + d * 0.5 * Lm, rm, 16, cap0=False, cap1=False), L_FRAME)], group, zone, role + " (middle)", TF=I4,
         r=rm, length=round(Lm, 1))
    part(n + "_Rod", n + "_PR", [(*cyl(B - d * (ball + 0.5), B - d * Lr, rr, 14, step=4.0), L_BRIGHT), (*sphere(B, ball, 2), L_EDGE)], group, zone,
         role + " (rod)", TF=I4, r=rr, length=round(Lr - ball, 1))
    allow(n + "~a", ba, n + "_PB", A * MM, ball + 6.0); allow(n + "~b", bb, n + "_PR", B * MM, ball + 6.0)
    ANA_LOG["piston_" + n] = {"rest_mm": round(D0, 1), "range_mm": [round(Dmin, 1), round(Dmax, 1)], "barrel": round(Lb - cap, 1), "middle": round(Lm, 1),
                              "rod": round(Lr - ball, 1), "overlap_at_max_mm": round(cover, 1), "radii": [rb, rm, rr]}
    if cover < 2.0:
        LOG["notes"].append("piston %s: overlap at max %.1f mm < 2" % (n, cover))
    return A, B, d


def str_tube(q, radius, group, zone, role, strands=1, layer=None, seg=10):
    """straight (or braided) member along a STR entry at rest; the bone stretches it (Stretch To, no volume change)."""
    n = q["name"]; A = q["A_arm"]; B = q["B_arm"]; o, a, u, w, L = frame_from(A, B); out = []
    if strands == 1:
        out.append(cyl(A, B, radius, seg, step=4.0))
    else:
        for s in range(strands):
            def cen(t, s=s):
                phi = 2 * np.pi * s / strands + 1.5 * 2 * np.pi * t; return o + a * L * t + radius * (math.cos(phi) * u + math.sin(phi) * w)
            out.append(tube_path(o, a, u, w, L, cen, lambda t: radius * 0.9, np.linspace(0.0, 1.0, max(12, int(L / 3.5))), 8))
    V, T = merge(*out)
    part(n, n, [(V, T, L_CORE if layer is None else layer)], group, zone, role, TF=Matrix.Identity(4), r=radius, length=round(L, 1))
    allow(n + "~a", q["a"][0], n, A * MM, radius + 6.0); allow(n + "~b", q["b"][0], n, B * MM, radius + 6.0)
    return A, B


def shrink_wrist_ring(k):
    """scale the v03 VARCO wrist gimbal ring (Wrist_Ring, on Mech_SleeveC) about its centre by k in its two cross directions (the idea's own
    wrist structure carries the joint; the pistons / actuator pass over it).  Note: joint allowances are one per bone pair (the first entry of
    JOINTS wins, tools/c9_check.py), so the wrist keeps its v03 allowance radius of 30 mm round the pivot - nothing here widens it."""
    p = PARTS["Wrist_Ring"]; p["sx"] *= k; p["sz"] *= k


def forearm_cylinders(RBR=6.2, RMD=4.6, RRD=3.2, LB=92.0, LM=84.0, LR=93.0, ball=3.6):
    """the CYLS entries of the rig: three-stage cylinder between the A carriage and the C carriage (v08b), clevis forks with blue pin caps."""
    for k, c_ in enumerate(CYLS):
        az = c_["az"]; pa, pc = PT["P%d" % k]; D = float(np.linalg.norm(pc - pa)); d = (pc - pa) / D; pm = 0.5 * (pa + pc)
        rd = azv(az, 1.0); td = tdir(az); mouth = pa + d * LB; fw = ball + 1.0
        part("Cyl_Barrel_%d" % k, "Mech_Ana_PB_%d" % k,
             [(*cyl(pa + d * 10.0, mouth, RBR, 24, cap0=True, cap1=False), L_PLATE), (*sphere(pa, ball, 2), L_EDGE), (*cyl(pa, pa + d * 10.2, 2.2, 12), L_BRIGHT),
              (*ring(mouth - d * 3.0, mouth, RBR + 0.7, RMD + 0.4, 24), L_EDGE), (*ring(mouth - d * 5.2, mouth - d * 3.6, RBR + 0.4, RBR - 0.6, 24), L_GLOW),
              (*ring(pa + d * 10.0, pa + d * 14.0, RBR + 0.6, RBR - 0.7, 24), L_EDGE),
              (*strip_line(pa + d * 20.0 + rd * (RBR - 0.1), mouth - d * 10.0 + rd * (RBR - 0.1), rd, 1.4, 0.5), L_GLOW)],
             GA_, "forearm", "cylinder barrel (light satin, blue sight line and seal ring), ball joint at the elbow end", r=RBR, length=LB - 10.0)
        part("Cyl_Mid_%d" % k, "Mech_Ana_PM_%d" % k, [(*cyl(pm - d * 0.5 * LM, pm + d * 0.5 * LM, RMD, 20, cap0=False, cap1=False), L_FRAME)],
             GA_, "forearm", "cylinder middle stage (gunmetal)", r=RMD, length=LM)
        part("Cyl_Rod_%d" % k, "Mech_Ana_PR_%d" % k, [(*cyl(pc - d * 5.0, pc - d * LR, RRD, 16, step=4.0), L_BRIGHT), (*sphere(pc, ball, 2), L_EDGE),
                                                      (*cyl(pc, pc - d * 5.2, 2.0, 10), L_BRIGHT)], GC_, "wrist", "piston rod (chrome), ball joint at the wrist end",
             r=RRD, length=LR - 5.0)
        for nm, bn, p, sgn, grp, zn in (("Carriage_A_%d" % k, "Mech_Ana_PA_%d" % k, pa, 1.0, GA_, "forearm"), ("Carriage_C_%d" % k, "Mech_Ana_PC_%d" % k, pc, -1.0, GC_, "wrist")):
            pcs = [(*box_at(p - d * sgn * 1.0, rd, td, YD, 2.4, fw + 1.3, 3.0), L_FRAME)]
            for s in (-1, 1):
                pcs.append((*box_at(p + d * sgn * 3.0 + td * s * fw, rd, td, d, 3.8, 0.8, 4.5), L_FRAME))
                pcs.append((*cyl(p + td * s * (fw + 0.6), p + td * s * (fw + 1.5), 1.9, 12, step=1e3), L_GLOW))
            pcs.append((*cyl(p - td * (fw + 0.8), p + td * (fw + 0.8), 1.2, 10, step=1e3), L_EDGE))
            part(nm, bn, pcs, grp, zn, "carriage + clevis fork + pin (blue caps) of the %s end" % ("elbow" if sgn > 0 else "wrist"))
        allow("PB%d~PA" % k, "Mech_Ana_PA_%d" % k, "Mech_Ana_PB_%d" % k, tfa_arm(pa), 9.0)
        allow("PR%d~PC" % k, "Mech_Ana_PC_%d" % k, "Mech_Ana_PR_%d" % k, tfa_arm(pc), 9.0)
        allow("PA%d~A" % k, "Mech_SleeveA", "Mech_Ana_PA_%d" % k, tfa_arm(pa), 9.0)
        allow("PC%d~C" % k, "Mech_SleeveC", "Mech_Ana_PC_%d" % k, tfa_arm(pc), 12.0)
        allow("PB%d~A" % k, "Mech_SleeveA", "Mech_Ana_PB_%d" % k, tfa_arm(pa), 7.0)
        allow("PR%d~C" % k, "Mech_SleeveC", "Mech_Ana_PR_%d" % k, tfa_arm(pc), 7.0)
        ANA_LOG["cylinder_%d" % k] = {"az_deg": az, "rest_length_mm": round(D, 1), "barrel_end_mm": LB, "middle_mm": LM, "rod_mm": LR,
                                      "radii_mm": {"barrel": RBR, "middle": RMD, "rod": RRD}}


def forearm_hoses(sr=1.2):
    for k, h_ in enumerate(HOSES):
        ha, hc = PT["H%d" % k]; D = float(np.linalg.norm(hc - ha)); o, a, u, w, L = frame_from(ha, hc); strands = []
        for s in range(3):
            def cen(t, s=s):
                phi = 2 * np.pi * s / 3 + 1.5 * 2 * np.pi * t; return o + a * L * t + 1.3 * (math.cos(phi) * u + math.sin(phi) * w)
            strands.append(tube_path(o, a, u, w, L, cen, lambda t: sr, np.linspace(0.0, 1.0, 40), 8))
        Vh, Th = merge(*strands)
        part("Hose_%d" % k, "Mech_Ana_H_%d" % k, [(Vh, Th, L_CORE)], GA_, "forearm", "braided hose bundle (3 strands), stretches with the arm")
        allow("H%d~A" % k, "Mech_SleeveA", "Mech_Ana_H_%d" % k, tfa_arm(ha), 6.0)
        allow("H%d~C" % k, "Mech_SleeveC", "Mech_Ana_H_%d" % k, tfa_arm(hc), 6.0)
        ANA_LOG["hose_%d" % k] = {"az_deg": h_["az"], "rest_length_mm": round(D, 1), "strands": 3, "strand_r": sr}


def core(yA=(30.0, 160.0), yC=(50.0, 212.0)):
    """inner spine: core tube on A, core rod on C sliding / turning inside it."""
    cp = [(*ring((0, y0, 0), (0, y0 + 10.0, 0), 5.0, 4.2, 16), L_CORE) for y0 in np.arange(yA[0], yA[1], 10.0)]
    part("Core_A", "Mech_SleeveA", cp + [(*ring((0, 70.0, 0), (0, 74.0, 0), 6.0, 4.9, 16), L_EDGE)], GA_, "forearm", "core tube (A)")
    part("Core_C", "Mech_SleeveC", [(*cyl((0, yC[0], 0), (0, yC[1], 0), 3.6, 14), L_BRIGHT)], GC_, "wrist", "core rod (C)")
