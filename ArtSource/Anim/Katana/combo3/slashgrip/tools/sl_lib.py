"""Slash-grip helpers (Blender 5.2 bpy + numpy).  Builds on the v02 key-pose helpers (tools/c3v2_lib.py, c3_lib.py and the rig tools
ra_lib / ra_tip_lib), which are only imported, never modified.  Nothing in this module saves a .blend.

Axes.  Hand.R: +X thumb (radial) side, +Y fingers, +Z palm side.  Katana: +Z pommel -> tip (handle axis), -Y cutting edge, +Y spine,
X = thickness (flat normal).  In the approved grip katana +X is the palm normal.

Grip parameters g = dict(tilt, roll, pitch, slide, sx, sy, sz) describe where the katana sits in the hand RELATIVE TO THE APPROVED GRIP:
    katana in Hand.R space  =  Translation(sx, sy, sz) @ SIH @ Tp @ Rx(tilt) @ Ry(pitch) @ Rz(roll) @ Tp^-1 @ Translation(0, 0, slide)
    Tp     translation to the grip centre on the handle axis (PIVOT, the point of the handle under the middle of the hand)
    tilt   rotation about the palm normal; + = the blade leans from the thumb side towards the finger axis (towards the forearm line)
    pitch  rotation about the edge-spine axis (guard end lifts off / sinks towards the palm)
    roll   rotation about the handle axis
    slide  katana moved along its own axis towards the tip (+ = the hand sits further from the guard), metres
    sx, sy, sz   translation of the katana in the hand: towards the thumb side / the finger tips / off the palm, metres
All zero = the approved grip exactly (socket bone at rest).
"""
import sys
sys.dont_write_bytecode = True
import bpy, os, math, json
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
SG = os.path.normpath(os.path.join(HERE, '..'))                 # combo3/slashgrip
C3 = os.path.normpath(os.path.join(SG, '..'))                   # combo3
sys.path.insert(0, os.path.join(C3, 'tools'))
import c3v2_lib as V
L, A, T = V.L, V.A, V.T
rig, pb, sword, ob = L.rig, L.pb, L.sword, T.ob
EYE = L.EYE
OUT_BLEND = os.path.join(C3, 'Combo3_keyposes_v03_slashgrip.blend')
V02_BLEND = os.path.join(C3, 'Combo3_keyposes_v02.blend')
REF3 = os.path.join(SG, 'ref_readings_v03.json')
WORK, EVID = os.path.join(SG, 'work'), os.path.join(SG, 'evidence')
DIAL_SLASH = 'SLASH GRIP 0=approved 1=slash'
BONE_CON_SLASH = 'SL slash (driven by SLASH GRIP)'
ACT_SLASH = 'SL_SlashGrip'
SHAPE_OLD = 'FG_GripConform'
SOCK = A.SOCKET
FINGERS = {
    'Index': ('Index_1_MCP.R', 'Index_2_PIP.R', 'Index_3_DIP.R'),
    'Middle': ('Middle_1_MCP.R', 'Middle_2_PIP.R', 'Middle_3_DIP.R'),
    'Ring': ('Ring_1_MCP.R', 'Ring_2_PIP.R', 'Ring_3_DIP.R'),
    'Pinky': ('Pinky_1_MCP.R', 'Pinky_2_PIP.R', 'Pinky_3_DIP.R'),
    'Thumb': ('Thumb_1_CMC.R', 'Thumb_2_MCP.R', 'Thumb_3_IP.R'),
}
FINGER_BONES = [b for f in FINGERS.values() for b in f]
WRAP_Z = (-0.1563, 0.0453)         # handle wrap span in katana space (docs/Katana_Cyber_v01.md via sg_lib)
GUARD_Z = (0.0555, 0.0645)

# ---------------------------------------------------------------- katana: signed distance field in katana space
SW = T.SW_LOCAL
SW_TRIS = T.SW_TRIS
_SBVH = BVHTree.FromPolygons([Vector(c) for c in SW], SW_TRIS, all_triangles=True, epsilon=0.0)
GUARD_BVH = BVHTree.FromPolygons([Vector(c) for c in SW], [t for t in SW_TRIS if all(GUARD_Z[0] <= SW[i][2] <= GUARD_Z[1] for i in t)], all_triangles=True)
ELL_A, ELL_B = 0.01125, 0.0145     # wrap ellipse half axes (X = thickness, Y = edge-spine)


def sd_katana(p, limit=0.05):
    """signed distance (m) of a katana-space point to the katana surface (nearest face, sign from its normal)."""
    hit = _SBVH.find_nearest(Vector(p), limit)
    if hit[0] is None:
        return limit
    return hit[3] if (Vector(p) - hit[0]).dot(hit[1]) >= 0 else -hit[3]


def sd_many(P, limit=0.05):
    return np.array([sd_katana(p, limit) for p in P])


def guard_dist(P):
    out = []
    for p in P:
        hit = GUARD_BVH.find_nearest(Vector(p), 0.03)
        out.append(0.03 if hit[0] is None else hit[3])
    return np.array(out)


# ---------------------------------------------------------------- hand mesh: groups, triangles
_names = {g.index: g.name for g in ob.vertex_groups}
GROUP = []
for _v in ob.data.vertices:
    GROUP.append(_names[max(_v.groups, key=lambda e: e.weight).group] if _v.groups else None)
IDX = {}
for _i, _g in enumerate(GROUP):
    IDX.setdefault(_g, []).append(_i)
