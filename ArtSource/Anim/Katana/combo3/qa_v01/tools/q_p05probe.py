"""QA probe: wrist angles at P05 evaluated cold / twice, and with two decompositions (read-only)."""
import bpy, math, json, sys
out = sys.argv[sys.argv.index('--') + 1]
scn = bpy.context.scene
rig = bpy.data.objects['RArm_Rig']
P = rig.pose.bones


def angles():
    par, ch = P['ForearmTwist_Wrist.R'], P['Hand.R']
    rest = par.bone.matrix_local.inverted() @ ch.bone.matrix_local
    q = ((par.matrix @ rest).inverted() @ ch.matrix).to_quaternion()
    e = q.to_euler('XYZ')
    # swing (finger axis Y) decomposition: angle of local Y axis toward Z (flex) and X (dev)
    y = q @ __import__('mathutils').Vector((0, 1, 0))
    return dict(euler_flex=math.degrees(e.x), euler_dev=math.degrees(e.z), euler_y=math.degrees(e.y),
                swing_flex=math.degrees(math.atan2(y.z, y.y)), swing_dev=math.degrees(math.atan2(-y.x, y.y)),
                ik_turn=math.degrees((rig.matrix_world @ P['IK_Hand.R'].matrix).to_quaternion().rotation_difference((rig.matrix_world @ P['Hand.R'].matrix).to_quaternion()).angle))


R = {}
for name, f in (('Combo3_Attack3', 10), ('Combo3_Recover_After1', 0), ('Combo3_Attack3', 3), ('Combo3_Recover_After2', 0)):
    a = bpy.data.actions[name]
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]
    scn.frame_set(f)
    r1 = angles()
    scn.frame_set(f)
    r2 = angles()
    R['%s f%d' % (name, f)] = dict(first=r1, second=r2)
json.dump(R, open(out, 'w'), indent=1)
print('QP05_DONE dirty=%s' % bpy.data.is_dirty)
