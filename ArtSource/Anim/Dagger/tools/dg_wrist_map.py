"""Read-only design map: for a wrist position + elbow pole, the dagger direction / hand frame produced by forearm twist, wrist flex, deviation
(MCH_WristAim.L local = Ry(twist) Rx(flex) Rz(dev) on the forearm).  blender -b ... work/Dagger_Throw_try.blend --python dg_wrist_map.py -- WX WY WZ PX PY PZ"""
import sys, math
import bpy
from mathutils import Vector, Matrix, Euler

a = [float(x) for x in sys.argv[sys.argv.index("--") + 1:]]
W, P = Vector(a[0:3]), Vector(a[3:6])
L = bpy.data.objects["LArm_Rig"]; L.animation_data.action = None
for pb in L.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
for o in ("FX_CamShake", "FX_Body"):
    ob = bpy.data.objects[o]
    if ob.animation_data:
        ob.animation_data.action = None
    ob.matrix_basis = Matrix.Identity(4)
L.constraints["GRIP CLOSE  0=open  1=sword grasp"].eval_time = 1.0
IK = L.pose.bones["IK_Hand.L"]; POLE = L.pose.bones["IK_ElbowPole.L"]; FA = L.pose.bones["Forearm.L"]
Mw = L.matrix_world.inverted()
POLE.matrix = Mw @ Matrix.Translation(P); IK.matrix = Mw @ Matrix.Translation(W); bpy.context.view_layer.update()
rest_rel = (L.data.bones["Forearm.L"].matrix_local.inverted() @ L.data.bones["MCH_WristAim.L"].matrix_local).to_3x3()
FW = (L.matrix_world @ FA.matrix).to_3x3().normalized()
print("forearm dir", [round(x, 2) for x in FW.col[1]], "elbow", [round(x, 3) for x in L.matrix_world @ FA.head])


def he():
    m = (L.pose.bones["ForearmTwist_Wrist.L"].matrix.inverted() @ L.pose.bones["Hand.L"].matrix).to_3x3()
    r = (L.data.bones["ForearmTwist_Wrist.L"].matrix_local.inverted() @ L.data.bones["Hand.L"].matrix_local).to_3x3()
    e = (r.inverted() @ m).to_euler("XYZ"); return [round(math.degrees(e.x)), round(math.degrees(e.z))]


for tw in (-80, -40, 0, 40, 80):
    for fx in (-60, 0, 60):
        for dv in (-35, 0, 20):
            q = FW @ rest_rel @ Euler((0, math.radians(tw), 0)).to_matrix() @ Euler((math.radians(fx), 0, 0)).to_matrix() @ Euler((0, 0, math.radians(dv))).to_matrix()
            IK.matrix = Mw @ (Matrix.Translation(W) @ q.to_4x4()); bpy.context.view_layer.update()
            g = (L.matrix_world @ L.pose.bones["Dagger_Grip.L"].matrix)
            hm = (L.matrix_world @ L.pose.bones["Hand.L"].matrix).to_3x3()
            print("tw %4d fx %4d dv %4d | dagger dir %s grooveZ %s | hand Y(fingers) %s | hand X %s | Hand xz %s turn %.1f" % (
                tw, fx, dv, [round(x, 2) for x in g.to_3x3().col[1]], [round(x, 2) for x in g.to_3x3().col[2]],
                [round(x, 2) for x in hm.col[1]], [round(x, 2) for x in hm.col[0]], he(), L["IK turn gap (deg)"]))
