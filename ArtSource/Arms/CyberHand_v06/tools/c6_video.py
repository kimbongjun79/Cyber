"""Videos of CyberArm_v06 (system Python + Pillow + imageio-ffmpeg).   python tools/c6_video.py
16:9, H.264 yuv420p, 30 fps, no audio (frames of Combo3_Attack3 0-45; whole frames = normal speed):
  attack3_v06_FP_1x.mp4         1280x720 first person (scene camera CAM_FP_Anim; render/Attack3/fp)
  attack3_v06_forearm_1x.mp4    1280x720 forearm close-up (render/Attack3/fore), CF_Glow / ARM_STRETCH printed
  attack3_v05_v06_FP_1x.mp4     2560x1440 v05 | v06, same camera, scene lights and studio world (v05 = CyberHand_v05/render/Attack3/fp, same
                                sequence script and settings); lower row = the lower-right quarter of the same frames (where the forearm and
                                wrist sit in the guard pose) enlarged 1.63x"""
import os, shutil, subprocess
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "video"); TMP = os.path.join(ROOT, "work", "video_tmp")
FF = "C:/Users/kym86/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe"
R6 = os.path.join(ROOT, "render", "Attack3"); R5 = os.path.normpath(os.path.join(ROOT, "..", "CyberHand_v05", "render", "Attack3"))
KB = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s); KF = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", s)
os.makedirs(OUT, exist_ok=True)
FXV = {}
for ln in open(os.path.join(ROOT, "unity_export", "Combo3_Attack3_CyberFX_q.csv")).read().split("\n")[1:]:
    if ln.strip():
        c = ln.split(","); FXV[round(float(c[0]), 2)] = (float(c[2]), float(c[4]))


def fresh(s):
    p = os.path.join(TMP, s); shutil.rmtree(p, ignore_errors=True); os.makedirs(p); return p


def encode(d, name):
    subprocess.run([FF, "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(d, "c%05d.png"), "-c:v", "libx264", "-preset", "medium",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(OUT, name)], check=True)
    print("C6VID", name, flush=True)


def label(im, t, sub=None):
    d = ImageDraw.Draw(im); w = d.textlength(t, font=KB(22)) + 20
    d.rectangle([0, 0, w, 34], fill=(18, 18, 18)); d.text((8, 4), t, fill=(255, 255, 255), font=KB(22))
    if sub:
        w2 = d.textlength(sub, font=KF(18)) + 20
        d.rectangle([0, im.height - 30, w2, im.height], fill=(18, 18, 18)); d.text((8, im.height - 28), sub, fill=(200, 200, 200), font=KF(18))


for view, nm, title in (("fp", "FP_1x", "1인칭 (정상 속도)"), ("fore", "forearm_1x", "아래팔 클로즈업 (정상 속도)")):
    d = fresh(nm)
    for f in range(46):
        im = Image.open(os.path.join(R6, view, "s%05d.png" % (f * 100))).convert("RGB")
        g, s = FXV[float(f)]
        sub = ("CF_Glow %.2f  ARM_STRETCH %.3f" % (g, s)) if view != "fp" else None
        label(im, "CyberArm v06 · Combo3_Attack3 f%d · %s" % (f, title), sub); im.save(os.path.join(d, "c%05d.png" % f))
    encode(d, "attack3_v06_%s.mp4" % nm); shutil.rmtree(d, ignore_errors=True)
d = fresh("pair")
for f in range(46):
    cv = Image.new("RGB", (2560, 1440), (18, 18, 18)); dr = ImageDraw.Draw(cv)
    for j, (root, t, col) in enumerate(((os.path.join(R5, "fp"), "v05", (255, 255, 255)), (os.path.join(R6, "fp"), "v06", (120, 230, 220)))):
        src = Image.open(os.path.join(root, "s%05d.png" % (f * 100))).convert("RGB")
        x = 27 + j * 1266
        cv.paste(src.resize((1240, 698), Image.LANCZOS), (x, 110)); dr.text((x, 64), "%s  Attack3 f%d" % (t, f), fill=col, font=KB(32))
        cr = src.crop((src.width // 2, src.height // 2, src.width, src.height)).resize((1045, 588), Image.LANCZOS)
        cv.paste(cr, (x + 97, 840)); dr.text((x, 800), "%s  오른쪽 아래 1/4 확대 (1.63배)" % t, fill=col, font=KF(28))
    dr.text((40, 12), "3연타 Combo3_Attack3 — v05 | v06 (같은 카메라 CAM_FP_Anim, 같은 조명, Cycles 16spp, 정상 속도)", fill=(255, 255, 255), font=KB(36))
    cv.save(os.path.join(d, "c%05d.png" % f))
encode(d, "attack3_v05_v06_FP_1x.mp4")
shutil.rmtree(TMP, ignore_errors=True)
