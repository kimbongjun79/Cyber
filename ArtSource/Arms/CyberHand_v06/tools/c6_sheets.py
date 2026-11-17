"""Review sheets for CyberArm_v06 (system Python + Pillow).   python tools/c6_sheets.py
  sheets/CA6_sheet_1_fp_guard_v05_v06.png   game camera, guard pose (Combo3_Attack3 f0 = Recover end pose): v05 | v06 full frame, the same frame
                                            rendered at 3840x2160 and cropped to the forearm / wrist, and the game camera zoomed 3x on them
  sheets/CA6_sheet_2_combo_v05_v06.png      3-hit representative frames f0 / f16 / f30 / f39, v05 | v06, same camera / light / samples
  sheets/CA6_sheet_3_screen_map.png         screen occupancy map (wrist teal, forearm orange, flat pixels red) v05 | v06 + numbers + method
  sheets/CA6_sheet_4_detail.png             v06 close-ups of the added detail (armour layers, window gear, hoses, actuators, cuff, markings)
  sheets/CA6_sheet_5_materials.png          material values (v05 set kept + 3 detail value steps) and v06 triangle counts"""
import os, json
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "sheets"); os.makedirs(OUT, exist_ok=True)
KF = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", s)
KB = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s)
BG = (20, 21, 24); TEAL = (110, 230, 215); WHITE = (255, 255, 255); SUB = (200, 200, 200)
SM = os.path.join(ROOT, "render", "screenmap"); ST = os.path.join(ROOT, "render", "stills"); DT = os.path.join(ROOT, "render", "detail")
B = json.load(open(os.path.join(ROOT, "evidence", "build_log_v06.json")))
B5 = json.load(open(os.path.normpath(os.path.join(ROOT, "..", "CyberHand_v05", "evidence", "build_log_v05.json"))))
AN = {(v, f): json.load(open(os.path.join(SM, "%s_A3f%d_analysis.json" % (v, f)))) for v in ("v05", "v06") for f in (0, 16, 30, 39)}


