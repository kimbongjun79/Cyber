"""Pose design search on the approved v02 grip (read-only; background Blender, --disable-autoexec).

  blender -b --factory-startup --disable-autoexec <v02.blend> --python ra_design.py -- [write]

The v02 hand-sword relation (Hand.R -> katana) is kept exactly; only the whole hand+katana is placed.  For each review
pose the search varies
  d     blade (tip) direction, sampled in a cone around the pose's wanted direction,
  psi   roll of hand + katana about the blade axis,
  W     wrist pivot (= IK target head) position,
  phi   elbow swivel around the shoulder-wrist line (= where the pole puts the elbow),
with an analytic two-bone arm (shoulder anchor and lengths in ra_lib).  It scores the wrist angles the hand then needs
(Euler A.EULER of Hand.R relative to its neutral rest in the forearm), elbow flexion, swivel, distance of katana and arm
from simple head / neck / torso proxies (the body is not modelled; the proxies only keep the poses physically
plausible), screen placement, and the blade direction error.
"""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
rig = bpy.data.objects['RHand_Rig']
sword = bpy.data.objects['Katana_Cyber_v01']


def set_v02(close, pose):
    rig.constraints['GRIP CLOSE  0=open  1=sword grasp'].eval_time = close
    rig.constraints['SWORD POSE  0=normal  1=forward'].eval_time = pose
    bpy.context.view_layer.update()


def hand_world():
    return (rig.matrix_world @ rig.pose.bones['Hand.R'].matrix).normalized()


set_v02(1.0, 0.0)
H0, SW0 = hand_world(), sword.matrix_world.copy()
set_v02(1.0, 1.0)
H1, SW1 = hand_world(), sword.matrix_world.copy()
set_v02(1.0, 0.0)
S_in_H = H0.inverted() @ SW0
drift = max(abs(a - b) for ra, rb in zip(S_in_H, H1.inverted() @ SW1) for a, b in zip(ra, rb))
blade_h = np.array((S_in_H.to_3x3() @ Vector((0, 0, 1))).normalized())
edge_h = np.array((S_in_H.to_3x3() @ Vector((0, -1, 0))).normalized())
grip_h = np.array(S_in_H.translation)
sco = np.array([v.co[:] for v in sword.data.vertices])
TIP = float(sco[:, 2].max())                      # katana local z of the tip (origin = right-hand grip point)
BUTT = float(sco[:, 2].min())
print('sword-in-hand drift between v02 poses %.2g' % drift)
print('blade in Hand.R axes', blade_h.round(3), 'edge', edge_h.round(3), 'grip point (hand space, mm)', (grip_h * 1000).round(1),
      'tip %.3f m, butt %.3f m from the grip point' % (TIP, BUTT))

EYE = np.array(A.EYE)
SH = np.array(A.SHOULDER)
HEAD_C, HEAD_R = EYE + np.array((0.0, -0.06, 0.0)), 0.125           # head proxy (sphere)
TORSO_A, TORSO_B, TORSO_R = EYE + np.array((0.0, -0.13, -0.27)), EYE + np.array((0.0, -0.11, -0.80)), 0.165   # chest capsule
NECK_A, NECK_B, NECK_R = EYE + np.array((0.0, -0.09, -0.08)), EYE + np.array((0.0, -0.11, -0.25)), 0.07


def rot_axis(axis, ang):
    """(..., 3, 3) rotation about unit axis (3,) by angles ang (...)."""
    x, y, z = axis
    c, s = np.cos(ang), np.sin(ang)
    C = 1 - c
    R = np.empty(np.shape(ang) + (3, 3))
    R[..., 0, 0] = c + x * x * C; R[..., 0, 1] = x * y * C - z * s; R[..., 0, 2] = x * z * C + y * s
    R[..., 1, 0] = y * x * C + z * s; R[..., 1, 1] = c + y * y * C; R[..., 1, 2] = y * z * C - x * s
    R[..., 2, 0] = z * x * C - y * s; R[..., 2, 1] = z * y * C + x * s; R[..., 2, 2] = c + z * z * C
    return R


def align(a, b):
    """minimal rotation (3x3) taking unit a to unit b."""
    v = np.cross(a, b)
    s = np.linalg.norm(v)
    c = float(a @ b)
    if s < 1e-9:
        return np.eye(3)
    return rot_axis(v / s, math.atan2(s, c))


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def elbows(W, phis):
    """W (n,3), phis (p,) deg -> E (n,p,3), valid (n,)."""
    d = np.linalg.norm(W - SH, axis=1)
    valid = d < A.REACH * 0.985
    a = (W - SH) / d[:, None]
    down = np.array((0, 0, -1.0))
    d0 = unit(down - a * (a @ down)[:, None])
    l0 = np.cross(d0, a)
    l0 *= np.sign(l0[:, :1] + 1e-12)
    cos_al = np.clip((A.L_UP ** 2 + d * d - A.L_FORE ** 2) / (2 * A.L_UP * d), -1, 1)
    al = np.arccos(cos_al)
    p = np.radians(phis)
    radial = d0[:, None, :] * np.cos(p)[None, :, None] + l0[:, None, :] * np.sin(p)[None, :, None]
    E = SH + a[:, None, :] * (A.L_UP * cos_al)[:, None, None] + radial * (A.L_UP * np.sin(al))[:, None, None]
    return E, valid


