"""Shared helpers for the combo3 key-pose work (Blender 5.2 bpy + numpy).  Read-only on the rig: nothing here saves a .blend.

Builds on the existing rig tools (ArtSource/Arms/RArm_SwordRig/tools: ra_lib, ra_tip_lib; imported, not modified).
Screen coordinates everywhere are PERCENT of the frame of CAM_FP_Fixed_VFOV60: x 0 = left .. 100 = right, y 0 = top .. 100 = bottom.
World axes: +X = the character's right, +Y = forward (camera view axis), +Z = up.  The rig object sits at the world origin.
"""
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix, Quaternion

sys.dont_write_bytecode = True                      # never write __pycache__ into the read-only rig tools folder
RA_TOOLS = r'C:/dev/Cyber/ArtSource/Arms/RArm_SwordRig/tools'
sys.path.insert(0, RA_TOOLS)
import ra_lib as A
import ra_tip_lib as T

HERE = os.path.dirname(os.path.abspath(__file__))
C3 = os.path.normpath(os.path.join(HERE, '..'))
V03 = os.path.join(A.ROOT, 'RArm_SwordRig_v03.blend')
OUT_BLEND = os.path.join(C3, 'Combo3_keyposes_v01.blend')
REF_JSON = os.path.join(C3, 'ref', 'ref_readings.json')
WORK = os.path.join(C3, 'work')
EVID = os.path.join(C3, 'evidence')

rig, pb, sword = T.rig, T.pb, T.sword
EYE = A.EYE.copy()
TV, TH = A.TAN_V, A.TAN_H
S = A.SHOULDER.copy()
update = T.update

# body proxies: same values as ra_design.py (head sphere, chest and neck capsules; the body itself is not modelled)
_E = np.array(EYE)
HEAD_C, HEAD_R = _E + np.array((0.0, -0.06, 0.0)), 0.125
TORSO_A, TORSO_B, TORSO_R = _E + np.array((0.0, -0.13, -0.27)), _E + np.array((0.0, -0.11, -0.80)), 0.165
NECK_A, NECK_B, NECK_R = _E + np.array((0.0, -0.09, -0.08)), _E + np.array((0.0, -0.11, -0.25)), 0.07


def _seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / (ab @ ab), 0.0, 1.0)
    return np.linalg.norm(P - (a + t[..., None] * ab), axis=-1)


def body_clear(P):
    """clearance (m) of points P (N,3) from the head / neck / chest proxies (negative = inside)."""
    P = np.asarray(P, dtype=float)
    return np.minimum(np.minimum(np.linalg.norm(P - HEAD_C, axis=-1) - HEAD_R, _seg_dist(P, TORSO_A, TORSO_B) - TORSO_R),
                      _seg_dist(P, NECK_A, NECK_B) - NECK_R)


# ---------------------------------------------------------------- constants measured once in the normal preset
T.dials(*T.PRESETS['normal'])
T.reset_controls()
HAND0 = (rig.matrix_world @ pb['Hand.R'].matrix).copy()
SIH = HAND0.inverted() @ sword.matrix_world          # katana in Hand.R space (the approved grip; must never change)
SIH_INV = SIH.inverted()
_co0, _ = T.mesh_eval()
HC_LOCAL = HAND0.inverted() @ Vector(_co0[T.HAND_RIGID].mean(axis=0))     # centroid of the rigid hand vertices, in Hand.R space
TIP_L, GUARD_L = T.TIP_LOCAL.copy(), T.GUARD_LOCAL.copy()
_sw = T.SW_LOCAL
_zmin = float(_sw[:, 2].min())
_low = _sw[_sw[:, 2] < _zmin + 0.004]
POMMEL_L = Vector((float(_low[:, 0].mean()), float(_low[:, 1].mean()), _zmin))
# centre line of the katana (pommel -> tip), in katana space; BLADE_L = the part from the guard to the tip
_zs = np.linspace(_zmin, float(TIP_L.z), 33)
SPINE_L = []
for _z in _zs:
    _m = _sw[np.abs(_sw[:, 2] - _z) < 0.02]
    SPINE_L.append((float(_m[:, 0].mean()), float((_m[:, 1].min() + _m[:, 1].max()) / 2), float(_z)) if len(_m) else (0.0, 0.0, float(_z)))
