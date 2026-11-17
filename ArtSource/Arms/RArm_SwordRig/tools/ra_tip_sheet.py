"""Before / after sheet of the normal-preset tip adjustment (system Python + Pillow + numpy).

  python tools/ra_tip_sheet.py            (run from ArtSource/Arms/RArm_SwordRig, after the renders and both measurements)

Inputs  evidence/v02_tip/render/RA_FP_<pose>_... .png (ra_render.py, FP camera, same settings for v01 and v02),
        evidence/v02_tip/render/wb_v01, wb_v02 (ra_render.py WB with tools/ra_tip_render_jobs_wb.txt) and
        evidence/v02_tip/RA_tip_measure_{before,after}.json (ra_tip_verify.py).
The two renders are pasted unscaled and unedited; the centre line, the tip line and the text are overlays.  The tip
percentage printed is the projection of the katana tip vertex through the saved camera; the tip is also located in
each rendered image (topmost pixel that differs from the plain backdrop) and both are written to the report.
Outputs evidence/v02_tip/RA_FP_normal_tip_before_after_sheet.png, ..._half.png (same sheet at 50 %),
        RA_FP_normal_{BEFORE_v01,AFTER_v02}_annotated.png, RA_FP_normal_before_after_overlay.png (50/50 blend, diagnostic),
        RA_tip_render_compare.txt, RA_Tip_{wrist,world_orthos,transitions}_before_after_sheet.png

Whole sequence (from ArtSource/Arms/RArm_SwordRig, B = blender -b --factory-startup --disable-autoexec):
  B RArm_SwordRig_v01.blend --python tools/ra_tip_design.py [-- write 0.54 wrist 0]     -> work/tip_design.json
  B RArm_SwordRig_v01.blend --python tools/ra_tip_verify.py -- before
  B RArm_SwordRig_v01.blend --python tools/ra_render.py -- evidence/v02_tip/render CY 100 view=fp,pose=normal,name=RA_FP_normal_BEFORE_v01 ...
  B RArm_SwordRig_v01.blend --python tools/ra_tip_build.py                              -> RArm_SwordRig_v02.blend
  B RArm_SwordRig_v02.blend --python tools/ra_tip_verify.py -- after
  B RArm_SwordRig_v02.blend --python tools/ra_render.py -- evidence/v02_tip/render CY 100 view=fp,pose=normal,name=RA_FP_normal_AFTER_v02 ...
  B RArm_SwordRig_v0N.blend --python tools/ra_render.py -- evidence/v02_tip/render/wb_v0N WB 100 @tools/ra_tip_render_jobs_wb.txt
  python tools/ra_tip_sheet.py
"""
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from ra_sheet import sheet

E = 'evidence/v02_tip/'
R = E + 'render/'
W, H = 1920, 1080
CENTER, TIP, TXT = (0, 220, 255), (255, 210, 0), (255, 255, 255)


