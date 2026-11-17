# v08b forearm (exec'd inside c8b_anatomy_parts.py): a structural frame around one exposed hydraulic press cylinder, composed for the guard view.
# Concept: VARCO concept VC_A1 (muscle plate on top, truss side beam below, open side with the cylinder) + VC_B2 (stepped lames, blue pin caps).
#
# Forearm frame (Forearm.R rest, mm): y 0 elbow -> 250 hand head; azimuth az as azv(): az 0 = -Z.  Game camera azimuth about the forearm axis
# (work/camaz.py): guard (GuardHold) A 174 / B 203 / C 233 deg, Combo3 f0 205 / 167 / 130; the top of the guard screen is az ~309 (segment B),
# its lower edge az ~129.  First layout (preview 1) put the open side at az 195: the guard camera looked into the shaded underside (dark), so
# the whole layout is turned by ROT = +30 deg toward the lit top: open side / cylinder az 225, plates 268 - 380, truss beam 134 - 178.
# Three bones carry the frame: A = Mech_SleeveA (elbow .. y 150), B = Mech_SleeveB (twists half, slides 2 -> 49.5 mm along y with ARM_STRETCH),
# C = Mech_SleeveC (twists fully, slides twice that).  Relative twist A-B up to ~40 deg, A-C ~79 deg, so wherever two segments overlap along y
# they are separated radially (rotation-safe), never by azimuth:
#     y 93 - 150   A parts r >= 28.5 (outside)   B parts r <= 28.2 (inside)
#     y 140 - 200  B parts r >= 24.2             C parts r <= 21.4
#     cylinder / hoses / core: radius <= 23.9 (cylinder axis r 17, barrel r 6.2, mouth ring 6.9; hoses r 13 + 2.6; core r 5)
# The stretch gaps are covered by length: B starts at y 98 under A (A ends at 150 -> 3 mm left at the full 49.5 mm), C starts at y 140 under B.
# Value layers: 1 satin plates, 2 gunmetal frame, 3 dark (core, hoses), 4 blue glow, 5 cavity, 6 edge light, 7 bright metal.

ROT = 30.0
def P(az, r, y):
    return np.array([0.0, y, 0.0]) + azv(az, r)


def tdir(az):
    a = math.radians(az); return np.array([-math.cos(a), 0.0, math.sin(a)])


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


def octo(R, ph=22.5):
    """polar radius of a regular octagon with apothem R (flats centred on ph + k*45 deg)."""
    return lambda y, a: R / math.cos(math.radians(((a - ph + 22.5) % 45.0) - 22.5))


def bolt(c, n, r=1.25, h=0.9):
    n = np.asarray(n, float); n = n / np.linalg.norm(n); return cyl(c - n * 0.3, c + n * h, r, 6, step=1e3)


def beam(p0, p1, up, hw, hh):
    """straight box beam p0 -> p1, half width hw (across), half height hh (along `up`)."""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); d = (p1 - p0) / np.linalg.norm(p1 - p0)
    u = np.asarray(up, float); u = u - d * u.dot(d); u /= np.linalg.norm(u); s = np.cross(d, u)
    return box_at(0.5 * (p0 + p1), u, s, d, hh, hw, 0.5 * float(np.linalg.norm(p1 - p0)))


FA = {}                                            # part log: role, bone, geometry


def part(name, bone, pieces, group, zone, role, nested=False, **geo):
    add_ana(name, bone, TFA, pieces, group, zone, nested=nested)
    FA[name] = dict(role=role, bone=bone, **geo)


GA_, GB_, GC_ = "CA8_Forearm", "CA8_Forearm", "CA8_Wrist"

