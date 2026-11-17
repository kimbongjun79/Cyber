"""v09 final sheets (system Python + Pillow):  python tools/c9_final_sheets.py
Renders: tools/c9_look.py on CyberArm_v09.blend (render/stills/v09) and the v08b stills of the idea stage (render/stills/v08b, same cameras,
lights and 1280x720 Cycles 32 spp).
  sheets/C9_final_1_concept_idle.png / _2_concept_guard.png / _3_concept_6view.png   concept | v09 (tools/c9_wip_sheet.py layout)
  sheets/C9_final_4_v08b_v09_FP.png    v08b | v09, default pose before the slash (Combo3_Attack3 f0) and guard (GuardHold f0), first person
  sheets/C9_final_5_closeups.png       structure / glow close-ups: wrist module, piston + link, motor pod vent, light lines, elbow end"""
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ST = os.path.join(ROOT, "render", "stills"); OUT = os.path.join(ROOT, "sheets")
KF = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", s); KB = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s)
BG = (20, 21, 24); BLUE = (150, 190, 255); WHITE = (255, 255, 255)
subprocess.run([sys.executable, os.path.join(ROOT, "tools", "c9_wip_sheet.py"), os.path.join(ST, "v09"), os.path.join(OUT, "C9_final"),
                "v09 최종 - 확정 컨셉 vs v09 (같은 구도)"], check=True)
for a, b in (("idle", "1_concept_idle"), ("guard", "2_concept_guard"), ("6view", "3_concept_6view")):
    os.replace(os.path.join(OUT, "C9_final_%s.png" % a), os.path.join(OUT, "C9_final_%s.png" % b))


def fit(path, w, h):
    im = Image.open(path).convert("RGB"); im.thumbnail((w, h), Image.LANCZOS)
    c = Image.new("RGB", (w, h), (40, 40, 42)); c.paste(im, ((w - im.width) // 2, (h - im.height) // 2)); return c


def cap(d, x, y, t, f=20, col=WHITE):
    tw = d.textlength(t, font=KB(f)) + 14
    d.rectangle([x, y, x + tw, y + f + 10], fill=(0, 0, 0)); d.text((x + 7, y + 3), t, fill=col, font=KB(f))


W, H = 960, 540
cv = Image.new("RGB", (30 + 2 * (W + 12), 70 + 2 * (H + 12)), BG); d = ImageDraw.Draw(cv)
d.text((24, 14), "v08b | v09 - 같은 게임 카메라·조명 (CAM_FP_Anim, 1280x720, Cycles 32spp)", fill=WHITE, font=KB(30))
for i, (lab, fn) in enumerate((("기본 자세 (베기 전) Combo3_Attack3 f0", "Attack3_0_FP.png"), ("가드 GuardHold f0", "Katana_GuardHold_0_FP.png"))):
    for j, v in enumerate(("v08b", "v09")):
        x = 24 + j * (W + 12); y = 70 + i * (H + 12); cv.paste(fit(os.path.join(ST, v, fn), W, H), (x, y))
        cap(d, x, y, "%s · %s" % (v, lab), 20, BLUE if v == "v09" else WHITE)
cv.save(os.path.join(OUT, "C9_final_4_v08b_v09_FP.png")); print("SHEET C9_final_4_v08b_v09_FP.png")

CL = [("손목 3단 링 (가드, 게임 카메라 방향 0.2 m)", "Katana_GuardHold_0_FPWRIST200.png"),
      ("기본 자세 3배 줌 (피스톤·링크·모터 팟)", "Attack3_0_FPFORE3.png"),
      ("윗면 피스톤 홈 + 링크 (기본 자세, 손목 구간 az 185)", "Attack3_0_SEGC185_170_230.png"),
      ("모터 팟 통풍구 + 판 사선 경계 발광 (az 140)", "Attack3_0_SEGC140_150_200.png"),
      ("넓은 옆면 지그재그 판 경계 발광 (az 95)", "Attack3_0_SEGC95_140_220.png"),
      ("팔꿈치 블록 + 회전 밴드 (az 230)", "Attack3_0_SEGA230_60_200.png")]
W, H = 800, 450
cv = Image.new("RGB", (30 + 3 * (W + 12), 70 + 2 * (H + 12)), BG); d = ImageDraw.Draw(cv)
d.text((24, 14), "v09 구조·발광 근접 (Cycles 32spp)", fill=WHITE, font=KB(30))
for k, (lab, fn) in enumerate(CL):
    x = 24 + (k % 3) * (W + 12); y = 70 + (k // 3) * (H + 12); p = os.path.join(ST, "v09", fn)
    if os.path.exists(p):
        cv.paste(fit(p, W, H), (x, y))
    cap(d, x, y, lab, 18, BLUE)
cv.save(os.path.join(OUT, "C9_final_5_closeups.png")); print("SHEET C9_final_5_closeups.png")
