"""Compose labelled comparison sheets from the rendered evidence (system Python + Pillow).

  python tools/sg_sheets.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

EV = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'evidence')


def font(size):
    for name in ('malgun.ttf', 'arial.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def sheet(files, labels, cols, out, cell=None, title=None):
    """grid of images; each label sits in its own strip above the image (never over the picture)."""
    ims = [Image.open(os.path.join(EV, f)).convert('RGB') for f in files]
    if cell:
        ims = [im.resize(cell, Image.LANCZOS) for im in ims]
    w, h = ims[0].size
    fs = max(20, w // 40)
    strip = fs + 16
    rows = (len(ims) + cols - 1) // cols
    top = 60 if title else 0
    s = Image.new('RGB', (w * cols, (h + strip) * rows + top), (12, 12, 12))
    d = ImageDraw.Draw(s)
    if title:
        d.text((14, 12), title, fill=(255, 255, 255), font=font(36))
    for i, (im, lb) in enumerate(zip(ims, labels)):
        x, y = (i % cols) * w, top + (i // cols) * (h + strip)
        d.text((x + 10, y + 6), lb, fill=(255, 255, 255), font=font(fs))
        s.paste(im, (x, y + strip))
    s.save(os.path.join(EV, out))
    print('wrote', out, s.size)


sheet(['SG_FP_a_normal_close1_pose0.png', 'SG_FP_c_forward_close1_pose1.png'],
      ['SWORD POSE 0 = normal ready (GRIP CLOSE 1)', 'SWORD POSE 1 = forward point (GRIP CLOSE 1)'], 2,
      'SG_FP_compare_normal_vs_forward.png', title='Same fixed camera CAM_FP_Fixed_VFOV60 (vertical FOV 60, 1920x1080)')
sheet(['SG_FP_seq_pose_000.png', 'SG_FP_seq_pose_025.png', 'SG_FP_seq_pose_050.png', 'SG_FP_seq_pose_075.png', 'SG_FP_seq_pose_100.png'],
      ['POSE 0.00', 'POSE 0.25', 'POSE 0.50', 'POSE 0.75', 'POSE 1.00'], 5, 'SG_FP_pose_transition_sheet.png', cell=(768, 432),
      title='SWORD POSE 0 -> 1 at GRIP CLOSE 1 (first-person camera)')
sheet(['SG_World_Side_pose0.png', 'SG_World_Side_pose1.png', 'SG_World_Top_pose0.png', 'SG_World_Top_pose1.png'],
      ['side (from +X), SWORD POSE 0', 'side (from +X), SWORD POSE 1', 'top, SWORD POSE 0', 'top, SWORD POSE 1'], 2,
      'SG_World_forward_check_sheet.png', cell=(900, 900),
      title='Orthographic check: yellow rod = CAM_FP forward axis from the eye (1.4 m); pose 1 blade runs parallel to it')
for pose in ('normal', 'forward'):
    sheet(['SG_Grip_close_%s_%s.png' % (c, pose) for c in ('000', '025', '050', '070', '085', '100')],
          ['GRIP CLOSE %s' % c for c in ('0.00', '0.25', '0.50', '0.70', '0.85', '1.00')], 3,
          'SG_Grip_close_sequence_%s_sheet.png' % pose, cell=(700, 700),
          title='GRIP CLOSE 0 -> 1, palm-side close-up (QA_Grip_PalmSide), SWORD POSE %s' % ('0' if pose == 'normal' else '1'))
    sheet(['SG_Close_%s_%s.png' % (c, pose) for c in ('PalmSide', 'ThumbContact', 'EdgeSide', 'Dorsal', 'GuardIndex', 'ButtAxial')],
          ['palm side (finger wrap)', 'thumb contact', 'edge side (proximal phalanges)', 'back of hand', 'index / guard', 'butt axial (wrap section)'], 3,
          'SG_Closeups_%s_sheet.png' % pose, cell=(700, 700),
          title='GRIP CLOSE 1, SWORD POSE %s - close-ups (cameras ride on Katana_Socket.R)' % ('0' if pose == 'normal' else '1'))
