"""Measure a RArm_SwordRig file for the normal-preset tip adjustment and, for the edited file, compare it with v01.

  blender -b --factory-startup --disable-autoexec RArm_SwordRig_v01.blend --python tools/ra_tip_verify.py -- before
  blender -b --factory-startup --disable-autoexec RArm_SwordRig_v02.blend --python tools/ra_tip_verify.py -- after

Nothing is saved to a .blend.  Writes evidence/v02_tip/RA_tip_measure_<tag>.json / .npz and RA_tip_verify_<tag>_log.txt.
`after` also loads the `before` measurement and logs the differences (camera, untouched data, presets, dial sweeps).
Screen positions: fractions of the 1920x1080 FP frame, x from the left, y from the top (ra_tip_lib).
"""
import bpy, os, sys, json, math, hashlib
import numpy as np
from mathutils import Matrix, Vector, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A
import ra_tip_lib as T

TAG = sys.argv[sys.argv.index('--') + 1]
os.makedirs(T.EVID, exist_ok=True)
rig, pb, ob, sword, scn = T.rig, T.pb, T.ob, T.sword, T.scn
LOG, J, NPZ = [], {}, {}


def log(*a):
    s = ' '.join(str(x) for x in a)
    print(s)
    LOG.append(s)


def h(*arrays):
    m = hashlib.sha256()
    for a in arrays:
        m.update(np.ascontiguousarray(a).tobytes() if isinstance(a, np.ndarray) else json.dumps(a, sort_keys=True, default=str).encode())
    return m.hexdigest()[:16]


def rnd(v):
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, (set, frozenset)):
        return sorted(v)
    if hasattr(v, '__len__') and not isinstance(v, str):
        return [rnd(x) for x in v]
    return v


def rna(o):
    out = {}
    for p in o.bl_rna.properties:
        # evaluated (pose dependent) values are measured separately; only settings are fingerprinted
        if p.identifier in ('rna_type', 'matrix', 'matrix_basis', 'matrix_channel', 'head', 'tail', 'error_location', 'error_rotation'):
            continue
        v = getattr(o, p.identifier, None)
        if p.type in ('BOOLEAN', 'INT', 'FLOAT', 'STRING', 'ENUM'):
            out[p.identifier] = rnd(v)
        elif p.type == 'POINTER' and isinstance(v, bpy.types.ID):
            out[p.identifier] = v.name
    return out


def fcurves(act):
    return [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]


def foreach(coll, attr, n):
    a = np.empty(len(coll) * n, dtype=np.float32)
    coll.foreach_get(attr, a)
    return a


# ============================================================================================ 1. file, camera, drivers
log('=== file (%s)' % TAG)
log('blender', bpy.app.version_string, '| file', bpy.data.filepath)
log('sha256', T.sha(bpy.data.filepath))
log('python auto-run (use_scripts_auto_execute):', bpy.context.preferences.filepaths.use_scripts_auto_execute)
log('scene', scn.name, '| active object', bpy.context.view_layer.objects.active.name, '| mode', rig.mode, '| active bone',
    rig.data.bones.active.name, '| selected bones', [p.name for p in pb if p.select])
log('properties tabs', sorted({a.spaces.active.context for s in bpy.data.screens for a in s.areas if a.type == 'PROPERTIES'}))
log('dials as saved', [(c.name, round(c.eval_time, 4)) for c in rig.constraints])
log('IK control offsets as saved', {b: (tuple(pb[b].location), tuple(pb[b].rotation_quaternion)) for b in (A.IK_HAND, A.IK_POLE)})
drv = list(rig.animation_data.drivers) + (list(ob.data.shape_keys.animation_data.drivers) if ob.data.shape_keys.animation_data else [])
drv_sig = [dict(path=d.data_path, index=d.array_index, type=d.driver.type, expression=d.driver.expression if d.driver.type == 'SCRIPTED' else '',
                valid=d.driver.is_valid, extrapolation=d.extrapolation, keys=[rnd(tuple(k.co)) + [k.interpolation] for k in d.keyframe_points],
                vars=[(v.name, v.type, [(t.id.name if t.id else None, t.bone_target, t.data_path, t.transform_type, t.transform_space)
                                         for t in v.targets]) for v in d.driver.variables]) for d in drv]
