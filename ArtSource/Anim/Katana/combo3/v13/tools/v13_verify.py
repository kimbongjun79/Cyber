"""Verification of Combo3_keyposes_v13.blend after re-opening it (read-only; nothing is saved).  -> v13/evidence/V13_verify[_TAG].json
Copy of v12/tools/v12_verify.py; v13: continuity compared with v12 (v12/evidence/V12_verify.json); option action=NAME verifies another action of
the file (the recovery actions) with its own TABLE (in-between frames = that action's frame range); option tag=TAG names the output.

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v13.blend --python v13/tools/v13_verify.py -- TABLE.json BASE.json [CANDS.json] [action=NAME] [tag=TAG]

CANDS.json = {action name: {pose id: result}}: each action is assigned in memory and every pose of the table is measured; keys of the poses
in the result are compared with it.  Per pose: keys against the solutions, dial, ARM_STRETCH, wrist angles / limits, IK gaps, intersections,
sword tip / guard on the first-person screen, blade tilt, arm-stretch mesh checks, continuity, in-between frames (assigned action only).

Edge against the motion of the blade (the measurement asked for in the v07 review; the mesh check of what 'edge' is, is v8_edge_check.py):
  m = middle of the blade (half way guard - tip).  v = m(next) - m(previous) [central], m(this) - m(previous) [from_prev],
  m(next) - m(this) [to_next]; the part of v along the blade axis is removed.
  edge_deg  = angle between the cutting edge and v_perp (0 = the edge leads)
  flat_deg  = angle between v_perp and the flat-normal axis (90 = the blade moves in its own plane, 0 = the flat is pushed)
  edge_scr  = first-person screen direction of the edge at the middle of the blade, from straight up, + = towards the left
  move_scr  = the same for v_perp (central)
"""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', 'slashgrip', 'tools')))
import bpy, json, math
import numpy as np
from mathutils import Vector, Quaternion
import sl_lib as S
import sl_meas as M
L, A, T, V = S.L, S.A, S.T, S.V
rig, pb = S.rig, S.pb
args = sys.argv[sys.argv.index('--') + 1:]
opt = {a.split('=', 1)[0]: a.split('=', 1)[1] for a in args if '=' in a}
args = [a for a in args if '=' not in a]
poses = json.load(open(args[0], encoding='utf-8'))['poses']
base = json.load(open(args[1], encoding='utf-8'))
cand = json.load(open(args[2], encoding='utf-8')) if len(args) > 2 else {}
EV = os.path.normpath(os.path.join(HERE, '..', 'evidence'))
v7 = json.load(open(os.path.normpath(os.path.join(HERE, '..', '..', 'v12', 'evidence', 'V12_verify.json')), encoding='utf-8'))['default']
v7c = {c['pair']: c for c in v7['continuity']}
THUMB, BACK = Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, -1.0))
scn = bpy.context.scene
dial = rig.constraints[S.DIAL_SLASH]
fr = M.Frame()
KINDS = ('self_all', 'arm_vs_hand', 'mesh_vs_sword', 'arm_vs_sword')
me = S.ob.data
REST = np.array([v.co[:] for v in me.vertices])
EDGES = np.array([e.vertices[:] for e in me.edges])
ARM_E = EDGES[(~T.HAND_RIGID[EDGES[:, 0]]) & (~T.HAND_RIGID[EDGES[:, 1]])]
REST_LEN = np.linalg.norm(REST[ARM_E[:, 0]] - REST[ARM_E[:, 1]], axis=1)


def qang(a, b):
    d = math.degrees(Quaternion(a).rotation_difference(Quaternion(b)).angle)
    return min(d, 360.0 - d)


def wq(bone):
    return list((rig.matrix_world @ pb[bone].matrix).to_quaternion())


def tilt_of(g, t):
    return None if (g is None or t is None) else V.ang_diff(V.scr_angle(g, t), 90.0)


def scr_dir(p, d):
    """screen direction (from straight up, + = left) of the world direction d seen at the world point p."""
    a, b = L.scr(Vector(p)), L.scr(Vector(p) + Vector(d) * 0.02)
    return None if (a is None or b is None) else V.ang_diff(V.scr_angle(a, b), 90.0)


