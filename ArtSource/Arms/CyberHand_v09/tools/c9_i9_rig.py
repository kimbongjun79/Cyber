# v09 final (idea 3 "drive modules" as confirmed in GPT_I3_IDLE_v4 / GPT_I3_GUARD_v4 / GPT_I3_6VIEW_v3): helper lists for c9_anatomy_rig.py
# (forearm frame, mm).
#   one hydraulic piston on the top face of the wrist section (C, az 185, axis r 37 - between the default-pose camera, C az 130, and the
#   guard camera, C az 233) driving a hinge on the index-side face of the hand through a link rod = a slider-crank: the rod end
#   (Mech_Ana_Hyd) rides on the piston line and is held at the link length from the hinge (Mech_Ana_Hyd_T, az 185 r 43 y 266) -> the piston
#   extends / retracts with wrist flexion and deviation; the link (Mech_Ana_Hyd_L) aims at the hinge.
#   The wrist section C (shell, three rings, piston, link) turns with the hand (forearm twist); the rotary joint is the seam at y 60 between
#   the elbow block (A, twist 0), the band of B (half the twist) and C (full twist).
HYD_AZ, HYD_R, HYD_L = 185.0, 37.0, 58.0
HINGE = (185.0, 43.0, 266.0)


def _p(az, r, y):
    a = math.radians(az); return (-math.sin(a) * r, y, -math.cos(a) * r)


def _rest_rod_end():
    """rest y of the rod end on the piston line at the link length from the hinge (bisection)."""
    h = np.array(_p(*HINGE)); lo, hi = 100.0, HINGE[2]
    for _ in range(60):
        m = 0.5 * (lo + hi)
        if np.linalg.norm(np.array(_p(HYD_AZ, HYD_R, m)) - h) > HYD_L:
            lo = m
        else:
            hi = m
    return 0.5 * (lo + hi)


HYD_Y0 = _rest_rod_end()
SLDR = [dict(name="Mech_Ana_Hyd", bone="Mech_SleeveC", p=_p(HYD_AZ, HYD_R, HYD_Y0), target=("Hand.R", "F", _p(*HINGE)), L=HYD_L, iters=5)]
