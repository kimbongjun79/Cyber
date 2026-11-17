"""Write RArm_SwordRig_v03.blend: v02 with only the 'normal' preset changed (work/fwd_tip_design.json, ra_fwd_design.py).

  blender -b --factory-startup --disable-autoexec RArm_SwordRig_v02.blend --python tools/ra_fwd_build.py

The normal preset is SWORD POSE frame 0 of the two preset actions (RA_Preset_SwordPose, RA_Preset_SwordPose_Exact) on
the hidden PRESET_Hand.R (hand target) and PRESET_ElbowPole.R (elbow pole).  Only those frame-0 keys are changed: the
hand rotation key becomes the new target in the PRESET_Hand.R rest frame and the pole location key the new pole
position.  Rest bones, mesh, weights, katana, grip, camera, lights, the other keys (waypoints, forward, forward_exact,
ready, finish), constraints and drivers are not touched, so every other endpoint keeps its exact v02 key values.
v02 is only read; the result is saved under the v03 name (compressed, UI kept).
"""
import bpy, os, sys, json, math
from mathutils import Matrix, Vector, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A
import ra_tip_lib as T
import ra_fwd_lib as F

D = json.load(open(F.DESIGN))
src = os.path.abspath(bpy.data.filepath)
if os.path.normcase(src) != os.path.normcase(os.path.abspath(F.V02_BLEND)) or T.sha(src) != D['source_sha256']:
    raise SystemExit('open the v02 file the design was made on: %s (sha256 %s)' % (F.V02_BLEND, D['source_sha256']))
hashes = {p: T.sha(p) for p in F.READ_ONLY}
rig, pb = T.rig, T.pb
T.dials(*T.PRESETS['normal'])
T.reset_controls()
before = T.state()

# new targets in the rest frames of the preset bones (their parent Shoulder_Root.R never moves; rig object = world identity)
Wi = rig.matrix_world.inverted()
L = rig.data.bones[A.PRE_HAND].matrix_local.inverted() @ Wi @ Matrix(D['new_target'])
loc, quat = L.to_translation(), L.to_quaternion()
if quat.w < 0:
    quat.negate()
Bp = rig.data.bones[A.PRE_POLE].matrix_local
pole = (Bp.inverted() @ Wi @ Matrix.Translation(Vector(D['new_pole'])) @ Bp.to_3x3().to_4x4()).to_translation()
print('PRESET_Hand.R normal key: location %s (mm %.5f), quaternion %s' % (
    tuple(round(x, 7) for x in loc), loc.length * 1000, tuple(round(x, 7) for x in quat)))
print('PRESET_ElbowPole.R normal key: location %s (%.2f mm from the v02 key)' % (tuple(round(x, 7) for x in pole), pole.length * 1000))
if D['pivot'] == 'wrist':
    # a turn about the bone's own head: the location key stays the exact v02 value (the design matrix only carries
    # float32 rounding, far below 0.001 mm), so the wrist pivot does not move at all
    assert loc.length < 1e-6
    loc = Vector((0.0, 0.0, 0.0))


def fcurves(act):
    return [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]


def key_quat(act, bone, i):
    return Quaternion([next(fc for fc in fcurves(act) if fc.data_path == 'pose.bones["%s"].rotation_quaternion' % bone
                            and fc.array_index == a).keyframe_points[i].co.y for a in range(4)])


changed = []
for name in (A.ACT_POSE, A.ACT_POSE_EXACT):
    act = bpy.data.actions[name]
    old_q = key_quat(act, A.PRE_HAND, 0)
    for path, vals in (('pose.bones["%s"].location' % A.PRE_HAND, loc), ('pose.bones["%s"].rotation_quaternion' % A.PRE_HAND, quat),
                       ('pose.bones["%s"].location' % A.PRE_POLE, pole)):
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
    assert quat.dot(key_quat(act, A.PRE_HAND, 1)) > 0, 'frame-0 key left the hemisphere of the next key'
    act.update_tag()
