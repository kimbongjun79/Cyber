# blender -b --factory-startup --python robot_inspect_rig.py -- <fbx>
import bpy, sys, math, mathutils
argv = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=argv[0])
for o in bpy.context.scene.objects:
    print('OBJ', o.name, o.type, 'parent=', o.parent.name if o.parent else None, 'scale', tuple(round(v, 4) for v in o.scale),
          'rot', tuple(round(math.degrees(v), 1) for v in o.rotation_euler), 'anim', bool(o.animation_data and o.animation_data.action))
    if o.type == 'ARMATURE':
        for b in o.data.bones:
            h = o.matrix_world @ b.head_local; t = o.matrix_world @ b.tail_local
            print('BONE', b.name, 'parent=', b.parent.name if b.parent else None, 'head', tuple(round(v, 3) for v in h), 'tail', tuple(round(v, 3) for v in t))
    if o.type == 'MESH':
        me = o.data
        ws = [o.matrix_world @ v.co for v in me.vertices]
        print('  verts', len(me.vertices), 'polys', len(me.polygons), 'groups', len(o.vertex_groups), 'mats', [m.name for m in me.materials])
        print('  bbox', tuple(round(min(w[i] for w in ws), 3) for i in range(3)), tuple(round(max(w[i] for w in ws), 3) for i in range(3)))
        cnt = {}
        for v in me.vertices:
            if v.groups:
                g = max(v.groups, key=lambda g: g.weight)
                cnt[o.vertex_groups[g.group].name] = cnt.get(o.vertex_groups[g.group].name, 0) + 1
        print('  dominant', sorted(cnt.items(), key=lambda x: -x[1]))
print('ACTIONS', [a.name for a in bpy.data.actions])
