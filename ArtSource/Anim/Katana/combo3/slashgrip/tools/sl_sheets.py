"""Review sheets of the v03 slash-grip key poses (system Python + Pillow; reads renders and JSON, writes PNG only).

  python slashgrip/tools/sl_sheets.py      -> sheets_v03/
      SLv3_Grip_closeup_approved_vs_slash.png    (a) grip close-ups, dial 0 / 0.5 / 1, hand-fixed cameras + zoomed first-person look
      SLv3_FP_ref_v02_v03_partN.png              (b) per re-solved pose: reference | v02 | v03 with blade lines and sword-tip differences
      SLv3_SideL_v02_vs_v03.png                  (c) left side view of the same poses, v02 | v03
      SLv3_FP_overview_20poses.png               (d) all 20 poses of the v03 file, first person
      SLv3_tip_trajectory.png                    (d) sword-tip positions: reference, v02, v03

Inputs: ref/frames/fNNNN.png (910x512), slashgrip/ref_readings_v03.json, slashgrip/evidence/SL_verify.json (measured in the re-opened
v03 file; carries the v02 numbers taken from evidence/C3v2_verify.json), render_v02/Pxx_fp.png + Pxx_side.png (the v02 renders, untouched),
slashgrip/render/Pxx_fp.png + Pxx_side.png (v03, same script and settings as v02: tools/c3v2_render.py), slashgrip/render_grip/*.png.
Reference 910x512 and renders 1920x1080 are only resized to the same cell (reference 0.13 px vertical stretch); nothing is cropped,
shifted or colour-corrected.  Lines, markers and text are drawn on top.  Coordinates are percent of the frame.
"""
import os, sys, json, math
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SG = os.path.normpath(os.path.join(HERE, '..'))
C3 = os.path.normpath(os.path.join(SG, '..'))
ref = json.load(open(os.path.join(SG, 'ref_readings_v03.json'), encoding='utf-8'))
ver = json.load(open(os.path.join(SG, 'evidence', 'SL_verify.json'), encoding='utf-8'))
V = {r['id']: r for r in ver['poses']}
OUT = os.path.join(C3, 'sheets_v03')
os.makedirs(OUT, exist_ok=True)
KF = lambda s: ImageFont.truetype('C:/Windows/Fonts/malgun.ttf', s)
KB = lambda s: ImageFont.truetype('C:/Windows/Fonts/malgunbd.ttf', s)
REFLINE, V02LINE, V03LINE = (255, 150, 0), (255, 90, 200), (0, 235, 255)
COL = dict(tip=(255, 60, 60), guard=(60, 230, 60))
ST = dict(read='판독', est='추정', low='확신 낮음', off='화면 밖', none='미확인')
TOL = 5.0
RES = [r['id'] for r in ver['poses'] if r['resolved']]
POSES = {P['id']: P for P in ref['poses']}


def clip_seg(a, b):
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


def inside(p):
    return p is not None and 0 <= p[0] <= 100 and 0 <= p[1] <= 100


def cross(d, x, y, c, r=11, w=3):
    d.line([(x - r, y), (x - 3, y)], fill=c, width=w)
    d.line([(x + 3, y), (x + r, y)], fill=c, width=w)
    d.line([(x, y - r), (x, y - 3)], fill=c, width=w)
    d.line([(x, y + 3), (x, y + r)], fill=c, width=w)


def ring(d, x, y, c, r=9, w=3):
    d.ellipse([x - r, y - r, x + r, y + r], outline=c, width=w)


def fmt(p):
    return '(%.1f, %.1f)' % (p[0], p[1])


def fd(p):
    return '(%+.1f, %+.1f)' % (p[0], p[1])


def verdict(dd):
    return abs(dd[0]) <= TOL and abs(dd[1]) <= TOL


def label(d, xy, text, font, fg=(255, 255, 0), bg=(0, 0, 0)):
    bb = d.textbbox(xy, text, font=font)
    d.rectangle([bb[0] - 4, bb[1] - 3, bb[2] + 4, bb[3] + 3], fill=bg)
    d.text(xy, text, fill=fg, font=font)


