"""Review sheets for CyberArm_v08b (system Python + Pillow + numpy).   python tools/c8b_sheets.py   (coupling graphs: tools/c8b_motion_plots.py)
Renders: tools/c8b_look.py, game camera CAM_FP_Anim (with the action's effect layers) 1280x720, Cycles 32 spp; silhouettes: same cameras,
Workbench flat black on white, katana hidden (C8B_SIL=1).
  sheets/CA8B_sheet_1_guard_v06_v08_v08b.png    guard (Katana_GuardHold f0): 1x game view / 3x zoom on the forearm / forearm close-up
  sheets/CA8B_sheet_2_silhouette.png            black silhouettes v06 | v08 | v08b + outline overlay (same cameras)
  sheets/CA8B_sheet_3_concept_v08b.png          VARCO concepts (adopted A1, B2 parts) | v08b
  sheets/CA8B_sheet_4_glow_structure.png        v08b structure members and blue glow points, close-ups
  sheets/CA8B_sheet_5_secondary_views.png       Combo3 f0 / GuardHitHeavy f4 / Attack3 f20, game camera, v06 | v08 | v08b"""
import os, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ST = os.path.join(ROOT, "render", "stills"); DT = os.path.join(ROOT, "render", "detail"); CON = os.path.join(ROOT, "concepts")
OUT = os.path.join(ROOT, "sheets"); os.makedirs(OUT, exist_ok=True)
KF = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", s); KB = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s)
BG = (20, 21, 24); BLUE = (150, 190, 255); WHITE = (255, 255, 255); SUB = (200, 200, 200)
VERS = ("v06", "v08", "v08b")


def fit(path, w, h, bg=(40, 40, 42)):
    im = Image.open(path).convert("RGB"); im.thumbnail((w, h), Image.LANCZOS)
    c = Image.new("RGB", (w, h), bg); c.paste(im, ((w - im.width) // 2, (h - im.height) // 2)); return c


def cap(d, x, y, t, f=20, col=WHITE):
    tw = d.textlength(t, font=KB(f)) + 14
    d.rectangle([x, y, x + tw, y + f + 10], fill=(0, 0, 0)); d.text((x + 7, y + 3), t, fill=col, font=KB(f))


def grid_sheet(fn, title, rows, note=None, W=830, H=467):
    """rows = [(row caption, filename)] ; columns = v06 / v08 / v08b from render/stills/<ver>/"""
    cv = Image.new("RGB", (30 + 3 * (W + 12), 70 + len(rows) * (H + 46) + (40 if note else 0)), BG); d = ImageDraw.Draw(cv)
    d.text((30, 14), title, fill=WHITE, font=KB(30))
    for i, (rc, fnm) in enumerate(rows):
        y = 70 + i * (H + 46); d.text((30, y), rc, fill=SUB, font=KF(22))
        for j, v in enumerate(VERS):
            x = 30 + j * (W + 12); p = os.path.join(ST, v, fnm)
            if os.path.exists(p):
                cv.paste(fit(p, W, H), (x, y + 34))
            cap(d, x, y + 34, v, 20, BLUE if v == "v08b" else WHITE)
    if note:
        d.text((30, cv.height - 36), note, fill=SUB, font=KF(20))
    cv.save(os.path.join(OUT, fn)); print("SHEET", fn)


grid_sheet("CA8B_sheet_1_guard_v06_v08_v08b.png", "가드 자세 (moves6 v05 Katana_GuardHold f0, 게임 카메라 CAM_FP_Anim, 연출 층 포함) — v06 | v08 | v08b",
           [("1인칭 1280x720 원본", "Katana_GuardHold_0_FP.png"), ("게임 카메라 위치에서 3배 줌 (팔뚝 중앙 y125 조준)", "Katana_GuardHold_0_FPFORE3.png"),
            ("팔뚝 근접: 게임 카메라 방향 그대로 팔뚝에서 0.26 m", "Katana_GuardHold_0_FPNEAR260.png")],
           "같은 조명·월드·Cycles 32spp. v08 파일에는 moves6 연출 층이 없어 렌더할 때 메모리로 불러와 같은 카메라 흔들림을 적용함.")
grid_sheet("CA8B_sheet_5_secondary_views.png", "보조 화면 (게임 카메라 1280x720) — v06 | v08 | v08b",
           [("Combo3_Attack3 f0 (기본 자세)", "Attack3_0_FP.png"), ("Katana_GuardHitHeavy f4 (강한 피격 최대)", "Katana_GuardHitHeavy_4_FP.png"),
            ("Combo3_Attack3 f20 (3연타 중간)", "Attack3_20_FP.png"), ("Combo3_Attack3 f0, 게임 카메라 3배 줌 (손목·팔뚝)", "Attack3_0_FPARM3.png")])

# ---- 2. silhouettes
SIL = [("가드 3배 줌", "Katana_GuardHold_0_FPFORE3.png"), ("가드 팔뚝 근접", "Katana_GuardHold_0_FPNEAR260.png"), ("팔뚝 옆 (FAP1B150_20)", "Attack3_0_FAP1B150_20.png"),
       ("팔뚝 반대편 (FAP1B240_-15)", "Attack3_0_FAP1B240_-15.png")]
W, H = 610, 343
cv = Image.new("RGB", (30 + 4 * (W + 12), 70 + len(SIL) * (H + 46) + 40), BG); d = ImageDraw.Draw(cv)
d.text((30, 14), "검은 실루엣 비교 (같은 카메라, 칼·바닥 숨김, Workbench 평면 검정) — v06 | v08 | v08b | 외곽선 겹침", fill=WHITE, font=KB(28))
COL = {"v06": (255, 120, 90), "v08": (120, 200, 255), "v08b": (255, 255, 255)}
for i, (rc, fnm) in enumerate(SIL):
    y = 70 + i * (H + 46); d.text((30, y), rc, fill=SUB, font=KF(22)); ov = np.zeros((720, 1280, 3), np.uint8)
    for j, v in enumerate(VERS):
        p = os.path.join(ST, "sil_" + v, fnm)
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("L"); cv.paste(fit(p, W, H), (30 + j * (W + 12), y + 34)); cap(d, 30 + j * (W + 12), y + 34, v, 18, BLUE if v == "v08b" else WHITE)
        m = np.array(im) < 128; e = np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))) > 0
        ov[e] = COL[v]
    x = 30 + 3 * (W + 12); cv.paste(Image.fromarray(ov).resize((W, H), Image.LANCZOS), (x, y + 34)); cap(d, x, y + 34, "외곽선: 주황 v06 / 하늘 v08 / 흰색 v08b", 16)
