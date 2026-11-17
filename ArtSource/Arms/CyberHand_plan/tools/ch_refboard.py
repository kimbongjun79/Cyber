# ch_refboard.py — 기존 VARCO 입력 PNG 3장(읽기 전용)을 디자인 안 참고 보드로 묶는다. 새 생성 없음.
# 이 폴더에서 `python tools/ch_refboard.py` (Python 3 + Pillow)
import os
from PIL import Image, ImageDraw, ImageFont

SRC = "C:/dev/varco_hands_compare/source_png"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ref", "CH_ref_board_existing_VARCO_png.png")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
ITEMS = [
    ("C.png", "안 A 참고: 노출 골격·케이블(C_titanium_tendon 입력)", "가져올 것: 마디 핀·힘줄 케이블·손목 밴드 / 버릴 것: 손바닥 쪽 케이블(파지 접촉면)"),
    ("A.png", "안 B·C 참고: graphite 손 + navy 외장 + teal 발광선(A_graphite_navy 입력)", "가져올 것: 색 구성·발광 심 위치 / 버릴 것: 짧고 굵은 커프 비례"),
    ("D.png", "비교용: 현재 손의 원 계열(D_heavy_armor 입력)", "버릴 것: 두꺼운 손등 판금(손 두께 1.3–1.8배, HAND_SLIM_REPORT)"),
]
try:
    f1 = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 22)
    f2 = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 17)
except OSError:
    f1 = f2 = ImageFont.load_default()
TW = 900
tiles = []
for fn, t1, t2 in ITEMS:
    im = Image.open(os.path.join(SRC, fn)).convert("RGB")
    h = int(im.height * TW / im.width)
    tiles.append((im.resize((TW, h), Image.LANCZOS), t1, t2))
H = max(t[0].height for t in tiles) + 110
board = Image.new("RGB", (TW * len(tiles), H + 40), (24, 24, 26))
d = ImageDraw.Draw(board)
for k, (im, t1, t2) in enumerate(tiles):
    x = k * TW
    board.paste(im, (x, 100))
    d.text((x + 12, 14), t1, fill=(255, 255, 255), font=f1)
    d.text((x + 12, 54), t2, fill=(200, 220, 220), font=f2)
d.text((12, H + 8), "출처: C:/dev/varco_hands_compare/source_png (2026-11-02 VARCO 세션 입력 이미지, 읽기만 함). 이번 작업에서 새로 생성한 이미지 없음.", fill=(190, 190, 190), font=f2)
board.save(OUT)
print("REFBOARD", OUT, board.size)
