# Katana_Cyber_v01 finalize: restore the shipping materials, rebuild LOD0, export both GLBs.
# Prepend STEP = 'materials' | 'lod' | 'export' before running (MCP safe mode: no argv).
# Used by the surface fix and again by the edge / spine fix (lod() protects VG_EdgeBand + VG_BackBand and guards
# UV folds; materials() drops the helper attributes, incl. 'spinefix_strip' once katana_spine_fix_texmap.py ran).
import bpy

ROOT = 'C:/dev/Cyber/ArtSource/Weapons/Katana/'
LOD_TARGET = 14900  # <= 15k with a little headroom
GUARD_R = 0.004     # m, source verts this close to a UV-folded LOD0 triangle are frozen
HELPERS = ('uv_fix_island', 'old_tex_ok', 'spinefix_strip')


def katana_depsgraph():
    sc = bpy.data.scenes['Katana_Cyber_Post']
    dg = sc.view_layers[0].depsgraph
    dg.update()
    return dg


def eval_tris(name):
    dg = katana_depsgraph()
    o = bpy.data.objects[name].evaluated_get(dg)
    me = o.to_mesh()
    me.calc_loop_triangles()
    n = len(me.loop_triangles), len(me.vertices)
    o.to_mesh_clear()
    return n


def materials():
    me = bpy.data.objects['Katana_Cyber_v01'].data
    me.materials[0] = bpy.data.materials['M_Katana_Cyber_v01']
    for name in ('BaseColor', 'ORM', 'Normal'):
        for res in ('4K', '2K'):
            img = bpy.data.images['Katana_Cyber_v01_%s_%s' % (name, res)]
            img.reload()
            print('reloaded', img.name, img.size[:], img.filepath)
    for n in HELPERS:
        a = me.attributes.get(n)
        if a:
            me.attributes.remove(a)
    if 'UV_PreFix' in me.uv_layers:
        me.uv_layers.remove(me.uv_layers['UV_PreFix'])
    me.uv_layers.active = me.uv_layers['UV_Post']
    me.uv_layers['UV_Post'].active_render = True
    bpy.data.meshes['Katana_Cyber_v01_mesh_PreSurfaceFix'].use_fake_user = True
    for n in ('Katana_Cyber_v01_BaseColor_4K_bake', 'Katana_Cyber_v01_ORM_4K_bake', 'Katana_Cyber_v01_Normal_4K_bake'):
        img = bpy.data.images.get(n)
        if img:
            bpy.data.images.remove(img)
    print('uv layers', [l.name for l in me.uv_layers], 'attrs', [a.name for a in me.attributes if not a.name.startswith('.')])


def lod():
    base_ob = bpy.data.objects['Katana_Cyber_v01']
    base = base_ob.data
    # edge / back strips of katana_edge_fix_geo.py (structured strips, point cap + their VARCO boundary) are never
    # decimated
    band = set()
    for gname in ('VG_EdgeBand', 'VG_BackBand'):
        g = base_ob.vertex_groups.get(gname)
        if g is None:
            continue
        for v in base.vertices:
            for ge in v.groups:
                if ge.group == g.index and ge.weight > 0.5:
                    band.add(v.index)
    lod_ob = bpy.data.objects['Katana_Cyber_v01_LOD0']
    old = lod_ob.data
    new = base.copy()
    lod_ob.data = new
    bpy.data.meshes.remove(old)
    new.name = 'Katana_Cyber_v01_LOD0_mesh'
    new.materials[0] = bpy.data.materials['M_Katana_Cyber_v01_LOD0']
    pid = new.attributes['part_id'].data
    blade_only = {}
    for p in new.polygons:
        for i in p.vertices:
            blade_only[i] = blade_only.get(i, True) and pid[p.index].value == 0
    vg = lod_ob.vertex_groups.get('VG_LOD_Decimate') or lod_ob.vertex_groups.new(name='VG_LOD_Decimate')
    dec = lod_ob.modifiers['Decimate_LOD0']
    dec.vertex_group = 'VG_LOD_Decimate'
    dec.vertex_group_factor = 1.0
    dec.invert_vertex_group = False
    # Collapse can fold UVs on the thin blade (the 1st LOD0 had 176 px of overlap). After each pass the UV
    # overlaps of the evaluated LOD0 are measured exactly; source verts within GUARD_R of a folded triangle
    # are frozen and the ratio search is repeated, until the LOD0 UVs have no overlap.
    guard = set()
    for it in range(8):
        free = [i for i, b in blade_only.items() if b and i not in band and i not in guard]
        vg.add(list(blade_only.keys()), 0.0, 'REPLACE')
        vg.add(free, 1.0, 'REPLACE')
        lo, hi = 0.2, 1.0
        for _ in range(16):
            mid = 0.5 * (lo + hi)
            dec.ratio = mid
            if eval_tris('Katana_Cyber_v01_LOD0')[0] <= LOD_TARGET:
                lo = mid
            else:
                hi = mid
        dec.ratio = lo
        ov = uv_overlaps('Katana_Cyber_v01_LOD0')
        print('LOD0 pass %d: band %d guard %d ratio %.4f tris/verts %s, UV overlap pairs %d area %.2f px2@4096'
              % (it, len(band), len(guard), lo, eval_tris('Katana_Cyber_v01_LOD0'), len(ov), sum(q[0] for q in ov)))
        if not ov:
            break
        centers = [c for q in ov for c in q[1:]]
        for v in new.vertices:
            if blade_only.get(v.index) and v.index not in guard:
                for c in centers:
                    if (v.co - c).length < GUARD_R:
                        guard.add(v.index)
                        break
    print('LOD0 post tris/verts', eval_tris('Katana_Cyber_v01'))


