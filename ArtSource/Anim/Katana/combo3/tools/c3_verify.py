"""Verification of Combo3_keyposes_v01.blend after re-opening it (read-only; nothing is saved).

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v01.blend --python tools/c3_verify.py -- verify work/keyposes_solved.json
        every key pose at its scene frame: keyed values, screen positions (bpy_extras world_to_camera_view of the saved camera),
        reference differences, joint limits, IK reach / turn gap (measured and the rig's own read-outs), mesh / katana
        intersections, grip unchanged, bone lengths; then an informative scan of every in-between frame.
        -> evidence/C3_verify.json
  blender -b --factory-startup --disable-autoexec <any of the two files> --python tools/c3_verify.py -- fingerprint OUT.json
        hashes of everything that must be identical between RArm_SwordRig_v03.blend and the new file.
"""
import bpy, os, sys, json, math, hashlib
import numpy as np
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c3_lib as L
A, T = L.A, L.T
args = sys.argv[sys.argv.index('--') + 1:]
scn, rig, pb = T.scn, T.rig, T.pb


def H(x):
    return hashlib.sha256(np.ascontiguousarray(np.asarray(x, dtype=np.float64).round(7)).tobytes()).hexdigest()[:16]


def rna_props(o, skip=()):
    d = {}
    for p in o.bl_rna.properties:
        if p.identifier in ('rna_type',) + tuple(skip) or p.type in ('POINTER', 'COLLECTION'):
            continue
        v = getattr(o, p.identifier)
        d[p.identifier] = [round(float(x), 6) for x in v] if hasattr(v, '__len__') and not isinstance(v, str) else (round(v, 6) if isinstance(v, float) else v)
    return d


def fcurves(act):
    return [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]


