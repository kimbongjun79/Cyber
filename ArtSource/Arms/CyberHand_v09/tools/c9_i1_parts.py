# v09 idea 1 "heavy armour + pistons" (exec'd inside c9_anatomy_parts.py after c9_common.py).
# Forearm: three big crowned armour lames stacked like pauldron plates on the top / outer side (az ~240 - 350, the top edge of the guard
# silhouette at az ~293), each with a rolled edge, the next one tucked under the previous one; a heavy box keel underneath (az ~110 - 134,
# the lower guard edge); between them the open camera side shows twin hydraulic cylinders.  Wrist: two thick rings (C ring + hand ring, both
# open on the katana side az 345 - 105) joined by two side pistons to a bracket on the back of the hand (a gimbal held by pistons).

# ================================================================ A (Mech_SleeveA)
# -- elbow collar: heavy two-step ring
pcs = [(*band(24.0, 44.0, 27.2, 21.5, 48), L_FRAME), (*sector(25.0, 43.0, 0.0, 360.0, 27.0, 4.0, naz=72, ny=4), L_FRAME)]
for (y0, y1) in ((26.0, 29.5), (38.5, 42.0)):
    pcs.append((*sector(y0, y1, 0.0, 360.0, 30.8, 1.6, naz=72, ny=1), L_EDGE))
pcs.append((*sector(32.5, 35.0, 0.0, 360.0, 30.4, 0.8, naz=72, ny=1), L_GLOW))
part("Collar_Elbow", "Mech_SleeveA", pcs, GA_, "forearm", "elbow collar: heavy two-step ring, blue groove", y=[24, 44], r_max=32.4)

# -- cylinder web + rails at the elbow end (one per cylinder)
pcs = []
for c_ in CYLS:
    az = c_["az"]; rd = azv(az, 1.0); td = tdir(az)
    pcs.append((*box_at(P(az, 15.5, 40.5), rd, td, YD, 6.5, 6.2, 2.5), L_FRAME))
    for s in (-1, 1):
        pcs.append((*box_at(P(az, c_["r"], c_["ya"] - 0.5) + td * s * 6.0, rd, td, YD, 2.4, 0.6, 6.0), L_EDGE))
part("Rails_A", "Mech_SleeveA", pcs, GA_, "forearm", "webs + guide rails of the two elbow-end carriages")

# -- armour lames: crowned, bulging near the elbow, rolled edges
def lame(name, bone, y0, y1, az0, az1, r0, r1, t, bulge, group, zone, role, edge_r=1.5):
    crown = lambda a: math.sin(math.pi * min(max((a - az0) / (az1 - az0), 0.0), 1.0)) ** 0.6
    rin = lambda y, a: r0 + (r1 - r0) * (y - y0) / (y1 - y0) + bulge * math.exp(-((y - (y0 + 0.4 * (y1 - y0))) / (0.45 * (y1 - y0))) ** 2) * crown(a)
    pcs = [(*sector(y0, y1, az0, az1, rin, t, naz=max(12, int((az1 - az0) / 5)), ny=max(6, int((y1 - y0) / 5))), L_PLATE)]
    ro = lambda y, a: rin(y, a) + t
    # rolled front edge (lower side az0) and rolled wrist-end edge
    pcs.append((*edge_tube([P(az0, ro(y, az0) - edge_r * 0.6, y) for y in np.linspace(y0 + 1, y1 - 1, max(3, int((y1 - y0) / 8)))], edge_r), L_EDGE))
    pcs.append((*edge_tube([P(a, ro(y1, a) - edge_r * 0.6, y1 - edge_r * 0.6) for a in np.linspace(az0 + 1, az1 - 1, max(3, int((az1 - az0) / 8)))], edge_r), L_EDGE))
    part(name, bone, pcs, group, zone, role, nested=True, y=[y0, y1], az=[az0, az1], r=[min(r0, r1), round(max(r0, r1) + bulge + t + edge_r, 1)])
    return rin, ro


rinA1, roA1 = lame("Lame_A1", "Mech_SleeveA", 44.0, 110.0, 216.0, 352.0, 30.0, 29.6, 2.4, 2.6, GA_, "forearm",
                   "armour lame 1 (elbow): main crowned plate, bulges 2.6 mm, rolled edges")
rinA2, roA2 = lame("Lame_A2", "Mech_SleeveA", 98.0, 150.0, 224.0, 350.0, 28.5, 28.5, 1.6, 0.0, GA_, "forearm",
                   "armour lame 2: tucked under lame 1, rolled edges", edge_r=1.2)
pcs = []                                                                 # strap over lame 1 + side bolts, hinge knuckles between the lames
for ys in (70.0,):
    pcs.append((*sector(ys - 4.0, ys + 4.0, 220.0, 348.0, lambda y, a: roA1(y, a) + 0.1, 1.4, naz=26, ny=2), L_FRAME))
    for az in (226.0, 342.0):
        pcs.append((*bolt(P(az, roA1(ys, az) + 1.5, ys), azv(az, 1.0)), L_EDGE))