d.text((30, cv.height - 36), "1280x720 렌더를 축소. 외곽선 = 실루엣 경계(3 px).", fill=SUB, font=KF(20))
cv.save(os.path.join(OUT, "CA8B_sheet_2_silhouette.png")); print("SHEET 2")

# ---- 3. concepts | v08b
cv = Image.new("RGB", (2560, 1500), BG); d = ImageDraw.Draw(cv)
d.text((30, 14), "VARCO 컨셉 (가드 1인칭 로봇 팔뚝, nano-banana-2, 4장) | v08b", fill=WHITE, font=KB(30))
CC = [("VC_A1.png", "A1 — 채택: 근육형 상판 + 띠 볼트, 아래 트러스 보, 열린 옆면의 유압 실린더·클레비스"), ("VC_B2.png", "B2 — 부분 채택: 계단형 판, 핀 캡 푸른 발광"),
      ("VC_A2.png", "A2 — 미채택 (팔꿈치 블록이 과대)"), ("VC_B1.png", "B1 — 미채택 (겹 비늘판이 손목을 덮음)")]
for k, (fn, t) in enumerate(CC):
    x = 30 + (k % 2) * 640; y = 64 + (k // 2) * 380
    cv.paste(fit(os.path.join(CON, fn), 630, 354), (x, y)); cap(d, x, y, t, 15, BLUE if k < 2 else WHITE)
for k, (fn, t) in enumerate((("Katana_GuardHold_0_FPFORE3.png", "v08b 가드 3배 줌"), ("Attack3_0_FPARM3.png", "v08b Combo3 f0 3배 줌"),
                             ("Attack3_0_FAP1B150_20.png", "v08b 팔뚝 옆"), ("Katana_GuardHold_0_FPNEAR260.png", "v08b 가드 팔뚝 근접"))):
    x = 1310 + (k % 2) * 625; y = 64 + (k // 2) * 380
    cv.paste(fit(os.path.join(ST, "v08b", fn), 615, 346), (x, y)); cap(d, x, y, t, 16, BLUE)
d.text((30, 860), "채택한 구조: A1의 근육형 상판(2겹 단차, 띠 2개 볼트 체결), 아래쪽 트러스 보(상자형 세로재 + 봉 + 굵기 다른 대각재), 열린 옆면의 굵은 유압 실린더(클레비스·볼 조인트),", fill=SUB, font=KF(22))
d.text((30, 892), "판 사이 호스 다발. B2의 핀 캡 발광과 손목 쪽 계단 판. 컨셉의 구도(팔이 화면 아래에서 들어옴)는 실제 가드 카메라와 달라 형태 언어만 가져옴.", fill=SUB, font=KF(22))
cv.save(os.path.join(OUT, "CA8B_sheet_3_concept_v08b.png")); print("SHEET 3")

# ---- 4. structure + glow close-ups
items = [("Attack3_0_SEGB225_120_110.png", "유압 실린더: 배럴(새틴)·중간단·크롬 로드, 푸른 사이트 라인·실 링"),
         ("Attack3_0_SEGA215_55_80.png", "팔꿈치 쪽 캐리지·클레비스 포크·핀(푸른 캡)·레일"),
         ("Attack3_0_SEGC230_190_80.png", "손목 쪽 캐리지·레일·팔각 손목 커프(푸른 홈)"), ("Attack3_0_SEGA150_100_120.png", "트러스 보: 상자 세로재·봉·대각재(굵기 감소)·거싯 볼트"),
         ("Attack3_0_SEGA300_90_150.png", "근육형 상판 2겹(단차·볏)·띠·볼트"), ("Attack3_0_SEGA160_35_100.png", "팔꿈치 D형 칼라: 평면부 브래킷·푸른 홈·호스 포트"),
         ("Attack3_39_SEGB230_150_200.png", "f39 최대 늘이기: 실린더 3단 신장, 판 겹침"), ("Katana_GuardHold_0_FPNEAR180.png", "가드 자세 팔뚝 (게임 카메라 방향, 0.18 m)"),
         ("Attack3_0_CLOSE0_50.png", "손 표시등 (푸른색)")]
cv = Image.new("RGB", (2560, 1500), BG); d = ImageDraw.Draw(cv)
d.text((30, 14), "CyberArm v08b — 구조 부재와 푸른 발광 포인트 (Cycles 24spp)", fill=WHITE, font=KB(30))
for k, (fn, t) in enumerate(items):
    x = 30 + (k % 3) * 840; y = 64 + (k // 3) * 475; p = os.path.join(DT, fn)
    if os.path.exists(p):
        cv.paste(fit(p, 830, 467), (x, y)); cap(d, x, y, t, 17, BLUE)
cv.save(os.path.join(OUT, "CA8B_sheet_4_glow_structure.png")); print("SHEET 4")
