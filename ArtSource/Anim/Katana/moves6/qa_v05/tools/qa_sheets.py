"""추출 프레임으로 접촉 시트 생성. 시트당 6x5=30장, 타일 320x180, 아래에 영상 프레임 번호·동작 프레임 표시.
사용: python qa_sheets.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

QA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FR = os.path.join(QA, "frames")
OUT = os.path.join(QA, "sheets")
os.makedirs(OUT, exist_ok=True)
FONT = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 16)
TW, TH, LH, COLS, ROWS = 320, 180, 20, 6, 5


def act_frame(video, i):
    if video.endswith("_quarter"):
        return "f%.2f" % (i * 0.25)
    if video.startswith("sequence"):
        return ""
    return "f%d" % i


for video in sorted(os.listdir(FR)):
    files = sorted(os.listdir(os.path.join(FR, video)))
    per = COLS * ROWS
    for s in range(0, len(files), per):
        chunk = files[s:s + per]
        rows = (len(chunk) + COLS - 1) // COLS
        sheet = Image.new("RGB", (COLS * TW, rows * (TH + LH)), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        for k, fn in enumerate(chunk):
            i = int(fn[:4])
            im = Image.open(os.path.join(FR, video, fn)).convert("RGB").resize((TW, TH), Image.LANCZOS)
            x, y = (k % COLS) * TW, (k // COLS) * (TH + LH)
            sheet.paste(im, (x, y))
            d.text((x + 4, y + TH + 1), "#%d %s" % (i, act_frame(video, i)), fill=(255, 230, 0), font=FONT)
            d.rectangle([x, y, x + TW - 1, y + TH - 1], outline=(80, 80, 80))
        name = "%s_%03d-%03d.png" % (video, int(chunk[0][:4]), int(chunk[-1][:4]))
        sheet.save(os.path.join(OUT, name))
        print(name)
