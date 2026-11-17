"""Write Combo3_keyposes_v01.blend: RArm_SwordRig_v03.blend + the 20 key poses of the 3-hit combo as keys on the IK controls.

  blender -b --factory-startup --disable-autoexec <RArm_SwordRig_v03.blend> --python tools/c3_build.py -- work/keyposes_solved.json

v03 is only read and the result is saved under the new name (compressed, UI kept).  What is added to the file:
  * scene fps 30 (v03: 24), frame range 0..45, scene frame = reference video frame - 455 (f455 idle = 0 ... f500 idle = 45)
  * action 'Combo3_KeyPoses_v01' on RArm_Rig with keys on exactly three channels, at the pose frames only:
      pose.bones["IK_Hand.R"].location, .rotation_quaternion   and   pose.bones["IK_ElbowPole.R"].location
    They are user offsets on top of the normal preset (SWORD POSE 0, SWING CHECK 0, FWD SWITCH 0, GRIP CLOSE 1: the dials are
    left exactly as saved in v03 and are not keyed).  Key interpolation is LINEAR: the in-betweens are NOT authored yet.
  * timeline markers P00..P19, text block README_Combo3_KeyPoses, custom property 'c3_keyposes_v01' on RArm_Rig.
Nothing else is touched: rest bones, limits, constraints, drivers, mesh, weights, katana and its parenting, camera, lights.
"""
import bpy, os, sys, json
from mathutils import Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c3_lib as L
A, T = L.A, L.T

V03_SHA = 'c0bcaa051a9326ce56b404dab49b7f6757eaef659057c77429aa594b1e30287b'      # docs/Hand_R_FistRig.md 7.12
sol = json.load(open(sys.argv[sys.argv.index('--') + 1], encoding='utf-8'))
ref = L.load_ref()
src = os.path.abspath(bpy.data.filepath)
if os.path.normcase(src) != os.path.normcase(os.path.abspath(L.V03)) or T.sha(src) != V03_SHA:
    raise SystemExit('open the approved v03 file: %s (sha256 %s)' % (L.V03, V03_SHA))
out = os.path.abspath(L.OUT_BLEND)
if os.path.normcase(os.path.dirname(out)) != os.path.normcase(os.path.abspath(L.C3)) or os.path.normcase(out) == os.path.normcase(src):
    raise SystemExit('refusing to save outside the combo3 folder: ' + out)

scn, rig, pb = T.scn, T.rig, T.pb
dials = [(c.name, c.eval_time) for c in rig.constraints]
assert [round(v, 6) for _, v in dials] == [1.0, 0.0, 0.0, 0.0], dials          # GRIP CLOSE 1, SWORD POSE 0, FWD SWITCH 0, SWING CHECK 0
scn.render.fps, scn.render.fps_base = 30, 1.0
frames = [P['scene_frame'] for P in ref['poses']]
scn.frame_start, scn.frame_end = min(frames), max(frames)

prev_q = None
for P in ref['poses']:
    ch = sol[P['id']]['channels']
    q = Quaternion(ch['quat'])
    if prev_q is not None and q.dot(prev_q) < 0:          # same hemisphere as the previous key (short-way interpolation)
        q.negate()
    prev_q = q.copy()
    f = P['scene_frame']
    h, e = pb[A.IK_HAND], pb[A.IK_POLE]
    h.location, h.rotation_quaternion, h.scale = ch['loc'], q, (1, 1, 1)
    e.location, e.rotation_quaternion, e.scale = ch['pole'], (1, 0, 0, 0), (1, 1, 1)
    h.keyframe_insert('location', frame=f, group=A.IK_HAND)
    h.keyframe_insert('rotation_quaternion', frame=f, group=A.IK_HAND)
    e.keyframe_insert('location', frame=f, group=A.IK_POLE)
    m = scn.timeline_markers.new('%s_f%d' % (P['id'], P['ref_frame']), frame=f)

act = rig.animation_data.action
act.name = 'Combo3_KeyPoses_v01'
act.use_fake_user = True
fcs = [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]
for fc in fcs:
    for k in fc.keyframe_points:
        k.interpolation = 'LINEAR'
    fc.update()
print('C3BUILD action %s: %d fcurves, %d keys each %s' % (act.name, len(fcs), len(fcs[0].keyframe_points), sorted({len(fc.keyframe_points) for fc in fcs})))
for fc in fcs:
    print('C3BUILD   %s[%d]' % (fc.data_path, fc.array_index))

lines = ['Combo3 key poses v01 (stage 1 of 2: still poses only, in-betweens are NOT authored; keys are LINEAR placeholders).',
         'Source rig: RArm_SwordRig_v03.blend sha256 ' + V03_SHA + '. Rig structure, limits, grip, camera unchanged.',
         'Scene: 30 fps, frame = reference video frame - 455 (attack_katana, 15.17 s .. 16.67 s).',
         'Keys: IK_Hand.R location + rotation_quaternion, IK_ElbowPole.R location (action Combo3_KeyPoses_v01), dials not keyed',
         '(GRIP CLOSE 1, SWORD POSE 0, FWD SWITCH 0, SWING CHECK 0). Right arm only: the reference uses both hands in hits 1-3.',
         'Details, measured screen positions and limits: ArtSource/Anim/Katana/combo3/KEYPOSES_REPORT.md', '', 'frame  pose  ref   label']
for P in ref['poses']:
    lines.append('%5d  %s  f%d  %s' % (P['scene_frame'], P['id'], P['ref_frame'], P['label']))
txt = bpy.data.texts.new('README_Combo3_KeyPoses')
txt.write('\n'.join(lines) + '\n')
rig['c3_keyposes_v01'] = json.dumps(dict(source='RArm_SwordRig_v03.blend', source_sha256=V03_SHA, fps=30, frame_offset=-455,
                                         poses={P['id']: dict(frame=P['scene_frame'], ref_frame=P['ref_frame']) for P in ref['poses']}))
scn.frame_set(scn.frame_start)
L.update()
m = L.measure()
print('C3BUILD frame %d: tip %s gap %.4f mm %.4f deg' % (scn.frame_current, [round(x, 2) for x in L.scr(m['tip'])[:2]], m['gap_mm'], m['turn_deg']))
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print('C3BUILD saved', out, T.sha(out))
print('C3BUILD source after save', T.sha(src), 'unchanged' if T.sha(src) == V03_SHA else 'CHANGED')