log('drivers %d | by type %s | all valid %s | python expressions %d' % (
    len(drv), {t: sum(1 for d in drv if d.driver.type == t) for t in sorted({d.driver.type for d in drv})},
    all(d.driver.is_valid for d in drv), sum(1 for d in drv if d.driver.type == 'SCRIPTED')))
J['file'] = dict(path=bpy.data.filepath, sha256=T.sha(bpy.data.filepath), autorun=bpy.context.preferences.filepaths.use_scripts_auto_execute,
                 mode=rig.mode, active_bone=rig.data.bones.active.name, drivers=len(drv), drivers_valid=all(d.driver.is_valid for d in drv),
                 drivers_python=sum(1 for d in drv if d.driver.type == 'SCRIPTED'))
J['camera'] = T.camera_facts()
J['render'] = dict(resolution=(scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage),
                   lights=[(o.name, o.data.type, rnd(o.data.energy), rnd(list(o.data.color)), rnd([list(r) for r in o.matrix_world]), rna(o.data))
                           for o in scn.objects if o.type == 'LIGHT'],
                   world=scn.world.name if scn.world else None, view_transform=scn.view_settings.view_transform, look=scn.view_settings.look,
                   exposure=scn.view_settings.exposure, gamma=scn.view_settings.gamma, film_transparent=scn.render.film_transparent)
c = J['camera']
log('camera %s: world matrix %s | %s lens %.6f mm, sensor %s %g x %g, vertical FOV %.4f deg, shift %s, clip %s | frame %dx%d, pixel aspect %s' % (
    c['name'], rnd(c['matrix_world']), c['type'], c['lens'], c['sensor_fit'], c['sensor_width'], c['sensor_height'], c['vfov_deg'],
    c['shift'], rnd(c['clip']), *c['resolution'], c['pixel_aspect']))
log('source hashes (read-only files):')
J['read_only_sha256'] = {}
for p in T.READ_ONLY:
    J['read_only_sha256'][os.path.relpath(p, A.ART).replace('\\', '/')] = T.sha(p)
    log('  %s  %s' % (T.sha(p), os.path.relpath(p, A.ART).replace('\\', '/')))

# ============================================================================================ 2. fingerprints of the data
me = ob.data
FP = {}
FP['mesh rest vertices'] = h(foreach(me.vertices, 'co', 3))
FP['mesh polygons'] = h([tuple(p.vertices) for p in me.polygons])
FP['mesh uv'] = h(*[foreach(l.data, 'uv', 2) for l in me.uv_layers])
FP['mesh weights'] = h([[(ob.vertex_groups[g.group].name, round(g.weight, 6)) for g in v.groups] for v in me.vertices])
FP['mesh shape keys'] = h(*[foreach(k.data, 'co', 3) for k in me.shape_keys.key_blocks], [(k.name, rnd(k.slider_min), rnd(k.slider_max)) for k in me.shape_keys.key_blocks])
FP['mesh modifiers'] = h([rna(m) for m in ob.modifiers])
FP['mesh materials'] = h([m.name for m in me.materials])
FP['katana vertices'] = h(foreach(sword.data.vertices, 'co', 3))
FP['katana polygons'] = h([tuple(p.vertices) for p in sword.data.polygons])
FP['katana uv'] = h(*[foreach(l.data, 'uv', 2) for l in sword.data.uv_layers])
FP['katana materials images'] = h([m.name for m in sword.data.materials], sorted((i.name, tuple(i.size), i.packed_file.size if i.packed_file else 0) for i in bpy.data.images))
FP['katana parenting'] = h(sword.parent.name, sword.parent_type, sword.parent_bone, rnd([list(r) for r in sword.matrix_parent_inverse]),
                           rnd([list(r) for r in sword.matrix_basis]))