def fit(path, w, h, bg=(40, 40, 42)):
    im = Image.open(path).convert("RGB"); im.thumbnail((w, h), Image.LANCZOS)
    c = Image.new("RGB", (w, h), bg); c.paste(im, ((w - im.width) // 2, (h - im.height) // 2)); return c


def crop_fit(path, box, w, h):
    im = Image.open(path).convert("RGB").crop(box); im = im.resize((w, int(round(w * im.height / im.width))), Image.LANCZOS)
    if im.height > h:
        im = im.resize((int(round(h * im.width / im.height)), h), Image.LANCZOS)
    c = Image.new("RGB", (w, h), (40, 40, 42)); c.paste(im, ((w - im.width) // 2, (h - im.height) // 2)); return c


def cap(d, x, y, t, f=22, col=WHITE):
    tw = d.textlength(t, font=KB(f)) + 14
    d.rectangle([x, y, x + tw, y + f + 10], fill=(0, 0, 0)); d.text((x + 7, y + 3), t, fill=col, font=KB(f))


def zone_box(v, f, scale=1, pad=24):
    x0, y0, x1, y1 = AN[(v, f)]["zone_bbox_px"]
    return (max(0, (x0 - pad)) * scale, max(0, (y0 - pad)) * scale, min(1280, x1 + pad) * scale, min(720, y1 + pad) * scale)


def ub(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


# ---- 1. guard pose v05 | v06
cv = Image.new("RGB", (2560, 2040), BG); d = ImageDraw.Draw(cv)
d.text((30, 14), "CyberArm v05 | v06 — 1인칭 기본 자세 (Combo3_Attack3 f0 = Recover 끝 자세, 게임 카메라 CAM_FP_Anim, 같은 조명·월드, Cycles 32spp)", fill=WHITE, font=KB(30))
for j, v in enumerate(("v05", "v06")):
    x = 30 + j * 1265
    cv.paste(fit(os.path.join(SM, "%s_A3f0_beauty.png" % v), 1235, 695), (x, 64)); cap(d, x, 64, "%s · 1280x720 원본 프레임" % v, 20, TEAL if j else WHITE)
box = ub(zone_box("v05", 0, 3), zone_box("v06", 0, 3))
d.text((30, 776), "같은 프레임을 3840x2160으로 렌더해 손목·팔뚝 영역만 자름 (화면 오른쪽 아래, 1280 기준 x %d-%d, y %d-%d px)" % tuple(int(b / 3) for b in (box[0], box[2], box[1], box[3])),
       fill=SUB, font=KF(22))
for j, v in enumerate(("v05", "v06")):
    x = 30 + j * 1265
    cv.paste(crop_fit(os.path.join(ST, v, "Attack3_0_FP.png"), box, 1235, 560), (x, 812)); cap(d, x, 812, "%s · 손목·팔뚝 확대 (같은 카메라)" % v, 20, TEAL if j else WHITE)
d.text((30, 1386), "게임 카메라 위치 그대로 3배 줌 (렌즈 62.4 mm, 손목 y215와 셸 B y150 사이를 겨눔)", fill=SUB, font=KF(22))
for j, v in enumerate(("v05", "v06")):
    x = 30 + j * 1265
    cv.paste(fit(os.path.join(ST, v, "Attack3_0_FPARM3.png"), 1235, 600), (x, 1422)); cap(d, x, 1422, "%s · FPARM3 f0" % v, 20, TEAL if j else WHITE)
cv.save(os.path.join(OUT, "CA6_sheet_1_fp_guard_v05_v06.png")); print("SHEET 1")

# ---- 2. combo frames
cv = Image.new("RGB", (2560, 1640), BG); d = ImageDraw.Draw(cv)
d.text((30, 14), "3연타 대표 프레임 v05 | v06 (게임 카메라, 같은 조명, 32spp) — 위: 원본 프레임, 아래: 손목·팔뚝 영역 자름(1280 기준 확대)", fill=WHITE, font=KB(30))
for i, f in enumerate((0, 16, 30, 39)):
    y = 70 + (i // 2) * 790; x0 = 30 + (i % 2) * 1265
    bx = ub(zone_box("v05", f), zone_box("v06", f))
    for j, v in enumerate(("v05", "v06")):
        x = x0 + j * 625
        cv.paste(fit(os.path.join(SM, "%s_A3f%d_beauty.png" % (v, f)), 615, 346), (x, y)); cap(d, x, y, "%s · f%d" % (v, f), 18, TEAL if j else WHITE)
        cv.paste(crop_fit(os.path.join(SM, "%s_A3f%d_beauty.png" % (v, f)), bx, 615, 380), (x, y + 356))
        a = AN[(v, f)]["wrist+forearm"]
        d.text((x, y + 742), "화면 %.2f%% · 평평 %.1f%% · 국소 대비 %.1f" % (a["screen_pct"], a["flat_pct"], a["local_contrast"]), fill=TEAL if j else SUB, font=KF(19))
cv.save(os.path.join(OUT, "CA6_sheet_2_combo_v05_v06.png")); print("SHEET 2")

# ---- 3. screen map
cv = Image.new("RGB", (2560, 1700), BG); d = ImageDraw.Draw(cv)
d.text((30, 14), "화면 점유 지도와 평평한 면 비율 v05 → v06 (게임 카메라 1280x720, 청록 = 손목(Mech_SleeveC 파츠), 주황 = 팔뚝(SleeveA/B 파츠), 빨강 = 평평한 픽셀)",
       fill=WHITE, font=KB(28))
for j, v in enumerate(("v05", "v06")):
    x = 30 + j * 1265
    cv.paste(fit(os.path.join(SM, "%s_A3f0_map.png" % v), 1235, 695), (x, 60)); cap(d, x, 60, "%s · f0 지도 (전체 화면)" % v, 20, TEAL if j else WHITE)
    cv.paste(crop_fit(os.path.join(SM, "%s_A3f0_zoom_map.png" % v), (0, 0) + Image.open(os.path.join(SM, "%s_A3f0_zoom_map.png" % v)).size, 610, 300), (x, 770))
    cv.paste(crop_fit(os.path.join(SM, "%s_A3f0_zoom_beauty.png" % v), (0, 0) + Image.open(os.path.join(SM, "%s_A3f0_zoom_beauty.png" % v)).size, 610, 300), (x + 625, 770))
    cap(d, x, 770, "%s · f0 영역 확대 (지도 | 렌더)" % v, 18, TEAL if j else WHITE)
y = 1090
cols = ["프레임", "영역", "화면 점유 v05", "v06", "평평 v05", "v06", "국소 대비 v05", "v06", "평균 밝기 v05", "v06"]
xs = [30, 150, 330, 520, 660, 820, 960, 1150, 1290, 1480]
for c, xx in zip(cols, xs):
    d.text((xx, y), c, fill=TEAL, font=KB(21))
y += 34
for f in (0, 16, 30, 39):
    for zn, zl in (("wrist+forearm", "손목+팔뚝"), ("forearm", "팔뚝"), ("wrist", "손목")):
        a5 = AN[("v05", f)][zn]; a6 = AN[("v06", f)][zn]
        row = ["f%d%s" % (f, " (기본)" if f == 0 else ""), zl, "%.2f%%" % a5["screen_pct"], "%.2f%%" % a6["screen_pct"], "%.1f%%" % a5["flat_pct"], "%.1f%%" % a6["flat_pct"],
               "%.1f" % a5["local_contrast"], "%.1f" % a6["local_contrast"], "%.0f" % a5["lum_mean"], "%.0f" % a6["lum_mean"]]
        for k, (c, xx) in enumerate(zip(row, xs)):
            d.text((xx, y), c, fill=WHITE if k not in (3, 5, 7, 9) else TEAL, font=KF(20))
        y += 27
    y += 6
mx = 1660
for k, t in enumerate([
        "측정 방법 (tools/c6_screenmap.py + c6_screen_analyze.py)",
        "· 게임 카메라 1280x720로 파츠 ID(ca_part)·카메라 거리·셰이딩 법선을",
        "  1샘플·필터 0.01 px로 렌더(가장자리 섞임 없음)",
        "· 영역 = 화면 픽셀 중 그 파츠의 본이 Mech_SleeveC(손목) 또는",
        "  Mech_SleeveA/B(팔뚝)인 픽셀. 화면 점유 = 영역 픽셀 / 921,600",
        "· 평평한 픽셀 = 반경 3 px(7x7) 창 안이 모두 같은 파츠이고,",
        "  깊이 2차 차분 |d(p+s)+d(p-s)-2d(p)| < 1.5 mm(기울어진 평면은 0),",
        "  법선 차 < 12°인 픽셀 = 3 px 안에 모서리·홈·단차·경계가 없음",
        "· 평평한 면 비율 = 평평한 픽셀 / 영역 픽셀",
        "· 국소 대비 = 같은 7x7 창의 휘도 표준편차(8비트 렌더) 영역 평균",
        "· 화면 축척(f0): 셸 B 1.59, 커프 1.48, 손목 링 1.41 px/mm",
        "  → 디테일 최소 폭 2.2 mm(≥ 3 px) 기준"]):
    d.text((mx, 1090 + k * 30), t, fill=WHITE if k == 0 else SUB, font=KB(21) if k == 0 else KF(19))
cv.save(os.path.join(OUT, "CA6_sheet_3_screen_map.png")); print("SHEET 3")

# ---- 4. detail close-ups
items = [("Attack3_0_FPARM3.png", "게임 카메라 3배 줌 f0", ST + "/v06"), ("Attack3_0_SEGB160_150.png", "셸 B: 2-3겹 판, 창+기어, 경고 라벨, 각인, 호스 채널", DT),
         ("Attack3_0_SEGC130_200.png", "C 구간: 유압 실린더 2, 케이블 다발, 톱니·눈금 커프", DT), ("Attack3_0_SEGA180_100_150.png", "셸 A: 판·통풍 슬롯·볼트 군집·각인", DT),
         ("Attack3_0_SEGA150_80_150.png", "셸 A 창: 코어 위 기어", DT), ("Attack3_0_WRIST20.png", "손목 커프 (톱니 링 + 눈금 회전 링 + 청록 인덱스)", DT),
         ("Attack3_0_WRIST110.png", "손목 커프 반대쪽, 끝 블록 볼트", DT), ("Attack3_39_FOREARM.png", "f39 최대 늘이기: 셸·디테일 사이 틈", DT),
         ("Attack3_17_ELBOW.png", "f17 팔꿈치", DT)]
cv = Image.new("RGB", (2560, 1500), BG); d = ImageDraw.Draw(cv)
d.text((30, 14), "CyberArm v06 — 손목·팔뚝 디테일 근접 (Cycles 24spp, 같은 스튜디오 월드)", fill=WHITE, font=KB(30))
for k, (fn, t, root) in enumerate(items):
    x = 30 + (k % 3) * 840; y = 64 + (k // 3) * 475
    cv.paste(fit(os.path.join(root, fn), 830, 467), (x, y)); cap(d, x, y, t, 18, TEAL)
cv.save(os.path.join(OUT, "CA6_sheet_4_detail.png")); print("SHEET 4")

# ---- 5. materials + triangles
cv = Image.new("RGB", (2560, 1100), BG); d = ImageDraw.Draw(cv)
d.text((30, 14), "재질 값 (v05 채택 C 유지 + 디테일 명도 3단 추가) · 삼각형 수", fill=WHITE, font=KB(30))
MD = B["materials_def"]; y = 80
for c, xx in zip(("재질", "역할", "기본색(선형)", "거칠기", "금속", "견본(sRGB)"), (30, 330, 900, 1180, 1300, 1420)):
    d.text((xx, y), c, fill=TEAL, font=KB(22))
y += 40
for nm, m in MD.items():
    b = m["base"]; srgb = tuple(int(255 * ((c * 12.92) if c <= 0.0031308 else (1.055 * c ** (1 / 2.4) - 0.055))) for c in b)
    for c, xx in zip((nm, m["role"], "%.3f / %.3f / %.3f" % tuple(b), "%.2f" % m["roughness"], "%.0f" % m["metallic"]), (30, 330, 900, 1180, 1300)):
        d.text((xx, y), c, fill=WHITE, font=KF(21))
    d.rectangle([1420, y, 1560, y + 28], fill=srgb, outline=(90, 90, 90)); y += 40
y += 20
d.text((30, y), "삼각형: v05 %s → v06 %s (예산 120,000)" % (format(B5["total_tris"], ","), format(B["total_tris"], ",")), fill=WHITE, font=KB(24)); y += 44
for o, v in B["objects"].items():
    o5 = B5["objects"].get(o.replace("CA6_", "CA5_"), {}).get("tris", 0)
    d.text((30, y), "%s  %s → %s" % (o, format(o5, ","), format(v["tris"], ",")), fill=SUB, font=KF(21)); y += 32
y2 = 80 + 40 * (len(MD) + 1) + 20
for n in ("PL_ShellA", "PL_ShellB", "PL_WristCuff", "DT_GearA", "DT_GearB", "DT_ActuatorsC"):
    d.text((1700, y2), "%s  %s tris" % (n, format(B["parts"][n]["low_tris"], ",")), fill=SUB, font=KF(21)); y2 += 32
cv.save(os.path.join(OUT, "CA6_sheet_5_materials.png")); print("SHEET 5")
