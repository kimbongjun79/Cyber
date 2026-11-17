# Katana_Cyber_v01 handle slim (2026-11-10): grip cross-section 32 x 25 -> 29 x 22.5 mm (y x x), about -10 %.
# Background: blender -b --factory-startup --disable-autoexec Katana_Cyber_v01.blend --python tools/katana_bg_run.py -- slim save
#
# Scales the x / y of every handle vertex (faces with part_id 2 fuchi, 3 wrap, 4 kashira; incl. the fuchi top ring at
# z = 56 that the guard back plate shares) about the handle axis (x = y = 0) by SX = 22.5 / 25, SY = 29 / 32, so the
# fuchi (33.5 x 26.5 -> 30.36 x 23.85) and kashira (33 x 26 -> 29.91 x 23.40) keep the wrap's axis ratios.
# z (length 242, chamfer steps, dome), blade, guard outline / thickness, object transform and origin are untouched; the
# guard back plate only follows with its inner ring (planar at z = 56, no gap). UV_Post and the baked maps are kept,
# so the cord / diamond / fittings pattern keeps its count and position (it is ~10 % narrower around the grip).
#
# Idempotent: the factors come from the measured wrap half widths, so a second run is a no-op. It is applied to the
# shipping mesh, the LOD0 mesh (a full copy decimated by modifier on blade verts only) and the edge-fix restart mesh
# 'Katana_Cyber_v01_mesh_PreEdgeFix', so a re-run of katana_bg_run.py geo:edge ... keeps the slim handle. A rebuild
# from scratch with katana_surface_fix_geo.py (ELL = the pre-slim build sizes) needs this step again afterwards.
import bpy

WRAP_HALF = (11.25, 14.5)   # mm, target wrap half widths (x, y) = 22.5 x 29.0 outer
HANDLE_PARTS = {2, 3, 4}
MESHES = ('Katana_Cyber_v01_mesh', 'Katana_Cyber_v01_LOD0_mesh', 'Katana_Cyber_v01_mesh_PreEdgeFix')


def slim(me):
    pid = me.attributes['part_id'].data
    vparts = {}
    for p in me.polygons:
        for i in p.vertices:
            vparts.setdefault(i, set()).add(pid[p.index].value)
    handle = [i for i, s in vparts.items() if s & HANDLE_PARTS]
    wrap = [i for i, s in vparts.items() if s == {3}]
    ax = max(abs(me.vertices[i].co.x) for i in wrap) * 1000.0
    ay = max(abs(me.vertices[i].co.y) for i in wrap) * 1000.0
    fx, fy = WRAP_HALF[0] / ax, WRAP_HALF[1] / ay
    if abs(fx - 1.0) < 1e-6 and abs(fy - 1.0) < 1e-6:
        print('slim %s: already %.3f x %.3f (y x x), no change' % (me.name, 2 * ay, 2 * ax))
        return
    for i in handle:
        co = me.vertices[i].co
        co.x *= fx
        co.y *= fy
    me.update()
    print('slim %s: wrap %.3f x %.3f -> %.3f x %.3f (y x x), factors x %.6f y %.6f, %d handle verts'
          % (me.name, 2 * ay, 2 * ax, 2 * WRAP_HALF[1], 2 * WRAP_HALF[0], fx, fy, len(handle)))


for name in MESHES:
    slim(bpy.data.meshes[name])
