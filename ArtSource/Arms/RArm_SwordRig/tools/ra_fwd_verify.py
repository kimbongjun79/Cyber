"""Measure a RArm_SwordRig file for the v03 normal-preset change (tip lower / blade further forward); for v03 compare it with v02.

  blender -b --factory-startup --disable-autoexec RArm_SwordRig_v02.blend --python tools/ra_fwd_verify.py -- before
  blender -b --factory-startup --disable-autoexec RArm_SwordRig_v03.blend --python tools/ra_fwd_verify.py -- after

Nothing is saved to a .blend.  Runs tools/ra_tip_verify.py unchanged (file state, drivers, camera, data fingerprints,
presets, GRIP CLOSE sweep, dial sweeps, user-offset round trip and, for `after`, the comparison with `before`) with the
evidence folder and the read-only list of ra_fwd_lib, so its files land in evidence/v03_forward_tip:
RA_tip_measure_<tag>.json / .npz and RA_tip_verify_<tag>_log.txt (`before` = v02, `after` = v03).
Then adds what this change is about, to the same log and to RA_fwd_measure_<tag>.json: the world direction of the
blade in every preset (ra_fwd_lib: +Y forward, +Z up), the forearm direction, the distance to each joint limit and,
for `after`, the differences from v02 and a PASS / FAIL list of the acceptance checks.
"""
import bpy, os, sys, json, math, runpy
import numpy as np
from mathutils import Vector, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ra_lib as A
import ra_tip_lib as T
import ra_fwd_lib as F

TAG = sys.argv[sys.argv.index('--') + 1]
G = runpy.run_path(os.path.join(HERE, 'ra_tip_verify.py'), run_name='__main__')
J = G['J']
# ra_tip_verify.py words its key-direction lines for the v01 -> v02 comparison; here the two files are v02 and v03
LOG = [s.replace(': v01 hand step', ': before hand step').replace('| v02 hand step', '| after hand step') for s in G['LOG']]
X = {}


def log(*a):
    s = ' '.join(str(x) for x in a)
    print(s)
    LOG.append(s)


def facts(s):
    f = F.blade_facts(s)
    fore = (Vector(s['wrist']) - Vector(s['elbow'])).normalized()
    f.update(forearm_elevation_deg=math.degrees(math.asin(fore.z)), forearm_heading_deg=math.degrees(math.atan2(fore.x, fore.y)),
             to_limit=dict(twist=min(s['twist'] - A.LIM_TWIST[0], A.LIM_TWIST[1] - s['twist']), flex=min(s['flex'] - A.LIM_FLEX[0], A.LIM_FLEX[1] - s['flex']),
                           dev=min(s['dev'] - A.LIM_DEV[0], A.LIM_DEV[1] - s['dev']),
                           elbow=min(s['elbow_flex'] - A.LIM_ELBOW[0], A.LIM_ELBOW[1] - s['elbow_flex'])))
    return f


log('=== v03 forward-tip measures (%s): world +Y = forward (the FP camera looks along +Y), +Z = up, +X = character right' % TAG)
log('    blade axis = katana local +Z; "side" = its angle above world forward seen in a side (YZ) view; "elev" = above the horizontal plane')
X['presets'] = {}
for name, s in J['presets'].items():
    f = X['presets'][name] = facts(s)
    log('  %-13s blade axis (right, forward, up) %+.4f %+.4f %+.4f | elev %6.2f deg, side %7.2f deg, heading %+7.2f deg | tip world %s, '
        '%.1f mm forward of / %.1f mm above the wrist | forearm elev %+.2f deg | to the nearest limit: twist %.2f, flex %.2f, dev %.2f, elbow %.2f deg' % (
            name, f['axis_right'], f['axis_forward'], f['axis_up'], f['axis_elevation_deg'], f['axis_side_deg'], f['axis_heading_deg'],
            tuple(round(x, 4) for x in s['tip']), f['tip_forward_of_wrist_mm'], f['tip_above_wrist_mm'], f['forearm_elevation_deg'],
            f['to_limit']['twist'], f['to_limit']['flex'], f['to_limit']['dev'], f['to_limit']['elbow']))

