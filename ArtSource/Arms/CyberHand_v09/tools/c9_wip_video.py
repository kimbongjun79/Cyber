"""v09 wrist / piston close-up videos (system Python + Pillow + imageio-ffmpeg):
  python tools/c9_wip_video.py <render dir> <out mp4> <title> <Action:F1> [<Action:F1> ...]
frames: <render dir>/<Action>/wrist/s<frame x 100>.png at 0.5-frame steps (tools/c9_render_seq.py ... 0.5 wrist), played at 30 fps = half
speed of the 30 fps animation; H.264 yuv420p, no audio."""
import os, sys, shutil, subprocess
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RD, OUTF, TITLE = sys.argv[1], sys.argv[2], sys.argv[3]
SEQ = [(a.split(":")[0], float(a.split(":")[1])) for a in sys.argv[4:]]
FF = "C:/Users/kym86/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe"
KB = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 22)
TMP = os.path.join(ROOT, "work", "wipvid_tmp"); shutil.rmtree(TMP, ignore_errors=True); os.makedirs(TMP)
i = 0
for an, f1 in SEQ:
    f = 0.0
    while f <= f1 + 1e-6:
        p = os.path.join(RD, an, "wrist", "s%05d.png" % int(round(f * 100)))
        im = Image.open(p).convert("RGB"); dr = ImageDraw.Draw(im)
        t = "%s · %s f%.1f · 1/2 속도" % (TITLE, an.replace("Katana_", "").replace("Combo3_", ""), f); w = dr.textlength(t, font=KB) + 20
        dr.rectangle([0, 0, w, 34], fill=(18, 18, 18)); dr.text((8, 4), t, fill=(255, 255, 255), font=KB)
        im.save(os.path.join(TMP, "c%05d.png" % i)); i += 1; f += 0.5
os.makedirs(os.path.dirname(os.path.abspath(OUTF)), exist_ok=True)
subprocess.run([FF, "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(TMP, "c%05d.png"), "-c:v", "libx264", "-preset", "medium",
                "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUTF], check=True)
shutil.rmtree(TMP, ignore_errors=True); print("C9WIPVID", OUTF, i)
