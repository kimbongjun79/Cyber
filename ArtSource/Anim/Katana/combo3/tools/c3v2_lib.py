"""v02 helpers for the combo3 key poses (Blender 5.2).  Builds on c3_lib (v01, unchanged) and adds the adjustable grip.

Grip change = pose offset of the existing bone Katana_Socket.R (child of Hand.R; the katana is parented to it).  No bone is added.
    tilt  delta  about the palm normal (Hand.R +Z = katana +X) through the grip centre on the handle axis; + = the blade leans towards
                 the finger axis (Hand.R +Y), i.e. towards the line of the forearm (same sense as ulnar deviation)
    roll  rho    about the handle axis (katana +Z)
    shift        of the katana along Hand.R +Y (towards the fingertips), metres
delta = rho = shift = 0 is exactly the approved grip (socket bone at rest).
Screen coordinates are percent of the FP frame as in c3_lib.
"""
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c3_lib as L
A, T = L.A, L.T
rig, pb, sword = L.rig, L.pb, L.sword
EYE = L.EYE
REF2 = os.path.join(L.C3, 'ref', 'ref_readings_v02.json')
OUT_BLEND2 = os.path.join(L.C3, 'Combo3_keyposes_v02.blend')
SOCK = A.SOCKET
_R0 = rig.data.bones['Hand.R'].matrix_local.inverted() @ rig.data.bones[SOCK].matrix_local      # socket rest in Hand.R space
_C = _R0.inverted() @ L.SIH                                                                      # katana in socket space (constant)
HCK = L.SIH_INV @ L.HC_LOCAL                                                                     # hand centre in katana space
PIVOT = Vector((0.0, 0.0, HCK.z))
FINGERS = [b.name for b in rig.pose.bones if any(q.name == 'Hand.R' for q in b.parent_recursive) and b.name != SOCK]


def load_ref():
    with open(REF2, encoding='utf-8') as f:
        return json.load(f)


def grip_matrix(delta, rho):
    """katana-local transform of the grip change (radians)."""
    return Matrix.Translation(PIVOT) @ Matrix.Rotation(delta, 4, 'X') @ Matrix.Rotation(rho, 4, 'Z') @ Matrix.Translation(-PIVOT)


def sih(delta=0.0, rho=0.0, shift=0.0):
    """katana in Hand.R space for a grip change."""
    return Matrix.Translation((0.0, shift, 0.0)) @ L.SIH @ grip_matrix(delta, rho)


def socket_basis(delta=0.0, rho=0.0, shift=0.0):
    return _R0.inverted() @ Matrix.Translation((0.0, shift, 0.0)) @ _R0 @ _C @ grip_matrix(delta, rho) @ _C.inverted()


def set_grip(delta=0.0, rho=0.0, shift=0.0):
    B = socket_basis(delta, rho, shift)
    q = B.to_quaternion()
    if q.w < 0:
        q.negate()
    pb[SOCK].location, pb[SOCK].rotation_quaternion, pb[SOCK].scale = B.to_translation(), q, (1, 1, 1)


def set_params(p, shift=0.0):
    """p = (guard x %, guard y %, guard depth, heading, elevation, roll, elbow swivel[, grip tilt, grip roll]) -> IK controls + socket."""
    d_, r_ = (p[7], p[8]) if len(p) > 7 else (0.0, 0.0)
    set_grip(d_, r_, shift)
    L.apply(L.sword_matrix(p) @ sih(d_, r_, shift).inverted(), p[6])


def set_channels(ch):
    """ch = dict(loc, quat, pole[, sock_loc, sock_quat, fingers{bone: euler xyz}])."""
    pb[SOCK].location = ch.get('sock_loc', (0, 0, 0))
    pb[SOCK].rotation_quaternion = ch.get('sock_quat', (1, 0, 0, 0))
    pb[SOCK].scale = (1, 1, 1)
    fg = ch.get('fingers', {})
    for b in FINGERS:
        pb[b].rotation_euler = fg.get(b, (0.0, 0.0, 0.0))
    L.set_channels(ch)