def neutral_frames(E, W):
    """Hand.R neutral axes (columns X thumb, Y fingers, Z palm) for elbow E (n,p,3), wrist W (n,3)."""
    u = unit(E - SH)
    F = unit(W[:, None, :] - E)
    n = unit(np.cross(u, F))
    Zf = np.cross(n, F)
    el = np.degrees(np.arccos(np.clip((u * F).sum(-1), -1, 1)))
    N = np.stack([Zf, F, -n], axis=-1)
    return N, el


def euler_wrist(R):
    """wrist decomposition used by the rig's Limit Rotation (Blender euler order A.EULER = 'XZY'):
    R = Ry(a) Rz(c) Rx(b) -> (a twist, b flex, c dev) degrees.  The middle axis is the deviation (limits -20..35),
    so the decomposition stays far from gimbal lock for any reachable flexion / forearm rotation."""
    c = np.arcsin(np.clip(R[..., 1, 0], -1, 1))
    b = np.arctan2(-R[..., 1, 2], R[..., 1, 1])
    a = np.arctan2(-R[..., 2, 0], R[..., 0, 0])
    return np.degrees(a), np.degrees(b), np.degrees(c)


def seg_dist(P, A_, B_):
    ab = B_ - A_
    t = np.clip(((P - A_) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(P - (A_ + t[..., None] * ab), axis=-1)


def body_clear(P):
    """clearance (m) of points P (...,3) from head / neck / torso proxies (negative = inside)."""
    return np.minimum(np.minimum(np.linalg.norm(P - HEAD_C, axis=-1) - HEAD_R, seg_dist(P, TORSO_A, TORSO_B) - TORSO_R),
                      seg_dist(P, NECK_A, NECK_B) - NECK_R)


def ndc(P):
    c = P - EYE
    y = np.maximum(c[..., 1], 1e-3)
    return c[..., 0] / (y * A.TAN_H), c[..., 2] / (y * A.TAN_V), c[..., 1]


def soft(x, s, h):
    """penalty for a non-negative excess: quadratic beyond the soft bound s, steep beyond the hard bound h."""
    return np.maximum(0, x - s) ** 2 + np.maximum(0, x - h) ** 2 * 50


def wrist_pen(tw, fx, dv):
    return (soft(np.abs(tw), 55, 78) + soft(fx, 25, 60) + soft(-fx, 25, 50) + soft(dv, 25, 33) + soft(-dv, 5, 18)
            + 0.01 * (tw ** 2 + fx ** 2 + dv ** 2))


def evaluate(W, phis, Hr, spec):
    """W (n,3); Hr (r,3,3) hand rotations. Returns penalty (n,p,r) and the pieces needed to report."""
    E, valid = elbows(W, phis)
    W, E = W[valid], E[valid]
    N, el = neutral_frames(E, W)
    R = np.einsum('npji,rjk->nprik', N, Hr)
    tw, fx, dv = euler_wrist(R)
    pen = wrist_pen(tw, fx, dv)
    pen += (soft(spec.get('elbow_min', 30) - el, 0, 10) * 3 + soft(el, 115, 140))[..., None]
    lo, hi = spec['swivel']
    pen += ((np.maximum(0, lo - phis) ** 2 + np.maximum(0, phis - hi) ** 2) * 0.3)[None, :, None]
    grip = W[:, None, :] + np.einsum('rij,j->ri', Hr, grip_h)[None]
    bw = np.einsum('rij,j->ri', Hr, blade_h)
    ew = np.einsum('rij,j->ri', Hr, edge_h)
    samples = grip[:, :, None, :] + bw[None, :, None, :] * np.linspace(BUTT, TIP, 9)[None, None, :, None]
    bc = body_clear(samples).min(-1)
    pen += (np.maximum(0, 0.05 - bc) * 4000)[:, None, :]
    t = np.linspace(0.25, 1.0, 6)
    up_pts = SH + (E[:, :, None, :] - SH) * t[None, None, :, None]
    fo_pts = E[:, :, None, :] + (W[:, None, None, :] - E[:, :, None, :]) * t[None, None, :, None]
    ac = np.minimum(body_clear(up_pts).min(-1), body_clear(fo_pts).min(-1))
    pen += (np.maximum(0, 0.06 - ac) * 4000)[..., None]
    hx, hz, hy = ndc(W)
    (x0, x1), (z0, z1) = spec['screen']
    pen += ((np.maximum(0, x0 - hx) + np.maximum(0, hx - x1) + np.maximum(0, z0 - hz) + np.maximum(0, hz - z1))
            * spec.get('screen_w', 400))[:, None, None]
    if 'edge' in spec:
        te = np.array(spec['edge']) / np.linalg.norm(spec['edge'])
        eang = np.degrees(np.arccos(np.clip(ew @ te, -1, 1)))
        pen += (np.maximum(0, eang - spec.get('edge_tol', 40)) ** 2)[None, None, :]
    if 'grip_ref' in spec:
        pen += (np.linalg.norm(grip - spec['grip_ref'], axis=-1) * spec.get('grip_w', 100))[:, None, :]
    if spec.get('tip_center'):
        tx, tz, _ = ndc(grip + bw[None] * TIP)
        pen += (np.maximum(0, np.hypot(tx, tz) - 0.06) * 600)[:, None, :]
    return pen, dict(W=W, E=E, tw=tw, fx=fx, dv=dv, el=el, grip=grip, bw=bw, ew=ew, bc=bc, ac=ac, hx=hx, hz=hz)


def cone_dirs(d, max_deg, step_deg):
    d = d / np.linalg.norm(d)
    out = [d]
    a = np.cross(d, (0, 0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0, 0))
    a /= np.linalg.norm(a)
    for ring in np.arange(step_deg, max_deg + 1e-6, step_deg):
        k = max(6, int(round(2 * math.pi * math.sin(math.radians(ring)) / math.radians(step_deg))))
        for j in range(k):
            ax = rot_axis(d, np.array(2 * math.pi * j / k)) @ a
            out.append(rot_axis(ax, np.array(math.radians(ring))) @ d)
    return np.array(out)


def solve(name, spec, W_center, Href, spread=0.15, step=0.03, phis=np.arange(-40, 181, 10.0), psis=np.arange(-180, 180, 10.0),
          dirs=None, quiet=False):
    """Href: reference hand rotation whose blade is aligned onto each sampled direction, then rolled by psi."""
    g = np.arange(-spread, spread + 1e-9, step)
    W = W_center + np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(-1, 3)
    tgt = np.array(spec['blade']) / np.linalg.norm(spec['blade'])
    b_ref = Href @ blade_h
    best = None
    for d in dirs:
        Hd = align(b_ref, d) @ Href
        Hr = rot_axis(d, np.radians(psis)) @ Hd
        pen, info = evaluate(W, phis, Hr, spec)
        ang = math.degrees(math.acos(max(-1.0, min(1.0, float(d @ tgt)))))
        pen = pen + spec.get('blade_w', 1.0) * ang ** 2
        i = np.unravel_index(np.argmin(pen), pen.shape)
        if best is None or pen[i] < best[0]:
            best = (float(pen[i]), i, info, Hr, d, ang)
    p, (n, k, r), info, Hr, d, ang = best
    out = dict(name=name, pen=p, W=info['W'][n].tolist(), E=info['E'][n, k].tolist(), phi=float(phis[k]), psi=float(psis[r]),
               twist=float(info['tw'][n, k, r]), flex=float(info['fx'][n, k, r]), dev=float(info['dv'][n, k, r]),
               elbow=float(info['el'][n, k]), H=Hr[r].tolist(), blade=info['bw'][r].tolist(), edge=info['ew'][r].tolist(),
               blade_err_deg=ang, grip=info['grip'][n, r].tolist(), body_clear_sword=float(info['bc'][n, r]),
               body_clear_arm=float(info['ac'][n, k]), reach=float(np.linalg.norm(info['W'][n] - SH)),
               screen=[float(info['hx'][n]), float(info['hz'][n])], dir=d.tolist())
    if not quiet:
        print('%-15s pen %8.1f  W cam %s  swivel %4.0f  twist(+sup) %+6.1f  flex(+)/ext(-) %+6.1f  ulnar(+)/radial(-) %+6.1f  '
              'elbow %5.1f  reach %.0f%%  E cam %s  blade %s (err %.1f deg)  edge %s  clear sword/arm %.3f/%.3f  hand screen %s' % (
                  name, p, (np.array(out['W']) - EYE).round(3), out['phi'], out['twist'], out['flex'], out['dev'], out['elbow'],
                  100 * out['reach'] / A.REACH, (np.array(out['E']) - EYE).round(3), np.round(out['blade'], 3), ang,
                  np.round(out['edge'], 2), out['body_clear_sword'], out['body_clear_arm'], np.round(out['screen'], 2)))
    return out


def two_stage(name, spec, W_center, Href, cone=20):
    tgt = np.array(spec['blade']) / np.linalg.norm(spec['blade'])
    r = solve(name, spec, np.array(W_center), Href, dirs=cone_dirs(tgt, cone, 5))
    psis = np.arange(r['psi'] - 8, r['psi'] + 8.1, 2.0)
    phis = np.arange(r['phi'] - 8, r['phi'] + 8.1, 2.0)
    dirs = cone_dirs(np.array(r['dir']), 4, 2)
    return solve(name + ' refine', spec, np.array(r['W']), Href, spread=0.03, step=0.006, phis=phis, psis=psis, dirs=dirs)


FWD = np.array((0, 1.0, 0))
SPECS = {
    # normal ready: v02 blade direction (raised 52 deg, leaning 35 deg left); hand lower right of the screen, elbow down
    # and out; v02 edge direction kept within 35 deg when the wrist allows it
    'normal': dict(blade=np.array(H0.to_3x3()) @ blade_h, blade_w=2.0, swivel=(15, 70), screen=((0.25, 0.62), (-0.75, -0.35)),
                   elbow_min=55, grip_ref=np.array(SW0.translation), grip_w=60, edge=np.array(H0.to_3x3()) @ edge_h, edge_tol=35),
    # forward: tip along the camera forward as far as the wrist limits allow with the hand inside the frame (the tip then
    # lands near the screen centre); exactly parallel needs the hand outside the frame ('pareto' mode)
    'forward': dict(blade=FWD, blade_w=1.0, swivel=(0, 90), screen=((0.05, 0.75), (-0.80, 0.60)), screen_w=4000, elbow_min=30),
    # swing check: ready at the upper right of the screen (blade up and back over the right shoulder, edge towards the
    # lower left = the slash direction), finish at the lower left (blade pointing left / down, edge leading)
    'ready': dict(blade=np.array((-0.25, -0.35, 0.90)), blade_w=0.3, swivel=(40, 160), screen=((0.30, 0.80), (0.30, 0.75)),
                  edge=(-0.70, 0.35, -0.62), edge_tol=50, elbow_min=45),
    # finish: wrist pivot kept >= 0.25 above the bottom edge (NDC z >= -0.55) so the fist is not cut by the frame
    'finish': dict(blade=np.array((-0.65, 0.45, -0.60)), blade_w=0.3, swivel=(-20, 90), screen=((-0.65, -0.15), (-0.55, -0.25)),
                   screen_w=2000, edge=(-0.55, 0.30, -0.78), edge_tol=50, elbow_min=30),
}
CENTERS = {'normal': np.array(H0.translation), 'forward': np.array((0.20, 0.40, 1.52)), 'ready': np.array((0.20, 0.30, 1.72)),
           'finish': np.array((-0.08, 0.38, 1.42))}

def geometry_report():
    """the approved grip's blade axis in Hand.R axes (the property that drives the forward-pose limits)."""
    rig_b = rig.data.bones
    to_b = rig_b['Hand.R'].matrix_local.inverted()
    idx = to_b @ rig_b['Index_1_MCP.R'].head_local
    pky = to_b @ rig_b['Pinky_1_MCP.R'].head_local
    knuckle = (idx - pky).normalized()
    b = Vector(blade_h)
    print('GEOMETRY blade axis in Hand.R axes %s: %.1f deg from the finger axis (Hand.R Y = forearm axis with a straight wrist), '
          '%.1f deg out of the palm plane, %.1f deg from the knuckle line (little->index MCP, %s)' % (
              tuple(round(x, 3) for x in b), math.degrees(b.angle(Vector((0, 1, 0)))), 90 - math.degrees(b.angle(Vector((0, 0, 1)))),
              math.degrees(b.angle(knuckle)), tuple(round(x, 3) for x in knuckle)))
    print('GEOMETRY so with deviation d (about Hand.R Z) the blade-forearm angle is 74 - d; flexion / extension (about X) '
          'only increase it; forearm rotation (about Y) only turns the blade around the forearm axis.')


def violation(tw, fx, dv, lim):
    return (np.maximum(0, np.abs(tw) - lim['twist']) + np.maximum(0, dv - lim['ulnar']) + np.maximum(0, -dv - lim['radial'])
            + np.maximum(0, fx - lim['flex']) + np.maximum(0, -fx - lim['ext']))


def feasible(H_ref, dirs, lim, Wc=np.array((0.20, 0.40, 1.50)), spread=0.27, step=0.03):
    """min over (W, swivel, roll) of the hard-limit violation (deg) with the hand pivot in the frame, elbow >= 15 deg,
    reach <= 98.5 %, katana / arm clear of the body proxies. Returns (violation, details)."""
    g = np.arange(-spread, spread + 1e-9, step)
    Wall = Wc + np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(-1, 3)
    hx, hz, hy = ndc(Wall)
    Wall = Wall[(hy > 0.08) & (hx > -0.95) & (hx < 0.85) & (hz > -0.85) & (hz < 0.85)]
    phis = np.arange(-180, 180, 5.0)
    psis = np.arange(-180, 180, 5.0)
    best = (1e9, None)
    b_ref = H_ref @ blade_h
    for d in dirs:
        Hd = align(b_ref, d) @ H_ref
        Hr = rot_axis(d, np.radians(psis)) @ Hd
        for k in range(0, len(Wall), 400):
            W = Wall[k:k + 400]
            E, valid = elbows(W, phis)
            W, E = W[valid], E[valid]
            if not len(W):
                continue
            N, el = neutral_frames(E, W)
            tw, fx, dv = euler_wrist(np.einsum('npji,rjk->nprik', N, Hr))
            v = violation(tw, fx, dv, lim) + (np.maximum(0, 15 - el) * 2)[..., None]
            grip = W[:, None, :] + np.einsum('rij,j->ri', Hr, grip_h)[None]
            bw = np.einsum('rij,j->ri', Hr, blade_h)
            smp = grip[:, :, None, :] + bw[None, :, None, :] * np.linspace(BUTT, TIP, 9)[None, None, :, None]
            v += (np.maximum(0, 0.03 - body_clear(smp).min(-1)) * 1000)[:, None, :]
            t = np.linspace(0.25, 1.0, 6)
            up_pts = SH + (E[:, :, None, :] - SH) * t[None, None, :, None]
            fo_pts = E[:, :, None, :] + (W[:, None, None, :] - E[:, :, None, :]) * t[None, None, :, None]
            ac = np.minimum(body_clear(up_pts).min(-1), body_clear(fo_pts).min(-1))
            v += (np.maximum(0, 0.04 - ac) * 1000)[..., None]
            i = np.unravel_index(np.argmin(v), v.shape)
            if v[i] < best[0]:
                n, p, r = i
                best = (float(v[i]), dict(W_cam=(W[n] - EYE).round(3).tolist(), swivel=float(phis[p]), twist=round(float(tw[i]), 1),
                                          flex=round(float(fx[i]), 1), dev=round(float(dv[i]), 1), elbow=round(float(el[n, p]), 1),
                                          screen=[round(float(x), 2) for x in ndc(W[n])[:2]],
                                          blade_err=round(math.degrees(math.acos(min(1.0, float(d @ FWD)))), 1)))
    return best


if 'sens' in args:
    geometry_report()
    BASE = dict(twist=80, ulnar=35, radial=20, flex=70, ext=60)
    COMFORT = dict(twist=60, ulnar=30, radial=15, flex=30, ext=30)
    S0 = SH.copy()
    L0 = (A.L_UP, A.L_FORE)

    def config(ds=(0, 0, 0), L=L0):
        global SH
        SH = S0 + np.array(ds)
        A.L_UP, A.L_FORE = L
        A.REACH = L[0] + L[1]

    rows = []
    H_ref = np.array(H0.to_3x3())
    runs = [('baseline', (0, 0, 0), L0, BASE)]
    for dx in (-0.04, 0, 0.04):
        for dy in (-0.04, 0, 0.04):
            for dz in (-0.04, 0, 0.04):
                if (dx, dy, dz) != (0, 0, 0):
                    runs.append(('shoulder %+.2f %+.2f %+.2f' % (dx, dy, dz), (dx, dy, dz), L0, BASE))
    for L in ((0.30, 0.24), (0.32, 0.26), (0.33, 0.27)):
        runs.append(('lengths %.2f/%.2f' % L, (0, 0, 0), L, BASE))
    runs += [('ulnar 40', (0, 0, 0), L0, dict(BASE, ulnar=40)), ('twist 90', (0, 0, 0), L0, dict(BASE, twist=90)),
             ('ulnar 40 + twist 90', (0, 0, 0), L0, dict(BASE, ulnar=40, twist=90)), ('comfortable', (0, 0, 0), L0, COMFORT)]
    for name, ds, L, lim in runs:
        config(ds, L)
        v, det = feasible(H_ref, FWD[None], lim)
        rows.append((name, v, det))
        print('SENS %-26s blade exactly forward: min limit violation %6.2f deg  %s' % (name, v, det), flush=True)
    best = sorted(rows, key=lambda r: r[1])[:3]
    for name, v, det in [rows[0]] + best:
        cfg = next(r for r in runs if r[0] == name)
        config(cfg[1], cfg[2])
        for e in (3, 6, 9, 12, 15, 18):
            d0 = rot_axis(np.array((1.0, 0, 0)), np.array(math.radians(e))) @ FWD
            dirs = np.array([rot_axis(FWD, np.array(math.radians(a))) @ d0 for a in range(0, 360, 30)])
            ve, de = feasible(H_ref, dirs, cfg[3], spread=0.24, step=0.04)
            print('SENS-E %-26s blade %2d deg off forward: min violation %6.2f  %s' % (name, e, ve, de), flush=True)
            if ve < 0.05:
                break
    config()
    raise SystemExit

if 'pareto' in args:
    # forward: minimal wrist / arm cost for a fixed blade error ring, hand visible (screen z >= zmin)
    for zmin in (-0.95,):
        for e in [int(a[2:]) for a in args if a.startswith('e=')] or (20, 25, 30, 35, 40):
            spec = dict(SPECS['forward'], blade_w=0.0, screen=((-0.3, 0.75), (-0.85, 0.5)), tip_center=False)
            d0 = rot_axis(np.array((1.0, 0, 0)), np.array(math.radians(e))) @ FWD
            dirs = np.array([rot_axis(FWD, np.array(math.radians(a))) @ d0 for a in range(0, 360, 15)])
            print('--- forward pareto: blade error %d deg, hand screen z >= %.2f' % (e, zmin))
            solve('fwd e%02d' % e, spec, np.array((0.18, 0.40, 1.50)), np.array(H0.to_3x3()), spread=0.24, step=0.03, dirs=dirs)
    raise SystemExit

only = [a for a in args if a in SPECS] or ([] if ('mid' in args or 'fexact' in args or 'expath' in args) else list(SPECS))
res = {}
for name in only:
    res[name] = two_stage(name, SPECS[name], CENTERS[name], np.array(H0.to_3x3()), cone=30 if name in ('ready', 'finish') else 25)
    if name in ('normal', 'forward'):
        Hv = np.array((H0 if name == 'normal' else H1).to_3x3())
        res[name]['v02_blade_change_deg'] = math.degrees(math.acos(min(1, float(np.dot(Hv @ blade_h, res[name]['blade'])))))
        res[name]['v02_edge_change_deg'] = math.degrees(math.acos(max(-1, min(1, float(np.dot(Hv @ edge_h, res[name]['edge']))))))
        print('   %s vs v02: blade direction change %.1f deg, cutting edge direction change %.1f deg' % (
            name, res[name]['v02_blade_change_deg'], res[name]['v02_edge_change_deg']))

if 'mid' in args:
    # transition waypoints (dial halfway): blade halfway between the two presets, wrist pivot near the midpoint, wrist
    # angles inside the limits, so the straight preset interpolation does not have to pass through a limit
    path = os.path.join(A.WORK, 'design.json')
    known = dict(json.load(open(path))['res'], **res) if os.path.exists(path) else dict(res)
    # (the 'exact' forward path is built by 'expath' from nf75 on; its old straight-line waypoints ne25..ne75 flipped
    #  the elbow and passed through the forearm-rotation limit, so they are no longer designed)
    for mid, (pa, pb_), f in (('nf25', ('normal', 'forward'), 0.25), ('nf50', ('normal', 'forward'), 0.5),
                              ('nf75', ('normal', 'forward'), 0.75), ('nf62', ('nf50', 'nf75'), 0.5),
                              ('rf50', ('ready', 'finish'), 0.5)):
        ra, rb = known[pa], known[pb_]
        bl = np.array(ra['blade']) * (1 - f) + np.array(rb['blade']) * f
        Wm = np.array(ra['W']) * (1 - f) + np.array(rb['W']) * f
        sw = sorted((ra['phi'], rb['phi']))
        spec = dict(blade=bl, blade_w=0.3, swivel=(sw[0] - 10, sw[1] + 10), screen=((-0.95, 0.95), (-0.95, 0.95)),
                    elbow_min=25, grip_ref=np.array(ra['grip']) * (1 - f) + np.array(rb['grip']) * f, grip_w=150,
                    edge=np.array(ra['edge']) * (1 - f) + np.array(rb['edge']) * f, edge_tol=30)
        r = solve(mid, spec, Wm, np.array(H0.to_3x3()), spread=0.09, step=0.015, dirs=cone_dirs(bl / np.linalg.norm(bl), 25, 5))
        res[mid] = solve(mid + ' refine', spec, np.array(r['W']), np.array(H0.to_3x3()), spread=0.02, step=0.005,
                         phis=np.arange(r['phi'] - 6, r['phi'] + 6.1, 2.0), psis=np.arange(r['psi'] - 6, r['psi'] + 6.1, 2.0),
                         dirs=cone_dirs(np.array(r['dir']), 4, 2))
        known[mid] = res[mid]

if 'fexact' in args:
    # comparison candidate (not the preset): blade exactly along the camera forward, hand pivot inside the frame,
    # elbow swivel searched over the full circle, least wrist strain inside the initial limits
    spec = dict(blade=FWD, blade_w=0.0, swivel=(-180, 180), screen=((-0.90, 0.85), (-0.85, 0.85)), screen_w=4000, elbow_min=20)
    r = solve('forward_exact', spec, np.array((0.10, 0.30, 1.65)), np.array(H0.to_3x3()), spread=0.24, step=0.03,
              phis=np.arange(-180, 180, 5.0), dirs=FWD[None])
    res['forward_exact'] = solve('forward_exact refine', spec, np.array(r['W']), np.array(H0.to_3x3()), spread=0.03, step=0.006,
                                 phis=np.arange(r['phi'] - 8, r['phi'] + 8.1, 2.0), psis=np.arange(r['psi'] - 8, r['psi'] + 8.1, 2.0),
                                 dirs=FWD[None])


def st_wrist(R):
    """wrist decomposition used by the rebuilt rig (ra_build.py): swing-twist about the finger axis Y.
    R (..., 3, 3) = Ry(twist) . S with S a pure swing; S as Blender euler 'XYZ' = Rz(dev) . Ry(y) . Rx(flex).
    Returns (twist, flex, dev) degrees.  The twist is the forearm rotation the ForearmTwist bones carry, flex / dev are
    the Limit Rotation channels of Hand.R.  No gimbal lock for any swing below 180 deg (|y| < 90 there)."""
    tr = R[..., 0, 0] + R[..., 1, 1] + R[..., 2, 2]
    w = np.sqrt(np.maximum(0.0, 1 + tr)) / 2
    y = np.sign(R[..., 0, 2] - R[..., 2, 0]) * np.sqrt(np.maximum(0.0, 1 - R[..., 0, 0] + R[..., 1, 1] - R[..., 2, 2])) / 2
    tw = 2 * np.arctan2(y, w)
    Rinv = np.zeros(R.shape)
    Rinv[..., 0, 0] = Rinv[..., 2, 2] = np.cos(tw)
    Rinv[..., 0, 2], Rinv[..., 2, 0] = -np.sin(tw), np.sin(tw)
    Rinv[..., 1, 1] = 1
    S = np.einsum('...ij,...jk->...ik', Rinv, R)
    return (np.degrees(tw), np.degrees(np.arctan2(S[..., 2, 1], S[..., 2, 2])), np.degrees(np.arctan2(S[..., 1, 0], S[..., 0, 0])))


def quat_of(M):
    from mathutils import Matrix as _M
    q = _M([list(r) for r in M]).to_quaternion()
    return np.array((q.w, q.x, q.y, q.z))


def mat_of(q):
    from mathutils import Quaternion as _Q
    return np.array(_Q(q / np.linalg.norm(q)).to_matrix())


EX_LIM = dict(twist=72.0, flex=(-50.0, 58.0), dev=(-12.0, 31.5))        # waypoint margins inside the rig limits
PATH_LIM = dict(twist=76.0, flex=(-56.0, 66.0), dev=(-17.0, 33.5))      # whole keyed path (sampled) must stay inside
POLE_D = 0.35                                                            # = ra_build.POLE_DIST


def pole_point(W, E):
    a = unit(W - SH)
    foot = SH + a * float((E - SH) @ a)
    return E + unit(E - foot) * POLE_D


def swivel_of_pole(W, P):
    """swivel (deg, ra_design convention) of the elbow plane a pole at P selects for wrist W."""
    d = np.linalg.norm(W - SH)
    a = (W - SH) / d
    down = np.array((0, 0, -1.0))
    d0 = unit(down - a * (a @ down))
    l0 = np.cross(d0, a)
    l0 *= np.sign(l0[0] + 1e-12)
    r = P - SH
    r = r - a * (r @ a)
    return math.degrees(math.atan2(r @ l0, r @ d0))


def keyed_path(chain, sub=20):
    """sample the rig's preset interpolation between consecutive keys: wrist target linear, hand quaternion
    component-linear (same hemisphere as the previous key, as ra_build.controls keys it), pole location linear."""
    keys, prev = [], None
    for c in chain:
        W = np.array(c['W'])
        q = quat_of(c['H'])
        if prev is not None and q @ prev < 0:
            q = -q
        prev = q
        keys.append((W, q, pole_point(W, np.array(c['E']))))
    rows = []
    for i in range(len(keys) - 1):
        (Wa, qa, Pa), (Wb, qb, Pb) = keys[i], keys[i + 1]
        for f in np.linspace(0, 1, sub + 1):
            W, H, P = Wa * (1 - f) + Wb * f, mat_of(qa * (1 - f) + qb * f), Pa * (1 - f) + Pb * f
            phi = swivel_of_pole(W, P)
            E, _ = elbows(W[None], np.array([phi]))
            N, el = neutral_frames(E, W[None])
            tw, fx, dv = (float(x) for x in st_wrist(N[0, 0].T @ H))
            t = np.linspace(0.25, 1.0, 6)[:, None]
            arm = np.concatenate([SH + (E[0, 0] - SH) * t, E[0, 0] + (W - E[0, 0]) * t])
            sw = W + H @ grip_h + (H @ blade_h) * np.linspace(BUTT, TIP, 9)[:, None]
            rows.append(dict(seg=i + f, W=W, phi=phi, tw=tw, fx=fx, dv=dv, el=float(el[0, 0]),
                             reach=float(np.linalg.norm(W - SH) / A.REACH), ac=float(body_clear(arm).min()),
                             bc=float(body_clear(sw).min()), hz=float(ndc(W)[1])))
    return rows


def path_ok(rows):
    for r in rows:
        if (abs(r['tw']) > PATH_LIM['twist'] or not PATH_LIM['flex'][0] <= r['fx'] <= PATH_LIM['flex'][1]
                or not PATH_LIM['dev'][0] <= r['dv'] <= PATH_LIM['dev'][1] or r['ac'] < 0.045 or r['bc'] < 0.06
                or r['el'] < 15 or r['reach'] > 0.986 or r['hz'] > 0.97):
            return False
    ph = np.array([r['phi'] for r in rows])
    return float(np.abs((np.diff(ph) + 180) % 360 - 180).max()) < 4.0


def path_waypoint(ra, rb, f=0.5):
    """in-limit target between two keys: least change from the straight key interpolation (wrist position, swivel,
    hand rotation) with the wrist inside EX_LIM, elbow 20..110, reach <= 97.5 %, wrist pivot NDC z <= 0.95, arm and
    katana clear of the body proxies."""
    Wi = np.array(ra['W']) * (1 - f) + np.array(rb['W']) * f
    phi_i = ra['phi'] * (1 - f) + rb['phi'] * f
    qa, qb = quat_of(ra['H']), quat_of(rb['H'])
    if qa @ qb < 0:
        qb = -qb
    Hi = mat_of(qa * (1 - f) + qb * f)
    rg = np.radians(np.arange(-20, 20.1, 5.0))
    rv = np.stack(np.meshgrid(rg, rg, rg, indexing='ij'), -1).reshape(-1, 3)
    rv = rv[np.linalg.norm(rv, axis=1) <= math.radians(20) + 1e-9]
    Hs = np.array([rot_axis(v / max(np.linalg.norm(v), 1e-12), np.array(np.linalg.norm(v))) @ Hi for v in rv])
    phis = phi_i + np.arange(-30, 30.1, 5.0)
    for span in (0.06, 0.09):
        g = np.arange(-span, span + 1e-9, 0.015)
        W = Wi + np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(-1, 3)
        W = W[(np.linalg.norm(W - SH, axis=1) < 0.975 * A.REACH) & (ndc(W)[1] <= 0.95)]
        E, valid = elbows(W, phis)
        W, E = W[valid], E[valid]
        N, el = neutral_frames(E, W)
        tw, fx, dv = st_wrist(np.einsum('npji,rjk->nprik', N, Hs))
        ok = ((np.abs(tw) <= EX_LIM['twist']) & (fx >= EX_LIM['flex'][0]) & (fx <= EX_LIM['flex'][1])
              & (dv >= EX_LIM['dev'][0]) & (dv <= EX_LIM['dev'][1]) & ((el >= 20) & (el <= 110))[..., None])
        t = np.linspace(0.25, 1.0, 6)
        up_pts = SH + (E[:, :, None, :] - SH) * t[None, None, :, None]
        fo_pts = E[:, :, None, :] + (W[:, None, None, :] - E[:, :, None, :]) * t[None, None, :, None]
        ok &= (np.minimum(body_clear(up_pts).min(-1), body_clear(fo_pts).min(-1)) >= 0.06)[..., None]
        grip = W[:, None, :] + np.einsum('rij,j->ri', Hs, grip_h)[None]
        bw = np.einsum('rij,j->ri', Hs, blade_h)
        smp = grip[:, :, None, :] + bw[None, :, None, :] * np.linspace(BUTT, TIP, 9)[None, None, :, None]
        ok &= (body_clear(smp).min(-1) >= 0.08)[:, None, :]
        cost = ((np.linalg.norm(W - Wi, axis=1) ** 2 * 400)[:, None, None] + ((phis - phi_i) ** 2 * 0.02)[None, :, None]
                + (np.degrees(np.linalg.norm(rv, axis=1)) ** 2 * 0.05)[None, None, :]
                + 0.02 * (np.maximum(0, dv - 25) ** 2 + np.maximum(0, np.abs(tw) - 55) ** 2 + np.maximum(0, fx - 25) ** 2))
        cost = np.where(ok, cost, np.inf)
        i = np.unravel_index(np.argmin(cost), cost.shape)
        if np.isfinite(cost[i]):
            n, k, r = i
            Hr = Hs[r]
            return dict(W=W[n].tolist(), E=E[n, k].tolist(), phi=float(phis[k]), H=Hr.tolist(), twist=float(tw[i]),
                        flex=float(fx[i]), dev=float(dv[i]), elbow=float(el[n, k]), wrist_decomposition='swing-twist',
                        reach=float(np.linalg.norm(W[n] - SH)), screen=[float(x) for x in ndc(W[n])[:2]],
                        blade=(Hr @ blade_h).tolist(), edge=(Hr @ edge_h).tolist(), grip=(W[n] + Hr @ grip_h).tolist())
    return None


if 'expath' in args:
    # SWORD POSE path to the 0-deg 'exact' forward: the same keys as the 'view' path up to nf75 (dial 0.75), then
    # in-limit waypoints nx* towards forward_exact, inserted by bisection until the sampled keyed interpolation keeps the
    # wrist inside the rig limits, the swivel continuous (< 4 deg per 1/20 key step), arm / katana clear of the body
    # proxies and the wrist pivot inside the top of the frame.  Endpoints (nf75, forward_exact) are unchanged.
    known = json.load(open(os.path.join(A.WORK, 'design.json')))['res']
    chain = [known['nf75'], known['forward_exact']]
    for _ in range(10):
        bad = next((i for i in range(len(chain) - 1) if not path_ok(keyed_path(chain[i:i + 2]))), None)
        if bad is None:
            break
        w = path_waypoint(chain[bad], chain[bad + 1])
        if w is None:
            raise SystemExit('expath: no in-limit waypoint between keys %d and %d' % (bad, bad + 1))
        chain.insert(bad + 1, w)
    else:
        raise SystemExit('expath: no stable path with 10 waypoints')
    for k, w in enumerate(chain[1:-1]):
        res['nx%d' % (k + 1)] = dict(w, name='nx%d' % (k + 1))
    rows = keyed_path(chain)
    print('expath nf75 -> %s -> forward_exact: twist %.1f..%.1f flex %.1f..%.1f dev %.1f..%.1f (swing-twist), elbow %.1f..%.1f, '
          'reach max %.3f, swivel %.0f..%.0f (max step %.1f deg per 1/20 key), clearance arm %.3f katana %.3f, wrist NDC z max %.2f' % (
              ', '.join('nx%d' % (k + 1) for k in range(len(chain) - 2)), min(r['tw'] for r in rows), max(r['tw'] for r in rows),
              min(r['fx'] for r in rows), max(r['fx'] for r in rows), min(r['dv'] for r in rows), max(r['dv'] for r in rows),
              min(r['el'] for r in rows), max(r['el'] for r in rows), max(r['reach'] for r in rows), min(r['phi'] for r in rows),
              max(r['phi'] for r in rows), float(np.abs((np.diff([r['phi'] for r in rows]) + 180) % 360 - 180).max()),
              min(r['ac'] for r in rows), min(r['bc'] for r in rows), max(r['hz'] for r in rows)))
    for c in chain:
        tw, fx, dv = (float(x) for x in st_wrist(neutral_frames(np.array([c['E']])[None], np.array([c['W']]))[0][0, 0].T @ np.array(c['H'])))
        print('   key W cam %s swivel %6.1f  twist %+6.1f flex %+6.1f dev %+6.1f (swing-twist)' % (
            (np.array(c['W']) - EYE).round(3), c['phi'], tw, fx, dv))

if 'write' in args:
    os.makedirs(A.WORK, exist_ok=True)
    path = os.path.join(A.WORK, 'design.json')
    if 'merge' in args and os.path.exists(path):             # recompute only the poses named on the command line
        res = dict(json.load(open(path))['res'], **res)
        for old in ('mid_nf', 'mid_rf', 'ne25', 'ne50', 'ne62', 'ne75'):     # superseded waypoint names
            res.pop(old, None)
    out = dict(res=res, blade_h=blade_h.tolist(), edge_h=edge_h.tolist(), grip_h=grip_h.tolist(), tip=TIP, butt=BUTT,
               v02=dict(H0=[list(r) for r in H0], H1=[list(r) for r in H1]),
               proxies=dict(head=[HEAD_C.tolist(), HEAD_R], torso=[TORSO_A.tolist(), TORSO_B.tolist(), TORSO_R],
                            neck=[NECK_A.tolist(), NECK_B.tolist(), NECK_R]))
    with open(os.path.join(A.WORK, 'design.json'), 'w') as f:
        json.dump(out, f, indent=1)
    print('wrote', os.path.join(A.WORK, 'design.json'))