FP['bones rest'] = h([(b.name, b.parent.name if b.parent else None, rnd([list(r) for r in b.matrix_local]), rnd(b.length), b.use_deform, b.use_connect)
                      for b in rig.data.bones])
FP['pose bone settings'] = h([(p.name, rna(p)) for p in pb])
FP['bone constraints'] = h([(p.name, [(k.type, rna(k)) for k in p.constraints]) for p in pb])
FP['rig object constraints (dials)'] = h([(k.type, rna(k)) for k in rig.constraints])
FP['drivers'] = h(drv_sig)
FP['bone collections'] = h([(bc.name, bc.is_visible, sorted(b.name for b in bc.bones)) for bc in rig.data.collections_all])
FP['camera'] = h(rnd(J['camera']))
FP['lights world color management'] = h(J['render'])
# own transform + parenting of every object (objects parented to a hand bone follow the pose; that is measured, not a setting)
FP['objects collections'] = h(sorted((o.name, o.type, o.hide_render, o.hide_viewport, o.parent.name if o.parent else None, o.parent_type, o.parent_bone,
                                      rnd([list(r) for r in o.matrix_basis]), rnd([list(r) for r in o.matrix_parent_inverse])) for o in scn.objects),
                              sorted((c.name, c.hide_render) for c in bpy.data.collections))
J['objects_following_pose'] = sorted(o.name for o in scn.objects if o.parent_type == 'BONE')
KEYS = {}
for act in bpy.data.actions:
    for fc in fcurves(act):
        for k in fc.keyframe_points:
            KEYS['%s | %s[%d] | frame %g' % (act.name, fc.data_path, fc.array_index, k.co.x)] = (round(k.co.y, 7), k.interpolation, fc.extrapolation)
for act in bpy.data.actions:
    FP['action ' + act.name] = h(sorted((k, v) for k, v in KEYS.items() if k.startswith(act.name + ' | ')))
J['fingerprints'], J['action_keys'] = FP, KEYS
J['rig_custom_properties'] = sorted(rig.keys())
J['texts'] = {t.name: h(t.as_string()) for t in bpy.data.texts}
log('=== data fingerprints (sha256/16)')
for k, v in FP.items():
    log('  %-34s %s' % (k, v))
log('  action keys total %d | rig custom properties %s' % (len(KEYS), J['rig_custom_properties']))

# ============================================================================================ 3. presets
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
T.reset_controls()
HAND_CHILDREN = [p.name for p in pb if p.name != 'Hand.R' and any(q.name == 'Hand.R' for q in p.parent_recursive)]


def fmt(s, col=None):
    t = ('tip screen (%.4f, %.4f) guard (%.4f, %.4f) wrist (%.4f, %.4f) | wrist twist %+.2f flex %+.2f dev %+.2f | elbow flex %.2f swivel '
         '%.2f | gap %.3f mm / %.3f deg (read-outs %.3f / %.3f) | bone lengths %.4f / %.4f | blade %.2f deg off camera forward' % (
             *s['tip_screen'][:2], *s['guard_screen'][:2], *s['wrist_screen'][:2], s['twist'], s['flex'], s['dev'], s['elbow_flex'],
             s['swivel'], s['ik_gap_mm'], s['turn_gap_deg'], s['readout_gap_mm'], s['readout_turn_deg'], s['upper_len'], s['fore_len'],
             s['blade_vs_cam_fwd_deg']))
    if col:
        t += (' | hits: mesh self %d, arm-hand %d, mesh-katana %d, arm-katana %d; min arm-katana %.1f mm, min hand-katana %.3f mm' % (
            col['self_all'], col['arm_vs_hand'], col['mesh_vs_sword'], col['arm_vs_sword'], col['min_arm_to_sword_mm'], col['min_hand_to_sword_mm']))
    return t


