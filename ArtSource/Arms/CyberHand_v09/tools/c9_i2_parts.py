# v09 idea 2 "exposed skeleton + tendons" (exec'd inside c9_anatomy_parts.py after c9_common.py).
# Few plates: the forearm reads as two bone rods (ulna / radius, three-stage, winding round the core when the wrist turns), a narrow extensor
# shield and a flexor guard, and a bundle of four thick tendons running from the forearm over a pulley block, through a slot in the spherical
# wrist housing, to an anchor block on the back of the hand.  Wrist: spherical socket housing on C (sphere zone r 28 - 31 round the pivot,
# open over the katana side, slotted for the tendons) + a spherical cap on the hand (r 24.5 - 27) turning inside it.

# ================================================================ A (Mech_SleeveA)
pcs = [(*band(24.0, 44.0, 26.0, 21.5, 48), L_FRAME), (*sector(26.0, 42.0, 0.0, 360.0, 25.8, 1.6, naz=72, ny=3), L_FRAME)]
for az in (112.0, 208.0):                                                    # sockets of the two bone rods
    pcs.append((*sphere(P(az, 19.0, 47.0), 6.2, 2), L_FRAME))
for az, rr in ((105.0, 7.5), (290.0, 8.5)):                                  # epicondyle bosses (silhouette at the elbow)
    pcs.append((*sphere(P(az, 24.0, 33.0), rr, 2), L_PLATE))
pcs.append((*sector(32.0, 34.0, 0.0, 360.0, 27.2, 0.6, naz=72, ny=1), L_GLOW))
part("Collar_Elbow", "Mech_SleeveA", pcs, GA_, "forearm", "elbow collar with the two bone-rod sockets and epicondyle bosses", y=[24, 44])
sh_in = lambda y, a: 25.8 - 1.8 * (y - 46.0) / 84.0 + 1.6 * math.exp(-((y - 72.0) / 26.0) ** 2) * math.sin(math.pi * (a - 258.0) / 64.0) ** 0.7
pcs = [(*sector(46.0, 130.0, 258.0, 322.0, sh_in, 2.0, naz=14, ny=17), L_PLATE),
       (*edge_tube([P(258.0, sh_in(y, 258.0) + 1.2, y) for y in np.linspace(48.0, 128.0, 9)], 1.2), L_EDGE),
       (*edge_tube([P(322.0, sh_in(y, 322.0) + 1.2, y) for y in np.linspace(48.0, 128.0, 9)], 1.2), L_EDGE)]
for ys in (60.0, 112.0):
    pcs.append((*sector(ys - 3.0, ys + 3.0, 254.0, 326.0, lambda y, a: sh_in(y, min(max(a, 258.0), 322.0)) + 2.05, 1.0, naz=12, ny=1), L_FRAME))
part("Shield_A", "Mech_SleeveA", pcs, GA_, "forearm", "extensor shield: narrow crowned plate over the back of the forearm, rolled edges, two clamp bands",
     nested=True, az=[258, 322], y=[46, 130])
pcs = [(*sector(50.0, 118.0, 140.0, 182.0, lambda y, a: 25.0 - 1.4 * (y - 50.0) / 68.0, 1.6, naz=8, ny=12), L_PLATE)]
part("Guard_A", "Mech_SleeveA", pcs, GA_, "forearm", "flexor guard plate (underside)", nested=True, az=[140, 182], y=[50, 118])

# ================================================================ C (Mech_SleeveC): tendon bundle, pulley block, spherical housing
pcs = []
for k, az in enumerate(TEND_AZ):
    r0, r1 = 22.4, 27.6
    pcs.append((*cyl(P(az, r0, 150.0), P(az, r1, 214.0), 1.6, 10, step=4.0), L_CORE))
for ys, rr in ((156.0, 22.9), (186.0, 25.3)):                              # clamp bars over the bundle
    pcs.append((*sector(ys - 2.5, ys + 2.5, TEND_AZ[0] - 8.0, TEND_AZ[-1] + 8.0, rr + 0.9, 1.4, naz=10, ny=1), L_FRAME))
    pcs.append((*sector(ys - 2.5, ys + 2.5, TEND_AZ[0] - 8.0, TEND_AZ[-1] + 8.0, rr - 3.2, 1.4, naz=10, ny=1), L_FRAME))
pcs.append((*sector(150.0, 214.0, TEND_AZ[0] - 9.0, TEND_AZ[-1] + 9.0, lambda y, a: 19.6, 1.6, naz=10, ny=12), L_FRAME))       # bundle bed
part("Tendons_C", "Mech_SleeveC", pcs, GC_, "wrist", "tendon bundle (4 x r 1.6) on its bed, two clamp bars", az=list(TEND_AZ))
pcs = []
ax_t = tdir(0.5 * (TEND_AZ[0] + TEND_AZ[-1]))
for k, az in enumerate(TEND_AZ):                                           # grooved pulley wheels under each tendon
    c = P(az, 25.4, 218.0); pcs.append((*cyl(c - tdir(az) * 2.2, c + tdir(az) * 2.2, 3.4, 16, step=1e3), L_EDGE))
    pcs.append((*cyl(c - tdir(az) * 0.6, c + tdir(az) * 0.6, 2.7, 16, step=1e3), L_FRAME))
