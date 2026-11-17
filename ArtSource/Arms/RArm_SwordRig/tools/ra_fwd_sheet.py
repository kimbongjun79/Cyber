"""Before / after sheets of the v03 normal-preset change: tip lower, blade further forward (system Python + Pillow + numpy).

  python tools/ra_fwd_sheet.py            (run from ArtSource/Arms/RArm_SwordRig, after the renders and both measurements)

Inputs  evidence/v03_forward_tip/render/RA_FP_<pose>_... .png (ra_render.py CY, FP camera, same settings for v02 and v03),
        render/RA_SideL_normal_{BEFORE_v02,AFTER_v03}.png + .json (ra_fwd_render_side.py CY, the same left-side camera),
        render/wb_v02, wb_v03 (Workbench: ra_render.py with tools/ra_tip_render_jobs_wb.txt + elbow close-ups, and
        ra_fwd_render_side.py transition frames) and RA_tip_measure_{before,after}.json, RA_fwd_measure_after.json (ra_fwd_verify.py).
Every render is pasted unscaled and unedited; lines, markers and text are overlays drawn from the measured values:
  FP    cyan = frame centre, yellow = katana tip (projected through the saved camera), red = the v02 tip height;
  side  the camera stands on the character's LEFT (-X) and looks towards the right (+X), so world forward (+Y) points
        to the LEFT of the image; green = world axes and scale, yellow = tip and blade axis (katana local +Z) with its
        angle above world forward, cyan = the FP eye and its sight line to the tip, red = the v02 tip / elbow.
The tip is also located in each rendered image (topmost pixel that differs from the plain backdrop) and compared.
Outputs evidence/v03_forward_tip/RA_FP_normal_forward_tip_before_after_sheet.png, RA_SideL_normal_forward_tip_before_after_sheet.png
        (+ _half.png), the four *_annotated.png panels, RA_fwd_render_compare.txt and the supporting RA_Fwd_*_sheet.png.

Whole sequence (from ArtSource/Arms/RArm_SwordRig, B = blender -b --factory-startup --disable-autoexec, O = evidence/v03_forward_tip/render):
  B RArm_SwordRig_v02.blend --python tools/ra_fwd_design.py [-- grid 0.12 0.14 0.15 0.16 0.18]
  B RArm_SwordRig_v02.blend --python tools/ra_fwd_design.py -- write 0.54 0.15 wrist -12 15        -> work/fwd_tip_design.json
  B RArm_SwordRig_v02.blend --python tools/ra_fwd_build.py                                         -> RArm_SwordRig_v03.blend
  B RArm_SwordRig_v02.blend --python tools/ra_fwd_verify.py -- before
  B RArm_SwordRig_v03.blend --python tools/ra_fwd_verify.py -- after
  B RArm_SwordRig_v02.blend --python tools/ra_render.py -- O CY 100 view=fp,pose=normal,name=RA_FP_normal_BEFORE_v02 view=fp,pose=forward,name=RA_FP_forward_v02 ...
  B RArm_SwordRig_v03.blend --python tools/ra_render.py -- O CY 100 view=fp,pose=normal,name=RA_FP_normal_AFTER_v03 view=fp,pose=forward,name=RA_FP_forward_v03 ...
  B RArm_SwordRig_v02.blend --python tools/ra_fwd_render_side.py -- O CY RA_SideL_normal_BEFORE_v02
  B RArm_SwordRig_v03.blend --python tools/ra_fwd_render_side.py -- O CY RA_SideL_normal_AFTER_v03
  B RArm_SwordRig_v0N.blend --python tools/ra_render.py -- O/wb_v0N WB 100 @tools/ra_tip_render_jobs_wb.txt view=elbow_out,pose=normal,name=RA_FwdJoint_elbow_out view=elbow_in,pose=normal,name=RA_FwdJoint_elbow_in
  B RArm_SwordRig_v0N.blend --python tools/ra_fwd_render_side.py -- O/wb_v0N WB RA_FwdSideL_pose_0=1:0:0:0 RA_FwdSideL_pose_0.125=1:0.125:0:0 RA_FwdSideL_pose_0.25=1:0.25:0:0 RA_FwdSideL_pose_1=1:1:0:0 RA_FwdSideL_check_0.375=1:0:0.375:0 RA_FwdSideL_check_0.5=1:0:0.5:0
  python tools/ra_fwd_sheet.py
"""
import json, math
import numpy as np
from PIL import Image, ImageDraw
from ra_sheet import sheet
from ra_tip_sheet import font, tip_in_image, label

