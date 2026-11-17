# Background check: exact pairwise UV overlap of the re-imported GLBs (mesh as exported, no modifiers).
import bpy, os, math
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# prepend: OBJS = [object names]; checks the evaluated mesh (modifiers applied) in Katana_Cyber_Post
def tri_area(p):
    return 0.5 * ((p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[2][0] - p[0][0]) * (p[1][1] - p[0][1]))


def clip(subject, clipper):
    # Sutherland-Hodgman, clipper CCW convex
    out = subject
    for i in range(len(clipper)):
        a, b = clipper[i], clipper[(i + 1) % len(clipper)]
        inp = out
        out = []
        if not inp:
            break
        def inside(p):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0.0
        def inter(p, q):
            x1, y1, x2, y2 = a[0], a[1], b[0], b[1]
            x3, y3, x4, y4 = p[0], p[1], q[0], q[1]
            den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
            if abs(den) < 1e-30:
                return q
            tt = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
            return (x1 + tt * (x2 - x1), y1 + tt * (y2 - y1))
        s = inp[-1]
        for e in inp:
            if inside(e):
                if not inside(s):
                    out.append(inter(s, e))
                out.append(e)
            elif inside(s):
                out.append(inter(s, e))
            s = e
    return out


def poly_area(p):
    a = 0.0
    for i in range(len(p)):
        a += p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1]
    return 0.5 * a



RES = 4096.0
for fn in ('Export/Katana_Cyber_v01_post_4K.glb', 'Export/Katana_Cyber_v01_game_LOD0_2K.glb'):
    s = bpy.data.scenes.new('uv_' + os.path.basename(fn))
    bpy.context.window.scene = s
    bpy.ops.import_scene.gltf(filepath=os.path.join(root, fn))
    for o in [o for o in s.objects if o.type == 'MESH']:
        me = o.data
        me.calc_loop_triangles()
        uv = me.uv_layers.active.data
        tris = []
        for lt in me.loop_triangles:
            p = [tuple(uv[l].uv) for l in lt.loops]
            if tri_area(p) < 0:
                p = [p[0], p[2], p[1]]
            tris.append(p)
        cell = 1.0 / 256.0
        grid = {}
        for k, p in enumerate(tris):
            for gx in range(int(min(q[0] for q in p) / cell), int(max(q[0] for q in p) / cell) + 1):
                for gy in range(int(min(q[1] for q in p) / cell), int(max(q[1] for q in p) / cell) + 1):
                    grid.setdefault((gx, gy), []).append(k)
        seen = set(); total = 0.0; pairs = 0
        for lst in grid.values():
            for i in range(len(lst)):
                for j in range(i + 1, len(lst)):
                    key = (min(lst[i], lst[j]), max(lst[i], lst[j]))
                    if key in seen:
                        continue
                    seen.add(key)
                    pa, pb = tris[key[0]], tris[key[1]]
                    if max(q[0] for q in pa) <= min(q[0] for q in pb) or max(q[0] for q in pb) <= min(q[0] for q in pa):
                        continue
                    if max(q[1] for q in pa) <= min(q[1] for q in pb) or max(q[1] for q in pb) <= min(q[1] for q in pa):
                        continue
                    ip = clip(list(pa), list(pb))
                    if len(ip) >= 3:
                        ar = abs(poly_area(ip)) * RES * RES
                        if ar > 0.01:
                            total += ar; pairs += 1
        print('UVCHECK', fn, o.name, 'tris', len(tris), 'overlapping pairs', pairs, 'area px2@4096 %.2f' % total)
