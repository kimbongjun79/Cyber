"""Review sheets of the v02 key poses (system Python + Pillow; reads renders and JSON, writes PNG only).

  python tools/c3v2_sheet.py     -> sheets_v02/C3v2_FP_keyposes_part1..4.png, C3v2_FP_keyposes_overview.png,
                                    sheets_v02/C3v2_SideL_keyposes_sheet.png, sheets_v02/C3v2_tip_trajectory.png

Inputs: ref/frames/fNNNN.png (reference video, 910x512), ref/ref_readings_v02.json, render_v02/Pxx_fp.png (1920x1080, the file's FP
camera) and Pxx_side.png + .json, evidence/C3v2_verify.json (measured in the re-opened Combo3_keyposes_v02.blend), render/Pxx_fp.png
(the v01 renders, only shown as a small inset for comparison).

Aspect: reference 910x512 (1.7773) and render 1920x1080 (1.7778) are resized to the same 960x540 cell (reference x1.0549 / x1.0547 =
0.13 px vertical stretch, render exactly x0.5).  Nothing is cropped, shifted or colour-corrected; lines, markers and text are drawn on
top.  All coordinates are percent of the frame; screen angles are measured in true pixels (16:9), 0 deg = right, 90 deg = up.
"""
import os, sys, json, math
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
C3 = os.path.normpath(os.path.join(HERE, '..'))
ref = json.load(open(os.path.join(C3, 'ref', 'ref_readings_v02.json'), encoding='utf-8'))
ver = json.load(open(os.path.join(C3, 'evidence', 'C3v2_verify.json'), encoding='utf-8'))
V = {r['id']: r for r in ver['poses']}
CH = {r['id']: r for r in ver.get('change_from_v01', [])}
OUT = os.path.join(C3, 'sheets_v02')
os.makedirs(OUT, exist_ok=True)
KF = lambda s: ImageFont.truetype('C:/Windows/Fonts/malgun.ttf', s)
KB = lambda s: ImageFont.truetype('C:/Windows/Fonts/malgunbd.ttf', s)
COL = dict(tip=(255, 60, 60), guard=(60, 230, 60), hand=(255, 220, 0), pommel=(255, 80, 255), wrist=(0, 210, 255))
KO = dict(tip='검끝', guard='가드', hand='손', pommel='자루끝', wrist='손목')
ST = dict(read='판독', est='추정', low='확신 낮음', off='화면 밖', none='미확인')
KIND = dict(tip='가드→검끝', blade_to='가드→또렷한 칼날 점', exit='가드→화면 이탈점', handle='자루끝→가드 연장', exit_tip='화면 이탈점→검끝', none='-')
REFLINE, RIGLINE, FORE = (255, 150, 0), (0, 235, 255), (70, 130, 255)
TOL = 5.0


def cross(d, x, y, c, r=11, w=3):
    d.line([(x - r, y), (x - 3, y)], fill=c, width=w)
    d.line([(x + 3, y), (x + r, y)], fill=c, width=w)
    d.line([(x, y - r), (x, y - 3)], fill=c, width=w)
    d.line([(x, y + 3), (x, y + r)], fill=c, width=w)


def ring(d, x, y, c, r=9, w=3):
    d.ellipse([x - r, y - r, x + r, y + r], outline=c, width=w)


def inside(p):
    return p is not None and 0 <= p[0] <= 100 and 0 <= p[1] <= 100


def clip_seg(a, b):
    """segment a -> b (percent) clipped to the frame [0,100]^2 (Liang-Barsky); None when fully outside."""
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0]), (dx, 100 - a[0]), (-dy, a[1]), (dy, 100 - a[1])):
        if abs(p) < 1e-12:
            if q < 0:
                return None
        else:
            t = q / p
            if p < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    if t0 > t1:
        return None
    return (a[0] + dx * t0, a[1] + dy * t0), (a[0] + dx * t1, a[1] + dy * t1)


def line_pct(d, a, b, c, w, W, H):
    s = clip_seg(a, b)
    if s:
        d.line([(s[0][0] / 100 * W, s[0][1] / 100 * H), (s[1][0] / 100 * W, s[1][1] / 100 * H)], fill=c, width=w)


def fmt(p):
    return '(%.1f, %.1f)' % (p[0], p[1])


def tip_verdict(P, r):
    dd = r['diff'].get('tip')
    if not dd:
        return None
    return abs(dd['d'][0]) <= TOL and abs(dd['d'][1]) <= TOL


