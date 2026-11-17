"""Write RArm_SwordRig_v02.blend: v01 with only the 'normal' hand target turned (work/tip_design.json, ra_tip_design.py).

  blender -b --factory-startup --disable-autoexec RArm_SwordRig_v01.blend --python tools/ra_tip_build.py

The normal preset is SWORD POSE frame 0 of the two preset actions (RA_Preset_SwordPose, RA_Preset_SwordPose_Exact) on
the hidden PRESET_Hand.R; in v01 that key is the bone's rest (identity).  Only that key is changed: its value becomes
the new target in the PRESET_Hand.R rest frame.  Rest bones, mesh, weights, katana, grip, camera, lights, the other
keys (waypoints, forward, forward_exact, ready, finish), constraints and drivers are not touched, so every other
endpoint keeps its exact v01 key values.  v01 is only read; the result is saved under the v02 name (compressed, UI kept).
"""
import bpy, os, sys, json, math
from mathutils import Matrix, Vector, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A
import ra_tip_lib as T

D = json.load(open(os.path.join(A.WORK, 'tip_design.json')))
src = os.path.abspath(bpy.data.filepath)
if os.path.normcase(src) != os.path.normcase(os.path.abspath(T.V01_BLEND)) or T.sha(src) != D['source_sha256']:
    raise SystemExit('open the v01 file the design was made on: %s (sha256 %s)' % (T.V01_BLEND, D['source_sha256']))
hashes = {p: T.sha(p) for p in T.READ_ONLY}
rig, pb = T.rig, T.pb
T.dials(*T.PRESETS['normal'])
T.reset_controls()
before = T.state()

# new target in the PRESET_Hand.R rest frame (its parent Shoulder_Root.R never moves; rig object = world identity)
B = rig.data.bones[A.PRE_HAND].matrix_local
L = B.inverted() @ rig.matrix_world.inverted() @ Matrix(D['new_target'])
loc, quat = L.to_translation(), L.to_quaternion()
if quat.w < 0:
    quat.negate()
print('PRESET_Hand.R normal key: location %s (mm %.5f), quaternion %s = %.4f deg about rest-local axis %s' % (
    tuple(round(x, 7) for x in loc), loc.length * 1000, tuple(round(x, 7) for x in quat), math.degrees(quat.angle),
    tuple(round(x, 4) for x in quat.axis)))
if D['pivot'] == 'wrist':
    # a turn about the bone's own head: the location key stays the exact v01 value (the design matrix only carries
    # float32 rounding, far below 0.001 mm), so the wrist pivot does not move at all
    assert loc.length < 1e-6
    loc = Vector((0.0, 0.0, 0.0))


def fcurves(act):
    return [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]


changed = []
for name in (A.ACT_POSE, A.ACT_POSE_EXACT):
    act = bpy.data.actions[name]
    for path, vals in (('pose.bones["%s"].location' % A.PRE_HAND, loc), ('pose.bones["%s"].rotation_quaternion' % A.PRE_HAND, quat)):
        for fc in fcurves(act):
            if fc.data_path != path:
                continue
            k = next(k for k in fc.keyframe_points if abs(k.co.x) < 1e-6)
            old, new = k.co.y, vals[fc.array_index]
            if abs(new - old) > 1e-9:
                k.co.y = new
                k.handle_left.y += new - old
                k.handle_right.y += new - old
                fc.update()
                changed.append((name, path, fc.array_index, old, new))
    # the next key must stay in the same quaternion hemisphere (linear key interpolation takes the short way)
    q1 = Quaternion([next(fc for fc in fcurves(act) if fc.data_path.endswith('rotation_quaternion') and A.PRE_HAND in fc.data_path
                          and fc.array_index == i).keyframe_points[1].co.y for i in range(4)])
    assert quat.dot(q1) > 0, 'frame-0 key left the hemisphere of the next key'
    act.update_tag()
for c in changed:
    print('  key frame 0  %-28s %-48s [%d]  %.7f -> %.7f' % c)

rig['ra_v02_normal_tip'] = json.dumps(dict(
    source='RArm_SwordRig_v01.blend', source_sha256=D['source_sha256'], change='SWORD POSE frame-0 key of PRESET_Hand.R only',
    target_tip_x=D['target_tip_x'], pivot=D['pivot'], turn_deg=D['turn_deg'], key_location=list(loc), key_quaternion=list(quat)))
txt = bpy.data.texts['README_ArmRig']
txt.cursor_set(len(txt.lines) - 1, character=len(txt.lines[-1].body))
txt.write('\nv02 (RArm_SwordRig_v02): only the normal preset changed. The hand + katana are turned %.1f deg about the wrist pivot\n'
          'so the katana tip sits at %.0f %% of the FP frame width (v01: %.1f %%). The normal preset is the frame-0 key of the\n'
          'SWORD POSE actions on PRESET_Hand.R (v01: identity = bone rest). Wrist position, elbow, grip, forward, ready and\n'
          'finish are as in v01.\n' % (D['turn_deg'], D['target_tip_x'] * 100, D['base_tip_screen'][0] * 100))

rig.update_tag()
T.update()
after = T.state()
print('normal before: tip screen %.4f %.4f | wrist twist %+.2f flex %+.2f dev %+.2f | gaps %.3f mm %.3f deg' % (
    *before['tip_screen'][:2], before['twist'], before['flex'], before['dev'], before['ik_gap_mm'], before['turn_gap_deg']))
print('normal after : tip screen %.4f %.4f | wrist twist %+.2f flex %+.2f dev %+.2f | gaps %.3f mm %.3f deg | wrist moved %.4f mm, '
      'elbow %.4f mm' % (*after['tip_screen'][:2], after['twist'], after['flex'], after['dev'], after['ik_gap_mm'], after['turn_gap_deg'],
                         (Vector(after['wrist']) - Vector(before['wrist'])).length * 1000,
                         (Vector(after['elbow']) - Vector(before['elbow'])).length * 1000))
if abs(after['tip_screen'][0] - D['target_tip_x']) > 5e-4 or after['ik_gap_mm'] > 0.01 or after['turn_gap_deg'] > 0.01:
    raise SystemExit('the edited preset does not reproduce the design; nothing saved')

out = os.path.abspath(T.V02_BLEND)
if any(os.path.normcase(out) == os.path.normcase(os.path.abspath(p)) for p in T.READ_ONLY):
    raise SystemExit('refusing to overwrite a read-only source: ' + out)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print('saved', out, T.sha(out))
for p, h in hashes.items():
    print('  %s  %s  %s' % ('unchanged' if T.sha(p) == h else 'CHANGED  ', h, os.path.relpath(p, A.ART)))
