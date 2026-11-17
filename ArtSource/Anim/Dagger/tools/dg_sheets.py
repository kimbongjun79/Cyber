"""Sheets (system Python + Pillow).   python tools/dg_sheets.py
  ArtSource/Weapons/Dagger/sheets/DG_sheet_1_candidates.png   dagger candidates A/B (GPT concept -> VARCO 3D -> cleaned) and the adopted A
  ArtSource/Anim/Dagger/sheets/DG_keyposes_v01.png            key poses: game camera with the right arm idle / guard, left side, top
  ArtSource/Anim/Dagger/sheets/DG_timing_v01.png              timing graph: wrist / grip speed, grip dial, screen visibility, release"""
import os, json
from PIL import Image, ImageDraw, ImageFont
VER = os.environ.get("DG_VER", "v01")
AN = "C:/dev/Cyber/ArtSource/Anim/Dagger"; WP = "C:/dev/Cyber/ArtSource/Weapons/Dagger"
KB = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s); KF = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", s)
BG = (20, 21, 24); BLUE = (120, 170, 255); W_ = (240, 240, 240); G_ = (170, 170, 170)


def fit(im, w, h):
    r = min(w / im.width, h / im.height); return im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)


def paste_c(cv, im, x, y, w, h):
    im = fit(im, w, h); cv.paste(im, (x + (w - im.width) // 2, y + (h - im.height) // 2))


# ------------------------------------------------------------------ 1. dagger candidates
def dagger_sheet():
    A = json.load(open(WP + "/evidence/dagger_clean_v01.json")); B = json.load(open(WP + "/work/candB/dagger_clean_candB.json"))
    LED = json.load(open(WP + "/evidence/varco_ledger_dagger.json", encoding="utf-8"))
    cv = Image.new("RGB", (2400, 2060), BG); d = ImageDraw.Draw(cv)
    d.text((30, 18), "단검 후보·채택 — GPT 컨셉 → VARCO 3D(Generate3D) → Blender 정리 (원점 = 손잡이 파지점, 칼끝 +Y, m)", fill=W_, font=KB(36))
    y = 80
    for tag, img, raw, clean, J, adopt in (("A", "DG_concept_A.png", "render/v01/high_side_a.png", "render/v01/low_side_a.png", A, True),
                                           ("B", "DG_concept_B.png", "render/candB/candBhigh_side_a.png", "render/candB/candB_side_a.png", B, False)):
        d.text((30, y), "후보 %s %s" % (tag, "— 채택" if adopt else "— 비채택"), fill=BLUE if adopt else G_, font=KB(32)); y += 48
        paste_c(cv, Image.open(WP + "/concepts/" + img), 30, y, 600, 400)
        d.text((40, y + 404), "컨셉 (GPT image, 1536×1024)", fill=G_, font=KF(22))
        if raw:
            paste_c(cv, Image.open(WP + "/" + raw), 660, y, 860, 400); d.text((670, y + 404), "VARCO 원본 20,000 tri (스케일·방향만 맞춤)", fill=G_, font=KF(22))
        else:
            d.text((670, y + 180), "VARCO 원본 20,000 tri (Dagger_VARCO_raw_B_36ea9997.glb)", fill=G_, font=KF(24))
        paste_c(cv, Image.open(WP + "/" + clean), 1540, y, 830, 400)
        d.text((1550, y + 404), "정리 후 %d tri, 2K PBR+발광" % J["low_tris"], fill=G_, font=KF(22))
        y += 440
        info = ("길이 %.0f mm · 폭(가드) %.0f mm · 두께 %.0f mm · 파지 단면 %.1f×%.1f mm · 원본→정리 편차 최대 %.2f / p99 %.2f mm · 발광 마스크 %d texel"
                % (J["dims_m"][1] * 1000, J["dims_m"][2] * 1000, J["dims_m"][0] * 1000, J["grip_section_mm"][0], J["grip_section_mm"][1],
                   J["hausdorff_high_to_low_mm"]["max"], J["hausdorff_high_to_low_mm"]["p99"], J["emission_mask_texels"]))
        d.text((30, y), info, fill=W_, font=KF(24)); y += 44
    d.text((30, y), "채택 A 상세 (Cycles, 연구용 조명)", fill=BLUE, font=KB(30)); y += 46
    row = ["render/v01/low_q34.png", "render/v01/wire_side_a.png", "render/v01/low_grip.png", "render/v01/low_edge.png"]
    for i, p in enumerate(row):
        paste_c(cv, Image.open(WP + "/" + p), 30 + i * 590, y, 580, 260)
    caps = ["3/4", "와이어 4,800 tri", "손잡이 홈 3개(손가락 쪽 -Z)", "가드 쪽에서 본 칼날(+Z 방향)"]
    for i, c in enumerate(caps):
        d.text((40 + i * 590, y + 262), c, fill=G_, font=KF(22))
    y += 300
    pts = sum(r["run_flow_response"]["points"] for r in LED["runs"])
    lines = ["채택 이유: A는 양날 단검 실루엣(투척·회전 시 읽힘), 손잡이 손가락 홈 3개가 또렷, 칼날·손잡이 푸른 발광선, 가드가 검지 앞 멈춤 역할.",
             "B(탄토형 나이프)는 홈은 좋지만 외날·두꺼운 칼등이라 '단검'보다 나이프로 읽히고, 원점 계산용 가드가 작아 파지점이 손잡이 끝으로 잡혔다(비채택).",
             "VARCO 소비: 실행 전 예상 400 pt (Generate3D 200 × 2, get_account_and_pricing 표) / run_flow 보고 %d pt, 두 노드 모두 성공. 잔액 전후는 읽을 도구가 없어 미확인." % pts]
    for s in lines:
        d.text((30, y), s, fill=W_, font=KF(24)); y += 38
    os.makedirs(WP + "/sheets", exist_ok=True); cv.crop((0, 0, cv.width, y + 16)).save(WP + "/sheets/DG_sheet_1_candidates.png"); print("SHEET dagger")


# ------------------------------------------------------------------ 2. key poses
def key_sheet():
    K = json.load(open(AN + "/Dagger_Throw_%s_keys.json" % VER, encoding="utf-8")); M = json.load(open(AN + "/evidence/metrics_%s.json" % VER))
    rows = {round(r["f"], 2): r for r in M["rows"]}
    keys = [k for k in K["keys"] if k["f"] < K["end_frame"]]
    cw, ch = 560, 315; top = 150; rh = ch + 64
    cv = Image.new("RGB", (40 + 4 * (cw + 10) + 420, top + len(keys) * rh + 20), BG); d = ImageDraw.Draw(cv)
    d.text((24, 16), "왼손 단검 투척 핵심 포즈 — Dagger_Throw_L %s (30 fps" % VER + ", 이탈 f%.1f = %.3f s, 길이 %.0f프레임 = %.2f s)" % (K["release_frame"], K["release_frame"] / 30, K["end_frame"], K["end_frame"] / 30), fill=W_, font=KB(34))
    VIEWS = os.environ.get("DG_VIEWS", "fp_idle,fp_guard,side_guard,top_guard").split(",")
    heads = os.environ.get("DG_HEADS", "1인칭 (게임 카메라) · 오른팔 기본 자세|1인칭 · 오른팔 가드 유지|왼쪽 측면 · 가드|위 · 가드").split("|")
    for j, h in enumerate(heads):
        d.text((24 + j * (cw + 10), top - 44), h, fill=BLUE, font=KB(22))
    d.text((24 + 4 * (cw + 10), top - 44), "포즈 값", fill=BLUE, font=KB(22))
    for i, k in enumerate(keys):
        y = top + i * rh; f = k["f"]
        for j, v in enumerate(VIEWS):
            p = AN + ("/render/keys/%s/s%05d.png" if VER == "v01" else "/render/" + VER + "/keys/%s/s%05d.png") % (v, int(round(f * 100)))
            if os.path.exists(p):
                paste_c(cv, Image.open(p).convert("RGB"), 24 + j * (cw + 10), y, cw, ch)
        d.text((24, y + ch + 4), "f%.1f · %.3f s · %s" % (f, f / 30, k["name"]), fill=W_, font=KB(24))
        r = rows.get(round(f * 4) / 4) or rows.get(round(f, 2))
        x0 = 24 + 4 * (cw + 10)
        if r:
            lines = ["손목(IK) %s" % ", ".join("%.2f" % v for v in k["wrist"]),
                     "비틀림 %+.0f° 굽힘 %+.0f° 편위 %+.0f°" % tuple(k["joint"]),
                     "팔꿈치 각 %.0f° (펴짐 180)" % r["elbow_angle_deg"],
                     "쥠 다이얼 %.2f" % r["grip_dial"],
                     "단검: %s" % ("칼집" if r["in_sheath"] > 0.5 else ("손" if r["in_hand"] > 0.5 else "비행")),
                     "손잡이 속도 %.1f m/s" % (r.get("grip_speed_mps") or 0.0) if r["in_hand"] > 0.5 or r["in_sheath"] > 0.5 else ""]
            for n_, s in enumerate(lines):
                d.text((x0, y + 8 + n_ * 30), s, fill=G_, font=KF(21))
    cv.save(AN + "/sheets/DG_keyposes_%s.png" % VER); print("SHEET keys")


# ------------------------------------------------------------------ 3. timing graph
def timing_sheet():
    K = json.load(open(AN + "/Dagger_Throw_%s_keys.json" % VER, encoding="utf-8")); M = json.load(open(AN + "/evidence/metrics_%s.json" % VER))
    R = M["rows"]; REL = K["release_frame"]; END = K["end_frame"]
    Wd, Hd = 1800, 900; cv = Image.new("RGB", (Wd, Hd), BG); d = ImageDraw.Draw(cv)
    x0, x1, y0, y1 = 110, Wd - 60, 120, Hd - 120
    X = lambda f: x0 + (x1 - x0) * f / END
    d.text((24, 16), "Dagger_Throw_L %s 시간표" % VER + " — 0.25프레임 측정값 (손목 = IK_Hand.L 위치, 손잡이 = 단검 파지점)", fill=W_, font=KB(30))
    for f in range(0, int(END) + 1):
        d.line([X(f), y0, X(f), y1], fill=(45, 45, 50)); d.text((X(f) - 8, y1 + 8), str(f), fill=G_, font=KF(18))
    d.text((x0, y1 + 34), "프레임 (30 fps) — 아래 띠: 단계", fill=G_, font=KF(20))
    d.line([X(REL), y0 - 10, X(REL), y1], fill=(47, 123, 255), width=3); d.text((X(REL) + 6, y0 - 34), "이탈 f%.1f = %.3f s " % (REL, REL / 30), fill=BLUE, font=KB(22))
    vmax = 20.0
    Yv = lambda v: y1 - (y1 - y0) * min(v, vmax) / vmax
    for v in range(0, 21, 5):
        d.text((x0 - 60, Yv(v) - 10), "%d m/s" % v, fill=G_, font=KF(16)); d.line([x0, Yv(v), x1, Yv(v)], fill=(38, 38, 42))
    pw = [(X(r["f"]), Yv(r.get("wrist_speed_mps") or 0)) for r in R]
    d.line(pw, fill=(255, 170, 60), width=3)
    pg = [(X(r["f"]), Yv(r.get("grip_speed_mps") or 0)) for r in R if r["f"] <= REL]
    d.line(pg, fill=(120, 220, 140), width=3)
    pd = [(X(r["f"]), y1 - (y1 - y0) * r["grip_dial"] * 0.5) for r in R]
    d.line(pd, fill=(200, 120, 255), width=2)
    vis = [r for r in R if r["scr_wrist"] and 0 <= r["scr_wrist"][0] <= 1 and 0 <= r["scr_wrist"][1] <= 1]
    for r in vis:
        d.rectangle([X(r["f"]) - 4, y1 - 16, X(r["f"]) + 4, y1 - 4], fill=(90, 160, 255))
    leg = [((255, 170, 60), "손목 속도"), ((120, 220, 140), "손잡이(단검) 속도 — 이탈 전까지"), ((200, 120, 255), "쥠 다이얼 (0–1, 위 절반 축척)"), ((90, 160, 255), "손목이 1인칭 화면 안 (파란 칸)")]
    for i, (c, s) in enumerate(leg):
        d.rectangle([x0 + i * 420, Hd - 50, x0 + i * 420 + 26, Hd - 30], fill=c); d.text((x0 + i * 420 + 34, Hd - 56), s, fill=W_, font=KF(20))
    for k, k2 in zip(K["keys"], K["keys"][1:]):
        d.text((X(k["f"]) + 3, y0 + 4), k["name"].split(":")[0].split(" (")[0][:8], fill=(210, 210, 210), font=KF(16))
    cv.save(AN + "/sheets/DG_timing_%s.png" % VER); print("SHEET timing")


if __name__ == "__main__":
    import sys
    os.makedirs(AN + "/sheets", exist_ok=True)
    which = sys.argv[1:] or ["dagger", "keys", "timing"]
    if "dagger" in which:
        dagger_sheet()
    if "keys" in which:
        key_sheet()
    if "timing" in which:
        timing_sheet()
