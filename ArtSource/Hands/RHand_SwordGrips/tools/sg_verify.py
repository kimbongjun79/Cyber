"""Read-only verification of RHand_SwordGrips_v01.blend (reopen with Python auto-run off; nothing is saved).

  blender -b --factory-startup --disable-autoexec RHand_SwordGrips_v01.blend --python tools/sg_verify.py [-- quick]

Checks on the evaluated meshes (Armature + DQ preserve volume; GLB katana as imported):
  hand vertices inside the katana, hand/katana triangle intersections, hand self intersections (non-adjacent
  triangles, by region), per-phalanx contact gap, index/thumb clearance to the guard, sword-in-hand drift,
  0 -> 1 -> 0 round trips for both dials, blade/camera angles.
"""
import bpy, os, sys, math, json
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sg_lib as L

QUICK = '--' in sys.argv and 'quick' in sys.argv[sys.argv.index('--'):]
scn = bpy.context.scene
rig = bpy.data.objects[L.RIG]
mesh = bpy.data.objects[L.MESH]
sword = bpy.data.objects[L.SWORD]
cam = bpy.data.objects[L.CAM_FP]

print('== file state')
print('python auto-run enabled:', bpy.context.preferences.filepaths.use_scripts_auto_execute)
print('autoexec blocked something:', bpy.app.driver_namespace is not None and getattr(bpy.app, 'autoexec_fail', None))
print('active scene:', bpy.context.scene.name, '| active object:', bpy.context.view_layer.objects.active.name,
      '| selected:', [o.name for o in bpy.context.view_layer.objects if o.select_get()])
print('properties editor tabs saved:', sorted({a.spaces.active.context for s in bpy.data.screens for a in s.areas if a.type == 'PROPERTIES'}))
print('RHand_Rig object constraints:', [(c.name, c.type, c.use_eval_time, round(c.eval_time, 3)) for c in rig.constraints])
drv = rig.animation_data.drivers
print('drivers:', len(drv), 'types', sorted({d.driver.type for d in drv}), 'all valid', all(d.driver.is_valid for d in drv),
      'targets', sorted({v.targets[0].data_path for d in drv for v in d.driver.variables}))
print('deform bones:', len([b for b in rig.data.bones if b.use_deform]), '| hand verts/faces', len(mesh.data.vertices), len(mesh.data.polygons))
print('sword parent:', sword.parent.name, sword.parent_type, sword.parent_bone, '| sword source:', sword.get('sg_source'))
print('sword mesh verts/tris:', len(sword.data.vertices), sum(len(p.vertices) - 2 for p in sword.data.polygons),
      '| images packed:', [(i.name, i.size[:]) for i in bpy.data.images if i.packed_file])

groups = L.dominant_groups(mesh)
region = []
for g in groups:
    if g is None:
        region.append('none')
    elif g.startswith('Thumb'):
        region.append('thumb')
    elif g in ('Hand.R', L.STUMP):
        region.append('palm')
    else:
        region.append(g.split('_')[0].lower())
idx_of = {}
for i, g in enumerate(groups):
    idx_of.setdefault(g, []).append(i)

sco_local = np.array([v.co[:] for v in sword.data.vertices])
sword.data.calc_loop_triangles()
stris = [tuple(t.vertices) for t in sword.data.loop_triangles]
sfield = L.SignedField(sco_local, stris)
# guard: sword faces between the guard faces (z 56..64 mm) outside the fuchi radius
guard_tris = [t for t in stris if all(0.0555 <= sco_local[i][2] <= 0.0645 for i in t)]
guard_bvh = BVHTree.FromPolygons([Vector(c) for c in sco_local], guard_tris, all_triangles=True)
sbvh_local = BVHTree.FromPolygons([Vector(c) for c in sco_local], stris, all_triangles=True)
near_local = sco_local[(sco_local[:, 2] > -0.19) & (sco_local[:, 2] < 0.066)]   # handle, fittings, guard


def state(close, pose):
    L.set_dials(close=close, pose=pose)
    co, tris = L.eval_coords(mesh, 'WORLD')
    Sw = Matrix(sword.matrix_world)
    Sinv = np.array(Sw.inverted())
    cs = co @ Sinv[:3, :3].T + Sinv[:3, 3]           # hand in sword-local space
    return co, tris, cs, Sw


def sword_into_hand(hbvh, tris):
    """signed distance of katana handle/guard vertices to the closed hand surface; per dominant bone group."""
    per = {}
    for p in near_local:
        hit = hbvh.find_nearest(Vector(p), 0.03)
        if hit[0] is None:
            continue
        d = hit[3] if (Vector(p) - hit[0]).dot(hit[1]) >= 0 else -hit[3]
        g = groups[tris[hit[2]][0]]
        per[g] = min(per.get(g, 1.0), d)
    return per


