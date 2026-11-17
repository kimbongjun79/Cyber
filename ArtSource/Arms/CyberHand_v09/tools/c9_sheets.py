"""v09 idea sheets (system Python + Pillow):  python tools/c9_sheets.py
Renders: tools/c9_look.py on each file, game camera CAM_FP_Anim with the action's effect layers, 1280x720, Cycles 32 spp (render/stills/<v08b|i1|i2|i3>).
  sheets/C9_sheet_<N>_idea<N>.png    VARCO concepts of the idea (screens A / B) + the five evaluation views, v08b | idea N
  sheets/C9_sheet_4_compare.png      the five views, v08b | idea 1 | idea 2 | idea 3"""
import os
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ST = os.path.join(ROOT, "render", "stills"); CON = os.path.join(ROOT, "concepts"); OUT = os.path.join(ROOT, "sheets")
KF = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", s); KB = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s)
BG = (20, 21, 24); BLUE = (150, 190, 255); WHITE = (255, 255, 255); SUB = (205, 205, 205)
VIEWS = [("A 베기 전 1인칭 (Combo3_Attack3 f0)", "Attack3_0_FP.png"), ("A 3배 줌 (게임 카메라 → 팔뚝 y125)", "Attack3_0_FPFORE3.png"),
         ("B 가드 1인칭 (GuardHold f0)", "Katana_GuardHold_0_FP.png"), ("B 3배 줌", "Katana_GuardHold_0_FPFORE3.png"),
         ("B 손목 연결부 근접 (게임 카메라 방향, 0.2 m)", "Katana_GuardHold_0_FPWRIST200.png")]
NAMES = {"v08b": "v08b (현재)", "i1": "안 1 중장갑 피스톤", "i2": "안 2 노출 골격·텐던", "i3": "안 3 모듈 구동부"}


def fit(path, w, h):
    im = Image.open(path).convert("RGB"); im.thumbnail((w, h), Image.LANCZOS)
    c = Image.new("RGB", (w, h), (40, 40, 42)); c.paste(im, ((w - im.width) // 2, (h - im.height) // 2)); return c


def cap(d, x, y, t, f=20, col=WHITE):
    tw = d.textlength(t, font=KB(f)) + 14
    d.rectangle([x, y, x + tw, y + f + 10], fill=(0, 0, 0)); d.text((x + 7, y + 3), t, fill=col, font=KB(f))


def grid(fn, title, cols, W, H, top=None):
    th = 0 if top is None else top[1]
    cv = Image.new("RGB", (40 + 230 + len(cols) * (W + 12), 70 + th + len(VIEWS) * (H + 12)), BG); d = ImageDraw.Draw(cv)
    d.text((30, 14), title, fill=WHITE, font=KB(30))
    if top:
        top[0](cv, d, 70)
    for i, (rc, f) in enumerate(VIEWS):
        y = 70 + th + i * (H + 12); d.multiline_text((30, y + 10), rc.replace(" (", "\n("), fill=SUB, font=KF(20))
        for j, v in enumerate(cols):
            x = 270 + j * (W + 12); p = os.path.join(ST, v, f)
            if os.path.exists(p):
                cv.paste(fit(p, W, H), (x, y))
            cap(d, x, y, NAMES[v], 18, BLUE if v != "v08b" else WHITE)
    cv.save(os.path.join(OUT, fn)); print("SHEET", fn)


for n in (1, 2, 3):
    def top(cv, d, y0, n=n):
        for k, s in enumerate(("A", "B")):
            p = os.path.join(CON, "VC9_I%d_%s.png" % (n, s)); x = 270 + k * 812
            if os.path.exists(p):
                cv.paste(fit(p, 800, 450), (x, y0)); cap(d, x, y0, "VARCO 컨셉 안 %d · 화면 %s (참고, 구도 이미지 = v08b)" % (n, s), 17, BLUE)
    grid("C9_sheet_%d_idea%d.png" % (n, n), "%s — VARCO 컨셉 + 평가 화면 5칸, v08b | 안 %d (Cycles 32spp, 1280x720)" % (NAMES["i%d" % n], n),
         ["v08b", "i%d" % n], 800, 450, top=(top, 470))
grid("C9_sheet_4_compare.png", "3안 한눈 비교 — 같은 게임 카메라·조명, v08b | 안 1 | 안 2 | 안 3", ["v08b", "i1", "i2", "i3"], 600, 338)
