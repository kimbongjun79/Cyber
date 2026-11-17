"""Search the smallest change of the 'normal' hand target that puts the katana tip right of the screen centre.

  blender -b --factory-startup --disable-autoexec RArm_SwordRig_v01.blend --python tools/ra_tip_design.py -- [write X PIVOT ROLL]

Nothing is saved to a .blend.  Each candidate is a rigid rotation of the IK_Hand.R target (hand + katana together, grip
untouched) about a point that is fixed in the hand, tried through the IK_Hand.R pose matrix exactly as a user would:
  X      target tip x as a fraction of the frame width (tip height on screen kept)
  PIVOT  wrist    = the wrist pivot (Hand.R head): the arm bones do not move at all
         grip     = centroid of the rigid hand vertices: the hand stays where it is on screen, the wrist follows
  ROLL   extra turn (deg) about the pivot -> tip line (does not move the tip; trades wrist angles)
The rotation without ROLL is the shortest arc that takes the tip to its new screen position.
Without arguments the table of candidates is printed; `write X PIVOT ROLL` stores the chosen one in work/tip_design.json.
"""
import bpy, os, sys, json, math
import numpy as np
from mathutils import Matrix, Vector, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A
import ra_tip_lib as T

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
rig, pb = T.rig, T.pb
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
T.dials(*T.PRESETS['normal'])
T.reset_controls()
base = T.state(with_mesh=True)
M0 = (rig.matrix_world @ pb[A.IK_HAND].matrix).copy()
TIP0, EYE = Vector(base['tip']), Vector(T.cam.matrix_world.translation)
PIVOTS = {'wrist': Vector(base['wrist']), 'grip': Vector(base['hand_centroid'])}
px0 = T.screen_px(base['mesh'][T.HAND_RIGID])
print('base normal: tip screen x %.4f y %.4f depth %.3f m | guard %.4f %.4f | wrist %.4f %.4f | hand centroid %.4f %.4f' % (
    *base['tip_screen'], *base['guard_screen'][:2], *base['wrist_screen'][:2], *base['hand_centroid_screen'][:2]))
print('base wrist twist %+.2f flex %+.2f dev %+.2f, elbow flex %.2f swivel %.2f, gaps %.3f mm / %.3f deg' % (
    base['twist'], base['flex'], base['dev'], base['elbow_flex'], base['swivel'], base['ik_gap_mm'], base['turn_gap_deg']))
print('pivot grip (hand centroid) is %.1f mm from the wrist pivot; tip is %.1f mm from the wrist' % (
    (PIVOTS['grip'] - PIVOTS['wrist']).length * 1000, (TIP0 - PIVOTS['wrist']).length * 1000))


def ray(x, y):
    """world direction of the camera ray through screen fraction (x, y from the top); sensor fit VERTICAL."""
    tv = math.tan(T.cam.data.angle_y / 2)
    th = tv * T.scn.render.resolution_x / T.scn.render.resolution_y
    return (T.cam.matrix_world.to_3x3() @ Vector(((2 * x - 1) * th, (1 - 2 * y) * tv, -1.0))).normalized()


def target_matrix(x, y, pivot, roll):
    C = PIVOTS[pivot]
    r, d = (TIP0 - C).length, ray(x, y)
    # point on the camera ray at the tip's distance from the pivot (the one nearer the present tip)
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


def evaluate(x, y, pivot, roll):
    r = target_matrix(x, y, pivot, roll)
    if r is None:
        return None
    M1, turn = r
    pb[A.IK_HAND].matrix = rig.matrix_world.inverted() @ M1
    s = T.state(with_mesh=True)
    px = T.screen_px(s['mesh'][T.HAND_RIGID])
    d = np.linalg.norm(px - px0, axis=1)
    s.update(turn=turn, M1=M1, hand_px_mean=float(d.mean()), hand_px_max=float(d.max()),
             wrist_move_mm=(Vector(s['wrist']) - Vector(base['wrist'])).length * 1000,
             elbow_move_mm=(Vector(s['elbow']) - Vector(base['elbow'])).length * 1000,
             guard_px=float(np.hypot((s['guard_screen'][0] - base['guard_screen'][0]) * 1920, (s['guard_screen'][1] - base['guard_screen'][1]) * 1080)))
    T.reset_controls()
    return s