for az in (TEND_AZ[0] - 9.0, TEND_AZ[-1] + 9.0):                            # cheek plates + axle
    pcs.append((*box_at(P(az, 23.6, 218.0), azv(az, 1.0), tdir(az), YD, 5.4, 0.9, 6.0), L_FRAME))
    pcs.append((*cyl(P(az, 25.4, 218.0) - tdir(az) * 1.6, P(az, 25.4, 218.0) + tdir(az) * 1.6, 1.8, 12, step=1e3), L_GLOW))
pcs.append((*sector(212.0, 224.0, TEND_AZ[0] - 9.0, TEND_AZ[-1] + 9.0, 18.0, 2.6, naz=10, ny=2), L_FRAME))
part("Pulleys_C", "Mech_SleeveC", pcs, GC_, "wrist", "pulley block: four grooved wheels under the tendons, cheek plates, blue axle caps", y=[212, 224])

CY = 250.0
def zone(Rin, Rout, cy=CY):
    rin = lambda y, a: math.sqrt(max(Rin ** 2 - (y - cy) ** 2, 1.0))
    t = lambda y, a: math.sqrt(max(Rout ** 2 - (y - cy) ** 2, 1.0)) - rin(y, a)
    return rin, t


SLOT0, SLOT1 = TEND_AZ[0] - 18.0, TEND_AZ[-1] + 18.0
rin, t = zone(25.2, 28.0)
pcs = []
for (a0, a1) in ((168.0, SLOT0),):
    pcs.append((*sector(226.0, 244.0, a0, a1, rin, t, naz=max(4, int((a1 - a0) / 4)), ny=8), L_PLATE))
    pcs.append((*sector(226.0, 229.0, a0, a1, lambda y, a: rin(y, a) + t(y, a) - 0.2, 1.0, naz=max(4, int((a1 - a0) / 4)), ny=1), L_EDGE))
    pcs.append((*sector(238.0, 240.5, a0 + 2, a1 - 2, lambda y, a: rin(y, a) + t(y, a) - 0.4, 0.7, naz=max(4, int((a1 - a0) / 4)), ny=1), L_GLOW))
for az in (SLOT0,):                                                         # slot guide block
    pcs.append((*box_at(P(az, 27.6, 238.0), azv(az, 1.0), tdir(az), YD, 1.6, 2.0, 7.0), L_EDGE))
pcs.append((*sector(212.0, 226.5, 168.0, SLOT0, 18.0, lambda y, a: rin(226.5, a) - 18.0 + 2.0 * (y - 212.0) / 14.5, naz=24, ny=3), L_FRAME))  # neck to the cuff
pcs.append((*sector(212.0, 226.0, SLOT0, 528.0, 18.0, 4.0, naz=40, ny=3), L_FRAME))
part("Socket_C", "Mech_SleeveC", pcs, GC_, "wrist", "spherical wrist socket (sphere zone r 25.2 - 28 round the pivot) on the camera side az 168 - 254, open over the tendons, the thumb and the katana",
     y=[212, 244], r_max=28.0)

# ================================================================ hand side: spherical cap + tendon anchor block
rin, t = zone(22.0, 24.4)
pcs = []
for (a0, a1) in ((170.0, SLOT0 - 2.0),):
    pcs.append((*sector(247.0, 262.0, a0, a1, rin, t, naz=max(4, int((a1 - a0) / 4)), ny=5), L_FRAME))
pcs.append((*sector(252.5, 255.0, 172.0, SLOT0 - 4.0, lambda y, a: rin(y, a) + t(y, a) - 0.3, 0.6, naz=20, ny=1), L_GLOW))
for k, az in enumerate(TEND_AZ):
    q = STR[k]; B_ = np.array(q["b"][2])
    pcs.append((*box_at(B_ + azv(az, 1.0) * -0.8 + YD * 2.5, azv(az, 1.0), tdir(az), YD, 2.0, 2.4, 3.6), L_FRAME))      # tendon eye blocks
pcs.append((*sector(276.0, 286.0, TEND_AZ[0] - 8.0, TEND_AZ[-1] + 8.0, 23.6, 1.4, naz=10, ny=2), L_PLATE))              # anchor saddle
part("Cap_H", "Hand.R", pcs, GH_, "hand", "spherical cap on the hand (r 22 - 24.4, turns inside the socket) + tendon anchor saddle", y=[247, 286])

# ================================================================ moving parts
core()
for q in PIST:                                                            # bone rods: thick proximal bone, sliding sheath, distal bone
    A, B, d = piston3(q, 4.6, 3.6, 2.8, GA_, "forearm", "bone rod %s" % q["name"][9:], ball=4.6)
    n = q["name"]
    part(n + "_Knuckle", n + "_PR", [(*cyl(B - d * 4.4, B - d * 6.8, 4.1, 14, r1=3.3), L_PLATE)],
         GC_, "wrist", "distal bone head (flared)", TF=Matrix.Identity(4))
for q in STR:
    str_tube(q, 1.55, GH_, "hand", "extensor tendon pulley -> back of the hand (stretches with the wrist)")
ANA_LOG["forearm_v09"] = FA