# ================================================================ A (Mech_SleeveA): elbow collar, muscle plate, truss side beam, ribs, rails
# -- elbow collar: round inner ring + D-shaped outer shell (flat face at az 115 on the truss side), blue groove
D_FLAT, D_R, D_C = 115.0 + ROT, 31.5, 28.0          # flat at distance 28 from the axis, round part radius 31.5
d_out = lambda y, a: min(D_R, D_C / max(math.cos(math.radians(a - D_FLAT)), 1e-3)) if abs(((a - D_FLAT + 180) % 360) - 180) < 89 else D_R
pcs = [(*band(24.0, 44.0, 27.2, 21.5, 48), L_FRAME)]
for a0 in (D_FLAT, D_FLAT + 180.0):
    pcs.append((*sector(25.0, 43.0, a0, a0 + 180.0, 27.0, lambda y, a: d_out(y, a) - 27.0, naz=36, ny=4), L_FRAME))
    pcs.append((*sector(32.5, 35.0, a0, a0 + 180.0, lambda y, a: d_out(y, a) - 0.7, 1.0, naz=36, ny=1), L_GLOW))       # blue groove (inset)
    pcs.append((*sector(25.0, 26.6, a0, a0 + 180.0, lambda y, a: d_out(y, a) - 0.2, 0.9, naz=36, ny=1), L_EDGE))      # edge lips
    pcs.append((*sector(41.4, 43.0, a0, a0 + 180.0, lambda y, a: d_out(y, a) - 0.2, 0.9, naz=36, ny=1), L_EDGE))
for az in (95.0 + ROT, 135.0 + ROT):                                                                                     # bracket ears on the flat
    c = P(az, 31.0, 34.0); pcs.append((*box_at(c, azv(az, 1.0), tdir(az), np.array([0, 1.0, 0]), 2.0, 2.4, 5.0), L_FRAME))
    pcs.append((*bolt(P(az, 33.0, 34.0), azv(az, 1.0)), L_EDGE))
part("Collar_Elbow", "Mech_SleeveA", pcs, GA_, "forearm", "elbow collar: D-section ring that carries the truss beam, the cylinder rails and the hose ports",
     y=[24, 44], r_max=D_R, d_flat_az=D_FLAT)

# -- cylinder rails (elbow end): web from the collar inner ring + two rails along y at az 195 (the carriage of Mech_Ana_PA_0 slides between)
AZC = SAT_AZ[0]; rdc = azv(AZC, 1.0); tdc = tdir(AZC); yd = np.array([0, 1.0, 0])
pcs = [(*box_at(P(AZC, 16.5, 40.5), rdc, tdc, yd, 5.5, 7.4, 2.5), L_FRAME)]
for s in (-1, 1):
    pcs.append((*box_at(P(AZC, RS, 49.5) + tdc * s * 6.2, rdc, tdc, yd, 2.6, 0.7, 6.5), L_EDGE))      # y 43 - 56 (barrel starts >= 57)
part("Rails_A", "Mech_SleeveA", pcs, GA_, "forearm", "guide rails of the elbow-end carriage (elbow flexion slides it +-3 mm)", y=[38, 59])

# -- hose ports on the collar (blue ferrules)
pcs = []
for az in HOSE_AZ:
    pcs.append((*box_at(P(az, 18.0, 40.0), azv(az, 1.0), tdir(az), yd, 3.6, 2.2, 2.0), L_FRAME))
    pcs.append((*ring(P(az, RH, 43.5), P(az, RH, 47.0), 3.7, 2.7, 16), L_GLOW))
part("HosePorts_A", "Mech_SleeveA", pcs, GA_, "forearm", "hose ports: the braided hoses leave the collar here (blue ferrules)", az=list(HOSE_AZ))

# -- muscle plate (outer layer, top / outer side) in two overlapping lames: the front lame (az 238 - 302) and the raised rear lame (az 298 - 350,
#    0.9 mm higher, its own edge lip over the front one); crowned, bulging near the elbow, tapering to y 150; one under-lame stepped out
#    below the front edge; two straps over both, bolted down to the ribs
PA0, PAS, PA1, PY0, PY1 = 238.0 + ROT, 298.0 + ROT, 350.0 + ROT, 46.0, 150.0
bulge = lambda y: 2.6 * math.exp(-((y - 80.0) / 30.0) ** 2)
crown = lambda a: math.sin(math.pi * min(max((a - PA0) / (PA1 - PA0), 0.0), 1.0)) ** 0.7
pr_in = lambda y, a: 29.0 + bulge(y) * crown(a) - 0.5 * (y - PY0) / (PY1 - PY0) + (0.9 if a >= PAS else 0.0)
pl_out = lambda y, a: pr_in(y, a) + 2.0
pcs = [(*sector(PY0, PY1, PA0, PAS + 4.0, lambda y, a: pr_in(y, min(a, PAS - 0.01)), 2.0, naz=13, ny=21), L_PLATE),
       (*sector(PY0 + 2.0, PY1 - 2.0, PA0, PA0 + 3.2, lambda y, a: pl_out(y, a) - 0.4, 0.8, naz=2, ny=20), L_EDGE)]
