"""Read-only: corner-normal agreement of LA8_* vs mirrored CA8_* at the rest pose, counted, with the non-manifold share of bad corners.
  blender -b --factory-startup --disable-autoexec work/LArm_v08b_mirror.blend --python dg_normals_check.py -- OUT.json"""
import sys, json, math
import bpy, bmesh
from mathutils import Vector

out = sys.argv[sys.argv.index("--") + 1:][0]
R = {}
dg = bpy.context.evaluated_depsgraph_get()
for o in [o for o in bpy.data.objects if o.name.startswith("CA8_") and "High" not in o.name]:
    m = bpy.data.objects[o.name.replace("CA8_", "LA8_")]
    a = o.evaluated_get(dg).to_mesh(); b = m.evaluated_get(dg).to_mesh()
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    nonman = {v.index for v in bm.verts if not v.is_manifold or any(not e.is_manifold for e in v.link_edges)}
    bm.free()
    ca, cb = a.corner_normals, b.corner_normals
    n = 0; over1 = 0; over5 = 0; bad_nm = 0; worst = 0.0
    for pa, pb in zip(a.polygons, b.polygons):
        mb = {b.loops[li].vertex_index: li for li in pb.loop_indices}
        for li in pa.loop_indices:
            vi = a.loops[li].vertex_index
            u = ca[li].vector; w = cb[mb[vi]].vector; n += 1
            d = math.degrees(Vector((-u.x, u.y, u.z)).angle(w, 0.0))
            worst = max(worst, d)
            if d > 1:
                over1 += 1; bad_nm += vi in nonman
            over5 += d > 5
    R[o.name] = {"corners": n, "over_1deg": over1, "over_5deg": over5, "max_deg": worst, "bad_at_nonmanifold_verts": bad_nm,
                 "nonmanifold_verts": len(nonman)}
    o.evaluated_get(dg).to_mesh_clear(); m.evaluated_get(dg).to_mesh_clear()
    print(o.name, R[o.name], flush=True)
json.dump(R, open(out, "w"), indent=1)