SPINE_L[-1] = tuple(TIP_L)
SPINE_L = np.array(SPINE_L)
BLADE_L = SPINE_L[SPINE_L[:, 2] >= GUARD_L.z - 1e-6]
CHORD_LEN = (TIP_L - GUARD_L).length


def scr(P):
    """world point -> (x %, y %, depth m) in the FP frame, or None when the point is not in front of the camera."""
    r = Vector(P) - EYE
    if r.y < 1e-4:
        return None
    return 50.0 * (r.x / (r.y * TH) + 1.0), 50.0 * (1.0 - r.z / (r.y * TV)), r.y


def ray(sx, sy):
    """screen percent -> world direction with unit depth (y = 1)."""
    return Vector(((sx / 50.0 - 1.0) * TH, 1.0, (1.0 - sy / 50.0) * TV))


def sword_matrix(p):
    """p = (guard x %, guard y %, guard depth m, heading rad, elevation rad, roll rad) -> katana world matrix.
    heading: handle axis (katana +Z, pommel -> blade) turned from +Y towards +X; elevation above the horizontal plane;
    roll: cutting edge (katana -Y) turned about the axis, 0 = edge up-most."""
    gx, gy, d, az, el, rho = p[:6]
    z = Vector((math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el)))
    r = z.cross(Vector((0, 0, 1)))
    if r.length < 1e-4:
        r = Vector((1, 0, 0))
    r.normalize()
    u = r.cross(z)
    e = u * math.cos(rho) + r * math.sin(rho)
    y = -e
    x = y.cross(z)
    R = Matrix((x, y, z)).transposed()
    G = EYE + ray(gx, gy) * d
    return Matrix.Translation(G - R @ GUARD_L) @ R.to_4x4()


def _swivel_frame(W):
    a = (W - S).normalized()
    d0 = Vector((0, 0, -1)) - a * (-a.z)
    if d0.length < 1e-5:
        d0 = Vector((0, 1, 0)) - a * a.y
    d0.normalize()
    l0 = d0.cross(a)
    if l0.x < 0:
        l0 = -l0
    return a, d0, l0


def apply(Mh, phi):
    """put the IK hand target at world matrix Mh (wrist pivot + hand orientation) and the pole at swivel phi (rad, ra_tip_lib.swivel)."""
    pb[A.IK_HAND].matrix = Mh
    pb[A.IK_HAND].scale = (1, 1, 1)
    W = Mh.translation
    a, d0, l0 = _swivel_frame(W)
    P = S + (W - S) * 0.5 + (d0 * math.cos(phi) + l0 * math.sin(phi)) * 0.4
    Mp = pb[A.IK_POLE].matrix.copy()
    Mp.translation = P
    pb[A.IK_POLE].matrix = Mp
    pb[A.IK_POLE].scale = (1, 1, 1)
    update()


def set_params(p):
    apply(sword_matrix(p) @ SIH_INV, p[6])


def set_channels(ch):
    """ch = dict(loc, quat, pole): the three keyed channels (IK_Hand.R location + rotation_quaternion, IK_ElbowPole.R location)."""
    pb[A.IK_HAND].location = ch['loc']
    pb[A.IK_HAND].rotation_quaternion = ch['quat']
    pb[A.IK_HAND].scale = (1, 1, 1)
    pb[A.IK_POLE].location = ch['pole']
    pb[A.IK_POLE].rotation_quaternion = (1, 0, 0, 0)
    pb[A.IK_POLE].scale = (1, 1, 1)
    update()


