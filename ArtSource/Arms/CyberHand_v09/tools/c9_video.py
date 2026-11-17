"""v09 videos (system Python + Pillow + imageio-ffmpeg):  python tools/c9_video.py
Renders: tools/c9_render_seq.py on CyberArm_v09.blend, 1280x720 Cycles 16 spp (fp, with the action's camera / body effect layers) or 12 spp
(wrist close-up, camera carried by the elbow block):
  v09_attack3_FP_1x.mp4        Combo3_Attack3 f0 - 45 (3 hits), first person, whole frames = normal speed      render/final/<Action>/fp
  v09_guard_FP_1x.mp4          GuardEnter -> GuardHold -> GuardHitHeavy -> GuardExit (moves6 v05), first person, normal speed
  v09_wrist_close_quarter.mp4  wrist module / piston / link close-up, Attack3 then the guard sequence, 0.25-frame steps = 1/4 speed
                               render/final/<Action>/wrist
H.264 yuv420p, 30 fps, no audio."""
import os, shutil, subprocess
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "video"); TMP = os.path.join(ROOT, "work", "video_tmp"); R = os.path.join(ROOT, "render", "final")
FF = "C:/Users/kym86/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe"
KB = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 22)
os.makedirs(OUT, exist_ok=True)
GUARD = [("Katana_GuardEnter", 11, "가드 진입"), ("Katana_GuardHold", 30, "가드 유지"), ("Katana_GuardHitHeavy", 20, "강한 피격"),
         ("Katana_GuardExit", 13, "가드 해제")]
VIDS = [("v09_attack3_FP_1x.mp4", "fp", 1.0, [("Combo3_Attack3", 45, "3연타")], "정상 속도"),
        ("v09_guard_FP_1x.mp4", "fp", 1.0, GUARD, "정상 속도"),
        ("v09_wrist_close_quarter.mp4", "wrist", 0.25, [("Combo3_Attack3", 45, "3연타")] + GUARD, "1/4 속도")]
for name, view, step, seq, spd in VIDS:
    d = os.path.join(TMP, name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); i = 0
    for an, f1, nm in seq:
        for k in range(int(round(f1 / step)) + 1):
            f = k * step
            im = Image.open(os.path.join(R, an, view, "s%05d.png" % int(round(f * 100)))).convert("RGB"); dr = ImageDraw.Draw(im)
            t = "v09 · %s %s f%s · %s" % (nm, an, ("%d" % f) if step == 1.0 else ("%.2f" % f), spd); w = dr.textlength(t, font=KB) + 20
            dr.rectangle([0, 0, w, 34], fill=(18, 18, 18)); dr.text((8, 4), t, fill=(255, 255, 255), font=KB)
            im.save(os.path.join(d, "c%05d.png" % i)); i += 1
    subprocess.run([FF, "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(d, "c%05d.png"), "-c:v", "libx264", "-preset", "medium",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(OUT, name)], check=True)
    shutil.rmtree(d, ignore_errors=True); print("C9VID", name, i)
shutil.rmtree(TMP, ignore_errors=True)