E = 'evidence/v03_forward_tip/'
R = E + 'render/'
W, H = 1920, 1080
EYE = (0.0, 0.0, 1.6)                                                        # CAM_FP_Fixed_VFOV60 (ra_lib.EYE), looks along +Y
CENTER, TIP, OLD, AXIS, TXT, GREY = (0, 220, 255), (255, 210, 0), (255, 120, 110), (120, 255, 140), (255, 255, 255), (200, 200, 200)


def dash_line(d, p0, p1, col, dash=14, gap=10, width=2):
    (x0, y0), (x1, y1) = p0, p1
    n = math.hypot(x1 - x0, y1 - y0)
    t = 0.0
    while n and t < n:
        e = min(t + dash, n)
        d.line([(x0 + (x1 - x0) * t / n, y0 + (y1 - y0) * t / n), (x0 + (x1 - x0) * e / n, y0 + (y1 - y0) * e / n)], fill=col, width=width)
        t += dash + gap


def arrow(d, p0, p1, col, width=4, head=18):
    d.line([p0, p1], fill=col, width=width)
    a = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    for s in (-0.45, 0.45):
        d.line([p1, (p1[0] - head * math.cos(a + s), p1[1] - head * math.sin(a + s))], fill=col, width=width)


def ring(d, p, r, col, width=3):
    d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), outline=col, width=width)


def annotate_fp(im, tip, ref=None):
    """overlays only: frame centre, tip marker and height; `ref` = the v02 tip (x, y fractions) for the AFTER panel."""
    im = im.convert('RGB').copy()
    d = ImageDraw.Draw(im)
    dash_line(d, (W / 2, 0), (W / 2, H), CENTER)
    label(d, (W / 2 + 14, H - 52), '화면 중심 50 %', CENTER)
    tx, ty = tip[0] * W, tip[1] * H
    if ref:
        ry = ref[1] * H
        dash_line(d, (0, ry), (W, ry), OLD, dash=8, gap=10)
        label(d, (24, ry + 14), 'v02 칼끝 높이 (위에서 %.1f %%)' % (ref[1] * 100), OLD, size=26)
        arrow(d, (tx - 60, ry + 6), (tx - 60, ty - 6), OLD)
        label(d, (tx - 80, (ry + ty) / 2), '%.1f %%p 아래로 (%.0f px)' % ((tip[1] - ref[1]) * 100, ty - ry), OLD, size=26, anchor='rm')
    dash_line(d, (0, ty), (tx - 16, ty), TIP, dash=5, gap=9)
    dash_line(d, (tx + 16, ty), (W, ty), TIP, dash=5, gap=9)
    ring(d, (tx, ty), 11, TIP)
    label(d, (tx + 24, ty + 26), '칼끝 x = %.1f %% (%.0f px) · 위에서 %.1f %% (%.0f px)' % (tip[0] * 100, tx, tip[1] * 100, ty), TIP)
    return im


def side_px(cam, P):
    """world point -> pixel in the left-side orthographic image (same formula as ra_fwd_lib.side_px, camera from the render's json)."""
    w, h = cam['resolution']
    k = w / cam['ortho_scale']
    return w / 2 - (P[1] - cam['position'][1]) * k, h / 2 - (P[2] - cam['position'][2]) * k


def sight_deg(tip):
    return math.degrees(math.atan2(tip[2] - EYE[2], tip[1] - EYE[1]))


