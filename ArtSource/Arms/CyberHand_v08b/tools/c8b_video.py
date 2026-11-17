"""Videos of CyberArm_v08b (system Python + Pillow + imageio-ffmpeg).   python tools/c8b_video.py
16:9, H.264 yuv420p, 30 fps, no audio; whole frames = normal speed, 0.25-frame steps at 30 fps = 4x slower.  Renders: tools/c8b_render_seq.py
(CAM_FP_Anim 1280x720 with the action's own camera / body effect layers, Cycles 16 spp; 'fore' = forearm close-up following the forearm).
  guard_v08b_FP_1x.mp4              GuardEnter -> GuardHold -> GuardHitHeavy -> GuardExit (moves6 v05), first person, normal speed
  guard_v06_v08_v08b_FP_1x.mp4      the same sequence v06 | v08 | v08b side by side, lower-right quarter enlarged below each
  attack3_v08b_FP_1x.mp4            Combo3_Attack3 (3-hit), first person, normal speed
  attack3_v08b_forearm_quarter.mp4  Combo3_Attack3 forearm close-up, 0.25 frame steps (4x slower), cylinder length printed
  guard_v08b_forearm_1x.mp4         the guard sequence, forearm close-up, normal speed, cylinder length printed
Printed values come from evidence/motion_v08b.json (the same constraint evaluation)."""
import os, json, shutil, subprocess
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "video"); TMP = os.path.join(ROOT, "work", "video_tmp"); R = os.path.join(ROOT, "render")
FF = "C:/Users/kym86/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe"
KB = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s); KF = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", s)
os.makedirs(OUT, exist_ok=True)
MOT = {an: {r["f"]: r for r in rows} for an, rows in json.load(open(os.path.join(ROOT, "evidence", "motion_v08b.json")))["actions"].items()}
GUARD = [("Katana_GuardEnter", 11), ("Katana_GuardHold", 30), ("Katana_GuardHitHeavy", 20), ("Katana_GuardExit", 13)]
NAMES = {"Katana_GuardEnter": "가드 진입", "Katana_GuardHold": "가드 유지", "Katana_GuardHitHeavy": "강한 피격", "Katana_GuardExit": "가드 해제",
         "Combo3_Attack3": "3연타"}


def fresh(s):
    p = os.path.join(TMP, s); shutil.rmtree(p, ignore_errors=True); os.makedirs(p); return p


def encode(d, name):
    subprocess.run([FF, "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(d, "c%05d.png"), "-c:v", "libx264", "-preset", "medium",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(OUT, name)], check=True)
    shutil.rmtree(d, ignore_errors=True); print("C8BVID", name, flush=True)


def label(im, t, lines=()):
    d = ImageDraw.Draw(im); w = d.textlength(t, font=KB(22)) + 20
    d.rectangle([0, 0, w, 34], fill=(18, 18, 18)); d.text((8, 4), t, fill=(255, 255, 255), font=KB(22))
    if lines:
        h = 24 * len(lines) + 10; w2 = max(d.textlength(s, font=KF(18)) for s in lines) + 20
        d.rectangle([0, im.height - h, w2, im.height], fill=(18, 18, 18))
        for i, s in enumerate(lines):
            d.text((8, im.height - h + 5 + 24 * i), s, fill=(150, 190, 255), font=KF(18))


def values(an, f):
    r = MOT[an][round(f, 2)]
    return ["유압 실린더 길이 %.1f mm   팔꿈치 쪽 캐리지 %+.1f mm   손목 쪽 캐리지 %+.1f mm   늘이기 %.3f" % (r["cyl_0"], r["slideA_0"], r["slideC_0"], r["stretch"]),
            "손목 굽힘 %+.1f°  편위 %+.1f°  비틀림 %+.1f°  팔꿈치 %.1f°" % (r["wrist_flex"], r["wrist_dev"], r["twist"], r["elbow_angle"])]


def frame(ver, an, view, f):
    base = os.path.join(R, ver) if ver != "v08b" else R
    return os.path.join(base, an.replace("Combo3_", ""), view, "s%05d.png" % int(round(f * 100)))


# ---- guard sequence (v08b, first person / forearm close-up)
for view, nm, vals in (("fp", "guard_v08b_FP_1x", False), ("fore", "guard_v08b_forearm_1x", True)):
    d = fresh(nm); i = 0
    for an, f1 in GUARD:
        for f in range(f1 + 1):
            im = Image.open(frame("v08b", an, view, f)).convert("RGB")
            label(im, "CyberArm v08b · %s %s f%d · 정상 속도" % (NAMES[an], an, f), values(an, float(f)) if vals else ())
            im.save(os.path.join(d, "c%05d.png" % i)); i += 1
    encode(d, nm + ".mp4")
# ---- guard sequence v06 | v08 | v08b
d = fresh("pair"); i = 0
for an, f1 in GUARD:
    for f in range(f1 + 1):
        cv = Image.new("RGB", (2560, 1440), (18, 18, 18)); dr = ImageDraw.Draw(cv)
        for j, ver in enumerate(("v06", "v08", "v08b")):
            src = Image.open(frame(ver, an, "fp", f)).convert("RGB"); x = 20 + j * 850
            cv.paste(src.resize((830, 467), Image.LANCZOS), (x, 110))
            cr = src.crop((src.width // 2, src.height // 2 - 120, src.width, src.height)).resize((830, int(830 * 480 / 640)), Image.LANCZOS)
            cv.paste(cr, (x, 640)); dr.text((x, 64), "%s  %s f%d" % (ver, NAMES[an], f), fill=(150, 190, 255) if ver == "v08b" else (255, 255, 255), font=KB(30))
            dr.text((x, 600), "%s  오른쪽 아래 확대 (x %d-%d, y %d-%d px)" % (ver, src.width // 2, src.width, src.height // 2 - 120, src.height), fill=(200, 200, 200), font=KF(22))
        dr.text((30, 12), "가드 진입 → 유지 → 강한 피격 → 해제 (moves6 v05) — v06 | v08 | v08b, 같은 게임 카메라·조명·16spp, 정상 속도", fill=(255, 255, 255), font=KB(34))
        cv.save(os.path.join(d, "c%05d.png" % i)); i += 1
encode(d, "guard_v06_v08_v08b_FP_1x.mp4")
# ---- 3-hit
d = fresh("a3")
for f in range(46):
    im = Image.open(frame("v08b", "Combo3_Attack3", "fp", f)).convert("RGB"); label(im, "CyberArm v08b · 3연타 Combo3_Attack3 f%d · 정상 속도" % f)
    im.save(os.path.join(d, "c%05d.png" % f))
encode(d, "attack3_v08b_FP_1x.mp4")
d = fresh("a3q")
for i in range(181):
    f = i * 0.25; im = Image.open(frame("v08b", "Combo3_Attack3", "fore", f)).convert("RGB")
    label(im, "CyberArm v08b · 3연타 팔뚝 근접 f%.2f · 0.25프레임 (4배 느리게)" % f, values("Combo3_Attack3", f)); im.save(os.path.join(d, "c%05d.png" % i))
encode(d, "attack3_v08b_forearm_quarter.mp4")
shutil.rmtree(TMP, ignore_errors=True)
