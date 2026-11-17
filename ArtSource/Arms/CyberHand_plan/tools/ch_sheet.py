# ch_sheet.py — regionmap PNG 7장을 한 장으로 묶는다 (Python 3 + Pillow, 이 폴더에서 `python tools/ch_sheet.py`)
import os
from PIL import Image, ImageDraw, ImageFont

E = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "evidence")
FR = [0, 5, 16, 17, 19, 30, 39]
LAB = {0: "f0 대기", 5: "f5 1타 준비(팔꿈치 92°)", 16: "f16 2타(손등 최대)", 17: "f17 2타(팔꿈치 최대)",
       19: "f19 2타 멈춤", 30: "f30 3타(STRETCH 1.29)", 39: "f39 3타 복귀(STRETCH 1.34)"}
COL = {"손가락": (1.0, 0.85, 0.2), "엄지": (1.0, 0.55, 0.1), "손등": (0.95, 0.2, 0.2), "손바닥": (0.6, 0.15, 0.4),
       "손목(손 좌표 y -40~+16 mm)": (0.2, 0.9, 0.9), "아래팔 손목쪽 손등면": (0.2, 0.45, 1.0), "아래팔 손목쪽 손바닥면": (0.15, 0.25, 0.55),
       "아래팔 팔꿈치쪽 손등면": (0.4, 0.8, 0.3), "아래팔 팔꿈치쪽 손바닥면": (0.2, 0.4, 0.15), "팔꿈치(웨이트 혼합대)": (0.85, 0.85, 0.85),
       "위팔": (0.5, 0.5, 0.5), "카타나": (0.25, 0.25, 0.3)}
W_, H_ = 640, 360
try:
    font = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 18)
except OSError:
    font = ImageFont.load_default()
sheet = Image.new("RGB", (W_ * 4, H_ * 2 + 40), (30, 30, 30))
d = ImageDraw.Draw(sheet)
for k, f in enumerate(FR):
    im = Image.open(os.path.join(E, f"regionmap_Attack3_f{f:02d}.png")).convert("RGB")
    x, y = (k % 4) * W_, (k // 4) * H_
    sheet.paste(im, (x, y))
    d.text((x + 8, y + 6), LAB[f], fill=(255, 255, 255), font=font)
x0, y0 = 3 * W_ + 10, H_ + 10
for i, (k, c) in enumerate(COL.items()):
    yy = y0 + i * 27
    d.rectangle([x0, yy, x0 + 20, yy + 20], fill=tuple(int(v * 255) for v in c))
    d.text((x0 + 28, yy), k, fill=(230, 230, 230), font=font)
d.text((10, 2 * H_ + 10), "CAM_FP_Anim(세로 FOV 60°, 16:9) 레이캐스트 640x360 · 부위 = 현재 RArm_Mesh 웨이트 기준 · Combo3_anim_v03 Attack3(연출 층 포함) · 가림 반영",
       fill=(220, 220, 220), font=font)
out = os.path.join(E, "CH_regionmap_sheet_Attack3.png")
sheet.save(out)
print("SHEET", out, sheet.size)