def fingerprint():
    fp = {}
    fp['camera'] = {k: v for k, v in T.camera_facts().items()}
    fp['render'] = dict(engine=scn.render.engine, view=scn.view_settings.view_transform, look=scn.view_settings.look,
                        exposure=scn.view_settings.exposure, gamma=scn.view_settings.gamma, pixel=(scn.render.resolution_x, scn.render.resolution_y))
    for o in bpy.data.objects:
        d = dict(type=o.type, parent=o.parent.name if o.parent else None, parent_type=o.parent_type, parent_bone=o.parent_bone,
                 parent_inverse=H(o.matrix_parent_inverse), basis=H(o.matrix_basis), hide=(o.hide_render, o.hide_viewport),
                 modifiers=[(m.name, m.type, json.dumps(rna_props(m), sort_keys=True, default=str)) for m in o.modifiers],
                 constraints=[(c.name, c.type, json.dumps(rna_props(c), sort_keys=True, default=str)) for c in o.constraints])
        if o.type == 'MESH':
            me = o.data
            d['verts'] = H([v.co[:] for v in me.vertices])
            d['polys'] = hashlib.sha256(str([tuple(p.vertices) for p in me.polygons]).encode()).hexdigest()[:16]
            d['uv'] = [H([x.uv[:] for x in uv.data]) for uv in me.uv_layers]
            d['weights'] = hashlib.sha256(str([[(g.group, round(g.weight, 6)) for g in v.groups] for v in me.vertices]).encode()).hexdigest()[:16]
            d['groups'] = [g.name for g in o.vertex_groups]
            d['shape_keys'] = [(k.name, round(k.value, 6), H([x.co[:] for x in k.data])) for k in me.shape_keys.key_blocks] if me.shape_keys else []
            d['materials'] = [m.name if m else None for m in me.materials]
        if o.type == 'LIGHT':
            d['light'] = json.dumps(rna_props(o.data), sort_keys=True, default=str)
        if o.type == 'CAMERA':
            d['cam'] = json.dumps(rna_props(o.data), sort_keys=True, default=str)
        fp['object:' + o.name] = d
    arm = rig.data
    fp['bones'] = {b.name: (b.parent.name if b.parent else None, H(b.matrix_local), round(b.length, 7), b.use_deform) for b in arm.bones}
    fp['bone_collections'] = [(c.name, c.is_visible, sorted(b.name for b in c.bones)) for c in arm.collections_all]
    fp['pose_bones'] = {b.name: dict(rot=b.rotation_mode, locks=(tuple(b.lock_location), tuple(b.lock_rotation), tuple(b.lock_scale)),
                                     ik=(b.use_ik_limit_x, b.use_ik_limit_y, b.use_ik_limit_z, b.lock_ik_x, b.lock_ik_y, b.lock_ik_z,
                                         round(b.ik_min_x, 6), round(b.ik_max_x, 6), round(b.ik_min_y, 6), round(b.ik_max_y, 6), round(b.ik_min_z, 6), round(b.ik_max_z, 6),
                                         round(b.ik_stretch, 6)),
                                     shape=b.custom_shape.name if b.custom_shape else None,
                                     constraints=[(c.name, c.type, json.dumps(rna_props(c), sort_keys=True, default=str)) for c in b.constraints])
                        for b in rig.pose.bones}
    fp['drivers'] = [(d.data_path, d.array_index, d.driver.type, d.driver.expression, d.is_valid,
                      [(v.name, v.type, [(t.id.name if t.id else None, t.data_path, t.bone_target, t.transform_type, t.transform_space, t.rotation_mode) for t in v.targets])
                       for v in d.driver.variables], H([k.co[:] for k in d.keyframe_points])) for d in rig.animation_data.drivers]
    for name in (A.ACT_DIAL, A.ACT_CLOSE, A.ACT_POSE, A.ACT_POSE_EXACT, A.ACT_CHECK):
        act = bpy.data.actions[name]
        fp['action:' + name] = [(fc.data_path, fc.array_index, H([k.co[:] for k in fc.keyframe_points]), [k.interpolation for k in fc.keyframe_points]) for fc in fcurves(act)]
    fp['materials'] = {m.name: (m.use_nodes, [(n.bl_idname, [(i.name, [round(float(x), 6) for x in i.default_value] if hasattr(i.default_value, '__len__') else
                                                             (round(i.default_value, 6) if isinstance(i.default_value, float) else str(i.default_value)))
                                                            for i in n.inputs if hasattr(i, 'default_value')]) for n in m.node_tree.nodes] if m.node_tree else None)
                       for m in bpy.data.materials}
    fp['rig_props'] = {k: (rig[k] if isinstance(rig[k], (str, int)) else None) for k in rig.keys() if k not in ('c3_keyposes_v01', A.READ_GAP, A.READ_TURN, A.PROP_CAP)}
    fp['texts'] = {t.name: hashlib.sha256(t.as_string().encode()).hexdigest()[:16] for t in bpy.data.texts if t.name != 'README_Combo3_KeyPoses'}
    fp['varies'] = dict(fps=(scn.render.fps, scn.render.fps_base), frames=(scn.frame_start, scn.frame_end), actions=sorted(a.name for a in bpy.data.actions),
                        rig_action=rig.animation_data.action.name if rig.animation_data.action else None, markers=len(scn.timeline_markers),
                        texts=sorted(t.name for t in bpy.data.texts), file=os.path.basename(bpy.data.filepath), sha256=T.sha(bpy.data.filepath))
    return fp


if args[0] == 'fingerprint':
    T.dials(*T.PRESETS['normal'])
    with open(os.path.abspath(args[1]), 'w', encoding='utf-8') as f:
        json.dump(fingerprint(), f, indent=1, default=str)
    print('C3FP wrote', args[1], 'dirty', bpy.data.is_dirty)
    raise SystemExit(0)

# ---------------------------------------------------------------------------------------------------------------- verify
sol = json.load(open(args[1], encoding='utf-8'))
ref = L.load_ref()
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
                     markers=sorted((m.frame, m.name) for m in scn.timeline_markers), text='README_Combo3_KeyPoses' in bpy.data.texts,
                     drivers=len(drv), drivers_valid=sum(1 for d in drv if d.is_valid), drivers_python=sum(1 for d in drv if d.driver.type == 'SCRIPTED'),
                     dials=[(c.name, c.eval_time) for c in rig.constraints], dials_animated=[fc.data_path for fc in fcs if 'constraints' in fc.data_path],
                     scene_camera=scn.camera.name)
print('C3VERIFY reopen', json.dumps(out['reopen'], ensure_ascii=False))

# grip reference: the normal preset with zero control offsets = scene frame 0 (P00)
FINGERS = [b.name for b in rig.pose.bones if b.parent and (b.parent.name == 'Hand.R' or any(p.name == 'Hand.R' for p in b.parent_recursive))
           and b.name != A.SOCKET]
scn.frame_set(ref['poses'][0]['scene_frame'])
L.update()