if TAG == 'after':
    B = G['B']
    XB = json.load(open(os.path.join(F.EVID, 'RA_fwd_measure_before.json')))
    C = J['compare']
    a, b = J['presets']['normal'], B['presets']['normal']
    fa, fb = X['presets']['normal'], XB['presets']['normal']
    cn = C['presets']['normal']
    d = [(a['tip'][i] - b['tip'][i]) * 1000 for i in range(3)]
    e = [(a['elbow'][i] - b['elbow'][i]) * 1000 for i in range(3)]
    X['normal_change'] = dict(
        tip_screen_before=b['tip_screen'][:2], tip_screen_after=a['tip_screen'][:2], tip_move_mm=dict(right=d[0], forward=d[1], up=d[2]),
        axis_forward=(fb['axis_forward'], fa['axis_forward']), axis_up=(fb['axis_up'], fa['axis_up']),
        axis_elevation_deg=(fb['axis_elevation_deg'], fa['axis_elevation_deg']), axis_side_deg=(fb['axis_side_deg'], fa['axis_side_deg']),
        axis_heading_deg=(fb['axis_heading_deg'], fa['axis_heading_deg']), chord_side_deg=(fb['chord_side_deg'], fa['chord_side_deg']),
        blade_turn_deg=cn['blade_turn_deg'], edge_turn_deg=cn['edge_turn_deg'], hand_turn_deg=cn['hand_turn_deg'],
        wrist_mm=cn['wrist_mm'], elbow_mm=cn['elbow_mm'], elbow_move_mm=dict(right=e[0], forward=e[1], up=e[2]), shoulder_mm=cn['shoulder_mm'],
        swivel=(b['swivel'], a['swivel']), elbow_flex=(b['elbow_flex'], a['elbow_flex']),
        forearm_elevation_deg=(fb['forearm_elevation_deg'], fa['forearm_elevation_deg']),
        wrist_angles_before=(b['twist'], b['flex'], b['dev']), wrist_angles_after=(a['twist'], a['flex'], a['dev']),
        to_limit_before=fb['to_limit'], to_limit_after=fa['to_limit'],
        guard_px=cn['guard_px'], wrist_px=cn['wrist_px'], hand_px_mean=cn['hand_px_mean'], hand_px_max=cn['hand_px_max'],
        elbow_screen=(b['elbow_screen'][:2], a['elbow_screen'][:2]))
    log('--- normal: v03 minus v02')
    log('  tip in the FP frame: x %.2f %% -> %.2f %%, y from the top %.2f %% -> %.2f %% (%+.2f %%p = %+.1f px of 1080)' % (
        b['tip_screen'][0] * 100, a['tip_screen'][0] * 100, b['tip_screen'][1] * 100, a['tip_screen'][1] * 100,
        (a['tip_screen'][1] - b['tip_screen'][1]) * 100, (a['tip_screen'][1] - b['tip_screen'][1]) * 1080))
    log('  tip in the world: %+.1f mm forward, %+.1f mm up, %+.1f mm to the right | distance from the eye along the view axis %.1f -> %.1f mm' % (
        d[1], d[2], d[0], b['tip_screen'][2] * 1000, a['tip_screen'][2] * 1000))
    log('  blade axis: forward component %+.4f -> %+.4f (%+.4f), up %+.4f -> %+.4f | elevation %.2f -> %.2f deg (%+.2f) | side-view angle above '
        'forward %.2f -> %.2f deg (%+.2f) | heading %+.2f -> %+.2f deg | axis turned %.2f deg, edge direction %.2f deg, hand %.2f deg' % (
            fb['axis_forward'], fa['axis_forward'], fa['axis_forward'] - fb['axis_forward'], fb['axis_up'], fa['axis_up'],
            fb['axis_elevation_deg'], fa['axis_elevation_deg'], fa['axis_elevation_deg'] - fb['axis_elevation_deg'],
            fb['axis_side_deg'], fa['axis_side_deg'], fa['axis_side_deg'] - fb['axis_side_deg'], fb['axis_heading_deg'], fa['axis_heading_deg'],
            cn['blade_turn_deg'], cn['edge_turn_deg'], cn['hand_turn_deg']))
    log('  arm: wrist pivot moved %.4f mm, shoulder %.4f mm, elbow %.2f mm (%+.1f up, %+.1f forward, %+.1f right) | swivel %.2f -> %.2f deg, '
        'elbow flexion %.2f -> %.2f deg | forearm elevation %+.2f -> %+.2f deg' % (
            cn['wrist_mm'], cn['shoulder_mm'], cn['elbow_mm'], e[2], e[1], e[0], b['swivel'], a['swivel'], b['elbow_flex'], a['elbow_flex'],
            fb['forearm_elevation_deg'], fa['forearm_elevation_deg']))
    log('  wrist: twist %+.2f -> %+.2f (limit %+.0f, %.2f left), flex %+.2f -> %+.2f (limit %+.0f, %.2f left), dev %+.2f -> %+.2f (limit %+.0f, '
        '%.2f left)' % (b['twist'], a['twist'], A.LIM_TWIST[1], fa['to_limit']['twist'], b['flex'], a['flex'], A.LIM_FLEX[0], fa['to_limit']['flex'],
                        b['dev'], a['dev'], A.LIM_DEV[1], fa['to_limit']['dev']))
    log('  on screen (1920x1080): guard %.1f px, wrist pivot %.2f px, rigid hand vertices mean %.1f / max %.1f px | elbow projects to '
        '(%.0f, %.0f) -> (%.0f, %.0f) px (outside the frame)' % (
            cn['guard_px'], cn['wrist_px'], cn['hand_px_mean'], cn['hand_px_max'], b['elbow_screen'][0] * 1920, b['elbow_screen'][1] * 1080,
            a['elbow_screen'][0] * 1920, a['elbow_screen'][1] * 1080))

    # skin near the wrist: hand vertices that carry wrist-twist / forearm weight, seen from Hand.R (the rigid ones are in the grip check)
    def in_hand(co, s):
        return (co - np.array(s['wrist'])) @ np.array(Quaternion(s['hand_q']).to_matrix())
    soft = T.HAND_V & ~T.HAND_RIGID
    dv = np.linalg.norm(in_hand(G['NPZ']['normal/mesh_world'], a)[soft] - in_hand(G['BN']['normal/mesh_world'], b)[soft], axis=1) * 1000
    X['normal_change']['wrist_skin_in_hand_mm'] = dict(vertices=int(soft.sum()), mean=float(dv.mean()), max=float(dv.max()))
    log('  wrist skin: the %d hand vertices with wrist-twist / forearm weight moved mean %.2f / max %.2f mm relative to Hand.R (forearm twist '
        '%+.2f deg, flexion %+.2f deg); the %d rigid hand vertices max %.5f mm' % (
            soft.sum(), dv.mean(), dv.max(), a['twist'] - b['twist'], a['flex'] - b['flex'], int(T.HAND_RIGID.sum()), cn['hand_rigid_in_hand_max_mm']))

    def sweep(label):
        return (next(s for s in J['sweep_summary'] if s['label'] == label), next(s for s in B['sweep_summary'] if s['label'] == label),
                next(s for s in C['sweeps'] if s['label'] == label))

    ends = ('forward', 'forward_exact', 'ready', 'finish')
    grip = ['normal'] + ['normal_close_%s' % c for c in ('0', '0.5', '0.7', '1')]
    pose_ok = all((sweep(l)[2]['dial_range_changed'] or (0, 0))[1] < 0.25 for l in ('SWORD POSE view 0..1', 'SWORD POSE exact 0..1',
                                                                                 'SWORD POSE view fine 0..0.25'))
    chk = [sweep(l)[2]['dial_range_changed'] for l in ('SWING CHECK (POSE 0) 0..1', 'SWING CHECK fine 0.25..0.5 (POSE 0)')]
    checks = [
        ('reopened with Python auto-run off; all drivers valid, none scripted',
         J['file']['autorun'] is False and J['file']['drivers_valid'] and J['file']['drivers_python'] == 0),
        ('FP camera, lights, colour management identical to v02',
         C['camera_identical'] and 'camera' not in C['fingerprints_changed'] and 'lights world color management' not in C['fingerprints_changed']),
        ('only the two SWORD POSE actions differ in the data fingerprints',
         sorted(C['fingerprints_changed']) == sorted('action ' + n for n in (A.ACT_POSE, A.ACT_POSE_EXACT))),
        ('changed action keys are frame-0 keys of PRESET_Hand.R / PRESET_ElbowPole.R only',
         all(k.endswith('| frame 0') and ('"%s"' % A.PRE_HAND in k or '"%s"' % A.PRE_POLE in k) for k in C['action_keys_changed'])),
        ('read-only sources (hand files, katana GLB, v01, v02) byte-identical', C['read_only_identical']),
        ('normal: tip x within 54 +/- 2 %', abs(a['tip_screen'][0] - 0.54) <= 0.02),
        ('normal: tip lower in the FP frame than v02', a['tip_screen'][1] > b['tip_screen'][1] + 0.02),
        ('normal: blade axis has a larger world-forward component and a smaller side-view angle (real forward pitch)',
         fa['axis_forward'] > fb['axis_forward'] + 0.02 and fa['axis_side_deg'] < fb['axis_side_deg'] - 2.0 and d[1] > 0 and d[2] < 0),
        ('normal: wrist pivot and shoulder did not move', cn['wrist_mm'] < 0.01 and cn['shoulder_mm'] < 1e-6),
        ('normal: wrist and elbow inside the rig limits, IK gaps 0', T.limits_ok(a) and a['ik_gap_mm'] < 0.01 and a['turn_gap_deg'] < 0.01),
        ('normal: no mesh self / arm-hand / mesh-katana intersections', a['self_all'] + a['arm_vs_hand'] + a['mesh_vs_sword'] == 0),
        ('grip: katana fixed in Hand.R, rigid hand vertices and finger bones unchanged (GRIP CLOSE 0 / 0.5 / 0.7 / 1)',
         cn['sword_in_hand_max_abs'] < 1e-5 and all(C['presets'][g]['hand_rigid_in_hand_max_mm'] < 0.01 and
                                                    C['presets'][g]['fingers_in_hand_max_abs'] < 1e-5 for g in grip)),
        ('GRIP CLOSE sweep at normal: no intersections', all(r['self_all'] + r['mesh_vs_sword'] + r['arm_vs_sword'] == 0 for r in J['grip_sweep'])),
        ('forward, forward_exact, ready, finish: every mesh vertex, wrist, elbow, hand turn identical to v02',
         all(C['presets'][p]['mesh_world_max_mm'] < 1e-3 and C['presets'][p]['wrist_mm'] < 1e-3 and C['presets'][p]['elbow_mm'] < 1e-3
             and C['presets'][p]['hand_turn_deg'] < 1e-3 for p in ends)),
        ('SWORD POSE sweeps differ from v02 only below 0.25', pose_ok),
        ('SWING CHECK (POSE 0) sweeps differ from v02 only below 0.5 (0..0.25 = normal itself, 0.25..0.5 = normal -> ready)',
         all(r is None or r[1] < 0.5 for r in chk)),
        ('all dial sweeps: inside the limits, target reached (gap < 0.01 mm / 0.01 deg), no intersections',
         all(s['all_inside'] and s['hits'] == 0 and s['max_gap_mm'] < 0.01 and s['max_turn_gap'] < 0.01 for s in J['sweep_summary'])),
        ('user offset round trip returns', max(J['offset_roundtrip_mm']) < 1e-3),
    ]
    X['checks'] = [(n, bool(ok)) for n, ok in checks]
    log('--- transitions from normal (fine sweeps, 0.0025 dial steps): v02 -> v03')
    for l in ('SWORD POSE view fine 0..0.25', 'SWING CHECK fine 0.25..0.5 (POSE 0)'):
        sa, sb, _ = sweep(l)
        log('  %-36s max hand step %.3f -> %.3f deg, max swivel step %.3f -> %.3f deg, max elbow step %.2f -> %.2f mm, max tip step %.2f -> %.2f mm | '
            'twist max %+.2f -> %+.2f, dev max %+.2f -> %+.2f, flex min %+.2f -> %+.2f | max turn gap %.3f -> %.3f deg, collisions %d -> %d' % (
                l, sb['max_hand_step'], sa['max_hand_step'], sb['max_swivel_step'], sa['max_swivel_step'], sb['max_elbow_step_mm'],
                sa['max_elbow_step_mm'], sb['max_tip_step_mm'], sa['max_tip_step_mm'], sb['twist'][1], sa['twist'][1], sb['dev'][1], sa['dev'][1],
                sb['flex'][0], sa['flex'][0], sb['max_turn_gap'], sa['max_turn_gap'], sb['hits'], sa['hits']))
    log('--- acceptance checks')
    for n, ok in X['checks']:
        log('  %s  %s' % ('PASS' if ok else 'FAIL', n))
    log('  => %d of %d passed' % (sum(ok for _, ok in X['checks']), len(X['checks'])))

with open(os.path.join(F.EVID, 'RA_fwd_measure_%s.json' % TAG), 'w') as f:
    json.dump(X, f, indent=1)
with open(os.path.join(F.EVID, 'RA_tip_verify_%s_log.txt' % TAG), 'w', encoding='utf-8') as f:
    f.write('\n'.join(LOG) + '\n')
print('wrote', os.path.join(F.EVID, 'RA_fwd_measure_%s.json' % TAG))
