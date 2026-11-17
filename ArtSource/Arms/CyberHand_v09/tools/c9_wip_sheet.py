"""v09 concept-vs-model comparison sheets (WIP and final): the three confirmed GPT concepts next to the v09 renders of the same framing.
  python tools/c9_wip_sheet.py <stills dir> <out prefix> <title>
stills dir: Attack3_0_FPFORE3.png (default pose before the slash, 3x zoom), Katana_GuardHold_0_FP.png (guard, first person),
REST_0_ORTHO{TOP,BOTTOM,OUTER,INNER,ELBOW,FINGER}.png (orthographic 6-view) -> <prefix>_idle.png, _guard.png, _6view.png"""
import os, sys
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SD, OUT, TITLE = sys.argv[1], sys.argv[2], sys.argv[3]
CON = os.path.join(ROOT, "concepts")
try:
    F = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 30); FS = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 22)
except OSError:
    F = FS = ImageFont.load_default()


def fit(im, w, h):
    im = im.convert("RGB"); s = min(w / im.width, h / im.height); im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    c = Image.new("RGB", (w, h), (24, 24, 28)); c.paste(im, ((w - im.width) // 2, (h - im.height) // 2)); return c


def pair(left, right, labels, name, w=1100, h=620):
    S = Image.new("RGB", (2 * w + 30, h + 110), (14, 14, 18)); d = ImageDraw.Draw(S)
    d.text((10, 8), TITLE, fill=(230, 230, 235), font=F)
    for i, (im, lb) in enumerate(((left, labels[0]), (right, labels[1]))):
        x = 10 + i * (w + 10); S.paste(fit(im, w, h), (x, 90)); d.text((x + 6, 56), lb, fill=(150, 200, 255), font=FS)
    S.save(OUT + "_" + name + ".png"); print("SHEET", OUT + "_" + name + ".png")


pair(Image.open(os.path.join(CON, "GPT_I3_IDLE_v4.png")), Image.open(os.path.join(SD, "Attack3_0_FPFORE3.png")),
     ("컨셉 GPT_I3_IDLE_v4 (기본 자세)", "v09 - Combo3_Attack3 f0, 게임 카메라 위치 3배 줌"), "idle")
pair(Image.open(os.path.join(CON, "GPT_I3_GUARD_v4.png")), Image.open(os.path.join(SD, "Katana_GuardHold_0_FP.png")),
     ("컨셉 GPT_I3_GUARD_v4 (가드)", "v09 - Katana_GuardHold f0, 1인칭 1280x720"), "guard")
views = ("TOP", "BOTTOM", "OUTER", "INNER", "ELBOW", "FINGER")
cw, ch = 512, 330
G = Image.new("RGB", (3 * cw, 2 * ch), (24, 24, 28)); dg = ImageDraw.Draw(G)
for k, v in enumerate(views):
    p = os.path.join(SD, "REST_0_ORTHO%s.png" % v)
    if os.path.exists(p):
        G.paste(fit(Image.open(p), cw, ch), ((k % 3) * cw, (k // 3) * ch))
    dg.text(((k % 3) * cw + 8, (k // 3) * ch + 6), v, fill=(230, 230, 235), font=FS)
pair(Image.open(os.path.join(CON, "GPT_I3_6VIEW_v3.png")), G, ("컨셉 GPT_I3_6VIEW_v3 (6면도, 손은 비율 참고)",
     "v09 - 리그 기본 자세 정사영 6방향 (손 = v08b 기계손)"), "6view", w=1100, h=760)