def measure(key):
    s = T.state(with_mesh=True)
    co = s.pop('mesh')
    Hi = np.array((rig.matrix_world @ pb['Hand.R'].matrix).inverted())
    NPZ[key + '/mesh_world'] = co
    NPZ[key + '/hand_rigid_in_hand'] = co[T.HAND_RIGID] @ Hi[:3, :3].T + Hi[:3, 3]
    NPZ[key + '/fingers_in_hand'] = np.array([np.array(pb['Hand.R'].matrix.inverted() @ pb[b].matrix) for b in HAND_CHILDREN])
    NPZ[key + '/hand_rigid_px'] = T.screen_px(co[T.HAND_RIGID])
    s.update(T.collisions())
    return s


log('=== presets (GRIP CLOSE 1, no user offsets)')
J['presets'] = {}
for name, d in T.PRESETS.items():
    T.dials(*d)
    s = measure(name)
    J['presets'][name] = s
    log('  %-13s %s' % (name, fmt(s, s)))
    log('  %-13s limits: twist %+.0f..%+.0f, flex %+.0f..%+.0f, dev %+.0f..%+.0f, elbow %.0f..%.0f -> inside %s (inside with 3 deg to spare %s)' % (
        '', *A.LIM_TWIST, *A.LIM_FLEX, *A.LIM_DEV, *A.LIM_ELBOW, T.limits_ok(s), T.limits_ok(s, 3.0)))
log('=== GRIP CLOSE sweep at normal (hand self / hand-katana / arm-katana overlaps), finger pose at 0 / 0.5 / 0.7 / 1 stored')
J['grip_sweep'] = []
for close in [x / 10 for x in range(11)] + [0.85]:
    T.dials(close, 0.0, 0.0, 0.0)
    cres = T.collisions()
    J['grip_sweep'].append(dict(close=close, **cres))
    if close in (0.0, 0.5, 0.7, 1.0):
        measure('normal_close_%g' % close)
log('  (close, mesh self, mesh-katana, arm-katana):', [(r['close'], r['self_all'], r['mesh_vs_sword'], r['arm_vs_sword']) for r in J['grip_sweep']])

# ============================================================================================ 4. dial sweeps
n40 = [x / 40 for x in range(41)]
SWEEPS = [('SWORD POSE view 0..1', [(1.0, x, 0.0, 0.0) for x in n40], 1),
          ('SWORD POSE view fine 0..0.25', [(1.0, x / 400, 0.0, 0.0) for x in range(101)], 1),
          ('SWORD POSE exact 0..1', [(1.0, x, 0.0, 1.0) for x in n40], 1),
          ('SWING CHECK (POSE 0) 0..1', [(1.0, 0.0, x, 0.0) for x in n40], 2),
          ('SWING CHECK fine 0.25..0.5 (POSE 0)', [(1.0, 0.0, 0.25 + x / 400, 0.0) for x in range(101)], 2),
          ('SWING CHECK (POSE 1 view) 0..0.5', [(1.0, 1.0, x, 0.0) for x in n40[:21]], 2),
          ('SWING CHECK (POSE 1 exact) 0..0.5', [(1.0, 1.0, x, 1.0) for x in n40[:21]], 2),
          ('FWD SWITCH (POSE 0) 0..1', [(1.0, 0.0, 0.0, x / 20) for x in range(21)], 3),
          ('FWD SWITCH (POSE 0.5) 0..1', [(1.0, 0.5, 0.0, x / 20) for x in range(21)], 3)]