def _tri_area(p):
    return 0.5 * ((p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[2][0] - p[0][0]) * (p[1][1] - p[0][1]))


def _clip(subject, clipper):
    # Sutherland-Hodgman against a CCW triangle
    out = subject
    for i in range(3):
        a, b = clipper[i], clipper[(i + 1) % 3]
        inp, out = out, []
        if not inp:
            break
        s = inp[-1]
        for e in inp:
            ein = (b[0] - a[0]) * (e[1] - a[1]) - (b[1] - a[1]) * (e[0] - a[0]) >= 0.0
            sin = (b[0] - a[0]) * (s[1] - a[1]) - (b[1] - a[1]) * (s[0] - a[0]) >= 0.0
            if ein != sin:
                den = (a[0] - b[0]) * (s[1] - e[1]) - (a[1] - b[1]) * (s[0] - e[0])
                if abs(den) > 1e-30:
                    tt = ((a[0] - s[0]) * (s[1] - e[1]) - (a[1] - s[1]) * (s[0] - e[0])) / den
                    out.append((a[0] + tt * (b[0] - a[0]), a[1] + tt * (b[1] - a[1])))
            if ein:
                out.append(e)
            s = e
    return out


def uv_overlaps(name, res=4096.0, min_px=0.01):
    """Exact pairwise UV-triangle overlap of the evaluated mesh: [(area px^2 at res, centre_a, centre_b)]."""
    dg = katana_depsgraph()
    o = bpy.data.objects[name].evaluated_get(dg)
    me = o.to_mesh()
    me.calc_loop_triangles()
    uv = me.uv_layers.active.data
    tris = []
    for lt in me.loop_triangles:
        p = [tuple(uv[l].uv) for l in lt.loops]
        if _tri_area(p) < 0:
            p = [p[0], p[2], p[1]]
        tris.append((p, lt.center.copy()))
    cell = 1.0 / 256.0
    grid = {}
    for k, (p, c) in enumerate(tris):
        for gx in range(int(min(q[0] for q in p) / cell), int(max(q[0] for q in p) / cell) + 1):
            for gy in range(int(min(q[1] for q in p) / cell), int(max(q[1] for q in p) / cell) + 1):
                grid.setdefault((gx, gy), []).append(k)
    seen = set()
    out = []
    for lst in grid.values():
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                a, b = (lst[i], lst[j]) if lst[i] < lst[j] else (lst[j], lst[i])
                if (a, b) in seen:
                    continue
                seen.add((a, b))
                pa, pb = tris[a][0], tris[b][0]
                if max(q[0] for q in pa) <= min(q[0] for q in pb) or max(q[0] for q in pb) <= min(q[0] for q in pa):
                    continue
                if max(q[1] for q in pa) <= min(q[1] for q in pb) or max(q[1] for q in pb) <= min(q[1] for q in pa):
                    continue
                poly = _clip(list(pa), list(pb))
                if len(poly) >= 3:
                    ar = 0.0
                    for m in range(len(poly)):
                        ar += poly[m][0] * poly[(m + 1) % len(poly)][1] - poly[(m + 1) % len(poly)][0] * poly[m][1]
                    ar = abs(0.5 * ar) * res * res
                    if ar > min_px:
                        out.append((ar, tris[a][1], tris[b][1]))
    o.to_mesh_clear()
    return out


def export():
    sc = bpy.data.scenes['Katana_Cyber_Post']
    win = bpy.context.window
    prev = win.scene
    win.scene = sc
    vl = sc.view_layers[0]
    try:
        for obn, fn in (('Katana_Cyber_v01', 'Export/Katana_Cyber_v01_post_4K.glb'),
                        ('Katana_Cyber_v01_LOD0', 'Export/Katana_Cyber_v01_game_LOD0_2K.glb')):
            for o in sc.objects:
                o.select_set(False, view_layer=vl)
            ob = bpy.data.objects[obn]
            hidden = ob.hide_get(view_layer=vl)
            ob.hide_set(False, view_layer=vl)
            ob.select_set(True, view_layer=vl)
            vl.objects.active = ob
            bpy.ops.export_scene.gltf(filepath=ROOT + fn, export_format='GLB', use_selection=True, use_active_scene=True,
                                      export_apply=True, export_tangents=True, export_yup=True,
                                      export_image_format='AUTO', export_materials='EXPORT',
                                      export_attributes=False, export_extras=False,
                                      export_cameras=False, export_lights=False)
            ob.select_set(False, view_layer=vl)
            ob.hide_set(hidden, view_layer=vl)
            print('exported', fn)
    finally:
        win.scene = prev


if STEP == 'materials':
    materials()
elif STEP == 'lod':
    lod()
elif STEP == 'export':
    export()
