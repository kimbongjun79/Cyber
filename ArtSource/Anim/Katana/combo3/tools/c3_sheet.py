"""Review sheets of the combo3 key poses (system Python + Pillow; reads renders and JSON, writes PNG only).

  python tools/c3_sheet.py            -> sheets/C3_FP_keyposes_part1..4.png, C3_FP_keyposes_overview.png,
                                         sheets/C3_SideL_keyposes_sheet.png, sheets/C3_tip_trajectory.png

Inputs: ref/frames/fNNNN.png (reference video frames, 910x512), render/Pxx_fp.png (1920x1080, the file's FP camera),
render/Pxx_side.png + .json (left-side orthographic), ref/ref_readings.json, evidence/C3_verify.json (positions measured
in the re-opened Combo3_keyposes_v01.blend).

Aspect: the reference is 910x512 (1.7773), the FP render 1920x1080 (1.7778).  Both are resized to the same 960x540 cell
(reference x1.0549 / x1.0547, i.e. 0.13 px of vertical stretch; render exactly x0.5).  Nothing is cropped, shifted or
colour-corrected; only markers, lines and text are drawn on top.  All coordinates are percent of the frame.
"""
import os, sys, json, math
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
C3 = os.path.normpath(os.path.join(HERE, '..'))
ref = json.load(open(os.path.join(C3, 'ref', 'ref_readings.json'), encoding='utf-8'))
ver = json.load(open(os.path.join(C3, 'evidence', 'C3_verify.json'), encoding='utf-8'))
V = {r['id']: r for r in ver['poses']}
OUT = os.path.join(C3, 'sheets')
os.makedirs(OUT, exist_ok=True)
KF = lambda s: ImageFont.truetype('C:/Windows/Fonts/malgun.ttf', s)
KB = lambda s: ImageFont.truetype('C:/Windows/Fonts/malgunbd.ttf', s)
COL = dict(tip=(255, 60, 60), guard=(60, 230, 60), hand=(255, 220, 0), pommel=(255, 80, 255), exit=(0, 200, 255))
KO = dict(tip='검끝', guard='가드', hand='손', pommel='자루끝')
ST = dict(read='판독', est='추정', off='화면 밖', none='미확인')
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


def edge_arrow(d, p, c, W, H):
    """a point outside the frame: arrow at the frame edge pointing towards it."""
    cx, cy = 50.0, 50.0
    dx, dy = p[0] - cx, p[1] - cy
    t = min((50.0 / abs(dx)) if dx else 1e9, (50.0 / abs(dy)) if dy else 1e9)
    ex, ey = (cx + dx * t) / 100 * W, (cy + dy * t) / 100 * H
    n = math.hypot(dx * W, dy * H)
    ux, uy = dx * W / n, dy * H / n
    bx, by = ex - ux * 34, ey - uy * 34
    d.line([(bx, by), (ex - ux * 4, ey - uy * 4)], fill=c, width=4)
    d.polygon([(ex - ux * 2, ey - uy * 2), (ex - ux * 16 - uy * 8, ey - uy * 16 + ux * 8), (ex - ux * 16 + uy * 8, ey - uy * 16 - ux * 8)], fill=c)


def fmt(p):
    return '(%.1f, %.1f)' % (p[0], p[1])


