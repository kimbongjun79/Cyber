# SecurityRobot v02 verification (read-only, never saves).
#   blend : blender -b --factory-startup --disable-autoexec SecurityRobot_v02.blend --python tools/robot_v02_verify.py -- <out.json>
#   fbx   : blender -b --factory-startup --disable-autoexec --python tools/robot_v02_verify.py -- <out.json> Export/SecurityRobot_v02.fbx
# Samples every frame of the five game clips (muzzle / barrel vs the hit-scan contract, hips drift, held frames, continuity),
# records rest-pose sockets, mesh / UV / corner-normal / material facts so the blend and the re-imported FBX can be diffed.
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(argv[0]); FBX = argv[1] if len(argv) > 1 else None
if FBX:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.abspath(FBX), use_anim=True)
    sc = bpy.context.scene
else:
    sc = bpy.data.scenes['SecurityRobot']
    for wm in bpy.data.window_managers:
        for w in wm.windows:
            w.scene = sc
    assert bpy.context.scene == sc
arm = next(o for o in sc.objects if o.type == 'ARMATURE')
meshes = {o.name: o for o in sc.objects if o.type == 'MESH'}
CLIPS = ('Robot_Idle', 'Robot_AimTelegraph', 'Robot_Fire', 'Robot_Hit', 'Robot_Exit')
MUZZLE_U = Vector((0.25, 1.25, 0.8))
R = {'source': FBX or bpy.data.filepath, 'armature': arm.name, 'bones': [b.name for b in arm.data.bones],
     'actions': sorted(a.name for a in bpy.data.actions), 'object_anim_on_root': bool(arm.animation_data and arm.animation_data.action
                                                                                     and any(fc.data_path in ('location', 'rotation_euler', 'rotation_quaternion', 'scale') for fc in getattr(arm.animation_data.action, 'fcurves', [])))}

def u(v):
    w = arm.matrix_world @ v
    return Vector((-w.x, w.z, -w.y))

def bone_u(name):
    return u(arm.pose.bones[name].head)

def find_action(clip):
    for a in bpy.data.actions:
        if a.name == clip or a.name.endswith('|' + clip):
            return a
    return None

def pose_vec():
    return np.array([list(arm.pose.bones[b.name].matrix.translation) + list(arm.pose.bones[b.name].matrix.to_quaternion()) for b in arm.data.bones])

clips = {}
poses = {}
for clip in CLIPS:
    act = find_action(clip)
    if act is None:
        clips[clip] = None; continue
    arm.animation_data.action = act
    if hasattr(arm.animation_data, 'action_slot') and act.slots and arm.animation_data.action_slot is None:
        arm.animation_data.action_slot = act.slots[0]
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    rows = []; pv = {}
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        mz, br, hp = bone_u('MuzzleSocket'), bone_u('Barrel_R'), bone_u('Hips')
        rows.append({'f': f - f0, 'muzzle_err_cm': round((mz - MUZZLE_U).length * 100, 3),
                     'barrel_vs_fwd_deg': round(math.degrees((mz - br).angle(Vector((0, 0, 1)))), 3),
                     'muzzle': [round(x, 4) for x in mz], 'hips': [round(x, 4) for x in hp]})
        pv[f - f0] = pose_vec()
    poses[clip] = pv
    clips[clip] = {'frames': [f0, f1], 'rows': rows}
# held frames / continuity (bone head positions in m, rotations as quaternion components)
def pdiff(a, b):
    d = np.abs(a - b)
    return {'pos_m': float(d[:, :3].max()), 'quat': float(np.minimum(d[:, 3:], np.abs(np.abs(a[:, 3:]) - np.abs(b[:, 3:]))).max())}