def thickness(co, a, b):
    a, b = np.array(a), np.array(b)
    ab = b - a
    t = ((co - a) @ ab) / (ab @ ab)
    sel = (t > 0.25) & (t < 0.75) & (~T.HAND_RIGID)
    d = np.linalg.norm(co[sel] - (a + t[sel, None] * ab), axis=1)
    return [float(d.max()) * 1000.0, float(np.median(d)) * 1000.0]


out = dict(file=bpy.data.filepath, sha256=T.sha(bpy.data.filepath), blender=bpy.app.version_string)
act0 = rig.animation_data.action
drv = list(rig.animation_data.drivers)
out['reopen'] = dict(autoexec=bpy.context.preferences.filepaths.use_scripts_auto_execute, fps=scn.render.fps, frame_range=(scn.frame_start, scn.frame_end), rig_mode=rig.mode,
                     active_bone=rig.data.bones.active.name if rig.data.bones.active else None, action=act0.name, actions=sorted(a.name for a in bpy.data.actions),
                     fcurves=[(fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in S.fcurves_of(act0)],
                     key_frames=sorted({int(k.co[0]) for fc in S.fcurves_of(act0) for k in fc.keyframe_points}),
                     interpolation=sorted({k.interpolation for fc in S.fcurves_of(act0) for k in fc.keyframe_points}),
                     drivers=len(drv), drivers_valid=sum(1 for d in drv if d.is_valid), drivers_python=sum(1 for d in drv if d.driver.type == 'SCRIPTED'),
                     inherit_scale={n: rig.data.bones[n].inherit_scale for n in (A.UPPER, A.FORE, 'ForearmTwist_Mid.R', 'ForearmTwist_Wrist.R', 'MCH_WristAim.R', 'Hand.R')},
                     bone_lengths={n: rig.data.bones[n].length for n in (A.UPPER, A.FORE)},
                     texts=sorted(t.name for t in bpy.data.texts), scene_camera=scn.camera.name,
                     object_constraints=[(c.name, round(c.eval_time, 4)) for c in rig.constraints], markers=sorted((m.frame, m.name) for m in scn.timeline_markers))
print('V8V reopen', json.dumps(out['reopen'], ensure_ascii=False)[:2600])
scn.frame_set(0)
L.update()
Mh0 = rig.matrix_world @ pb['Hand.R'].matrix
SIH0 = np.array(Mh0.inverted() @ S.sword.matrix_world)
co0 = S.eval_world()
RIG0 = ((co0 - np.array(Mh0.translation)) @ np.array(Mh0.to_3x3()))[T.HAND_RIGID]
if opt.get('action'):                      # v13: verify another action of the file (recovery actions) with its own pose table
    act0 = bpy.data.actions[opt['action']]
    rig.animation_data.action = act0
    rig.animation_data.action_slot = act0.slots[0]
    out['verified_action'] = dict(name=act0.name, frame_range=list(act0.frame_range), use_frame_range=act0.use_frame_range,
                                  fcurves=[(fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in S.fcurves_of(act0)],
                                  key_frames=sorted({int(k.co[0]) for fc in S.fcurves_of(act0) for k in fc.keyframe_points}),
                                  interpolation=sorted({k.interpolation for fc in S.fcurves_of(act0) for k in fc.keyframe_points}))
    print('V13V verified action', json.dumps(out['verified_action']))
TAG = ('_' + opt['tag']) if opt.get('tag') else ''


def perp(v, c):
    w = v - c * float(v @ c)
    n = float(np.linalg.norm(w))
    return (w / n if n > 1e-9 else None), n


def turn_sense(a, b, steps=20):
    """hand states a -> b: (rotation component along the line of sight eye -> hand in deg, + = clockwise on the screen;
    screen sweep of the thumb axis and of the back of the hand along the slerp, deg, - = clockwise)."""
    qa, qb = Quaternion(a['hq']), Quaternion(b['hq'])
    if qa.dot(qb) < 0:
        qb.negate()
    d = qb @ qa.inverted()
    ang = d.angle if d.angle <= math.pi else d.angle - 2.0 * math.pi
    ha, hb = Vector(a['H']), Vector(b['H'])
    los = ((ha + hb) * 0.5 - L.EYE).normalized()
    sw = []
    for ax in (THUMB, BACK):
        tot, prev = 0.0, None
        for j in range(steps + 1):
            t = j / steps
            p_, d_ = ha.lerp(hb, t), qa.slerp(qb, t).to_matrix() @ ax
            s0, s1 = L.scr(p_), L.scr(p_ + d_ * 0.02)
            s_ = None if (s0 is None or s1 is None) else V.scr_angle(s0, s1)
            if prev is not None and s_ is not None:
                tot += V.ang_diff(s_, prev)
            prev = s_
        sw.append(tot)
    return math.degrees(ang) * float(d.axis.dot(los)), sw[0], sw[1]


def measure_action(name, cres, full):
    a = bpy.data.actions[name]
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]
    rows, states = [], []
    for P in poses:
        pid, f = P['id'], P['scene_frame']
        scn.frame_set(f)
        L.update()
        s = T.state()
        m = V.measure()
        ch = L.get_channels()
        st_val = float(rig['ARM_STRETCH'])
        w = cres[pid]['channels'] if (cres and pid in cres) else (base[pid]['channels'] if base.get(pid, {}).get('resolved') else None)
        key_err = None
        if w is not None:
            q, qw = Quaternion(ch['quat']), Quaternion(w['quat'])
            if q.dot(qw) < 0:
                qw.negate()
            key_err = max(max(abs(x - y) for x, y in zip(ch['loc'], w['loc'])), max(abs(x - y) for x, y in zip(q, qw)), max(abs(x - y) for x, y in zip(ch['pole'], w['pole'])),
                          abs(dial.eval_time - float(w.get('dial', 0.0))), abs(st_val - float(w.get('stretch', 1.0))))
        k = T.collisions()
        fr.eval()
        rep = fr.report(area=False)
        ang = dict(twist=s['twist'], flex=s['flex'], dev=s['dev'], elbow=s['elbow_flex'])
        margin = {kk: min(ang[kk] - L.LIMS[kk][0], L.LIMS[kk][1] - ang[kk]) for kk in ang}
        ts, gs, hs = L.scr(m['tip']), L.scr(m['guard']), L.scr(m['hand'])
        Mh = m['Mh']
        co = S.eval_world()
        rigid = ((co - np.array(Mh.translation)) @ np.array(Mh.to_3x3()))[T.HAND_RIGID]
        sh = (rig.matrix_world @ pb[A.UPPER].matrix).translation
        el = (rig.matrix_world @ pb[A.FORE].matrix).translation
        wr = Mh.translation
        ratio = np.linalg.norm(co[ARM_E[:, 0]] - co[ARM_E[:, 1]], axis=1) / REST_LEN
        st = dict(twist=ang['twist'], swivel=s['swivel'], E=L.vec(m['elbow']), W=L.vec(m['wrist']), hq=list(Mh.to_quaternion()), fq=wq(A.FORE), uq=wq(A.UPPER), H=L.vec(m['hand']))
        states.append(st)
        tip_ref = P.get('tip') or [None]
        mid = (np.array(m['guard']) + np.array(m['tip'])) / 2
        row = dict(id=pid, frame=f, dial=float(dial.eval_time), stretch=st_val, key_err=key_err, angles=ang, margin=margin, min_margin=min(margin.values()), limits_ok=bool(T.limits_ok(s)), swivel=s['swivel'],
                   gap_mm=s['ik_gap_mm'], turn_deg=s['turn_gap_deg'], collisions={q_: int(k[q_]) for q_ in KINDS}, hand_vs_katana=rep['hand_vs_katana_tri_pairs'],
                   arm_vs_katana=rep['arm_vs_katana_tri_pairs'], self_pairs=rep['self_tri_pairs'],
                   min_hand_katana_mm=min(rep['min_sd_hand_to_katana_mm'], rep['min_sd_katana_to_hand_mm']), min_arm_katana_mm=rep['min_arm_to_katana_mm'],
                   tip_scr=ts and list(ts), guard_scr=gs and list(gs), hand_scr=hs and list(hs), blade_tilt=tilt_of(gs, ts),
                   tip_forward_m=m['tip'].y - L.EYE.y, hand_forward_m=m['hand'].y - L.EYE.y,
                   chord_head=math.degrees(math.atan2(m['chord'].x, m['chord'].y)), chord_elev=math.degrees(math.asin(max(-1, min(1, m['chord'].z)))),
                   fore_head=math.degrees(math.atan2(m['fore_dir'].x, m['fore_dir'].y)), fore_elev=math.degrees(math.asin(max(-1, min(1, m['fore_dir'].z)))),
                   blade_fore_deg=m['blade_fore_deg'], flat_visibility=V.flat_visibility(m),
                   tip_d=([ts[0] - tip_ref[0], ts[1] - tip_ref[1]] if (ts and tip_ref[0] is not None) else None),
                   guard_d=([gs[0] - P['guard'][0], gs[1] - P['guard'][1]] if (gs and P.get('guard') and P['guard'][0] is not None) else None),
                   world={kk: L.vec(m[kk]) for kk in ('tip', 'guard', 'hand', 'wrist', 'elbow')}, mid=[float(x) for x in mid], chord=L.vec(m['chord']), edge=L.vec(m['edge']), flat=L.vec(m['flat']),
                   edge_scr=scr_dir(mid, m['edge']), mid_scr=(list(L.scr(Vector(mid))) if L.scr(Vector(mid)) else None),
                   grip_dM=float(np.abs(np.array(Mh.inverted() @ S.sword.matrix_world) - SIH0).max()), grip_rigid_mm=float(np.linalg.norm(rigid - RIG0, axis=1).max() * 1000),
                   body_clear_m=L.body_clearance(m)[0], state=st, thumb_scr=scr_dir(m['hand'], Mh.to_3x3().normalized() @ THUMB),
                   back_scr=scr_dir(m['hand'], Mh.to_3x3().normalized() @ BACK),
                   arm=dict(upper_mm=(el - sh).length * 1000.0, fore_mm=(wr - el).length * 1000.0, hand_scale=[float(x) for x in Mh.to_scale()], sword_scale=[float(x) for x in S.sword.matrix_world.to_scale()],
                            thick_upper_mm=thickness(co, sh, el), thick_fore_mm=thickness(co, el, wr), edge_ratio_max=float(ratio.max())))
        rows.append(row)
    # edge against the motion of the middle of the blade
    for i, r in enumerate(rows):
        mo = {}
        c_, e_, n_ = np.array(r['chord']), np.array(r['edge']), np.array(r['flat'])
        for nm, ia, ib in (('central', i - 1, i + 1), ('from_prev', i - 1, i), ('to_next', i, i + 1)):
            if ia < 0 or ib >= len(rows):
                mo[nm] = None
                continue
            v = np.array(rows[ib]['mid']) - np.array(rows[ia]['mid'])
            w, n = perp(v, c_)
            mo[nm] = None if w is None else dict(edge_deg=math.degrees(math.acos(max(-1.0, min(1.0, float(e_ @ w))))), flat_deg=math.degrees(math.acos(min(1.0, abs(float(n_ @ w))))),
                                                 v_perp=[float(x) for x in w], perp_mm=n * 1000.0, move_scr=scr_dir(r['mid'], w))
        r['motion'] = mo
    cut = [r for r in rows if r['id'] in ('P12b', 'P13', 'P14', 'P15')]
    plane = dict(normal=[0.0, 0.0, 0.0], centre=[0.0, 0.0, 0.0], residual_mm=[], flat_vs_plane_normal_deg={})
    if len(cut) >= 2:
        pts = np.array([r['world'][k] for r in cut for k in ('guard', 'tip')])
        cen = pts.mean(0)
        Nn = np.linalg.svd(pts - cen)[2][2]
        plane = dict(normal=[float(x) for x in (Nn if Nn[2] > 0 else -Nn)], centre=[float(x) for x in cen], residual_mm=[float(x) for x in ((pts - cen) @ Nn) * 1000.0],
                     flat_vs_plane_normal_deg={r['id']: math.degrees(math.acos(min(1.0, abs(float(np.array(r['flat']) @ Nn))))) for r in cut})
    for r in rows:
        if full or r['id'] in ('P13', 'P14', 'P15', 'P16', 'P17'):
            mo = r['motion']
            ang = r['angles']
            print('V8V %-27s %-4s f%-2d dial %.2f stretch %.2f key_err %s | guard %s tip %s tilt %s | tw %+6.1f fx %+6.1f dv %+6.1f el %5.1f margin %.2f ok %s | gap %.4f mm %.4f deg | coll %s hk %d ak %d self %d | flatvis %.2f' % (
                name, r['id'], r['frame'], r['dial'], r['stretch'], '-' if r['key_err'] is None else '%.1e' % r['key_err'], r['guard_scr'] and [round(x, 1) for x in r['guard_scr'][:2]],
                r['tip_scr'] and [round(x, 1) for x in r['tip_scr'][:2]], None if r['blade_tilt'] is None else round(r['blade_tilt']), ang['twist'], ang['flex'], ang['dev'], ang['elbow'], r['min_margin'],
                r['limits_ok'], r['gap_mm'], r['turn_deg'], [r['collisions'][q_] for q_ in KINDS], r['hand_vs_katana'], r['arm_vs_katana'], r['self_pairs'], r['flat_visibility']))
    for r in rows:
        if r['id'] in ('P12', 'P12b', 'P13', 'P14', 'P14b', 'P15', 'P16'):
            mo = r['motion']
            f_ = lambda d, k: 'None' if (d is None or d.get(k) is None) else '%5.1f' % d[k]
            print('V8V %-27s %-4s edge vs blade motion: central %s  from prev %s  to next %s deg | flat normal vs motion: central %s  from prev %s  to next %s | screen: edge %s  motion %s (from up, + left)' % (
                name, r['id'], f_(mo['central'], 'edge_deg'), f_(mo['from_prev'], 'edge_deg'), f_(mo['to_next'], 'edge_deg'), f_(mo['central'], 'flat_deg'), f_(mo['from_prev'], 'flat_deg'), f_(mo['to_next'], 'flat_deg'),
                'None' if r['edge_scr'] is None else '%+.0f' % r['edge_scr'], f_(mo['central'], 'move_scr')))
    print('V8V %s cut plane fitted to guard + tip of P12b..P15: normal %s, residuals mm %s, flat normal vs plane normal %s' % (
        name, [round(x, 3) for x in plane['normal']], [round(x) for x in plane['residual_mm']], {k_: round(v_, 1) for k_, v_ in plane['flat_vs_plane_normal_deg'].items()}))
    cont = []
    for i in range(len(poses) - 1):
        a_, b_ = states[i], states[i + 1]
        c = dict(pair='%s→%s' % (poses[i]['id'], poses[i + 1]['id']), frames=poses[i + 1]['scene_frame'] - poses[i]['scene_frame'],
                 upper_turn=qang(a_['uq'], b_['uq']), fore_turn=qang(a_['fq'], b_['fq']), hand_turn=qang(a_['hq'], b_['hq']),
                 elbow_mm=(Vector(a_['E']) - Vector(b_['E'])).length * 1000, wrist_mm=(Vector(a_['W']) - Vector(b_['W'])).length * 1000,
                 twist_change=abs(a_['twist'] - b_['twist']), twist=(a_['twist'], b_['twist']), swivel_change=abs(V.ang_diff(a_['swivel'], b_['swivel'])), swivel=(a_['swivel'], b_['swivel']),
                 blade_turn=math.degrees(Vector(rows[i]['chord']).angle(Vector(rows[i + 1]['chord']))), dial=(rows[i]['dial'], rows[i + 1]['dial']), stretch=(rows[i]['stretch'], rows[i + 1]['stretch']))
        c['turn_los_deg'], c['thumb_sweep_deg'], c['back_sweep_deg'] = turn_sense(a_, b_)
        o = v7c.get(c['pair'])
        c['v12'] = {k_: o[k_] for k_ in ('frames', 'upper_turn', 'fore_turn', 'hand_turn', 'twist_change', 'swivel_change', 'blade_turn', 'dial', 'twist', 'stretch')} if o else None
        cont.append(c)
    return rows, cont, plane


res = {}
rows, cont, plane = measure_action(act0.name, None, True)
for c in cont:
    o = c['v12']
    print('V13V cont %-9s (%d f): upper %3.0f fore %3.0f hand %3.0f | swivel %3.0f twist %3.0f (%+.0f -> %+.0f) | blade %3.0f deg | dial %.2f -> %.2f | stretch %.2f -> %.2f | screen turn los %+.0f thumb %+.0f back %+.0f  %s' % (
        c['pair'], c['frames'], c['upper_turn'], c['fore_turn'], c['hand_turn'], c['swivel_change'], c['twist_change'], c['twist'][0], c['twist'][1], c['blade_turn'], c['dial'][0], c['dial'][1],
        c['stretch'][0], c['stretch'][1], c['turn_los_deg'], c['thumb_sweep_deg'], c['back_sweep_deg'], '' if o is None else '[v12: upper %.0f fore %.0f hand %.0f]' % (o['upper_turn'], o['fore_turn'], o['hand_turn'])))
scan = []
F0, F1 = (int(act0.frame_range[0]), int(act0.frame_range[1])) if opt.get('action') else (scn.frame_start, scn.frame_end)
for f in range(F0, F1 + 1):
    scn.frame_set(f)
    L.update()
    s = T.state()
    fr.eval()
    k = T.collisions()
    rep = fr.report(area=False)
    scan.append(dict(frame=f, dial=float(dial.eval_time), stretch=float(rig['ARM_STRETCH']), turn_deg=s['turn_gap_deg'], gap_mm=s['ik_gap_mm'], limits_ok=bool(T.limits_ok(s)),
                     hand_vs_katana=rep['hand_vs_katana_tri_pairs'], arm_vs_katana=rep['arm_vs_katana_tri_pairs'], self_pairs=rep['self_tri_pairs'], kinds={q_: int(k[q_]) for q_ in KINDS},
                     collisions=int(sum(k[q_] for q_ in KINDS))))
keyf = {P['scene_frame'] for P in poses}
nk = [x for x in scan if x['frame'] not in keyf]
print('V8V in-between frames (LINEAR placeholders): %d frames without a key; %d with turn gap > 0.5 deg (worst %.1f); limits not ok on frames %s; frames with intersections: %s' % (
    len(nk), sum(1 for x in nk if x['turn_deg'] > 0.5), max([x['turn_deg'] for x in nk] or [0.0]), [x['frame'] for x in nk if not x['limits_ok']],
    [(x['frame'], x['kinds'], 'arm/katana pairs %d' % x['arm_vs_katana'], 'self %d' % x['self_pairs']) for x in nk if x['collisions'] or x['self_pairs']]))
res['default'] = dict(action=act0.name, poses=rows, continuity=cont, cut_plane=plane, inbetween=scan)
for an_, cr_ in cand.items():
    r_, c_, p_ = measure_action(an_, cr_, False)
    res[an_] = dict(action=an_, poses=r_, continuity=c_, cut_plane=p_)
rig.animation_data.action = act0
rig.animation_data.action_slot = act0.slots[0]
allrows = [r for k in res for r in res[k]['poses']]
zero = [r for r in rows if abs(r['dial']) < 1e-9]
checks = dict(max_key_err=max([r['key_err'] for r in allrows if r['key_err'] is not None] or [0.0]), all_limits_ok=all(r['limits_ok'] for r in allrows), min_limit_margin_deg=min(r['min_margin'] for r in allrows),
              max_gap_mm=max(r['gap_mm'] for r in allrows), max_turn_deg=max(r['turn_deg'] for r in allrows),
              intersections_total=sum(r['collisions'][q_] for r in allrows for q_ in KINDS),
              hand_vs_katana_total=sum(r['hand_vs_katana'] for r in allrows), arm_vs_katana_total=sum(r['arm_vs_katana'] for r in allrows), self_total=sum(r['self_pairs'] for r in allrows),
              dial_zero_poses=[r['id'] for r in zero], dial_zero_grip_dM=max([r['grip_dM'] for r in zero] or [0.0]), dial_zero_rigid_mm=max([r['grip_rigid_mm'] for r in zero] or [0.0]),
              min_body_clear_m=min(r['body_clear_m'] for r in allrows), min_arm_katana_mm=min(r['min_arm_katana_mm'] for r in allrows),
              stretched=[(r['id'], r['stretch']) for r in rows if abs(r['stretch'] - 1.0) > 1e-9],
              hand_scale_dev=max(abs(x - 1.0) for r in allrows for x in r['arm']['hand_scale']), sword_scale_dev=max(abs(x - 1.0) for r in allrows for x in r['arm']['sword_scale']),
              rows_checked=len(allrows), dirty=bpy.data.is_dirty)
out['checks'] = checks
out.update(res)
print('V13V checks', json.dumps(checks))
with open(os.path.join(EV, 'V13_verify%s.json' % TAG), 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1, default=str)
print('V13V_DONE')
