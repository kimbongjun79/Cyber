# Sample every clip frame-by-frame (read-only):  blender -b <blend|--> --python robot_verify.py -- [fbx]
# With an fbx argument the file is imported into an empty scene first (re-import check of the export).
import bpy, sys, math, json
import numpy as np
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if argv:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=argv[0], use_anim=True)
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == 'ARMATURE')
meshes = [o for o in sc.objects if o.type == 'MESH']
print('ARMATURE', arm.name, 'bones', len(arm.data.bones), 'meshes', [(m.name, len(m.data.polygons), [x.name for x in m.data.materials]) for m in meshes])
print('ACTIONS', [(a.name, tuple(a.frame_range)) for a in bpy.data.actions])
M = Vector((0.25, 1.25, 0.8))

def b2u_m(mw, v):
    w = mw @ v
    return Vector((-w.x, w.z, -w.y))

def bone_u(name, tail=False):
    pb = arm.pose.bones[name]
    return b2u_m(arm.matrix_world, pb.tail if tail else pb.head)

def mesh_stats():
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in meshes:
        oe = o.evaluated_get(dg); me = oe.to_mesh()
        pts += [tuple(oe.matrix_world @ v.co) for v in me.vertices]; oe.to_mesh_clear()
    a = np.array(pts)
    return a[:, 2].min(), a[:, 2].max(), np.hypot(a[:, 0], a[:, 1]).max()

rep = {}
for act in bpy.data.actions:
    arm.animation_data.action = act
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    rows = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        mz = bone_u('MuzzleSocket'); br = bone_u('Barrel_R')
        d = (mz - br).normalized()
        ang = math.degrees(d.angle(Vector((0, 0, 1))))
        hips = bone_u('Hips')
        rows.append((f, (mz - M).length, ang, tuple(round(x, 3) for x in mz), tuple(round(x, 3) for x in hips)))
    zmin, zmax, rad = mesh_stats()
    rep[act.name] = rows
    print(f'== {act.name} frames {f0}-{f1} ({(f1 - f0) / sc.render.fps:.3f}s)  last-frame mesh z[{zmin:.3f},{zmax:.3f}] max horizontal radius {rad:.3f}')
    for f, dm, ang, mz, hips in rows:
        print(f'  f{f:02d} t={f / sc.render.fps:.3f} muzzle_err {dm * 100:5.1f}cm barrel_vs_+Z {ang:5.1f}deg muzzleU {mz} hipsU {hips}')
# rest-pose facts for the integration contract
arm.animation_data.action = None
for pb in arm.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0)
bpy.context.view_layer.update()
for n in ('Hips', 'Spine', 'Chest', 'Clavicle_R', 'UpperArm_R', 'Forearm_R', 'Barrel_R', 'BarrelKick_R', 'MuzzleSocket', 'VisorSocket'):
    b = arm.data.bones[n]
    print('REST', n, 'headU', tuple(round(x, 4) for x in b2u_m(arm.matrix_world, b.head_local)), 'len', round(b.length * arm.matrix_world.to_scale().x, 4))