for az in (244.0, 290.0, 336.0):
    c = P(az, roA2(104.0, az) + 1.6, 104.0); pcs.append((*cyl(c - YD * 4.0, c + YD * 4.0, 1.7, 12, step=1e3), L_EDGE))
pcs.append((*sector(52.0, 104.0, 296.0, 304.0, lambda y, a: roA1(y, a) - 0.2, lambda y, a: 0.8 + 1.6 * math.sin(math.pi * (y - 52.0) / 52.0), naz=2, ny=10), L_EDGE))
part("Straps_A", "Mech_SleeveA", pcs, GA_, "forearm", "strap over lame 1 (bolted), crest along lame 1, hinge knuckles of lame 2")

# -- keel: heavy box beam underneath, tapered, with flanges and bolted brackets to the collar
KA0, KA1 = 110.0, 134.0
kt = lambda y, a: 4.2 - 1.2 * (y - 44.0) / 106.0
pcs = [(*sector(44.0, 150.0, KA0, KA1, 28.6, kt, naz=4, ny=22), L_FRAME),
       (*sector(44.0, 150.0, KA0 - 2.0, KA1 + 2.0, lambda y, a: 28.6 + kt(y, a), 0.7, naz=5, ny=22), L_EDGE)]
for ys in (60.0, 96.0, 132.0):
    pcs.append((*bolt(P(0.5 * (KA0 + KA1), 28.6 + kt(ys, 0) + 0.7, ys), azv(0.5 * (KA0 + KA1), 1.0), r=1.3), L_EDGE))
pcs.append((*sector(80.0, 88.0, 120.5, 123.5, lambda y, a: 28.6 + kt(y, a) + 0.6, 0.35, naz=1, ny=2), L_GLOW))
part("Keel_A", "Mech_SleeveA", pcs, GA_, "forearm", "keel: heavy box beam (load path elbow -> wrist) under the open side", az=[KA0, KA1])
pcs = []
for yr, w in ((64.0, 6.0), (126.0, 5.0)):
    pcs.append((*sector(yr - 0.5 * w, yr + 0.5 * w, 350.0, 360.0 + KA0 + 1.0, poly_r(28.7, 8, 0.0), 1.8, naz=24, ny=2), L_FRAME))
part("Ribs_A", "Mech_SleeveA", pcs, GA_, "forearm", "octagonal hoop ribs on the back (lames -> keel)")

# ================================================================ B (Mech_SleeveB)
part("Plate_B", "Mech_SleeveB", [(*sector(98.0, 196.0, 296.0, 350.0, lambda y, a: 26.0 - 1.6 * (y - 98.0) / 98.0, 1.8, naz=10, ny=20), L_PLATE)],
     GB_, "forearm", "plate B: slides under the lames (covers the A-B stretch gap)", nested=True)
rinB3, roB3 = lame("Lame_B3", "Mech_SleeveB", 153.0, 197.0, 298.0, 352.0, 26.0 + 1.9, 25.4 + 1.9, 1.6, 0.8, GB_, "forearm",
                   "armour lame 3 (wrist side) on plate B, rolled edges", edge_r=1.1)
pcs = [(*sector(98.0, 199.0, 78.0, 102.0, 24.6, 2.8, naz=4, ny=20), L_FRAME)]
for yr in (122.0, 176.0):
    pcs.append((*sector(yr - 2.5, yr + 2.5, 350.0, 360.0 + 78.0, poly_r(24.4, 8, 0.0), 1.5, naz=20, ny=2), L_FRAME))
part("Keel_B", "Mech_SleeveB", pcs, GB_, "forearm", "keel B + back ribs")

# ================================================================ C (Mech_SleeveC)
pcs = []
for c_ in CYLS:
    az = c_["az"]; rd = azv(az, 1.0); td = tdir(az)
    for s in (-1, 1):
        pcs.append((*box_at(P(az, c_["r"], c_["yc"] + 1.0) + td * s * 6.6, rd, td, YD, 2.4, 0.6, 12.0), L_EDGE))
part("Rails_C", "Mech_SleeveC", pcs, GC_, "wrist", "guide rails of the two wrist-end carriages")

# -- wrist ring 1 (C): thick on az 100 - 345, thin over the katana side; raised flanges, blue groove, side piston clevis blocks
TH0, TH1 = 100.0, 345.0
PAZ = sorted(math.degrees(math.atan2(-q["a"][2][0], -q["a"][2][2])) % 360 for q in PIST)


def minus(lo, hi, cuts, w):
    """[lo, hi] minus the union of [c - w, c + w] -> list of intervals."""
    out, a0 = [], lo
    for c0, c1 in sorted((c - w, c + w) for c in cuts):
        if c0 > a0:
            out.append((a0, min(c0, hi)))
        a0 = max(a0, c1)
    if a0 < hi:
        out.append((a0, hi))
    return [(x, y) for x, y in out if y - x > 3.0]


