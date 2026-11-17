"""Diagnosis sheet of v08b on the two evaluation screens (system Python + Pillow):  python tools/c9_diag_sheet.py
Screens: A = Combo3_Attack3 f0 (before the slash), B = Katana_GuardHold f0 (guard); game camera CAM_FP_Anim 1280x720 (with effect layers), 3x zoom from
the game camera onto forearm y 125, and the wrist joint close-up (FPWRIST200: game-camera direction, 0.2 m from forearm y 238).  The marked areas
were placed by looking at the renders (render/stills/v08b)."""
import os
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ST = os.path.join(ROOT, "render", "stills", "v08b")
KB = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s); KF = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", s)
RED = (255, 80, 60); YEL = (255, 210, 60)
ITEMS = [("Attack3_0_FP.png", "A. 베기 전 (Combo3_Attack3 f0) 1인칭", [((780, 470, 1280, 720), YEL, "① 팔뚝: 화면 오른쪽 아래 가장자리, 곧은 기둥으로 읽힘")]),
         ("Attack3_0_FPFORE3.png", "A. 3배 줌", [((300, 185, 1010, 590), RED, "① 같은 굵기의 곧은 원통 + 판 한 장: 외곽선이 평행 직선"),
                                                 ((185, 165, 315, 395), RED, "② 팔각 커프: 단순 다각 기둥"), ((110, 150, 215, 370), YEL, "③ 손목 관절이 커프 뒤에 가려 얇음")]),
         ("Katana_GuardHold_0_FP.png", "B. 가드 (GuardHold f0) 1인칭", [((1130, 165, 1280, 340), YEL, "① 손목 연결부: 손과 팔뚝 사이가 가늘게 끊김")]),
         ("Katana_GuardHold_0_FPFORE3.png", "B. 3배 줌", [((180, 0, 1010, 700), RED, "① 팔뚝 외곽선이 직선 두 줄 (기둥)"), ((150, 0, 470, 90), RED, "② 팔각 커프 모서리")]),
         ("Katana_GuardHold_0_FPWRIST200.png", "B. 손목 연결부 근접", [((470, 160, 690, 350), RED, "① 공 하나 + 가는 축: 손을 받치는 구조가 안 보임"),
                                                                    ((460, 215, 810, 495), RED, "② 얇은 짐벌 원판"), ((545, 320, 1000, 720), YEL, "③ 커프가 단순 팔각 링, 관절과 따로 놂")])]
W, H = 1260, 709; TXT = 120
cv = Image.new("RGB", (30 + 2 * (W + 20), 80 + 3 * (H + 60 + TXT)), (20, 21, 24)); d = ImageDraw.Draw(cv)
d.text((30, 18), "v08b 진단 — 평가 화면 A(베기 전) / B(가드), 게임 카메라 CAM_FP_Anim 1280x720, Cycles 32spp", fill=(255, 255, 255), font=KB(32))
for k, (fn, title, marks) in enumerate(ITEMS):
    x = 30 + (k % 2) * (W + 20); y = 80 + (k // 2) * (H + 60 + TXT)
    im = Image.open(os.path.join(ST, fn)).convert("RGB"); dr = ImageDraw.Draw(im)
    for (box, col, txt) in marks:
        dr.rectangle(box, outline=col, width=5)
        tag = txt.split(" ")[0]; dr.ellipse([box[0] + 6, box[1] + 6, box[0] + 50, box[1] + 50], fill=(0, 0, 0), outline=col, width=3)
        dr.text((box[0] + 15, box[1] + 9), tag, fill=col, font=KB(26))
    cv.paste(im.resize((W, H), Image.LANCZOS), (x, y + 40)); d.text((x, y + 4), title, fill=(220, 220, 220), font=KB(26))
    for i, (box, col, txt) in enumerate(marks):
        d.text((x + 6, y + 46 + H + i * 36), txt, fill=col, font=KB(24))
x = 30 + W + 20; y = 80 + 2 * (H + 60 + TXT) + 40
for i, s in enumerate(["정리", "1. 팔뚝: 판 한 장 + 곧은 원통 + 같은 굵기의 트러스. 두 화면 모두 외곽선이 평행 직선 두 줄로 남는다.",
                       "2. 손목 쪽 끝이 팔각 커프 하나로 끝나 '단순 다각 기둥'으로 읽힌다.",
                       "3. 손목 연결부: 커프와 손 사이에 공 하나·가는 축·얇은 짐벌 원판만 있다.", "   손을 받치는 링크·지지대·액추에이터가 보이지 않아 약해 보인다.",
                       "4. 가드 1인칭에서 손목은 손 바로 아래, 화면 오른쪽 위에 보인다 → 가장 먼저 눈에 띄는 약점."]):
    d.text((x, y + i * 40), s, fill=(255, 255, 255) if i == 0 else (210, 210, 210), font=KB(28) if i == 0 else KF(24))
cv.save(os.path.join(ROOT, "sheets", "C9_sheet_0_v08b_diagnosis.png")); print("DIAG done")
