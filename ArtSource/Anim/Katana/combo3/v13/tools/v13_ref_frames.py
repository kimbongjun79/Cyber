"""Extract reference frames from C:/dev/Cyber/attack_katana (read-only) and build contact sheets.  System Python + OpenCV + Pillow.

  python v13/tools/v13_ref_frames.py OUTDIR F0-F1 [F0-F1 ...]

Writes OUTDIR/fNNNN.png (original 910x512) for every frame of the ranges and OUTDIR/sheet_F0-F1.png (6 columns, frame number on each cell).
Frame numbers are 0-based video frames at 30 fps (same numbering as ArtSource/Anim/Katana/inventory/MOTION_INVENTORY.md).
"""
import os, sys
import cv2
from PIL import Image, ImageDraw, ImageFont

SRC = 'C:/dev/Cyber/attack_katana'
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
cap = cv2.VideoCapture(SRC)
print('fps', cap.get(cv2.CAP_PROP_FPS), 'frames', cap.get(cv2.CAP_PROP_FRAME_COUNT))
F = ImageFont.truetype('C:/Windows/Fonts/malgunbd.ttf', 22)
for rg in sys.argv[2:]:
    a, b = (int(x) for x in rg.split('-'))
    cap.set(cv2.CAP_PROP_POS_FRAMES, a)
    ims = []
    for f in range(a, b + 1):
        ok, fr = cap.read()
        if not ok:
            break
        im = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
        im.save(os.path.join(out, 'f%04d.png' % f))
        ims.append((f, im))
    cols, w = 6, 455
    h = int(ims[0][1].size[1] * w / ims[0][1].size[0])
    sh = Image.new('RGB', (cols * w, ((len(ims) + cols - 1) // cols) * h), (0, 0, 0))
    d = ImageDraw.Draw(sh)
    for i, (f, im) in enumerate(ims):
        x, y = (i % cols) * w, (i // cols) * h
        sh.paste(im.resize((w, h)), (x, y))
        d.rectangle([x, y, x + 120, y + 28], fill=(0, 0, 0))
        d.text((x + 4, y + 2), 'f%d  %.2fs' % (f, f / 30.0), fill=(255, 255, 0), font=F)
    sh.save(os.path.join(out, 'sheet_%d-%d.png' % (a, b)))
    print('sheet', a, b, len(ims))
