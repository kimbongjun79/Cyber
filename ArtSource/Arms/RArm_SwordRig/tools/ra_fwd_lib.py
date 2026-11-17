"""Paths and world-direction measures for the v03 normal-preset change (katana tip lower / blade further forward).

Builds on ra_tip_lib (same tip vertex, screen fractions, wrist angles, collisions).  Importing this module points the
shared helpers at the v03 evidence folder and adds RArm_SwordRig_v02.blend to the files that must stay byte-identical.
World axes of the scene: +Y = forward (the fixed FP camera looks along +Y), +Z = up, +X = the character's right.
"""
import os, math
import ra_lib as A
import ra_tip_lib as T

V02_BLEND = T.V02_BLEND
V03_BLEND = os.path.join(A.ROOT, 'RArm_SwordRig_v03.blend')
EVID = os.path.join(A.EVID, 'v03_forward_tip')
DESIGN = os.path.join(A.WORK, 'fwd_tip_design.json')
READ_ONLY = A.PROTECTED + [T.V01_BLEND, V02_BLEND]
T.EVID, T.READ_ONLY = EVID, READ_ONLY

# left-side orthographic evidence camera (built per render by ra_fwd_render_side.py, not stored in any .blend): stands on
# the character's left (-X) and looks along +X towards the character's right, up = +Z.  In its image world forward (+Y)
# points to the LEFT and world up is up.  ortho_scale is the width of the image in metres.
SIDE_L = dict(name='RA_TmpCam_SideLeft', position=(-3.0, 0.42, 1.62), looks_along=(1.0, 0.0, 0.0), up=(0.0, 0.0, 1.0),
              ortho_scale=1.4, resolution=(1600, 1200), clip=(0.1, 10.0))


def side_px(P):
    """world point -> (x, y) pixels in the SIDE_L image (y from the top)."""
    w, h = SIDE_L['resolution']
    k = w / SIDE_L['ortho_scale']
    return w / 2 - (P[1] - SIDE_L['position'][1]) * k, h / 2 - (P[2] - SIDE_L['position'][2]) * k


def blade_facts(s):
    """world direction of the katana in a ra_tip_lib state: blade axis (katana local +Z) and the guard -> tip chord."""
    b = s['blade']
    c = [t - g for t, g in zip(s['tip'], s['guard'])]
    n = math.sqrt(sum(x * x for x in c))
    c = [x / n for x in c]
    return dict(axis_right=b[0], axis_forward=b[1], axis_up=b[2],
                axis_elevation_deg=math.degrees(math.asin(max(-1.0, min(1.0, b[2])))),      # above the horizontal plane
                axis_side_deg=math.degrees(math.atan2(b[2], b[1])),                          # above forward, in the side (YZ) view
                axis_heading_deg=math.degrees(math.atan2(b[0], b[1])),                       # right of forward, in the top view
                chord_forward=c[1], chord_up=c[2], chord_len_mm=n * 1000,
                chord_elevation_deg=math.degrees(math.asin(max(-1.0, min(1.0, c[2])))),
                chord_side_deg=math.degrees(math.atan2(c[2], c[1])),
                tip_forward_of_wrist_mm=(s['tip'][1] - s['wrist'][1]) * 1000, tip_above_wrist_mm=(s['tip'][2] - s['wrist'][2]) * 1000,
                tip_right_of_wrist_mm=(s['tip'][0] - s['wrist'][0]) * 1000,
                tip_forward_of_eye_mm=(s['tip'][1] - A.EYE[1]) * 1000, tip_above_eye_mm=(s['tip'][2] - A.EYE[2]) * 1000)
