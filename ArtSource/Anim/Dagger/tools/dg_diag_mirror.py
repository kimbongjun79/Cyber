"""Diagnostics for the mirror (read-only): per-bone rest and pose error, in hierarchy order.
  blender -b --factory-startup --disable-autoexec work/LArm_v08b_mirror.blend --python dg_diag_mirror.py -- ACTION FRAME"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from dg_mirror import S4, lname, mirror_action

args = sys.argv[sys.argv.index("--") + 1:]
AN, FR = args[0], int(args[1])
scn = bpy.context.scene
R = bpy.data.objects["RArm_Rig"]; L = bpy.data.objects["LArm_Rig"]
NAMES = {b.name: lname(b.name) for b in R.data.bones}; NAMES["Katana_Socket.R"] = "Dagger_Socket.L"


def err(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(3) for j in range(4))


print("REST")
for b in R.data.bones:
    e = err(L.data.bones[NAMES[b.name]].matrix_local, S4 @ b.matrix_local @ S4)
    if e > 1e-4:
        print("  rest", b.name, round(e, 4))
print("R world", [list(r) for r in R.matrix_world]); print("L world", [list(r) for r in L.matrix_world])
for mode in ("none", AN):
    if mode == "none":
        R.animation_data.action = None; L.animation_data.action = None
    else:
        a = bpy.data.actions[AN]; R.animation_data.action = a; R.animation_data.action_slot = a.slots[0]
        al = mirror_action(a, NAMES, "TMPM"); L.animation_data.action = al; L.animation_data.action_slot = al.slots[0]
    scn.frame_set(FR)
    print("POSE", mode)
    for b in R.data.bones:
        pb = R.pose.bones[b.name]; ql = L.pose.bones[NAMES[b.name]]
        e = err(ql.matrix, S4 @ pb.matrix @ S4)
        if e > 1e-3:
            print("  ", b.name, "<", b.parent.name if b.parent else None, round(e, 4), "basisR", [round(x, 3) for x in pb.rotation_quaternion], [round(x, 3) for x in pb.location],
                  "basisL", [round(x, 3) for x in ql.rotation_quaternion], [round(x, 3) for x in ql.location])
for c in L.constraints:
    print("objcon", c.name, c.eval_time if hasattr(c, "eval_time") else None)
for c in R.constraints:
    print("objconR", c.name, c.eval_time if hasattr(c, "eval_time") else None)
print("drivers L", [(d.data_path, d.driver.variables[0].targets[0].id.name if d.driver.variables and d.driver.variables[0].targets[0].id else None) for d in L.animation_data.drivers][:60])
