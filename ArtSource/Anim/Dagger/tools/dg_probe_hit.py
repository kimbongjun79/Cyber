"""Read-only: at given frames, which left/right objects intersect, katana tip and right hand positions, IK quaternion.
  blender -b ... Dagger_Throw_v03.blend --python dg_probe_hit.py -- ACTION f,f,..."""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from dg_common import fset, set_right

a = sys.argv[sys.argv.index("--") + 1:]
scn = bpy.context.scene; O = bpy.data.objects
set_right(a[0], fx=True)
O["LArm_Rig"].animation_data.action = bpy.data.actions["Dagger_Throw_L"]
LM = [o for o in bpy.data.collections["LA_LeftArm"].objects if o.type == "MESH"] + [O["Dagger_v01"]]
RM = [o for o in bpy.data.collections["CA_CyberArm"].objects if o.type == "MESH"] + [O["Katana_Cyber_v01"]]


def bv(o):
    dg = bpy.context.evaluated_depsgraph_get(); oe = o.evaluated_get(dg); me = oe.to_mesh(); me.calc_loop_triangles()
    t = BVHTree.FromPolygons([tuple(o.matrix_world @ v.co) for v in me.vertices], [tuple(x.vertices) for x in me.loop_triangles], all_triangles=True)
    oe.to_mesh_clear(); return t


R = O["RArm_Rig"]
for f in [float(x) for x in a[1].split(",")]:
    fset(scn, f)
    hits = {(l.name, r.name): len(bv(l).overlap(bv(r))) for l in LM for r in RM}
    K = O["Katana_Cyber_v01"]; kz = [K.matrix_world @ v.co for v in K.data.vertices]
    print("HIT f%.2f" % f, {"%s|%s" % k: v for k, v in hits.items() if v}, "hand", [round(x, 3) for x in R.matrix_world @ R.pose.bones["Hand.R"].head],
          "katana_minx", round(min(p.x for p in kz), 3), "q", [round(x, 3) for x in R.pose.bones["IK_Hand.R"].rotation_quaternion],
          "Lhand", [round(x, 3) for x in O["LArm_Rig"].matrix_world @ O["LArm_Rig"].pose.bones["Hand.L"].head], flush=True)
