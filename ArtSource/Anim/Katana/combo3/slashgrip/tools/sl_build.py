"""Write Combo3_keyposes_v03_slashgrip.blend: the v02 key-pose file + the SLASH GRIP dial + the poses solved again with it.

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v02.blend --python slashgrip/tools/sl_build.py -- GRIP.json POSES.json [CONFORM.json]

Combo3_keyposes_v02.blend is opened read-only (sha256 checked) and never saved; the result goes to a NEW file (refuses to overwrite).
Added / changed in the new file only:
  * the SLASH GRIP dial (sl_dial.build_dial): object constraint 'SLASH GRIP 0=approved 1=slash', action SL_SlashGrip, one Action
    constraint on Katana_Socket.R and on each of the 15 finger bones, AVERAGE drivers, shape key SL_ReleasePalmWrap
    (and SL_SlashConform when a conform file is given)
  * the pose action is renamed Combo3_KeyPoses_v03_slashgrip.  Poses marked 'resolved' in POSES.json get new keys on the three v02
    channels (IK_Hand.R location + rotation_quaternion, IK_ElbowPole.R location); every other pose keeps its v02 values exactly.
    New F-curve: constraints["SLASH GRIP 0=approved 1=slash"].eval_time, one key per pose (0 for every pose that was not solved again).
    All keys LINEAR: in-betweens are NOT authored
  * text block README_Combo3_KeyPoses_v03_slashgrip, custom property 'c3_keyposes_v03_slashgrip' on RArm_Rig
Bone lengths, joint limits, camera, meshes of the katana and the arm, the approved grip (dial 0) are not touched.
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, json, math
import numpy as np
from mathutils import Quaternion
import sl_lib as S
import sl_dial as D
L, A, T, V = S.L, S.A, S.T, S.V
rig, pb = S.rig, S.pb

V02_SHA = '140855ccd935eb568d111dff894d8c2ed3f1dd420d66a7731c34e208b3e54f77'        # KEYPOSES_REPORT_v02.md, section 12
args = sys.argv[sys.argv.index('--') + 1:]
grip = json.load(open(args[0], encoding='utf-8'))
sol = json.load(open(args[1], encoding='utf-8'))
conform = json.load(open(args[2], encoding='utf-8')) if len(args) > 2 else None
ref = json.load(open(S.REF3, encoding='utf-8'))
src = os.path.abspath(bpy.data.filepath)
if os.path.normcase(src) != os.path.normcase(os.path.abspath(S.V02_BLEND)) or T.sha(src) != V02_SHA:
    raise SystemExit('open the v02 key-pose file: %s (sha256 %s)' % (S.V02_BLEND, V02_SHA))
out = os.path.abspath(S.OUT_BLEND)
if os.path.exists(out):
    raise SystemExit('refusing to overwrite ' + out)
if os.path.normcase(os.path.dirname(out)) != os.path.normcase(os.path.abspath(S.C3)) or os.path.basename(out) != 'Combo3_keyposes_v03_slashgrip.blend':
    raise SystemExit('refusing to save as ' + out)

scn = bpy.context.scene
act = rig.animation_data.action
assert act.name == 'Combo3_KeyPoses_v02', act.name
fcs = {(fc.data_path, fc.array_index): fc for fc in S.fcurves_of(act)}
HP, PP = 'pose.bones["%s"]' % A.IK_HAND, 'pose.bones["%s"]' % A.IK_POLE
# ---- the v02 key values of every pose, read from the F-curves (not from an evaluated scene)
v02 = {}
for P in ref['poses']:
    f = P['scene_frame']
    v02[P['id']] = dict(loc=[fcs[(HP + '.location', i)].evaluate(f) for i in range(3)], quat=[fcs[(HP + '.rotation_quaternion', i)].evaluate(f) for i in range(4)],
                        pole=[fcs[(PP + '.location', i)].evaluate(f) for i in range(3)])
# ---- the dial
dial = D.build_dial(grip, release_end=grip.get('release_end'))
if conform:
    D.add_conform_key(np.array(conform['delta_rest']), conform['start'])
# ---- keys
prev_q = None
changed = []
for P in ref['poses']:
    pid, f = P['id'], P['scene_frame']
    r = sol[pid]
    if r.get('resolved'):
        ch, dv = r['channels'], float(r['channels'].get('dial', r.get('dial', 0.0)))
        changed.append(pid)
    else:
        ch, dv = v02[pid], 0.0
    q = Quaternion(ch['quat'])
    if prev_q is not None and q.dot(prev_q) < 0:
        q.negate()
    prev_q = q.copy()
    h, e = pb[A.IK_HAND], pb[A.IK_POLE]
    h.location, h.rotation_quaternion, h.scale = ch['loc'], q, (1, 1, 1)
    e.location, e.rotation_quaternion, e.scale = ch['pole'], (1, 0, 0, 0), (1, 1, 1)
    h.keyframe_insert('location', frame=f, group=A.IK_HAND)
    h.keyframe_insert('rotation_quaternion', frame=f, group=A.IK_HAND)
    e.keyframe_insert('location', frame=f, group=A.IK_POLE)
    dial.eval_time = dv
    dial.keyframe_insert('eval_time', frame=f)
act.name = 'Combo3_KeyPoses_v03_slashgrip'
act.use_fake_user = True
fl = S.fcurves_of(act)
for fc in fl:
    for i in range(len(fc.keyframe_points)):
        fc.keyframe_points[i].interpolation = 'LINEAR'
    fc.update()
print('SLBUILD action %s: %d fcurves, keys per fcurve %s; poses re-keyed: %s' % (act.name, len(fl), sorted({len(fc.keyframe_points) for fc in fl}), changed))
for fc in fl:
    print('SLBUILD   %s[%d]' % (fc.data_path, fc.array_index))
# unchanged poses: key values identical to v02 (up to the quaternion sign)
worst = 0.0
fcs = {(fc.data_path, fc.array_index): fc for fc in fl}
for P in ref['poses']:
    if P['id'] in changed:
        continue
    f = P['scene_frame']
    a = v02[P['id']]
    q0, q1 = Quaternion(a['quat']), Quaternion([fcs[(HP + '.rotation_quaternion', i)].evaluate(f) for i in range(4)])
    if q0.dot(q1) < 0:
        q1.negate()
    worst = max(worst, max(abs(x - y) for x, y in zip(q0, q1)), max(abs(fcs[(HP + '.location', i)].evaluate(f) - a['loc'][i]) for i in range(3)),
                max(abs(fcs[(PP + '.location', i)].evaluate(f) - a['pole'][i]) for i in range(3)))
print('SLBUILD unchanged poses: largest key difference from v02 %.2e' % worst)

lines = ['Combo3 key poses v03 "slash grip" (stage 1 of 2: still poses only; in-betweens are NOT authored, keys are LINEAR placeholders).',
         'Built from Combo3_keyposes_v02.blend (sha256 ' + V02_SHA + '); that file is unchanged.',
         '',
         'NEW CONTROL  Object Constraint tab of RArm_Rig:  "SLASH GRIP 0=approved 1=slash"  (Evaluation Time 0..1, keyable)',
         '   0 = the approved firm grip, exactly as before.  1 = slash grip: the handle lies %.0f deg further towards the finger axis' % float(grip.get('tilt', 0.0)),
         '   (diagonally across the palm), the hand sits %.0f mm further from the guard, all fingers are re-wrapped.' % float((grip.get('best') or {}).get('slide_mm', 0.0)),
         '   In-between values are solved keys every %.2f; the whole range is free of hand / katana intersections (see SLASHGRIP_REPORT.md).' % float(grip.get('fill_step', 0.0) or 0.0),
         '   Meant for GRIP CLOSE = 1.  Drivers are AVERAGE (no Python).  Do not rename the constraint (drivers point at its name).',
         '   RNA: bpy.data.objects["RArm_Rig"].constraints["SLASH GRIP 0=approved 1=slash"].eval_time',
         '',
         'Poses solved again with the dial (others keep their v02 keys, dial 0): ' + ', '.join('%s=%.2f' % (p, float(sol[p]['channels'].get('dial', 0.0))) for p in changed),
         'Keys: IK_Hand.R location + rotation_quaternion, IK_ElbowPole.R location, and the dial (action Combo3_KeyPoses_v03_slashgrip).',
         'Scene: 30 fps, frame = reference video frame - 455.  Right arm only.',
         'Details: ArtSource/Anim/Katana/combo3/SLASHGRIP_REPORT.md', '', 'frame  pose  ref   dial  label']
for P in ref['poses']:
    lines.append('%5d  %s  f%d  %.2f  %s' % (P['scene_frame'], P['id'], P['ref_frame'], float(sol[P['id']]['channels'].get('dial', 0.0)) if P['id'] in changed else 0.0, P['label']))
txt = bpy.data.texts.new('README_Combo3_KeyPoses_v03_slashgrip')
txt.write('\n'.join(lines) + '\n')
rig['c3_keyposes_v03_slashgrip'] = json.dumps(dict(source='Combo3_keyposes_v02.blend', source_sha256=V02_SHA, fps=30, frame_offset=-455, resolved=changed,
                                                   dial={P['id']: (float(sol[P['id']]['channels'].get('dial', 0.0)) if P['id'] in changed else 0.0) for P in ref['poses']}))
scn.frame_set(scn.frame_start)
L.update()
m = V.measure()
print('SLBUILD frame %d: dial %.3f tip %s gap %.4f mm %.4f deg, grip change %.5f deg' % (scn.frame_current, dial.eval_time, [round(x, 2) for x in L.scr(m['tip'])[:2]], m['gap_mm'], m['turn_deg'], m['grip_rot_deg']))
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print('SLBUILD saved', out, T.sha(out))
print('SLBUILD source after save', T.sha(src), 'unchanged' if T.sha(src) == V02_SHA else 'CHANGED')
