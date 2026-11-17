"""Verification of Combo3_keyposes_v02.blend after re-opening it (read-only; nothing is saved).

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v02.blend --python tools/c3v2_verify.py -- work/v02_solved.json [work/keyposes_solved.json]

Every key pose at its scene frame: keyed values, screen positions and the BLADE LINE (direction guard -> tip on screen) against the v02
reference readings, right wrist / forearm direction, which way the blade faces (flat visibility, edge side), wrist angles and limits, IK gaps (measured + rig read-outs), mesh /
katana intersections, grip unchanged, bone lengths; continuity between neighbouring poses (turn of upper arm / forearm / hand, elbow
travel, forearm rotation, swivel).  With the v01 solution as second argument the same continuity table is made for the v01 poses
(applied to this rig in memory) together with how far every pose moved from v01.  -> evidence/C3v2_verify.json
(Fingerprint against v03: run tools/c3_verify.py -- fingerprint OUT.json on this file.)
"""
import bpy, os, sys, json, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c3v2_lib as V
L, A, T = V.L, V.A, V.T
args = sys.argv[sys.argv.index('--') + 1:]
scn, rig, pb = T.scn, T.rig, T.pb
sol = json.load(open(args[0], encoding='utf-8'))
sol1 = json.load(open(args[1], encoding='utf-8')) if len(args) > 1 else None
ref = V.load_ref()
poses = ref['poses']


def fcurves(act):
    return [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]


def qang(a, b):
    d = math.degrees(Quaternion(a).rotation_difference(Quaternion(b)).angle)
    return min(d, 360.0 - d)


def wq(bone):
    return list((rig.matrix_world @ pb[bone].matrix).to_quaternion())


def arm_state(m):
    return dict(twist=m['ang']['twist'], swivel=m['swivel'], elbow=m['ang']['elbow'], E=L.vec(m['elbow']), W=L.vec(m['wrist']),
                hq=list(m['Mh'].to_quaternion()), fq=wq(A.FORE), uq=wq(A.UPPER), tip=(list(L.scr(m['tip'])) if L.scr(m['tip']) else None),
                guard=(list(L.scr(m['guard'])) if L.scr(m['guard']) else None), flex=m['ang']['flex'], dev=m['ang']['dev'],
                flat_vis=V.flat_visibility(m), edge_ang=V.edge_scr_angle(m), blade=(lambda b: (V.scr_angle(b[0], b[1]) if b else None))(V.blade_scr(m)),
                margin=min(m['margin'].values()), chord=L.vec(m['chord']), edge=L.vec(m['edge']))


def continuity(states):
    rows = []
    for i in range(len(poses) - 1):
        a, b = states[i], states[i + 1]
        rows.append(dict(pair='%s→%s' % (poses[i]['id'], poses[i + 1]['id']), frames=poses[i + 1]['scene_frame'] - poses[i]['scene_frame'],
                         upper_turn=qang(a['uq'], b['uq']), fore_turn=qang(a['fq'], b['fq']), hand_turn=qang(a['hq'], b['hq']),
                         elbow_mm=(Vector(a['E']) - Vector(b['E'])).length * 1000, wrist_mm=(Vector(a['W']) - Vector(b['W'])).length * 1000,
                         twist_change=abs(a['twist'] - b['twist']), swivel_change=abs(V.ang_diff(a['swivel'], b['swivel'])),
                         elbow_flex=(a['elbow'], b['elbow'])))
    return rows


