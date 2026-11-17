# v09 idea 2 "exposed skeleton + tendons": helper lists for c9_anatomy_rig.py (forearm frame, mm).
#   two bone rods (ulna az 112, radius az 208, r 19) from the elbow (A) to the wrist (C), three-stage telescopes: as the wrist (C) twists against
#   the elbow (A) the two rods wind round the core (helix up to 79 deg), and they slide with ARM_STRETCH
#   four extensor tendons from the pulley block on the wrist (C) to the anchor block on the back of the hand (Hand.R): stretched by the wrist
#   flexion / deviation (Stretch To)


def _p(az, r, y):
    a = math.radians(az); return (-math.sin(a) * r, y, -math.cos(a) * r)


PIST = [dict(name="Mech_Ana_Ulna", a=("Mech_SleeveA", "F", _p(112.0, 19.0, 47.0)), b=("Mech_SleeveC", "F", _p(112.0, 19.0, 214.0))),
        dict(name="Mech_Ana_Radius", a=("Mech_SleeveA", "F", _p(208.0, 19.0, 47.0)), b=("Mech_SleeveC", "F", _p(208.0, 19.0, 214.0)))]
TEND_AZ = (266.0, 278.0, 290.0, 302.0)
STR = [dict(name="Mech_Ana_Tend%d" % k, a=("Mech_SleeveC", "F", _p(az, 31.0, 218.0)), b=("Hand.R", "F", _p(az, 26.6, 280.0))) for k, az in enumerate(TEND_AZ)]
