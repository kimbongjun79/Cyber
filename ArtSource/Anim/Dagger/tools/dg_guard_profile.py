"""Read-only: guard katana extent per 5 cm x-bin (y range, z range) over Katana_GuardHold f0-30 and the arm extent, for path design.
  blender -b ... work/Dagger_Throw_try.blend --python dg_guard_profile.py -- OUT.json"""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from dg_common import set_right, fset

out = sys.argv[sys.argv.index("--") + 1:][0]
scn = bpy.context.scene
K = bpy.data.objects["Katana_Cyber_v01"]
res = {}
for an, frames in (("Katana_GuardHold", range(0, 31, 3)), ("Combo3_Attack3", [0])):
    set_right(an, fx=True)
    bins = {}
    for f in frames:
        fset(scn, f)
        dg = bpy.context.evaluated_depsgraph_get(); me = K.evaluated_get(dg).to_mesh()
        for v in me.vertices:
            p = K.matrix_world @ v.co
            b = round(p.x * 20) / 20
            e = bins.setdefault(b, [9, -9, 9, -9])
            e[0] = min(e[0], p.y); e[1] = max(e[1], p.y); e[2] = min(e[2], p.z); e[3] = max(e[3], p.z)
        K.evaluated_get(dg).to_mesh_clear()
    res[an] = {str(k): [round(x, 3) for x in v] for k, v in sorted(bins.items())}
    for k, v in sorted(bins.items()):
        print(an, "x=%+.2f y %.3f..%.3f z %.3f..%.3f" % (k, *v))
json.dump(res, open(out, "w"), indent=1)