for y in (PY0 + 5.0, 100.0, PY1 - 5.0):
    pcs.append((*bolt(P(PA0 + 6.0, pl_out(y, PA0 + 6.0), y), azv(PA0 + 6.0, 1.0)), L_EDGE))
part("Plate_A", "Mech_SleeveA", pcs, GA_, "forearm", "muscle plate, front lame: main outer armour, crowned, bulges 2.6 mm near y 80, tapers",
     nested=True, az=[PA0, PAS + 4.0], y=[PY0, PY1], r=[28.5, 34.5])
pcs = [(*sector(PY0 + 4.0, PY1 - 3.0, PAS, PA1, pr_in, 2.0, naz=10, ny=20), L_PLATE),
       (*sector(PY0 + 6.0, PY1 - 5.0, PAS, PAS + 2.6, lambda y, a: pl_out(y, a) - 0.3, 0.7, naz=2, ny=18), L_EDGE)]
pcs.append((*sector(58.0, 136.0, PAS + 12.0, PAS + 17.0, lambda y, a: pl_out(y, a) - 0.2, lambda y, a: 0.6 + 0.6 * math.sin(math.pi * (y - 58.0) / 78.0),
                    naz=2, ny=16), L_EDGE))                # dorsal crest along the rear lame
part("Plate_A2", "Mech_SleeveA", pcs, GA_, "forearm", "muscle plate, rear lame: overlaps the front lame 4 deg, 0.9 mm higher (step)",
     nested=True, az=[PAS, PA1], y=[PY0 + 4.0, PY1 - 3.0])
part("Lame_A", "Mech_SleeveA", [(*sector(52.0, 144.0, PA0 - 6.0, PA0 + 8.0, lambda y, a: 29.0 - 0.4 * (y - 52.0) / 92.0, 0.9, naz=3, ny=18), L_FRAME)],
     GA_, "forearm", "under-lame: steps out from under the plate's front edge (two-step edge)", nested=True, az=[PA0 - 6, PA0 + 8])
pcs = []
for ys_ in (64.0, 122.0):
    so = lambda y, a: pl_out(y, PAS + 1.0) + 0.1 if a >= PAS - 4.0 else pl_out(y, a) + 0.1
    pcs.append((*sector(ys_ - 3.5, ys_ + 3.5, PA0 + 4.0, PAS - 4.5, so, 1.3, naz=10, ny=2), L_FRAME))
    pcs.append((*sector(ys_ - 3.5, ys_ + 3.5, PAS - 4.5, PA1 + 4.0, lambda y, a: pl_out(y, max(a, PAS)) + 0.1, 1.3, naz=10, ny=2), L_FRAME))
    for az in (PA0 + 9.0, PA1 - 3.0):
        pcs.append((*bolt(P(az, pl_out(ys_, az) + 1.4, ys_), azv(az, 1.0), r=1.15), L_EDGE))
part("Straps_A", "Mech_SleeveA", pcs, GA_, "forearm", "two straps clamping the muscle plate lames to the ribs (bolted)", y=[64, 122])

# -- ribs (back side, octagonal): from the plate's back edge round the back to the truss beam
pcs = []
for yr, w, t in ((64.0, 7.0, 2.0), (122.0, 5.0, 1.6)):
    pcs.append((*sector(yr - 0.5 * w, yr + 0.5 * w, PA1 - 6.0, 360.0 + 110.0 + ROT, octo(28.6, 0.0), t, naz=26, ny=2), L_FRAME))
part("Ribs_A", "Mech_SleeveA", pcs, GA_, "forearm", "octagonal ribs: hoop stiffeners on the back, plate to truss beam", y=[64, 122])

