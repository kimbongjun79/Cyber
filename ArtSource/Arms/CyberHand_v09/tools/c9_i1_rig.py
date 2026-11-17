# v09 idea 1 "heavy armour + pistons": helper lists for c9_anatomy_rig.py (forearm frame, mm).
#   twin forearm cylinders (A carriage -> C carriage) on the open camera side, exposed between the armour lames and the keel
#   two wrist side pistons from the wrist ring (C) to the back-of-hand bracket (Hand.R) at the az 222 / 262 (both on the side away from the katana; az 318 was compressed to 22 mm in the 35 deg deviation, az 138 ran through the thumb) (clear of the katana
#   zone az 0 - 105): they extend / retract with wrist flexion, deviation and twist
CYLS = [dict(az=160.0, r=19.0, ya=54.0, yc=186.0, se=1.0), dict(az=215.0, r=19.0, ya=58.0, yc=186.0, se=-1.0)]
HOSES = [dict(az=252.0, r=13.0, ya=46.0, yc=188.0)]


def _p(az, r, y):
    a = math.radians(az); return (-math.sin(a) * r, y, -math.cos(a) * r)


PIST = [dict(name="Mech_Ana_WP0", a=("Mech_SleeveC", "F", _p(222.0, 30.5, 198.0)), b=("Hand.R", "F", _p(222.0, 32.0, 262.0))),
        dict(name="Mech_Ana_WP1", a=("Mech_SleeveC", "F", _p(262.0, 30.5, 194.0)), b=("Hand.R", "F", _p(262.0, 32.0, 262.0)))]
