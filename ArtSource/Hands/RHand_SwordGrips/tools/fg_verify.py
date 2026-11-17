"""Read-only verification of a RHand_SwordGrips blend (v02 firm grip; also runs on v01 for the comparison numbers).
Open with Python auto-run disabled; nothing is saved.

  blender -b --factory-startup --disable-autoexec <blend> --python tools/fg_verify.py -- [quick]

Prints: file/UI state, drivers (rig + shape key), the katana's world matrices (to diff v01 vs v02), the
GRIP CLOSE sweep (0..1 step 0.02) at SWORD POSE 0/0.5/1 and the SWORD POSE sweep (0..1 step 0.02) at GRIP CLOSE
1/0.5/0 with hand/katana triangle intersections, min signed distances and hand self intersections; joint angle
ranges over the close sweep (hyperextension / twist check); contact / spacing detail (fg_lib method) at the grasp;
round trips; katana drift vs the palm.
"""
import bpy, os, sys, math, json, hashlib
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sg_lib as L
import fg_lib as F

QUICK = '--' in sys.argv and 'quick' in sys.argv[sys.argv.index('--'):]
STEP = 5 if QUICK else 1
S = F.Scene()
rig, mesh, sword = S.rig, S.mesh, S.sword
cam = bpy.data.objects[L.CAM_FP]

print('== file state')
print('file:', bpy.data.filepath)
print('python auto-run enabled:', bpy.context.preferences.filepaths.use_scripts_auto_execute)
print('active scene:', bpy.context.scene.name, '| active object:', bpy.context.view_layer.objects.active.name,
      '| selected:', [o.name for o in bpy.context.view_layer.objects if o.select_get()])
print('properties editor tabs saved:', sorted({a.spaces.active.context for s in bpy.data.screens for a in s.areas if a.type == 'PROPERTIES'}))
print('RHand_Rig object constraints:', [(c.name, c.type, c.use_eval_time, round(c.eval_time, 3)) for c in rig.constraints])
drv = list(rig.animation_data.drivers)
print('rig drivers:', len(drv), 'types', sorted({d.driver.type for d in drv}), 'all valid', all(d.driver.is_valid for d in drv),
      'targets', sorted({v.targets[0].data_path for d in drv for v in d.driver.variables}))
sk = mesh.data.shape_keys
if sk:
    sd = list(sk.animation_data.drivers) if sk.animation_data else []
    print('shape keys:', [(k.name, round(k.value, 3), k.mute) for k in sk.key_blocks])
    for d in sd:
        print('shape key driver:', d.data_path, d.driver.type, 'valid', d.driver.is_valid, 'expression-free', d.driver.type != 'SCRIPTED',
              'target', [v.targets[0].data_path for v in d.driver.variables],
              'mapping keys', [(round(k.co.x, 3), round(k.co.y, 3)) for k in d.keyframe_points])
else:
    print('shape keys: none')
print('MCP rotation modes:', {b: rig.pose.bones[b].rotation_mode for b in F.MCP_ZYX})
print('deform bones:', len([b for b in rig.data.bones if b.use_deform]), '| hand verts/faces', len(mesh.data.vertices), len(mesh.data.polygons),
      '| face sizes', {n: sum(1 for p in mesh.data.polygons if len(p.vertices) == n) for n in (3, 4, 5)},
      '| verts without weights', sum(1 for v in mesh.data.vertices if not v.groups))
print('hand UV layers:', [u.name for u in mesh.data.uv_layers], '| materials:', [m.name for m in mesh.data.materials])
sco = np.array([v.co[:] for v in sword.data.vertices], dtype=np.float32)
print('sword parent:', sword.parent.name, sword.parent_type, sword.parent_bone, '| source:', sword.get('sg_source'),
      '| verts/tris', len(sword.data.vertices), sum(len(p.vertices) - 2 for p in sword.data.polygons),
      '| mesh coords sha256', hashlib.sha256(sco.tobytes()).hexdigest()[:16],
      '| bbox mm', (sco.min(0) * 1000).round(2).tolist(), (sco.max(0) * 1000).round(2).tolist())
print('FP camera matrix_world:', [[round(x, 6) for x in r] for r in cam.matrix_world])
print('\n== katana world placement (close 1)')
for p in (0.0, 0.25, 0.5, 0.75, 1.0):
    L.set_dials(close=1.0, pose=p)
    M = sword.matrix_world
    print('pose %.2f katana world translation %s  quaternion %s' % (p, [round(x, 6) for x in M.translation],
          [round(x, 6) for x in M.to_quaternion()]))


def sweep_state(c, p):
    L.set_dials(close=c, pose=p)
    r = S.report(full=False)
    r.update(close=round(c, 3), pose=round(p, 3))
    return r