# -- truss side beam (lower edge of the open side): main longeron (box, tapered), upper rod longeron, Warren diagonals of decreasing size,
#    gusset plates with bolts at the nodes, one blue status slot
LA_AZ0, LA_AZ1, UA_AZ = 104.0 + ROT, 116.0 + ROT, 148.0 + ROT
pcs = [(*sector(44.0, 150.0, LA_AZ0, LA_AZ1, 28.8, lambda y, a: 3.4 - 0.8 * (y - 44.0) / 106.0, naz=3, ny=22), L_FRAME),
       (*sector(44.0, 150.0, LA_AZ0 - 1.5, LA_AZ1 + 1.5, lambda y, a: 28.8 + 3.4 - 0.8 * (y - 44.0) / 106.0, 0.6, naz=4, ny=22), L_EDGE)]
pcs.append((*tube_path(*frame_from(P(UA_AZ, 30.4, 44.0), P(UA_AZ, 30.4, 150.0)), lambda tt: P(UA_AZ, 30.4, 44.0 + 106.0 * tt), lambda tt: 1.8,
                       np.linspace(0, 1, 22), 12), L_EDGE))
nodes = [(LA_AZ1, 46.0), (UA_AZ, 72.0), (LA_AZ1, 98.0), (UA_AZ, 124.0), (LA_AZ1, 148.0)]
for k in range(4):
    (a0, y0), (a1, y1) = nodes[k], nodes[k + 1]
    pcs.append((*surf_strip(a0, y0, a1, y1, (3.4, 2.9, 2.4, 2.0)[k], 29.0, (2.0, 1.8, 1.5, 1.3)[k]), L_FRAME))
for (a, y) in nodes[1:-1]:
    pcs.append((*sector(y - 3.5, y + 3.5, a - 6.0, a + 6.0, 28.8, 1.0, naz=2, ny=2), L_EDGE))
    pcs.append((*bolt(P(a, 29.9, y), azv(a, 1.0), r=1.1), L_EDGE))
pcs.append((*sector(66.0, 74.0, 108.5 + ROT, 111.5 + ROT, lambda y, a: 28.8 + 3.4 - 0.8 * (y - 44.0) / 106.0 + 0.5, 0.35, naz=1, ny=2), L_GLOW))
part("Truss_A", "Mech_SleeveA", pcs, GA_, "forearm", "truss side beam: box longeron (load path elbow -> wrist), rod longeron, Warren diagonals, gussets",
     longeron_az=[LA_AZ0, LA_AZ1], rod_az=UA_AZ, diagonals_mm={"width": [3.4, 2.9, 2.4, 2.0], "depth": [2.0, 1.8, 1.5, 1.3]})

# -- core tube (A): the inner spine the C core slides in
core = [(*ring((0, y0, 0), (0, y0 + 10.0, 0), 5.0, 4.2, 16), L_CORE) for y0 in np.arange(30.0, 160.0, 10.0)]
part("Core_A", "Mech_SleeveA", core + [(*ring((0, 70.0, 0), (0, 74.0, 0), 6.0, 4.9, 16), L_EDGE), (*ring((0, 120.0, 0), (0, 124.0, 0), 6.0, 4.9, 16), L_EDGE)],
     GA_, "forearm", "core tube (A): inner spine, clamp collars")

# -- inner back plates behind the core (seen through the open side; give the window a lit back wall instead of a black void)
SB0, SB1 = AZC + 180.0 - 35.0, AZC + 180.0 + 35.0
pcs = [(*sector(40.0, 150.0, SB0, SB1, 7.4, 1.8, naz=10, ny=22), L_PLATE)]
for yb in (70.0, 122.0):
    pcs.append((*box_at(P(AZC + 180.0, 6.4, yb), azv(AZC + 180.0, 1.0), tdir(AZC + 180.0), yd, 1.2, 3.0, 2.0), L_EDGE))
part("Spine_A", "Mech_SleeveA", pcs, GA_, "forearm", "inner back plate (A) on the core, behind the cylinder", az=[SB0, SB1], r=[7.4, 9.2])
pcs = [(*sector(152.0, 212.0, SB0, SB1, 7.4, 1.8, naz=10, ny=12), L_PLATE), (*box_at(P(AZC + 180.0, 5.4, 180.0), azv(AZC + 180.0, 1.0), tdir(AZC + 180.0), yd, 1.8, 3.0, 2.0), L_EDGE)]
part("Spine_C", "Mech_SleeveC", pcs, GC_, "wrist", "inner back plate (C) on the core rod", az=[SB0, SB1], r=[7.4, 9.2])

