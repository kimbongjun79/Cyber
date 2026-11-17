"""Search a change of the 'normal' hand target that lowers the katana tip in the FP frame by aiming the blade further forward.

  blender -b --factory-startup --disable-autoexec RArm_SwordRig_v02.blend --python tools/ra_fwd_design.py -- [write X Y PIVOT ROLL DSWIVEL]

Nothing is saved to a .blend.  Same method as ra_tip_design.py, on v02: each candidate is a rigid rotation of the
IK_Hand.R target (hand + katana together, grip untouched) about a point that is fixed in the hand, tried through the
IK_Hand.R pose matrix exactly as a user would:
  X, Y   target tip position as fractions of the FP frame (x from the left, y from the top)
  PIVOT  wrist = the wrist pivot (Hand.R head): the arm bones do not move at all
         grip  = centroid of the rigid hand vertices: the hand stays where it is on screen, the wrist follows
  ROLL   extra turn (deg) about the pivot -> tip line (does not move the tip; trades wrist angles)
  DSWIVEL  change of the elbow swivel (deg): IK_ElbowPole.R turned about the shoulder -> wrist line.  The wrist pivot and
         the hand stay; the elbow rises, so the forearm itself tips forward-down and carries part of the blade's turn
The rotation without ROLL is the shortest arc that takes the tip to the new camera ray; of the two points of that ray
at the tip's distance from the pivot the one nearer the present tip is used (the far one: the tip moves away from the eye).
World directions (ra_fwd_lib): +Y forward, +Z up.  'elev' = blade axis above the horizontal plane, 'side' = blade axis
above world forward as seen in a side view (YZ plane), 'fwd' = forward component of the unit blade axis.
Without arguments the tables are printed; `write X Y PIVOT ROLL DSWIVEL` stores the chosen one in work/fwd_tip_design.json.
"""
import bpy, os, sys, json, math
import numpy as np
from mathutils import Matrix, Vector, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A
import ra_tip_lib as T
import ra_fwd_lib as F

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
src = os.path.abspath(bpy.data.filepath)
if os.path.normcase(src) != os.path.normcase(os.path.abspath(F.V02_BLEND)):
    raise SystemExit('open the approved baseline ' + F.V02_BLEND)
rig, pb = T.rig, T.pb
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
T.dials(*T.PRESETS['normal'])
T.reset_controls()
base = T.state(with_mesh=True)
bf = F.blade_facts(base)
M0 = (rig.matrix_world @ pb[A.IK_HAND].matrix).copy()
TIP0, EYE = Vector(base['tip']), Vector(T.cam.matrix_world.translation)
PIVOTS = {'wrist': Vector(base['wrist']), 'grip': Vector(base['hand_centroid'])}
px0 = T.screen_px(base['mesh'][T.HAND_RIGID])
print('base normal (v02): tip screen x %.4f y %.4f depth %.3f m | guard %.4f %.4f | wrist %.4f %.4f | hand centroid %.4f %.4f' % (
    *base['tip_screen'], *base['guard_screen'][:2], *base['wrist_screen'][:2], *base['hand_centroid_screen'][:2]))
print('base wrist twist %+.2f flex %+.2f dev %+.2f, elbow flex %.2f swivel %.2f, gaps %.3f mm / %.3f deg' % (
    base['twist'], base['flex'], base['dev'], base['elbow_flex'], base['swivel'], base['ik_gap_mm'], base['turn_gap_deg']))
print('base blade axis (right, forward, up) %+.4f %+.4f %+.4f | elevation %.2f deg, side-view angle above forward %.2f deg, heading %+.2f deg '
      '| tip is %.1f mm forward of / %.1f mm above the wrist, %.1f mm from it' % (
          bf['axis_right'], bf['axis_forward'], bf['axis_up'], bf['axis_elevation_deg'], bf['axis_side_deg'], bf['axis_heading_deg'],
          bf['tip_forward_of_wrist_mm'], bf['tip_above_wrist_mm'], (TIP0 - PIVOTS['wrist']).length * 1000))
print('world points: shoulder %s elbow %s wrist %s guard %s tip %s' % tuple(
    tuple(round(x, 4) for x in base[k]) for k in ('shoulder', 'elbow', 'wrist', 'guard', 'tip')))
c0 = T.collisions()
print('base hits self %d arm-hand %d mesh-katana %d, arm-katana min %.1f mm, hand-katana min %.3f mm' % (
    c0['self_all'], c0['arm_vs_hand'], c0['mesh_vs_sword'], c0['min_arm_to_sword_mm'], c0['min_hand_to_sword_mm']))


def ray(x, y):
    """world direction of the camera ray through screen fraction (x, y from the top); sensor fit VERTICAL."""
    tv = math.tan(T.cam.data.angle_y / 2)
    th = tv * T.scn.render.resolution_x / T.scn.render.resolution_y
    return (T.cam.matrix_world.to_3x3() @ Vector(((2 * x - 1) * th, (1 - 2 * y) * tv, -1.0))).normalized()


