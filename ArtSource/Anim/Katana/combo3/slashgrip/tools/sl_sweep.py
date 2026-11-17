"""SLASH GRIP dial sweep 0 -> 1 on a file that has the dial (read-only, never saves).

  blender -b --factory-startup --disable-autoexec FILE.blend --python slashgrip/tools/sl_sweep.py -- OUT.json [STEP] [FRAME]

At scene frame FRAME (default 0 = the normal pose; the dial key of the pose action is muted in memory so the dial can be set freely)
the dial goes 0, STEP, 2 STEP, .. 1 (default 0.02 = 51 states) and back to 0.  Per state: hand / katana and arm / katana triangle
intersections, hand self intersections, two-sided gap of every phalanx and of the palm to the katana (negative = overlap), guard
clearance, finger spacing, contact area within 0.5 mm, katana in the hand (angle of the handle and of the blade chord to the finger
axis, guard position).  Returning to 0 must reproduce the first state exactly.
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, json, math
import numpy as np
from mathutils import Vector
import sl_lib as S
import sl_meas as M
L, T = S.L, S.T
rig, pb = S.rig, S.pb

args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
STEP = float(args[1]) if len(args) > 1 else 0.02
FRAME = int(args[2]) if len(args) > 2 else 0
scn = bpy.context.scene
scn.frame_set(FRAME)
if rig.animation_data and rig.animation_data.action:
    for fc in S.fcurves_of(rig.animation_data.action):
        if S.DIAL_SLASH in fc.data_path:
            fc.mute = True
dial = rig.constraints[S.DIAL_SLASH]
fr = M.Frame()
n = int(round(1.0 / STEP))
rows = []
Y = Vector((0, 1, 0))
first = None
for i in list(range(n + 1)) + [0]:
    s = i * STEP
    dial.eval_time = s
    fr.eval()
    r = fr.report(area=True)
    Mh = rig.matrix_world @ pb['Hand.R'].matrix
    sih = Mh.inverted() @ S.sword.matrix_world
    K = (sih.to_3x3() @ Vector((0, 0, 1))).normalized()
    C = (sih.to_3x3() @ (L.TIP_L - L.GUARD_L)).normalized()
    r.update(dial=s, handle_vs_finger_axis_deg=math.degrees(K.angle(Y)), chord_vs_finger_axis_deg=math.degrees(C.angle(Y)),
             handle_out_of_palm_plane_deg=math.degrees(math.asin(max(-1, min(1, K.z)))),
             guard_in_hand_mm=[round(x * 1000, 2) for x in (sih @ L.GUARD_L)], grip_centre_in_hand_mm=[round(x * 1000, 2) for x in (sih @ S.PIVOT)],
             pommel_in_hand_mm=[round(x * 1000, 2) for x in (sih @ L.POMMEL_L)],
             shape_keys={k.name: round(k.value, 4) for k in S.ob.data.shape_keys.key_blocks[1:]})
    if first is None:
        first = fr.co.copy()
    rows.append(r)
    ph = r['phalanx_mm']
    print('SLS dial %.2f | hand-katana tri %d arm-katana tri %d self %d | min sd h->k %.3f k->h %.3f mm palm %.3f guard %.2f | handle/finger %.1f deg | gaps max %.2f (%s) min %.3f | area %.0f mm2' % (
        s, r['hand_vs_katana_tri_pairs'], r['arm_vs_katana_tri_pairs'], r['self_tri_pairs'], r['min_sd_hand_to_katana_mm'], r['min_sd_katana_to_hand_mm'], r['palm_mm'], r['guard_min_mm'],
        r['handle_vs_finger_axis_deg'], max(ph.values()), max(ph, key=ph.get), min(ph.values()), r['contact_area_total_mm2']))
    sys.stdout.flush()
ret = float(np.abs(fr.co - first).max())
sw = rows[:-1]
summ = dict(file=bpy.data.filepath, frame=FRAME, step=STEP, states=len(sw),
            hand_vs_katana_tri_pairs_max=max(r['hand_vs_katana_tri_pairs'] for r in sw), states_with_hand_katana_hits=[r['dial'] for r in sw if r['hand_vs_katana_tri_pairs']],
            arm_vs_katana_tri_pairs_max=max(r['arm_vs_katana_tri_pairs'] for r in sw), states_with_arm_katana_hits=[r['dial'] for r in sw if r['arm_vs_katana_tri_pairs']],
            self_tri_pairs_max=max(r['self_tri_pairs'] for r in sw), states_with_self_hits=[r['dial'] for r in sw if r['self_tri_pairs']],
            min_sd_hand_to_katana_mm=min(r['min_sd_hand_to_katana_mm'] for r in sw), min_sd_katana_to_hand_mm=min(r['min_sd_katana_to_hand_mm'] for r in sw),
            guard_min_mm=min(r['guard_min_mm'] for r in sw), return_to_zero_max_m=ret)
print('SLS summary', json.dumps(summ))
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(dict(summary=summ, rows=rows), f, indent=1)
print('SLS_DONE dirty=%s (nothing saved)' % bpy.data.is_dirty)