def font(size):
    for name in ('malgun.ttf', 'arial.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def tip_in_image(im):
    """topmost pixel of the blade against the plain backdrop: (x, y) px, x = mean of the differing pixels in that row."""
    a = np.asarray(im.convert('RGB')).astype(np.int16)
    for y in range(a.shape[0] // 2):
        row = a[y]
        d = np.abs(row - np.median(row, axis=0)).max(axis=1)
        xs = np.nonzero(d > 14)[0]
        if len(xs):
            return float(xs.mean()) + 0.5, y + 0.5
    return None


def dashed(d, x, y0, y1, col, dash=14, gap=10, width=2):
    y = y0
    while y < y1:
        d.line([(x, y), (x, min(y + dash, y1))], fill=col, width=width)
        y += dash + gap


def label(d, xy, text, col, size=30, anchor='la'):
    f = font(size)
    box = d.textbbox(xy, text, font=f, anchor=anchor)
    d.rectangle((box[0] - 8, box[1] - 5, box[2] + 8, box[3] + 5), fill=(0, 0, 0))
    d.text(xy, text, fill=col, font=f, anchor=anchor)


def annotate(im, tip_x, tip_y):
    """overlays only: centre line, tip line, numbers."""
    im = im.convert('RGB').copy()
    d = ImageDraw.Draw(im)
    dashed(d, W / 2, 0, H, CENTER)
    tx, ty = tip_x * W, tip_y * H
    dashed(d, tx, ty + 14, H, TIP, dash=5, gap=9)
    d.ellipse((tx - 11, ty - 11, tx + 11, ty + 11), outline=TIP, width=3)
    label(d, (W / 2 + 14, H - 52), '화면 중심 50 %', CENTER)
    right = tx > W / 2
    label(d, (tx + (24 if right else -24), ty + 26), '칼끝 x = %.1f %%  (중심에서 %s %.1f %%p, %.0f px)' % (
        tip_x * 100, '오른쪽' if right else '왼쪽', abs(tip_x - 0.5) * 100, tx), TIP, anchor='la' if right else 'ra')
    return im


def main():
    B = json.load(open(E + 'RA_tip_measure_before.json'))
    A = json.load(open(E + 'RA_tip_measure_after.json'))
    before, after = Image.open(R + 'RA_FP_normal_BEFORE_v01.png'), Image.open(R + 'RA_FP_normal_AFTER_v02.png')
    assert before.size == after.size == (W, H), (before.size, after.size)
    tb, ta = B['presets']['normal']['tip_screen'], A['presets']['normal']['tip_screen']
    rep = ['normal preset, FP camera %s, %dx%d' % (A['camera']['name'], W, H)]
    for tag, im, t in (('BEFORE v01', before, tb), ('AFTER  v02', after, ta)):
        px = tip_in_image(im)
        rep.append('%s  tip projected through the camera: x %.2f %% (%.1f px), y %.2f %% (%.1f px) | tip found in the render: x %.2f %% '
                   '(%.1f px), y %.1f px | difference %.1f px' % (tag, t[0] * 100, t[0] * W, t[1] * 100, t[1] * H, px[0] / W * 100, px[0], px[1],
                                                                 abs(px[0] - t[0] * W)))
    ab, aa = annotate(before, tb[0], tb[1]), annotate(after, ta[0], ta[1])
    ab.save(E + 'RA_FP_normal_BEFORE_v01_annotated.png')
    aa.save(E + 'RA_FP_normal_AFTER_v02_annotated.png')

    gap, top, bottom = 24, 150, 96
    s = Image.new('RGB', (2 * W + gap, H + top + bottom), (14, 14, 14))
    d = ImageDraw.Draw(s)
    d.text((16, 12), '기본 파지(normal) 칼끝 위치 수정 — 같은 카메라·조명·해상도의 실제 렌더', fill=TXT, font=font(44))
    for i, (title, im) in enumerate((('BEFORE  RArm_SwordRig_v01  ·  칼끝 x %.1f %%' % (tb[0] * 100), ab),
                                     ('AFTER  RArm_SwordRig_v02  ·  칼끝 x %.1f %%' % (ta[0] * 100), aa))):
        x = i * (W + gap)
        d.text((x + 16, 84), title, fill=TIP if i else (200, 200, 200), font=font(40))
        s.paste(im, (x, top))
    d.text((16, top + H + 10), '%s, 세로 FOV %.0f°, %dx%d, Cycles CPU 48 spp + denoise, AgX. 다이얼: SWORD POSE 0, GRIP CLOSE 1, SWING CHECK 0, FWD SWITCH 0.' % (
        A['camera']['name'], A['camera']['vfov_deg'], W, H), fill=(200, 200, 200), font=font(28))
    d.text((16, top + H + 50), '렌더는 크기 변경·자르기·보정 없이 붙였고, 하늘색 점선(화면 중심)·노란 표시(칼끝)·글자만 위에 그렸다. '
           '손목 위치와 팔은 v01과 같고 손+검만 손목을 축으로 %.1f° 돌렸다.' % A['compare']['presets']['normal']['hand_turn_deg'],
           fill=(200, 200, 200), font=font(28))
    s.save(E + 'RA_FP_normal_tip_before_after_sheet.png')
    s.resize((s.width // 2, s.height // 2), Image.LANCZOS).save(E + 'RA_FP_normal_tip_before_after_sheet_half.png')

    ov = Image.blend(before.convert('RGB'), after.convert('RGB'), 0.5)
    d = ImageDraw.Draw(ov)
    dashed(d, W / 2, 0, H, CENTER)
    label(d, (16, 16), '진단용 겹침: v01과 v02 normal 렌더를 50 %씩 섞은 이미지 (최종 화면이 아님)', TXT)
    ov.save(E + 'RA_FP_normal_before_after_overlay.png')

    rep.append('pixel comparison of the v01 / v02 renders (8-bit RGB, same camera and settings):')
    for pose, fa, fb in (('normal', 'RA_FP_normal_BEFORE_v01', 'RA_FP_normal_AFTER_v02'), ('forward', 'RA_FP_forward_v01', 'RA_FP_forward_v02'),
                         ('ready', 'RA_FP_ready_v01', 'RA_FP_ready_v02'), ('finish', 'RA_FP_finish_v01', 'RA_FP_finish_v02')):
        a = np.asarray(Image.open(R + fa + '.png').convert('RGB')).astype(np.int16)
        b = np.asarray(Image.open(R + fb + '.png').convert('RGB')).astype(np.int16)
        diff = np.abs(a - b).max(axis=2)
        rep.append('  %-8s %s vs %s: pixels that differ %d of %d (%.3f %%), by more than 8/255: %d, max difference %d/255' % (
            pose, fa, fb, int((diff > 0).sum()), diff.size, (diff > 0).mean() * 100, int((diff > 8).sum()), int(diff.max())))
    with open(E + 'RA_tip_render_compare.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(rep) + '\n')
    print('\n'.join(rep))
    print('wrote', E + 'RA_FP_normal_tip_before_after_sheet.png', s.size)

    # supporting Workbench sheets (tools/ra_tip_render_jobs_wb.txt rendered from v01 into render/wb_v01, v02 into render/wb_v02)
    nb, na = B['presets']['normal'], A['presets']['normal']
    ang = {'v01': 'twist %+.1f flex %+.1f dev %+.1f' % (nb['twist'], nb['flex'], nb['dev']),
           'v02': 'twist %+.1f flex %+.1f dev %+.1f' % (na['twist'], na['flex'], na['dev'])}
    sheet(E + 'RA_Tip_wrist_before_after_sheet.png', 3, 640, 'normal preset, wrist close-ups (Workbench): top v01, bottom v02',
          [(R + 'wb_%s/RA_TipJoint_wrist_%s.png' % (v, view), '%s %s (%s)' % (v, name, ang[v]))
           for v in ('v01', 'v02') for view, name in (('dorsal', 'back of hand'), ('palm', 'palm'), ('ulnar', 'little-finger side'))])
    sheet(E + 'RA_Tip_world_orthos_before_after_sheet.png', 3, 640, 'normal preset, world orthographic views (Workbench): top v01, bottom v02',
          [(R + 'wb_%s/RA_TipWorld_%s.png' % (v, view), '%s %s' % (v, view)) for v in ('v01', 'v02') for view in ('side', 'top', 'front')])
    sheet(E + 'RA_Tip_transitions_before_after_sheet.png', 9, 420,
          'Dial sweeps from normal (FP, Workbench): top v01, bottom v02. Identical from SWORD POSE 0.25 and from SWING CHECK 0.5 on',
          [(R + 'wb_%s/RA_TipTrans_%s.png' % (v, stem), '%s %s' % (v, name)) for v in ('v01', 'v02') for stem, name in (
              ('pose_0', 'SWORD POSE 0 (normal)'), ('pose_0.0625', 'POSE 0.0625'), ('pose_0.125', 'POSE 0.125'), ('pose_0.1875', 'POSE 0.1875'),
              ('pose_0.25', 'POSE 0.25'), ('pose_1', 'POSE 1 (forward view)'), ('check_0.3125', 'SWING CHECK 0.3125'), ('check_0.375', 'CHECK 0.375'),
              ('check_0.5', 'CHECK 0.5 (ready)'))])


if __name__ == '__main__':
    main()
