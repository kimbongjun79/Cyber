# Inspect the raw VARCO GLB in an isolated background Blender (never the user's open session):
#   blender -b --factory-startup --python tools/robot_inspect_raw.py -- <glb> <out_dir>
import bpy, sys, os, math, mathutils
argv = sys.argv[sys.argv.index('--') + 1:]
glb, out = argv[0], argv[1]
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
sc = bpy.context.scene
for o in sc.objects:
    line = f'OBJ {o.name} type={o.type} parent={o.parent.name if o.parent else None} loc={tuple(round(v,3) for v in o.location)} rot={tuple(round(math.degrees(v),1) for v in o.rotation_euler)} scale={tuple(round(v,3) for v in o.scale)}'
    if o.type == 'MESH':
        me = o.data
        me.calc_loop_triangles()
        ws = [o.matrix_world @ v.co for v in me.vertices]
        mn = mathutils.Vector([min(w[i] for w in ws) for i in range(3)])
        mx = mathutils.Vector([max(w[i] for w in ws) for i in range(3)])
        line += f' verts={len(me.vertices)} tris={len(me.loop_triangles)} uv={[u.name for u in me.uv_layers]} mats={[m.name for m in me.materials]} bbox_min={tuple(round(v,3) for v in mn)} bbox_max={tuple(round(v,3) for v in mx)}'
    if o.type == 'ARMATURE':
        line += f' bones={len(o.data.bones)}'
    print(line)
for m in bpy.data.materials:
    if m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                print('TEX', m.name, n.image.name, tuple(n.image.size), [l.to_node.name + ':' + l.to_socket.name for l in n.outputs[0].links])
# preview renders: front (-Y view in Blender), right side, back, top
meshes = [o for o in sc.objects if o.type == 'MESH']
ws = [o.matrix_world @ mathutils.Vector(c) for o in meshes for c in o.bound_box]
mn = mathutils.Vector([min(w[i] for w in ws) for i in range(3)]); mx = mathutils.Vector([max(w[i] for w in ws) for i in range(3)])
ctr = (mn + mx) / 2; size = max(mx - mn)
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'TEXTURE'
sc.render.resolution_x = 900; sc.render.resolution_y = 1200
w = bpy.data.worlds.new('w'); sc.world = w
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = size * 1.1
for name, d in {'front': (0, -1, 0), 'right': (1, 0, 0), 'back': (0, 1, 0), 'left': (-1, 0, 0)}.items():
    dv = mathutils.Vector(d)
    cam.location = ctr + dv * size * 3
    cam.rotation_euler = (-dv).to_track_quat('-Z', 'Z').to_euler()
    sc.render.filepath = os.path.join(out, f'raw_{name}.png')
    bpy.ops.render.render(write_still=True)
print('BBOX', tuple(round(v, 3) for v in mn), tuple(round(v, 3) for v in mx))