def fp_cell(P, CW=960, CHH=540, CAP=202):
    r = V[P['id']]
    a = Image.open(os.path.join(C3, 'ref', 'frames', 'f%04d.png' % P['src_frame'])).convert('RGB').resize((CW, CHH), Image.LANCZOS)
    b = Image.open(os.path.join(C3, 'render_v02', P['id'] + '_fp.png')).convert('RGB').resize((CW, CHH), Image.LANCZOS)
    da, db = ImageDraw.Draw(a), ImageDraw.Draw(b)
    bl = r['blade']
    if bl and bl.get('ref_from'):                      # read blade line: on both pictures
        for d, w in ((da, 4), (db, 2)):
            line_pct(d, bl['ref_from'], bl['ref_to'], REFLINE, w, CW, CHH)
    if bl and bl.get('rig_from'):                      # rig blade line (guard -> tip, or to the farthest blade point in front of the camera)
        line_pct(db, bl['rig_from'], bl['rig_to'], RIGLINE, 4, CW, CHH)
    if P.get('wrist') and P.get('fore'):               # read right forearm: on both
        for d, w in ((da, 3), (db, 2)):
            line_pct(d, P['wrist'][:2], P['fore'][:2], FORE, w, CW, CHH)
    if r['screen'].get('wrist') and r['screen'].get('elbow'):
        line_pct(db, r['screen']['wrist'][:2], r['screen']['elbow'][:2], (255, 255, 255), 2, CW, CHH)
    for k in ('pommel', 'hand', 'wrist', 'guard', 'tip'):
        v = P.get(k)
        if v and v[0] is not None and inside(v):
            for d in (da, db):
                cross(d, v[0] / 100 * CW, v[1] / 100 * CHH, COL[k], r=11 if v[2] == 'read' else 7, w=3 if v[2] == 'read' else 2)
        s = r['screen'].get(k)
        if s and inside(s):
            ring(db, s[0] / 100 * CW, s[1] / 100 * CHH, COL[k])
    if P.get('exit'):
        for d in (da, db):
            x, y = min(CW - 8, max(8, P['exit'][0] / 100 * CW)), min(CHH - 8, max(8, P['exit'][1] / 100 * CHH))
            d.rectangle([x - 8, y - 8, x + 8, y + 8], outline=REFLINE, width=3)
    da.rectangle([0, 0, 150, 30], fill=(0, 0, 0))
    da.text((6, 2), '레퍼런스', fill=(255, 255, 0), font=KB(20))
    db.rectangle([0, 0, 360, 30], fill=(0, 0, 0))
    db.text((6, 2), '리그 v02 (CAM_FP_Fixed_VFOV60)', fill=(255, 255, 0), font=KB(20))
    ch = CH.get(P['id'])
    changed = bool(ch) and (ch['hand_turn_deg'] > 0.5 or ch['wrist_move_mm'] > 0.5)
    tag = ('v01에서 변경: 손 회전 %.0f°, 손목 이동 %.0f mm' % (ch['hand_turn_deg'], ch['wrist_move_mm'])) if changed else 'v01과 같음'
    db.rectangle([CW - 400, 0, CW, 30], fill=(170, 80, 0) if changed else (70, 70, 70))
    db.text((CW - 394, 3), tag, fill=(255, 255, 255), font=KB(19))
    # caption
    cap = Image.new('RGB', (CW * 2, CAP), (18, 18, 18))
    dc = ImageDraw.Draw(cap)
    src = '' if P['src_frame'] == P['ref_frame'] else ' (그림은 반복 구간 f%d)' % P['src_frame']
    dc.text((10, 4), '%s  %s   |  레퍼런스 f%d%s  →  씬 프레임 %d   [%s]' % (P['id'], P['label'], P['ref_frame'], src, P['scene_frame'], P['phase']), fill=(255, 255, 255), font=KB(24))
    y = 40
    if bl and bl.get('ref_angle') is not None and bl.get('rig_angle') is not None:
        ok = abs(bl['angle_diff']) <= 10
        t = '칼날 선(%s)  레퍼런스 %+.0f°   리그 %+.0f°   차이 %+.1f°' % (KIND[bl['kind']], bl['ref_angle'], bl['rig_angle'], bl['angle_diff'])
        if bl.get('length_ratio'):
            t += '    화면상 칼날 길이: 리그/레퍼런스 = %.2f' % bl['length_ratio']
        col = (90, 230, 90) if ok else (255, 110, 110)
    elif bl and bl.get('rig_angle') is not None:
        t, col = '칼날 선  레퍼런스 미확인(칼날이 보이지 않음)   리그 %+.0f°' % bl['rig_angle'], (170, 170, 170)
    else:
        t, col = '칼날 선  비교 불가', (170, 170, 170)
    dc.rectangle([10, y + 9, 30, y + 15], fill=REFLINE)
    dc.rectangle([10, y + 17, 30, y + 23], fill=RIGLINE)
    dc.text((38, y), t, fill=col, font=KF(21))
    y += 26
    for k in ('guard', 'tip'):
        v, s, dd = P.get(k), r['screen'].get(k), r['diff'].get(k)
        if dd:
            t = '%s  레퍼런스 %s[%s]   리그 %s   차이 (%+.1f, %+.1f) %%p' % (KO[k], fmt(dd['ref']), ST[dd['status']], fmt(dd['rig']), dd['d'][0], dd['d'][1])
            col = (225, 225, 225)
            if k == 'tip':
                ok = tip_verdict(P, r)
                t += '   → %s' % ('±5 %p 안' if ok else '±5 %p 밖')
                col = (90, 230, 90) if ok else (255, 110, 110)
        else:
            st = v[2] if v else 'none'
            t = '%s  레퍼런스 %s   리그 %s' % (KO[k], ST[st], (fmt(s) + ('' if inside(s) else ' (화면 밖)')) if s else '카메라 뒤(투영 없음)')
            col = (170, 170, 170)
        dc.rectangle([10, y + 6, 26, y + 22], fill=COL[k])
        dc.text((38, y), t, fill=col, font=KF(21))
        y += 26
    lk = {'thin': '가는 선(날이 서서 보임)', 'wide': '옆면이 보임', None: '판독 없음'}[r.get('look')]
    vis = r['flat_visibility']
    t = '칼날 면  레퍼런스 %s   리그 옆면 노출 %.2f (0 = 가는 선, 1 = 옆면 전체)' % (lk, vis)
    okf = None if r.get('look') is None else ((vis <= 0.35) if r['look'] == 'thin' else (vis >= 0.7))
    es = r.get('edge_side')
    if es and es.get('angle_diff') is not None:
        t += '    날이 있는 쪽: 레퍼런스 %+.0f°  리그 %+.0f°  차이 %+.0f°' % (es['ref_angle'], es['rig_angle'], es['angle_diff'])
        okf = bool(okf) and abs(es['angle_diff']) <= 30
    dc.text((38, y), t, fill=(170, 170, 170) if okf is None else ((90, 230, 90) if okf else (255, 170, 80)), font=KF(21))
    y += 26
    parts = []
    for k in ('hand', 'wrist'):
        dd = r['diff'].get(k)
        if dd:
            parts.append('%s 차이 (%+.1f, %+.1f)' % (KO[k], dd['d'][0], dd['d'][1]))
    if r.get('fore'):
        parts.append('아래팔 방향 차이 %+.0f°%s' % (r['fore']['angle_diff'], '' if r['fore']['status'] == 'read' else ' [%s]' % ST[r['fore']['status']]))
    dc.text((38, y), '   '.join(parts) if parts else '손·손목: 레퍼런스 판독 없음', fill=(225, 225, 225), font=KF(21))
    y += 26
    an = r['angles']
    dc.text((38, y), '손목  아래팔 회전 %+.0f°  굴곡 %+.0f°  편위 %+.0f°  |  팔꿈치 굴곡 %.0f°  |  한계 여유 %.1f°  |  칼날–아래팔 %.0f°' % (
        an['twist'], an['flex'], an['dev'], an['elbow'], min(r['margin'].values()), r['blade_fore_deg']), fill=(200, 200, 255), font=KF(21))
    v1 = os.path.join(C3, 'render', P['id'] + '_fp.png')
    if os.path.exists(v1):                             # v01 render, small inset in the caption strip (comparison only)
        ins = Image.open(v1).convert('RGB').resize((304, 171), Image.LANCZOS)
        cap.paste(ins, (CW * 2 - 310, 3))
        dc.rectangle([CW * 2 - 310, 3, CW * 2 - 250, 25], fill=(0, 0, 0))
        dc.text((CW * 2 - 306, 2), 'v01', fill=(255, 255, 0), font=KB(18))
    cell = Image.new('RGB', (CW * 2, CHH + CAP), (18, 18, 18))
    cell.paste(a, (0, 0))
    cell.paste(b, (CW, 0))
    cell.paste(cap, (0, CHH))
    ImageDraw.Draw(cell).line([(CW, 0), (CW, CHH)], fill=(255, 255, 255), width=2)
    return cell