def fp_cell(P, CW=960, CH=540):
    """reference frame | FP render, with the read reference points (crosses, on both) and the rig's measured points (rings)."""
    r = V[P['id']]
    a = Image.open(os.path.join(C3, 'ref', 'frames', 'f%04d.png' % P['src_frame'])).convert('RGB').resize((CW, CH), Image.LANCZOS)
    b = Image.open(os.path.join(C3, 'render', P['id'] + '_fp.png')).convert('RGB').resize((CW, CH), Image.LANCZOS)
    da, db = ImageDraw.Draw(a), ImageDraw.Draw(b)
    for k in ('pommel', 'hand', 'guard', 'tip'):
        v = P.get(k)
        if v and v[0] is not None:
            for d in (da, db):
                if inside(v):
                    cross(d, v[0] / 100 * CW, v[1] / 100 * CH, COL[k])
                else:
                    edge_arrow(d, v, COL[k], CW, CH)
        s = r['screen'].get(k)
        if s:
            if inside(s):
                ring(db, s[0] / 100 * CW, s[1] / 100 * CH, COL[k])
            elif k == 'tip':
                edge_arrow(db, s, (255, 255, 255), CW, CH)
    if P.get('exit'):
        for d in (da, db):
            x, y = min(CW - 8, max(8, P['exit'][0] / 100 * CW)), min(CH - 8, max(8, P['exit'][1] / 100 * CH))
            d.rectangle([x - 8, y - 8, x + 8, y + 8], outline=COL['exit'], width=3)
    tv, tr = P['tip'], r['diff'].get('tip')
    if tr and inside(tv) and inside(tr['rig']):          # line between the reference tip and the rig tip
        db.line([(tv[0] / 100 * CW, tv[1] / 100 * CH), (tr['rig'][0] / 100 * CW, tr['rig'][1] / 100 * CH)], fill=(255, 255, 255), width=2)
    cap = Image.new('RGB', (CW * 2, 118), (18, 18, 18))
    dc = ImageDraw.Draw(cap)
    src = '' if P['src_frame'] == P['ref_frame'] else ' (그림은 반복 구간 f%d)' % P['src_frame']
    dc.text((10, 4), '%s  %s   |  레퍼런스 f%d%s  →  씬 프레임 %d' % (P['id'], P['label'], P['ref_frame'], src, P['scene_frame']), fill=(255, 255, 255), font=KB(24))
    y = 40
    for k in ('tip', 'guard', 'hand'):
        v, s, dd = P.get(k), r['screen'].get(k), r['diff'].get(k)
        if dd:
            ok = abs(dd['d'][0]) <= TOL and abs(dd['d'][1]) <= TOL
            txt = '%s  레퍼런스 %s[%s]   리그 %s   차이 (%+.1f, %+.1f) %%p' % (KO[k], fmt(dd['ref']), ST[dd['status']], fmt(dd['rig']), dd['d'][0], dd['d'][1])
            if k == 'tip':
                txt += '   → %s' % ('±5 %p 안' if ok else '±5 %p 밖')
            col = ((90, 230, 90) if ok else (255, 110, 110)) if k == 'tip' else (225, 225, 225)
        else:
            st = v[2] if v else 'none'
            txt = '%s  레퍼런스 %s   리그 %s' % (KO[k], ST[st], (fmt(s) + ('' if inside(s) else ' (화면 밖)')) if s else '카메라 뒤(투영 없음)')
            col = (170, 170, 170)
        dc.rectangle([10, y + 6, 26, y + 22], fill=COL[k])
        dc.text((34, y), txt, fill=col, font=KF(21))
        y += 25
    da.rectangle([0, 0, 150, 30], fill=(0, 0, 0))
    da.text((6, 2), '레퍼런스', fill=(255, 255, 0), font=KB(20))
    db.rectangle([0, 0, 330, 30], fill=(0, 0, 0))
    db.text((6, 2), '리그 (CAM_FP_Fixed_VFOV60)', fill=(255, 255, 0), font=KB(20))
    cell = Image.new('RGB', (CW * 2, CH + 118), (18, 18, 18))
    cell.paste(a, (0, 0))
    cell.paste(b, (CW, 0))
    cell.paste(cap, (0, CH))
    ImageDraw.Draw(cell).line([(CW, 0), (CW, CH)], fill=(255, 255, 255), width=2)
    return cell


