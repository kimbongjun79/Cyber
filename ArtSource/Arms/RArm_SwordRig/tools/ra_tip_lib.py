"""Measurement helpers for the normal-preset sword-tip adjustment (RArm_SwordRig_v02), Blender 5.2 bpy.

Same definitions as tools/ra_verify.py (wrist swing-twist angles, swivel, collisions); kept in a module because
ra_verify.py runs its whole v01 verification on import and writes the v01 evidence files.
The sword tip is the katana vertex with the largest local Z (the kissaki point), not the point on the handle axis.
Screen positions are fractions of the rendered frame of CAM_FP_Fixed_VFOV60: x 0 = left edge, 1 = right edge,
y 0 = top edge, 1 = bottom edge (image convention), taken from bpy_extras world_to_camera_view of the saved camera.
"""
import bpy, os, sys, math, hashlib
import numpy as np
from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A

V01_BLEND = os.path.join(A.ROOT, 'RArm_SwordRig_v01.blend')
V02_BLEND = os.path.join(A.ROOT, 'RArm_SwordRig_v02.blend')
EVID = os.path.join(A.EVID, 'v02_tip')
# files that must stay byte-identical (approved sources + the approved v01 arm rig)
READ_ONLY = A.PROTECTED + [V01_BLEND]
# (GRIP CLOSE, SWORD POSE, SWING CHECK, FWD SWITCH)
PRESETS = {'normal': (1.0, 0.0, 0.0, 0.0), 'forward': (1.0, 1.0, 0.0, 0.0), 'forward_exact': (1.0, 1.0, 0.0, 1.0),
           'ready': (1.0, 0.0, 0.5, 0.0), 'finish': (1.0, 0.0, 1.0, 0.0)}

scn = bpy.context.scene
rig = bpy.data.objects[A.RIG]
ob = bpy.data.objects[A.MESH]
sword = bpy.data.objects[A.SWORD]
cam = bpy.data.objects[A.CAM_FP]
pb = rig.pose.bones
SW_LOCAL = np.array([v.co[:] for v in sword.data.vertices])
sword.data.calc_loop_triangles()
SW_TRIS = [tuple(t.vertices) for t in sword.data.loop_triangles]
TIP_LOCAL = Vector(max(sword.data.vertices, key=lambda v: v.co.z).co)
# tsuba (guard): the katana is thin across local X except at the guard disc; its centre on the handle axis
_ax = np.abs(SW_LOCAL[:, 0])
GUARD_LOCAL = Vector((0.0, 0.0, float(np.median(SW_LOCAL[_ax > 0.9 * _ax.max(), 2]))))
N_V = len(ob.data.vertices)
HAND_V = np.arange(N_V) < ob['ra_hand_verts']
_vg = {g.index: g.name for g in ob.vertex_groups}
# hand vertices that carry no wrist-twist / forearm weight (rigid to Hand.R and the finger bones)
HAND_RIGID = np.array([i < ob['ra_hand_verts'] and not any(_vg[g.group] in (A.TW_WRIST, A.TW_MID, A.FORE, A.UPPER) and g.weight > 1e-6
                                                           for g in v.groups) for i, v in enumerate(ob.data.vertices)])


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def update():
    bpy.context.view_layer.update()


def dials(close=1.0, pose=0.0, check=0.0, variant=0.0):
    rig.constraints[A.DIAL_CLOSE].eval_time = close
    rig.constraints[A.DIAL_POSE].eval_time = pose
    rig.constraints[A.DIAL_CHECK].eval_time = check
    rig.constraints[A.DIAL_VARIANT].eval_time = variant
    update()


def reset_controls():
    for b in (A.IK_HAND, A.IK_POLE):
        pb[b].location = (0, 0, 0)
        pb[b].rotation_quaternion = (1, 0, 0, 0)
    update()


def screen(P):
    """world point -> (x, y) fractions of the FP frame (y from the top), depth along the view axis (m)."""
    v = world_to_camera_view(scn, cam, Vector(P))
    return v.x, 1.0 - v.y, v.z


def camera_facts():
    d = cam.data
    return dict(name=cam.name, matrix_world=[list(r) for r in cam.matrix_world], type=d.type, lens=d.lens, sensor_fit=d.sensor_fit,
                sensor_width=d.sensor_width, sensor_height=d.sensor_height, vfov_deg=math.degrees(d.angle_y),
                hfov_deg=math.degrees(d.angle_x), shift=(d.shift_x, d.shift_y), clip=(d.clip_start, d.clip_end),
                resolution=(scn.render.resolution_x, scn.render.resolution_y), pixel_aspect=(scn.render.pixel_aspect_x, scn.render.pixel_aspect_y),
                scene_camera=scn.camera.name)


def mesh_eval():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.array([v.co[:] for v in me.vertices])
    me.calc_loop_triangles()
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    ev.to_mesh_clear()
    M = np.array(ob.matrix_world)
    return co @ M[:3, :3].T + M[:3, 3], tris


def sword_eval():
    M = np.array(sword.matrix_world)
    return SW_LOCAL @ M[:3, :3].T + M[:3, 3]


def _bvh(co, tris):
    return BVHTree.FromPolygons([Vector(c) for c in co], tris, all_triangles=True)