IDX = {k: np.array(v) for k, v in IDX.items()}
N_V = len(ob.data.vertices)
HAND_V = T.HAND_V
ob.data.calc_loop_triangles()
TRIS = [tuple(t.vertices) for t in ob.data.loop_triangles]
TRI_GROUP = [max(set(GROUP[i] for i in t), key=[GROUP[i] for i in t].count) for t in TRIS]
HAND_TRIS = [t for t in TRIS if all(HAND_V[i] for i in t)]
PALMISH = ('Hand.R',)


def pure(bone, w=0.9):
    vg = ob.vertex_groups[bone].index
    return np.array([i for i in IDX.get(bone, []) if next((e.weight for e in ob.data.vertices[i].groups if e.group == vg), 0.0) >= w], dtype=int)


def region_of(g):
    if g is None:
        return 'none'
    if g == 'Hand.R':
        return 'palm'
    if g.split('_')[0] in FINGERS:
        return g.split('_')[0].lower()
    return 'arm'


def eval_world():
    """evaluated mesh vertices (N,3) in world space (the rig object sits at the world origin)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(N_V * 3, dtype=np.float64)
    me.vertices.foreach_get('co', co)
    ev.to_mesh_clear()
    co = co.reshape(N_V, 3)
    M = np.array(ob.matrix_world)
    return co @ M[:3, :3].T + M[:3, 3]


def to_katana(co):
    Mi = np.array(sword.matrix_world.inverted())
    return co @ Mi[:3, :3].T + Mi[:3, 3]


def self_overlaps(co, tris=None):
    tris = TRIS if tris is None else tris
    t = BVHTree.FromPolygons([Vector(c) for c in co], tris, all_triangles=True)
    return [(i, j) for i, j in t.overlap(t) if i < j and not (set(tris[i]) & set(tris[j]))]


def hand_sword_overlaps(ck):
    """triangle pairs (mesh tri, katana tri) that intersect; ck = mesh vertices in katana space."""
    return BVHTree.FromPolygons([Vector(c) for c in ck], TRIS, all_triangles=True).overlap(_SBVH)


# ---------------------------------------------------------------- the grip transform
PIVOT = V.PIVOT.copy()
SIH0 = L.SIH.copy()
R0 = V._R0.copy()                  # socket rest in Hand.R space
CK = V._C.copy()                   # katana in socket space (constant)
G0 = dict(tilt=0.0, roll=0.0, pitch=0.0, slide=0.0, sx=0.0, sy=0.0, sz=0.0)


def grip_local(g):
    return (Matrix.Translation(PIVOT) @ Matrix.Rotation(g.get('tilt', 0.0), 4, 'X') @ Matrix.Rotation(g.get('pitch', 0.0), 4, 'Y')
            @ Matrix.Rotation(g.get('roll', 0.0), 4, 'Z') @ Matrix.Translation(-PIVOT) @ Matrix.Translation((0.0, 0.0, g.get('slide', 0.0))))


def sih(g):
    """katana in Hand.R space for grip parameters g."""
    return Matrix.Translation((g.get('sx', 0.0), g.get('sy', 0.0), g.get('sz', 0.0))) @ SIH0 @ grip_local(g)


def socket_basis(g):
    """pose-channel matrix of Katana_Socket.R that realises sih(g)."""
    return R0.inverted() @ sih(g) @ CK.inverted()


def set_socket(g):
    B = socket_basis(g)
    q = B.to_quaternion()
    if q.w < 0:
        q.negate()
    pb[SOCK].location, pb[SOCK].rotation_quaternion, pb[SOCK].scale = B.to_translation(), q, (1, 1, 1)


def set_fingers(fg):
    """fg = {bone: (x, y, z) radians}: pose offsets on top of GRIP CLOSE (missing bones = 0)."""
    for b in FINGER_BONES:
        pb[b].rotation_euler = fg.get(b, (0.0, 0.0, 0.0))


def grip_interp(a, b, t):
    return {k: a.get(k, 0.0) * (1 - t) + b.get(k, 0.0) * t for k in set(a) | set(b)}


def update():
    bpy.context.view_layer.update()


def vec(v):
    return [float(x) for x in v]


# ---------------------------------------------------------------- shape key that releases the approved palm wrap
SHAPE_RELEASE = 'SL_ReleasePalmWrap'
PAD_BONES = set(FINGER_BONES) - {'Thumb_1_CMC.R'}       # finger / thumb phalanges: their FG_GripConform pad flattening stays


def ensure_release_key():
    """SL_ReleasePalmWrap = Basis - (FG_GripConform - Basis) on the palm-class vertices (everything but the finger / thumb phalanges).
    At value 1 it cancels the part of FG_GripConform that wraps the palm round the APPROVED handle position, so the palm is the plain
    base mesh again (with its baked seat trough) and the handle can turn across it.  Finger-pad flattening of FG_GripConform is kept."""
    keys = ob.data.shape_keys.key_blocks
    kb = keys.get(SHAPE_RELEASE)
    if kb is None:
        kb = ob.shape_key_add(name=SHAPE_RELEASE, from_mix=False)
        n = len(ob.data.vertices)
        basis = np.empty(n * 3)
        keys[0].data.foreach_get('co', basis)
        fg = np.empty(n * 3)
        keys[SHAPE_OLD].data.foreach_get('co', fg)
        basis, fg = basis.reshape(n, 3), fg.reshape(n, 3)
        rel = basis.copy()
        palm = np.array([g not in PAD_BONES for g in GROUP])
        rel[palm] = basis[palm] - (fg[palm] - basis[palm])
        kb.data.foreach_set('co', rel.ravel())
        kb.slider_min, kb.slider_max = 0.0, 1.0
        kb.value = 0.0
        ob.data.update()
    return kb


def fcurves_of(act):
    return [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]
