"""Mirror diagnostics 2 (read-only): PRESET_Hand constraint states on both rigs, error with action constraints muted."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from dg_mirror import S4, lname

scn = bpy.context.scene
R = bpy.data.objects["RArm_Rig"]; L = bpy.data.objects["LArm_Rig"]
R.animation_data.action = None
NAMES = {b.name: lname(b.name) for b in R.data.bones}; NAMES["Katana_Socket.R"] = "Dagger_Socket.L"


def err(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(3) for j in range(4))


scn.frame_set(0)
for bn in ("PRESET_Hand.R", "IK_Hand.R", "PRESET_ElbowPole.R", "Index_1_MCP.R"):
    pr, pl = R.pose.bones[bn], L.pose.bones[NAMES[bn]]
    print(bn, "err", round(err(pl.matrix, S4 @ pr.matrix @ S4), 4))
    for cr, cl in zip(pr.constraints, pl.constraints):
        print("   ", cr.name, "| R inf %.3f et %.3f act %s slot %s | L inf %.3f et %.3f act %s slot %s" % (
            cr.influence, getattr(cr, "eval_time", -1), getattr(cr, "action", None) and cr.action.name, getattr(cr, "action_slot", None) and cr.action_slot.identifier,
            cl.influence, getattr(cl, "eval_time", -1), getattr(cl, "action", None) and cl.action.name, getattr(cl, "action_slot", None) and cl.action_slot.identifier))
a = bpy.data.actions["RA_Preset_SwordPose"]; b = bpy.data.actions["LA_RA_Preset_SwordPose"]
for x, y in ((a, b),):
    for cbx, cby in zip([cb for ly in x.layers for st in ly.strips for cb in st.channelbags], [cb for ly in y.layers for st in ly.strips for cb in st.channelbags]):
        for fx, fy in zip(cbx.fcurves, cby.fcurves):
            print(fx.data_path, fx.array_index, [round(k.co[1], 4) for k in fx.keyframe_points][:3], "|", fy.data_path, fy.array_index, [round(k.co[1], 4) for k in fy.keyframe_points][:3])
print("slots", [s.identifier for s in b.slots], [s.identifier for s in a.slots])
for mute in (True,):
    for o in (R, L):
        for pb in o.pose.bones:
            for c in pb.constraints:
                if c.type == "ACTION":
                    c.mute = mute
    scn.frame_set(1); scn.frame_set(0)
    worst = max((err(L.pose.bones[NAMES[b.name]].matrix, S4 @ R.pose.bones[b.name].matrix @ S4), b.name) for b in R.data.bones)
    print("ALL ACTION CONSTRAINTS MUTED worst", worst)