log('=== dial sweeps (GRIP CLOSE 1, no user offsets)')
J['sweeps'], J['sweep_summary'] = {}, []
for label, seq, di in SWEEPS:
    rows, prev = [], None
    for dvals in seq:
        T.dials(*dvals)
        s = T.state()
        T.update()
        s['reeval_mm'] = (Vector(pb['Hand.R'].head) - Vector(s['wrist'])).length * 1000
        s.update(T.collisions())
        s['dial'] = dvals[di]
        s['hand_step'] = T.ang(s['hand_q'], prev['hand_q']) if prev else 0.0
        s['swivel_step'] = abs((s['swivel'] - prev['swivel'] + 180) % 360 - 180) if prev else 0.0
        s['elbow_step_mm'] = (Vector(s['elbow']) - Vector(prev['elbow'])).length * 1000 if prev else 0.0
        s['wrist_step_mm'] = (Vector(s['wrist']) - Vector(prev['wrist'])).length * 1000 if prev else 0.0
        s['tip_step_mm'] = (Vector(s['tip']) - Vector(prev['tip'])).length * 1000 if prev else 0.0
        s['inside'] = T.limits_ok(s)
        rows.append(s)
        prev = s
    J['sweeps'][label] = rows
    summ = dict(label=label, n=len(rows), max_gap_mm=max(r['ik_gap_mm'] for r in rows), max_turn_gap=max(r['turn_gap_deg'] for r in rows),
                twist=(min(r['twist'] for r in rows), max(r['twist'] for r in rows)), flex=(min(r['flex'] for r in rows), max(r['flex'] for r in rows)),
                dev=(min(r['dev'] for r in rows), max(r['dev'] for r in rows)),
                elbow_flex=(min(r['elbow_flex'] for r in rows), max(r['elbow_flex'] for r in rows)),
                swivel=(min(r['swivel'] for r in rows), max(r['swivel'] for r in rows)), max_swivel_step=max(r['swivel_step'] for r in rows),
                max_elbow_step_mm=max(r['elbow_step_mm'] for r in rows), max_hand_step=max(r['hand_step'] for r in rows),
                max_tip_step_mm=max(r['tip_step_mm'] for r in rows), all_inside=all(r['inside'] for r in rows),
                hits=sum(r['self_all'] + r['arm_vs_hand'] + r['mesh_vs_sword'] for r in rows),
                min_arm_katana_mm=min(r['min_arm_to_sword_mm'] for r in rows), max_reeval_mm=max(r['reeval_mm'] for r in rows))
    J['sweep_summary'].append(summ)
    for r in rows if len(rows) <= 41 else rows[::5]:
        log('  %-36s %.4f: gap %.2f mm / %.2f deg, twist/flex/dev %+6.1f/%+6.1f/%+6.1f, elbow %5.1f swivel %6.1f (step %4.1f deg, %4.1f mm), '
            'hand step %5.2f deg, tip screen (%.3f, %.3f), hits %d, arm-katana %.0f mm' % (
                label, r['dial'], r['ik_gap_mm'], r['turn_gap_deg'], r['twist'], r['flex'], r['dev'], r['elbow_flex'], r['swivel'], r['swivel_step'],
                r['elbow_step_mm'], r['hand_step'], *r['tip_screen'][:2], r['self_all'] + r['arm_vs_hand'] + r['mesh_vs_sword'], r['min_arm_to_sword_mm']))
    log('  SUMMARY %-36s %3d samples: max gap %.2f mm / %.2f deg | twist %+.1f..%+.1f flex %+.1f..%+.1f dev %+.1f..%+.1f, all inside limits %s | '
        'elbow %.1f..%.1f, swivel %.1f..%.1f (max step %.2f deg, %.1f mm) | max hand step %.2f deg, max tip step %.1f mm | collisions %d, '
        'min arm-katana %.0f mm | re-eval max %.4f mm' % (
            label, summ['n'], summ['max_gap_mm'], summ['max_turn_gap'], *summ['twist'], *summ['flex'], *summ['dev'], summ['all_inside'],
            *summ['elbow_flex'], *summ['swivel'], summ['max_swivel_step'], summ['max_elbow_step_mm'], summ['max_hand_step'], summ['max_tip_step_mm'],
            summ['hits'], summ['min_arm_katana_mm'], summ['max_reeval_mm']))

