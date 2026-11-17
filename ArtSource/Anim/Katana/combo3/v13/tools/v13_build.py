"""Write Combo3_keyposes_v13.blend from Combo3_keyposes_v12.blend (opened read-only, sha256 checked, never saved).

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v12.blend --python v13/tools/v13_build.py -- RECOVER.json

RECOVER.json  {action name: {'table': TABLE.json, 'poses': {pose id: result}}}: one new action per entry.  The TABLE lists the poses of
              that action in order with 'scene_frame' = frame inside the action; poses with a 'file_frame' (the start pose P05 / P10 and the
              end pose P19) are keyed with the keys of the v12 action at that frame, the others from 'poses' (solver results).
In the new file only:
  * the 3-hit action Combo3_KeyPoses_v12 stays assigned and unchanged (keys are not touched); the v12 option actions
    Combo3_KeyPoses_v12_optA / _optC are removed (they stay in the v12 file)
  * new actions (fake user, not assigned): IK_Hand.R location + rotation_quaternion, IK_ElbowPole.R location,
    constraints["SLASH GRIP 0=approved 1=slash"].eval_time, ["ARM_STRETCH"]; all LINEAR (in-betweens are NOT authored); quaternion signs
    follow the previous key; manual frame range = first .. last pose
  * text README_Combo3_KeyPoses_v13, custom property 'c3_keyposes_v13'
The rig, drivers, meshes, camera, limits, markers and the scene frame range are those of the v12 file.
"""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', 'slashgrip', 'tools')))
import bpy, json
from mathutils import Quaternion
import sl_lib as S
L, A, T, V = S.L, S.A, S.T, S.V
rig, pb = S.rig, S.pb

V12_SHA = '4fe4ade5f91a81ddc72a012501aadbab67eed80310badb5abb2ba565f62da5f8'
STRETCH_PROP = 'ARM_STRETCH'
args = sys.argv[sys.argv.index('--') + 1:]
recover = json.load(open(args[0], encoding='utf-8'))
src = os.path.abspath(bpy.data.filepath)
if os.path.basename(src) != 'Combo3_keyposes_v12.blend' or T.sha(src) != V12_SHA:
    raise SystemExit('open Combo3_keyposes_v12.blend (sha256 %s)' % V12_SHA)
out = os.path.join(S.C3, 'Combo3_keyposes_v13.blend')
if os.path.exists(out):
    raise SystemExit('refusing to overwrite ' + out)

scn = bpy.context.scene
dial = rig.constraints[S.DIAL_SLASH]
act = rig.animation_data.action
assert act.name == 'Combo3_KeyPoses_v12', act.name
HP, PP = 'pose.bones["%s"]' % A.IK_HAND, 'pose.bones["%s"]' % A.IK_POLE
DP = 'constraints["%s"].eval_time' % S.DIAL_SLASH
SP = '["%s"]' % STRETCH_PROP
fcs = {(fc.data_path, fc.array_index): fc for fc in S.fcurves_of(act)}
snap0 = {k: [(tuple(p.co), p.interpolation) for p in fc.keyframe_points] for k, fc in fcs.items()}


def combo_keys(f):
    return dict(loc=[fcs[(HP + '.location', i)].evaluate(f) for i in range(3)], quat=[fcs[(HP + '.rotation_quaternion', i)].evaluate(f) for i in range(4)],
                pole=[fcs[(PP + '.location', i)].evaluate(f) for i in range(3)], dial=fcs[(DP, 0)].evaluate(f), stretch=fcs[(SP, 0)].evaluate(f))


removed = []
for an_ in ('Combo3_KeyPoses_v12_optA', 'Combo3_KeyPoses_v12_optC'):
    if bpy.data.actions.get(an_) is not None:
        bpy.data.actions.remove(bpy.data.actions[an_])
        removed.append(an_)


