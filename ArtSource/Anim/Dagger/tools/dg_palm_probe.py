"""Read-only: at a frame, direction from the dagger grip point to the palm centre (mean of Hand.L head and the four MCP heads), world.
  blender -b ... FILE.blend --python dg_palm_probe.py -- FRAME"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from dg_common import fset, pin_right

f = float(sys.argv[sys.argv.index("--") + 1])
scn = bpy.context.scene; L = bpy.data.objects["LArm_Rig"]; D = bpy.data.objects["Dagger_v01"]
pin_right(scn, "Combo3_Attack3", 0.0); fset(scn, f)
W = L.matrix_world
pc = sum((W @ L.pose.bones[n].head for n in ("Hand.L", "Index_1_MCP.L", "Middle_1_MCP.L", "Ring_1_MCP.L", "Pinky_1_MCP.L")), Vector()) / 5
g = D.matrix_world.translation
v = pc - g; ax = D.matrix_world.to_3x3().col[1].normalized(); vp = v - ax * v.dot(ax)
print("PALM grip", [round(x, 4) for x in g], "palm", [round(x, 4) for x in pc], "dir_perp", [round(x, 3) for x in vp.normalized()], "dist_mm", round(vp.length * 1000, 1),
      "wrist", [round(x, 4) for x in W @ L.pose.bones["Hand.L"].head])