worst = []
print('\n== GRIP CLOSE sweep (0 -> 1 step 0.02) at SWORD POSE 0 / 0.5 / 1')
for p in (0.0, 0.5, 1.0):
    for k in range(0, 51, STEP):
        r = sweep_state(k / 50, p)
        worst.append(r)
        if k % 25 == 0 or r['hand_sword_tri_pairs'] or r['self_tri_pairs']:
            print(json.dumps(r))
print('\n== SWORD POSE sweep (0 -> 1 step 0.02) at GRIP CLOSE 1 / 0.5 / 0')
for c in (1.0, 0.5, 0.0):
    for k in range(0, 51, STEP):
        r = sweep_state(c, k / 50)
        worst.append(r)
        if k % 25 == 0 or r['hand_sword_tri_pairs'] or r['self_tri_pairs']:
            print(json.dumps(r))
print('\nSWEEP SUMMARY: states', len(worst),
      '| min signed distance hand->katana (mm)', min(r['min_sd_hand_to_sword_mm'] for r in worst),
      '| katana->hand (mm)', min(r['min_sd_sword_to_hand_mm'] for r in worst),
      '| states with hand/katana triangle intersections', sum(1 for r in worst if r['hand_sword_tri_pairs']),
      '| states with hand self intersections', sum(1 for r in worst if r['self_tri_pairs']))

print('\n== joint angles over the GRIP CLOSE sweep (pose 0): local rotation of each bone vs its rest, degrees')


def local_euler(pb):
    rest = pb.bone.matrix_local
    if pb.parent:
        loc = (pb.parent.matrix @ (pb.parent.bone.matrix_local.inverted() @ rest)).inverted() @ pb.matrix
    else:
        loc = rest.inverted() @ pb.matrix
    return [math.degrees(a) for a in loc.to_euler('ZYX' if pb.name in F.MCP_ZYX else 'XYZ')]


rng = {}
for k in range(0, 51, STEP):
    L.set_dials(close=k / 50, pose=0.0)
    for b in L.FINGER_BONES:
        e = local_euler(rig.pose.bones[b])
        lo, hi = rng.get(b, ([1e9] * 3, [-1e9] * 3))
        rng[b] = ([min(a, x) for a, x in zip(lo, e)], [max(a, x) for a, x in zip(hi, e)])
for b, (lo, hi) in rng.items():
    print('%-16s x %6.1f..%6.1f  y %6.1f..%6.1f  z %6.1f..%6.1f' % (b, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))

print('\n== grasp detail (fg_lib method: contact = hand surface within 0.5 mm of the katana surface, sampled)')
for c, p in ((1.0, 0.0), (1.0, 0.5), (1.0, 1.0), (0.5, 0.0), (0.0, 0.0)):
    L.set_dials(close=c, pose=p)
    r = S.report(full=True)
    r.update(close=c, pose=p)
    print(json.dumps(r))

print('\n== katana in hand: palm-relative katana matrix over dial states (should not drift)')
ref, drift = None, 0.0
for c, p in ((1, 0), (1, 0.25), (1, 0.5), (1, 0.75), (1, 1), (0, 0), (0, 1), (0.5, 0.5)):
    L.set_dials(close=c, pose=p)
    rel = (rig.matrix_world @ rig.pose.bones['Hand.R'].matrix).inverted() @ sword.matrix_world
    if ref is None:
        ref = rel
    drift = max(drift, max(abs(a - b) for ra, rb in zip(rel, ref) for a, b in zip(ra, rb)))
print('max katana-vs-palm matrix drift over dial states:', drift)

print('\n== round trips (same dial value up and down must give the same mesh)')
for name, seq in (('close', [(c, 0.0) for c in (0, 0.25, 0.5, 0.7, 0.85, 1, 0.85, 0.7, 0.5, 0.25, 0)]),
                  ('pose', [(1.0, p) for p in (0, 0.25, 0.5, 0.75, 1, 0.75, 0.5, 0.25, 0)])):
    seen, dev = {}, 0.0
    for c, p in seq:
        L.set_dials(close=c, pose=p)
        co, _ = L.eval_coords(mesh, 'WORLD')
        key = (c, p)
        if key in seen:
            dev = max(dev, float(np.abs(co - seen[key]).max()))
        else:
            seen[key] = co
    print('%s 0->1->0 max vertex deviation (m): %.3g' % (name, dev))
if sk:
    for c in (0.0, 0.45, 0.5, 0.6, 0.7, 1.0):
        L.set_dials(close=c, pose=0.0)
        print('GRIP CLOSE %.2f -> FG_GripConform value %.4f' % (c, sk.key_blocks[-1].value))
L.set_dials(close=1.0, pose=0.0)
print('verify done')