# ================================================================ B (Mech_SleeveB): plate under A + stepped lame, truss beam, ribs
PB0, PB1, BY0, BY1 = 250.0 + ROT, 345.0 + ROT, 98.0, 198.0
b_in = lambda y, a: 26.3 - 2.1 * (y - BY0) / (BY1 - BY0)
part("Plate_B1", "Mech_SleeveB", [(*sector(BY0, BY1, PB0, PB1, b_in, 1.9, naz=16, ny=20), L_PLATE)], GB_, "forearm",
     "plate B: slides under the muscle plate (covers the A-B stretch gap), tapers to the wrist", nested=True, y=[BY0, BY1], r=[24.2, 28.2])
l_in = lambda y, a: b_in(y, a) + 1.9 + 0.15
pcs = [(*sector(154.0, 196.0, PB0 + 6.0, PB1 - 12.0, l_in, 1.6, naz=12, ny=8), L_PLATE),
       (*sector(154.0, 157.0, PB0 + 6.0, PB1 - 12.0, lambda y, a: l_in(y, a) + 1.6, 0.6, naz=12, ny=1), L_EDGE)]
for az in (PB0 + 10.0, PB1 - 16.0):
    pcs.append((*bolt(P(az, l_in(186.0, az) + 1.6, 186.0), azv(az, 1.0), r=1.1), L_EDGE))
part("Plate_B2", "Mech_SleeveB", pcs, GB_, "forearm", "stepped lame on plate B (exposed part, y 154 - 196)", nested=True, y=[154, 196])
LB_AZ0, LB_AZ1, UB_AZ = 106.0 + ROT, 118.0 + ROT, 146.0 + ROT
pcs = [(*sector(BY0, 199.0, LB_AZ0, LB_AZ1, 25.0, 3.0, naz=3, ny=20), L_FRAME),
       (*tube_path(*frame_from(P(UB_AZ, 26.6, BY0), P(UB_AZ, 26.6, 199.0)), lambda tt: P(UB_AZ, 26.6, BY0 + (199.0 - BY0) * tt), lambda tt: 1.4,
                   np.linspace(0, 1, 20), 10), L_EDGE)]
nodesb = [(LB_AZ1, 152.0), (UB_AZ, 175.0), (LB_AZ1, 197.0)]
for k in range(2):
    (a0, y0), (a1, y1) = nodesb[k], nodesb[k + 1]
    pcs.append((*surf_strip(a0, y0, a1, y1, (2.2, 1.8)[k], 25.4, (1.4, 1.2)[k]), L_FRAME))
pcs.append((*sector(170.0, 178.0, 110.5 + ROT, 113.5 + ROT, 28.3, 0.35, naz=1, ny=2), L_GLOW))
part("Truss_B", "Mech_SleeveB", pcs, GB_, "forearm", "truss beam B (inside A up to y 150, exposed beyond): longeron, rod, two diagonals")
pcs = []
for yr, w in ((120.0, 5.0), (178.0, 6.0)):
    pcs.append((*sector(yr - 0.5 * w, yr + 0.5 * w, PB1 - 4.0, 360.0 + LB_AZ0 + 2.0, octo(24.4, 0.0), 1.5, naz=24, ny=2), L_FRAME))
part("Ribs_B", "Mech_SleeveB", pcs, GB_, "forearm", "octagonal ribs B (back side)")

# ================================================================ C (Mech_SleeveC): wrist cuff (octagonal), sleeve, rails of the wrist-end carriage
pcs = []
for a0 in (0.0, 180.0):
    pcs.append((*sector(201.0, 226.0, a0, a0 + 180.0, 17.0, lambda y, a: octo(21.4)(y, a) - 17.0, naz=32, ny=5), L_FRAME))
    for (y0, y1, lay, r0, t) in ((203.0, 206.0, L_EDGE, 0.0, 0.6), (212.0, 214.5, L_GLOW, -0.6, 0.75), (221.0, 224.0, L_EDGE, 0.0, 0.6)):
        pcs.append((*sector(y0, y1, a0, a0 + 180.0, lambda y, a, r0=r0: octo(21.4)(y, a) + r0, t, naz=32, ny=1), lay))