# ------------------------------------------------------------------------------------------------ (b) first person: reference | v02 | v03
def fp_row(pid, CW=960, CH=540, CAP=176):
    P, r = POSES[pid], V[pid]
    o = r['v02']
    a = Image.open(os.path.join(C3, 'ref', 'frames', 'f%04d.png' % P['src_frame'])).convert('RGB').resize((CW, CH), Image.LANCZOS)
    b = Image.open(os.path.join(C3, 'render_v02', pid + '_fp.png')).convert('RGB').resize((CW, CH), Image.LANCZOS)
    c = Image.open(os.path.join(SG, 'render', pid + '_fp.png')).convert('RGB').resize((CW, CH), Image.LANCZOS)
    da, db, dc = ImageDraw.Draw(a), ImageDraw.Draw(b), ImageDraw.Draw(c)
    bl = r['blade']
    if bl and bl.get('ref_from'):
        for d, w in ((da, 4), (db, 2), (dc, 2)):
            line_pct(d, bl['ref_from'], bl['ref_to'], REFLINE, w, CW, CH)
    if o.get('guard') and o.get('tip'):
        line_pct(db, o['guard'][:2], o['tip'][:2], V02LINE, 4, CW, CH)
    if bl and bl.get('rig_from'):
        line_pct(dc, bl['rig_from'], bl['rig_to'], V03LINE, 4, CW, CH)
    for k in ('guard', 'tip'):
        v = P.get(k)
        if v and v[0] is not None and inside(v):
            for d in (da, db, dc):
                cross(d, v[0] / 100 * CW, v[1] / 100 * CH, COL[k], r=11 if v[2] == 'read' else 7, w=3 if v[2] == 'read' else 2)
        s2, s3 = o.get(k), r['screen'].get(k)
        if s2 and inside(s2):
            ring(db, s2[0] / 100 * CW, s2[1] / 100 * CH, COL[k])
        if s3 and inside(s3):
            ring(dc, s3[0] / 100 * CW, s3[1] / 100 * CH, COL[k])
    label(da, (6, 4), '레퍼런스 f%d' % P['src_frame'], KB(20))
    label(db, (6, 4), 'v02 (승인 파지)', KB(20))
    label(dc, (6, 4), 'v03 (SLASH GRIP %.2f)' % r['dial'], KB(20))
    cap = Image.new('RGB', (CW * 3, CAP), (18, 18, 18))
    d = ImageDraw.Draw(cap)
    d.text((10, 4), '%s  %s   |  레퍼런스 f%d → 씬 프레임 %d   [%s]' % (pid, P['label'], P['ref_frame'], P['scene_frame'], P['phase']), fill=(255, 255, 255), font=KB(24))
    y = 40
    f = KF(20)
    if bl and bl.get('ref_angle') is not None:
        t = '칼날 선 화면 각도  레퍼런스 %+.0f°   v02 %s (차이 %s)   v03 %+.0f° (차이 %+.1f°)' % (
            bl['ref_angle'], '—' if o.get('blade_angle') is None else '%+.0f°' % o['blade_angle'], '—' if o.get('blade_angle_diff') is None else '%+.1f°' % o['blade_angle_diff'],
            bl['rig_angle'], bl['angle_diff'])
        d.text((10, y), t, fill=(230, 230, 230), font=f)
        t2 = '화면상 칼날 길이(리그/레퍼런스)  v02 %s → v03 %s' % ('—' if not o.get('length_ratio') else '%.2f' % o['length_ratio'], '—' if not bl.get('length_ratio') else '%.2f' % bl['length_ratio'])
        d.text((CW * 3 // 2 + 200, y), t2, fill=(230, 230, 230), font=f)
        y += 27
    gd = r['diff'].get('guard')
    td = r['diff'].get('tip')
    if gd:
        d.text((10, y), '가드  레퍼런스 %s   v02 차이 %s   v03 %s 차이 %s %%p' % (fmt(gd['ref']), '—' if not o.get('guard_d') else fd(o['guard_d']), fmt(gd['rig']), fd(gd['d'])), fill=(120, 240, 120), font=f)
        y += 27
    if td:
        ok3 = verdict(td['d'])
        ok2 = o.get('tip_d') and verdict(o['tip_d'])
        d.text((10, y), '검끝  레퍼런스 %s (%s)   v02 %s 차이 %s → %s' % (fmt(td['ref']), ST[td['status']], '—' if not o.get('tip') else fmt(o['tip']), '—' if not o.get('tip_d') else fd(o['tip_d']),
                                                                  '±5 %p 안' if ok2 else '±5 %p 밖'), fill=(255, 130, 130), font=f)
        d.text((CW * 3 // 2 + 200, y), 'v03 %s 차이 %s %%p → %s' % (fmt(td['rig']), fd(td['d']), '±5 %p 안' if ok3 else '±5 %p 밖'), fill=(90, 230, 90) if ok3 else (255, 110, 110), font=KB(21))
        y += 27
    a2, a3 = o['angles'], r['angles']
    t = '손목(아래팔 회전/굴곡/편위) v02 %+.0f/%+.0f/%+.0f → v03 %+.0f/%+.0f/%+.0f°   팔꿈치 굴곡 %.0f → %.0f°   칼날–아래팔 각 %.0f → %.0f°   손 회전 %.0f°, 손목 이동 %.0f mm' % (
        a2['twist'], a2['flex'], a2['dev'], a3['twist'], a3['flex'], a3['dev'], a2['elbow'], a3['elbow'], o['blade_fore_deg'], r['blade_fore_deg'], o['hand_turn_deg'], o['wrist_move_mm'])
    d.text((10, y), t, fill=(200, 200, 200), font=f)
    y += 27
    es = r.get('edge_side')
    t = '옆면 노출(0 가는 선, 1 옆면) v02 %.2f → v03 %.2f%s' % (o['flat_visibility'], r['flat_visibility'], '' if not P.get('look') else '  [레퍼런스: %s]' % ('가는 선' if P['look'] == 'thin' else '옆면'))
    if es and es.get('angle_diff') is not None:
        t += '    날 쪽 차이 v02 %s → v03 %+.0f°' % ('—' if o.get('edge_side_diff') is None else '%+.0f°' % o['edge_side_diff'], es['angle_diff'])
    d.text((10, y), t, fill=(200, 200, 200), font=f)
    row = Image.new('RGB', (CW * 3, CH + CAP), (0, 0, 0))
    row.paste(a, (0, 0))
    row.paste(b, (CW, 0))
    row.paste(c, (CW * 2, 0))
    row.paste(cap, (0, CH))
    return row


def stack(rows, title, sub=None, bg=(0, 0, 0)):
    W = max(r.width for r in rows)
    th = 46 + (30 if sub else 0)
    sheet = Image.new('RGB', (W, th + sum(r.height for r in rows) + 6 * len(rows)), bg)
    d = ImageDraw.Draw(sheet)
    d.text((10, 6), title, fill=(255, 255, 255), font=KB(28))
    if sub:
        d.text((10, 42), sub, fill=(220, 220, 220), font=KF(19))
    y = th
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height + 6
    return sheet


def sheet_fp():
    sub = '주황 = 레퍼런스 칼날 선(가드→검끝 판독), 분홍 = v02 리그, 하늘 = v03 리그.  십자 = 레퍼런스 판독점(초록 가드, 빨강 검끝), 원 = 리그의 같은 점.  렌더는 파일의 CAM_FP_Fixed_VFOV60 그대로(자르기·보정 없음)'
    n = 3
    parts = [RES[i:i + n] for i in range(0, len(RES), n)]
    for i, ids in enumerate(parts):
        s = stack([fp_row(p) for p in ids], '일반 3연타 v03 베기용 파지 — 1인칭 비교 %d/%d: 레퍼런스 | v02 | v03' % (i + 1, len(parts)), sub)
        s.save(os.path.join(OUT, 'SLv3_FP_ref_v02_v03_part%d.png' % (i + 1)))
        print('sheet', 'SLv3_FP_ref_v02_v03_part%d.png' % (i + 1), s.size)


# ------------------------------------------------------------------------------------------------ (c) left side: v02 | v03
def sheet_side(CW=800, CH=600):
    rows = []
    for pid in RES:
        P, r = POSES[pid], V[pid]
        a = Image.open(os.path.join(C3, 'render_v02', pid + '_side.png')).convert('RGB').resize((CW, CH), Image.LANCZOS)
        b = Image.open(os.path.join(SG, 'render', pid + '_side.png')).convert('RGB').resize((CW, CH), Image.LANCZOS)
        da, db = ImageDraw.Draw(a), ImageDraw.Draw(b)
        o = r['v02']
        label(da, (6, 4), '%s v02 (승인 파지)' % pid, KB(20))
        label(db, (6, 4), '%s v03 (SLASH GRIP %.2f)' % (pid, r['dial']), KB(20))
        label(da, (6, CH - 60), '칼날 방향: 전방에서 오른쪽 %+.0f°, 위 %+.0f°' % (o['chord_heading_deg'], o['chord_elev_deg']), KF(18), fg=(255, 255, 255))
        label(da, (6, CH - 32), '칼날–아래팔 %.0f°  손목 %+.0f/%+.0f/%+.0f°' % (o['blade_fore_deg'], o['angles']['twist'], o['angles']['flex'], o['angles']['dev']), KF(18), fg=(255, 255, 255))
        label(db, (6, CH - 60), '칼날 방향: 전방에서 오른쪽 %+.0f°, 위 %+.0f°  (v02에서 %.0f° 돌았다)' % (r['chord_heading_deg'], r['chord_elev_deg'], o['blade_3d_turn_deg']), KF(18), fg=(255, 255, 255))
        label(db, (6, CH - 32), '칼날–아래팔 %.0f°  손목 %+.0f/%+.0f/%+.0f°' % (r['blade_fore_deg'], r['angles']['twist'], r['angles']['flex'], r['angles']['dev']), KF(18), fg=(255, 255, 255))
        row = Image.new('RGB', (CW * 2 + 6, CH), (0, 0, 0))
        row.paste(a, (0, 0))
        row.paste(b, (CW + 6, 0))
        rows.append(row)
    # two poses per sheet row
    pairs = []
    for i in range(0, len(rows), 2):
        rr = rows[i:i + 2]
        p = Image.new('RGB', (sum(x.width for x in rr) + 12 * (len(rr) - 1), CH), (40, 40, 40))
        x = 0
        for q in rr:
            p.paste(q, (x, 0))
            x += q.width + 12
        pairs.append(p)
    s = stack(pairs, '일반 3연타 v03 베기용 파지 — 좌측 측면(정사영) 비교: v02 | v03',
              '캐릭터 왼쪽(-X)에서 +X를 봄: 화면 왼쪽이 전방(+Y), 위가 +Z. 전 포즈 같은 프레이밍(tools/c3v2_render.py의 측면 카메라, v02와 같은 설정). 손목 = 아래팔 회전/굴곡/편위')
    s.save(os.path.join(OUT, 'SLv3_SideL_v02_vs_v03.png'))
    print('sheet SLv3_SideL_v02_vs_v03.png', s.size)


# ------------------------------------------------------------------------------------------------ (d) overview + trajectory
def sheet_overview(CW=768, CH=432):
    cells = []
    for P in ref['poses']:
        r = V[P['id']]
        im = Image.open(os.path.join(SG, 'render', P['id'] + '_fp.png')).convert('RGB').resize((CW, CH), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        bl = r['blade']
        if bl and bl.get('ref_from'):
            line_pct(d, bl['ref_from'], bl['ref_to'], REFLINE, 2, CW, CH)
        td = r['diff'].get('tip')
        t = '%s f%d  %s' % (P['id'], P['scene_frame'], P['label'])
        label(d, (5, 3), t, KB(17))
        t2 = 'SLASH GRIP %.2f%s' % (r['dial'], '  (v03에서 다시 풂)' if r['resolved'] else '  (v02 그대로)')
        label(d, (5, 28), t2, KF(16), fg=(0, 235, 255) if r['resolved'] else (190, 190, 190))
        if td:
            ok = verdict(td['d'])
            label(d, (5, CH - 26), '검끝 차이 %s %%p → %s' % (fd(td['d']), '±5 안' if ok else '±5 밖'), KF(16), fg=(90, 230, 90) if ok else (255, 110, 110))
        else:
            label(d, (5, CH - 26), '검끝 비교 불가(레퍼런스 %s)' % ST.get(P['tip'][2], P['tip'][2]), KF(16), fg=(190, 190, 190))
        cells.append(im)
    cols = 4
    rows = []
    for i in range(0, len(cells), cols):
        rr = cells[i:i + cols]
        p = Image.new('RGB', (CW * cols + 4 * (cols - 1), CH), (0, 0, 0))
        for j, q in enumerate(rr):
            p.paste(q, (j * (CW + 4), 0))
        rows.append(p)
    s = stack(rows, '일반 3연타 v03 베기용 파지 — 전체 20개 포즈 1인칭 개요 (Combo3_keyposes_v03_slashgrip.blend, CAM_FP_Fixed_VFOV60)',
              '주황 선 = 레퍼런스 칼날 선. 포즈 사이 움직임은 만들지 않았다(정지 포즈). 하늘색 표시 = 베기용 파지로 다시 푼 포즈')
    s.save(os.path.join(OUT, 'SLv3_FP_overview_20poses.png'))
    print('sheet SLv3_FP_overview_20poses.png', s.size)


def sheet_traj(W=1600, H=900, pad=0.3):
    im = Image.new('RGB', (int(W * (1 + 2 * pad)), int(H * (1 + 2 * pad)) + 150), (24, 24, 24))
    d = ImageDraw.Draw(im)
    ox, oy = int(W * pad), int(H * pad) + 150

    def xy(p):
        return ox + p[0] / 100 * W, oy + p[1] / 100 * H

    d.rectangle([ox, oy, ox + W, oy + H], outline=(255, 255, 255), width=2)
    for g in range(10, 100, 10):
        d.line([xy((g, 0)), xy((g, 100))], fill=(50, 50, 50))
        d.line([xy((0, g)), xy((100, g))], fill=(50, 50, 50))
    lo, hi = -pad * 100 * 0.95, 100 + pad * 100 * 0.95

    def clampp(p):
        return (min(hi, max(lo, p[0])), min(hi, max(lo, p[1])))

    prev = {}
    for P in ref['poses']:
        r = V[P['id']]
        o = r['v02']
        t = P.get('tip')
        pts = dict(ref=(t[:2] if t and t[0] is not None else None), v02=(o['tip'][:2] if o.get('tip') else None), v03=(r['screen']['tip'][:2] if r['screen'].get('tip') else None))
        for k, col in (('ref', REFLINE), ('v02', V02LINE), ('v03', V03LINE)):
            p = pts[k]
            if p is not None and prev.get(k) is not None:
                d.line([xy(clampp(prev[k])), xy(clampp(p))], fill=tuple(int(c * 0.55) for c in col), width=2)
            prev[k] = p
        if pts['ref'] is not None:
            x, y = xy(pts['ref'])
            d.rectangle([x - TOL / 100 * W, y - TOL / 100 * H, x + TOL / 100 * W, y + TOL / 100 * H], outline=(120, 80, 0), width=1)
            if t[2] == 'read':
                d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=REFLINE)
            else:
                d.ellipse([x - 8, y - 8, x + 8, y + 8], outline=REFLINE, width=3)
            d.text((x + 10, y - 24), P['id'], fill=REFLINE, font=KB(17))
        for k, col, off in (('v02', V02LINE, (10, 4)), ('v03', V03LINE, (10, -8))):
            p = pts[k]
            if p is None:
                continue
            q = clampp(p)
            x, y = xy(q)
            outside = q != tuple(p)
            if k == 'v03' and not r['resolved']:
                d.rectangle([x - 4, y - 4, x + 4, y + 4], outline=col, width=1)
                continue
            if k == 'v02' and not r['resolved']:
                d.rectangle([x - 6, y - 6, x + 6, y + 6], fill=(150, 150, 150))
                d.text((x + off[0], y + off[1]), P['id'], fill=(170, 170, 170), font=KF(15))
                continue
            d.rectangle([x - 7, y - 7, x + 7, y + 7], fill=col if not outside else None, outline=col, width=3)
            d.text((x + off[0], y + off[1]), '%s %s%s' % (P['id'], k, ' →화면 밖 %s' % fmt(p) if outside else ''), fill=col, font=KF(15))
    d.text((10, 4), '일반 3연타 — 검끝 위치: 레퍼런스 / v02 / v03 (핵심 포즈를 직선으로 이은 것. 포즈 사이 움직임은 만들지 않았다)', fill=(255, 255, 255), font=KB(26))
    d.text((10, 42), '주황 원 = 레퍼런스(채움 판독 / 빈 원 추정·확신 낮음), 주황 네모 테두리 = ±5 %p.  분홍 = v02, 하늘 = v03 (다시 푼 포즈만 색 표시; 회색 네모 = v02와 같은 포즈).', fill=(230, 230, 230), font=KF(19))
    d.text((10, 70), '흰 테두리 = 화면(0–100 %). 바깥 여백은 화면 밖(여백 끝에 붙여 그리고 실제 좌표를 적음). 측정: 다시 연 v03 파일(slashgrip/evidence/SL_verify.json), v02 값은 evidence/C3v2_verify.json.', fill=(230, 230, 230), font=KF(19))
    ins = [p for p in RES if V[p]['tip_within_5']]
    outs = [p for p in RES if V[p]['tip_within_5'] is False]
    d.text((10, 98), '다시 푼 포즈의 검끝 ±5 %%p: 안 %s / 밖 %s' % (', '.join(ins) or '없음', ', '.join(outs) or '없음'), fill=(90, 230, 90), font=KB(20))
    im.save(os.path.join(OUT, 'SLv3_tip_trajectory.png'))
    print('sheet SLv3_tip_trajectory.png', im.size)


# ------------------------------------------------------------------------------------------------ (a) grip close-ups
def sheet_grip(S_=700):
    gd = os.path.join(SG, 'render_grip')
    info = json.load(open(os.path.join(SG, 'evidence', 'SL_sweep_frame0.json'), encoding='utf-8'))
    byd = {round(r['dial'], 2): r for r in info['rows']}
    views = [('dorsal', '손등 쪽'), ('palm', '손바닥 쪽'), ('thumb', '엄지 쪽'), ('ulnar', '새끼손가락 쪽'), ('fpzoom', '1인칭 눈 위치에서 확대')]
    states = [('d000', 0.0, '승인 파지 (SLASH GRIP 0)'), ('d050', 0.5, '중간 (SLASH GRIP 0.5)'), ('d100', 1.0, '베기용 파지 (SLASH GRIP 1)')]
    rows = []
    for pre, dv, name in states:
        r = byd[dv]
        row = Image.new('RGB', (S_ * len(views) + 4 * (len(views) - 1), S_ + 64), (18, 18, 18))
        d = ImageDraw.Draw(row)
        for j, (v, vn) in enumerate(views):
            im = Image.open(os.path.join(gd, '%s_%s.png' % (pre, v))).convert('RGB').resize((S_, S_), Image.LANCZOS)
            dd = ImageDraw.Draw(im)
            label(dd, (6, 4), '%s — %s' % (name, vn), KB(19))
            row.paste(im, (j * (S_ + 4), 0))
        ph = r['phalanx_mm']
        t = '자루–손가락 축 %.1f° (칼날 현 %.1f°)   가드 위치(손 좌표 mm) %s   손–검 삼각형 교차 %d, 손 자기교차 %d   손→검 최소 %.2f mm, 가드까지 %.1f mm   0.5 mm 안 근접 면적 %.0f mm²' % (
            r['handle_vs_finger_axis_deg'], r['chord_vs_finger_axis_deg'], r['guard_in_hand_mm'], r['hand_vs_katana_tri_pairs'], r['self_tri_pairs'], r['min_sd_hand_to_katana_mm'], r['guard_min_mm'],
            r['contact_area_total_mm2'])
        d.text((8, S_ + 4), t, fill=(230, 230, 230), font=KF(18))
        t = '마디별 간격 mm (첫/가운데/끝): ' + '   '.join('%s %s' % (kn, '/'.join('%.1f' % ph[b] for b in ph if b.startswith(en))) for kn, en in (('검지', 'Index'), ('중지', 'Middle'), ('약지', 'Ring'), ('소지', 'Pinky'), ('엄지', 'Thumb')))
        d.text((8, S_ + 32), t + '   손바닥 %.2f' % r['palm_mm'], fill=(200, 200, 200), font=KF(18))
        rows.append(row)
    s = stack(rows, '베기용 파지 클로즈업 — 승인 파지 / 중간 / 베기용 파지 (Combo3_keyposes_v03_slashgrip.blend, 대기 자세의 팔, 다이얼만 바꿈)',
              '손에 고정한 정사영 카메라(0.26 m 폭)라 손은 같은 자리에 있고 검과 손가락만 바뀐다. 마지막 칸은 1인칭 눈 위치의 확대 카메라(파일 카메라가 아님). Cycles 48 spp. 수치는 같은 상태를 다시 연 파일에서 잰 값')
    s.save(os.path.join(OUT, 'SLv3_Grip_closeup_approved_vs_slash.png'))
    print('sheet SLv3_Grip_closeup_approved_vs_slash.png', s.size)


if __name__ == '__main__':
    which = sys.argv[1:] or ['fp', 'side', 'overview', 'traj', 'grip']
    if 'fp' in which:
        sheet_fp()
    if 'side' in which:
        sheet_side()
    if 'overview' in which:
        sheet_overview()
    if 'traj' in which:
        sheet_traj()
    if 'grip' in which:
        sheet_grip()
