"""Review sheets of v13 recovery actions (system Python + Pillow; reads renders and JSON, writes PNG only).   python v13/tools/v13_sheets.py

  V13_a_recover_after1.png   Combo3_Recover_After1: P05 -> R1a -> R1b -> R1c -> P19; rows: reference V1 frames | first person | left side
  V13_b_recover_after2.png   Combo3_Recover_After2: P10 -> R2a -> R2b -> R2c -> P19; same rows
  V13_c_recover_changes.png  per segment: frames, hand / upper arm / forearm turn, forearm twist (pronation-supination) before -> after,
                             SLASH GRIP dial and arm stretch before -> after, for both recovery actions and (for comparison) the 3-hit return
Renders: v13/render/R1, v13/render/R2 (Combo3_keyposes_v13.blend, recovery action assigned in memory; Cycles, settings of all earlier renders).
Reference frames: v13/ref_frames (C:/dev/Cyber/attack_katana, 30 fps frame numbers, extracted by v13/tools/v13_ref_frames.py).
Numbers: v13/evidence/V13_verify_recover1.json, V13_verify_recover2.json, V13_verify_combo3.json.
"""
import os, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
V13 = os.path.normpath(os.path.join(HERE, '..'))
C3 = os.path.normpath(os.path.join(V13, '..'))
OUT = os.path.join(C3, 'sheets_v13')
os.makedirs(OUT, exist_ok=True)
J = lambda p: json.load(open(p, encoding='utf-8'))
KF = lambda s: ImageFont.truetype('C:/Windows/Fonts/malgun.ttf', s)
KB = lambda s: ImageFont.truetype('C:/Windows/Fonts/malgunbd.ttf', s)
EYE = np.array([0.0, 0.0, 1.6])
LINE = (0, 235, 255)


def sg(x):
    return '%+.0f' % x


def label(d, xy, text, font, fg=(255, 255, 0), bg=(0, 0, 0)):
    bb = d.textbbox(xy, text, font=font)
    d.rectangle([bb[0] - 4, bb[1] - 3, bb[2] + 4, bb[3] + 3], fill=bg)
    d.text(xy, text, fill=fg, font=font)


def px_side(p, W, H):
    return (W / 2.0 - (p[1] - 0.375) / 2.0 * W, H / 2.0 - (p[2] - 1.72) / 2.0 * W)


def strip(n, title, fn):
    V = J(os.path.join(V13, 'evidence', 'V13_verify_recover%d.json' % n))
    table = J(os.path.join(V13, 'table_R%d.json' % n))['poses']
    rows = {r['id']: r for r in V['default']['poses']}
    cont = {c['pair']: c for c in V['default']['continuity']}
    CW, CHF, CHS, CHR, CAP = 600, 338, 450, 338, 150
    W = CW * len(table) + 4 * (len(table) - 1)
    sh = Image.new('RGB', (W, 120 + CHR + 30 + CHF + 4 + CHS + CAP), (18, 18, 18))
    d = ImageDraw.Draw(sh)
    d.text((10, 6), title, fill=(255, 255, 255), font=KB(26))
    d.text((10, 44), '윗줄 = 레퍼런스 V1(attack_katana, 30fps) 해당 프레임, 가운데 = 1인칭 CAM_FP_Fixed_VFOV60, 아래 = 좌측 측면 정사영(그림 왼쪽 = 전방). 모두 실제 렌더/영상 프레임.',
           fill=(230, 230, 230), font=KF(17))
    d.text((10, 72), '칸 아래: 액션 안 프레임, 다이얼(베기용 파지 0 = 승인 파지), 팔 길이 배율, 손목(아래팔 회전/굴곡/편위)과 한계 여유. 주황 = 다음 포즈까지 변화량. 하늘색 선(측면) = 가드→검끝.', fill=(200, 200, 200), font=KF(17))
    y0 = 120
    for i, P in enumerate(table):
        X = i * (CW + 4)
        r = rows[P['id']]
        ref = P.get('ref_v1')
        if ref:
            f = int(ref.split('f')[-1])
            im = Image.open(os.path.join(V13, 'ref_frames', 'f%04d.png' % f)).convert('RGB').resize((CW, CHR), Image.LANCZOS)
            di = ImageDraw.Draw(im)
            label(di, (5, CHR - 30), '레퍼런스 %s (%.2fs)' % (ref, f / 30.0), KB(17), fg=(255, 220, 120))
            sh.paste(im, (X, y0))
        im = Image.open(os.path.join(V13, 'render', 'R%d' % n, '%s_fp.png' % P['id'])).convert('RGB').resize((CW, CHF), Image.LANCZOS)
        di = ImageDraw.Draw(im)
        label(di, (5, 3), '%s  f%d' % (P['id'], P['scene_frame']), KB(20), fg=(255, 255, 0) if P.get('file_frame') is None else (255, 255, 255))
        sh.paste(im, (X, y0 + CHR + 30))
        im = Image.open(os.path.join(V13, 'render', 'R%d' % n, '%s_side.png' % P['id'])).convert('RGB').resize((CW, CHS), Image.LANCZOS)
        di = ImageDraw.Draw(im)
        di.line([px_side(r['world']['guard'], CW, CHS), px_side(r['world']['tip'], CW, CHS)], fill=LINE, width=2)
        label(di, (5, 3), '%s 측면' % P['id'], KB(18))
        sh.paste(im, (X, y0 + CHR + 30 + CHF + 4))
        d.text((X + 6, y0 + CHR + 4), P['label'][:40], fill=(255, 255, 0) if P.get('file_frame') is None else (200, 200, 200), font=KF(16))
        yc = y0 + CHR + 30 + CHF + 4 + CHS + 6
        a = r['angles']
        d.text((X + 6, yc), 'f%d · 다이얼 %.2f · 팔 %.2f' % (P['scene_frame'], r['dial'], r['stretch']), fill=(120, 255, 160), font=KB(17))
        d.text((X + 6, yc + 26), '손목 %s/%s/%s° · 여유 %.1f° · 팔꿈치 %.0f°' % (sg(a['twist']), sg(a['flex']), sg(a['dev']), r['min_margin'], a['elbow']), fill=(220, 220, 220), font=KF(16))
        if i + 1 < len(table):
            c = cont['%s→%s' % (P['id'], table[i + 1]['id'])]
            d.text((X + 6, yc + 54), '→ %s (%d프레임): 손 %.0f° · 위팔 %.0f° · 아래팔 %.0f°' % (table[i + 1]['id'], c['frames'], c['hand_turn'], c['upper_turn'], c['fore_turn']), fill=(255, 200, 120), font=KF(16))
            d.text((X + 6, yc + 80), '아래팔 회전각 %s→%s · 다이얼 %.2f→%.2f · 팔 %.2f→%.2f' % (sg(c['twist'][0]), sg(c['twist'][1]), c['dial'][0], c['dial'][1], c['stretch'][0], c['stretch'][1]),
                   fill=(255, 200, 120), font=KF(16))
    sh.save(os.path.join(OUT, fn))
    print('sheet', fn, sh.size)