chk = {}
if poses.get('Robot_AimTelegraph'):
    A = poses['Robot_AimTelegraph']
    chk['aim_last_0.3s_frames_21_30_max_delta'] = max((pdiff(A[21], A[f]) for f in range(21, 31)), key=lambda d: d['pos_m'] + d['quat'])
    if poses.get('Robot_Idle'):
        chk['aim_f0_vs_idle_f0'] = pdiff(A[0], poses['Robot_Idle'][0])
    if poses.get('Robot_Fire'):
        chk['fire_f0_vs_aim_f30'] = pdiff(poses['Robot_Fire'][0], A[30])
        chk['fire_f9_vs_aim_f30'] = pdiff(poses['Robot_Fire'][9], A[30])
if poses.get('Robot_Idle'):
    chk['idle_loop_f0_vs_f90'] = pdiff(poses['Robot_Idle'][0], poses['Robot_Idle'][90])
if poses.get('Robot_Hit') and poses.get('Robot_Idle'):
    chk['hit_f0_vs_idle_f0'] = pdiff(poses['Robot_Hit'][0], poses['Robot_Idle'][0])
    chk['hit_f11_vs_idle_f0'] = pdiff(poses['Robot_Hit'][11], poses['Robot_Idle'][0])
R['continuity'] = chk
R['clips'] = clips
# rest sockets
arm.animation_data.action = None
for pb in arm.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
bpy.context.view_layer.update()
R['rest_u'] = {n: [round(x, 4) for x in u(arm.data.bones[n].head_local)] for n in
               ('Hips', 'Chest', 'Clavicle_R', 'UpperArm_R', 'Forearm_R', 'Barrel_R', 'BarrelKick_R', 'MuzzleSocket', 'VisorSocket')}
# meshes: counts, materials + texture files, UV + corner normals keyed by (position, uv) for blend <-> fbx diffs
mesh_facts = {}
for name, o in meshes.items():
    me = o.data
    me.calc_loop_triangles()
    mats = []
    for m in me.materials:
        imgs = sorted({bpy.path.basename(n.image.filepath.replace('\\', '/')) for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image}) if m and m.node_tree else []
        mats.append({'name': m.name if m else None, 'images': imgs})
    groups = {g.index: g.name for g in o.vertex_groups}
    unweighted = sum(1 for v in me.vertices if not v.groups or sum(g.weight for g in v.groups) < 1e-4)
    maxinf = max((sum(1 for g in v.groups if g.weight > 1e-4) for v in me.vertices), default=0)
    W = o.matrix_world
    key = {}
    uvd = me.uv_layers.active.data if me.uv_layers else None
    for p in me.polygons:
        for li in p.loop_indices:
            co = W @ me.vertices[me.loops[li].vertex_index].co
            uvk = tuple(np.round(uvd[li].uv, 4)) if uvd else (0, 0)
            n = (W.to_3x3() @ me.corner_normals[li].vector).normalized()
            key[(tuple(np.round(co, 4)), uvk)] = list(n)
    ks = sorted(key)
    np.save(OUT.replace('.json', f'_{name}_corners.npy'), np.array([list(k[0]) + list(k[1]) + key[k] for k in ks], np.float64))
    ws = np.array([(W @ v.co)[:] for v in me.vertices])
    mesh_facts[name] = {'verts': len(me.vertices), 'tris': len(me.loop_triangles), 'uv_layers': [l.name for l in me.uv_layers],
                        'materials': mats, 'vertex_groups': len(groups), 'unweighted_verts': unweighted, 'max_influences': maxinf,
                        'bbox_min': ws.min(0).round(4).tolist(), 'bbox_max': ws.max(0).round(4).tolist(), 'corner_keys': len(ks)}
R['meshes'] = mesh_facts
json.dump(R, open(OUT, 'w'), indent=1)
print('WROTE', OUT, 'actions', len(R['actions']), 'meshes', {k: (v['tris'], v['verts']) for k, v in mesh_facts.items()})
for clip, c in clips.items():
    if c:
        e = [r['muzzle_err_cm'] for r in c['rows']]
        print('CLIP', clip, c['frames'], 'muzzle err cm max %.3f' % max(e))
print('CONT', json.dumps(chk))