CH = 40.0                                          # half width of the piston channel (deg): the pistons swing up to ~20 deg with the deviation
segs = minus(TH0, TH1, PAZ, CH)
pcs = [(*sector(201.0, 225.0, TH1, TH0 + 360.0, 18.0, 4.2, naz=24, ny=5), L_FRAME)]
for (s0, s1) in minus(TH0, TH1, [], 0.0):
    pcs.append((*sector(200.5, 225.5, s0, s1, 18.0, 4.5, naz=max(4, int((s1 - s0) / 5)), ny=5), L_FRAME))        # thin channel floor
for (s0, s1) in segs:
    pcs.append((*sector(200.0, 226.0, s0, s1, 18.0, 9.2, naz=max(4, int((s1 - s0) / 5)), ny=6), L_FRAME))
    for (y0, y1) in ((201.0, 205.0), (220.0, 224.0)):
        pcs.append((*sector(y0, y1, s0 + 1.0, s1 - 1.0, 27.0, 1.6, naz=max(4, int((s1 - s0) / 5)), ny=1), L_EDGE))
    pcs.append((*sector(210.5, 214.5, s0 + 1.0, s1 - 1.0, 26.6, 0.9, naz=max(4, int((s1 - s0) / 5)), ny=1), L_GLOW))
for q in PIST:
    A_ = np.array(q["a"][2]); az = math.degrees(math.atan2(-A_[0], -A_[2])) % 360; rd = azv(az, 1.0); td = tdir(az)
    ya = A_[1]
    pcs.append((*box_at(P(az, 25.5, ya), rd, td, YD, 3.6, 5.6, 4.0), L_FRAME))
    for s_ in (-1, 1):
        pcs.append((*box_at(P(az, 30.0, ya) + td * s_ * 4.6, rd, td, YD, 3.4, 0.8, 4.0), L_FRAME))
        pcs.append((*cyl(P(az, 30.5, ya) + td * s_ * 5.4, P(az, 30.5, ya) + td * s_ * 6.4, 1.9, 12, step=1e3), L_GLOW))
part("WristRing_C", "Mech_SleeveC", pcs, GC_, "wrist", "wrist ring 1: thick ring (thin over the katana side, channels for the pistons), flanges, blue groove, piston clevises",
     y=[200, 226], r_max=28.6)

# ================================================================ hand side: ring 2 + back-of-hand bracket
H0, H1 = 176.0, 345.0                              # (thumb zone az 108 - 176 left open)
HPZ = sorted(math.degrees(math.atan2(-q["b"][2][0], -q["b"][2][2])) % 360 for q in PIST)
pcs = [(*sector(250.0, 259.0, H0, H1, 22.5, 2.0, naz=40, ny=2), L_FRAME)]                                   # thin under the pistons
for (s0, s1) in minus(H0, H1, HPZ, CH):
    pcs.append((*sector(250.0, 259.0, s0, s1, 22.5, 4.0, naz=max(3, int((s1 - s0) / 5)), ny=2), L_FRAME))
    pcs.append((*sector(253.0, 256.0, s0 + 1.0, s1 - 1.0, 26.2, 0.5, naz=max(3, int((s1 - s0) / 5)), ny=1), L_GLOW))
for az in (H0, H1):
    pcs.append((*box_at(P(az, 24.8, 254.5), azv(az, 1.0), tdir(az), YD, 2.4, 1.6, 4.5), L_EDGE))
for q in PIST:
    B_ = np.array(q["b"][2]); az = math.degrees(math.atan2(-B_[0], -B_[2])) % 360; rd = azv(az, 1.0); td = tdir(az)
    yb = B_[1]
    pcs.append((*box_at(P(az, 26.8, yb), rd, td, YD, 4.6, 5.6, 4.0), L_FRAME))
    for s_ in (-1, 1):
        pcs.append((*box_at(P(az, 31.5, yb) + td * s_ * 4.6, rd, td, YD, 3.2, 0.8, 4.0), L_FRAME))
        pcs.append((*cyl(P(az, 32.0, yb) + td * s_ * 5.4, P(az, 32.0, yb) + td * s_ * 6.4, 1.9, 12, step=1e3), L_GLOW))
part("WristRing_H", "Hand.R", pcs, GH_, "hand", "wrist ring 2 on the hand (open over the katana side and the thumb, thin under the pistons) + piston clevises",
     y=[250, 266])

# ================================================================ moving parts
forearm_cylinders(RBR=5.4, RMD=4.0, RRD=2.8, LB=88.0, LM=80.0, LR=88.0, ball=3.2)
forearm_hoses()
core()
for q in PIST:
    piston3(q, 4.4, 3.4, 2.4, GC_, "wrist", "wrist side piston C -> back of hand", ball=3.4)
shrink_wrist_ring(0.7)
ANA_LOG["forearm_v09"] = FA
