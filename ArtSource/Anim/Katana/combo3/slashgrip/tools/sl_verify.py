"""Verification of Combo3_keyposes_v03_slashgrip.blend after re-opening it (read-only; nothing is saved).

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v03_slashgrip.blend --python slashgrip/tools/sl_verify.py -- POSES.json GRIP.json

Per key pose at its scene frame: keyed values against the solution, dial value, screen positions / blade line / screen blade length /
edge side against the v03 reference readings, wrist angles and limits, IK gaps (measured + rig read-outs), intersections (hand /
katana, arm / katana, self), blade-forearm angle, hand shape against the approved grip (katana in the hand, finger bones, rigid hand
vertices).  Continuity between neighbouring poses.  In-between frames (LINEAR placeholders, informative).  The same quantities of the
v02 file are taken from evidence/C3v2_verify.json (measured by tools/c3v2_verify.py on the re-opened v02 file) for the comparison table.
-> slashgrip/evidence/SL_verify.json
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, json, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import sl_lib as S
import sl_meas as M
L, A, T, V = S.L, S.A, S.T, S.V
rig, pb = S.rig, S.pb
args = sys.argv[sys.argv.index('--') + 1:]
sol = json.load(open(args[0], encoding='utf-8'))
grip = json.load(open(args[1], encoding='utf-8'))
ref = json.load(open(S.REF3, encoding='utf-8'))
poses = ref['poses']
v2 = {r['id']: r for r in json.load(open(os.path.join(S.C3, 'evidence', 'C3v2_verify.json'), encoding='utf-8'))['poses']}
scn = bpy.context.scene
TOL = 5.0


def qang(a, b):
    d = math.degrees(Quaternion(a).rotation_difference(Quaternion(b)).angle)
    return min(d, 360.0 - d)


def wq(bone):
    return list((rig.matrix_world @ pb[bone].matrix).to_quaternion())


def iso_len(a, b):
    return math.hypot((b[0] - a[0]) * 16.0, (b[1] - a[1]) * 9.0)


out = dict(file=bpy.data.filepath, sha256=T.sha(bpy.data.filepath), blender=bpy.app.version_string)
act = rig.animation_data.action
fcs = S.fcurves_of(act)
drv = list(rig.animation_data.drivers)
skd = list(S.ob.data.shape_keys.animation_data.drivers) if S.ob.data.shape_keys.animation_data else []
dial = rig.constraints[S.DIAL_SLASH]
dial_fc = [fc for fc in fcs if S.DIAL_SLASH in fc.data_path]
out['reopen'] = dict(autoexec=bpy.context.preferences.filepaths.use_scripts_auto_execute, autoexec_fail=bpy.app.autoexec_fail,
                     fps=scn.render.fps, frame_range=(scn.frame_start, scn.frame_end), frame_current=scn.frame_current, rig_mode=rig.mode,
                     active_bone=rig.data.bones.active.name if rig.data.bones.active else None, action=act.name, fake_user=act.use_fake_user,
                     fcurves=[(fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in fcs],
                     key_frames=sorted({int(round(k.co.x)) for fc in fcs for k in fc.keyframe_points}),
                     interpolation=sorted({k.interpolation for fc in fcs for k in fc.keyframe_points}),
                     markers=sorted((m.frame, m.name) for m in scn.timeline_markers), texts=sorted(t.name for t in bpy.data.texts),
                     actions=sorted(a.name for a in bpy.data.actions),
                     drivers=len(drv), drivers_valid=sum(1 for d in drv if d.is_valid), drivers_python=sum(1 for d in drv if d.driver.type == 'SCRIPTED'),
                     shape_key_drivers=[(d.data_path, d.driver.type, d.is_valid) for d in skd], shape_keys=[k.name for k in S.ob.data.shape_keys.key_blocks],
                     object_constraints=[(c.name, c.type, round(c.eval_time, 4)) for c in rig.constraints], scene_camera=scn.camera.name,
                     dial_fcurve=[(fc.data_path, [(k.co.x, round(k.co.y, 4)) for k in fc.keyframe_points]) for fc in dial_fc],
                     slash_action_keys=sorted({round(k.co.x, 3) for fc in S.fcurves_of(bpy.data.actions[S.ACT_SLASH]) for k in fc.keyframe_points}),
                     finger_or_socket_keys_in_pose_action=[fc.data_path for fc in fcs if S.SOCK in fc.data_path or any(b in fc.data_path for b in S.FINGER_BONES)],
                     mesh=dict(arm_verts=len(S.ob.data.vertices), katana_verts=len(S.sword.data.vertices)))
print('SLV reopen', json.dumps(out['reopen'], ensure_ascii=False)[:3000])

fr = M.Frame()
scn.frame_set(poses[0]['scene_frame'])
L.update()


def grip_state():
    Mh = rig.matrix_world @ pb['Hand.R'].matrix
    Mi = Mh.inverted()
    co = S.eval_world()
    loc = (co - np.array(Mh.translation)) @ np.array(Mh.to_3x3())
    return dict(sih=np.array(Mi @ S.sword.matrix_world), fingers={b: np.array(Mi @ rig.matrix_world @ pb[b].matrix) for b in S.FINGER_BONES}, rigid=loc[T.HAND_RIGID])


G0 = grip_state()
out['approved_grip_check_frame0'] = float(np.abs(G0['sih'] - np.array(L.SIH)).max())
idle = poses[0]
N0 = T.state(with_mesh=True)
IDLE_SCR = dict(guard=[N0['guard_screen'][0] * 100, N0['guard_screen'][1] * 100], hand=[N0['hand_centroid_screen'][0] * 100, N0['hand_centroid_screen'][1] * 100])
rows, states = [], []
Yh = Vector((0, 1, 0))
for P in poses:
    pid, f = P['id'], P['scene_frame']
    scn.frame_set(f)
    L.update()
    s = T.state(with_mesh=True)
    m = V.measure()
    ch, want = L.get_channels(), sol[pid]['channels']
    q, qw = Quaternion(ch['quat']), Quaternion(want['quat'])
    if q.dot(qw) < 0:
        qw.negate()
    key_err = max(max(abs(a - b) for a, b in zip(ch['loc'], want['loc'])), max(abs(a - b) for a, b in zip(q, qw)), max(abs(a - b) for a, b in zip(ch['pole'], want['pole'])),
                  abs(dial.eval_time - float(want.get('dial', 0.0))))
    g = grip_state()
    k = T.collisions()
    fr.eval()
    rep = fr.report(area=True)
    bc, who = L.body_clearance(m)
    scr = dict(tip=s['tip_screen'], guard=s['guard_screen'], wrist=s['wrist_screen'], hand=s['hand_centroid_screen'], elbow=s['elbow_screen'], pommel=T.screen(m['pommel']))
    scr = {kk: ([v[0] * 100, v[1] * 100, v[2]] if v[2] > 1e-4 else None) for kk, v in scr.items()}
    # the tip is read from the katana object itself
    ts = L.scr(m['tip'])
    scr['tip'] = list(ts) if ts else None
    gs = L.scr(m['guard'])
    scr['guard'] = list(gs) if gs else None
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
                blade['length_ratio'] = iso_len(bs[0], bs[1]) / max(iso_len(rb[0], rb[1]), 1e-6)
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
    dir3 = None
    if P.get('dir'):
        dir3 = math.degrees(m['chord'].angle(Vector(P['dir']).normalized()))
    ang = dict(twist=s['twist'], flex=s['flex'], dev=s['dev'], elbow=s['elbow_flex'])
    margin = {kk: min(ang[kk] - L.LIMS[kk][0], L.LIMS[kk][1] - ang[kk]) for kk in ang}
    Mh = m['Mh']
    sih = Mh.inverted() @ S.sword.matrix_world
    Kh = (sih.to_3x3() @ Vector((0, 0, 1))).normalized()
    st = dict(twist=ang['twist'], swivel=s['swivel'], elbow=ang['elbow'], E=L.vec(m['elbow']), W=L.vec(m['wrist']), hq=list(Mh.to_quaternion()), fq=wq(A.FORE), uq=wq(A.UPPER))
    states.append(st)
    tipd = diff.get('tip')
    row = dict(id=pid, frame=f, ref_frame=P['ref_frame'], label=P['label'], phase=P['phase'], resolved=bool(sol[pid].get('resolved')), dial=dial.eval_time, key_err=key_err,
               screen=scr, diff=diff, tip_within_5=(None if not tipd else (abs(tipd['d'][0]) <= TOL and abs(tipd['d'][1]) <= TOL)), blade=blade, fore=fore,
               flat_visibility=V.flat_visibility(m), look=P.get('look'), flatN_diff_deg=flatn, edge_side=edge_side, dir3d_diff_deg=dir3,
               chord_heading_deg=math.degrees(math.atan2(m['chord'].x, m['chord'].y)), chord_elev_deg=math.degrees(math.asin(max(-1, min(1, m['chord'].z)))),
               fore_heading_deg=math.degrees(math.atan2(m['fore_dir'].x, m['fore_dir'].y)), fore_elev_deg=math.degrees(math.asin(max(-1, min(1, m['fore_dir'].z)))),
               angles=ang, margin=margin, limits_ok=T.limits_ok(s), swivel=s['swivel'], reach=s['reach'], upper_len=s['upper_len'], fore_len=s['fore_len'],
               blade_fore_deg=m['blade_fore_deg'], handle_fore_deg=math.degrees(m['axis'].angle(m['fore_dir'])), handle_vs_finger_axis_deg=math.degrees(Kh.angle(Yh)),
               gap_mm=s['ik_gap_mm'], turn_deg=s['turn_gap_deg'], readout_gap_mm=s['readout_gap_mm'], readout_turn_deg=s['readout_turn_deg'],
               collisions=k, contact=rep, body_clear_m=bc, body_clear_part=who,
               grip=dict(sword_in_hand_maxdiff=float(np.abs(g['sih'] - G0['sih']).max()), grip_rot_deg=m['grip_rot_deg'], grip_shift_mm=m['grip_shift_mm'],
                         finger_bone_maxdiff=float(max(np.abs(g['fingers'][b] - G0['fingers'][b]).max() for b in S.FINGER_BONES)),
                         rigid_hand_vert_max_mm=float(np.linalg.norm(g['rigid'] - G0['rigid'], axis=1).max() * 1000)),
               world={kk: L.vec(m[kk]) for kk in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')}, chord=L.vec(m['chord']), edge=L.vec(m['edge']), flat=L.vec(m['flat']),
               hand_depth=m['hand'].y - L.EYE.y, state=st)
    # the same pose in the v02 file (from its own verification)
    o = v2[pid]
    row['v02'] = dict(tip=o['screen'].get('tip'), guard=o['screen'].get('guard'), tip_d=(o['diff'].get('tip') or {}).get('d'), guard_d=(o['diff'].get('guard') or {}).get('d'),
                      blade_angle=(o.get('blade') or {}).get('rig_angle'), blade_angle_diff=(o.get('blade') or {}).get('angle_diff'), length_ratio=(o.get('blade') or {}).get('length_ratio'),
                      flat_visibility=o.get('flat_visibility'), edge_side_diff=(o.get('edge_side') or {}).get('angle_diff'), angles=o['angles'], swivel=o['swivel'],
                      blade_fore_deg=o['blade_fore_deg'], chord=o['chord'], margin=min(o['margin'].values()),
                      chord_heading_deg=math.degrees(math.atan2(o['chord'][0], o['chord'][1])), chord_elev_deg=math.degrees(math.asin(max(-1, min(1, o['chord'][2])))),
                      hand_turn_deg=qang(o['state']['hq'], st['hq']), wrist_move_mm=(Vector(o['state']['W']) - Vector(st['W'])).length * 1000,
                      elbow_move_mm=(Vector(o['state']['E']) - Vector(st['E'])).length * 1000, blade_3d_turn_deg=math.degrees(Vector(o['chord']).angle(m['chord'])))
    rows.append(row)
    print('SLV %s f%-2d dial %.2f key_err %.1e | guard %s tip %s (d %s, in5 %s) | blade ang ref %s rig %s len %s | tw %+6.1f fx %+6.1f dv %+6.1f el %5.1f margin %.2f ok %s | gap %.4f mm %.4f deg | '
          'coll %s hand-katana %d arm-katana %d self %d min %.3f mm | blade-fore %.0f | grip dM %.1e rigid %.3f mm' % (
              pid, f, dial.eval_time, key_err, scr['guard'] and [round(x, 1) for x in scr['guard'][:2]], scr['tip'] and [round(x, 1) for x in scr['tip'][:2]],
              tipd and [round(x, 1) for x in tipd['d']], row['tip_within_5'],
              blade and blade.get('ref_angle') is not None and round(blade['ref_angle']), blade and blade.get('rig_angle') is not None and round(blade['rig_angle']),
              blade and blade.get('length_ratio') and round(blade['length_ratio'], 2),
              ang['twist'], ang['flex'], ang['dev'], ang['elbow'], min(margin.values()), row['limits_ok'], row['gap_mm'], row['turn_deg'],
              [k[q_] for q_ in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')], rep['hand_vs_katana_tri_pairs'], rep['arm_vs_katana_tri_pairs'], rep['self_tri_pairs'],
              min(rep['min_sd_hand_to_katana_mm'], rep['min_sd_katana_to_hand_mm']), row['blade_fore_deg'], row['grip']['sword_in_hand_maxdiff'], row['grip']['rigid_hand_vert_max_mm']))
    sys.stdout.flush()
out['poses'] = rows

cont = []
for i in range(len(poses) - 1):
    a, b = states[i], states[i + 1]
    oa, ob_ = v2[poses[i]['id']]['state'], v2[poses[i + 1]['id']]['state']
    cont.append(dict(pair='%s→%s' % (poses[i]['id'], poses[i + 1]['id']), frames=poses[i + 1]['scene_frame'] - poses[i]['scene_frame'],
                     upper_turn=qang(a['uq'], b['uq']), fore_turn=qang(a['fq'], b['fq']), hand_turn=qang(a['hq'], b['hq']),
                     elbow_mm=(Vector(a['E']) - Vector(b['E'])).length * 1000, wrist_mm=(Vector(a['W']) - Vector(b['W'])).length * 1000,
                     twist_change=abs(a['twist'] - b['twist']), swivel_change=abs(V.ang_diff(a['swivel'], b['swivel'])), dial=(rows[i]['dial'], rows[i + 1]['dial']),
                     v02=dict(upper_turn=qang(oa['uq'], ob_['uq']), fore_turn=qang(oa['fq'], ob_['fq']), hand_turn=qang(oa['hq'], ob_['hq']),
                              elbow_mm=(Vector(oa['E']) - Vector(ob_['E'])).length * 1000, twist_change=abs(oa['twist'] - ob_['twist']),
                              swivel_change=abs(V.ang_diff(oa['swivel'], ob_['swivel'])))))
out['continuity'] = cont

scan = []
for f in range(scn.frame_start, scn.frame_end + 1):
    scn.frame_set(f)
    L.update()
    s = T.state()
    fr.eval()
    hk = len(fr.hbvh.overlap(S._SBVH))
    k = T.collisions()
    ang = dict(twist=s['twist'], flex=s['flex'], dev=s['dev'], elbow=s['elbow_flex'])
    scan.append(dict(frame=f, key=f in out['reopen']['key_frames'], dial=dial.eval_time, gap_mm=s['ik_gap_mm'], turn_deg=s['turn_gap_deg'], limits_ok=T.limits_ok(s),
                     hand_vs_katana=hk, collisions=k['self_all'] + k['arm_vs_hand'] + k['mesh_vs_sword'] + k['arm_vs_sword']))
out['inbetween_scan'] = scan
nk = [x for x in scan if not x['key']]
print('SLV in-between frames (LINEAR placeholders, informative): %d of %d non-key frames have a turn gap > 0.5 deg (worst %.1f deg), frames with intersections %d (hand/katana %d)' % (
    sum(1 for x in nk if x['turn_deg'] > 0.5), len(nk), max(x['turn_deg'] for x in nk), sum(1 for x in nk if x['collisions']), sum(1 for x in nk if x['hand_vs_katana'])))

R = rows
idle_rows = [r for r in R if abs(r['dial']) < 1e-9]
checks = dict(
    keys_match_solution=max(r['key_err'] for r in R) < 1e-5, max_key_err=max(r['key_err'] for r in R),
    all_limits_ok=all(r['limits_ok'] for r in R), min_limit_margin_deg=min(min(r['margin'].values()) for r in R),
    max_gap_mm=max(r['gap_mm'] for r in R), max_turn_deg=max(r['turn_deg'] for r in R),
    max_readout_gap_mm=max(r['readout_gap_mm'] for r in R), max_readout_turn_deg=max(r['readout_turn_deg'] for r in R),
    intersections_total=sum(r['collisions'][q_] for r in R for q_ in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')),
    hand_vs_katana_total=sum(r['contact']['hand_vs_katana_tri_pairs'] for r in R), arm_vs_katana_total=sum(r['contact']['arm_vs_katana_tri_pairs'] for r in R),
    self_total=sum(r['contact']['self_tri_pairs'] for r in R),
    dial_zero_poses=[r['id'] for r in idle_rows],
    dial_zero_sword_in_hand_maxdiff=max(r['grip']['sword_in_hand_maxdiff'] for r in idle_rows), dial_zero_finger_bone_maxdiff=max(r['grip']['finger_bone_maxdiff'] for r in idle_rows),
    dial_zero_rigid_vert_max_mm=max(r['grip']['rigid_hand_vert_max_mm'] for r in idle_rows), dial_zero_grip_rot_max_deg=max(r['grip']['grip_rot_deg'] for r in idle_rows),
    bone_len_dev_mm=max(max(abs(r['upper_len'] - A.L_UP), abs(r['fore_len'] - A.L_FORE)) for r in R) * 1000,
    min_body_clear_m=min(r['body_clear_m'] for r in R), tip_inside_5=[r['id'] for r in R if r['tip_within_5']], tip_outside_5=[r['id'] for r in R if r['tip_within_5'] is False],
    dirty=bpy.data.is_dirty)
out['checks'] = checks
print('SLV checks', json.dumps(checks))
with open(os.path.join(S.EVID, 'SL_verify.json'), 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1, default=str)
print('SLV_DONE')