for c in changed:
    print('  key frame 0  %-28s %-52s [%d]  %.7f -> %.7f' % c)
turn = math.degrees(old_q.rotation_difference(quat).angle)

rig['ra_v03_normal_forward_tip'] = json.dumps(dict(
    source='RArm_SwordRig_v02.blend', source_sha256=D['source_sha256'],
    change='SWORD POSE frame-0 keys of PRESET_Hand.R (rotation) and PRESET_ElbowPole.R (location) only',
    target_tip=(D['target_tip_x'], D['target_tip_y']), pivot=D['pivot'], roll_deg=D['roll_deg'], swivel_change_deg=D['swivel_change_deg'],
    hand_turn_deg=turn, key_location=list(loc), key_quaternion=list(quat), key_pole_location=list(pole)))
txt = bpy.data.texts['README_ArmRig']
txt.cursor_set(len(txt.lines) - 1, character=len(txt.lines[-1].body))
txt.write('\nv03 (RArm_SwordRig_v03): only the normal preset changed again. The hand + katana are turned %.1f deg about the wrist pivot\n'
          'and the elbow is raised %.0f deg of swivel (%.0f -> %.0f), so the blade aims further forward: blade axis %.1f -> %.1f deg above\n'
          'world forward in a side view, katana tip %.1f %% -> %.1f %% from the top of the FP frame at %.0f %% of its width. Changed keys:\n'
          'frame 0 of the SWORD POSE actions on PRESET_Hand.R (rotation) and PRESET_ElbowPole.R (location). Wrist position, grip,\n'
          'forward, ready and finish are as in v02.\n' % (
              turn, D['swivel_change_deg'], D['base_swivel'], D['new_swivel'], D['base_blade']['axis_side_deg'], D['new_blade']['axis_side_deg'],
              D['base_tip_screen'][1] * 100, D['new_tip_screen'][1] * 100, D['new_tip_screen'][0] * 100))

rig.update_tag()
T.update()
after = T.state()
fb, fa = F.blade_facts(before), F.blade_facts(after)
for tag, s, f in (('before', before, fb), ('after ', after, fa)):
    print('normal %s: tip screen %.4f %.4f | blade axis forward %+.4f up %+.4f, %.2f deg above forward in the side view | wrist twist %+.2f '
          'flex %+.2f dev %+.2f | elbow flex %.2f swivel %.2f | gaps %.3f mm %.3f deg' % (
              tag, *s['tip_screen'][:2], f['axis_forward'], f['axis_up'], f['axis_side_deg'], s['twist'], s['flex'], s['dev'], s['elbow_flex'],
              s['swivel'], s['ik_gap_mm'], s['turn_gap_deg']))
print('wrist moved %.4f mm, elbow %.2f mm, shoulder %.4f mm' % tuple(
    (Vector(after[k]) - Vector(before[k])).length * 1000 for k in ('wrist', 'elbow', 'shoulder')))
if (abs(after['tip_screen'][0] - D['new_tip_screen'][0]) > 5e-4 or abs(after['tip_screen'][1] - D['new_tip_screen'][1]) > 5e-4
        or abs(after['swivel'] - D['new_swivel']) > 0.05 or after['ik_gap_mm'] > 0.01 or after['turn_gap_deg'] > 0.01 or not T.limits_ok(after)):
    raise SystemExit('the edited preset does not reproduce the design; nothing saved')

out = os.path.abspath(F.V03_BLEND)
if any(os.path.normcase(out) == os.path.normcase(os.path.abspath(p)) for p in F.READ_ONLY):
    raise SystemExit('refusing to overwrite a read-only source: ' + out)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print('saved', out, T.sha(out))
for p, h in hashes.items():
    print('  %s  %s  %s' % ('unchanged' if T.sha(p) == h else 'CHANGED  ', h, os.path.relpath(p, A.ART)))