def analyse(close, pose, detail=False):
    co, tris, cs, Sw = state(close, pose)
    sd = sfield.sd_many(cs, limit=0.03)
    inside = sd < -0.0005
    hbvh = BVHTree.FromPolygons([Vector(c) for c in cs], tris, all_triangles=True)
    hs = hbvh.overlap(sbvh_local)
    hs_regions = sorted({region[tris[i][0]] for i, _ in hs})
    s2h = sword_into_hand(hbvh, tris)
    selfx = L.self_overlaps(co, tris)
    pairs = {}
    for i, j in selfx:
        k = '|'.join(sorted((region[tris[i][0]], region[tris[j][0]])))
        pairs[k] = pairs.get(k, 0) + 1
    depth = 0.0
    if hs:                                    # crossing faces with no vertex inside: sample both faces to get the depth
        W = [(a / 6, b / 6, 1 - (a + b) / 6) for a in range(7) for b in range(7 - a)]
        for i, j in hs:
            A = [Vector(cs[v]) for v in tris[i]]
            for w in W:
                p = A[0] * w[0] + A[1] * w[1] + A[2] * w[2]
                depth = max(depth, -sfield.sd(p, 0.01))
            B = [Vector(sco_local[v]) for v in stris[j]]
            for w in W:
                p = B[0] * w[0] + B[1] * w[1] + B[2] * w[2]
                hit = hbvh.find_nearest(p, 0.01)
                if hit[0] is not None and (p - hit[0]).dot(hit[1]) < 0:
                    depth = max(depth, hit[3])
    out = dict(close=close, pose=pose, min_sd_hand_to_sword_mm=round(float(sd.min()) * 1000, 2),
               min_sd_sword_to_hand_mm=round(min(s2h.values(), default=1.0) * 1000, 2), verts_deeper_0_5mm=int(inside.sum()),
               hand_sword_tri_pairs=len(hs), hand_sword_regions=hs_regions, crossing_depth_sampled_mm=round(depth * 1000, 3),
               self_tri_pairs=len(selfx), self_by_region=pairs)
    if detail:
        gaps = {}
        for f, bones in L.FINGERS.items():
            gaps[f] = [round(min(float(sfield.sd_many(cs[idx_of[b]], 0.05).min()), s2h.get(b, 1.0)) * 1000, 2) for b in bones]
        out['phalanx_gap_two_sided_mm'] = gaps
        gd = {}
        for i, p in enumerate(cs):
            hit = guard_bvh.find_nearest(Vector(p), 0.1)
            if hit[0] is not None:
                gd[groups[i]] = min(gd.get(groups[i], 1.0), hit[3])
        g_min = min(gd, key=gd.get)
        out['hand_to_guard_mm'] = [round(gd[g_min] * 1000, 2), g_min]
        out['palm_gap_two_sided_mm'] = round(min(float(sfield.sd_many(cs[idx_of['Hand.R']], 0.05).min()), s2h.get('Hand.R', 1.0)) * 1000, 2)
    return out, co, Sw


print('\n== GRIP CLOSE sweep (0 -> 1 step 0.02) at SWORD POSE 0 / 0.5 / 1')
worst = []
for pose in (0.0, 0.5, 1.0):
    for k in range(0, 51, 1 if not QUICK else 5):
        c = k / 50
        r, _, _ = analyse(c, pose)
        worst.append(r)
        if r['hand_sword_tri_pairs'] or r['self_tri_pairs'] or r['verts_deeper_0_5mm'] or k % 25 == 0:
            print(json.dumps(r))
print('\n== SWORD POSE sweep (0 -> 1 step 0.02) at GRIP CLOSE 1 / 0.5 / 0')
for close in (1.0, 0.5, 0.0):
    for k in range(0, 51, 1 if not QUICK else 5):
        p = k / 50
        r, _, _ = analyse(close, p)
        worst.append(r)
        if r['hand_sword_tri_pairs'] or r['self_tri_pairs'] or r['verts_deeper_0_5mm'] or k % 25 == 0:
            print(json.dumps(r))
print('\nSWEEP SUMMARY: states', len(worst), '| min signed distance hand->sword (mm)', min(r['min_sd_hand_to_sword_mm'] for r in worst),
      '| sword->hand (mm)', min(r['min_sd_sword_to_hand_mm'] for r in worst),
      '| states with hand vertices >0.5 mm inside sword', sum(1 for r in worst if r['verts_deeper_0_5mm']),
      '| states with hand/sword triangle intersections', sum(1 for r in worst if r['hand_sword_tri_pairs']),
      '| states with hand self intersections', sum(1 for r in worst if r['self_tri_pairs']))

