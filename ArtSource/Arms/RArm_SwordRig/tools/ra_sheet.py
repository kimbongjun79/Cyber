"""Compose a labelled image grid (system Python + Pillow).

  python tools/ra_sheet.py OUT.png COLS CELL_W TITLE  img1.png=label1  img2.png=label2 ...
  python tools/ra_sheet.py all        (re-makes the evidence sheets that change with the rig controls, from evidence/render
                                       and evidence/ui; run from ArtSource/Arms/RArm_SwordRig)
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont


def font(size):
    for name in ('malgun.ttf', 'arial.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def sheet(out, cols, cell_w, title, items):
    ims = []
    for path, _ in items:
        im = Image.open(path).convert('RGB')
        ims.append(im.resize((cell_w, round(im.height * cell_w / im.width)), Image.LANCZOS))
    h = max(im.height for im in ims)
    fs = max(16, cell_w // 34)
    strip = fs + 14
    rows = (len(ims) + cols - 1) // cols
    top = 56 if title else 0
    s = Image.new('RGB', (cell_w * cols, (h + strip) * rows + top), (12, 12, 12))
    d = ImageDraw.Draw(s)
    if title:
        d.text((12, 12), title, fill=(255, 255, 255), font=font(30))
    for i, (im, (_, label)) in enumerate(zip(ims, items)):
        x, y = (i % cols) * cell_w, top + (i // cols) * (h + strip)
        d.text((x + 8, y + 5), label, fill=(255, 255, 255), font=font(fs))
        s.paste(im, (x, y + strip))
    s.save(out)
    print('wrote', out, s.size)


R, U, E = 'evidence/render/', 'evidence/ui/', 'evidence/'


def _r(stem, label):
    return (R + stem + '.png', label)


ALL = [
    ('RA_FP_four_poses_sheet.png', 2, 960,
     'CAM_FP_Fixed_VFOV60, GRIP CLOSE 1 (Cycles). forward = provisional candidate (FWD SWITCH < 0.5 = view)',
     [_r('RA_FP_normal', 'normal (SWORD POSE 0)'), _r('RA_FP_forward', 'forward view variant (SWORD POSE 1, FWD SWITCH 0, provisional)'),
      _r('RA_FP_ready', 'upper-right ready (SWING CHECK 0.5)'), _r('RA_FP_finish', 'lower-left finish (SWING CHECK 1)')]),
    ('RA_FP_forward_options_sheet.png', 2, 960,
     'Forward candidates, both provisional (user decision pending). FWD SWITCH dial is a switch: <0.5 view, >=0.5 exact',
     [_r('RA_FP_forward', 'view: blade 16.1 deg off camera forward (FWD SWITCH 0)'),
      _r('RA_FP_candidate_forward_exact', 'exact: blade 0.00 deg, elbow raised (FWD SWITCH 1)')]),
    ('RA_Transitions_sheet.png', 6, 400,
     'Dial sweeps (FP). Rows: SWORD POSE view | SWING CHECK | SWORD POSE exact | SWING CHECK from exact (unwinds 0-0.25)',
     [_r('RA_Trans_swordpose_0', 'POSE 0'), _r('RA_Trans_swordpose_0.25', '0.25'), _r('RA_Trans_swordpose_0.5', '0.5'),
      _r('RA_Trans_swordpose_0.625', '0.625'), _r('RA_Trans_swordpose_0.75', '0.75'), _r('RA_Trans_swordpose_1', '1 view'),
      _r('RA_Trans_swingcheck_0', 'CHECK 0'), _r('RA_Trans_swingcheck_0.25', '0.25 (still normal at POSE 0)'), _r('RA_Trans_swingcheck_0.5', '0.5 ready'),
      _r('RA_Trans_swingcheck_0.75', '0.75'), _r('RA_Trans_swingcheck_0.875', '0.875'), _r('RA_Trans_swingcheck_1', '1 finish'),
      _r('RA_Trans_swordpose_0.75', 'exact POSE 0.75 (= view)'), _r('RA_Trans_swordpose_exact_0.8125', 'exact 0.8125'),
      _r('RA_Trans_swordpose_exact_0.875', 'exact 0.875 (nx1)'), _r('RA_Trans_swordpose_exact_0.90625', 'exact 0.90625'),
      _r('RA_Trans_swordpose_exact_0.9375', 'exact 0.9375 (nx2)'), _r('RA_Trans_swordpose_exact_1', 'exact 1'),
      _r('RA_Trans_check_from_exact_0.0625', 'exact+CHECK 0.0625'), _r('RA_Trans_check_from_exact_0.125', '0.125'),
      _r('RA_Trans_check_from_exact_0.1875', '0.1875'), _r('RA_Trans_check_from_exact_0.25', '0.25 (= normal)'),
      _r('RA_Trans_check_from_exact_0.375', '0.375'), _r('RA_Trans_check_from_exact_0.5', '0.5 ready')]),
    ('RA_Transitions_exact_side_sheet.png', 4, 600,
     'SWORD POSE exact path, side ortho: the elbow rises over the top (swivel 84 -> 127 -> 148 -> 169 deg), no flip',
     [_r('RA_Trans_swordpose_exact_0.8125_side', 'exact 0.8125'), _r('RA_Trans_swordpose_exact_0.875_side', 'exact 0.875 (nx1)'),
      _r('RA_Trans_swordpose_exact_0.9375_side', 'exact 0.9375 (nx2)'), _r('RA_Trans_swordpose_exact_1_side', 'exact 1')]),
    ('RA_ROM_wrist_overlimit_sheet.png', 5, 400,
     'Wrist requests past the limits (normal preset): the hand stops at the limit, no flip; read-out = IK turn gap',
     [_r('RA_Joint_wrist_ulnar_normal', 'preset (dev +30.9)'), _r('RA_ROM_over_dev_Z+20_ulnar', 'Z +20: dev 50.9 req -> 35.0, gap 15.9'),
      _r('RA_ROM_over_dev_Z+60_ulnar', 'Z +60: dev 90.9 req -> 35.0, gap 55.9'),
      _r('RA_ROM_over_dev_Z+100_ulnar', 'Z +100: dev 130.9 req -> 35.0, gap 95.9'),
      _r('RA_ROM_over_dev_Z-90_ulnar', 'Z -90: dev -59.0 req -> -20.0, gap 39.0'),
      _r('RA_Joint_wrist_dorsal_normal', 'preset (dorsal view)'), _r('RA_ROM_over_flex_X-90_dorsal', 'X -90: gap 14.1'),
      _r('RA_ROM_over_flex_X+90_dorsal', 'X +90: gap 10.0'), _r('RA_ROM_over_twist_Y+60_dorsal', 'Y +60: twist 116 req -> 80, gap 35.6'),
      _r('RA_ROM_over_twist_Y+100_dorsal', 'Y +100: twist 156 req -> 80, gap 75.6')]),
    ('RA_UI_sheet.png', 3, 1000, 'Real Blender UI (GUI, --disable-autoexec): named controls, dials, read-outs',
     [(U + 'UI_%s_window.png' % s, l) for s, l in (
         ('a_as_opened', 'as opened'), ('b_as_opened_overview_named_controls', 'overview: IK_Hand.R, IK_ElbowPole.R'),
         ('c_ik_target_moved_left_up', 'IK_Hand.R moved'), ('d_ik_target_turned_fp', 'IK_Hand.R turned -40 Y'),
         ('e_elbow_pole_moved_down', 'IK_ElbowPole.R moved'), ('f_sword_pose_1_forward', 'SWORD POSE 1 (view)'),
         ('f2_sword_pose_1_variant_exact', 'SWORD POSE 1 + FWD SWITCH 1 (exact)'),
         ('f3_sword_pose_0875_exact_elbow_rising', 'exact path at 0.875: elbow over the top'),
         ('g_swing_check_05_ready', 'SWING CHECK 0.5 ready'), ('g2_swing_check_0125_from_exact_unwinding', 'exact + SWING CHECK 0.125: unwinding'),
         ('h_swing_check_1_finish', 'SWING CHECK 1 finish'), ('i_grip_close_0_at_ready', 'GRIP CLOSE 0 at ready'),
         ('j_out_of_reach_readout', 'out of reach: IK reach gap'), ('l_wrist_over_limit_turn_gap_readout', 'wrist past limit: IK turn gap'),
         ('k_back_to_normal', 'back to normal'))]),
]

if __name__ == '__main__':
    if sys.argv[1:] == ['all']:
        for out, cols, cw, title, items in ALL:
            sheet(E + out, cols, cw, title, items)
        raise SystemExit
    out, cols, cw, title = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    items = [tuple(a.split('=', 1)) for a in sys.argv[5:]]
    sheet(out, cols, cw, title, items)