def legend(W):
    im = Image.new('RGB', (W, 150), (40, 40, 40))
    d = ImageDraw.Draw(im)
    d.text((10, 4), '일반 3연타 핵심 포즈 v02 — 1인칭 비교 (왼쪽 레퍼런스 프레임 / 오른쪽 Combo3_keyposes_v02.blend 렌더, Cycles)', fill=(255, 255, 255), font=KB(26))
    d.text((10, 40), '주황 선 = 레퍼런스에서 읽은 칼날 선(두 그림에 같은 % 좌표)   하늘 선 = 리그 칼날 선   파란 선 = 레퍼런스 오른 아래팔   흰 선 = 리그 아래팔(손목→팔꿈치)',
           fill=(230, 230, 230), font=KF(19))
    d.text((10, 66), '십자 = 레퍼런스 판독점(작은 십자는 추정·확신 낮음)   원 = 리그 측정점   주황 네모 = 칼날이 화면을 벗어나는 점.   각도는 화면 픽셀 기준(0° 오른쪽, 90° 위).',
           fill=(230, 230, 230), font=KF(19))
    d.text((10, 92), '칼날 면 줄: 초록 = 판독과 맞음, 주황 = 덜 맞음.  좌표는 화면 대비 % (x 왼쪽 0→오른쪽 100, y 위 0→아래 100).  축소만 했고 자르기·이동·색 보정은 없다(910x512, 1920x1080 → 960x540).',
           fill=(230, 230, 230), font=KF(19))
    x = 10
    d.text((x, 118), '점 색:', fill=(230, 230, 230), font=KF(19))
    x += 70
    for k in ('tip', 'guard', 'hand', 'wrist', 'pommel'):
        d.rectangle([x, 122, x + 18, 140], fill=COL[k])
        d.text((x + 24, 117), KO[k], fill=(255, 255, 255), font=KF(19))
        x += 115
    d.text((x + 30, 117), '설명 칸 오른쪽의 작은 그림 = 같은 포즈의 v01 렌더(비교용)', fill=(230, 230, 230), font=KF(19))
    return im


