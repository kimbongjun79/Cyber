"""v09 idea videos (system Python + Pillow + imageio-ffmpeg):  python tools/c9_video.py
Renders: tools/c9_render_seq.py, CAM_FP_Anim 1280x720 with the action's camera / body effect layers, Cycles 16 spp, whole frames (normal speed).
  idea<N>_guard_FP_1x.mp4     GuardEnter -> GuardHold -> GuardHitHeavy (moves6 v05), first person      (N = 1, 2, 3)
  idea<N>_attack3_FP_1x.mp4   Combo3_Attack3 (3-hit), first person
H.264 yuv420p, 30 fps, no audio."""
import os, shutil, subprocess
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "video"); TMP = os.path.join(ROOT, "work", "video_tmp"); R = os.path.join(ROOT, "render")
FF = "C:/Users/kym86/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe"
KB = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s)
os.makedirs(OUT, exist_ok=True)
NAMES = {1: "안 1 중장갑 피스톤", 2: "안 2 노출 골격·텐던", 3: "안 3 모듈 구동부"}
SEQ = {"guard": [("Katana_GuardEnter", 11, "가드 진입"), ("Katana_GuardHold", 30, "가드 유지"), ("Katana_GuardHitHeavy", 20, "강한 피격")],
       "attack3": [("Attack3", 45, "3연타")]}
for n in (1, 2, 3):
    for key, seq in SEQ.items():
        d = os.path.join(TMP, "i%d_%s" % (n, key)); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); i = 0
        for an, f1, nm in seq:
            for f in range(f1 + 1):
                im = Image.open(os.path.join(R, "i%d" % n, an, "fp", "s%05d.png" % (f * 100))).convert("RGB"); dr = ImageDraw.Draw(im)
                t = "v09 %s · %s %s f%d · 정상 속도" % (NAMES[n], nm, an, f); w = dr.textlength(t, font=KB(22)) + 20
                dr.rectangle([0, 0, w, 34], fill=(18, 18, 18)); dr.text((8, 4), t, fill=(255, 255, 255), font=KB(22))
                im.save(os.path.join(d, "c%05d.png" % i)); i += 1
        name = "idea%d_%s_FP_1x.mp4" % (n, key)
        subprocess.run([FF, "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(d, "c%05d.png"), "-c:v", "libx264", "-preset", "medium",
                        "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(OUT, name)], check=True)
        shutil.rmtree(d, ignore_errors=True); print("C9VID", name, i)
shutil.rmtree(TMP, ignore_errors=True)
