# v09 idea 3 "drive modules": helper lists for c9_anatomy_rig.py (forearm frame, mm).
#   wrist rotation module: ring gear on Mech_Ana_RingGear (child of Mech_SleeveC) counter-rotates by the forearm twist (x -1), i.e. it stays put
#   relative to the elbow while the drive housing on C turns round it; the pinion in the housing (Mech_Ana_Pinion, child of Mech_SleeveC) spins by
#   ring / pinion = 22 / 4.4 times the twist -> the pinion rolls round the ring gear
#   one heavy linkage actuator over the top of the wrist, C -> back of the hand (three-stage, extends with wrist flexion / deviation)


def _p(az, r, y):
    a = math.radians(az); return (-math.sin(a) * r, y, -math.cos(a) * r)


SPIN = [dict(name="Mech_Ana_RingGear", bone="Mech_SleeveC", frame="F", p=(0.0, 204.0, 0.0), d=(0.0, 1.0, 0.0), src="ForearmTwist_Wrist.R", ax="Y", ratio=-1.0),
        dict(name="Mech_Ana_Pinion", bone="Mech_SleeveC", frame="F", p=_p(228.0, 26.4, 204.0), d=(0.0, 1.0, 0.0), src="ForearmTwist_Wrist.R", ax="Y",
             ratio=22.0 / 4.4)]
PIST = [dict(name="Mech_Ana_Act", a=("Mech_SleeveC", "F", _p(287.0, 33.0, 182.0)), b=("Hand.R", "F", _p(287.0, 33.0, 277.0)))]