part("Cuff_C", "Mech_SleeveC", pcs, GC_, "wrist", "wrist cuff: octagonal ring, two raised ribs and a blue groove", y=[201, 226], r_flat=21.4)
CW0, CW1 = AZC + 45.0, AZC + 315.0                  # C sleeve: everything but the cylinder side (AZC +- 45)
pcs = [(*sector(140.0, 200.5, CW0, CW1, 19.4, 2.0, naz=40, ny=12), L_FRAME)]
for yb in (150.0, 172.0):
    pcs.append((*sector(yb, yb + 3.0, CW0, CW1, 21.4, 0.6, naz=40, ny=1), L_EDGE))
part("Sleeve_C", "Mech_SleeveC", pcs, GC_, "wrist", "wrist sleeve: closes the B-C stretch gap from inside (open at the cylinder side)", y=[140, 200.5])
pcs = []
for s in (-1, 1):
    pcs.append((*box_at(P(AZC, RS, 186.5) + tdc * s * 6.2, rdc, tdc, yd, 2.6, 0.7, 14.5), L_EDGE))
pcs.append((*beam(P(AZC, RS, 173.0) + tdc * 6.2, P(CW0, 19.6, 173.0), yd, 1.1, 1.4), L_FRAME))
pcs.append((*beam(P(AZC, RS, 173.0) - tdc * 6.2, P(CW1 - 360.0, 19.6, 173.0), yd, 1.1, 1.4), L_FRAME))
part("Rails_C", "Mech_SleeveC", pcs, GC_, "wrist", "guide rails of the wrist-end carriage (wrist flexion / deviation / twist slide it)", y=[172, 201])
pcs = []
for az in HOSE_AZ:
    pcs.append((*ring(P(az, RH, 186.0), P(az, RH, 190.0), 3.7, 2.7, 16), L_GLOW))
    pcs.append((*beam(P(az, RH + 3.4, 188.0), P(az, 19.6, 188.0), yd, 1.4, 1.0), L_FRAME))
part("HosePorts_C", "Mech_SleeveC", pcs, GC_, "wrist", "hose ports at the wrist (blue ferrules)")
part("Core_C", "Mech_SleeveC", [(*cyl((0, 50.0, 0), (0, 212.0, 0), 3.6, 14), L_BRIGHT)], GC_, "wrist", "core rod (C): slides / turns inside the A core tube")