print('\n== grip states (detail)')
for c, p in ((0, 0), (0.5, 0), (1, 0), (0, 1), (0.5, 1), (1, 1), (1, 0.5), (0.5, 0.5)):
    r, _, _ = analyse(c, p, detail=True)
    print(json.dumps(r))

print('\n== sword in hand: socket-relative sword matrix vs dials (should not drift)')
ref = None
drift = 0.0
for c, p in ((1, 0), (1, 0.25), (1, 0.5), (1, 0.75), (1, 1), (0, 0), (0, 1), (0.5, 0.5)):
    L.set_dials(close=c, pose=p)
    rel = (rig.matrix_world @ rig.pose.bones['Hand.R'].matrix).inverted() @ sword.matrix_world
    if ref is None:
        ref = rel.copy()
    drift = max(drift, max(abs(a - b) for ra, rb in zip(rel, ref) for a, b in zip(ra, rb)))
print('max sword-vs-palm matrix drift over dial states:', drift)

print('\n== round trips (same dial value up and down must give the same mesh)')
for name, seq in (('close', [(c, 0.0) for c in (0, 0.25, 0.5, 0.75, 1, 0.75, 0.5, 0.25, 0)]),
                  ('pose', [(1.0, p) for p in (0, 0.25, 0.5, 0.75, 1, 0.75, 0.5, 0.25, 0)])):
    seen = {}
    dev = 0.0
    for c, p in seq:
        L.set_dials(close=c, pose=p)
        co, _ = L.eval_coords(mesh, 'WORLD')
        key = (c, p)
        if key in seen:
            dev = max(dev, float(np.abs(seen[key] - co).max()))
        else:
            seen[key] = co
    print('%s 0->1->0 max vertex deviation (m): %.3g' % (name, dev))
L.set_dials(close=0.0, pose=0.0)
co0, _ = L.eval_coords(mesh, 'WORLD')
L.set_dials(close=1.0, pose=1.0)
co1, _ = L.eval_coords(mesh, 'WORLD')
print('dial response: max vertex move (close,pose) 0,0 -> 1,1 = %.4f m' % float(np.linalg.norm(co1 - co0, axis=1).max()))

print('\n== first-person camera measurements (camera %s, vertical FOV %.1f deg)' % (cam.name, math.degrees(cam.data.angle_y)))
fwd = (cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
up = (cam.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
right = fwd.cross(up)
co_s = np.array([v.co[:] for v in sword.data.vertices])
tip_local = Vector(co_s[np.argmax(co_s[:, 2])])
from bpy_extras.object_utils import world_to_camera_view
for p in (0.0, 0.5, 1.0):
    L.set_dials(close=1.0, pose=p)
    Sw = sword.matrix_world
    grip = Sw.translation
    tip = Sw @ tip_local
    blade = (tip - grip).normalized()
    axis = (Sw.to_3x3() @ Vector((0, 0, 1))).normalized()
    edge = (Sw.to_3x3() @ Vector((0, -1, 0))).normalized()
    flat = (Sw.to_3x3() @ Vector((1, 0, 0))).normalized()
    elev = math.degrees(math.asin(max(-1, min(1, blade.dot(up)))))
    yaw = math.degrees(math.atan2(blade.dot(right), blade.dot(fwd)))
    sc_t = world_to_camera_view(scn, cam, tip)
    sc_g = world_to_camera_view(scn, cam, grip)
    print('SWORD POSE %.1f: grip->tip vs camera forward %.2f deg (elevation %.2f, yaw %.2f [+ = right]); handle axis vs forward %.2f deg; '
          'blade flat normal vs view axis %.1f deg; edge points %s (cam right/up/fwd); tip on screen (%.3f, %.3f), grip on screen (%.3f, %.3f)' % (
              p, math.degrees(blade.angle(fwd)), elev, yaw, math.degrees(axis.angle(fwd)),
              math.degrees(min(flat.angle(fwd), flat.angle(-fwd))),
              tuple(round(edge.dot(v), 2) for v in (right, up, fwd)), sc_t.x, sc_t.y, sc_g.x, sc_g.y))
pv = json.loads(rig['sg_pose_values'])
print('wrist ulnar deviation (Hand.R vs Forearm_Stump.R) normal / forward: %.1f / %.1f deg' % tuple(pv['wrist_dev_deg']))
L.set_dials(close=1.0, pose=0.0)
print('verify done')
