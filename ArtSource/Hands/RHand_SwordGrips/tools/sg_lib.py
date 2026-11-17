"""Shared names, paths and geometry helpers for the RHand_SwordGrips scripts (Blender 5.2, bpy + numpy)."""
import os
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))                       # ArtSource/Hands/RHand_SwordGrips
ART = os.path.normpath(os.path.join(ROOT, '..', '..'))                  # ArtSource
HAND_SRC = os.path.join(ART, 'Hands', 'RHand_FistRig', 'RHand_FistRig_v01.blend')
KATANA_GLB = os.path.join(ART, 'Weapons', 'Katana', 'Export', 'Katana_Cyber_v01_post_4K.glb')
OUT_BLEND = os.path.join(ROOT, 'RHand_SwordGrips_v01.blend')
WORK = os.path.join(ROOT, 'work')
EVID = os.path.join(ROOT, 'evidence')
SOLUTION = os.path.join(ROOT, 'tools', 'grip_solution.json')

SCENE = 'RHand_SwordGrips'
RIG = 'RHand_Rig'
MESH = 'RHand_Mesh'
SWORD = 'Katana_Cyber_v01'
SOCKET = 'Katana_Socket.R'
STUMP = 'Forearm_Stump.R'
CAM_FP = 'CAM_FP_Fixed_VFOV60'

# the two user dials: Action constraints on the RHand_Rig object itself (Object Constraint Properties tab).
# Their only job is to hold the 0..1 "Evaluation Time" value; every hand bone reads it through a driver.
DIAL_CLOSE = 'GRIP CLOSE  0=open  1=sword grasp'
DIAL_POSE = 'SWORD POSE  0=normal  1=forward'
BONE_CON_CLOSE = 'SG close (driven by GRIP CLOSE)'
BONE_CON_POSE = 'SG pose (driven by SWORD POSE)'
ACT_CLOSE = 'SG_GripClose'
ACT_POSE = 'SG_PoseForward'
ACT_DIAL = 'SG_Dial_NoMotion'
FINGERS = {
    'Index': ('Index_1_MCP.R', 'Index_2_PIP.R', 'Index_3_DIP.R'),
    'Middle': ('Middle_1_MCP.R', 'Middle_2_PIP.R', 'Middle_3_DIP.R'),
    'Ring': ('Ring_1_MCP.R', 'Ring_2_PIP.R', 'Ring_3_DIP.R'),
    'Pinky': ('Pinky_1_MCP.R', 'Pinky_2_PIP.R', 'Pinky_3_DIP.R'),
    'Thumb': ('Thumb_1_CMC.R', 'Thumb_2_MCP.R', 'Thumb_3_IP.R'),
}
FINGER_BONES = [b for f in FINGERS.values() for b in f]

# Katana_Cyber_v01 (docs/Katana_Cyber_v01.md): tip +Z, spine +Y, edge -Y, thickness X, origin = right-hand point,
# wrap z -156.3 .. 45.3 mm (ellipse 29 (Y) x 22.5 (X) mm), fuchi 45.3 .. 56, guard back face z 56, guard front z 64.
WRAP_Z = (-0.1563, 0.0453)
GUARD_BACK_Z = 0.056


def scene():
    return bpy.data.scenes[SCENE]


def depsgraph():
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    return dg


def eval_coords(obj, space='WORLD'):
    """Evaluated vertex positions (N,3) of obj; WORLD or LOCAL."""
    dg = depsgraph()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    me.vertices.foreach_get('co', co)
    tris = [tuple(t.vertices) for t in me.loop_triangles] if me.loop_triangles else None
    if tris is None:
        me.calc_loop_triangles()
        tris = [tuple(t.vertices) for t in me.loop_triangles]
    ev.to_mesh_clear()
    co = co.reshape(n, 3)
    if space == 'WORLD':
        M = np.array(obj.matrix_world)
        co = co @ M[:3, :3].T + M[:3, 3]
    return co, tris


def dominant_groups(obj):
    """vertex index -> name of the vertex group with the largest weight."""
    names = {g.index: g.name for g in obj.vertex_groups}
    out = []
    for v in obj.data.vertices:
        if v.groups:
            g = max(v.groups, key=lambda e: e.weight)
            out.append(names[g.group])
        else:
            out.append(None)
    return out


class SignedField:
    """Signed distance to a closed mesh via nearest face (sign from face normal). Coordinates in the space given."""

    def __init__(self, coords, tris):
        self.bvh = BVHTree.FromPolygons([Vector(c) for c in coords], tris, all_triangles=True, epsilon=0.0)

    def sd(self, p, limit=0.05):
        hit = self.bvh.find_nearest(Vector(p), limit)
        if hit[0] is None:
            return limit
        loc, nor, _, dist = hit
        return dist if (Vector(p) - loc).dot(nor) >= 0 else -dist

    def sd_many(self, pts, limit=0.05):
        return np.array([self.sd(p, limit) for p in pts])


def tri_overlaps(co_a, tris_a, co_b, tris_b):
    a = BVHTree.FromPolygons([Vector(c) for c in co_a], tris_a, all_triangles=True)
    b = BVHTree.FromPolygons([Vector(c) for c in co_b], tris_b, all_triangles=True)
    return a.overlap(b)


def self_overlaps(co, tris):
    """Intersecting triangle pairs of one mesh, excluding pairs that share a vertex."""
    t = BVHTree.FromPolygons([Vector(c) for c in co], tris, all_triangles=True)
    out = []
    for i, j in t.overlap(t):
        if i < j and not (set(tris[i]) & set(tris[j])):
            out.append((i, j))
    return out


def set_dials(close=None, pose=None):
    rig = bpy.data.objects[RIG]
    if close is not None:
        rig.constraints[DIAL_CLOSE].eval_time = close
    if pose is not None:
        rig.constraints[DIAL_POSE].eval_time = pose
    bpy.context.view_layer.update()
