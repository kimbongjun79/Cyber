# blender -b --factory-startup --python robot_raw_closeups.py -- <glb> <out_dir>
import bpy, sys, os
T = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(T, 'robot_render_lib.py')).read())
argv = sys.argv[sys.argv.index('--') + 1:]
glb, out = os.path.abspath(argv[0]), os.path.abspath(argv[1])
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
mn, mx = world_bbox(objs)
ctr = (mn + mx) / 2
print('BBOX', tuple(mn), tuple(mx))
cam = setup_render((1200, 1200))
H = mx.z - mn.z
shoot(cam, ctr, (0, -1, 0), (mx.x - mn.x) * 1.05, os.path.join(out, 'raw_front.png'))
shoot(cam, ctr, (0, 1, 0), (mx.x - mn.x) * 1.05, os.path.join(out, 'raw_backv.png'))
shoot(cam, ctr, (1, 0, 0), H * 1.1, os.path.join(out, 'raw_side_px.png'))
shoot(cam, ctr, (0, 0, 1), (mx.x - mn.x) * 1.05, os.path.join(out, 'raw_top.png'))
# arm ends (x extremes), at shoulder height
zs = ctr.z + H * 0.3
for name, x in (('armend_minx', mn.x + 0.12), ('armend_maxx', mx.x - 0.12)):
    shoot(cam, (x, ctr.y, zs), (0, -1, 0), 0.32, os.path.join(out, f'raw_{name}_front.png'))
    shoot(cam, (x, ctr.y, zs), (0, 0, 1), 0.32, os.path.join(out, f'raw_{name}_top.png'))