def annotate_side(im, J, ref=None):
    """overlays only: world axes, scale, FP eye and sight line, blade axis angle, tip; `ref` = the v02 render json for the AFTER panel."""
    im = im.convert('RGB').copy()
    d = ImageDraw.Draw(im)
    cam, wp, b = J['camera'], J['world'], J['blade']
    w, h = cam['resolution']
    k = w / cam['ortho_scale']
    P = {n: side_px(cam, p) for n, p in wp.items()}
    for n, p in P.items():
        assert math.hypot(p[0] - J['pixels'][n][0], p[1] - J['pixels'][n][1]) < 0.05, n
    tip, guard, wrist, elbow = P['tip'], P['guard'], P['wrist'], P['elbow']
    eye = side_px(cam, EYE)

    label(d, (w - 24, 24), '왼쪽 측면 · 정사영 (화면 폭 %.1f m)' % cam['ortho_scale'], TXT, size=30, anchor='ra')
    label(d, (w - 24, 72), '카메라: 캐릭터 왼쪽(-X)에서 오른쪽(+X)을 봄 → 화면 왼쪽이 전방', TXT, size=26, anchor='ra')
    # world axes (forward = left in this view) and scale
    o = (330, h - 80)
    arrow(d, o, (o[0] - 250, o[1]), AXIS)
    arrow(d, o, (o[0], o[1] - 190), AXIS)
    label(d, (o[0] - 250, o[1] - 46), '← 월드 전방 +Y (FP 카메라가 보는 방향)', AXIS, size=26)
    label(d, (o[0] + 18, o[1] - 190), '↑ 위 +Z', AXIS, size=26)
    s0 = (w - 80 - 0.2 * k, h - 60)
    d.line([s0, (w - 80, h - 60)], fill=AXIS, width=4)
    for x in (s0[0], w - 80):
        d.line([(x, h - 70), (x, h - 50)], fill=AXIS, width=4)
    label(d, (w - 80, h - 110), '200 mm', AXIS, size=26, anchor='ra')
    # FP eye, view axis, sight line to the tip
    ring(d, eye, 9, CENTER)
    arrow(d, (eye[0] - 14, eye[1]), (eye[0] - 150, eye[1]), CENTER, width=3, head=14)
    dash_line(d, eye, tip, CENTER, dash=6, gap=10)
    label(d, (eye[0] + 20, eye[1] - 44), '눈 = FP 카메라 (시선 ←)', CENTER, size=26)
    label(d, (eye[0] + 20, eye[1] + 2), '칼끝 올려본각 %.1f°' % sight_deg(wp['tip']), CENTER, size=26)
    # blade axis from the guard, its angle above world forward
    th = math.radians(b['axis_side_deg'])
    L = math.hypot(tip[0] - guard[0], tip[1] - guard[1])
    dash_line(d, guard, (guard[0] - 330, guard[1]), GREY, dash=8, gap=8)
    dash_line(d, guard, (guard[0] - L * math.cos(th), guard[1] - L * math.sin(th)), TIP, dash=16, gap=12)
    d.arc((guard[0] - 170, guard[1] - 170, guard[0] + 170, guard[1] + 170), 180, 180 + b['axis_side_deg'], fill=TIP, width=3)
    label(d, (guard[0] - 345, guard[1] - 62), '칼날 축 %.1f°' % b['axis_side_deg'], TIP, size=30)
    label(d, (guard[0] - 345, guard[1] + 16), '전방 수평 기준 (측면)', GREY, size=24)
    # tip
    ring(d, tip, 11, TIP)
    label(d, (tip[0] + 26, tip[1] - 30), '칼끝: 손목보다 앞 %.0f mm · 위 %.0f mm' % (b['tip_forward_of_wrist_mm'], b['tip_above_wrist_mm']), TIP, size=28)
    # wrist pivot, elbow
    ring(d, wrist, 7, AXIS, width=2)
    d.line([wrist, (wrist[0] + 150, wrist[1] + 150)], fill=AXIS, width=1)
    label(d, (wrist[0] + 150, wrist[1] + 150), '손목 피벗' + (' (v02와 같은 자리)' if ref else ''), AXIS, size=24)
    ring(d, elbow, 7, AXIS, width=2)
    d.line([elbow, (elbow[0] + 60, elbow[1] + 110)], fill=AXIS, width=1)
    etxt = '팔꿈치 · swivel %.0f°' % J['swivel']
    if ref:
        rw, rc = ref['world'], ref['camera']
        rtip, relbow = side_px(rc, rw['tip']), side_px(rc, rw['elbow'])
        ring(d, rtip, 11, OLD)
        label(d, (rtip[0] + 26, rtip[1] - 62), 'v02 칼끝', OLD, size=26)
        label(d, (tip[0] + 26, tip[1] + 14), 'v02보다 앞으로 %+.0f mm · 아래로 %.0f mm · 칼날 축 %+.1f°' % (
            (wp['tip'][1] - rw['tip'][1]) * 1000, (rw['tip'][2] - wp['tip'][2]) * 1000, b['axis_side_deg'] - ref['blade']['axis_side_deg']), OLD, size=26)
        ring(d, relbow, 7, OLD, width=2)
        etxt += ' (v02 %.0f°, %+.0f mm 위)' % (ref['swivel'], (wp['elbow'][2] - rw['elbow'][2]) * 1000)
    label(d, (elbow[0] + 60, elbow[1] + 110), etxt, AXIS, size=24)
    return im


