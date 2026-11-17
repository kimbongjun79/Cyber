import bpy, math
sc = bpy.data.scenes['SecurityRobot']
for wm in bpy.data.window_managers:
    for w in wm.windows:
        w.scene = sc
arm = bpy.data.objects['SR_Rig']
def bend():
    pb = arm.pose.bones
    f = (pb['Barrel_R'].head - pb['Forearm_R'].head).normalized()
    b = (pb['MuzzleSocket'].head - pb['Barrel_R'].head).normalized()
    return math.degrees(f.angle(b))
for a in sorted(bpy.data.actions, key=lambda a: a.name):
    if a.name.startswith('SR_AimPreview_') and a.name not in ('SR_AimPreview_Base', 'SR_AimPreview_Sweep', 'SR_AimPreview_User') or a.name in ('Robot_Idle', 'Robot_AimTelegraph', 'Robot_Fire', 'Robot_Hit', 'Robot_Exit'):
        arm.animation_data.action = a
        fs = range(int(a.frame_range[0]), int(a.frame_range[1]) + 1)
        vals = []
        for f in fs:
            sc.frame_set(f); vals.append(bend())
        print('BEND %-30s max %.1f last %.1f' % (a.name, max(vals), vals[-1]))