out = dict(file=bpy.data.filepath, sha256=T.sha(bpy.data.filepath), blender=bpy.app.version_string)
act = rig.animation_data.action
fcs = fcurves(act)
drv = rig.animation_data.drivers
out['reopen'] = dict(autoexec=bpy.context.preferences.filepaths.use_scripts_auto_execute, autoexec_fail=bpy.app.autoexec_fail,
                     fps=scn.render.fps, fps_base=scn.render.fps_base, frame_range=(scn.frame_start, scn.frame_end), frame_current=scn.frame_current,
                     rig_mode=rig.mode, active_bone=rig.data.bones.active.name if rig.data.bones.active else None,
                     action=act.name, action_users=act.users, fake_user=act.use_fake_user, fcurves=[(fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in fcs],
                     key_frames=sorted({int(round(k.co.x)) for fc in fcs for k in fc.keyframe_points}),
                     interpolation=sorted({k.interpolation for fc in fcs for k in fc.keyframe_points}),
                     markers=sorted((m.frame, m.name) for m in scn.timeline_markers), text='README_Combo3_KeyPoses_v02' in bpy.data.texts,
                     actions=sorted(a.name for a in bpy.data.actions),
                     drivers=len(drv), drivers_valid=sum(1 for d in drv if d.is_valid), drivers_python=sum(1 for d in drv if d.driver.type == 'SCRIPTED'),
                     dials=[(c.name, c.eval_time) for c in rig.constraints], scene_camera=scn.camera.name,
                     socket_keys=[fc.data_path for fc in fcs if V.SOCK in fc.data_path], finger_keys=[fc.data_path for fc in fcs if any(b in fc.data_path for b in V.FINGERS)])
print('C3V2VERIFY reopen', json.dumps(out['reopen'], ensure_ascii=False))

scn.frame_set(poses[0]['scene_frame'])
L.update()


def grip_state():
    Mh = rig.matrix_world @ pb['Hand.R'].matrix
    Mi = Mh.inverted()
    co, _ = T.mesh_eval()
    loc = (co - np.array(Mh.translation)) @ np.array(Mh.to_3x3())
    return dict(sih=np.array(Mi @ T.sword.matrix_world), fingers={b: np.array(Mi @ rig.matrix_world @ pb[b].matrix) for b in V.FINGERS},
                rigid=loc[T.HAND_RIGID], close=rig.constraints[A.DIAL_CLOSE].eval_time)


G0 = grip_state()
out['approved_grip_check'] = float(np.abs(G0['sih'] - np.array(L.SIH)).max())
idle = poses[0]
N0 = T.state(with_mesh=True)
IDLE_SCR = dict(guard=[N0['guard_screen'][0] * 100, N0['guard_screen'][1] * 100], hand=[N0['hand_centroid_screen'][0] * 100, N0['hand_centroid_screen'][1] * 100])
rows, states = [], []
for P in poses:
    f = P['scene_frame']
    scn.frame_set(f)
    L.update()
    s = T.state(with_mesh=True)
    m = V.measure()
    ch, want = L.get_channels(), sol[P['id']]['channels']
    q, qw = Quaternion(ch['quat']), Quaternion(want['quat'])
    if q.dot(qw) < 0:
        qw.negate()
    key_err = max(max(abs(a - b) for a, b in zip(ch['loc'], want['loc'])), max(abs(a - b) for a, b in zip(q, qw)), max(abs(a - b) for a, b in zip(ch['pole'], want['pole'])))
    g = grip_state()
    k = T.collisions()
    bc, who = L.body_clearance(m)
    scr = dict(tip=s['tip_screen'], guard=s['guard_screen'], wrist=s['wrist_screen'], hand=s['hand_centroid_screen'], elbow=s['elbow_screen'], pommel=T.screen(m['pommel']))
    scr = {kk: ([v[0] * 100, v[1] * 100, v[2]] if v[2] > 1e-4 else None) for kk, v in scr.items()}
    diff = {}
    for kk in ('tip', 'guard', 'hand', 'pommel', 'wrist'):
        v = P.get(kk)
        if v and v[0] is not None and scr[kk]:
            diff[kk] = dict(ref=[v[0], v[1]], status=v[2], rig=scr[kk][:2], d=[scr[kk][0] - v[0], scr[kk][1] - v[1]])
            if P.get('guard_relative_to_idle') and kk in ('guard', 'hand'):
                tx, ty = IDLE_SCR[kk][0] + v[0] - idle[kk][0], IDLE_SCR[kk][1] + v[1] - idle[kk][1]
                diff[kk]['d_vs_shifted_target'] = [scr[kk][0] - tx, scr[kk][1] - ty]
    rb, bs = V.ref_blade(P), V.blade_scr(m)
    blade = None
    if rb:
        blade = dict(kind=rb[2], ref_from=rb[0], ref_to=rb[1], ref_angle=V.scr_angle(rb[0], rb[1]))
        if bs:
            blade.update(rig_from=list(bs[0][:2]), rig_to=list(bs[1][:2]), rig_angle=V.scr_angle(bs[0], bs[1]), rig_fraction=bs[2])
            blade['angle_diff'] = V.ang_diff(blade['rig_angle'], blade['ref_angle'])
            if rb[2] == 'tip' and bs[2] == 1.0:
                iso = lambda a, b: math.hypot((b[0] - a[0]) * 16, (b[1] - a[1]) * 9)
                blade['length_ratio'] = iso(bs[0], bs[1]) / max(iso(rb[0], rb[1]), 1e-6)
    elif bs:
        blade = dict(kind='none', rig_from=list(bs[0][:2]), rig_to=list(bs[1][:2]), rig_angle=V.scr_angle(bs[0], bs[1]), rig_fraction=bs[2])
    fore = None
    if P.get('fore') and P.get('wrist'):
        fp = L.scr(m['wrist'] + (m['elbow'] - m['wrist']) * 0.5)
        if fp and scr['wrist']:
            fore = dict(ref_angle=V.scr_angle(P['fore'], P['wrist']), rig_angle=V.scr_angle(fp, scr['wrist']), status=P['fore'][2])
            fore['angle_diff'] = V.ang_diff(fore['rig_angle'], fore['ref_angle'])
    flatn = None
    if P.get('flatN'):
        n = Vector(P['flatN'][:3])
        n = n - m['chord'] * n.dot(m['chord'])
        if n.length > 0.2:
            flatn = math.degrees(m['flat'].angle(n.normalized()))
    edge_side = None
    ea = V.edge_scr_angle(m)
    if P.get('edge_scr') and ea is not None:
        edge_side = dict(ref_angle=P['edge_scr'][0], rig_angle=ea, angle_diff=V.ang_diff(ea, P['edge_scr'][0]))
    elif ea is not None:
        edge_side = dict(rig_angle=ea)
    ang = dict(twist=s['twist'], flex=s['flex'], dev=s['dev'], elbow=s['elbow_flex'])
    margin = {kk: min(ang[kk] - L.LIMS[kk][0], L.LIMS[kk][1] - ang[kk]) for kk in ang}
    st = arm_state(m)
    states.append(st)
    row = dict(id=P['id'], frame=f, ref_frame=P['ref_frame'], label=P['label'], phase=P['phase'], key_err=key_err, screen=scr, diff=diff, blade=blade, fore=fore,
               flat_visibility=V.flat_visibility(m), look=P.get('look'), flatN_diff_deg=flatn, edge_side=edge_side, angles=ang, margin=margin, limits_ok=T.limits_ok(s),
               swivel=s['swivel'], reach=s['reach'], upper_len=s['upper_len'], fore_len=s['fore_len'], blade_fore_deg=m['blade_fore_deg'],
               gap_mm=s['ik_gap_mm'], turn_deg=s['turn_gap_deg'], readout_gap_mm=s['readout_gap_mm'], readout_turn_deg=s['readout_turn_deg'],
               collisions=k, body_clear_m=bc, body_clear_part=who,
               grip=dict(sword_in_hand_maxdiff=float(np.abs(g['sih'] - G0['sih']).max()), grip_rot_deg=m['grip_rot_deg'],
                         finger_bone_maxdiff=float(max(np.abs(g['fingers'][b] - G0['fingers'][b]).max() for b in V.FINGERS)),
                         rigid_hand_vert_max_mm=float(np.linalg.norm(g['rigid'] - G0['rigid'], axis=1).max() * 1000), grip_close=g['close']),
               world={kk: L.vec(m[kk]) for kk in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')}, chord=L.vec(m['chord']), edge=L.vec(m['edge']), flat=L.vec(m['flat']),
               hand_depth=m['hand'].y - L.EYE.y, state=st)
    rows.append(row)
    print('C3V2VERIFY %s f%-2d key_err %.1e | guard %s tip %s | blade ang ref %s rig %s | tw %+6.1f fx %+6.1f dv %+6.1f el %5.1f margin %.2f ok %s | gap %.4f mm %.4f deg (readout %.3f / %.3f) | coll %s '
          'hand-katana %.3f mm | grip %.1e %.1e %.4f mm | body %.3f' % (
              P['id'], f, key_err, scr['guard'] and [round(x, 1) for x in scr['guard'][:2]], scr['tip'] and [round(x, 1) for x in scr['tip'][:2]],
              blade and blade.get('ref_angle') is not None and round(blade['ref_angle']), blade and blade.get('rig_angle') is not None and round(blade['rig_angle']),
              ang['twist'], ang['flex'], ang['dev'], ang['elbow'], min(margin.values()), row['limits_ok'], row['gap_mm'], row['turn_deg'], row['readout_gap_mm'], row['readout_turn_deg'],
              [k[q_] for q_ in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')], k['min_hand_to_sword_mm'],
              row['grip']['sword_in_hand_maxdiff'], row['grip']['finger_bone_maxdiff'], row['grip']['rigid_hand_vert_max_mm'], bc))
out['poses'] = rows
out['continuity_v02'] = continuity(states)

if sol1:                 # the v01 poses applied to this rig in memory (nothing saved): continuity of v01 and how far every pose moved
    st1 = []
    for P in poses:
        scn.frame_set(P['scene_frame'])
        L.set_channels(sol1[P['id']]['channels'])
        m = V.measure()
        st1.append(arm_state(m))
    out['continuity_v01'] = continuity(st1)
    ch = []
    for P, a, b in zip(poses, st1, states):
        d = dict(id=P['id'], hand_turn_deg=qang(a['hq'], b['hq']), wrist_move_mm=(Vector(a['W']) - Vector(b['W'])).length * 1000,
                 elbow_move_mm=(Vector(a['E']) - Vector(b['E'])).length * 1000, v01_tip=a['tip'], v02_tip=b['tip'], v01_guard=a['guard'], v02_guard=b['guard'],
                 v01_wrist=dict(twist=a['twist'], flex=a['flex'], dev=a['dev'], elbow=a['elbow'], swivel=a['swivel'], margin=a['margin']),
                 v01_flat_vis=a['flat_vis'], v01_edge_ang=a['edge_ang'], v01_blade_ang=a['blade'], v01_chord=a['chord'], v01_edge=a['edge'],
                 blade_3d_turn_deg=math.degrees(Vector(a['chord']).angle(Vector(b['chord']))), edge_3d_turn_deg=math.degrees(Vector(a['edge']).angle(Vector(b['edge']))))
        rb = V.ref_blade(P)
        if rb and a['blade'] is not None:
            d['v01_blade_angle_diff'] = V.ang_diff(a['blade'], V.scr_angle(rb[0], rb[1]))
        if P.get('edge_scr') and a['edge_ang'] is not None:
            d['v01_edge_side_diff'] = V.ang_diff(a['edge_ang'], P['edge_scr'][0])
        for kk in ('guard', 'tip'):
            v = P.get(kk)
            if v and v[0] is not None and a[kk]:
                d['v01_%s_diff' % kk] = [a[kk][0] - v[0], a[kk][1] - v[1]]
        ch.append(d)
    out['change_from_v01'] = ch
    scn.frame_set(poses[0]['scene_frame'])

scan = []
for f in range(scn.frame_start, scn.frame_end + 1):
    scn.frame_set(f)
    L.update()
    s = T.state()
    k = T.collisions()
    ang = dict(twist=s['twist'], flex=s['flex'], dev=s['dev'], elbow=s['elbow_flex'])
    scan.append(dict(frame=f, key=f in out['reopen']['key_frames'], gap_mm=s['ik_gap_mm'], turn_deg=s['turn_gap_deg'], limits_ok=T.limits_ok(s),
                     min_margin=min(min(ang[kk] - L.LIMS[kk][0], L.LIMS[kk][1] - ang[kk]) for kk in ang),
                     collisions=k['self_all'] + k['arm_vs_hand'] + k['mesh_vs_sword'] + k['arm_vs_sword']))
out['inbetween_scan'] = scan
nk = [x for x in scan if not x['key']]
print('C3V2VERIFY in-between frames (LINEAR placeholders, informative): %d of %d non-key frames have a turn gap > 0.5 deg (worst %.1f deg), reach gap worst %.2f mm, frames with intersections %d' % (
    sum(1 for x in nk if x['turn_deg'] > 0.5), len(nk), max(x['turn_deg'] for x in nk), max(x['gap_mm'] for x in nk), sum(1 for x in nk if x['collisions'])))

P_ = rows
checks = dict(
    keys_match_solution=max(r['key_err'] for r in P_) < 1e-5,
    all_limits_ok=all(r['limits_ok'] for r in P_),
    min_limit_margin_deg=min(min(r['margin'].values()) for r in P_),
    max_gap_mm=max(r['gap_mm'] for r in P_), max_turn_deg=max(r['turn_deg'] for r in P_),
    max_readout_gap_mm=max(r['readout_gap_mm'] for r in P_), max_readout_turn_deg=max(r['readout_turn_deg'] for r in P_),
    intersections_total=sum(r['collisions'][q_] for r in P_ for q_ in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')),
    grip_sword_in_hand_maxdiff=max(r['grip']['sword_in_hand_maxdiff'] for r in P_), grip_finger_bone_maxdiff=max(r['grip']['finger_bone_maxdiff'] for r in P_),
    grip_rigid_vert_max_mm=max(r['grip']['rigid_hand_vert_max_mm'] for r in P_), grip_rot_max_deg=max(r['grip']['grip_rot_deg'] for r in P_),
    min_hand_to_sword_mm=min(r['collisions']['min_hand_to_sword_mm'] for r in P_), max_hand_to_sword_mm=max(r['collisions']['min_hand_to_sword_mm'] for r in P_),
    bone_len_dev_mm=max(max(abs(r['upper_len'] - A.L_UP), abs(r['fore_len'] - A.L_FORE)) for r in P_) * 1000,
    min_body_clear_m=min(r['body_clear_m'] for r in P_), dirty=bpy.data.is_dirty)
out['checks'] = checks
print('C3V2VERIFY checks', json.dumps(checks))
os.makedirs(L.EVID, exist_ok=True)
with open(os.path.join(L.EVID, 'C3v2_verify.json'), 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1, default=str)
print('C3V2VERIFY_DONE')