def legend(W):
    im = Image.new('RGB', (W, 96), (40, 40, 40))
    d = ImageDraw.Draw(im)
    d.text((10, 4), '일반 3연타 핵심 포즈 — 1인칭 비교 (왼쪽 레퍼런스 프레임 / 오른쪽 Combo3_keyposes_v01.blend 렌더, Cycles)', fill=(255, 255, 255), font=KB(26))
    d.text((10, 40), '십자 = 레퍼런스에서 읽은 위치(두 그림에 같은 %% 좌표로 표시)   원 = 리그 측정 위치   네모 = 칼날이 화면을 벗어나는 지점   화살표 = 화면 밖 방향   '
           '흰 선 = 검끝 차이', fill=(230, 230, 230), font=KF(19))
    d.text((10, 66), '좌표는 화면 대비 %% (x 왼쪽 0→오른쪽 100, y 위 0→아래 100). 레퍼런스 910x512와 렌더 1920x1080을 같은 960x540 칸으로 축소만 했고 자르기·이동·색 보정은 없다.',
           fill=(230, 230, 230), font=KF(19))
    x = W - 470
    for k in ('tip', 'guard', 'hand', 'pommel'):
        d.rectangle([x, 12, x + 18, 30], fill=COL[k])
        d.text((x + 24, 6), KO[k], fill=(255, 255, 255), font=KF(20))
        x += 115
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
        p = os.path.join(OUT, 'C3_FP_keyposes_part%d.png' % (n // 5 + 1))
        S.save(p)
        outs.append(p)
    # overview: every pose, half size, two columns
    half = [c.resize((c.width // 2, c.height // 2), Image.LANCZOS) for c in cells]
    cw, ch = half[0].size
    rows = (len(half) + 1) // 2
    S = Image.new('RGB', (cw * 2 + 8, ch * rows + 96), (18, 18, 18))
    S.paste(legend(cw * 2 + 8), (0, 0))
    for i, c in enumerate(half):
        S.paste(c, ((i // rows) * (cw + 8), 96 + (i % rows) * ch))
    p = os.path.join(OUT, 'C3_FP_keyposes_overview.png')
    S.save(p)
    return outs + [p]


def build_side():
    cells = []
    for P in ref['poses']:
        j = json.load(open(os.path.join(C3, 'render', P['id'] + '_side.json'), encoding='utf-8'))
        im = Image.open(os.path.join(C3, 'render', P['id'] + '_side.png')).convert('RGB')
        w, h = im.size
        cam = j['camera']
        global CAM
        CAM = cam
        k = w / cam['ortho_scale']
        px = lambda Y, Z: (w / 2 - (Y - cam['position'][1]) * k, h / 2 - (Z - cam['position'][2]) * k)
        d = ImageDraw.Draw(im)
        # fixed guides, the same in every cell: eye (camera) with its view axis and vertical FOV, shoulder joint, eye-height line
        ex, ey = px(0.0, 1.6)
        d.line([(0, ey), (w, ey)], fill=(70, 70, 70), width=1)
        for a in (-30, 0, 30):
            L = 1.5
            d.line([(ex, ey), px(L * math.cos(math.radians(a)), 1.6 + L * math.sin(math.radians(a)))], fill=(120, 120, 60) if a else (150, 150, 150), width=2)
        d.ellipse([ex - 7, ey - 7, ex + 7, ey + 7], outline=(255, 255, 255), width=3)
        sx, sy = px(j['world']['shoulder'][1], j['world']['shoulder'][2])
        d.rectangle([sx - 6, sy - 6, sx + 6, sy + 6], outline=(255, 160, 0), width=3)
        for kk, c in (('tip', COL['tip']), ('guard', COL['guard']), ('wrist', COL['hand']), ('elbow', (120, 200, 255))):
            x, y = j['pixels'][kk][:2]
            ring(d, x, y, c, r=10, w=3)
        im = im.resize((w // 2, h // 2), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, im.width, 34], fill=(0, 0, 0))
        d.text((6, 3), '%s  %s   f%d → 프레임 %d' % (P['id'], P['label'], P['ref_frame'], P['scene_frame']), fill=(255, 255, 0), font=KB(20))
        r = V[P['id']]
        d.text((6, im.height - 54), '칼끝 높이(눈 기준) %+.2f m, 전방 %.2f m   손목 전방 %.2f m' % (r['world']['tip'][2] - 1.6, r['world']['tip'][1], r['world']['wrist'][1]), fill=(230, 230, 230), font=KF(18))
        d.text((6, im.height - 28), '팔꿈치 굴곡 %.0f°  회전(τ) %+.0f°  굴곡 %+.0f°  편위 %+.0f°  한계 여유 %.1f°' % (
            r['angles']['elbow'], r['angles']['twist'], r['angles']['flex'], r['angles']['dev'], min(r['margin'].values())), fill=(230, 230, 230), font=KF(18))
        cells.append(im)
    cw, ch = cells[0].size
    cols = 5
    rows = (len(cells) + cols - 1) // cols
    head = Image.new('RGB', (cw * cols, 100), (40, 40, 40))
    d = ImageDraw.Draw(head)
    d.text((10, 4), '일반 3연타 핵심 포즈 — 좌측 측면 정사영 (캐릭터 왼쪽에서 오른쪽을 봄, 전 포즈 같은 프레이밍, Cycles)', fill=(255, 255, 255), font=KB(28))
    d.text((10, 42), '그림 왼쪽 = 전방(+Y), 위 = 위(+Z). 화면 폭 %.1f m, 중심 (전방 %.3f m, 높이 %.2f m). 렌더는 1600x1200을 ½로 줄이기만 했다(자르기·보정 없음).' % (
        CAM['ortho_scale'], CAM['position'][1], CAM['position'][2]), fill=(230, 230, 230), font=KF(20))
    d.text((10, 68), '흰 원 = 눈(카메라), 회색 선 = 시선축, 노란 선 = 세로 화각 ±30°, 주황 네모 = 어깨 관절(고정).  원: 빨강 검끝 / 초록 가드 / 노랑 손목 / 하늘 팔꿈치', fill=(230, 230, 230), font=KF(20))
    S = Image.new('RGB', (cw * cols, 100 + ch * rows), (18, 18, 18))
    S.paste(head, (0, 0))
    for i, c in enumerate(cells):
        S.paste(c, ((i % cols) * cw, 100 + (i // cols) * ch))
    p = os.path.join(OUT, 'C3_SideL_keyposes_sheet.png')
    S.save(p)
    return [p]


EXTRA_REF = [(473, 68.5, 47.0), (497, 41.6, 31.5), (498, 49.5, 21.0)]          # reference tips read on non-key frames (context only)


def traj_panel(ids, W, H, title, pad=0.22, labels=True, bg_frame=None):
    """tip path on the screen, drawn on a canvas that shows `pad` of the frame size beyond every edge."""
    PW, PH = int(W * (1 + 2 * pad)), int(H * (1 + 2 * pad))
    im = Image.new('RGB', (PW, PH), (26, 26, 30))
    ox, oy = int(W * pad), int(H * pad)
    if bg_frame:
        fr = Image.open(os.path.join(C3, 'ref', 'frames', 'f%04d.png' % bg_frame)).convert('RGB').resize((W, H), Image.LANCZOS)
        fr = Image.eval(fr, lambda v: v * 0.30)
        im.paste(fr, (ox, oy))
    d = ImageDraw.Draw(im)
    X = lambda p: (ox + p[0] / 100 * W, oy + p[1] / 100 * H)
    for g in range(0, 101, 10):
        d.line([X((g, 0)), X((g, 100))], fill=(70, 70, 70), width=1)
        d.line([X((0, g)), X((100, g))], fill=(70, 70, 70), width=1)
        d.text((X((g, 100))[0] - 8, oy + H + 4), str(g), fill=(170, 170, 170), font=KF(14))
        d.text((ox - 30, X((0, g))[1] - 9), str(g), fill=(170, 170, 170), font=KF(14))
    d.rectangle([ox, oy, ox + W, oy + H], outline=(255, 255, 255), width=3)

    def dashed(a, b, c, w=3, n=None):
        ax, ay = X(a)
        bx, by = X(b)
        n = n or max(4, int(math.hypot(bx - ax, by - ay) / 13) // 2 * 2)
        for i in range(0, n, 2):
            d.line([(ax + (bx - ax) * i / n, ay + (by - ay) * i / n), (ax + (bx - ax) * (i + 1) / n, ay + (by - ay) * (i + 1) / n)], fill=c, width=w)

    poses = [P for P in ref['poses'] if P['id'] in ids]
    RC, GC = (255, 190, 40), (60, 220, 255)
    # reference: solid between consecutive readable tips; dashed where the tip of a pose in between is outside the frame / unread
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
            if labels:
                d.text((x + 11, y - 26), P['id'], fill=RC, font=KB(17))
        elif P.get('exit'):
            x, y = X(P['exit'])
            d.rectangle([x - 8, y - 8, x + 8, y + 8], outline=RC, width=3)
            if labels:
                d.text((x + 11, y - 26), P['id'] + ' 밖', fill=RC, font=KF(16))

    # rig: solid between two tips inside the frame; towards a tip outside the frame only a dashed stub with an arrow head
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
        if labels:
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
            if labels:
                d.text((x + 10, y + 6), P['id'], fill=GC, font=KB(17))
    if len(ids) == len(ref['poses']):
        for f, x, y in EXTRA_REF:
            px_, py_ = X((x, y))
            d.ellipse([px_ - 5, py_ - 5, px_ + 5, py_ + 5], outline=(200, 200, 200), width=2)
            d.text((px_ + 8, py_ - 8), 'f%d' % f, fill=(200, 200, 200), font=KF(14))
    d.text((8, 6), title, fill=(255, 255, 255), font=KB(22))
    return im


def build_traj():
    all_ids = [P['id'] for P in ref['poses']]
    top = traj_panel(all_ids, 1600, 900, '검끝 화면 경로 — 전체 (P00→P19).  배경: 레퍼런스 f455를 어둡게 한 것(위치 참고용)', bg_frame=455)
    parts = [(['P00', 'P01', 'P02', 'P03', 'P04', 'P05'], '1타  P00–P05 (f455–468)'),
             (['P05', 'P06', 'P07', 'P08', 'P09', 'P10'], '2타  P05–P10 (f468–476)'),
             (['P10', 'P11', 'P12', 'P13', 'P14', 'P15', 'P16', 'P17', 'P18', 'P19'], '3타  P10–P19 (f476–500)')]
    small = [traj_panel(i, 500, 281, t, pad=0.22) for i, t in parts]
    head = Image.new('RGB', (top.width, 130), (40, 40, 40))
    d = ImageDraw.Draw(head)
    d.text((10, 4), '일반 3연타 — 검끝 궤적 개요 (핵심 포즈를 직선으로 이은 것. 포즈 사이 움직임은 아직 만들지 않았다)', fill=(255, 255, 255), font=KB(28))
    d.text((10, 44), '주황 = 레퍼런스: 채운 원 판독 / 빈 원 추정 / 네모 = 칼끝은 화면 밖이고 칼날이 화면을 벗어나는 지점, 점선 = 화면 밖 구간(경로 미확인).  '
           '원 둘레 네모 = ±5 %p 허용 범위', fill=(255, 190, 40), font=KF(20))
    d.text((10, 72), '하늘 = 리그(재열기한 Combo3_keyposes_v01.blend 측정): 채운 네모 = 화면 안 / 점선 화살표 = 화면 밖 칼끝 쪽(괄호는 그 포즈의 실제 좌표). '
           '양끝이 모두 화면 밖이거나 카메라 뒤(P02·P07·P15)인 구간은 선을 긋지 않았다', fill=(60, 220, 255), font=KF(20))
    d.text((10, 100), '흰 테두리 = 화면(0–100 %). 그 바깥 여백은 화면 밖 영역이다. 회색 빈 원 f473·f497·f498 = 키가 아닌 레퍼런스 프레임의 칼끝(참고).', fill=(230, 230, 230), font=KF(20))
    row = Image.new('RGB', (top.width, max(s.height for s in small)), (18, 18, 18))
    x = (top.width - sum(s.width for s in small)) // 4
    gap = x
    for s in small:
        row.paste(s, (x, 0))
        x += s.width + gap
    S = stack([head, top, row])
    p = os.path.join(OUT, 'C3_tip_trajectory.png')
    S.save(p)
    return [p]


if __name__ == '__main__':
    for p in build_fp() + build_side() + build_traj():
        print('wrote', p, Image.open(p).size)