def get_channels():
    return dict(loc=list(pb[A.IK_HAND].location), quat=list(pb[A.IK_HAND].rotation_quaternion), pole=list(pb[A.IK_POLE].location))


LIMS = dict(twist=A.LIM_TWIST, flex=A.LIM_FLEX, dev=A.LIM_DEV, elbow=A.LIM_ELBOW)


def measure():
    """fast read-out of the evaluated pose (no mesh evaluation)."""
    Mh = rig.matrix_world @ pb['Hand.R'].matrix
    Ms = Mh @ SIH
    Mt = rig.matrix_world @ pb[A.IK_HAND].matrix
    W, E = Mh.translation.copy(), Vector(pb[A.FORE].head)
    tw, fx, dv, _ = T.st_angles(T.wrist_local())
    ef = T.elbow_flex()
    ang = dict(twist=tw, flex=fx, dev=dv, elbow=ef)
    m = dict(tip=Ms @ TIP_L, guard=Ms @ GUARD_L, pommel=Ms @ POMMEL_L, hand=Mh @ HC_LOCAL, wrist=W, elbow=E,
             gap_mm=(W - Mt.translation).length * 1000.0, turn_deg=T.ang(Mh.to_quaternion(), Mt.to_quaternion()),
             ang=ang, margin={k: min(ang[k] - LIMS[k][0], LIMS[k][1] - ang[k]) for k in ang}, swivel=T.swivel(),
             reach=(W - S).length, Ms=Ms, Mh=Mh,
             edge=(Ms.to_3x3() @ Vector((0, -1, 0))).normalized(), axis=(Ms.to_3x3() @ Vector((0, 0, 1))).normalized())
    m['chord'] = (m['tip'] - m['guard']).normalized()
    return m


def body_samples(m):
    """(points N x 3, radii N): katana centre line, hand, forearm, elbow and the outer half of the upper arm."""
    Ms = np.array(m['Ms'])
    sp = SPINE_L @ Ms[:3, :3].T + Ms[:3, 3]
    W, E = np.array(m['wrist']), np.array(m['elbow'])
    Sh = np.array(S)
    arm = [np.array(m['hand']), W, W + (E - W) * 0.25, W + (E - W) * 0.5, W + (E - W) * 0.75, E, E + (Sh - E) * 0.25, E + (Sh - E) * 0.5]
    rad = [0.04, 0.03, 0.03, 0.03, 0.03, 0.035, 0.03, 0.02]
    return np.vstack([sp, np.array(arm)]), np.array([0.012] * len(sp) + rad)


def body_clearance(m):
    P, r = body_samples(m)
    c = body_clear(P) - r
    i = int(np.argmin(c))
    return float(c[i]), ('katana' if i < len(SPINE_L) else ('hand', 'wrist', 'forearm', 'forearm', 'forearm', 'elbow', 'upperarm', 'upperarm')[i - len(SPINE_L)])


def blade_screen(m):
    """screen polyline (list of (x, y)) of the blade centre line guard -> tip, only the part in front of the camera."""
    Ms = np.array(m['Ms'])
    P = BLADE_L @ Ms[:3, :3].T + Ms[:3, 3]
    out = []
    for q in P:
        s = scr(q) if q[1] - EYE.y > 0.03 else None
        if s is None:
            break
        out.append((s[0], s[1]))
    return out


def pt_polyline_dist(E, poly):
    best = 1e9
    ex, ey = E
    for (x0, y0), (x1, y1) in zip(poly[:-1], poly[1:]):
        dx, dy = x1 - x0, y1 - y0
        L = dx * dx + dy * dy
        t = 0.0 if L < 1e-12 else max(0.0, min(1.0, ((ex - x0) * dx + (ey - y0) * dy) / L))
        best = min(best, math.hypot(ex - (x0 + t * dx), ey - (y0 + t * dy)))
    return best


def load_ref():
    with open(REF_JSON, encoding='utf-8') as f:
        return json.load(f)


def vec(v):
    return [float(x) for x in v]
