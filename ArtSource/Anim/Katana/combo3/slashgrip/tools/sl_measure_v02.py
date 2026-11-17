"""Step 1: measure the approved grip as it is in Combo3_keyposes_v02.blend (read-only, never saves).

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v02.blend --python slashgrip/tools/sl_measure_v02.py

Writes slashgrip/evidence/SL_v02_grip_geometry.json and prints the same numbers.
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math, json, time
import numpy as np
from mathutils import Vector, Matrix
import sl_lib as S
L, A, T, V = S.L, S.A, S.T, S.V
pb, rig = S.pb, S.rig
scn = bpy.context.scene
out = {}
deg = math.degrees

# ---------------------------------------------------------------- katana profile (katana space)
sw = S.SW
prof = []
for z0 in np.arange(-0.19, 0.075, 0.01):
    m = sw[np.abs(sw[:, 2] - z0) < 0.005]
    if len(m):
        prof.append(dict(z_mm=round(float(z0) * 1000, 1), x_half_mm=round(float(np.abs(m[:, 0]).max()) * 1000, 2), y_min_mm=round(float(m[:, 1].min()) * 1000, 2),
                         y_max_mm=round(float(m[:, 1].max()) * 1000, 2)))
out['katana_profile'] = prof
out['katana'] = dict(tip_local=S.vec(L.TIP_L), guard_local=S.vec(L.GUARD_L), pommel_local=S.vec(L.POMMEL_L), chord_len=L.CHORD_LEN, pivot_local=S.vec(S.PIVOT),
                     chord_vs_handle_axis_deg=deg((L.TIP_L - L.GUARD_L).angle(Vector((0, 0, 1)))),
                     sd_axis_check_mm=[round(S.sd_katana((0, 0, z)) * 1000, 2) for z in (-0.15, -0.05, 0.0, 0.03, 0.06, 0.3)])
print('SLM katana', json.dumps(out['katana']))
for p in prof:
    print('SLM   profile', p)

# ---------------------------------------------------------------- grip geometry in the hand frame (normal pose, frame 0)
scn.frame_set(0)
S.update()
Mh = (rig.matrix_world @ pb['Hand.R'].matrix).copy()
SIH = Mh.inverted() @ S.sword.matrix_world
print('SLM SIH vs lib', max(abs(SIH[i][j] - S.SIH0[i][j]) for i in range(4) for j in range(4)))
Kh = (SIH.to_3x3() @ Vector((0, 0, 1))).normalized()          # handle axis in the hand frame
Eh = (SIH.to_3x3() @ Vector((0, -1, 0))).normalized()         # cutting edge direction
Fh = (SIH.to_3x3() @ Vector((1, 0, 0))).normalized()          # flat normal
Ch = (SIH.to_3x3() @ (L.TIP_L - L.GUARD_L)).normalized()      # chord guard -> tip
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
out['grip_in_hand'] = dict(handle_axis=S.vec(Kh), edge=S.vec(Eh), flat_normal=S.vec(Fh), chord=S.vec(Ch),
                           handle_vs_finger_axis_deg=deg(Kh.angle(Y)), chord_vs_finger_axis_deg=deg(Ch.angle(Y)),
                           handle_in_palm_plane_from_finger_axis_deg=deg(math.atan2(Kh.x, Kh.y)), handle_out_of_palm_plane_deg=deg(math.asin(Kh.z)),
                           chord_in_palm_plane_from_finger_axis_deg=deg(math.atan2(Ch.x, Ch.y)), chord_out_of_palm_plane_deg=deg(math.asin(Ch.z)),
                           flat_normal_vs_palm_normal_deg=deg(Fh.angle(Z)), edge_vs_finger_axis_deg=deg(Eh.angle(Y)),
                           grip_centre_in_hand_mm=[round(x * 1000, 2) for x in (SIH @ S.PIVOT)], guard_in_hand_mm=[round(x * 1000, 2) for x in (SIH @ L.GUARD_L)],
                           pommel_in_hand_mm=[round(x * 1000, 2) for x in (SIH @ L.POMMEL_L)])
print('SLM grip_in_hand', json.dumps(out['grip_in_hand']))
# joints of the hand in Hand.R space (evaluated, GRIP CLOSE 1) and at rest
Mh_i = Mh.inverted()
joints, rest = {}, {}
Mrest_i = rig.data.bones['Hand.R'].matrix_local.inverted()
for b in S.FINGER_BONES:
    joints[b] = [round(x * 1000, 2) for x in (Mh_i @ (rig.matrix_world @ pb[b].head))]
    rest[b] = dict(head_mm=[round(x * 1000, 2) for x in (Mrest_i @ rig.data.bones[b].head_local)], tail_mm=[round(x * 1000, 2) for x in (Mrest_i @ rig.data.bones[b].tail_local)],
                   length_mm=round(rig.data.bones[b].length * 1000, 2), rotation_mode=pb[b].rotation_mode)
out['joints_in_hand_mm_close1'] = joints
out['finger_bones_rest'] = rest
for b in S.FINGER_BONES:
    print('SLM   bone %-16s rest head %s len %.1f mode %s | close1 head %s' % (b, rest[b]['head_mm'], rest[b]['length_mm'], rest[b]['rotation_mode'], joints[b]))
# where the handle axis passes each finger: the point of the axis nearest to the MCP joint, as katana z and as distance
Si = SIH.inverted()
cross = {}
for f, bones in S.FINGERS.items():
    k = Si @ (Vector(joints[bones[0]]) / 1000.0)
    cross[f] = dict(katana_z_of_joint_mm=round(k.z * 1000, 1), joint_to_axis_mm=round(math.hypot(k.x, k.y) * 1000, 1), joint_in_katana_mm=[round(x * 1000, 1) for x in k])
out['first_joint_vs_handle'] = cross
print('SLM first joint vs handle', json.dumps(cross))

# ---------------------------------------------------------------- clearances in the approved grip
co = S.eval_world()
ck = S.to_katana(co)
t0 = time.time()
sdv = np.full(S.N_V, 0.05)
hv = np.nonzero(S.HAND_V)[0]
sdv[hv] = S.sd_many(ck[hv])
print('SLM sd of %d hand verts: %.2f s' % (len(hv), time.time() - t0))
gd = S.guard_dist(ck[hv])
seg = {}
for b in ['Hand.R'] + S.FINGER_BONES:
    i = S.IDX[b]
    j = i[S.HAND_V[i]]
    seg[b] = dict(min_sd_mm=round(float(sdv[j].min()) * 1000, 3), n_within_0p5mm=int((sdv[j] < 0.0005).sum()), n_verts=len(j),
                  min_to_guard_mm=round(float(S.guard_dist(ck[j]).min()) * 1000, 2))
out['segment_clearance'] = seg
for b, v in seg.items():
    print('SLM   seg %-16s %s' % (b, v))
ho = S.hand_sword_overlaps(ck)
so = S.self_overlaps(co)
out['intersections'] = dict(mesh_vs_sword=len(ho), self=len(so))
k = T.collisions()
out['T_collisions'] = k
print('SLM intersections', out['intersections'], k)
# contact area within 0.5 mm (same sampling as fg_lib)
BARY = [(a / 6, b / 6, 1 - (a + b) / 6) for a in range(7) for b in range(7 - a)]
area = {}
for t, g in zip(S.TRIS, S.TRI_GROUP):
    if not all(S.HAND_V[i] for i in t) or min(sdv[t[0]], sdv[t[1]], sdv[t[2]]) > 0.004:
        continue
    a, b, c = (ck[i] for i in t)
    hits = sum(1 for w in BARY if S.sd_katana(a * w[0] + b * w[1] + c * w[2]) <= 0.0005)
    if hits:
        area[S.region_of(g)] = area.get(S.region_of(g), 0.0) + 0.5 * np.linalg.norm(np.cross(b - a, c - a)) * hits / len(BARY) * 1e6
out['contact_area_mm2_band0.5'] = {k_: round(v, 1) for k_, v in sorted(area.items())}
print('SLM contact area mm2', out['contact_area_mm2_band0.5'], 'total', round(sum(area.values()), 1))

# ---------------------------------------------------------------- per pose: blade vs forearm
ref = V.load_ref()
rows = {}
for P in ref['poses']:
    scn.frame_set(P['scene_frame'])
    S.update()
    m = V.measure()
    fore = m['fore_dir']
    handle = m['axis']
    Mh = m['Mh']
    yh = (Mh.to_3x3() @ Y).normalized()
    a = m['ang']
    g, t = L.scr(m['guard']), L.scr(m['tip'])
    rows[P['id']] = dict(handle_vs_forearm_deg=deg(handle.angle(fore)), chord_vs_forearm_deg=m['blade_fore_deg'], finger_axis_vs_forearm_deg=deg(yh.angle(fore)),
                         twist=a['twist'], flex=a['flex'], dev=a['dev'], elbow=a['elbow'], swivel=m['swivel'], guard_scr=g and list(g), tip_scr=t and list(t),
                         chord_world=S.vec(m['chord']), chord_heading_deg=deg(math.atan2(m['chord'].x, m['chord'].y)), chord_elev_deg=deg(math.asin(m['chord'].z)),
                         fore_heading_deg=deg(math.atan2(fore.x, fore.y)), fore_elev_deg=deg(math.asin(fore.z)), edge_world=S.vec(m['edge']), flat_world=S.vec(m['flat']))
    r = rows[P['id']]
    print('SLM %s handle-forearm %5.1f chord-forearm %5.1f finger-forearm %5.1f | tw %+6.1f fx %+6.1f dv %+6.1f el %5.1f | chord head %+6.1f elev %+6.1f | fore head %+6.1f elev %+6.1f' % (
        P['id'], r['handle_vs_forearm_deg'], r['chord_vs_forearm_deg'], r['finger_axis_vs_forearm_deg'], a['twist'], a['flex'], a['dev'], a['elbow'],
        r['chord_heading_deg'], r['chord_elev_deg'], r['fore_heading_deg'], r['fore_elev_deg']))
out['poses'] = rows
# timing of one evaluation (for the solver budget)
t0 = time.time()
for i in range(50):
    pb['Index_1_MCP.R'].rotation_euler = (0.001 * (i % 2), 0, 0)
    S.update()
    co = S.eval_world()
pb['Index_1_MCP.R'].rotation_euler = (0, 0, 0)
print('SLM eval time per update+mesh: %.2f ms' % ((time.time() - t0) / 50 * 1000))
with open(os.path.join(S.EVID, 'SL_v02_grip_geometry.json'), 'w', encoding='utf-8') as f:
    json.dump(out, f, indent=1)
print('SLM_DONE dirty=%s' % bpy.data.is_dirty)