def row(x, y, pivot, roll, col=False):
    s = evaluate(x, y, pivot, roll)
    if s is None:
        print('  x %.3f %-5s roll %+5.1f: unreachable' % (x, pivot, roll))
        return None
    c = collisions_at(s['M1']) if col else None
    print('  x %.3f y %.3f %-5s roll %+5.1f: turn %5.2f deg | tip %.4f %.4f | twist %+6.2f flex %+6.2f dev %+6.2f (d %+5.2f %+5.2f %+5.2f) '
          '| gap %.2f mm %.2f deg | wrist %4.1f mm elbow %4.1f mm swivel %+.2f | hand px mean %5.1f max %5.1f guard %5.1f%s' % (
              x, y, pivot, roll, s['turn'], *s['tip_screen'][:2], s['twist'], s['flex'], s['dev'], s['twist'] - base['twist'],
              s['flex'] - base['flex'], s['dev'] - base['dev'], s['ik_gap_mm'], s['turn_gap_deg'], s['wrist_move_mm'], s['elbow_move_mm'],
              s['swivel'] - base['swivel'], s['hand_px_mean'], s['hand_px_max'], s['guard_px'],
              '' if c is None else ' | hits self %d arm-hand %d mesh-katana %d, arm-katana min %.0f mm' % (
                  c['self_all'], c['arm_vs_hand'], c['mesh_vs_sword'], c['min_arm_to_sword_mm'])))
    return s


def collisions_at(M1):
    pb[A.IK_HAND].matrix = rig.matrix_world.inverted() @ M1
    T.update()
    c = T.collisions()
    T.reset_controls()
    return c


y0 = base['tip_screen'][1]
if not ARGS:
    print('=== tip height kept (y %.4f), no roll' % y0)
    for pivot in ('wrist', 'grip'):
        for x in (0.50, 0.53, 0.54, 0.55, 0.56):
            row(x, y0, pivot, 0.0, col=True)
    print('=== roll about the pivot -> tip line at x 0.545 (tip does not move)')
    for pivot in ('wrist', 'grip'):
        for roll in (-20, -15, -10, -5, 0, 5, 10, 15, 20):
            row(0.545, y0, pivot, float(roll))
    print('=== tip height varied at x 0.545, no roll (smaller y = higher on screen)')
    for pivot in ('wrist', 'grip'):
        for dy in (-0.03, -0.015, 0.0, 0.02, 0.04, 0.06):
            row(0.545, y0 + dy, pivot, 0.0)
elif ARGS[0] == 'write':
    x, pivot, roll = float(ARGS[1]), ARGS[2], float(ARGS[3])
    s = row(x, y0, pivot, roll, col=True)
    out = dict(source=os.path.basename(bpy.data.filepath), source_sha256=T.sha(bpy.data.filepath), target_tip_x=x, tip_y_kept=y0,
               pivot=pivot, pivot_world=list(PIVOTS[pivot]), roll_deg=roll, turn_deg=s['turn'],
               base_target=[list(r) for r in M0], new_target=[list(r) for r in s['M1']],
               base_tip_screen=base['tip_screen'], new_tip_screen=s['tip_screen'],
               base_wrist=(base['twist'], base['flex'], base['dev']), new_wrist=(s['twist'], s['flex'], s['dev']))
    with open(os.path.join(A.WORK, 'tip_design.json'), 'w') as f:
        json.dump(out, f, indent=1)
    print('wrote', os.path.join(A.WORK, 'tip_design.json'))
