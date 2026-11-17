# Mesh / rig stats of SecurityRobot_v01.blend (read-only):  blender -b SecurityRobot_v01.blend --python robot_stats.py
import bpy
for o in bpy.data.objects:
    if o.type == 'MESH':
        me = o.data
        me.calc_loop_triangles()
        groups = {g.name for g in o.vertex_groups}
        unweighted = sum(1 for v in me.vertices if not v.groups or sum(g.weight for g in v.groups) < 1e-4)
        maxinf = max(len(v.groups) for v in me.vertices)
        print(f'MESH {o.name}: verts {len(me.vertices)} tris {len(me.loop_triangles)} uv {[u.name for u in me.uv_layers]} '
              f'mats {[m.name for m in me.materials]} groups {len(groups)} unweighted_verts {unweighted} max_influences {maxinf}')
    elif o.type == 'ARMATURE':
        print(f'ARMATURE {o.name}: bones {len(o.data.bones)} deform {sum(b.use_deform for b in o.data.bones)} '
              f'non-deform {[b.name for b in o.data.bones if not b.use_deform]} obj_loc {tuple(o.location)} rot {tuple(o.rotation_euler)} scale {tuple(o.scale)}')
for m in bpy.data.materials:
    if m.users:
        print('MAT', m.name, sorted({n.image.name + ' -> ' + n.image.filepath for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image}))
print('ACTIONS', [(a.name, tuple(a.frame_range)) for a in bpy.data.actions])
