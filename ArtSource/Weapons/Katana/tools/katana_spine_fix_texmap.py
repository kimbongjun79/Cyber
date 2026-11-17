# Katana_Cyber_v01 spine (back) fix, texture step A (Blender, background):
#   blender -b Katana_Cyber_v01.blend --python tools/katana_spine_fix_texmap.py
# For every 4K texel covered by the back-strip islands (faces with the 'spinefix_strip' attribute written by
# katana_edge_fix_geo.py PASS 'back') find the 3D point of the strip, the nearest point of the pre-edge-fix blade
# ('Katana_Cyber_v01_mesh_PreEdgeFix', the VARCO blade the shipped textures were baked for) and its UV_Post there.
# Writes work/spinefix/back_texel_map.npz (x, y texel; u, v old UV); katana_spine_fix_tex.py samples the maps.
import bpy, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + os.sep
N = 4096

new = bpy.data.meshes['Katana_Cyber_v01_mesh']
old = bpy.data.meshes['Katana_Cyber_v01_mesh_PreEdgeFix']
# old blade surface (part_id 0) as triangles
old.calc_loop_triangles()
opid = old.attributes['part_id'].data
ouv = old.uv_layers['UV_Post'].data
otris, ouvs = [], []
for lt in old.loop_triangles:
    if opid[lt.polygon_index].value != 0:
        continue
    otris.append(tuple(lt.vertices))
    ouvs.append([Vector((ouv[l].uv.x, ouv[l].uv.y, 0.0)) for l in lt.loops])
bvh = BVHTree.FromPolygons([v.co for v in old.vertices], otris)
oco = [v.co for v in old.vertices]

new.calc_loop_triangles()
st = new.attributes['spinefix_strip'].data
nuv = new.uv_layers['UV_Post'].data
xs, ys, us, vs = [], [], [], []
far = 0.0
nt = 0
for lt in new.loop_triangles:
    if st[lt.polygon_index].value != 1:
        continue
    nt += 1
    P = [new.vertices[i].co for i in lt.vertices]
    T = np.array([(nuv[l].uv.x * N - 0.5, (1.0 - nuv[l].uv.y) * N - 0.5) for l in lt.loops])   # texel centres
    x0, x1 = int(np.floor(T[:, 0].min())), int(np.ceil(T[:, 0].max()))
    y0, y1 = int(np.floor(T[:, 1].min())), int(np.ceil(T[:, 1].max()))
    X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
    (ax, ay), (bx, by), (cx, cy) = T
    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(den) < 1e-12:
        continue
    l0 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den
    l1 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den
    l2 = 1.0 - l0 - l1
    m = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
    for px, py, a, b, c in zip(X[m], Y[m], l0[m], l1[m], l2[m]):
        p = P[0] * a + P[1] * b + P[2] * c
        hit, nrm, idx, dist = bvh.find_nearest(p)
        far = max(far, dist)
        q = barycentric_transform(hit, oco[otris[idx][0]], oco[otris[idx][1]], oco[otris[idx][2]], *ouvs[idx])
        xs.append(px); ys.append(py); us.append(q.x); vs.append(q.y)
out = ROOT + 'work/spinefix/back_texel_map.npz'
np.savez_compressed(out, x=np.array(xs, np.int32), y=np.array(ys, np.int32), u=np.array(us, np.float32), v=np.array(vs, np.float32))
print('strip triangles %d, texels %d, max distance to the old blade %.3f mm -> %s' % (nt, len(xs), far * 1000.0, out))
