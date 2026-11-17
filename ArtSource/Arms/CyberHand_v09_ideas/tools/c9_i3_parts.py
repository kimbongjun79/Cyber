# v09 idea 3 "drive modules" (exec'd inside c9_anatomy_parts.py after c9_common.py).
# Forearm: an angular faceted top shell (flat facets of different heights, stepped), two angular motor pods (hexagonal housings, not round cans)
# sticking out of the camera side and the underside.  Wrist: a rotation module - bearing races, an exposed bearing-ball row, a ring gear that
# stays put relative to the elbow while the drive housing on C (with its pinion and a hexagonal motor) turns round it; a heavy linkage actuator
# over the top of the wrist to a bracket on the back of the hand; a 12-sided end flange on the hand.

def facet_plate(name, bone, y0, y1, facets, t, taper, group, zone, role, nested=True):
    """flat facets (az0, az1, apothem d at y0) -> planar panels d/cos(a - mid), radius shrinking by `taper` mm toward y1; one edge-light lip on
    each facet's front edge (steps between facets of different height)."""
    pcs = []
    for (a0, a1, d) in facets:
        mid = 0.5 * (a0 + a1)
        rf = lambda y, a, d=d, mid=mid: (d - taper * (y - y0) / (y1 - y0)) / math.cos(math.radians(a - mid))
        pcs.append((*sector(y0, y1, a0, a1, rf, t, naz=max(3, int((a1 - a0) / 6)), ny=max(4, int((y1 - y0) / 5))), L_PLATE))
        pcs.append((*sector(y0 + 1.0, y1 - 1.0, a0, a0 + 2.0, lambda y, a, rf=rf: rf(y, a) + t - 0.2, 0.8, naz=1, ny=max(4, int((y1 - y0) / 5))), L_EDGE))
    part(name, bone, pcs, group, zone, role, nested=nested, y=[y0, y1], facets=[list(f) for f in facets])


def hex_pod(c0, c1, R, rot=0.0):
    """hexagonal prism from c0 to c1 (axis), circumradius R, with chamfered (smaller) end plates."""
    out = []
    for (p0, p1, r) in ((c0, c1, R), (c0 - (c1 - c0) / np.linalg.norm(c1 - c0) * 1.6, c0, R * 0.8), (c1, c1 + (c1 - c0) / np.linalg.norm(c1 - c0) * 1.6, R * 0.8)):
        o, a, u, w, L = frame_from(p0, p1)
        ang = [math.radians(rot + 60.0 * k) for k in range(6)]
        V = [o + r * (math.cos(t) * u + math.sin(t) * w) for t in ang] + [o + a * L + r * (math.cos(t) * u + math.sin(t) * w) for t in ang]
        F = [(0, 1, 2, 3, 4, 5), (11, 10, 9, 8, 7, 6)] + [(k, 6 + k, 6 + (k + 1) % 6, (k + 1) % 6) for k in range(6)]
        V2, T2 = solid(np.array(V), F); V2, T2 = slice_y(V2, T2, 5.0); out.append((V2, T2))
    return merge(*out)


# ================================================================ A (Mech_SleeveA)
pcs = [(*band(24.0, 44.0, 27.0, 21.5, 48), L_FRAME), (*sector(25.0, 43.0, 0.0, 360.0, poly_r(27.6, 12, 15.0), 2.6, naz=96, ny=4), L_FRAME),
       (*sector(28.0, 40.0, 0.0, 360.0, poly_r(30.4, 12, 15.0), 1.2, naz=96, ny=2), L_EDGE), (*sector(33.0, 35.0, 0.0, 360.0, poly_r(31.5, 12, 15.0), 0.5, naz=96, ny=1), L_GLOW)]
part("Collar_Elbow", "Mech_SleeveA", pcs, GA_, "forearm", "12-sided stepped elbow collar, blue groove", y=[24, 44])
facet_plate("Facets_A1", "Mech_SleeveA", 44.0, 118.0, [(236.0, 262.0, 29.6), (262.0, 292.0, 31.4), (292.0, 322.0, 32.0), (322.0, 352.0, 30.2)], 2.2, 1.4,
            GA_, "forearm", "faceted top shell 1: four flat facets of different heights (stepped ridges)")
facet_plate("Facets_A2", "Mech_SleeveA", 104.0, 150.0, [(244.0, 270.0, 28.6), (270.0, 300.0, 29.6), (300.0, 330.0, 30.0), (330.0, 350.0, 28.8)], 1.8, 0.0,
            GA_, "forearm", "faceted top shell 2 (under shell 1 toward the wrist)")
