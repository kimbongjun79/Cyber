"""Write Combo3_keyposes_v02.blend: RArm_SwordRig_v03.blend + the 20 re-made key poses of the 3-hit combo as keys on the IK controls.

  blender -b --factory-startup --disable-autoexec <RArm_SwordRig_v03.blend> --python tools/c3v2_build.py -- work/v02_solved.json

Built from v03 again (not from the v01 key-pose file); v03 and Combo3_keyposes_v01.blend are only read / not touched.  Added to the file:
  * scene fps 30, frame range 0..45, scene frame = reference video frame - 455
  * action 'Combo3_KeyPoses_v02' on RArm_Rig, keys on exactly three channels at the pose frames:
      pose.bones["IK_Hand.R"].location, .rotation_quaternion   and   pose.bones["IK_ElbowPole.R"].location
    (user offsets on the normal preset; dials not keyed).  Interpolation LINEAR: in-betweens are NOT authored.
  * the grip is the approved one in every pose: Katana_Socket.R and the finger bones carry no keys and no offsets
  * timeline markers P00..P19 with the v02 names, text block README_Combo3_KeyPoses_v02, custom property 'c3_keyposes_v02' on RArm_Rig
"""
import bpy, os, sys, json
from mathutils import Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c3v2_lib as V
L, A, T = V.L, V.A, V.T

V03_SHA = 'c0bcaa051a9326ce56b404dab49b7f6757eaef659057c77429aa594b1e30287b'      # docs/Hand_R_FistRig.md 7.12
sol = json.load(open(sys.argv[sys.argv.index('--') + 1], encoding='utf-8'))
ref = V.load_ref()
src = os.path.abspath(bpy.data.filepath)
if os.path.normcase(src) != os.path.normcase(os.path.abspath(L.V03)) or T.sha(src) != V03_SHA:
    raise SystemExit('open the approved v03 file: %s (sha256 %s)' % (L.V03, V03_SHA))
out = os.path.abspath(V.OUT_BLEND2)
if os.path.exists(out):
    raise SystemExit('refusing to overwrite ' + out)
if os.path.normcase(os.path.dirname(out)) != os.path.normcase(os.path.abspath(L.C3)) or os.path.basename(out) != 'Combo3_keyposes_v02.blend':
    raise SystemExit('refusing to save as ' + out)

scn, rig, pb = T.scn, T.rig, T.pb
dials = [(c.name, c.eval_time) for c in rig.constraints]
assert [round(v, 6) for _, v in dials] == [1.0, 0.0, 0.0, 0.0], dials          # GRIP CLOSE 1, SWORD POSE 0, FWD SWITCH 0, SWING CHECK 0
scn.render.fps, scn.render.fps_base = 30, 1.0
frames = [P['scene_frame'] for P in ref['poses']]
scn.frame_start, scn.frame_end = min(frames), max(frames)
V.set_grip(0.0, 0.0, 0.0)
for b in V.FINGERS:
    pb[b].rotation_euler = (0, 0, 0)

prev_q = None
for P in ref['poses']:
    ch = sol[P['id']]['channels']
    assert max(abs(x) for x in ch.get('sock_loc', (0, 0, 0))) < 1e-7 and not ch.get('fingers'), 'this build keys the approved grip only'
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
    scn.timeline_markers.new('%s_f%d' % (P['id'], P['ref_frame']), frame=f)

act = rig.animation_data.action
act.name = 'Combo3_KeyPoses_v02'
act.use_fake_user = True
fcs = [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]
for fc in fcs:
    for k in fc.keyframe_points:
        k.interpolation = 'LINEAR'
    fc.update()
print('C3BUILD action %s: %d fcurves, keys per fcurve %s' % (act.name, len(fcs), sorted({len(fc.keyframe_points) for fc in fcs})))
for fc in fcs:
    print('C3BUILD   %s[%d]' % (fc.data_path, fc.array_index))

lines = ['Combo3 key poses v02 (stage 1 of 2: still poses only, in-betweens are NOT authored; keys are LINEAR placeholders).',
         'Re-made after the review of v01: reference re-read (blade line, edge / palm side, right wrist and forearm), blade direction and',
         'hand first, natural wrist second, sword tip third; poses chosen together for a continuous arm.  Approved grip in every pose.',
         'Source rig: RArm_SwordRig_v03.blend sha256 ' + V03_SHA + '. Rig structure, limits, grip, camera unchanged.',
         'Scene: 30 fps, frame = reference video frame - 455 (attack_katana, 15.17 s .. 16.67 s).',
         'Keys: IK_Hand.R location + rotation_quaternion, IK_ElbowPole.R location (action Combo3_KeyPoses_v02), dials not keyed.',
         'Right arm only: the reference uses both hands in parts of hits 1-3.',
         'Details: ArtSource/Anim/Katana/combo3/KEYPOSES_REPORT_v02.md', '', 'frame  pose  ref   label']
for P in ref['poses']:
    lines.append('%5d  %s  f%d  %s' % (P['scene_frame'], P['id'], P['ref_frame'], P['label']))
txt = bpy.data.texts.new('README_Combo3_KeyPoses_v02')
txt.write('\n'.join(lines) + '\n')
rig['c3_keyposes_v02'] = json.dumps(dict(source='RArm_SwordRig_v03.blend', source_sha256=V03_SHA, fps=30, frame_offset=-455,
                                         poses={P['id']: dict(frame=P['scene_frame'], ref_frame=P['ref_frame']) for P in ref['poses']}))
scn.frame_set(scn.frame_start)
L.update()
m = V.measure()
print('C3BUILD frame %d: tip %s gap %.4f mm %.4f deg, grip change %.5f deg' % (scn.frame_current, [round(x, 2) for x in L.scr(m['tip'])[:2]], m['gap_mm'], m['turn_deg'], m['grip_rot_deg']))
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print('C3BUILD saved', out, T.sha(out))
print('C3BUILD source after save', T.sha(src), 'unchanged' if T.sha(src) == V03_SHA else 'CHANGED')
