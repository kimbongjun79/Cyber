"""P10 (end of hit 2): which way can the cutting edge face when the blade lies where the reference has it?  Read-only, never saves.

  blender -b --factory-startup --disable-autoexec slashgrip/work/BASE.blend --python slashgrip/tools/sl_p10_scan.py -- OUT.json [DIAL]

The katana is put exactly where the re-read reference wants it: guard on screen at the read position, blade chord along the read 3D
direction.  What is left free is scanned: the roll of the katana about its chord (= which way the edge / the flat faces, every 10 deg),
the guard depth (0.30 .. 0.60 m), the elbow swivel (every 15 deg) and the dial.  For every roll the scan keeps the arm that follows the
requested hand best: 'turn gap' = angle the wrist limits (forearm rotation +-80, flexion -60..+70, deviation -20..+35) cannot follow,
'reach gap' = distance the arm cannot reach.  A roll is reachable when both are ~0.
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, json, math
import numpy as np
from mathutils import Vector, Matrix
import sl_lib as S
L, A, T, V = S.L, S.A, S.T, S.V
rig, pb = S.rig, S.pb

args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
DIALS = [float(x) for x in (args[1].split(',') if len(args) > 1 else ['1.0', '0.0'])]
ref = json.load(open(S.REF3, encoding='utf-8'))
P = [p for p in ref['poses'] if p['id'] == 'P10'][0]
rig.animation_data.action = None
dial = rig.constraints[S.DIAL_SLASH]
c = Vector(P['dir']).normalized()
gx, gy = P['guard'][:2]
want_edge = P['edge_scr'][0]


def katana_matrix(d, roll):
    """katana world matrix with the chord guard->tip along c, the guard at the read screen point and depth d, edge rolled by `roll`
    about the chord (0 = edge as far up as possible)."""
    chord_l = (L.TIP_L - L.GUARD_L).normalized()
    r = c.cross(Vector((0, 0, 1))).normalized()
    u = r.cross(c)
    e = u * math.cos(roll) + r * math.sin(roll)                     # wanted edge direction (perpendicular to the chord)
    # katana-local frame: chord_l, edge (-Y made perpendicular to the chord), third
    el = Vector((0, -1, 0)) - chord_l * Vector((0, -1, 0)).dot(chord_l)
    el.normalize()
    Bl = Matrix((chord_l, el, chord_l.cross(el))).transposed()
    Bw = Matrix((c, e, c.cross(e))).transposed()
    R = Bw @ Bl.inverted()
    G = L.EYE + L.ray(gx, gy) * d
    return Matrix.Translation(G - R @ L.GUARD_L) @ R.to_4x4()


rows = []
for dv in DIALS:
    dial.eval_time = dv
    L.update()
    sih = ((rig.matrix_world @ pb['Hand.R'].matrix).inverted() @ S.sword.matrix_world).copy()
    for roll_deg in range(0, 360, 10):
        best = None
        for d in np.arange(0.30, 0.61, 0.05):
            Ms = katana_matrix(float(d), math.radians(roll_deg))
            for sw in range(-180, 180, 15):
                L.apply(Ms @ sih.inverted(), math.radians(sw))
                m = V.measure()
                score = m['turn_deg'] + 0.5 * m['gap_mm']
                if best is None or score < best[0]:
                    ea = V.edge_scr_angle(m)
                    best = (score, dict(dial=dv, roll=roll_deg, depth=float(d), swivel_req=sw, turn_gap_deg=m['turn_deg'], reach_gap_mm=m['gap_mm'],
                                        twist=m['ang']['twist'], flex=m['ang']['flex'], dev=m['ang']['dev'], elbow=m['ang']['elbow'], swivel=m['swivel'],
                                        edge_screen_angle_requested=None, flat_visibility=V.flat_visibility(m),
                                        edge_world_reached=S.vec(m['edge']), chord_reached=S.vec(m['chord'])))
                    # the edge direction that was ASKED for (before the limits), as a screen angle
                    mid = Ms @ (L.GUARD_L + (L.TIP_L - L.GUARD_L) * 0.4)
                    e_w = (Ms.to_3x3() @ Vector((0, -1, 0))).normalized()
                    a, b = L.scr(mid), L.scr(mid + e_w * 0.02)
                    best[1]['edge_screen_angle_requested'] = V.scr_angle(a, b) if a and b else None
                    best[1]['edge_world_requested'] = S.vec(e_w)
        r = best[1]
        r['edge_side_error_deg'] = None if r['edge_screen_angle_requested'] is None else V.ang_diff(r['edge_screen_angle_requested'], want_edge)
        rows.append(r)
        print('SLQ dial %.1f roll %3d: asked edge on screen %s (reference %+.0f, error %s) | best arm: turn gap %5.1f deg reach gap %5.1f mm | tw %+5.0f fx %+5.0f dv %+5.0f el %4.0f sw %+5.0f depth %.2f' % (
            dv, roll_deg, None if r['edge_screen_angle_requested'] is None else '%+.0f' % r['edge_screen_angle_requested'], want_edge,
            None if r['edge_side_error_deg'] is None else '%+.0f' % r['edge_side_error_deg'], r['turn_gap_deg'], r['reach_gap_mm'], r['twist'], r['flex'], r['dev'], r['elbow'], r['swivel'], r['depth']))
        sys.stdout.flush()
summ = {}
for dv in DIALS:
    rr = [r for r in rows if r['dial'] == dv]
    ok = [r for r in rr if r['turn_gap_deg'] < 1.0 and r['reach_gap_mm'] < 1.0]
    wanted = min(rr, key=lambda r: abs(r['edge_side_error_deg']) if r['edge_side_error_deg'] is not None else 999)
    summ['dial_%.1f' % dv] = dict(reachable_rolls=[r['roll'] for r in ok], reachable_edge_side_errors=[round(r['edge_side_error_deg']) for r in ok if r['edge_side_error_deg'] is not None],
                                  smallest_reachable_edge_side_error=(min((abs(r['edge_side_error_deg']) for r in ok if r['edge_side_error_deg'] is not None), default=None)),
                                  at_reference_edge_side=dict(roll=wanted['roll'], turn_gap_deg=wanted['turn_gap_deg'], reach_gap_mm=wanted['reach_gap_mm'], twist=wanted['twist'], flex=wanted['flex'], dev=wanted['dev']))
    print('SLQ summary dial %.1f:' % dv, json.dumps(summ['dial_%.1f' % dv]))
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(dict(pose='P10', chord_dir=list(c), guard=[gx, gy], reference_edge_screen_angle=want_edge, summary=summ, rows=rows), f, indent=1)
print('SLQ_DONE dirty=%s (nothing saved)' % bpy.data.is_dirty)