pcs = []
for (az, y0, y1, R, rp) in ((196.0, 58.0, 114.0, 7.4, 26.0), (150.0, 72.0, 124.0, 6.0, 25.0)):           # motor pods
    rd = azv(az, 1.0); c0 = P(az, rp, y0); c1 = P(az, rp, y1)
    pcs.append((*hex_pod(c0, c1, R, rot=30.0), L_FRAME))
    pcs.append((*box_at(P(az, 0.5 * (rp - R) + 6.0, 0.5 * (y0 + y1)), rd, tdir(az), YD, 0.5 * (rp - R) - 3.0, 3.0, 0.4 * (y1 - y0)), L_FRAME))  # saddle to the core
    pcs.append((*ring(c1 + YD * 1.6, c1 + YD * 4.6, R * 0.55, R * 0.3, 16), L_GLOW))                                          # connector
    for yy in (y0 + 0.3 * (y1 - y0), y0 + 0.7 * (y1 - y0)):
        pcs.append((*sector(yy - 1.5, yy + 1.5, az - 14.0, az + 14.0, rp + R * 0.82, 0.8, naz=6, ny=1), L_EDGE))              # clamp straps
part("Pods_A", "Mech_SleeveA", pcs, GA_, "forearm", "two angular motor pods (hexagonal housings) on the camera side / underside, saddles, blue connectors",
     az=[196, 150])
pcs = [(*sector(44.0, 150.0, 112.0, 130.0, 27.6, 2.6, naz=4, ny=22), L_FRAME)]
for yr in (64.0, 126.0):
    pcs.append((*sector(yr - 2.5, yr + 2.5, 350.0, 360.0 + 112.0, poly_r(28.7, 12, 15.0), 1.6, naz=24, ny=2), L_FRAME))
part("Frame_A", "Mech_SleeveA", pcs, GA_, "forearm", "underside rail + 12-sided back ribs")
core()

# ================================================================ B (Mech_SleeveB)
facet_plate("Facets_B0", "Mech_SleeveB", 98.0, 150.0, [(252.0, 278.0, 24.8), (278.0, 312.0, 25.2), (312.0, 340.0, 24.8)], 1.4, 0.4, GB_, "forearm",
            "faceted plate B under the A shells (covers the A-B stretch gap)")
facet_plate("Facets_B1", "Mech_SleeveB", 152.0, 172.0, [(250.0, 280.0, 25.6), (280.0, 315.0, 27.0), (315.0, 345.0, 25.6)], 1.8, 0.5, GB_, "forearm",
            "faceted plate B, exposed part")

# ================================================================ C (Mech_SleeveC): sleeve, rotation module, drive housing
part("Sleeve_C", "Mech_SleeveC", [(*sector(140.0, 196.0, 0.0, 360.0, 19.4, 2.0, naz=60, ny=11), L_FRAME)], GC_, "wrist", "wrist sleeve (closes the B-C gap from inside)")
pcs = [(*sector(196.0, 203.0, 0.0, 360.0, 17.5, lambda y, a: poly_r(20.6, 16, 0.0)(y, a) - 17.5, naz=96, ny=2), L_FRAME),
       (*sector(213.5, 220.0, 0.0, 360.0, 17.0, 3.8, naz=96, ny=2), L_EDGE), (*sector(215.8, 217.6, 0.0, 360.0, 20.6, 0.4, naz=96, ny=1), L_GLOW),
       (*sector(220.0, 226.0, 0.0, 360.0, 18.0, lambda y, a: poly_r(20.4, 12, 0.0)(y, a) - 18.0, naz=96, ny=2), L_FRAME)]
for k in range(18):                                                                                      # exposed bearing-ball row
    pcs.append((*sphere(P(k * 20.0, 19.4, 212.4), 1.15, 1), L_BRIGHT))
part("RotModule_C", "Mech_SleeveC", pcs, GC_, "wrist", "wrist rotation module: 16-sided race, bearing-ball row, race with blue groove, 12-sided end ring",
     y=[196, 228], r_max=22.4)
part("RingGear", "Mech_Ana_RingGear", [(*gear_ring(204.0, 211.0, 19.4, 21.2, 30, r_in=16.0), L_BRIGHT)], GC_, "wrist",
     "ring gear (30 teeth, r 21.2): counter-rotates with the twist = stays put relative to the elbow", teeth=30)
pz = SPIN[1]["p"]; PZ = np.array(pz); az_p = math.degrees(math.atan2(-PZ[0], -PZ[2])) % 360
part("Pinion", "Mech_Ana_Pinion", [(*disc_gear(PZ + YD * 3.5, YD, 3.6, 4.4, 10, 3.3), L_BRIGHT), (*cyl(PZ - YD * 1.5, PZ + YD * 8.5, 1.4, 10), L_EDGE)],
     GC_, "wrist", "pinion (10 teeth) in the drive housing: spins 5x the twist, rolls round the ring gear")
