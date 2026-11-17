import bpy, math
from mathutils import Vector
print('OPEN scene', bpy.context.scene.name, 'frame', bpy.context.scene.frame_current,
      'rig action', bpy.data.objects['SR_AimRig'].animation_data.action.name,
      'markers', [(m.name, m.frame) for m in bpy.context.scene.timeline_markers][:3])
ns = {'__name__': 'sr_panel_test'}
exec(bpy.data.texts['SR_AimPreview_panel.py'].as_string(), ns)
ns['register']()
sc = bpy.context.scene
rig = sc.objects['SR_AimRig']
def mz():
    pb = rig.pose.bones
    m = rig.matrix_world @ pb['MuzzleSocket'].head; b = rig.matrix_world @ pb['Barrel_R'].head
    return m, (m - b).normalized()
for f, name in ((0, 'Front'), (70, 'Down61')):
    sc.frame_set(f); m, d = mz()
    print('SWEEP frame', f, name, 'muzzle', tuple(round(x, 4) for x in m), 'dir', tuple(round(x, 3) for x in d))
print('preset op', bpy.ops.sr.aim_preset(preset='SR_AimPreview_Left90'))
m, d = mz(); print('PRESET Left90 muzzle', tuple(round(x, 4) for x in m), 'dir', tuple(round(x, 3) for x in d))
sc.sr_aim_yaw, sc.sr_aim_pitch = 20.0, -50.0
print('apply op', bpy.ops.sr.aim_apply(use_target=False))
m, d = mz(); want = ns['unity_dir'](20, -50)
print('APPLY yaw20 pitch-50 muzzle', tuple(round(x, 4) for x in m), 'err cm %.3f' % ((m - ns['MUZZLE_B']).length * 100),
      'barrel vs shot deg %.3f' % math.degrees(d.angle(want)))
sc.objects['AIM_Target'].location = (1.0, -2.0, 0.2)
print('target op', bpy.ops.sr.aim_apply(use_target=True))
m, d = mz(); want = (Vector((1.0, -2.0, 0.2)) - ns['MUZZLE_B']).normalized()
print('TARGET muzzle err cm %.3f barrel vs target deg %.3f' % ((m - ns['MUZZLE_B']).length * 100, math.degrees(d.angle(want))))
print('SR_Rig action untouched:', bpy.data.objects['SR_Rig'].animation_data.action.name)
