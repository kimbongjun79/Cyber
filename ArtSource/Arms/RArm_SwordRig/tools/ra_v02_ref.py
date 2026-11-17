"""Reference data from the approved v02 file for the grip-preservation check (read-only).

  blender -b --factory-startup --disable-autoexec <RHand_SwordGrips_v02.blend> --python tools/ra_v02_ref.py

Writes work/v02_hand_ref.npz: rest vertex positions (v02 rig space), Forearm_Stump.R weights, and for GRIP CLOSE
0 / 0.5 / 0.7 / 1 (SWORD POSE 0 and 1) the evaluated vertices and the katana matrix, both expressed in the posed
Hand.R bone space, plus hand-vs-katana triangle overlap counts and minimum distances.
"""
import bpy, os, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A

rig = bpy.data.objects['RHand_Rig']
mesh = bpy.data.objects['RHand_Mesh']
sword = bpy.data.objects['Katana_Cyber_v01']
vg = mesh.vertex_groups['Forearm_Stump.R'].index
rest = np.array([v.co[:] for v in mesh.data.vertices])
w_stump = np.array([next((g.weight for g in v.groups if g.group == vg), 0.0) for v in mesh.data.vertices])
out = dict(rest=rest, w_stump=w_stump)


def evaluated():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = mesh.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.array([v.co[:] for v in me.vertices])
    me.calc_loop_triangles()
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    ev.to_mesh_clear()
    M = np.array(mesh.matrix_world)
    return co @ M[:3, :3].T + M[:3, 3], tris


def sword_world():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = sword.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.array([v.co[:] for v in me.vertices])
    me.calc_loop_triangles()
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    ev.to_mesh_clear()
    M = np.array(sword.matrix_world)
    return co @ M[:3, :3].T + M[:3, 3], tris


for pose in (0.0, 1.0):
    for close in (0.0, 0.5, 0.7, 1.0):
        rig.constraints['GRIP CLOSE  0=open  1=sword grasp'].eval_time = close
        rig.constraints['SWORD POSE  0=normal  1=forward'].eval_time = pose
        bpy.context.view_layer.update()
        H = np.array(rig.matrix_world @ rig.pose.bones['Hand.R'].matrix)
        Hi = np.linalg.inv(H)
        co, tris = evaluated()
        sc, stris = sword_world()
        key = 'p%d_c%03d' % (pose, round(close * 100))
        out[key + '_hand'] = co @ Hi[:3, :3].T + Hi[:3, 3]
        out[key + '_sword'] = Hi @ np.array(sword.matrix_world)
        a = BVHTree.FromPolygons([Vector(c) for c in co], tris, all_triangles=True)
        b = BVHTree.FromPolygons([Vector(c) for c in sc], stris, all_triangles=True)
        d = min(b.find_nearest(Vector(p))[3] for p in co)
        out[key + '_overlap_min'] = np.array([len(a.overlap(b)), d])
        print(key, 'hand-katana triangle overlaps', len(a.overlap(b)), 'min hand vertex -> katana %.3f mm' % (d * 1000))
os.makedirs(A.WORK, exist_ok=True)
np.savez(os.path.join(A.WORK, 'v02_hand_ref.npz'), **out)
print('wrote', os.path.join(A.WORK, 'v02_hand_ref.npz'))