rd = azv(az_p, 1.0); td = tdir(az_p)
pcs = [(*box_at(P(az_p, 27.6, 199.0), rd, td, YD, 5.2, 8.0, 3.2), L_FRAME), (*box_at(P(az_p, 27.6, 217.5), rd, td, YD, 5.2, 8.0, 4.5), L_FRAME)]
for s_ in (-1, 1):
    pcs.append((*box_at(P(az_p, 28.4, 208.0) + td * s_ * 7.2, rd, td, YD, 4.4, 0.8, 6.0), L_FRAME))
pcs.append((*hex_pod(P(az_p + 8.0, 26.8, 180.0), P(az_p + 8.0, 26.8, 195.8), 6.4, rot=0.0), L_FRAME))                     # motor
pcs.append((*ring(P(az_p + 8.0, 26.8, 176.8), P(az_p + 8.0, 26.8, 178.4), 3.4, 1.8, 14), L_GLOW))
pcs.append((*sector(219.0, 221.0, az_p - 8.0, az_p + 8.0, 31.9, 0.4, naz=4, ny=1), L_GLOW))
part("DriveHousing_C", "Mech_SleeveC", pcs, GC_, "wrist", "drive housing on C (window onto the pinion) + hexagonal motor", az=az_p)
q = PIST[0]; A_ = np.array(q["a"][2]); aza = math.degrees(math.atan2(-A_[0], -A_[2])) % 360; rd = azv(aza, 1.0); td = tdir(aza)
pcs = [(*box_at(P(aza, 26.2, 182.0), rd, td, YD, 5.0, 5.8, 4.5), L_FRAME)]
for s_ in (-1, 1):
    pcs.append((*box_at(P(aza, 32.5, 182.0) + td * s_ * 5.2, rd, td, YD, 3.6, 0.8, 4.2), L_FRAME))
    pcs.append((*cyl(P(aza, 33.0, 182.0) + td * s_ * 6.0, P(aza, 33.0, 182.0) + td * s_ * 7.0, 2.0, 12, step=1e3), L_GLOW))
part("ActMount_C", "Mech_SleeveC", pcs, GC_, "wrist", "actuator clevis mount on C")

# ================================================================ hand side: 12-sided end flange (open over the katana side) + dorsal plate + mount
pcs = [(*sector(252.0, 259.0, 176.0, 350.0, 21.0, lambda y, a: poly_r(23.4, 12, 0.0)(y, a) - 21.0, naz=40, ny=2), L_FRAME),
       (*sector(254.0, 257.0, 178.0, 348.0, lambda y, a: poly_r(23.4, 12, 0.0)(y, a) - 0.1, 0.6, naz=40, ny=1), L_EDGE)]
pcs.append((*sector(258.0, 282.0, 255.0, 319.0, lambda y, a: 25.6 / math.cos(math.radians(a - 287.0)), 1.6, naz=8, ny=5), L_PLATE))
B_ = np.array(q["b"][2]); azb = math.degrees(math.atan2(-B_[0], -B_[2])) % 360; rd = azv(azb, 1.0); td = tdir(azb)
pcs.append((*box_at(P(azb, 28.6, 277.0), rd, td, YD, 3.0, 5.8, 4.5), L_FRAME))
for s_ in (-1, 1):
    pcs.append((*box_at(P(azb, 32.5, 277.0) + td * s_ * 5.6, rd, td, YD, 3.2, 0.8, 4.4), L_FRAME))
part("Flange_H", "Hand.R", pcs, GH_, "hand", "12-sided end flange on the hand (open over the katana side), faceted dorsal plate, actuator mount", y=[250, 288])

# ================================================================ moving parts
piston3(q, 4.0, 3.1, 2.2, GC_, "wrist", "linkage actuator C -> back of the hand", ball=3.4)
shrink_wrist_ring(0.7)
allow("Gear~C", "Mech_SleeveC", "Mech_Ana_RingGear", f2arm((0, 207.5, 0)) * MM, 23.0)      # ring gear in its races
allow("Pinion~C", "Mech_SleeveC", "Mech_Ana_Pinion", f2arm(PZ + YD * 3.5) * MM, 8.0)        # pinion shaft in its housing bearings
allow("Pinion~Gear", "Mech_Ana_RingGear", "Mech_Ana_Pinion", f2arm(PZ + YD * 3.5) * MM, 7.0)
ANA_LOG["forearm_v09"] = FA
