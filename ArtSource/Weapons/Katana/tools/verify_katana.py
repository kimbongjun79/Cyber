# Run: blender -b --factory-startup --disable-autoexec Katana_Cyber_v01.blend --python tools/verify_katana.py
# (cwd = ArtSource/Weapons/Katana). Reopens the saved .blend, then re-imports both exported GLBs into empty
# scenes and measures the re-imported geometry (mm, Blender frame: z = length, y = blade plane, x = thickness).
import bpy, math, os

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
print('BLEND', bpy.data.filepath)
sc = bpy.data.scenes.get('Katana_Cyber_Post')
print('scene Katana_Cyber_Post', sc is not None, 'scenes', [s.name for s in bpy.data.scenes])
for n in ('Katana_Cyber_v01', 'Katana_Cyber_v01_LOD0', 'Katana_VARCO_raw_A', 'Katana_Cyber_v01_BakeSource'):
    o = bpy.data.objects.get(n)
    print('OBJ', n, o is not None and [m.name for m in o.modifiers], o is not None and [l.name for l in o.data.uv_layers])
print('surface-fix sources', 'Katana_Cyber_v01_mesh_PreSurfaceFix' in bpy.data.meshes, 'M_Katana_SurfaceFix_Bake' in bpy.data.materials)


def ring(vs, z, tol=0.02):
    return [p for p in vs if abs(p[2] - z) < tol]


def ext(pts, i):
    return max(p[i] for p in pts) - min(p[i] for p in pts) if pts else float('nan')


for fn in ('Export/Katana_Cyber_v01_post_4K.glb', 'Export/Katana_Cyber_v01_game_LOD0_2K.glb'):
    s = bpy.data.scenes.new('verify_' + os.path.basename(fn))
    bpy.context.window.scene = s
    bpy.ops.import_scene.gltf(filepath=os.path.join(root, fn))
    meshes = [o for o in s.objects if o.type == 'MESH']
    print('GLB', fn, 'objects', [o.name for o in s.objects])
    for o in meshes:
        me = o.data
        me.calc_loop_triangles()
        vs = [tuple(c * 1000.0 for c in (o.matrix_world @ v.co)) for v in me.vertices]
        mn = [min(p[i] for p in vs) for i in range(3)]
        mx = [max(p[i] for p in vs) for i in range(3)]
        print('  mesh', o.name, 'tris', len(me.loop_triangles), 'verts', len(me.vertices), 'uv', [l.name for l in me.uv_layers])
        print('  bbox mm min', [round(v, 2) for v in mn], 'max', [round(v, 2) for v in mx], 'size', [round(b - a, 2) for a, b in zip(mn, mx)])
        tip = max(vs, key=lambda p: p[2])
        print('  overall pommel(0,0,%.2f)->tip %.2f | guard front centre (0,0,64)->tip %.2f | pommel->guard back %.2f'
              % (mn[2], math.dist((0.0, 0.0, mn[2]), tip), math.dist((0.0, 0.0, 64.0), tip), 56.0 - mn[2]))
        for z, label in ((-182.0, 'kashira dome base 23.40x29.91'), (-170.0, 'kashira 23.40x29.91'), (-156.3, 'wrap end 22.5x29'), (-55.5, 'wrap mid 22.5x29'), (45.3, 'wrap end 22.5x29'), (50.5, 'fuchi 23.85x30.36')):
            r = ring(vs, z)
            print('  section z=%.1f (%s): n %d  x %.2f  y %.2f' % (z, label, len(r), ext(r, 0), ext(r, 1)))
        g = [p for p in vs if 55.0 < p[2] < 65.0 and math.hypot(p[0], p[1]) > 20.0]
        print('  guard z %.2f..%.2f (thickness %.2f)  x %.2f  y %.2f' % (min(p[2] for p in g), max(p[2] for p in g), ext(g, 2), ext(g, 0), ext(g, 1)))
        for m in me.materials:
            imgs = [(n.image.name, n.image.size[:], n.image.colorspace_settings.name) for n in m.node_tree.nodes if n.type == 'TEX_IMAGE']
            b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
            links = sorted({l.to_socket.name for l in m.node_tree.links if l.to_node == b})
            print('  material', m.name, 'backface_culling', m.use_backface_culling, 'bsdf inputs linked', links)
            print('  images', imgs)