def target_matrix(x, y, pivot, roll):
    C = PIVOTS[pivot]
    r, d = (TIP0 - C).length, ray(x, y)
    oc = EYE - C
    b, c = oc.dot(d), oc.dot(oc) - r * r
    disc = b * b - c
    if disc < 0:
        return None
    T1 = min((EYE + d * t for t in (-b + math.sqrt(disc), -b - math.sqrt(disc)) if t > 0), key=lambda P: (P - TIP0).length)
    q = (TIP0 - C).rotation_difference(T1 - C)
    q = Quaternion((T1 - C).normalized(), math.radians(roll)) @ q
    R = Matrix.Translation(C) @ q.to_matrix().to_4x4() @ Matrix.Translation(-C)
    return R @ M0, math.degrees(q.angle)


def turn_pole(dsw):
    """turn IK_ElbowPole.R about the shoulder -> wrist-target line so the elbow swivel (T.swivel) changes by `dsw` degrees."""
    S, W, P = Vector(pb[A.UPPER].head), Vector(pb[A.IK_HAND].head), Vector(pb[A.IK_POLE].head)
    a = (W - S).normalized()
    d0 = (Vector((0, 0, -1)) - a * (-a.z)).normalized()
    l0 = d0.cross(a)
    if l0.x < 0:
        l0 = -l0
    P1 = S + Quaternion(d0.cross(l0), math.radians(dsw)) @ (P - S)
    pb[A.IK_POLE].matrix = Matrix.Translation(rig.matrix_world.inverted() @ P1) @ rig.data.bones[A.IK_POLE].matrix_local.to_3x3().to_4x4()
    T.update()
    return P1


def evaluate(x, y, pivot, roll, dsw=0.0, col=False):
    r = target_matrix(x, y, pivot, roll)
    if r is None:
        return None
    M1, turn = r
    pb[A.IK_HAND].matrix = rig.matrix_world.inverted() @ M1
    T.update()
    P1 = turn_pole(dsw) if dsw else Vector(base['pole'])
    s = T.state(with_mesh=True)
    px = T.screen_px(s['mesh'][T.HAND_RIGID])
    d = np.linalg.norm(px - px0, axis=1)
    fore0 = (Vector(base['wrist']) - Vector(base['elbow'])).normalized()
    fore1 = (Vector(s['wrist']) - Vector(s['elbow'])).normalized()
    s.update(turn=turn, M1=M1, P1=P1, hand_px_mean=float(d.mean()), hand_px_max=float(d.max()), facts=F.blade_facts(s),
             wrist_move_mm=(Vector(s['wrist']) - Vector(base['wrist'])).length * 1000,
             elbow_move_mm=(Vector(s['elbow']) - Vector(base['elbow'])).length * 1000,
             elbow_up_mm=(s['elbow'][2] - base['elbow'][2]) * 1000,
             fore_elev=(math.degrees(math.asin(fore0.z)), math.degrees(math.asin(fore1.z))), fore_turn=math.degrees(fore0.angle(fore1)),
             elbow_px=(s['elbow_screen'][0] * 1920, s['elbow_screen'][1] * 1080),
             guard_px=float(np.hypot((s['guard_screen'][0] - base['guard_screen'][0]) * 1920, (s['guard_screen'][1] - base['guard_screen'][1]) * 1080)),
             col=T.collisions() if col else None)
    T.reset_controls()
    return s


def row(x, y, pivot, roll, dsw=0.0, col=False):
    s = evaluate(x, y, pivot, roll, dsw, col)
    if s is None:
        print('  x %.3f y %.3f %-5s roll %+5.1f swivel %+5.1f: unreachable' % (x, y, pivot, roll, dsw))
        return None
    f, c = s['facts'], s['col']
    print('  x %.3f y %.3f %-5s roll %+5.1f swivel %+5.1f: turn %5.2f | tip %.4f %.4f | blade fwd %+.4f (d %+.4f) elev %5.2f (d %+6.2f) side %5.2f (d %+6.2f) '
          '| twist %+6.2f flex %+6.2f dev %+6.2f (d %+5.2f %+5.2f %+5.2f)%s | gap %.2f mm %.2f deg | wrist %4.1f mm elbow %4.1f mm (up %+5.1f) '
          'swivel %.2f (d %+.2f) forearm elev %+.2f -> %+.2f (turn %.2f) | hand px mean %5.1f max %5.1f guard %5.1f | tip fwd %+.0f mm up %+.0f mm%s' % (
              x, y, pivot, roll, dsw, s['turn'], *s['tip_screen'][:2], f['axis_forward'], f['axis_forward'] - bf['axis_forward'],
              f['axis_elevation_deg'], f['axis_elevation_deg'] - bf['axis_elevation_deg'], f['axis_side_deg'], f['axis_side_deg'] - bf['axis_side_deg'],
              s['twist'], s['flex'], s['dev'], s['twist'] - base['twist'], s['flex'] - base['flex'], s['dev'] - base['dev'],
              '' if T.limits_ok(s, 3.0) else (' LIMIT<3' if T.limits_ok(s) else ' OUTSIDE'),
              s['ik_gap_mm'], s['turn_gap_deg'], s['wrist_move_mm'], s['elbow_move_mm'], s['elbow_up_mm'], s['swivel'], s['swivel'] - base['swivel'],
              *s['fore_elev'], s['fore_turn'], s['hand_px_mean'], s['hand_px_max'], s['guard_px'],
              (s['tip'][1] - base['tip'][1]) * 1000, (s['tip'][2] - base['tip'][2]) * 1000,
              '' if c is None else ' | hits self %d arm-hand %d mesh-katana %d, arm-katana min %.0f mm, hand-katana min %.3f mm' % (
                  c['self_all'], c['arm_vs_hand'], c['mesh_vs_sword'], c['min_arm_to_sword_mm'], c['min_hand_to_sword_mm'])))
    return s