def key_pose(ch, f, ref_q=None):
    q = Quaternion(ch['quat'])
    if ref_q is not None and q.dot(ref_q) < 0:
        q.negate()
    h, e = pb[A.IK_HAND], pb[A.IK_POLE]
    h.location, h.rotation_quaternion, h.scale = ch['loc'], q, (1, 1, 1)
    e.location, e.rotation_quaternion, e.scale = ch['pole'], (1, 0, 0, 0), (1, 1, 1)
    h.keyframe_insert('location', frame=f, group=A.IK_HAND)
    h.keyframe_insert('rotation_quaternion', frame=f, group=A.IK_HAND)
    e.keyframe_insert('location', frame=f, group=A.IK_POLE)
    dial.eval_time = float(ch.get('dial', 0.0))
    dial.keyframe_insert('eval_time', frame=f)
    rig[STRETCH_PROP] = float(ch.get('stretch', 1.0))
    rig.keyframe_insert(SP, frame=f)
    return q


made = {}
for an, spec in recover.items():
    poses = json.load(open(spec['table'], encoding='utf-8'))['poses']
    a2 = act.copy()
    a2.name = an
    a2.use_fake_user = True
    for fc in S.fcurves_of(a2):
        fc.keyframe_points.clear()
    rig.animation_data.action = a2
    rig.animation_data.action_slot = a2.slots[0]
    prev_q, src_of = None, {}
    for P in poses:
        if P.get('file_frame') is not None:
            ch, src_of[P['id']] = combo_keys(P['file_frame']), 'v12 f%d' % P['file_frame']
        else:
            ch, src_of[P['id']] = spec['poses'][P['id']]['channels'], 'solved'
        prev_q = key_pose(ch, P['scene_frame'], prev_q).copy()
    for fc in S.fcurves_of(a2):
        for i in range(len(fc.keyframe_points)):
            fc.keyframe_points[i].interpolation = 'LINEAR'
        fc.update()
    a2.use_frame_range = True
    a2.frame_start, a2.frame_end = poses[0]['scene_frame'], poses[-1]['scene_frame']
    made[an] = dict(frames=[(P['id'], P['scene_frame']) for P in poses], source=src_of)
    print('V13BUILD action %s: keys %s, frame range %d-%d, poses %s' % (an, sorted({len(fc.keyframe_points) for fc in S.fcurves_of(a2)}), a2.frame_start, a2.frame_end,
                                                                           [(P['id'], P['scene_frame'], src_of[P['id']]) for P in poses]))
rig.animation_data.action = act
rig.animation_data.action_slot = act.slots[0]
same = all([(tuple(p.co), p.interpolation) for p in fc.keyframe_points] == snap0[k] for k, fc in {(fc.data_path, fc.array_index): fc for fc in S.fcurves_of(act)}.items())
print('V13BUILD 3-hit action %s keys identical to the v12 file: %s; removed %s' % (act.name, same, removed))
lines = ['Combo3 key poses v13 (still poses only; in-betweens are NOT authored, keys are LINEAR placeholders).',
         'Built from Combo3_keyposes_v12.blend (sha256 ' + V12_SHA + '); that file is unchanged.',
         'Combo3_KeyPoses_v12 (assigned) = the approved 3-hit combo, keys unchanged.',
         'Recovery actions (assign one in the Action editor; frames inside the action, 30 fps):']
for an, m in made.items():
    lines.append('  %s: %s' % (an, ', '.join('%s f%d' % x for x in m['frames'])))
lines += ['Details: ArtSource/Anim/Katana/combo3/KEYPOSES_REPORT_v13.md']
bpy.data.texts.new('README_Combo3_KeyPoses_v13').write('\n'.join(lines) + '\n')
rig['c3_keyposes_v13'] = json.dumps(dict(source='Combo3_keyposes_v12.blend', source_sha256=V12_SHA, recovery_actions=made))
scn.frame_set(scn.frame_start)
L.update()
print('V13BUILD markers %d; drivers %d; actions %s' % (len(scn.timeline_markers), len(rig.animation_data.drivers), sorted(a.name for a in bpy.data.actions)))
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print('V13BUILD saved', out, T.sha(out))
print('V13BUILD source after save', T.sha(src), 'unchanged' if T.sha(src) == V12_SHA else 'CHANGED')