def changes():
    sets = [('복귀 1: Combo3_Recover_After1 (1타 후)', J(os.path.join(V13, 'evidence', 'V13_verify_recover1.json'))['default']['continuity']),
            ('복귀 2: Combo3_Recover_After2 (2타 후)', J(os.path.join(V13, 'evidence', 'V13_verify_recover2.json'))['default']['continuity']),
            ('비교: 3타 후 복귀 (Combo3_KeyPoses_v12, P15→P19)', [c for c in J(os.path.join(V13, 'evidence', 'V13_verify_combo3.json'))['default']['continuity']
                                                            if c['pair'] in ('P15→P16', 'P16→P17', 'P17→P18', 'P18→P19')])]
    cols = ['구간', '프레임', '손 회전', '손/프레임', '위팔', '아래팔', '아래팔 회전각', '다이얼', '팔 길이 배율']
    xs = [10, 230, 330, 450, 580, 680, 790, 1010, 1220]
    rowh = 34
    H = 100 + sum(60 + rowh * (len(c) + 1) for _, c in sets)
    sh = Image.new('RGB', (1440, H), (18, 18, 18))
    d = ImageDraw.Draw(sh)
    d.text((10, 6), '복귀 동작 구간별 변화량 (v13 파일에서 측정)', fill=(255, 255, 255), font=KB(26))
    d.text((10, 46), '손·위팔·아래팔 회전 = 앞뒤 포즈 사이 3D 회전각. 아래팔 회전각 = 회내(-)/회외(+), 부호가 바뀌지 않으면 손목 반전 없음.', fill=(220, 220, 220), font=KF(17))
    y = 90
    for title, cont in sets:
        d.text((10, y), title, fill=(255, 255, 0), font=KB(21))
        y += 34
        for x, c in zip(xs, cols):
            d.text((x, y), c, fill=(150, 200, 255), font=KB(17))
        y += rowh
        for c in cont:
            vals = [c['pair'], '%d' % c['frames'], '%.0f°' % c['hand_turn'], '%.0f°' % (c['hand_turn'] / c['frames']), '%.0f°' % c['upper_turn'], '%.0f°' % c['fore_turn'],
                    '%s° → %s°' % (sg(c['twist'][0]), sg(c['twist'][1])), '%.2f → %.2f' % tuple(c['dial']), '%.2f → %.2f' % tuple(c['stretch'])]
            for x, v in zip(xs, vals):
                d.text((x, y), v, fill=(230, 230, 230), font=KF(17))
            y += rowh
        y += 26
    sh.save(os.path.join(OUT, 'V13_c_recover_changes.png'))
    print('sheet V13_c_recover_changes.png', sh.size)


if __name__ == '__main__':
    strip(1, '복귀 1 - 1타 후 대기로: Combo3_Recover_After1 (P05 f0 → R1a f7 → R1b f9 → R1c f10 → P19 f12, 30fps)', 'V13_a_recover_after1.png')
    strip(2, '복귀 2 - 2타 후 대기로: Combo3_Recover_After2 (P10 f0 → R2a f7 → R2b f8 → R2c f9 → P19 f11, 30fps)', 'V13_b_recover_after2.png')
    changes()