def collisions():
    co, tris = mesh_eval()
    sc = sword_eval()
    arm_mask = ~HAND_V
    hand_t = [t for t in tris if all(HAND_V[i] for i in t)]
    arm_t = [t for t in tris if not any(HAND_V[i] for i in t)]
    arm_any = [t for t in tris if any(arm_mask[i] for i in t)]
    tm, ts = _bvh(co, tris), _bvh(sc, SW_TRIS)
    return dict(self_all=sum(1 for i, j in tm.overlap(tm) if i < j and not (set(tris[i]) & set(tris[j]))),
                arm_vs_hand=len(_bvh(co, arm_t).overlap(_bvh(co, hand_t))),
                mesh_vs_sword=len(tm.overlap(ts)),
                arm_vs_sword=len(_bvh(co, arm_any).overlap(ts)),
                min_arm_to_sword_mm=min(ts.find_nearest(Vector(p))[3] for p in co[arm_mask]) * 1000,
                min_hand_to_sword_mm=min(ts.find_nearest(Vector(p))[3] for p in co[HAND_V]) * 1000)


def wrist_local(bone='Hand.R'):
    rest_rel = rig.data.bones[A.FORE].matrix_local.inverted() @ rig.data.bones['Hand.R'].matrix_local
    return (rest_rel.inverted() @ pb[A.FORE].matrix.inverted() @ pb[bone].matrix).to_3x3()


def st_angles(M):
    """(forearm twist, flexion X, deviation Z, swing) degrees: the rig's swing-twist split (ra_lib)."""
    q = M.to_quaternion()
    if q.w < 0:
        q.negate()
    tw = 2 * math.atan2(q.y, q.w)
    S = Matrix.Rotation(-tw, 3, 'Y') @ M
    e = S.to_euler(A.EULER)
    return math.degrees(tw), math.degrees(e.x), math.degrees(e.z), math.degrees(S.to_quaternion().angle)


def elbow_flex():
    u = (pb[A.UPPER].tail - pb[A.UPPER].head).normalized()
    f = (pb[A.FORE].tail - pb[A.FORE].head).normalized()
    return math.degrees(u.angle(f))


def swivel():
    S, E, W = Vector(pb[A.UPPER].head), Vector(pb[A.FORE].head), Vector(pb[A.FORE].tail)
    a = (W - S).normalized()
    d0 = (Vector((0, 0, -1)) - a * (-a.z)).normalized()
    l0 = d0.cross(a)
    if l0.x < 0:
        l0 = -l0
    r = E - S - a * (E - S).dot(a)
    return math.degrees(math.atan2(r.dot(l0), r.dot(d0)))


def ang(qa, qb):
    d = math.degrees(Quaternion(qa).rotation_difference(Quaternion(qb)).angle)
    return min(d, 360 - d)


def state(with_mesh=False):
    """everything measured in the current evaluated state (rig object sits at the world origin, identity)."""
    update()
    W, T = Vector(pb['Hand.R'].head), Vector(pb[A.IK_HAND].head)
    Mh, Ms = (rig.matrix_world @ pb['Hand.R'].matrix), sword.matrix_world
    tw, fx, dv, _ = st_angles(wrist_local())
    tip, guard = Ms @ TIP_LOCAL, Ms @ GUARD_LOCAL
    blade = (Ms.to_3x3() @ Vector((0, 0, 1))).normalized()
    s = dict(wrist=list(W), elbow=list(pb[A.FORE].head), shoulder=list(pb[A.UPPER].head), tip=list(tip), guard=list(guard),
             pole=list(pb[A.IK_POLE].head), target_q=list((rig.matrix_world @ pb[A.IK_HAND].matrix).to_quaternion()),
             hand_q=list(Mh.to_quaternion()), sword_q=list(Ms.to_quaternion()), sword_loc=list(Ms.translation),
             sword_in_hand=[list(r) for r in (Mh.inverted() @ Ms)],
             ik_gap_mm=(W - T).length * 1000, turn_gap_deg=ang(Mh.to_quaternion(), (rig.matrix_world @ pb[A.IK_HAND].matrix).to_quaternion()),
             readout_gap_mm=rig[A.READ_GAP], readout_turn_deg=rig[A.READ_TURN],
             elbow_flex=elbow_flex(), swivel=swivel(), twist=tw, flex=fx, dev=dv,
             upper_len=(pb[A.UPPER].tail - pb[A.UPPER].head).length, fore_len=(pb[A.FORE].tail - pb[A.FORE].head).length,
             blade=list(blade), blade_vs_cam_fwd_deg=math.degrees(blade.angle(Vector((0, 1, 0)))),
             edge=list((Ms.to_3x3() @ Vector((0, -1, 0))).normalized()),
             tip_screen=screen(tip), guard_screen=screen(guard), wrist_screen=screen(W), elbow_screen=screen(pb[A.FORE].head),
             reach=(W - Vector(pb[A.UPPER].head)).length)
    if with_mesh:
        co, _ = mesh_eval()
        s['mesh'] = co
        s['hand_centroid'] = list(co[HAND_RIGID].mean(axis=0))
        s['hand_centroid_screen'] = screen(co[HAND_RIGID].mean(axis=0))
    return s


def limits_ok(s, margin=0.0):
    """wrist / elbow inside the rig limits (ra_lib) with `margin` degrees to spare."""
    return (A.LIM_TWIST[0] + margin <= s['twist'] <= A.LIM_TWIST[1] - margin and A.LIM_FLEX[0] + margin <= s['flex'] <= A.LIM_FLEX[1] - margin
            and A.LIM_DEV[0] + margin <= s['dev'] <= A.LIM_DEV[1] - margin and A.LIM_ELBOW[0] + margin <= s['elbow_flex'] <= A.LIM_ELBOW[1] - margin)


def screen_px(points):
    """Nx3 world -> Nx2 pixels of the 1920x1080 FP frame."""
    return np.array([[x * 1920, y * 1080] for x, y, _ in (screen(p) for p in points)])