# ================================================================ main hydraulic cylinder (three-stage) + carriages + clevises
LB, LM, LR = 92.0, 84.0, 93.0                          # barrel end (from the elbow ball), middle sleeve length, rod length (from the wrist ball)
RBR, RMD, RRD = 6.2, 4.6, 3.2
for k, az in enumerate(SAT_AZ):
    pa, pc = PT["P%d" % k]; D = float(np.linalg.norm(pc - pa)); d = (pc - pa) / D; pm = 0.5 * (pa + pc)
    rd = azv(az, 1.0); td = tdir(az)
    mouth = pa + d * LB
    part("Cyl_Barrel_%d" % k, "Mech_Ana_PB_%d" % k,
         [(*cyl(pa + d * 10.0, mouth, RBR, 24, cap0=True, cap1=False), L_PLATE), (*sphere(pa, 3.6, 2), L_EDGE), (*cyl(pa, pa + d * 10.2, 2.2, 12), L_BRIGHT),
          (*ring(mouth - d * 3.0, mouth, 6.9, 5.0, 24), L_EDGE), (*ring(mouth - d * 5.2, mouth - d * 3.6, 6.6, 5.6, 24), L_GLOW),
          (*ring(pa + d * 10.0, pa + d * 14.0, 6.8, 5.5, 24), L_EDGE),
          (*strip_line(pa + d * 20.0 + rd * (RBR - 0.1), mouth - d * 10.0 + rd * (RBR - 0.1), rd, 1.4, 0.5), L_GLOW)],
         GA_, "forearm", "cylinder barrel (light satin, blue sight line and seal ring), ball joint at the elbow end", r=RBR, length=LB - 10.0)
    part("Cyl_Mid_%d" % k, "Mech_Ana_PM_%d" % k, [(*cyl(pm - d * 0.5 * LM, pm + d * 0.5 * LM, RMD, 20, cap0=False, cap1=False), L_FRAME)],
         GA_, "forearm", "cylinder middle stage (gunmetal)", r=RMD, length=LM)
    part("Cyl_Rod_%d" % k, "Mech_Ana_PR_%d" % k, [(*cyl(pc - d * 5.0, pc - d * LR, RRD, 16, step=4.0), L_BRIGHT), (*sphere(pc, 3.6, 2), L_EDGE),
                                                  (*cyl(pc, pc - d * 5.2, 2.0, 10), L_BRIGHT)], GC_, "wrist", "piston rod (chrome), ball joint at the wrist end",
         r=RRD, length=LR - 5.0)
    for nm, bn, p, sgn, grp, zn in (("Carriage_A_%d" % k, "Mech_Ana_PA_%d" % k, pa, 1.0, GA_, "forearm"), ("Carriage_C_%d" % k, "Mech_Ana_PC_%d" % k, pc, -1.0, GC_, "wrist")):
        pcs = [(*box_at(p - d * sgn * 1.0, rd, td, yd, 2.4, 5.3, 3.0), L_FRAME)]
        for s in (-1, 1):                                                       # clevis fork plates either side of the ball
            pcs.append((*box_at(p + d * sgn * 3.0 + td * s * 4.6, rd, td, d, 3.8, 0.8, 4.5), L_FRAME))
            pcs.append((*cyl(p + td * s * 5.2, p + td * s * 6.1, 1.9, 12, step=1e3), L_GLOW))       # pin caps (blue)
        pcs.append((*cyl(p - td * 5.4, p + td * 5.4, 1.2, 10, step=1e3), L_EDGE))                   # clevis pin
        part(nm, bn, pcs, grp, zn, "carriage + clevis fork + pin (blue caps) of the %s end" % ("elbow" if sgn > 0 else "wrist"))
    allow("PB%d~PA" % k, "Mech_Ana_PA_%d" % k, "Mech_Ana_PB_%d" % k, tfa_arm(pa), 9.0)          # ball / neck in the clevis
    allow("PR%d~PC" % k, "Mech_Ana_PC_%d" % k, "Mech_Ana_PR_%d" % k, tfa_arm(pc), 9.0)
    allow("PA%d~A" % k, "Mech_SleeveA", "Mech_Ana_PA_%d" % k, tfa_arm(pa), 9.0)               # carriage in its rails
    allow("PC%d~C" % k, "Mech_SleeveC", "Mech_Ana_PC_%d" % k, tfa_arm(pc), 12.0)
    allow("PB%d~A" % k, "Mech_SleeveA", "Mech_Ana_PB_%d" % k, tfa_arm(pa), 7.0)
    allow("PR%d~C" % k, "Mech_SleeveC", "Mech_Ana_PR_%d" % k, tfa_arm(pc), 7.0)
    ANA_LOG["cylinder_%d" % k] = {"az_deg": az, "rest_length_mm": round(D, 1), "barrel_end_mm": LB, "middle_mm": LM, "rod_mm": LR,
                                  "radii_mm": {"barrel": RBR, "middle": RMD, "rod": RRD}}

# ================================================================ braided hoses (3 strands, 1.5 turns), stretched with the arm
for k, az in enumerate(HOSE_AZ):
    ha, hc = PT["H%d" % k]; D = float(np.linalg.norm(hc - ha)); o, a, u, w, L = frame_from(ha, hc); strands = []
    for s in range(3):
        def cen(t, s=s):
            phi = 2 * np.pi * s / 3 + 1.5 * 2 * np.pi * t; return o + a * L * t + 1.3 * (math.cos(phi) * u + math.sin(phi) * w)
        strands.append(tube_path(o, a, u, w, L, cen, lambda t: 1.2, np.linspace(0.0, 1.0, 40), 8))
    Vh, Th = merge(*strands)
    part("Hose_%d" % k, "Mech_Ana_H_%d" % k, [(Vh, Th, L_CORE)], GA_, "forearm", "braided hose bundle (3 strands), stretches with the arm")
    allow("H%d~A" % k, "Mech_SleeveA", "Mech_Ana_H_%d" % k, tfa_arm(ha), 6.0)
    allow("H%d~C" % k, "Mech_SleeveC", "Mech_Ana_H_%d" % k, tfa_arm(hc), 6.0)
    ANA_LOG["hose_%d" % k] = {"az_deg": az, "rest_length_mm": round(D, 1), "strands": 3, "strand_r": 1.2}

ANA_LOG["forearm_v08b"] = FA