def pair(out, title, panels, foot, gap=24, top=150):
    w, h = panels[0][1].size
    s = Image.new('RGB', (2 * w + gap, h + top + 16 + 42 * len(foot)), (14, 14, 14))
    d = ImageDraw.Draw(s)
    d.text((16, 12), title, fill=TXT, font=font(44))
    for i, (t, im) in enumerate(panels):
        d.text((i * (w + gap) + 16, 84), t, fill=TIP if i else GREY, font=font(40))
        s.paste(im, (i * (w + gap), top))
    for i, t in enumerate(foot):
        d.text((16, top + h + 10 + 42 * i), t, fill=GREY, font=font(28))
    s.save(out)
    s.resize((s.width // 2, s.height // 2), Image.LANCZOS).save(out.replace('.png', '_half.png'))
    print('wrote', out, s.size)


def main():
    B = json.load(open(E + 'RA_tip_measure_before.json'))
    A = json.load(open(E + 'RA_tip_measure_after.json'))
    X = json.load(open(E + 'RA_fwd_measure_after.json'))['normal_change']
    SB = json.load(open(R + 'RA_SideL_normal_BEFORE_v02.json'))
    SA = json.load(open(R + 'RA_SideL_normal_AFTER_v03.json'))
    assert SB['sha256'] == B['file']['sha256'] and SA['sha256'] == A['file']['sha256'], 'side renders are not from the measured files'
    assert SB['camera'] == SA['camera'], 'side cameras differ'
    before, after = Image.open(R + 'RA_FP_normal_BEFORE_v02.png'), Image.open(R + 'RA_FP_normal_AFTER_v03.png')
    sbefore, safter = Image.open(R + 'RA_SideL_normal_BEFORE_v02.png'), Image.open(R + 'RA_SideL_normal_AFTER_v03.png')
    assert before.size == after.size == (W, H), (before.size, after.size)
    assert sbefore.size == safter.size == tuple(SB['camera']['resolution']), (sbefore.size, safter.size)
    tb, ta = B['presets']['normal']['tip_screen'], A['presets']['normal']['tip_screen']
    cam = A['camera']

    rep = ['normal preset, FP camera %s, %dx%d (x from the left, y from the top)' % (cam['name'], W, H)]
    for tag, im, t in (('BEFORE v02', before, tb), ('AFTER  v03', after, ta)):
        px = tip_in_image(im)
        rep.append('%s  tip projected through the camera: x %.2f %% (%.1f px), y %.2f %% (%.1f px) | tip found in the render: x %.1f px, y %.1f px '
                   '| difference %.1f / %.1f px' % (tag, t[0] * 100, t[0] * W, t[1] * 100, t[1] * H, px[0], px[1], abs(px[0] - t[0] * W), abs(px[1] - t[1] * H)))
    c = SB['camera']
    rep.append('left-side orthographic camera %s: position %s m, looks along %s, up %s, width %.2f m, %dx%d; image right = world %s (world forward +Y '
               'points to the image left)' % (c['name'], tuple(c['position']), tuple(c['looks_along']), tuple(c['up']), c['ortho_scale'], *c['resolution'],
                                              tuple(round(x, 3) for x in c['image_right_is_world'])))
    for tag, im, S in (('BEFORE v02', sbefore, SB), ('AFTER  v03', safter, SA)):
        px, t, b = tip_in_image(im), S['pixels']['tip'], S['blade']
        rep.append('%s  side: tip world (%.4f, %.4f, %.4f) m -> projected (%.1f, %.1f) px | tip found in the render: (%.1f, %.1f) px, difference %.1f / %.1f px '
                   '| blade axis forward %+.4f up %+.4f, %.2f deg above world forward (side view), elevation %.2f deg | tip %.1f mm forward of / %.1f mm above '
                   'the wrist | seen from the eye the tip is %.2f deg above the view axis' % (
                       tag, *S['world']['tip'], t[0], t[1], px[0], px[1], abs(px[0] - t[0]), abs(px[1] - t[1]), b['axis_forward'], b['axis_up'],
                       b['axis_side_deg'], b['axis_elevation_deg'], b['tip_forward_of_wrist_mm'], b['tip_above_wrist_mm'], sight_deg(S['world']['tip'])))

    ab, aa = annotate_fp(before, tb), annotate_fp(after, ta, tb)
    ab.save(E + 'RA_FP_normal_BEFORE_v02_annotated.png')
    aa.save(E + 'RA_FP_normal_AFTER_v03_annotated.png')
    note = '렌더는 크기 변경·자르기·보정 없이 붙였고 선·표시·글자만 위에 그렸다.'
    pair(E + 'RA_FP_normal_forward_tip_before_after_sheet.png', '기본 파지(normal) 칼끝 낮춤 · 칼날 전방 기울임 — 정면(1인칭): 같은 카메라·조명·해상도의 실제 렌더',
         [('BEFORE  RArm_SwordRig_v02  ·  칼끝 x %.1f %%, 위에서 %.1f %%' % (tb[0] * 100, tb[1] * 100), ab),
          ('AFTER  RArm_SwordRig_v03  ·  칼끝 x %.1f %%, 위에서 %.1f %%' % (ta[0] * 100, ta[1] * 100), aa)],
         ['%s, 세로 FOV %.0f°, %dx%d, Cycles CPU 48 spp + denoise, AgX. 다이얼: SWORD POSE 0, GRIP CLOSE 1, SWING CHECK 0, FWD SWITCH 0.' % (
             cam['name'], cam['vfov_deg'], W, H),
          note + ' 하늘색 = 화면 중심, 노랑 = 칼끝(카메라 투영값), 빨강 = v02 칼끝 높이.',
          '손목 피벗은 v02와 같은 자리다(%.4f mm). 손+검을 손목 축으로 %.1f° 돌리고 팔꿈치를 %.0f mm 올렸다(swivel %.0f° → %.0f°). '
          '칼날 축은 전방 수평에서 %.1f° → %.1f°, 전방 성분 %.3f → %.3f.' % (
              X['wrist_mm'], X['hand_turn_deg'], X['elbow_move_mm']['up'], *X['swivel'], *X['axis_side_deg'], *X['axis_forward'])])

    sb, sa = annotate_side(sbefore, SB), annotate_side(safter, SA, SB)
    sb.save(E + 'RA_SideL_normal_BEFORE_v02_annotated.png')
    sa.save(E + 'RA_SideL_normal_AFTER_v03_annotated.png')
    pair(E + 'RA_SideL_normal_forward_tip_before_after_sheet.png', '기본 파지(normal) 칼날 전방 기울임 — 왼쪽에서 본 측면(정사영): 같은 카메라·조명·해상도의 실제 렌더',
         [('BEFORE  RArm_SwordRig_v02  ·  칼날 축 %.1f°, 전방 성분 %.3f' % (SB['blade']['axis_side_deg'], SB['blade']['axis_forward']), sb),
          ('AFTER  RArm_SwordRig_v03  ·  칼날 축 %.1f°, 전방 성분 %.3f' % (SA['blade']['axis_side_deg'], SA['blade']['axis_forward']), sa)],
         ['측면 카메라(파일에 저장하지 않음, 두 파일에 같은 스크립트로 생성): 위치 (%.1f, %.2f, %.2f) m, 캐릭터 왼쪽에서 +X(오른쪽)를 봄, 위 +Z, 정사영 폭 %.1f m, %dx%d. '
          'Cycles CPU 48 spp + denoise, AgX, 파일의 조명.' % (*c['position'], c['ortho_scale'], *c['resolution']),
          note + ' 초록 = 월드 축·축척·관절 위치, 노랑 = 칼끝과 칼날 축(검 로컬 +Z)의 각도, 하늘색 = FP 카메라 눈과 칼끝 시선, 빨강 = v02 칼끝·팔꿈치.',
          '칼끝은 월드에서 앞으로 %+.1f mm, 위로 %+.1f mm 움직였다. 측면에서 본 칼날 축 각도 %.1f° → %.1f°(수평면 기준 고도각 %.1f° → %.1f°), '
          '눈에서 본 칼끝 올려본각 %.1f° → %.1f°. 손목 피벗·어깨는 그대로이고 팔꿈치만 %.0f mm 올라갔다.' % (
              X['tip_move_mm']['forward'], X['tip_move_mm']['up'], *X['axis_side_deg'], *X['axis_elevation_deg'],
              sight_deg(SB['world']['tip']), sight_deg(SA['world']['tip']), X['elbow_move_mm']['up'])])

    rep.append('pixel comparison of the v02 / v03 renders (8-bit RGB, same camera and settings):')
    for pose, fa, fb in (('normal', 'RA_FP_normal_BEFORE_v02', 'RA_FP_normal_AFTER_v03'), ('forward', 'RA_FP_forward_v02', 'RA_FP_forward_v03'),
                         ('ready', 'RA_FP_ready_v02', 'RA_FP_ready_v03'), ('finish', 'RA_FP_finish_v02', 'RA_FP_finish_v03'),
                         ('normal side', 'RA_SideL_normal_BEFORE_v02', 'RA_SideL_normal_AFTER_v03')):
        a = np.asarray(Image.open(R + fa + '.png').convert('RGB')).astype(np.int16)
        b = np.asarray(Image.open(R + fb + '.png').convert('RGB')).astype(np.int16)
        diff = np.abs(a - b).max(axis=2)
        rep.append('  %-11s %s vs %s: pixels that differ %d of %d (%.3f %%), by more than 8/255: %d, max difference %d/255' % (
            pose, fa, fb, int((diff > 0).sum()), diff.size, (diff > 0).mean() * 100, int((diff > 8).sum()), int(diff.max())))
    with open(E + 'RA_fwd_render_compare.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(rep) + '\n')
    print('\n'.join(rep))

    # supporting Workbench sheets (render/wb_v02 from v02, render/wb_v03 from v03)
    nb, na = B['presets']['normal'], A['presets']['normal']
    ang = {'v02': 'twist %+.1f flex %+.1f dev %+.1f, swivel %.0f' % (nb['twist'], nb['flex'], nb['dev'], nb['swivel']),
           'v03': 'twist %+.1f flex %+.1f dev %+.1f, swivel %.0f' % (na['twist'], na['flex'], na['dev'], na['swivel'])}
    sheet(E + 'RA_Fwd_wrist_elbow_before_after_sheet.png', 5, 520, 'normal preset, wrist and elbow close-ups (Workbench): top v02, bottom v03',
          [(R + 'wb_%s/%s.png' % (v, stem), '%s %s' % (v, name)) for v in ('v02', 'v03') for stem, name in (
              ('RA_TipJoint_wrist_dorsal', 'back of hand (%s)' % ang[v]), ('RA_TipJoint_wrist_palm', 'palm'), ('RA_TipJoint_wrist_ulnar', 'little-finger side'),
              ('RA_FwdJoint_elbow_out', 'elbow, outside of the bend'), ('RA_FwdJoint_elbow_in', 'elbow, inside of the bend'))])
    sheet(E + 'RA_Fwd_world_orthos_before_after_sheet.png', 3, 640,
          'normal preset, saved world orthographic cameras (Workbench): top v02, bottom v03. "side" here looks from the RIGHT (forward = image right)',
          [(R + 'wb_%s/RA_TipWorld_%s.png' % (v, view), '%s %s' % (v, view)) for v in ('v02', 'v03') for view in ('side', 'top', 'front')])
    sheet(E + 'RA_Fwd_transitions_FP_before_after_sheet.png', 9, 420,
          'Dial sweeps from normal (FP, Workbench): top v02, bottom v03. Identical from SWORD POSE 0.25 and from SWING CHECK 0.5 on',
          [(R + 'wb_%s/RA_TipTrans_%s.png' % (v, stem), '%s %s' % (v, name)) for v in ('v02', 'v03') for stem, name in (
              ('pose_0', 'SWORD POSE 0 (normal)'), ('pose_0.0625', 'POSE 0.0625'), ('pose_0.125', 'POSE 0.125'), ('pose_0.1875', 'POSE 0.1875'),
              ('pose_0.25', 'POSE 0.25'), ('pose_1', 'POSE 1 (forward view)'), ('check_0.3125', 'SWING CHECK 0.3125'), ('check_0.375', 'CHECK 0.375'),
              ('check_0.5', 'CHECK 0.5 (ready)'))])
    sheet(E + 'RA_Fwd_transitions_sideL_before_after_sheet.png', 6, 560,
          'Dial sweeps from normal, left-side orthographic camera (Workbench, forward = image left): top v02, bottom v03',
          [(R + 'wb_%s/RA_FwdSideL_%s.png' % (v, stem), '%s %s' % (v, name)) for v in ('v02', 'v03') for stem, name in (
              ('pose_0', 'SWORD POSE 0 (normal)'), ('pose_0.125', 'POSE 0.125'), ('pose_0.25', 'POSE 0.25'), ('pose_1', 'POSE 1 (forward view)'),
              ('check_0.375', 'SWING CHECK 0.375'), ('check_0.5', 'CHECK 0.5 (ready)'))])


if __name__ == '__main__':
    main()