x0, y0 = base['tip_screen'][:2]
if not ARGS:
    YS = (0.08, 0.10, 0.12, 0.14, 0.16, 0.18, 0.20, 0.24)
    for pivot in ('wrist', 'grip'):
        print('=== tip lowered at x 0.54, pivot %s, no roll, elbow as in v02 (LIMIT<3 = inside the rig limits with less than 3 deg to spare)' % pivot)
        for y in YS:
            row(0.54, y, pivot, 0.0, col=True)
    for y in (0.12, 0.16, 0.20):
        print('=== roll about the wrist -> tip line at x 0.54 y %.2f, elbow as in v02 (tip does not move)' % y)
        for roll in (-30, -20, -10, -5, 0, 5, 10, 20, 30):
            row(0.54, y, 'wrist', float(roll))
    for y in (0.10, 0.12, 0.14, 0.16, 0.18, 0.20, 0.24):
        print('=== elbow swivel raised (pole turned about the shoulder -> wrist line) at x 0.54 y %.2f, pivot wrist, no roll' % y)
        for dsw in (0, 4, 8, 12, 16, 20, 24, 28):
            row(0.54, y, 'wrist', 0.0, float(dsw), col=True)
elif ARGS[0] == 'grid':
    # compact wrist-angle table over elbow swivel x roll for some tip heights (pivot wrist): `grid Y [Y ...]`
    for y in (float(a) for a in ARGS[1:]):
        print('=== x 0.54 y %.3f, pivot wrist: rows = swivel change, columns = roll; twist/flex/dev (IK turn gap deg) [hand px mean]' % y)
        rolls = (-25, -20, -15, -10, -5, 0, 5)
        print('  swivel  side' + ''.join('%32s' % ('roll %+d' % r) for r in rolls))
        for dsw in (0, 4, 6, 8, 10, 12, 14, 16, 20):
            cells, side = [], 0.0
            for roll in rolls:
                s = evaluate(0.54, y, 'wrist', float(roll), float(dsw))
                side = s['facts']['axis_side_deg'] - bf['axis_side_deg']
                cells.append('%5.1f/%+5.1f/%4.1f (%4.2f) [%4.1f]%s' % (s['twist'], s['flex'], s['dev'], s['turn_gap_deg'], s['hand_px_mean'],
                                                                     ' ' if s['turn_gap_deg'] < 0.005 else '!'))
            print('  %+5.1f  %+5.2f  ' % (dsw, side) + '  '.join(cells))
elif ARGS[0] == 'scan':
    # roll scan for one target: `scan X Y PIVOT DSWIVEL ROLL0 ROLL1 STEP`
    x, y, pivot, dsw = float(ARGS[1]), float(ARGS[2]), ARGS[3], float(ARGS[4])
    r0, r1, st = (float(a) for a in ARGS[5:8])
    r = r0
    while r <= r1 + 1e-9:
        row(x, y, pivot, r, dsw, col=True)
        r += st
elif ARGS[0] == 'write':
    x, y, pivot, roll, dsw = float(ARGS[1]), float(ARGS[2]), ARGS[3], float(ARGS[4]), float(ARGS[5])
    s = row(x, y, pivot, roll, dsw, col=True)
    out = dict(source=os.path.basename(src), source_sha256=T.sha(src), target_tip_x=x, target_tip_y=y,
               pivot=pivot, pivot_world=list(PIVOTS[pivot]), roll_deg=roll, swivel_change_deg=dsw, turn_deg=s['turn'],
               base_target=[list(r) for r in M0], new_target=[list(r) for r in s['M1']], base_pole=base['pole'], new_pole=list(s['P1']),
               base_tip_screen=base['tip_screen'], new_tip_screen=s['tip_screen'],
               base_wrist=(base['twist'], base['flex'], base['dev']), new_wrist=(s['twist'], s['flex'], s['dev']),
               base_swivel=base['swivel'], new_swivel=s['swivel'], base_elbow=base['elbow'], new_elbow=s['elbow'],
               base_blade=bf, new_blade=s['facts'])
    with open(F.DESIGN, 'w') as f:
        json.dump(out, f, indent=1)
    print('wrote', F.DESIGN)
