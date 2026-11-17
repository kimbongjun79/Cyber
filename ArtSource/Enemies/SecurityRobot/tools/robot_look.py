# Evidence renders of SecurityRobot_v01.blend (read-only, never saves).
#   blender -b SecurityRobot_v01.blend --python tools/robot_look.py -- <out_prefix> <set> [action:frame ...]
# set: full | arm | pose
import bpy, sys, os, math
from mathutils import Vector
T = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(T, 'robot_render_lib.py')).read())
argv = sys.argv[sys.argv.index('--') + 1:]
out, kind = os.path.abspath(argv[0]), argv[1]
os.makedirs(os.path.dirname(out), exist_ok=True)
sc = bpy.context.scene
for o in list(sc.objects):
    if o.type in ('CAMERA', 'LIGHT'):
        o.hide_render = True
cam = setup_render((1000, 1000) if kind != 'full' else (900, 1100))
arm = bpy.data.objects.get('SR_Rig')
VIEWS = {'front': (0, -1, 0), 'q3r': (-0.7, -0.7, 0.25), 'side': (-1, 0, 0), 'q3l': (0.7, -0.7, 0.25), 'top': (0, -0.05, 1), 'back': (0, 1, 0)}
if arm and kind in ('full', 'arm'):                   # rest (T) pose
    if arm.animation_data:
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
    bpy.context.view_layer.update()
if kind == 'full':
    for n in ('front', 'q3r', 'side', 'back'):
        shoot(cam, (0, 0, 0.95), VIEWS[n], 2.5, f'{out}_{n}.png')
elif kind == 'arm':
    tgt = Vector((-0.80, -0.05, 1.50))
    for n in ('front', 'top', 'q3r'):
        shoot(cam, tgt, VIEWS[n], 0.75, f'{out}_{n}.png')
elif kind == 'pose':
    for spec in argv[2:]:
        act, fr = spec.split(':')
        arm.animation_data.action = bpy.data.actions[act]
        sc.frame_set(int(fr))
        for n in ('q3r', 'side'):
            shoot(cam, (0, -0.2, 0.95), VIEWS[n], 2.5, f'{out}_{act}_{fr}_{n}.png')
elif kind == 'muzzle':                                # aim pose close-up around the hitscan Muzzle (Unity 0.25, 1.25, 0.8)
    arm.animation_data.action = bpy.data.actions['Robot_AimTelegraph']
    sc.frame_set(30)
    for n, v in (('q3r', (-0.8, -0.5, 0.3)), ('front', (-0.25, -1, 0.1)), ('side', (-1, 0, 0.05))):
        shoot(cam, (-0.30, -0.55, 1.30), v, 0.9, f'{out}_{n}.png')