def get_channels():
    ch = L.get_channels()
    ch['sock_loc'], ch['sock_quat'] = list(pb[SOCK].location), list(pb[SOCK].rotation_quaternion)
    ch['fingers'] = {b: list(pb[b].rotation_euler) for b in FINGERS if max(abs(x) for x in pb[b].rotation_euler) > 1e-9}
    return ch


def measure():
    """read-out of the evaluated pose with the katana where the socket bone really puts it."""
    m = L.measure()
    Ms = sword.matrix_world.copy()
    R = Ms.to_3x3()
    m.update(Ms=Ms, tip=Ms @ L.TIP_L, guard=Ms @ L.GUARD_L, pommel=Ms @ L.POMMEL_L, edge=(R @ Vector((0, -1, 0))).normalized(),
             axis=(R @ Vector((0, 0, 1))).normalized(), flat=(R @ Vector((1, 0, 0))).normalized())
    m['chord'] = (m['tip'] - m['guard']).normalized()
    m['fore_dir'] = (m['wrist'] - m['elbow']).normalized()
    m['blade_fore_deg'] = math.degrees(m['chord'].angle(m['fore_dir']))
    # grip change actually present: katana relative to the hand vs the approved grip
    D = L.SIH.inverted() @ (m['Mh'].inverted() @ Ms)
    m['grip_rot_deg'] = math.degrees(D.to_quaternion().angle)
    m['grip_shift_mm'] = ((m['Mh'].inverted() @ Ms) @ PIVOT - L.SIH @ PIVOT).length * 1000.0
    return m


def iso(s):
    """screen percent -> isotropic units (16:9)."""
    return s[0] * 16.0, s[1] * 9.0


def scr_angle(a, b):
    """screen direction a -> b in degrees, 0 = right, 90 = up (percent inputs)."""
    return math.degrees(math.atan2(-(b[1] - a[1]) * 9.0, (b[0] - a[0]) * 16.0))


def ang_diff(a, b):
    return (a - b + 180.0) % 360.0 - 180.0


def blade_scr(m):
    """(guard screen, far blade point screen) of the rig, or None: the far point is the tip, or the farthest chord point in front of the camera."""
    g = L.scr(m['guard'])
    if g is None or g[2] < 0.03:
        return None
    for f in (1.0, 0.8, 0.6, 0.4, 0.25, 0.12):
        q = m['guard'] + (m['tip'] - m['guard']) * f
        s = L.scr(q)
        if s is not None and s[2] > 0.03:
            return g, s, f
    return None


def flat_visibility(m):
    """0 = the blade is seen edge-on (thin line), 1 = the flat faces the camera (full width)."""
    mid = m['guard'] + (m['tip'] - m['guard']) * 0.4
    v = (mid - EYE).normalized()
    u = v.cross(m['chord'])
    if u.length < 1e-6:
        return 0.0
    return abs(m['edge'].dot(u.normalized()))


def ref_blade(P):
    """(guard, far point, kind) of the reference blade line in screen percent, or None."""
    g = P.get('guard')
    if not g or g[0] is None:
        t = P.get('tip')
        if t and t[0] is not None and P.get('exit'):          # guard outside the frame: the visible blade runs from the exit point to the tip
            return P['exit'], t[:2], 'exit_tip'
        return None
    if P.get('blade_to'):
        return g[:2], P['blade_to'], 'blade_to'
    t = P.get('tip')
    if t and t[0] is not None:
        return g[:2], t[:2], 'tip'
    if P.get('exit'):
        return g[:2], P['exit'], 'exit'
    if P.get('pommel') and P['pommel'][0] is not None:            # the handle is on the same line: pommel -> guard
        pm = P['pommel']
        return g[:2], [2 * g[0] - pm[0], 2 * g[1] - pm[1]], 'handle'
    return None


def edge_scr_angle(m):
    """screen direction (deg, 0 = right, 90 = up) towards which the cutting edge faces, seen at 40 % of the blade; None if not in view."""
    mid = m['guard'] + (m['tip'] - m['guard']) * 0.4
    a, b = L.scr(mid), L.scr(mid + m['edge'] * 0.02)
    if a is None or b is None or a[2] < 0.03:
        return None
    if math.hypot((b[0] - a[0]) * 16.0, (b[1] - a[1]) * 9.0) < 1e-6:
        return None
    return scr_angle(a, b)
