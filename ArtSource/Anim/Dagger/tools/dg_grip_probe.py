"""Read-only: katana grip geometry in the Katana_Socket.R frame at Combo3_Attack3 f0 (sword grasp).
Contact zone = katana vertices within 4 mm of the right hand / finger meshes.  Reports: katana local axes in socket space, contact centroid,
handle cross-section at the contact centroid, finger closure.
  blender -b --factory-startup --disable-autoexec work/LArm_v08b_mirror.blend --python dg_grip_probe.py -- OUT.json"""
import sys, json
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

out = sys.argv[sys.argv.index("--") + 1:][0]
scn = bpy.context.scene
R = bpy.data.objects["RArm_Rig"]; K = bpy.data.objects["Katana_Cyber_v01"]
a = bpy.data.actions["Combo3_Attack3"]; R.animation_data.action = a; R.animation_data.action_slot = a.slots[0]
scn.frame_set(0)
dg = bpy.context.evaluated_depsgraph_get()
Sock = R.matrix_world @ R.pose.bones["Katana_Socket.R"].matrix
hand_pts = []
for nm in ("CA8_Fingers", "CA8_Hand"):
    o = bpy.data.objects[nm]; me = o.evaluated_get(dg).to_mesh()
    hand_pts += [o.matrix_world @ v.co for v in me.vertices]; o.evaluated_get(dg).to_mesh_clear()
kd = KDTree(len(hand_pts))
for i, p in enumerate(hand_pts):
    kd.insert(p, i)
kd.balance()
kme = K.evaluated_get(dg).to_mesh(); KW = [K.matrix_world @ v.co for v in kme.vertices]; KL = [v.co.copy() for v in kme.vertices]; K.evaluated_get(dg).to_mesh_clear()
contact = [i for i, p in enumerate(KW) if kd.find(p)[2] < 0.004]
Si = Sock.inverted()
cw = sum((KW[i] for i in contact), Vector()) / max(1, len(contact))
P = np.array([list(p) for p in KL]); c = P.mean(0); w, V = np.linalg.eigh((P - c).T @ (P - c))
ax_local = V[:, 2]
# blade direction = from contact centroid towards the far end
cl = K.matrix_world.inverted() @ cw
t = (P - np.array(cl[:])) @ ax_local
if abs(t.max()) < abs(t.min()):
    ax_local = -ax_local
ax_w = (K.matrix_world.to_3x3() @ Vector(ax_local.tolist())).normalized()
# edge direction: katana local axis of the 2nd principal component (blade width)
edge_local = V[:, 1]; edge_w = (K.matrix_world.to_3x3() @ Vector(edge_local.tolist())).normalized()
# handle cross-section at the contact centroid (local frame of the katana)
tc = 0.0
sec = P[np.abs((P - np.array(cl[:])) @ ax_local) < 0.004]
u = np.cross(ax_local, edge_local)
R_ = {"contact_vertex_count": len(contact), "contact_centroid_world": list(cw),
      "contact_centroid_socket": list(Si @ cw), "blade_dir_socket": list((Si.to_3x3() @ ax_w).normalized()),
      "edge_dir_socket": list((Si.to_3x3() @ edge_w).normalized()),
      "handle_section_mm": [float(np.ptp(sec @ edge_local) * 1000), float(np.ptp(sec @ u) * 1000)],
      "katana_matrix_world": [list(r) for r in K.matrix_world], "socket_world": [list(r) for r in Sock],
      "contact_extent_along_axis_mm": float(np.ptp([(KW[i] - cw).dot(ax_w) for i in contact]) * 1000) if contact else 0,
      "grip_close": R.constraints["GRIP CLOSE  0=open  1=sword grasp"].eval_time,
      "hand_head_socket": list(Si @ (R.matrix_world @ R.pose.bones["Hand.R"].head))}
json.dump(R_, open(out, "w"), indent=1)
print("GRIP", json.dumps(R_))