# user offsets ride on the preset: offset IK_Hand.R, run SWORD POSE 0 -> 1 -> 0, the wrist returns; zero offsets = the preset
T.dials(*T.PRESETS['normal'])
w_preset = Vector(pb['Hand.R'].head)
pb[A.IK_HAND].location = rig.data.bones[A.IK_HAND].matrix_local.to_3x3().inverted() @ Vector((-0.03, 0.02, 0.03))
T.update()
w0 = Vector(pb['Hand.R'].head)
T.dials(1.0, 1.0, 0.0, 0.0)
T.dials(*T.PRESETS['normal'])
w1 = Vector(pb['Hand.R'].head)
T.reset_controls()
w2 = Vector(pb['Hand.R'].head)
J['offset_roundtrip_mm'] = ((w1 - w0).length * 1000, (w2 - w_preset).length * 1000)
log('=== user offset on IK_Hand.R (world -30/+20/+30 mm): wrist moved %.2f mm; after SWORD POSE 0 -> 1 -> 0 it is back within %.4f mm; '
    'offsets cleared (Alt+G) -> preset within %.4f mm' % ((w0 - w_preset).length * 1000, *J['offset_roundtrip_mm']))
T.dials(*T.PRESETS['normal'])


# ============================================================================================ 5. comparison with v01
if TAG == 'after':
    B = json.load(open(os.path.join(T.EVID, 'RA_tip_measure_before.json')))
    BN = np.load(os.path.join(T.EVID, 'RA_tip_measure_before.npz'))
    C = J['compare'] = {}
    log('=== comparison with %s (sha256 %s)' % (os.path.basename(B['file']['path']), B['file']['sha256']))
    cam_same = h(rnd(B['camera'])) == h(rnd(J['camera']))
    C['camera_identical'] = cam_same
    log('camera identical (matrix, lens, sensor, FOV, shift, clip, resolution): %s' % cam_same)
    diff = [k for k in FP if FP[k] != B['fingerprints'].get(k)]
    C['fingerprints_changed'] = diff
    log('data fingerprints: %d compared, changed: %s' % (len(FP), diff or 'none'))
    kb = B['action_keys']
    changed = sorted(k for k in KEYS if k not in kb or list(KEYS[k]) != list(kb[k]))
    C['action_keys_changed'] = {k: (kb.get(k), KEYS[k]) for k in changed}
    log('action keys: %d before, %d after, changed %d:' % (len(kb), len(KEYS), len(changed)))
    for k in changed:
        log('   %-95s %s -> %s' % (k, kb.get(k, ['-'])[0], KEYS[k][0]))
    log('rig custom properties added: %s | texts changed: %s' % (
        sorted(set(J['rig_custom_properties']) - set(B['rig_custom_properties'])), [t for t in J['texts'] if J['texts'][t] != B['texts'].get(t)]))
    log('read-only file hashes identical to the before run: %s' % (J['read_only_sha256'] == B['read_only_sha256']))
    C['read_only_identical'] = J['read_only_sha256'] == B['read_only_sha256']
    log('--- presets: after minus before')
    C['presets'] = {}
    for name in list(T.PRESETS) + ['normal_close_0', 'normal_close_0.5', 'normal_close_0.7', 'normal_close_1']:
        r = dict(mesh_world_max_mm=float(np.abs(NPZ[name + '/mesh_world'] - BN[name + '/mesh_world']).max() * 1000),
                 hand_rigid_in_hand_max_mm=float(np.linalg.norm(NPZ[name + '/hand_rigid_in_hand'] - BN[name + '/hand_rigid_in_hand'], axis=1).max() * 1000),
                 fingers_in_hand_max_abs=float(np.abs(NPZ[name + '/fingers_in_hand'] - BN[name + '/fingers_in_hand']).max()),
                 hand_px_mean=float(np.linalg.norm(NPZ[name + '/hand_rigid_px'] - BN[name + '/hand_rigid_px'], axis=1).mean()),
                 hand_px_max=float(np.linalg.norm(NPZ[name + '/hand_rigid_px'] - BN[name + '/hand_rigid_px'], axis=1).max()))
        if name in T.PRESETS:
            a, b = J['presets'][name], B['presets'][name]
            r.update(wrist_mm=(Vector(a['wrist']) - Vector(b['wrist'])).length * 1000, elbow_mm=(Vector(a['elbow']) - Vector(b['elbow'])).length * 1000,
                     shoulder_mm=(Vector(a['shoulder']) - Vector(b['shoulder'])).length * 1000, hand_turn_deg=T.ang(a['hand_q'], b['hand_q']),
                     sword_turn_deg=T.ang(a['sword_q'], b['sword_q']), tip_mm=(Vector(a['tip']) - Vector(b['tip'])).length * 1000,
                     sword_in_hand_max_abs=float(np.abs(np.array(a['sword_in_hand']) - np.array(b['sword_in_hand'])).max()),
                     blade_turn_deg=math.degrees(Vector(a['blade']).angle(Vector(b['blade']))) if (Vector(a['blade']) - Vector(b['blade'])).length > 1e-7 else 0.0,
                     edge_turn_deg=math.degrees(Vector(a['edge']).angle(Vector(b['edge']))) if (Vector(a['edge']) - Vector(b['edge'])).length > 1e-7 else 0.0,
                     d_twist=a['twist'] - b['twist'], d_flex=a['flex'] - b['flex'], d_dev=a['dev'] - b['dev'],
                     d_elbow_flex=a['elbow_flex'] - b['elbow_flex'], d_swivel=a['swivel'] - b['swivel'],
                     tip_x=(b['tip_screen'][0], a['tip_screen'][0]), tip_y=(b['tip_screen'][1], a['tip_screen'][1]),
                     guard_px=math.hypot((a['guard_screen'][0] - b['guard_screen'][0]) * 1920, (a['guard_screen'][1] - b['guard_screen'][1]) * 1080),
                     wrist_px=math.hypot((a['wrist_screen'][0] - b['wrist_screen'][0]) * 1920, (a['wrist_screen'][1] - b['wrist_screen'][1]) * 1080),
                     hits_before=b['self_all'] + b['arm_vs_hand'] + b['mesh_vs_sword'], hits_after=a['self_all'] + a['arm_vs_hand'] + a['mesh_vs_sword'],
                     min_arm_katana_mm=(b['min_arm_to_sword_mm'], a['min_arm_to_sword_mm']),
                     min_hand_katana_mm=(b['min_hand_to_sword_mm'], a['min_hand_to_sword_mm']))
            log('  %-13s tip x %.2f %% -> %.2f %% (y %.2f %% -> %.2f %%) | wrist %.4f mm, elbow %.4f mm, shoulder %.4f mm | hand turn %.3f deg, '
                'blade axis %.3f deg, edge %.3f deg | wrist twist %+.2f flex %+.2f dev %+.2f, elbow flex %+.3f, swivel %+.3f | on screen: guard '
                '%.1f px, wrist %.2f px, rigid hand verts mean %.1f / max %.1f px' % (
                    name, r['tip_x'][0] * 100, r['tip_x'][1] * 100, r['tip_y'][0] * 100, r['tip_y'][1] * 100, r['wrist_mm'], r['elbow_mm'],
                    r['shoulder_mm'], r['hand_turn_deg'], r['blade_turn_deg'], r['edge_turn_deg'], r['d_twist'], r['d_flex'], r['d_dev'],
                    r['d_elbow_flex'], r['d_swivel'], r['guard_px'], r['wrist_px'], r['hand_px_mean'], r['hand_px_max']))
            log('  %-13s grip: katana-in-Hand.R matrix max |d| %.2e, rigid hand verts in Hand.R max %.5f mm, finger bones in Hand.R max |d| %.2e | '
                'whole mesh max vertex move %.4f mm | hits %d -> %d, min arm-katana %.1f -> %.1f mm, min hand-katana %.3f -> %.3f mm' % (
                    '', r['sword_in_hand_max_abs'], r['hand_rigid_in_hand_max_mm'], r['fingers_in_hand_max_abs'], r['mesh_world_max_mm'],
                    r['hits_before'], r['hits_after'], *r['min_arm_katana_mm'], *r['min_hand_katana_mm']))
        else:
            log('  %-16s grip: rigid hand verts in Hand.R max %.5f mm, finger bones in Hand.R max |d| %.2e' % (
                name, r['hand_rigid_in_hand_max_mm'], r['fingers_in_hand_max_abs']))
        C['presets'][name] = r
    log('--- dial sweeps: after vs before at the same dial value')
    C['sweeps'] = []
    for label, _, _ in SWEEPS:
        ra, rb = J['sweeps'][label], B['sweeps'][label]
        dh = [T.ang(a['hand_q'], b['hand_q']) for a, b in zip(ra, rb)]
        dw = [(Vector(a['wrist']) - Vector(b['wrist'])).length * 1000 for a, b in zip(ra, rb)]
        de = [(Vector(a['elbow']) - Vector(b['elbow'])).length * 1000 for a, b in zip(ra, rb)]
        moved = [a['dial'] for a, d, w in zip(ra, dh, dw) if d > 1e-3 or w > 1e-3]
        sa = next(s for s in J['sweep_summary'] if s['label'] == label)
        sb = next(s for s in B['sweep_summary'] if s['label'] == label)
        C['sweeps'].append(dict(label=label, max_hand_diff_deg=max(dh), max_wrist_diff_mm=max(dw), max_elbow_diff_mm=max(de),
                                dial_range_changed=(min(moved), max(moved)) if moved else None,
                                max_hand_step=(sb['max_hand_step'], sa['max_hand_step']), max_swivel_step=(sb['max_swivel_step'], sa['max_swivel_step'])))
        log('  %-36s differs at dial %s | max hand difference %.3f deg, wrist %.4f mm, elbow %.4f mm | max hand step %.2f -> %.2f deg, max swivel '
            'step %.2f -> %.2f deg, twist range %+.1f..%+.1f -> %+.1f..%+.1f, max turn gap %.2f -> %.2f deg, collisions %d -> %d' % (
                label, ('%.4f..%.4f' % (min(moved), max(moved))) if moved else 'none', max(dh), max(dw), max(de), sb['max_hand_step'],
                sa['max_hand_step'], sb['max_swivel_step'], sa['max_swivel_step'], *sb['twist'], *sa['twist'], sb['max_turn_gap'],
                sa['max_turn_gap'], sb['hits'], sa['hits']))
    # the presets are linear keys: at a key the hand's rotation changes direction ("kink").  Angle between the hand's
    # incremental rotation just before and just after the keys that border the changed leg (one 0.025 dial step each side)
    log('--- direction change of the hand rotation at the keys next to the changed legs (0.025 dial steps)')
    C['kinks'] = []

    def rotvec(a, b):
        d = Quaternion(a).rotation_difference(Quaternion(b))
        if d.w < 0:
            d.negate()
        return Vector(d.axis) * math.degrees(d.angle)
    for label, dial in (('SWORD POSE view 0..1', 0.25), ('SWORD POSE exact 0..1', 0.25), ('SWING CHECK (POSE 0) 0..1', 0.5)):
        res = []
        for rows in (B['sweeps'][label], J['sweeps'][label]):
            i = next(i for i, r in enumerate(rows) if abs(r['dial'] - dial) < 1e-9)
            u, v = rotvec(rows[i - 1]['hand_q'], rows[i]['hand_q']), rotvec(rows[i]['hand_q'], rows[i + 1]['hand_q'])
            res.append((u.length, v.length, math.degrees(u.angle(v))))
        C['kinks'].append(dict(label=label, dial=dial, before=res[0], after=res[1]))
        log('  %-28s key %.2f: v01 hand step %.2f -> %.2f deg, direction change %.1f deg | v02 hand step %.2f -> %.2f deg, direction change %.1f deg' % (
            label, dial, *res[0], *res[1]))


def _js(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (Vector, Quaternion)):
        return list(o)
    return str(o)


with open(os.path.join(T.EVID, 'RA_tip_measure_%s.json' % TAG), 'w') as f:
    json.dump(J, f, indent=1, default=_js)
np.savez_compressed(os.path.join(T.EVID, 'RA_tip_measure_%s.npz' % TAG), **NPZ)
with open(os.path.join(T.EVID, 'RA_tip_verify_%s_log.txt' % TAG), 'w', encoding='utf-8') as f:
    f.write('\n'.join(LOG) + '\n')
print('wrote', os.path.join(T.EVID, 'RA_tip_verify_%s_log.txt' % TAG))