def grip_state():
    Mh = rig.matrix_world @ pb['Hand.R'].matrix
    Mi = Mh.inverted()
    co, _ = T.mesh_eval()
    loc = (co - np.array(Mh.translation)) @ np.array(Mh.to_3x3())          # world -> Hand.R space (orthonormal)
    return dict(sih=np.array(Mi @ T.sword.matrix_world), fingers={b: np.array(Mi @ rig.matrix_world @ pb[b].matrix) for b in FINGERS},
                rigid=loc[T.HAND_RIGID], close=rig.constraints[A.DIAL_CLOSE].eval_time)


G0 = grip_state()
idle = ref['poses'][0]
N0 = T.state(with_mesh=True)
IDLE_SCR = dict(guard=[N0['guard_screen'][0] * 100, N0['guard_screen'][1] * 100], hand=[N0['hand_centroid_screen'][0] * 100, N0['hand_centroid_screen'][1] * 100])
rows = []
for P in ref['poses']:
    f = P['scene_frame']
    scn.frame_set(f)
    L.update()
    s = T.state(with_mesh=True)
    m = L.measure()
    ch, want = L.get_channels(), sol[P['id']]['channels']
    q, qw = Quaternion(ch['quat']), Quaternion(want['quat'])
    if q.dot(qw) < 0:
        qw.negate()
    key_err = max(max(abs(a - b) for a, b in zip(ch['loc'], want['loc'])), max(abs(a - b) for a, b in zip(q, qw)), max(abs(a - b) for a, b in zip(ch['pole'], want['pole'])))
    g = grip_state()
    k = T.collisions()
    bc, who = L.body_clearance(m)
    scr = dict(tip=s['tip_screen'], guard=s['guard_screen'], wrist=s['wrist_screen'], hand=s['hand_centroid_screen'], elbow=s['elbow_screen'],
               pommel=T.screen(m['pommel']))
    scr = {kk: ([v[0] * 100, v[1] * 100, v[2]] if v[2] > 1e-4 else None) for kk, v in scr.items()}
    diff = {}
    for kk in ('tip', 'guard', 'hand', 'pommel'):
        v = P.get(kk)
        if v and v[0] is not None and scr[kk]:
            diff[kk] = dict(ref=[v[0], v[1]], status=v[2], rig=scr[kk][:2], d=[scr[kk][0] - v[0], scr[kk][1] - v[1]])
            if P.get('guard_relative_to_idle') and kk in ('guard', 'hand'):
                tx, ty = IDLE_SCR[kk][0] + v[0] - idle[kk][0], IDLE_SCR[kk][1] + v[1] - idle[kk][1]
                diff[kk]['d_vs_shifted_target'] = [scr[kk][0] - tx, scr[kk][1] - ty]
    ang = dict(twist=s['twist'], flex=s['flex'], dev=s['dev'], elbow=s['elbow_flex'])
    margin = {kk: min(ang[kk] - L.LIMS[kk][0], L.LIMS[kk][1] - ang[kk]) for kk in ang}
    row = dict(id=P['id'], frame=f, ref_frame=P['ref_frame'], label=P['label'], key_err=key_err, screen=scr, diff=diff, angles=ang, margin=margin,
               limits_ok=T.limits_ok(s), swivel=s['swivel'], reach=s['reach'], upper_len=s['upper_len'], fore_len=s['fore_len'],
               gap_mm=s['ik_gap_mm'], turn_deg=s['turn_gap_deg'], readout_gap_mm=s['readout_gap_mm'], readout_turn_deg=s['readout_turn_deg'],
               collisions=k, body_clear_m=bc, body_clear_part=who,
               grip=dict(sword_in_hand_maxdiff=float(np.abs(g['sih'] - G0['sih']).max()),
                         finger_bone_maxdiff=float(max(np.abs(g['fingers'][b] - G0['fingers'][b]).max() for b in FINGERS)),
                         rigid_hand_vert_max_mm=float(np.linalg.norm(g['rigid'] - G0['rigid'], axis=1).max() * 1000), grip_close=g['close']),
               world={kk: L.vec(m[kk]) for kk in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')}, chord=L.vec(m['chord']), edge=L.vec(m['edge']),
               hand_depth=m['hand'].y - L.EYE.y, tip_analytic=(list(L.scr(m['tip'])) if L.scr(m['tip']) else None))
    rows.append(row)
    print('C3VERIFY %s f%-2d key_err %.1e | tip %s guard %s | tw %+6.1f fx %+6.1f dv %+6.1f el %5.1f margin %.2f ok %s | gap %.4f mm %.4f deg (readout %.3f / %.3f) | coll %s '
          'min hand-katana %.3f mm arm-katana %.1f mm | grip %.1e %.1e %.4f mm | bones %.4f %.4f | body %.3f' % (
              P['id'], f, key_err, scr['tip'] and [round(x, 1) for x in scr['tip'][:2]], scr['guard'] and [round(x, 1) for x in scr['guard'][:2]],
              ang['twist'], ang['flex'], ang['dev'], ang['elbow'], min(margin.values()), row['limits_ok'], row['gap_mm'], row['turn_deg'], row['readout_gap_mm'],
              row['readout_turn_deg'], [k[q_] for q_ in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')], k['min_hand_to_sword_mm'], k['min_arm_to_sword_mm'],
              row['grip']['sword_in_hand_maxdiff'], row['grip']['finger_bone_maxdiff'], row['grip']['rigid_hand_vert_max_mm'], s['upper_len'], s['fore_len'], bc))
out['poses'] = rows

# informative only: the LINEAR in-betweens (not authored in this stage)
scan = []
for f in range(scn.frame_start, scn.frame_end + 1):
    scn.frame_set(f)
    L.update()
    s = T.state()
    k = T.collisions()
    ang = dict(twist=s['twist'], flex=s['flex'], dev=s['dev'], elbow=s['elbow_flex'])
    scan.append(dict(frame=f, key=f in out['reopen']['key_frames'], gap_mm=s['ik_gap_mm'], turn_deg=s['turn_gap_deg'], limits_ok=T.limits_ok(s),
                     min_margin=min(min(ang[kk] - L.LIMS[kk][0], L.LIMS[kk][1] - ang[kk]) for kk in ang),
                     collisions=k['self_all'] + k['arm_vs_hand'] + k['mesh_vs_sword'] + k['arm_vs_sword'], tip=[s['tip_screen'][0] * 100, s['tip_screen'][1] * 100, s['tip_screen'][2]]))
out['inbetween_scan'] = scan
bad = [x for x in scan if not x['key'] and (x['gap_mm'] > 0.5 or x['turn_deg'] > 0.5 or x['collisions'])]
print('C3VERIFY in-between frames (LINEAR placeholders, informative): %d of %d non-key frames have an IK gap > 0.5 mm / 0.5 deg or an intersection; worst gap %.1f mm, %.1f deg, %d intersections' % (
    len(bad), sum(1 for x in scan if not x['key']), max(x['gap_mm'] for x in scan), max(x['turn_deg'] for x in scan), max(x['collisions'] for x in scan)))

P_ = rows
checks = dict(
    keys_match_solution=max(r['key_err'] for r in P_) < 1e-5,
    all_limits_ok=all(r['limits_ok'] for r in P_),
    min_limit_margin_deg=min(min(r['margin'].values()) for r in P_),
    max_gap_mm=max(r['gap_mm'] for r in P_), max_turn_deg=max(r['turn_deg'] for r in P_),
    max_readout_gap_mm=max(r['readout_gap_mm'] for r in P_), max_readout_turn_deg=max(r['readout_turn_deg'] for r in P_),
    intersections_total=sum(r['collisions'][q_] for r in P_ for q_ in ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')),
    grip_sword_in_hand_maxdiff=max(r['grip']['sword_in_hand_maxdiff'] for r in P_), grip_finger_bone_maxdiff=max(r['grip']['finger_bone_maxdiff'] for r in P_),
    grip_rigid_vert_max_mm=max(r['grip']['rigid_hand_vert_max_mm'] for r in P_),
    bone_len_dev_mm=max(max(abs(r['upper_len'] - A.L_UP), abs(r['fore_len'] - A.L_FORE)) for r in P_) * 1000,
    min_body_clear_m=min(r['body_clear_m'] for r in P_), dirty=bpy.data.is_dirty)
out['checks'] = checks
print('C3VERIFY checks', json.dumps(checks))
os.makedirs(L.EVID, exist_ok=True)
with open(os.path.join(L.EVID, 'C3_verify.json'), 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1, default=str)
print('C3VERIFY_DONE')