def stack(ims, bg=(18, 18, 18)):
    W = max(i.width for i in ims)
    S = Image.new('RGB', (W, sum(i.height for i in ims)), bg)
    y = 0
    for i in ims:
        S.paste(i, (0, y))
        y += i.height
    return S


def build_fp():
    cells = [fp_cell(P) for P in ref['poses']]
    outs = []
    for n in range(0, len(cells), 5):
        S = stack([legend(1920)] + cells[n:n + 5])
        p = os.path.join(OUT, 'C3v2_FP_keyposes_part%d.png' % (n // 5 + 1))
        S.save(p)
        outs.append(p)
    half = [c.resize((c.width // 2, c.height // 2), Image.LANCZOS) for c in cells]
    cw, ch = half[0].size
    rows = (len(half) + 1) // 2
    S = Image.new('RGB', (cw * 2 + 8, ch * rows + 150), (18, 18, 18))
    S.paste(legend(cw * 2 + 8), (0, 0))
    for i, c in enumerate(half):
        S.paste(c, ((i // rows) * (cw + 8), 150 + (i % rows) * ch))
    p = os.path.join(OUT, 'C3v2_FP_keyposes_overview.png')
    S.save(p)
    return outs + [p]


def build_side():
    cells, cam = [], None
    for P in ref['poses']:
        j = json.load(open(os.path.join(C3, 'render_v02', P['id'] + '_side.json'), encoding='utf-8'))
        im = Image.open(os.path.join(C3, 'render_v02', P['id'] + '_side.png')).convert('RGB')
        w, h = im.size
        cam = j['camera']
        k = w / cam['ortho_scale']
        px = lambda Y, Z: (w / 2 - (Y - cam['position'][1]) * k, h / 2 - (Z - cam['position'][2]) * k)
        d = ImageDraw.Draw(im)
        ex, ey = px(0.0, 1.6)
        d.line([(0, ey), (w, ey)], fill=(70, 70, 70), width=1)
        for a in (-30, 0, 30):
            Ln = 1.5
            d.line([(ex, ey), px(Ln * math.cos(math.radians(a)), 1.6 + Ln * math.sin(math.radians(a)))], fill=(120, 120, 60) if a else (150, 150, 150), width=2)
        d.ellipse([ex - 7, ey - 7, ex + 7, ey + 7], outline=(255, 255, 255), width=3)
        sx, sy = px(j['world']['shoulder'][1], j['world']['shoulder'][2])
        d.rectangle([sx - 6, sy - 6, sx + 6, sy + 6], outline=(255, 160, 0), width=3)
        for kk, c in (('tip', COL['tip']), ('guard', COL['guard']), ('wrist', COL['wrist']), ('elbow', (160, 160, 255))):
            x, y = j['pixels'][kk][:2]
            ring(d, x, y, c, r=10, w=3)
        im = im.resize((w // 2, h // 2), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        ch = CH.get(P['id'])
        changed = bool(ch) and (ch['hand_turn_deg'] > 0.5 or ch['wrist_move_mm'] > 0.5)
        d.rectangle([0, 0, im.width, 34], fill=(0, 0, 0))
        d.text((6, 3), '%s  %s   f%d → 프레임 %d' % (P['id'], P['label'], P['ref_frame'], P['scene_frame']), fill=(255, 255, 0), font=KB(20))
        d.rectangle([im.width - 232, 36, im.width, 62], fill=(170, 80, 0) if changed else (70, 70, 70))
        d.text((im.width - 226, 38), ('v01에서 변경 (손 %.0f°)' % ch['hand_turn_deg']) if changed else 'v01과 같음', fill=(255, 255, 255), font=KB(18))
        r = V[P['id']]
        d.text((6, im.height - 54), '칼끝 높이(눈 기준) %+.2f m, 전방 %.2f m   손목 전방 %.2f m   칼날–아래팔 %.0f°' % (
            r['world']['tip'][2] - 1.6, r['world']['tip'][1], r['world']['wrist'][1], r['blade_fore_deg']), fill=(230, 230, 230), font=KF(18))
        d.text((6, im.height - 28), '팔꿈치 굴곡 %.0f°  회전(τ) %+.0f°  굴곡 %+.0f°  편위 %+.0f°  한계 여유 %.1f°' % (
            r['angles']['elbow'], r['angles']['twist'], r['angles']['flex'], r['angles']['dev'], min(r['margin'].values())), fill=(230, 230, 230), font=KF(18))
        cells.append(im)
    cw, ch_ = cells[0].size
    cols = 5
    rows = (len(cells) + cols - 1) // cols
    head = Image.new('RGB', (cw * cols, 100), (40, 40, 40))
    d = ImageDraw.Draw(head)
    d.text((10, 4), '일반 3연타 핵심 포즈 v02 — 좌측 측면 정사영 (캐릭터 왼쪽에서 오른쪽을 봄, 전 포즈 같은 프레이밍, Cycles)', fill=(255, 255, 255), font=KB(28))
    d.text((10, 42), '그림 왼쪽 = 전방(+Y), 위 = 위(+Z). 화면 폭 %.1f m, 중심 (전방 %.3f m, 높이 %.2f m). 렌더는 1600x1200을 ½로 줄이기만 했다(자르기·보정 없음).' % (
        cam['ortho_scale'], cam['position'][1], cam['position'][2]), fill=(230, 230, 230), font=KF(20))
    d.text((10, 68), '흰 원 = 눈(카메라), 회색 선 = 시선축, 노란 선 = 세로 화각 ±30°, 주황 네모 = 어깨 관절(고정).  원: 빨강 검끝 / 초록 가드 / 하늘 손목 / 연보라 팔꿈치', fill=(230, 230, 230), font=KF(20))
    S = Image.new('RGB', (cw * cols, 100 + ch_ * rows), (18, 18, 18))
    S.paste(head, (0, 0))
    for i, c in enumerate(cells):
        S.paste(c, ((i % cols) * cw, 100 + (i // cols) * ch_))
    p = os.path.join(OUT, 'C3v2_SideL_keyposes_sheet.png')
    S.save(p)
    return [p]


def traj_panel(ids, W, H, title, pad=0.22, bg_frame=None, blades=False):
    PW, PH = int(W * (1 + 2 * pad)), int(H * (1 + 2 * pad))
    im = Image.new('RGB', (PW, PH), (26, 26, 30))
    ox, oy = int(W * pad), int(H * pad)
    if bg_frame:
        fr = Image.open(os.path.join(C3, 'ref', 'frames', 'f%04d.png' % bg_frame)).convert('RGB').resize((W, H), Image.LANCZOS)
        im.paste(Image.eval(fr, lambda v: v * 0.30), (ox, oy))
    d = ImageDraw.Draw(im)
    X = lambda p: (ox + p[0] / 100 * W, oy + p[1] / 100 * H)
    for g in range(0, 101, 10):
        d.line([X((g, 0)), X((g, 100))], fill=(70, 70, 70), width=1)
        d.line([X((0, g)), X((100, g))], fill=(70, 70, 70), width=1)
        d.text((X((g, 100))[0] - 8, oy + H + 4), str(g), fill=(170, 170, 170), font=KF(14))
        d.text((ox - 30, X((0, g))[1] - 9), str(g), fill=(170, 170, 170), font=KF(14))
    d.rectangle([ox, oy, ox + W, oy + H], outline=(255, 255, 255), width=3)

    def dashed(a, b, c, w=3):
        ax, ay = X(a)
        bx, by = X(b)
        n = max(4, int(math.hypot(bx - ax, by - ay) / 13) // 2 * 2)
        for i in range(0, n, 2):
            d.line([(ax + (bx - ax) * i / n, ay + (by - ay) * i / n), (ax + (bx - ax) * (i + 1) / n, ay + (by - ay) * (i + 1) / n)], fill=c, width=w)

    poses = [P for P in ref['poses'] if P['id'] in ids]
    RC, GC = (255, 190, 40), (60, 220, 255)
    if blades:                                         # thin blade segments guard -> tip (reference and rig) to show the blade direction per pose
        for P in poses:
            bl = V[P['id']]['blade']
            if bl and bl.get('ref_from'):
                s = clip_seg(bl['ref_from'], bl['ref_to'])
                if s:
                    d.line([X(s[0]), X(s[1])], fill=(150, 110, 30), width=1)
            if bl and bl.get('rig_from'):
                s = clip_seg(bl['rig_from'], bl['rig_to'])
                if s:
                    d.line([X(s[0]), X(s[1])], fill=(40, 120, 140), width=1)
    prev, gap = None, False
    for P in poses:
        t = P['tip']
        cur = ('pt', (t[0], t[1])) if t[0] is not None else (('exit', tuple(P['exit'])) if P.get('exit') else None)
        if cur is None:
            gap = True
            continue
        if prev:
            if prev[0] == 'pt' and cur[0] == 'pt' and not gap:
                d.line([X(prev[1]), X(cur[1])], fill=RC, width=4)
            else:
                dashed(prev[1], cur[1], RC)
        prev, gap = cur, False
    for P in poses:
        t = P['tip']
        if t[0] is not None:
            x, y = X(t)
            if t[2] == 'read':
                d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=RC)
            else:
                d.ellipse([x - 9, y - 9, x + 9, y + 9], outline=RC, width=3)
            d.rectangle([x - TOL / 100 * W, y - TOL / 100 * H, x + TOL / 100 * W, y + TOL / 100 * H], outline=(150, 115, 30), width=1)
            d.text((x + 11, y - 26), P['id'], fill=RC, font=KB(17))
        elif P.get('exit'):
            x, y = X(P['exit'])
            d.rectangle([x - 8, y - 8, x + 8, y + 8], outline=RC, width=3)
            d.text((x + 11, y - 26), P['id'] + ' 밖', fill=RC, font=KF(16))

    def stub(a, b, P):
        lo, hi = -pad * 100 * 0.55, 100 + pad * 100 * 0.55
        t = 1.0
        for i in (0, 1):
            if b[i] != a[i]:
                for lim in (lo, hi):
                    u = (lim - a[i]) / (b[i] - a[i])
                    if 0 < u < t:
                        t = u
        e = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        dashed(a, e, GC)
        ex, ey = X(e)
        ax, ay = X(a)
        n = math.hypot(ex - ax, ey - ay) or 1.0
        ux, uy = (ex - ax) / n, (ey - ay) / n
        d.polygon([(ex, ey), (ex - ux * 16 - uy * 8, ey - uy * 16 + ux * 8), (ex - ux * 16 + uy * 8, ey - uy * 16 - ux * 8)], fill=GC)
        d.text((min(PW - 150, max(4, ex + 6)), min(PH - 22, max(30, ey + 4))), '%s (%.0f, %.0f)' % (P['id'], b[0], b[1]), fill=GC, font=KF(15))

    tips = [(P, V[P['id']]['screen']['tip']) for P in poses]
    for (Pa, sa), (Pb, sb) in zip(tips[:-1], tips[1:]):
        ia, ib = inside(sa), inside(sb)
        if ia and ib:
            d.line([X(sa), X(sb)], fill=GC, width=4)
        elif ia and sb is not None:
            stub(sa[:2], sb[:2], Pb)
        elif ib and sa is not None:
            stub(sb[:2], sa[:2], Pa)
    for P, s in tips:
        if inside(s):
            x, y = X(s)
            d.rectangle([x - 7, y - 7, x + 7, y + 7], fill=GC)
            d.text((x + 10, y + 6), P['id'], fill=GC, font=KB(17))
    d.text((8, 6), title, fill=(255, 255, 255), font=KB(22))
    return im


def build_traj():
    all_ids = [P['id'] for P in ref['poses']]
    top = traj_panel(all_ids, 1600, 900, '검끝 화면 경로 — 전체 (P00→P19).  배경: 레퍼런스 f455를 어둡게 한 것(위치 참고용)', bg_frame=455)
    parts = [(['P00', 'P01', 'P02', 'P03', 'P04', 'P05'], '1타  P00–P05 (f455–468)'),
             (['P05', 'P06', 'P07', 'P08', 'P09', 'P10'], '2타  P05–P10 (f468–476)'),
             (['P10', 'P11', 'P12', 'P13', 'P14', 'P15', 'P16', 'P17', 'P18', 'P19'], '3타·복귀  P10–P19 (f476–500)')]
    small = [traj_panel(i, 500, 281, t, pad=0.22, blades=True) for i, t in parts]
    head = Image.new('RGB', (top.width, 158), (40, 40, 40))
    d = ImageDraw.Draw(head)
    d.text((10, 4), '일반 3연타 v02 — 검끝 궤적 개요 (핵심 포즈를 직선으로 이은 것. 포즈 사이 움직임은 아직 만들지 않았다)', fill=(255, 255, 255), font=KB(28))
    d.text((10, 44), '주황 = 레퍼런스(v02 재판독): 채운 원 판독 / 빈 원 추정·확신 낮음 / 네모 = 칼끝은 화면 밖이고 칼날이 화면을 벗어나는 점, 점선 = 화면 밖·미확인 구간.  '
           '원 둘레 네모 = ±5 %p', fill=(255, 190, 40), font=KF(20))
    d.text((10, 72), '하늘 = 리그(재열기한 Combo3_keyposes_v02.blend 측정): 채운 네모 = 화면 안 / 점선 화살표 = 화면 밖 칼끝 쪽(괄호는 그 포즈의 실제 좌표). '
           '양끝이 모두 화면 밖이거나 카메라 뒤인 구간은 선을 긋지 않았다', fill=(60, 220, 255), font=KF(20))
    d.text((10, 100), '흰 테두리 = 화면(0–100 %). 바깥 여백은 화면 밖 영역.  아래 작은 그림의 가는 선 = 포즈별 칼날 선(가드→검끝): 어두운 주황 레퍼런스 / 어두운 하늘 리그.', fill=(230, 230, 230), font=KF(20))
    d.text((10, 128), 'v01과 달라진 레퍼런스 판독: P04 검끝 (69,33)→(40,60) 확신 낮음, P13 검끝 미확인, P14 검끝 화면 밖.', fill=(230, 230, 230), font=KF(20))
    row = Image.new('RGB', (top.width, max(s.height for s in small)), (18, 18, 18))
    gap = (top.width - sum(s.width for s in small)) // 4
    x = gap
    for s in small:
        row.paste(s, (x, 0))
        x += s.width + gap
    S = stack([head, top, row])
    p = os.path.join(OUT, 'C3v2_tip_trajectory.png')
    S.save(p)
    return [p]


if __name__ == '__main__':
    for p in build_fp() + build_side() + build_traj():
        print('wrote', p, Image.open(p).size)
