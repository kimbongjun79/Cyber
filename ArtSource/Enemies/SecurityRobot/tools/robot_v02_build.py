# SecurityRobot v02 build: quality pass on top of v01 (aim pose, gun-arm geometry, hard-surface weights, UV for the barrel,
# normal-map rebake, preview scenes). Isolated background Blender only (never the user's live session):
#   blender -b --factory-startup --disable-autoexec --python tools/robot_v02_build.py -- STEP [STEP ...]
# READ-ONLY inputs : SecurityRobot_v01.blend, VARCO_raw/*, Textures/SR_*_4K|2K.png (v01), work/joints.json
# WRITTEN outputs  : SecurityRobot_v02.blend, Export/SecurityRobot_v02.fbx, Textures/SR_v02_*.png, work/v02/*
# Every save goes through save(), which refuses any path that is not a v02 output.
import bpy, bmesh, sys, os, json, math, importlib.util
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

T = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(T)
V01_BLEND = os.path.join(ROOT, 'SecurityRobot_v01.blend')                 # read-only source
V02_BLEND = os.path.join(ROOT, 'SecurityRobot_v02.blend')
RAW_GLB = os.path.join(ROOT, 'VARCO_raw', 'Robot_VARCO_raw_A_b912ec38.glb')
JOINTS = os.path.join(ROOT, 'work', 'joints.json')                        # v01 build facts (read-only here)
WORK = os.path.join(ROOT, 'work', 'v02'); os.makedirs(WORK, exist_ok=True)
FACTS = os.path.join(WORK, 'v02_facts.json')
TEX_DIR = os.path.join(ROOT, 'Textures')
FBX_OUT = os.path.join(ROOT, 'Export', 'SecurityRobot_v02.fbx')
CLIPS = ('Robot_Idle', 'Robot_AimTelegraph', 'Robot_Fire', 'Robot_Hit', 'Robot_Exit')

# v01 pose helpers (Poser, body_idle, recoil, jolt, body_kneel, ...). Only pure functions are used; v01 step_* (which save to
# the v01 path) are never called from here.
_spec = importlib.util.spec_from_file_location('robot_build_v01', os.path.join(T, 'robot_build.py'))
rb = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(rb)

def save():
    path = bpy.data.filepath if bpy.data.filepath else V02_BLEND
    assert os.path.normcase(os.path.abspath(V02_BLEND)) != os.path.normcase(os.path.abspath(V01_BLEND))
    bpy.ops.wm.save_as_mainfile(filepath=V02_BLEND, compress=True)
    print('saved', V02_BLEND)

def facts():
    return json.load(open(FACTS)) if os.path.exists(FACTS) else {}

def put_facts(key, val):
    f = facts(); f[key] = val
    json.dump(f, open(FACTS, 'w'), indent=1)

def open_v02():
    if os.path.normcase(bpy.data.filepath or '') != os.path.normcase(V02_BLEND):
        bpy.ops.wm.open_mainfile(filepath=V02_BLEND)
    set_active_scene(bpy.data.scenes['SecurityRobot'])        # build steps work on the export scene; the saved file opens on the preview
    assert bpy.context.scene.name == 'SecurityRobot', bpy.context.scene.name

def tris(me):
    me.calc_loop_triangles(); return len(me.loop_triangles)

def import_raw():
    """VARCO 30k GLB aligned exactly like v01 prep (scale + shift from joints.json)."""
    info = json.load(open(JOINTS))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=RAW_GLB)
    new = [o for o in bpy.data.objects if o not in before]
    raw = next(o for o in new if o.type == 'MESH')
    for o in new:
        if o is not raw:
            bpy.data.objects.remove(o, do_unlink=True)
    raw.name = raw.data.name = 'SR_RawHigh'
    raw.data.transform(Matrix.Scale(info['scale'], 4) @ Matrix.Translation(Vector(info['shift'])))
    raw.matrix_world = Matrix.Identity(4)
    return raw

def components(bm):
    """Connected face sets. The VARCO GLB is split at every UV seam, so a component is exactly one UV island."""
    bm.faces.ensure_lookup_table()
    seen = set(); out = []
    for f in bm.faces:
        if f.index in seen:
            continue
        seen.add(f.index); stack = [f]; cf = []
        while stack:
            g = stack.pop(); cf.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index); stack.append(h)
        out.append(cf)
    return out

def comp_info(faces, uvl, E, d):
    vs = {v for f in faces for v in f.verts}
    co = np.array([v.co[:] for v in vs])
    uv = np.array([l[uvl].uv[:] for f in faces for l in f.loops])
    ax = (co - np.array(E[:])) @ np.array(d[:])
    a3 = sum(f.calc_area() for f in faces)
    auv = 0.0
    for f in faces:
        u = [l[uvl].uv for l in f.loops]
        for i in range(1, len(u) - 1):
            auv += abs((u[i].x - u[0].x) * (u[i + 1].y - u[0].y) - (u[i + 1].x - u[0].x) * (u[i].y - u[0].y)) / 2
    return {'c': co.mean(0), 'axmin': ax.min(), 'axmax': ax.max(), 'uvmin': uv.min(0), 'uvmax': uv.max(0),
            'dens': math.sqrt(auv / max(a3, 1e-12)), 'n': len(faces)}

# ---------------------------------------------------------------- init: copy v01 -> v02 (v01 is only ever opened, never saved)
def step_init():
    bpy.ops.wm.open_mainfile(filepath=V01_BLEND)
    bpy.ops.wm.save_as_mainfile(filepath=V02_BLEND, compress=True)
    put_facts('init', {'from': os.path.basename(V01_BLEND)})
    print('v02 created from v01')

# ---------------------------------------------------------------- arm: restore the raw (undecimated) right-arm armour, clean cuff
ARM_X = -0.39          # right-arm islands: centroid x below this (Blender, character right = -x), z above 1.3
HAND_AX = 0.285        # raw islands that start beyond this axial distance from the elbow are wrist joint / hand (removed)
CUFF_AX = 0.25         # restored forearm armour is bisected here: collar face 8.1 cm behind the ball pivot, an open socket
NECK_AX = 0.14         # shroud / clamp ring start this far in front of the ball pivot (v01: 0.03); muzzle stays at 0.35

def step_arm():
    open_v02()
    info = json.load(open(JOINTS)); A = {k: Vector(v) for k, v in info['arm'].items()}
    E, d, P = A['elbow'], A['axis'], A['pivot']
    body = bpy.data.objects['SR_Body']
    raw = import_raw()
    n0 = tris(body.data)
    # --- classify islands
    bmr = bmesh.new(); bmr.from_mesh(raw.data); uvr = bmr.loops.layers.uv.active
    rc = [(c, comp_info(c, uvr, E, d)) for c in components(bmr)]
    arm_r = [(c, i) for c, i in rc if i['c'][0] < ARM_X and i['c'][2] > 1.3]
    keep_r = [(c, i) for c, i in arm_r if i['axmin'] < HAND_AX]
    hand_r = [(c, i) for c, i in arm_r if i['axmin'] >= HAND_AX]
    bmb = bmesh.new(); bmb.from_mesh(body.data); uvb = bmb.loops.layers.uv.active
    bmb.faces.layers.int.new('sr_part')
    dens_med = np.median([comp_info(c, uvb, E, d)['dens'] for c in components(bmb)])
    kill_faces, parts, collar, matched, raw_hit = [], [], [], 0, set()
    for c in components(bmb):
        i = comp_info(c, uvb, E, d)
        if i['dens'] < 0.05 * dens_med:                       # v01 added barrel parts (UV squeezed into a 12-texel patch)
            (collar if i['axmax'] < 0.335 and i['axmin'] > 0.24 else parts).append(c)
            continue
        if not (i['c'][0] < ARM_X + 0.03 and i['c'][2] > 1.3):
            continue
        # same island in the raw GLB = same UV footprint (decimation keeps island borders). Islands the v01 hand cut shrank do
        # not match by footprint, but every v01 island left of ARM_X is re-supplied by the raw restore (or is hand residue).
        dist = [float(np.abs(ri['uvmin'] - i['uvmin']).sum() + np.abs(ri['uvmax'] - i['uvmax']).sum()) for _, ri in arm_r]
        k = int(np.argmin(dist))
        if dist[k] < 0.01:
            kill_faces += c; matched += 1; raw_hit.add(k)
        elif i['c'][0] < ARM_X:
            kill_faces += c; matched += 1
    for k, (c, ri) in enumerate(arm_r):
        if k not in raw_hit and ri['axmin'] < HAND_AX:
            print('note raw arm island without v01 counterpart (was removed by the v01 hand cut?) axmin %.3f axmax %.3f faces %d' % (ri['axmin'], ri['axmax'], ri['n']))
    print('raw arm islands', len(arm_r), 'restored', len(keep_r), 'hand/wrist dropped', len(hand_r),
          'v01 arm islands replaced', matched, 'v01 collar comps', len(collar), 'barrel part comps', len(parts))
    kill_faces += [f for c in collar for f in c]
    # weights for the restored verts: copy from the nearest v01 VARCO arm surface before it is removed (barrel parts excluded,
    # their Barrel_R weights must not leak onto the cuff); the hard-surface weight pass later overrides the arm chain anyway
    src = bpy.data.objects.new('_wsrc', body.data.copy()); bpy.context.scene.collection.objects.link(src)
    sbm = bmesh.new(); sbm.from_mesh(src.data); sdg = sbm.verts.layers.deform.active
    bar = {body.vertex_groups['Barrel_R'].index, body.vertex_groups['BarrelKick_R'].index}
    bmesh.ops.delete(sbm, geom=[f for f in sbm.faces if any(sum(v[sdg].get(g, 0.0) for g in bar) > 0.5 for v in f.verts)], context='FACES')
    sbm.to_mesh(src.data); sbm.free()
    # the v01 barrel parts are rebuilt below (same pivot / axis / 0.35 m muzzle, longer neck so the barrel can turn on the ball)
    kill_faces += [f for c in parts for f in c]
    bmesh.ops.delete(bmb, geom=list(set(kill_faces)), context='FACES')
    loose = [v for v in bmb.verts if not v.link_faces]
    bmesh.ops.delete(bmb, geom=loose, context='VERTS')
    bmb.to_mesh(body.data); bmb.free()
    # --- the restored raw islands, bisected at the cuff
    keep_faces = {f.index for c, _ in keep_r for f in c}
    bmesh.ops.delete(bmr, geom=[f for f in bmr.faces if f.index not in keep_faces], context='FACES')
    bmesh.ops.delete(bmr, geom=[v for v in bmr.verts if not v.link_faces], context='VERTS')
    cuff_c = E + d * CUFF_AX
    geom = bmr.verts[:] + bmr.edges[:] + bmr.faces[:]
    bmesh.ops.bisect_plane(bmr, geom=geom, plane_co=cuff_c, plane_no=d, clear_outer=True)
    ring = [v for v in bmr.verts if abs((v.co - cuff_c).dot(d)) < 1e-5]
    rr = [((v.co - cuff_c) - d * (v.co - cuff_c).dot(d)).length for v in ring]      # radius about the barrel axis (coaxial collar)
    print('cuff ring verts', len(ring), 'radius about barrel axis max %.4f mean %.4f' % (max(rr), sum(rr) / len(rr)))
    arm_me = bpy.data.meshes.new('_arm'); bmr.to_mesh(arm_me); bmr.free()
    arm_o = bpy.data.objects.new('_arm', arm_me); bpy.context.scene.collection.objects.link(arm_o)
    arm_me.materials.clear(); arm_me.materials.append(body.data.materials[0])
    for g in body.vertex_groups:
        arm_o.vertex_groups.new(name=g.name)
    src_o = src
    mod = arm_o.modifiers.new('wt', 'DATA_TRANSFER'); mod.object = src_o
    mod.use_vert_data = True; mod.data_types_verts = {'VGROUP_WEIGHTS'}; mod.vert_mapping = 'POLYINTERP_NEAREST'
    mod.layers_vgroup_select_src = 'ALL'; mod.layers_vgroup_select_dst = 'NAME'
    bpy.context.view_layer.objects.active = arm_o
    bpy.ops.object.modifier_apply(modifier=mod.name)
    restored_tris = tris(arm_me)
    # --- collar: forearm-side ring covering the cuff cut, closed toward the ball
    rad = max(rr) + 0.004
    collar_me = bpy.data.meshes.new('_collar'); bm = bmesh.new()
    rb.cyl(bm, cuff_c - d * 0.022, cuff_c + d * 0.008, rad, 24)
    rb.cyl(bm, cuff_c - d * 0.004, cuff_c + d * 0.010, rad + 0.004, 24)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if e.is_manifold and e.calc_face_angle(0) > math.radians(35):
            e.smooth = False
    bm.to_mesh(collar_me); bm.free()
    collar_o = bpy.data.objects.new('SR_Collar', collar_me); bpy.context.scene.collection.objects.link(collar_o)
    collar_me.uv_layers.new(name=body.data.uv_layers.active.name)
    collar_me.materials.append(body.data.materials[0])
    collar_o.vertex_groups.new(name='Forearm_R').add(range(len(collar_me.vertices)), 1.0, 'REPLACE')
    collar_me.attributes.new('sr_part', 'INT', 'FACE').data.foreach_set('value', [1] * len(collar_me.polygons))
    # --- gun parts. v01 started the shroud 3 cm in front of the ball pivot and the collar face sat 1.3 cm behind it, so any wrist
    # bend over ~45 deg swung barrel parts into the collar; the runtime IK bends the wrist 23 deg at the forward aim and up to
    # 124 deg at the preview directions (Left90). At 124 deg the neck surface reaches 0.559 a + 0.0166 m behind the pivot at radius
    # 0.829 a - 0.011, so with the ~7 cm collar the face must sit > 7.5 cm behind it: the armour ends at CUFF_AX (face 8.1 cm), the ball
    # rides on a stem + flange from the collar (radius 1.3 / 3 cm, inside the neck's sweep), and a slim neck carries the shroud
    # out to NECK_AX. Pivot, axis and the 0.35 m muzzle are unchanged.
    made = [collar_o]
    def at(t):
        return P + d * t
    def part(name, build, group, kind):
        me_ = bpy.data.meshes.new(name); bm_ = bmesh.new(); build(bm_)
        for f in bm_.faces:
            f.smooth = True
        bm_.to_mesh(me_); bm_.free()
        o = bpy.data.objects.new(name, me_); bpy.context.scene.collection.objects.link(o)
        me_.uv_layers.new(name=body.data.uv_layers.active.name); me_.materials.append(body.data.materials[0])
        o.vertex_groups.new(name=group).add(range(len(me_.vertices)), 1.0, 'REPLACE')
        me_.attributes.new('sr_part', 'INT', 'FACE').data.foreach_set('value', [kind] * len(me_.polygons))
        made.append(o)
    part('SR_BarrelBall', lambda bm_: bmesh.ops.create_uvsphere(bm_, u_segments=16, v_segments=10, radius=0.046,
                                                                 matrix=Matrix.Translation(P)), 'Barrel_R', 2)
    part('SR_WristStem', lambda bm_: (rb.cyl(bm_, at(-0.083), at(-0.030), 0.013, 12),
                                      rb.cyl(bm_, at(-0.083), at(-0.075), 0.030, 16)), 'Forearm_R', 2)
    part('SR_BarrelNeck', lambda bm_: rb.cyl(bm_, at(0.02), at(NECK_AX + 0.01), 0.020, 16), 'Barrel_R', 2)
    part('SR_BarrelShroud', lambda bm_: (rb.cyl(bm_, at(NECK_AX), at(0.27), 0.043, 20),
                                         rb.cyl(bm_, at(NECK_AX), at(NECK_AX + 0.02), 0.047, 20)), 'Barrel_R', 1)
    part('SR_BarrelFins', lambda bm_: [rb.cyl(bm_, at(NECK_AX + 0.03 + i * 0.0145), at(NECK_AX + 0.039 + i * 0.0145), 0.051, 20)
                                       for i in range(7)], 'Barrel_R', 2)
    part('SR_BarrelInner', lambda bm_: (rb.cyl(bm_, at(0.190), at(0.312), 0.021, 16), rb.cyl(bm_, at(0.300), at(rb.BARREL_LEN), 0.029, 16),
                                        rb.cyl(bm_, at(0.318), at(0.330), 0.031, 16)), 'BarrelKick_R', 2)
    # join (body keeps its custom normals; the joined parts get their own split normals)
    for x in bpy.context.selected_objects:
        x.select_set(False)
    for o in [arm_o] + made:
        o.select_set(True)
    body.select_set(True); bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    for o in (src, raw):
        bpy.data.objects.remove(o, do_unlink=True)
    n1 = tris(body.data)
    clear_ax = (P - cuff_c).dot(d)
    put_facts('arm', {'tris_before': n0, 'tris_after': n1, 'restored_raw_tris': restored_tris, 'raw_islands_restored': len(keep_r),
                      'raw_hand_islands_dropped': len(hand_r), 'v01_islands_replaced': matched, 'cuff_ax': CUFF_AX,
                      'cuff_centre': list(cuff_c), 'cuff_radius': max(rr), 'collar_radius': rad, 'collar_front_to_pivot_m': clear_ax - 0.010})
    print('tris', n0, '->', n1, 'restored raw tris', restored_tris, 'collar r %.4f, collar front %.3f m behind the ball pivot' % (rad, clear_ax - 0.010))
    save()

# ---------------------------------------------------------------- weights: hard armour moves rigidly, bending is confined to joints
ELB = 0.035            # elbow blend half-width along the arm (m): armour shells either side stay rigid
SH_RIGID = 0.075       # upper arm is rigid from this distance below the shoulder pivot; the shoulder joint keeps its VARCO weights
SH_BLEND = 0.035
TUBE_R = 0.105         # only the arm tube (radius about the bone axis) is rigidised; the pauldron keeps its weights
CHEST_IN, CHEST_OUT = 0.12, 0.15   # |x|: chest plate free of clavicle / upper-arm pull inside CHEST_IN; the plate edge next to the
                                   # shoulder keeps its VARCO weights so it follows the arm (no upper-arm / chest-edge clash in Hit)

# ---------------------------------------------------------------- uvfold: find UV folds (triangles flipped against their own island)
# and repair the ones the v01 decimation made, by re-projecting the affected UV corners from the raw 30k (whose UV space the
# VARCO textures are painted in), so the textures stay valid. Whole-island mirroring is legal and left alone; folds that already
# exist in the raw GLB are VARCO's own and are only reported.
def uv_folds(me, use=None):
    uvd = me.uv_layers.active.data
    parent = list(range(len(me.polygons)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    owner = {}
    for p in me.polygons:
        for li in p.loop_indices:
            k = (me.loops[li].vertex_index, round(uvd[li].uv.x, 6), round(uvd[li].uv.y, 6))
            if k in owner:
                parent[find(p.index)] = find(owner[k])
            else:
                owner[k] = p.index
    area = np.zeros(len(me.polygons))
    for p in me.polygons:
        u = [uvd[li].uv for li in p.loop_indices]
        area[p.index] = sum((u[i].x * u[(i + 1) % len(u)].y - u[(i + 1) % len(u)].x * u[i].y) for i in range(len(u))) / 2
    isl = np.array([find(i) for i in range(len(me.polygons))])
    tot = {}
    for i, r in enumerate(isl):
        tot[r] = tot.get(r, 0.0) + area[i]
    folded = np.array([abs(area[i]) > 1e-12 and np.sign(area[i]) != np.sign(tot[isl[i]]) for i in range(len(me.polygons))])
    if use is not None:
        folded &= use
    return folded, area

def step_uvfold():
    open_v02()
    from mathutils.geometry import barycentric_transform
    body = bpy.data.objects['SR_Body']; me = body.data
    kind = part_faces(me)
    restored = np.array([p.center.x < ARM_X and p.center.z > 1.3 for p in me.polygons])
    dec = (kind == 0) & ~restored
    f0, area = uv_folds(me, dec)
    raw = import_raw()
    rf, rarea = uv_folds(raw.data)
    T2 = ATLAS * ATLAS
    before = {'decimated_folded_faces': int(f0.sum()), 'decimated_folded_texels_4k': float(np.abs(area[f0]).sum() * T2),
              'restored_raw_folded_faces': int(uv_folds(me, restored & (kind == 0))[0].sum()),
              'raw_glb_folded_faces': int(rf.sum()), 'raw_glb_folded_texels_4k': float(np.abs(rarea[rf]).sum() * T2)}
    # where: dominant bone of the folded faces
    names = {g.index: g.name for g in body.vertex_groups}
    where = {}
    for i in np.where(f0)[0]:
        v = me.vertices[me.polygons[int(i)].vertices[0]]
        g = max(v.groups, key=lambda g: g.weight) if v.groups else None
        n = names[g.group] if g else '-'
        where[n] = where.get(n, 0) + 1
    before['decimated_folds_by_bone'] = where
    # re-project the corners of the folded decimated faces from the raw surface (nearest raw triangle whose UV is closest)
    rme = raw.data; ruv = rme.uv_layers.active.data
    rme.calc_loop_triangles()
    rtris = [(t.vertices[:], [ruv[l].uv for l in t.loops]) for t in rme.loop_triangles]
    bvh = BVHTree.FromPolygons([v.co.copy() for v in rme.vertices], [t[0] for t in rtris])
    uvd = me.uv_layers.active.data
    keys = {}
    for i in np.where(f0)[0]:
        for li in me.polygons[int(i)].loop_indices:
            keys[(me.loops[li].vertex_index, round(uvd[li].uv.x, 6), round(uvd[li].uv.y, 6))] = uvd[li].uv.copy()
    newuv = {}
    for (vi, _, _), cur in keys.items():
        p = me.vertices[vi].co
        best = None
        for co, nrm, ti, dist in bvh.find_nearest_range(p, 0.006):
            vs, uvs = rtris[ti]
            a, b, c = (rme.vertices[j].co for j in vs)
            q = barycentric_transform(co, a, b, c, uvs[0].to_3d(), uvs[1].to_3d(), uvs[2].to_3d()).to_2d()
            dd = (q - cur).length
            if best is None or dd < best[0]:
                best = (dd, q)
        if best and best[0] < 0.01:
            newuv[(vi, round(cur.x, 6), round(cur.y, 6))] = best[1]
    moved = 0
    for li, l in enumerate(me.loops):
        k = (l.vertex_index, round(uvd[li].uv.x, 6), round(uvd[li].uv.y, 6))
        if k in newuv:
            uvd[li].uv = newuv[k]; moved += 1
    f1, area1 = uv_folds(me, dec)
    mid = {'decimated_folded_faces': int(f1.sum()), 'decimated_folded_texels_4k': float(np.abs(area1[f1]).sum() * T2),
           'uv_corners_reprojected': moved}
    # the folds re-projection cannot remove are inverted decimated triangles (raw UVs on a folded triangle): restore those whole
    # UV islands from the raw 30k, exactly like the right arm (same UVs, so the textures stay valid; no retopology)
    info = json.load(open(JOINTS)); A = {k: Vector(v) for k, v in info['arm'].items()}
    bmb = bmesh.new(); bmb.from_mesh(me); bmb.faces.ensure_lookup_table(); uvb = bmb.loops.layers.uv.active
    fold_idx = set(np.where(f1)[0].tolist())
    bad = [c for c in components(bmb) if any(f.index in fold_idx for f in c)]
    bmr = bmesh.new(); bmr.from_mesh(raw.data); uvr = bmr.loops.layers.uv.active
    rcs = [(c, comp_info(c, uvr, A['elbow'], A['axis'])) for c in components(bmr)]
    keep_raw, kill = set(), []
    for c in bad:
        i = comp_info(c, uvb, A['elbow'], A['axis'])
        dist = [float(np.abs(ri['uvmin'] - i['uvmin']).sum() + np.abs(ri['uvmax'] - i['uvmax']).sum()) for _, ri in rcs]
        k = int(np.argmin(dist))
        if dist[k] < 0.01:
            keep_raw.add(k); kill += c
    src = bpy.data.objects.new('_wsrc', me.copy()); bpy.context.scene.collection.objects.link(src)
    bmesh.ops.delete(bmb, geom=kill, context='FACES')
    bmesh.ops.delete(bmb, geom=[v for v in bmb.verts if not v.link_faces], context='VERTS')
    bmb.to_mesh(me); bmb.free()
    rkeep = {f.index for k in keep_raw for f in rcs[k][0]}
    bmesh.ops.delete(bmr, geom=[f for f in bmr.faces if f.index not in rkeep], context='FACES')
    bmesh.ops.delete(bmr, geom=[v for v in bmr.verts if not v.link_faces], context='VERTS')
    pme = bpy.data.meshes.new('_islands'); bmr.to_mesh(pme); bmr.free()
    po = bpy.data.objects.new('_islands', pme); bpy.context.scene.collection.objects.link(po)
    pme.materials.clear(); pme.materials.append(me.materials[0])
    for g in body.vertex_groups:
        po.vertex_groups.new(name=g.name)
    mod = po.modifiers.new('wt', 'DATA_TRANSFER'); mod.object = src
    mod.use_vert_data = True; mod.data_types_verts = {'VGROUP_WEIGHTS'}; mod.vert_mapping = 'POLYINTERP_NEAREST'
    mod.layers_vgroup_select_src = 'ALL'; mod.layers_vgroup_select_dst = 'NAME'
    bpy.context.view_layer.objects.active = po
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for x in bpy.context.selected_objects:
        x.select_set(False)
    po.select_set(True); body.select_set(True); bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    bpy.data.objects.remove(src, do_unlink=True)
    bpy.data.objects.remove(raw, do_unlink=True)
    kind = part_faces(me)
    f2, area2 = uv_folds(me, kind == 0)
    after = {'islands_restored_from_raw': len(keep_raw), 'decimated_faces_replaced': len(kill), 'tris': tris(me),
             'body_folded_faces': int(f2.sum()), 'body_folded_texels_4k': float(np.abs(area2[f2]).sum() * T2),
             'remaining': [{'face': int(i), 'center_m': [round(c, 4) for c in me.polygons[int(i)].center],
                            'area_cm2': round(me.polygons[int(i)].area * 1e4, 3),
                            'uv_center': [round(sum(me.uv_layers.active.data[l].uv[k] for l in me.polygons[int(i)].loop_indices) / 3, 4) for k in (0, 1)]}
                           for i in np.flatnonzero(f2)]}
    put_facts('uvfold', {'before': before, 'after_reprojection': mid, 'after': after})
    print('UV folds before', before); print('UV folds after reprojection', mid); print('UV folds after', after)
    save()

def smoothstep(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)

def step_weights():
    open_v02()
    body = bpy.data.objects['SR_Body']; rig = bpy.data.objects['SR_Rig']; me = body.data
    Bn = rig.data.bones
    names = [g.name for g in body.vertex_groups]
    part_v = set()
    pa = me.attributes.get('sr_part')
    for p in me.polygons:
        if pa and pa.data[p.index].value:
            part_v.update(p.vertices)
    W = [{names[g.group]: g.weight for g in v.groups if g.weight > 0} for v in me.vertices]
    changed = {'arm_R': 0, 'arm_L': 0, 'chest': 0}
    for s in ('R', 'L'):
        sh = Bn[f'UpperArm_{s}'].head_local; el = Bn[f'Forearm_{s}'].head_local
        wr = Bn['Barrel_R'].head_local if s == 'R' else Bn['Hand_L'].head_local
        dU = (el - sh).normalized(); dF = (wr - el).normalized(); Lu = (el - sh).length
        chain = {f'Clavicle_{s}', f'UpperArm_{s}', f'Forearm_{s}'} | ({'Hand_L'} if s == 'L' else {'Barrel_R', 'BarrelKick_R'})
        for v in me.vertices:
            if v.index in part_v:
                continue
            w = W[v.index]
            if sum(w.get(n, 0) for n in chain) < 0.5:
                continue
            co = v.co
            a = co - el
            u = a.dot(dU) if a.dot(dU) < 0 else a.dot(dF)
            axis_d = dU if u < 0 else dF
            radial = (a - axis_d * a.dot(axis_d)).length
            if radial > TUBE_R:
                continue
            if s == 'L' and (co - wr).dot(dF) > -0.03:          # left hand + wrist keep their weights
                continue
            if u > ELB:
                new = {f'Forearm_{s}': 1.0}
            elif u >= -ELB:
                t = smoothstep(-ELB, ELB, u)
                new = {f'Forearm_{s}': t, f'UpperArm_{s}': 1 - t}
            else:
                dist_sh = Lu + u
                k = smoothstep(SH_RIGID - SH_BLEND, SH_RIGID, dist_sh)
                if k <= 0:
                    continue
                new = {n: x * (1 - k) for n, x in w.items()}
                new[f'UpperArm_{s}'] = new.get(f'UpperArm_{s}', 0) + k
            W[v.index] = new; changed[f'arm_{s}'] += 1
    # chest plate: no clavicle / upper-arm pull near the sternum (that pull stretched the right plate in the v01 aim pose)
    pull = {'Clavicle_R', 'Clavicle_L', 'UpperArm_R', 'UpperArm_L'}
    for v in me.vertices:
        if v.index in part_v or not (1.20 < v.co.z < 1.66):
            continue
        w = W[v.index]
        arm_w = sum(w.get(n, 0) for n in pull)
        if arm_w <= 0 or w.get('Chest', 0) + w.get('Spine', 0) + w.get('Neck', 0) <= 0:
            continue
        f = 1 - smoothstep(CHEST_IN, CHEST_OUT, abs(v.co.x))
        if f <= 0:
            continue
        new = {n: (x * (1 - f) if n in pull else x) for n, x in w.items()}
        new['Chest'] = new.get('Chest', 0) + arm_w * f
        W[v.index] = new; changed['chest'] += 1
    # chest plate core: between the chest pivot and the neck base, inside the clavicles, the armour follows Chest only. The VARCO
    # auto-weights leak Spine / Neck / Head / Root(Hips) into it (probe: 285 of 601 plate verts carried Hips, 215 Head), which
    # stretched the plate as soon as the torso leaned or the head turned. The spine bend stays in the segmented abdomen below.
    cz = Bn['Chest'].head_local.z; nz = Bn['Neck'].head_local.z
    for v in me.vertices:
        if v.index in part_v:
            continue
        g = smoothstep(cz, cz + 0.04, v.co.z) * (1 - smoothstep(nz - 0.05, nz - 0.01, v.co.z)) \
            * (1 - smoothstep(CHEST_IN, CHEST_OUT, abs(v.co.x)))
        w = W[v.index]
        if g <= 0 or not w or w.get('Chest', 0) >= 0.999:
            continue
        tot = sum(w.values())
        new = {n: x / tot * (1 - g) for n, x in w.items()}
        new['Chest'] = new.get('Chest', 0) + g
        W[v.index] = new; changed['chest'] += 1
    # write back: max 4 influences, normalised
    groups = {n: body.vertex_groups[n] for n in names}
    for g in groups.values():
        g.remove(range(len(me.vertices)))
    for vi, w in enumerate(W):
        top = sorted(w.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(x for _, x in top)
        for n, x in top:
            if x / tot > 1e-4:
                groups[n].add([vi], x / tot, 'REPLACE')
    put_facts('weights', {'changed_verts': changed, 'ELB': ELB, 'SH_RIGID': SH_RIGID, 'TUBE_R': TUBE_R, 'chest_x': [CHEST_IN, CHEST_OUT]})
    print('weights changed', changed)
    save()

# ---------------------------------------------------------------- uv: real UV islands for the Blender-built gun parts
# v01 squeezed every gun part into one 12-texel patch (zero texel density, all parts overlapping, a near-degenerate tangent basis).
# v02 unwraps them and packs them into atlas texels no VARCO island uses; the VARCO body UVs are not touched.
# The VARCO atlas is dense (61% covered, largest free square ~128 texels), so visible part islands are cut into <= CHUNK-texel
# chunks. Their textures are generated from 3D position (bake step), so chunk borders carry no visible seam.
ATLAS = 4096
UV_MARGIN = 8           # texels at 4K between a part chunk and any other island (4 at the 2K Unity import size)
CHUNK = 56
PART_DENSITY = 0.8      # x the VARCO body median texel density
HIDDEN_RAY = 0.12       # a part face is hidden when every hemisphere ray hits geometry within this distance

def raster_tris(uv_tris, size):
    """Boolean coverage of UV triangles (list of 3x2 arrays in 0-1) on a size x size grid (row = v)."""
    occ = np.zeros((size, size), bool)
    for t in uv_tris:
        p = np.asarray(t) * size
        x0, y0 = np.floor(p.min(0)).astype(int); x1, y1 = np.ceil(p.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, size - 1), min(y1, size - 1)
        if x1 < x0 or y1 < y0:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = p
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        l1 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / d
        l2 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / d
        e = -0.5 / max(abs(d), 1e-9) ** 0.5            # conservative: include texels the edge passes through
        inside = (l1 >= e) & (l2 >= e) & (1 - l1 - l2 >= e)
        occ[y0:y1 + 1, x0:x1 + 1] |= inside
    return occ

def dilate(m, r):
    I = np.pad(m.astype(np.int32), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    H, W = m.shape
    y0 = np.clip(np.arange(H) - r, 0, H); y1 = np.clip(np.arange(H) + r + 1, 0, H)
    x0 = np.clip(np.arange(W) - r, 0, W); x1 = np.clip(np.arange(W) + r + 1, 0, W)
    S = I[y1][:, x1] - I[y0][:, x1] - I[y1][:, x0] + I[y0][:, x0]
    return S > 0

def part_faces(me):
    a = me.attributes.get('sr_part')
    v = np.zeros(len(me.polygons), np.int32); a.data.foreach_get('value', v)
    return v

def step_uv():
    open_v02()
    body = bpy.data.objects['SR_Body']; me = body.data
    # n-gon cylinder caps (up to 16 cm across) cannot be chunked: fan them (flat, same shape, weights interpolated)
    kind = part_faces(me)
    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    ngons = [f for f in bm.faces if kind[f.index] and len(f.verts) > 4]
    bmesh.ops.poke(bm, faces=ngons)
    # long cylinder-side quads (shroud 21 cm) cannot be chunked either: split part edges longer than 4.5 cm
    bm.edges.ensure_lookup_table()
    pa = bm.faces.layers.int.get('sr_part')
    by_cuts = {}
    for e in bm.edges:
        if e.link_faces and all(f[pa] for f in e.link_faces) and e.calc_length() > 0.045:
            by_cuts.setdefault(int(math.ceil(e.calc_length() / 0.04)) - 1, []).append(e)
    for cuts, es in by_cuts.items():
        bmesh.ops.subdivide_edges(bm, edges=es, cuts=cuts, use_grid_fill=True)
    bm.to_mesh(me); bm.free()
    print('poked part n-gons', len(ngons), 'split long part edges', {k: len(v) for k, v in by_cuts.items()})
    kind = part_faces(me)
    uvd = me.uv_layers.active.data
    me.calc_loop_triangles()
    body_tris = [np.array([uvd[l].uv[:] for l in t.loops]) for t in me.loop_triangles if kind[t.polygon_index] == 0]
    occ = raster_tris(body_tris, ATLAS)
    np.save(os.path.join(WORK, 'body_mask_4k.npy'), occ)
    pf = [p for p in me.polygons if kind[p.index]]
    # hidden part faces (inside the shroud / collar) get a tiny shared UV spot instead of atlas area. The ball is excluded: it
    # rotates with Barrel_R inside the Forearm_R collar, so faces hidden at rest come out when the barrel turns.
    pivot = bpy.data.objects['SR_Rig'].data.bones['Barrel_R'].head_local
    bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [p.vertices[:] for p in me.polygons])
    gold = math.pi * (3 - math.sqrt(5))
    sph = [Vector((math.cos(gold * i) * math.sqrt(1 - z * z), math.sin(gold * i) * math.sqrt(1 - z * z), z))
           for i, z in enumerate(np.linspace(-0.98, 0.98, 96))]
    hidden = set()
    for k, p in enumerate(pf):
        if all((me.vertices[vi].co - pivot).length < 0.05 for vi in p.vertices):
            continue
        n = p.normal; c = p.center + n * 0.0008
        if all(bvh.ray_cast(c, dvec, HIDDEN_RAY)[0] is not None for dvec in sph if dvec.dot(n) > 0.1):
            hidden.add(k)
    # unwrap the visible part faces in a temporary object (same face / loop order), smart project
    vis = [k for k in range(len(pf)) if k not in hidden]
    tmp_me = bpy.data.meshes.new('_parts'); bm = bmesh.new()
    vmap = {}
    for k in vis:
        vs = []
        for vi in pf[k].vertices:
            if vi not in vmap:
                vmap[vi] = bm.verts.new(me.vertices[vi].co)
            vs.append(vmap[vi])
        bm.faces.new(vs)
    bm.to_mesh(tmp_me); bm.free()
    tmp = bpy.data.objects.new('_parts', tmp_me); bpy.context.scene.collection.objects.link(tmp)
    for x in bpy.context.selected_objects:
        x.select_set(False)
    tmp.select_set(True); bpy.context.view_layer.objects.active = tmp
    tmp_me.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    bm = bmesh.new(); bm.from_mesh(tmp_me); uvl = bm.loops.layers.uv.active; bm.faces.ensure_lookup_table()
    parent = list(range(len(bm.faces)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    owner = {}
    for f in bm.faces:
        for l in f.loops:
            kk = (l.vert.index, round(l[uvl].uv.x, 6), round(l[uvl].uv.y, 6))
            if kk in owner:
                parent[find(f.index)] = find(owner[kk])
            else:
                owner[kk] = f.index
    a3 = sum(f.calc_area() for f in bm.faces)
    auv = 0.0
    for f in bm.faces:
        u = [l[uvl].uv for l in f.loops]
        for i in range(1, len(u) - 1):
            auv += abs((u[i] - u[0]).cross(u[i + 1] - u[0])) / 2
    body_dens = []
    for t in me.loop_triangles:
        if kind[t.polygon_index] == 0 and t.area > 1e-8:
            u = [uvd[l].uv for l in t.loops]
            body_dens.append(math.sqrt(abs((u[1] - u[0]).cross(u[2] - u[0])) / 2 / t.area))
    target = float(np.median(body_dens))            # UV units per metre of the VARCO body
    isl = {}
    for f in bm.faces:
        isl.setdefault(find(f.index), []).append(f.index)
    uv0 = {f.index: [np.array(l[uvl].uv[:]) for l in f.loops] for f in bm.faces}
    bm.free()
    for dens in (PART_DENSITY, 0.7, 0.6, 0.5, 0.4):
        s = math.sqrt(a3 / auv) * target * dens
        tex = {fi: [u * s * ATLAS for u in uvs] for fi, uvs in uv0.items()}     # texel units, pre-placement
        # chunks of <= CHUNK texels, grouped by identical shape (the 7 fins and repeated rings share one atlas spot)
        chunks = {}
        for r, fl in isl.items():
            mn = np.min([p for fi in fl for p in tex[fi]], 0)
            for fi in fl:
                c = np.mean(tex[fi], 0) - mn
                chunks.setdefault((r, int(c[0] // CHUNK), int(c[1] // CHUNK)), []).append(fi)
        groups = {}
        for key, fl in chunks.items():
            pts = np.array([p for fi in fl for p in tex[fi]])
            mn = pts.min(0)
            sig = (len(fl), tuple(sorted(tuple(np.round(p - mn, 2)) for p in pts)))
            groups.setdefault(sig, []).append(fl)
        free = ~dilate(occ, UV_MARGIN)
        placements = []
        boxes = []
        for sig, members in groups.items():
            pts = np.array([p for fi in members[0] for p in tex[fi]])
            boxes.append((members, pts.min(0), pts.max(0)))
        boxes.sort(key=lambda b: -(b[2] - b[1]).prod())
        boxes.insert(0, (None, np.zeros(2), np.full(2, 6.0)))      # 6x6-texel spot shared by all hidden faces
        hidden_spot = None
        fits = True
        for members, mn, mx in boxes:
            I = np.pad((~free).astype(np.int32), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
            best = None
            for rot in (False, True):
                w, h = mx - mn
                if rot:
                    w, h = h, w
                W_, H_ = int(math.ceil(w)) + 2 * UV_MARGIN + 1, int(math.ceil(h)) + 2 * UV_MARGIN + 1
                S = I[H_:, W_:] - I[:-H_, W_:] - I[H_:, :-W_] + I[:-H_, :-W_]
                ys, xs = np.nonzero(S == 0)
                if len(ys):
                    k = int(np.argmin(ys * ATLAS + xs))
                    best = (int(xs[k]), int(ys[k]), rot, W_, H_); break
            if best is None:
                fits = False; break
            x, y, rot, W_, H_ = best
            free[y:y + H_, x:x + W_] = False
            if members is None:
                hidden_spot = (x + UV_MARGIN, y + UV_MARGIN)
                continue
            for fl in members:
                pm = np.array([p for fi in fl for p in tex[fi]]).min(0)
                placements.append((fl, pm, (x + UV_MARGIN, y + UV_MARGIN), rot, (mx - mn)))
        print('density x%.1f: %d chunks in %d spots -> %s' % (dens, len(chunks), len(groups), 'fits' if fits else 'does not fit'))
        if fits:
            break
    assert fits, 'gun part chunks do not fit the free VARCO atlas space'
    for fl, pm, (x, y), rot, ext in placements:
        for fi in fl:
            p = pf[vis[fi]]
            for li, q in zip(p.loop_indices, tex[fi]):
                q = q - pm
                if rot:
                    q = np.array([q[1], ext[0] - q[0]])
                uvd[li].uv = ((x + q[0]) / ATLAS, (y + q[1]) / ATLAS)
    corners = [(0, 0), (4, 0), (4, 4), (0, 4)]
    for k in hidden:
        p = pf[k]
        for j, li in enumerate(p.loop_indices):
            cx, cy = corners[j % 4]
            uvd[li].uv = ((hidden_spot[0] + 1 + cx) / ATLAS, (hidden_spot[1] + 1 + cy) / ATLAS)
    bpy.data.objects.remove(tmp, do_unlink=True)
    me.calc_loop_triangles()
    part_tris = [np.array([uvd[l].uv[:] for l in t.loops]) for t in me.loop_triangles if kind[t.polygon_index]]
    pocc = raster_tris(part_tris, ATLAS)
    clash = int((pocc & occ).sum())
    np.save(os.path.join(WORK, 'part_mask_4k.npy'), pocc)
    put_facts('uv', {'atlas_coverage_body': float(occ.mean()), 'part_faces': len(pf), 'part_faces_hidden': len(hidden),
                     'part_islands_smart_project': len(isl), 'part_chunks': len(chunks), 'part_chunk_atlas_spots': len(groups),
                     'part_area_visible_m2': a3, 'density_texels_per_cm': target * dens * ATLAS / 100,
                     'body_density_texels_per_cm': target * ATLAS / 100, 'margin_texels_4k': UV_MARGIN, 'chunk_texels': CHUNK,
                     'part_texels_overlapping_body': clash, 'part_atlas_fraction': float(pocc.mean())})
    print('part faces %d (hidden %d), islands %d -> chunks %d in %d atlas spots, %.1f texels/cm (body %.1f), margin %d@4K, '
          'overlap with body texels %d, atlas fraction %.4f' % (len(pf), len(hidden), len(isl), len(chunks), len(groups),
                                                                 target * dens * ATLAS / 100, target * ATLAS / 100,
                                                                 UV_MARGIN, clash, pocc.mean()))
    save()

# ---------------------------------------------------------------- normals: final triangulation, VARCO corner normals kept, part normals by angle
# Evidence (work/v02/audit_*.json, raw GLB): the VARCO shading is smooth custom normals everywhere and its normal map was baked
# against them, so the VARCO surfaces keep exactly those corner normals (restored arm = raw normals; decimated body = v01's
# interpolated ones) and the normal map is rebaked from the raw 30k onto the final triangles. The Blender-built gun parts are
# machined cylinders: smooth within a part, split at edges > PART_SHARP (ring faces, caps, fin rims).
PART_SHARP = 35.0

def step_normals():
    open_v02()
    body = bpy.data.objects['SR_Body']; me = body.data
    kind = part_faces(me)
    old = {}
    for p in me.polygons:
        for li in p.loop_indices:
            old[(p.index, me.loops[li].vertex_index)] = me.corner_normals[li].vector.copy()
    me.attributes.new('_src_poly', 'INT', 'FACE').data.foreach_set('value', list(range(len(me.polygons))))
    bm = bmesh.new(); bm.from_mesh(me)
    big = [f for f in bm.faces if len(f.verts) > 3]
    bmesh.ops.triangulate(bm, faces=big, quad_method='FIXED', ngon_method='BEAUTY')
    bm.to_mesh(me); bm.free()
    src = np.zeros(len(me.polygons), np.int32); me.attributes['_src_poly'].data.foreach_get('value', src)
    kind = part_faces(me)
    # part normals: auto-smooth by angle on a part-only copy (same face / loop order)
    pm = me.copy(); bm = bmesh.new(); bm.from_mesh(pm)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not kind[f.index]], context='FACES')
    bm.to_mesh(pm); bm.free()
    if pm.has_custom_normals:
        pm.normals_split_custom_set([(0, 0, 0)] * len(pm.loops))
    for p in pm.polygons:
        p.use_smooth = True
    pm.set_sharp_from_angle(angle=math.radians(PART_SHARP))
    part_loops = [li for p in me.polygons if kind[p.index] for li in p.loop_indices]
    part_n = [pm.corner_normals[i].vector.copy() for i in range(len(pm.loops))]
    assert len(part_loops) == len(part_n)
    new = [None] * len(me.loops)
    for p in me.polygons:
        if kind[p.index]:
            continue
        for li in p.loop_indices:
            new[li] = old[(int(src[p.index]), me.loops[li].vertex_index)]
    for li, n in zip(part_loops, part_n):
        new[li] = n
    for p in me.polygons:
        p.use_smooth = True
    me.normals_split_custom_set(new)
    bpy.data.meshes.remove(pm)
    me.attributes.remove(me.attributes['_src_poly'])
    me.calc_loop_triangles()
    put_facts('normals', {'triangulated_faces': len(big), 'tris': len(me.loop_triangles), 'polys': len(me.polygons),
                          'part_sharp_deg': PART_SHARP, 'varco_corner_normals_kept': True})
    print('triangulated', len(big), 'faces ->', len(me.loop_triangles), 'tris; part corner normals by', PART_SHARP, 'deg')
    save()

# ---------------------------------------------------------------- bake: normal rebake from the raw 30k + gun part textures
NRM_SIZE = 4096
V01_TEX = {'base': 'SR_BaseColor_4K.png', 'normal': 'SR_Normal_2K.png'}
V02_TEX = {'base': 'SR_v02_BaseColor_4K', 'normal': 'SR_v02_Normal_4K', 'orm': 'SR_v02_ORM_4K',
           'ms': 'SR_v02_MetallicSmoothness_4K', 'occ': 'SR_v02_Occlusion_4K'}

def new_float_image(name, size, color=(0, 0, 0, 1)):
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, size, size, alpha=True, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    img.generated_color = color
    return img

def bake_to(obj, img, **kw):
    """Bake into img through a temporary active Image Texture node on every material of obj."""
    tmp = []
    for m in {s.material for s in obj.material_slots if s.material}:
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img
        m.node_tree.nodes.active = n; tmp.append((m, n))
    bpy.ops.object.bake(target='IMAGE_TEXTURES', use_clear=True, **kw)
    for m, n in tmp:
        m.node_tree.nodes.remove(n)
    return img_np(img)

def img_np(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)

def save_png(name, arr, colorspace):
    h, w = arr.shape[:2]
    img = bpy.data.images.get(name) or bpy.data.images.new(name, w, h, alpha=True)
    if tuple(img.size) != (w, h):
        img.scale(w, h)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(np.ascontiguousarray(np.clip(arr, 0, 1), np.float32).ravel())
    img.filepath_raw = os.path.join(TEX_DIR, name + '.png')
    img.file_format = 'PNG'
    img.save()
    img.filepath = bpy.path.relpath(img.filepath_raw)
    print('wrote', img.filepath_raw, w, h)
    return img

def lin2srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)

def value_noise(p, scale, seed=0):
    """Smooth 3D value noise in [0,1] of positions p (N x 3)."""
    q = p * scale + seed * 17.13
    i = np.floor(q).astype(np.int64); f = q - i
    f = f * f * (3 - 2 * f)
    def h(ix, iy, iz):
        n = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
        n = (n ^ (n >> 13)) * 1274126177
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * h(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
    return out

def loop_frames(me):
    """Per-loop UV, corner normal, MikkTSpace tangent and bitangent sign, plus loop triangles (final triangulation)."""
    me.calc_loop_triangles()
    me.calc_tangents(uvmap=me.uv_layers.active.name)
    L = len(me.loops)
    uv = np.empty(L * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv)
    N = np.empty(L * 3, np.float32); me.corner_normals.foreach_get('vector', N)
    T = np.empty(L * 3, np.float32); me.loops.foreach_get('tangent', T)
    S = np.empty(L, np.float32); me.loops.foreach_get('bitangent_sign', S)
    tri = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('loops', tri)
    poly = np.empty(len(me.loop_triangles), np.int32); me.loop_triangles.foreach_get('polygon_index', poly)
    return uv.reshape(-1, 2), N.reshape(-1, 3), T.reshape(-1, 3), S, tri.reshape(-1, 3), poly

def raster_bary(p):
    """Texels (row, col) whose centres fall in the texel-space triangle p (3x2), with barycentrics."""
    x0, y0 = np.floor(p.min(0)).astype(int); x1, y1 = np.ceil(p.max(0)).astype(int)
    X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
    (ax, ay), (bx, by), (cx, cy) = p
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(d) < 1e-12:
        return None
    l1 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / d
    l2 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / d
    l3 = 1 - l1 - l2
    m = (l1 >= -1e-4) & (l2 >= -1e-4) & (l3 >= -1e-4)
    return (Y[m] - 0.5).astype(int), (X[m] - 0.5).astype(int), l1[m], l2[m], l3[m]

def bilinear(img, u, v):
    H, W = img.shape[:2]
    x = np.clip(u * W - 0.5, 0, W - 1); y = np.clip(v * H - 0.5, 0, H - 1)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    x1 = np.minimum(x0 + 1, W - 1); y1 = np.minimum(y0 + 1, H - 1)
    fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x1] * fx * (1 - fy) + img[y1, x0] * (1 - fx) * fy + img[y1, x1] * fx * fy)

def frame_at(N, T, S, ls, bary):
    l1, l2, l3 = bary
    a, b, c = ls
    n = N[a] * l1[:, None] + N[b] * l2[:, None] + N[c] * l3[:, None]
    t = T[a] * l1[:, None] + T[b] * l2[:, None] + T[c] * l3[:, None]
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    t = t - n * (t * n).sum(1, keepdims=True)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    return n, t, S[a] * np.cross(n, t)

def uv_normal_transfer(raw_me, raw_nmap, me, kind, size):
    """World shading normal of the raw (its tangent normal map decoded on its own MikkTSpace frame) encoded in the tangent frame
    of `me` at the same UV texel. Returns an RGBA float map (rows = v) and agreement statistics."""
    uvr, Nr, Tr, Sr, trir, _ = loop_frames(raw_me)
    nws = np.zeros((size, size, 3), np.float32); have = np.zeros((size, size), bool)
    for ls in trir:
        r = raster_bary(uvr[ls] * size)
        if r is None or not len(r[0]):
            continue
        rows, cols, l1, l2, l3 = r
        ok = (rows >= 0) & (rows < size) & (cols >= 0) & (cols < size)
        rows, cols, l1, l2, l3 = rows[ok], cols[ok], l1[ok], l2[ok], l3[ok]
        nt = bilinear(raw_nmap, (cols + 0.5) / size, (rows + 0.5) / size)
        n, t, b = frame_at(Nr, Tr, Sr, ls, (l1, l2, l3))
        w = nt[:, 0:1] * t + nt[:, 1:2] * b + nt[:, 2:3] * n
        nws[rows, cols] = w / (np.linalg.norm(w, axis=1, keepdims=True) + 1e-12); have[rows, cols] = True
    uv, N, T, S, tri, poly = loop_frames(me)
    out = np.zeros((size, size, 4), np.float32); got = np.zeros((size, size), bool)
    miss = 0; total = 0
    for ls, pi in zip(tri, poly):
        if kind[pi]:
            continue
        r = raster_bary(uv[ls] * size)
        if r is None or not len(r[0]):
            continue
        rows, cols, l1, l2, l3 = r
        ok = (rows >= 0) & (rows < size) & (cols >= 0) & (cols < size)
        rows, cols, l1, l2, l3 = rows[ok], cols[ok], l1[ok], l2[ok], l3[ok]
        n, t, b = frame_at(N, T, S, ls, (l1, l2, l3))
        M = np.stack([t, b, n], axis=2)                          # columns: T B N  (world = M @ tangent)
        w = nws[rows, cols]
        h = have[rows, cols]
        x = np.zeros_like(w); x[:, 2] = 1
        if h.any():
            x[h] = np.linalg.solve(M[h], w[h][..., None])[..., 0]
        if (~h).any():                                           # no raw texel here (island border moved): keep VARCO's value
            x[~h] = bilinear(raw_nmap, (cols[~h] + 0.5) / size, (rows[~h] + 0.5) / size)
        x /= np.linalg.norm(x, axis=1, keepdims=True) + 1e-12
        x[:, 2] = np.maximum(x[:, 2], 0.0)
        out[rows, cols, :3] = x * 0.5 + 0.5; out[rows, cols, 3] = 1; got[rows, cols] = True
        miss += int((~h).sum()); total += len(h)
    # 16-texel edge padding (average of filled neighbours, grown ring by ring)
    fill = got.copy()
    for _ in range(16):
        acc = np.zeros_like(out[..., :3]); cnt = np.zeros(fill.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh = np.roll(np.roll(fill, dy, 0), dx, 1)
            acc += np.roll(np.roll(out[..., :3], dy, 0), dx, 1) * sh[..., None]; cnt += sh
        grow = (~fill) & (cnt > 0)
        out[grow, :3] = acc[grow] / cnt[grow][:, None]; out[grow, 3] = 1
        fill |= grow
    out[~fill] = (0.5, 0.5, 1.0, 1.0)
    # agreement with VARCO's own map: ~0 where the v02 geometry is the raw geometry (restored arm), larger on decimated islands
    rr, cc = np.nonzero(got)
    vref = bilinear(raw_nmap, (cc + 0.5) / size, (rr + 0.5) / size)
    vout = out[rr, cc, :3] * 2 - 1
    ang = np.degrees(np.arccos(np.clip((vref * vout).sum(1) / (np.linalg.norm(vref, axis=1) + 1e-9), -1, 1)))
    return out, {'texels': int(total), 'texels_without_raw': miss, 'vs_varco_map_deg_p50': float(np.percentile(ang, 50)),
                 'vs_varco_map_deg_p95': float(np.percentile(ang, 95))}, got, ang

def step_bake():
    open_v02()
    sc = bpy.context.scene
    engine0 = sc.render.engine
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 8
    body = bpy.data.objects['SR_Body']; rig = bpy.data.objects['SR_Rig']; me = body.data
    kind = part_faces(me)
    amod = body.modifiers['Armature']; amod.show_render = amod.show_viewport = False     # bake in the rest shape
    mat = body.data.materials[0]
    imgs = rb.tex_images(mat)
    v01_base = img_np(bpy.data.images.load(os.path.join(TEX_DIR, V01_TEX['base']), check_existing=True))
    orm = img_np(imgs['orm'])                                               # VARCO ORM (glTF: R occlusion, G roughness, B metallic)
    body_mask = np.load(os.path.join(WORK, 'body_mask_4k.npy'))
    part_mask = np.load(os.path.join(WORK, 'part_mask_4k.npy'))
    # ---- forearm armour statistics (VARCO texels the gun parts should match)
    Bn = rig.data.bones
    el, pv = Bn['Forearm_R'].head_local, Bn['Barrel_R'].head_local
    d = (pv - el).normalized()
    uvd = me.uv_layers.active.data
    me.calc_loop_triangles()
    fa = [np.array([uvd[l].uv[:] for l in t.loops]) for t in me.loop_triangles
          if not kind[t.polygon_index] and 0.06 < (t.center - el).dot(d) < 0.30 and t.center.z > 1.3]
    fmask = raster_tris(fa, ATLAS) & body_mask
    lum = v01_base[..., :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    L = lum[fmask]
    def stats(lo, hi):
        a, b = np.percentile(L, lo), np.percentile(L, hi)
        m = fmask & (lum >= a) & (lum <= b)
        return {'base': v01_base[m][:, :3].mean(0), 'base_std': float(lum[m].std()), 'rough': float(orm[m][:, 1].mean()),
                'metal': float(orm[m][:, 2].mean()), 'ao': float(orm[m][:, 0].mean())}
    plate, dark = stats(45, 95), stats(2, 15)
    print('forearm texels', int(fmask.sum()), 'plate', {k: np.round(v, 3) for k, v in plate.items()}, 'dark', {k: np.round(v, 3) for k, v in dark.items()})
    # ---- A) body normal map: VARCO raw 30k shading normal (its normal map on its MikkTSpace frame) re-expressed on the final v02
    # triangles / corner normals / MikkTSpace frame. Every v02 body island IS a raw island with the same UVs (decimation kept
    # them), so the transfer is done texel-by-texel in UV space; a Cycles ray bake (kept below only as a comparison) mis-hits
    # the nested generated shells in small islands.
    raw = import_raw()
    info = json.load(open(JOINTS)); A = {k: Vector(v) for k, v in info['arm'].items()}
    bmr = bmesh.new(); bmr.from_mesh(raw.data); uvr = bmr.loops.layers.uv.active
    drop = [f for c in components(bmr) for i in [comp_info(c, uvr, A['elbow'], A['axis'])]
            if i['c'][0] < ARM_X and i['c'][2] > 1.3 and i['axmin'] >= HAND_AX for f in c]
    bmesh.ops.delete(bmr, geom=drop, context='FACES'); bmr.to_mesh(raw.data); bmr.free()
    raw_nimg = rb.tex_images(raw.data.materials[0])['normal']
    rn = img_np(raw_nimg)[..., :3] * 2 - 1
    nb, tstats, got, ang = uv_normal_transfer(raw.data, rn, me, kind, NRM_SIZE)
    armm = raster_tris([np.array([uvd[l].uv[:] for l in t.loops]) for t in me.loop_triangles
                        if not kind[t.polygon_index] and t.center.x < ARM_X and t.center.z > 1.3], NRM_SIZE)
    armm &= ~dilate(~armm, 2)
    ra = armm[got]
    tstats['restored_arm_vs_varco_deg_p50_p95'] = [float(np.percentile(ang[ra], 50)), float(np.percentile(ang[ra], 95))]
    tstats['decimated_body_vs_varco_deg_p50_p95'] = [float(np.percentile(ang[~ra], 50)), float(np.percentile(ang[~ra], 95))]
    print('uv transfer', tstats)
    for o in sc.objects:
        o.select_set(False)
    raw.select_set(True); body.select_set(True); bpy.context.view_layer.objects.active = body
    kw = dict(type='NORMAL', normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y', normal_b='POS_Z',
              use_selected_to_active=True, cage_extrusion=0.012, max_ray_distance=0.03, margin=0)
    ray = bake_to(body, new_float_image('_nrm_ray', 1024, (0.5, 0.5, 1, 1)), **kw)
    small = raster_tris([np.array([uvd[l].uv[:] for l in t.loops]) for t in me.loop_triangles if not kind[t.polygon_index]], 1024)
    small &= ~dilate(~small, 2)
    a = ray[..., :3][small] * 2 - 1; b = nb[2::4, 2::4, :3][small] * 2 - 1
    ang = np.degrees(np.arccos(np.clip((a * b).sum(1) / np.linalg.norm(a, axis=1) / np.linalg.norm(b, axis=1), -1, 1)))
    tstats['ray_bake_vs_transfer_deg'] = {'p50': float(np.percentile(ang, 50)), 'p95': float(np.percentile(ang, 95)),
                                          'frac_gt30': float((ang > 30).mean())}
    print('ray bake vs uv transfer (deg)', tstats['ray_bake_vs_transfer_deg'])
    bpy.data.objects.remove(raw, do_unlink=True)
    # ---- B) gun parts: data passes (position / AO / kind) + tangent normal with a fine machining bump
    pobj = bpy.data.objects.new('_parts_bake', me.copy()); sc.collection.objects.link(pobj)
    bm = bmesh.new(); bm.from_mesh(pobj.data); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not kind[f.index]], context='FACES'); bm.to_mesh(pobj.data); bm.free()
    pobj.vertex_groups.clear()
    pmat = bpy.data.materials.new('_parts_bake'); pmat.use_nodes = True
    nt = pmat.node_tree; bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    geo = nt.nodes.new('ShaderNodeNewGeometry'); ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.inputs['Distance'].default_value = 0.025; ao.only_local = True; ao.samples = 16
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 600.0; noise.inputs['Detail'].default_value = 4.0
    nt.links.new(geo.outputs['Position'], noise.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.12; bump.inputs['Distance'].default_value = 0.0004
    nt.links.new(noise.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    emis = bsdf.inputs['Emission Color']; bsdf.inputs['Emission Strength'].default_value = 1.0
    pobj.data.materials.clear(); pobj.data.materials.append(pmat)
    for o in sc.objects:
        o.select_set(False)
    pobj.select_set(True); bpy.context.view_layer.objects.active = pobj
    passes = {}
    for name, sock in (('pos', geo.outputs['Position']), ('ao', ao.outputs['AO'])):
        lk = nt.links.new(sock, emis)
        passes[name] = bake_to(pobj, new_float_image('_p_' + name, ATLAS), type='EMIT', margin=8, margin_type='EXTEND')
        nt.links.remove(lk)
    pn = bake_to(pobj, new_float_image('_p_nrm', ATLAS, (0.5, 0.5, 1, 1)), type='NORMAL', normal_space='TANGENT',
                 normal_r='POS_X', normal_g='POS_Y', normal_b='POS_Z', margin=8, margin_type='EXTEND')
    bpy.data.objects.remove(pobj, do_unlink=True)
    write = dilate(part_mask, 6) & ~dilate(body_mask, 2)                     # part texels + their padding, never VARCO texels
    P_ = passes['pos'][write][:, :3]; AO = np.clip(passes['ao'][write][:, 0], 0, 1)
    dark_mask = dilate(raster_tris([np.array([uvd[l].uv[:] for l in t.loops]) for t in me.loop_triangles if kind[t.polygon_index] == 2], ATLAS), 6)
    dark_k = dark_mask[write].astype(np.float32)[:, None]
    n1 = value_noise(P_, 260.0, 1); n2 = value_noise(P_, 40.0, 2); n3 = value_noise(P_, 9.0, 3)
    base_k = plate['base'][None] * (1 - dark_k) + dark['base'][None] * dark_k
    var = 1 + 0.10 * (n1 - 0.5) * 2 + 0.05 * (n3 - 0.5) * 2
    grime = 0.72 + 0.28 * AO
    base_p = np.clip(base_k * (var * grime)[:, None], 0, 1)                  # sRGB-encoded like the VARCO base map
    rough_k = plate['rough'] * (1 - dark_k[:, 0]) + dark['rough'] * dark_k[:, 0]
    rough_p = np.clip(rough_k + 0.07 * (n2 - 0.5) * 2 + 0.10 * (1 - AO), 0.05, 1)
    metal_k = plate['metal'] * (1 - dark_k[:, 0]) + dark['metal'] * dark_k[:, 0]
    metal_p = np.clip(metal_k * (0.92 + 0.08 * AO), 0, 1)
    # ---- composite (VARCO texels untouched)
    base = v01_base.copy(); base[write, :3] = base_p; base[..., 3] = 1
    orm2 = orm.copy(); orm2[write, 0] = AO * 0.25 + 0.75; orm2[write, 1] = rough_p; orm2[write, 2] = metal_p; orm2[..., 3] = 1
    nrm = nb.copy(); nrm[..., 3] = 1
    if NRM_SIZE != ATLAS:
        raise SystemExit('part normal composite assumes NRM_SIZE == ATLAS')
    nrm[write] = pn[write]
    nrm[~(dilate(body_mask, 16) | write)] = (0.5, 0.5, 1.0, 1.0)            # unused atlas: flat
    b = save_png(V02_TEX['base'], base, 'sRGB')
    n = save_png(V02_TEX['normal'], nrm, 'Non-Color')
    o_ = save_png(V02_TEX['orm'], orm2, 'Non-Color')
    save_png(V02_TEX['ms'], np.dstack([orm2[..., 2]] * 3 + [1 - orm2[..., 1]]), 'Non-Color')
    save_png(V02_TEX['occ'], np.dstack([orm2[..., 0]] * 3 + [np.ones_like(orm2[..., 0])]), 'Non-Color')
    # ---- Blender materials -> v02 maps (body + visor)
    for mt in (mat, bpy.data.materials['M_SecurityRobot_Visor']):
        im = rb.tex_images(mt)
        for node in mt.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image is not None:
                if node.image == im.get('base'):
                    node.image = b
                elif node.image == im.get('normal'):
                    node.image = n
                elif node.image == im.get('orm') or node.image.name == imgs['orm'].name:
                    node.image = o_
    for nme in ('_nrm_ray', '_p_pos', '_p_ao', '_p_nrm'):
        if nme in bpy.data.images:
            bpy.data.images.remove(bpy.data.images[nme])
    bpy.data.materials.remove(pmat)
    amod.show_render = amod.show_viewport = True
    sc.render.engine = engine0
    put_facts('bake', {'normal_method': 'uv-space transfer from the raw 30k (MikkTSpace both sides)', 'normal_size': NRM_SIZE,
                       'normal_transfer': tstats, 'forearm_plate': {k: np.asarray(v).tolist() for k, v in plate.items()},
                       'forearm_dark': {k: np.asarray(v).tolist() for k, v in dark.items()}, 'part_texels_written': int(write.sum())})
    save()

# ---------------------------------------------------------------- anim: readable aim telegraph (Idle / Hit / Exit stay the v01 actions)
# Idle already holds the barrel on the hit-scan Muzzle, so the telegraph reads through the body: knees drop into a wide,
# staggered stance, the torso leans in and turns the gun shoulder forward, the head drops onto the barrel line and the left
# arm comes up into a guard in front of the chest. The guard is anchored to the chest (not gripping the gun arm), so the
# runtime arm IK can swing the gun arm without tearing a hand contact apart. Muzzle / barrel stay exactly on the contract.
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
IDLE = {'hips': (0, 0, -0.02), 'spine': (3, 5), 'chest': (2, 5), 'clav_r': (18, -4)}
AIMP = {'hips': (0, 0.03, -0.115), 'spine': (10, 9), 'chest': (9, 10), 'clav_r': (24, -6),
        'feet': {'R': (-0.05, 0.07, 0.0), 'L': (0.06, -0.09, 0.0)}, 'toe_out': 9.0,
        'guard': (0.14, -0.40, 1.42), 'head_pitch': 7.0, 'head_roll': -5.0}
# left-guard wrist target (rest chest space) and elbow pole offset; SR_GUARD="x,y,z;px,py,pz" overrides them for pose searches.
# Open guard: fist in front of the left chest, elbow out and down. Searched (work/v02/logs/gsearch*): guards crossing to the
# right pressed the rigid left upper arm 1.2-3.1 cm into the chest plate; this one gives 0 in AimTelegraph f5/f12/f17/f30.
GUARD, GUARD_POLE = AIMP['guard'], (1.0, 0.1, -0.4)
if os.environ.get('SR_GUARD'):
    GUARD, GUARD_POLE = [tuple(float(x) for x in s.split(',')) for s in os.environ['SR_GUARD'].split(';')]

def rot_q(p, name, q):
    pb = p.pb[name]; m = pb.matrix.copy(); h = m.translation.copy()
    pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ m
    p.upd()

def plant_feet_at(p, k):
    for s in ('R', 'L'):
        fb = p.arm.data.bones[f'Foot_{s}']
        off = Vector(AIMP['feet'][s]) * k
        ank = fb.head_local + off
        pole = p.arm.data.bones[f'Leg_{s}'].head_local + off + Vector((0, -0.6, 0))
        p._ik(f'Leg_{s}', ank, pole)
        yaw = math.radians(AIMP['toe_out'] * k) * (1 if s == 'L' else -1)
        p.pb[f'Foot_{s}'].matrix = Matrix.Translation(p.head(f'Foot_{s}')) @ (Matrix.Rotation(yaw, 4, 'Z') @ fb.matrix_local).to_3x3().to_4x4()
        p.upd()

def look_along_barrel(p, k):
    """Neck + head turn so the visor faces down the shot line (3 m ahead of the Muzzle), then sight down onto the barrel."""
    tgt = rb.u2b(rb.MUZZLE_U) + rb.FWD_B * 3.0
    B = p.arm.data.bones['Head']
    local_f = B.matrix_local.to_3x3().inverted() @ Vector((0, -1, 0))
    for name, share in (('Neck', 0.4), ('Head', 1.0)):
        f_now = (p.pb['Head'].matrix.to_3x3() @ local_f).normalized()
        q = f_now.rotation_difference((tgt - p.head('Head')).normalized())
        rot_q(p, name, Quaternion(q.axis, q.angle * share * k) if q.angle > 1e-9 else Quaternion())
    side = (p.pb['Head'].matrix.to_3x3() @ Vector((1, 0, 0))).normalized()
    rot_q(p, 'Head', Quaternion(side, math.radians(AIMP['head_pitch'] * k)))
    fwd = (p.pb['Head'].matrix.to_3x3() @ local_f).normalized()
    rot_q(p, 'Head', Quaternion(fwd, math.radians(AIMP['head_roll'] * k)))

def body_aim(p, k):
    lerp = lambda a, b: a + (b - a) * k
    p.rest()
    p.move('Hips', tuple(lerp(a, b) for a, b in zip(IDLE['hips'], AIMP['hips'])))
    p.rot('Spine', Z, lerp(IDLE['spine'][1], AIMP['spine'][1])); p.rot('Spine', X, lerp(IDLE['spine'][0], AIMP['spine'][0]))
    p.rot('Chest', Z, lerp(IDLE['chest'][1], AIMP['chest'][1])); p.rot('Chest', X, lerp(IDLE['chest'][0], AIMP['chest'][0]))
    p.rot('Clavicle_R', Z, lerp(IDLE['clav_r'][0], AIMP['clav_r'][0])); p.rot('Clavicle_R', Y, lerp(IDLE['clav_r'][1], AIMP['clav_r'][1]))
    p.rot('Clavicle_L', Z, 6 * k); p.rot('Clavicle_L', Y, 4)
    look_along_barrel(p, k)
    # left guard: wrist target fixed in chest space, elbow out to the robot's left and down
    cb = p.arm.data.bones['Chest']
    g_local = cb.matrix_local.inverted() @ Vector(GUARD)
    guard = p.pb['Chest'].matrix @ g_local
    p.rot('UpperArm_L', Y, 72); p.rot('UpperArm_L', X, -12); p.rot('Forearm_L', X, -35)     # idle arm as the IK start
    idle_hand = p.head('Hand_L')
    tgt = idle_hand.lerp(guard, min(k, 1.0)) + (guard - idle_hand) * max(0.0, k - 1.0)
    sh = p.head('UpperArm_L')
    p._ik('Forearm_L', tgt, (sh + tgt) / 2 + Vector(GUARD_POLE))     # elbow out: the rigid upper arm clears the chest plate
    p.orient('Hand_L', Vector((-1.0, -0.45, 0.1)).lerp(Vector((0.25, -0.2, -1.0)), 1 - min(k, 1.0)))
    plant_feet_at(p, k)

# v01 Idle / Hit / Exit poses with the hanging arms opened slightly: the rigid v02 upper-arm armour no longer gives way the way the
# v01 smooth weights did, and the left upper arm (Idle, Hit) and right upper arm (Exit) touched the torso by up to 1 cm.
ARM_OPEN = 12.0         # deg, frontal-plane abduction of the hanging arms (7 deg still left 0.2 cm contacts)

def body_idle2(p, breath=0.0):
    rb.body_idle(p, breath)
    p.rot('UpperArm_L', Y, -ARM_OPEN - 3 * breath)   # the breathing chest widens: the arm opens with it
    p.rot('Clavicle_R', Y, 3)   # right shoulder up 3 deg: the breathing chest no longer meets the back of the right armpit

def body_kneel2(p, objs, slump):
    p.rest()
    p.rot('Clavicle_R', Y, 3)   # same shoulder as body_idle2, so Exit f12 -> f24 does not swing the right armpit inward
    p.move('Hips', (0, 0.03, -0.47))
    for s, sg in (('R', 1), ('L', -1)):
        p.rot(f'UpLeg_{s}', X, -6); p.rot(f'UpLeg_{s}', Y, 4 * sg)
        p.rot(f'Leg_{s}', X, 90); p.rot(f'Foot_{s}', X, 52)
    p.rot('Spine', X, 10 + 16 * slump); p.rot('Chest', X, 8 + 12 * slump); p.rot('Chest', Z, 4)
    p.rot('Neck', X, 6 + 6 * slump); p.rot('Head', X, 12 + 18 * slump); p.rot('Head', Y, -6 * slump)
    for name, dvec in (('UpperArm_R', (-0.26, -0.12 - 0.1 * slump, -1)), ('Forearm_R', (-0.08, -0.35 - 0.2 * slump, -1)),
                       ('Barrel_R', (0.0, -0.9, -0.6)),
                       ('UpperArm_L', (0.26, -0.12 - 0.1 * slump, -1)), ('Forearm_L', (0.08, -0.4 - 0.2 * slump, -1)),
                       ('Hand_L', (0.0, -0.5, -1))):
        p.orient(name, Vector(dvec))
    rb.ground(p, objs, 0.0)

def step_anim():
    open_v02()
    arm = bpy.data.objects['SR_Rig']
    objs = [bpy.data.objects['SR_Body'], bpy.data.objects['SR_Visor']]
    for name in CLIPS:
        if name in bpy.data.actions:
            bpy.data.actions.remove(bpy.data.actions[name])
    p = rb.Poser(arm)
    log = {}
    # Robot_Idle 3 s loop (v01 timing), barrel on the hit-scan Muzzle
    rb.new_action(arm, 'Robot_Idle', 0, 90); p.last_q = {}
    for f, br in ((0, 0.0), (45, 1.0), (90, 0.0)):
        body_idle2(p, br); log[f'Idle@{f}'] = p.aim(); p.key(f)
    # Robot_AimTelegraph 1.0 s: f0 = Idle f0, drop + lean (0.17 s), overshoot (0.4 s), settle, frames 21-30 identical (last 0.3 s)
    rb.new_action(arm, 'Robot_AimTelegraph', 0, 30); p.last_q = {}
    body_idle2(p); log['Aim@0'] = p.aim(); p.key(0)
    for f, k in ((5, 0.6), (12, 1.08), (17, 0.985), (21, 1.0), (30, 1.0)):
        body_aim(p, k); log[f'Aim@{f}'] = p.aim(); p.key(f)
    # Robot_Fire 0.3 s: f0 = Aim f30 exactly, hold to 0.067 s, kick peak 0.133 s, back to the aim pose at 0.3 s
    rb.new_action(arm, 'Robot_Fire', 0, 9); p.last_q = {}
    for f, a in ((0, 0), (2, 0), (4, 1.0), (6, 0.45), (9, 0)):
        body_aim(p, 1.0); p.aim()
        if a:
            rb.recoil(p, a)
        p.key(f)
    # Robot_Hit 0.367 s from / to the Idle f0 pose (v01 timing)
    rb.new_action(arm, 'Robot_Hit', 0, 11); p.last_q = {}
    for f, a in ((0, 0), (2, 1.0), (5, 0.45), (11, 0)):
        body_idle2(p); p.aim()
        if a:
            rb.jolt(p, a)
        p.key(f)
    # Robot_Exit 1.4 s (v01 timing): jolt -> knees buckle -> kneel -> slump, last 6 frames frozen
    rb.new_action(arm, 'Robot_Exit', 0, 42); p.last_q = {}
    body_idle2(p); p.aim(); p.key(0)
    body_idle2(p); p.aim(); rb.jolt(p, 1.2); p.key(4)
    body_idle2(p); p.aim()
    p.move('Hips', (0, 0.02, -0.16))
    p.rot('Spine', X, 8); p.rot('Chest', X, 6); p.rot('Head', X, 10)
    p.rot('UpperArm_R', X, 28); p.rot('UpperArm_R', Y, ARM_OPEN); p.rot('UpperArm_L', X, 10)
    p.plant_feet(); p.key(12)
    for f, sl in ((24, 0.0), (30, 0.75), (36, 1.0), (42, 1.0)):
        body_kneel2(p, objs, sl); p.key(f)
    arm.animation_data.action = bpy.data.actions['Robot_Idle']
    put_facts('anim', {'ik_reach_err_m': {k: round(v, 6) for k, v in log.items()}, 'aim_params': {k: v for k, v in AIMP.items()}})
    print('IK reach errors (m)', log)
    save()

# ---------------------------------------------------------------- preview: runtime-aim presets + a separate, non-exported preview scene
# Each SR_AimPreview_<dir> action is Robot_AimTelegraph f30 with tools/robot_v02_aimrig.py (a port of EnemyArmAim.Apply) solved
# for that shot direction: exactly what the game will pose. They live in their own actions (never NLA'd, never exported) and
# are shown on SR_AimRig, a second armature object in the scene 'SR_AimPreview' (it shares the bones and the meshes, not the
# pose, so nothing done there changes SR_Rig or the five game clips).
PREVIEW_DIRS = (('Front', 0, 0), ('Left45', -45, 0), ('Right45', 45, 0), ('Left90', -90, 0), ('Right90', 90, 0),
                ('Up30', 0, 30), ('Down40', 0, -40), ('Down61', 0, -61), ('Down61Left30', -30, -61), ('Down61Right30', 30, -61))
PANEL_TEXT = 'SR_AimPreview_panel.py'

def aimrig_module():
    spec = importlib.util.spec_from_file_location('robot_v02_aimrig', os.path.join(T, 'robot_v02_aimrig.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def snapshot(arm):
    return {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy()) for pb in arm.pose.bones}

def key_snapshot(arm, snap, frame):
    for pb in arm.pose.bones:
        pb.location, pb.rotation_quaternion = snap[pb.name]
        pb.keyframe_insert('location', frame=frame, group=pb.name)
        pb.keyframe_insert('rotation_quaternion', frame=frame, group=pb.name)

def set_active_scene(scene):
    for wm in bpy.data.window_managers:
        for w in wm.windows:
            w.scene = scene
    if bpy.context.window is not None:
        bpy.context.window.scene = scene

def action_fcurves(act):
    if hasattr(act, 'fcurves') and len(getattr(act, 'fcurves', [])):
        return list(act.fcurves)
    out = []
    for layer in getattr(act, 'layers', []):
        for strip in layer.strips:
            for slot in act.slots:
                cb = strip.channelbag(slot)
                if cb:
                    out += list(cb.fcurves)
    return out

def step_preview():
    open_v02()
    sc = bpy.data.scenes['SecurityRobot']
    arm = bpy.data.objects['SR_Rig']
    ar = aimrig_module()
    snaps = {}
    for a in [a for a in bpy.data.actions if a.name.startswith('SR_AimPreview_')]:
        bpy.data.actions.remove(a)
    reports = {}
    for name, yaw, pitch in PREVIEW_DIRS:
        arm.animation_data.action = bpy.data.actions['Robot_AimTelegraph']
        sc.frame_set(30)
        rep = ar.Aim(arm).apply(arm.matrix_world.to_3x3() @ ar.unity_dir(yaw, pitch))
        snap = snapshot(arm)
        act = bpy.data.actions.new('SR_AimPreview_' + name); act.use_fake_user = True
        arm.animation_data.action = act
        key_snapshot(arm, snap, 0)
        act.use_frame_range = True; act.frame_start, act.frame_end = 0, 1
        reports[name] = dict(rep, yaw=yaw, pitch=pitch)
        print('PREVIEW', name, reports[name])
        snaps[name] = snap
    base = bpy.data.actions['Robot_AimTelegraph'].copy(); base.name = 'SR_AimPreview_Base'; base.use_fake_user = True
    # one scrub-able action: every preset held for 10 frames, timeline markers carry the direction names
    sweep = bpy.data.actions.new('SR_AimPreview_Sweep'); sweep.use_fake_user = True
    arm.animation_data.action = sweep
    for i, (name, _, _) in enumerate(PREVIEW_DIRS):
        key_snapshot(arm, snaps[name], i * 10)
    for fc in action_fcurves(sweep):
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'
    sweep.use_frame_range = True; sweep.frame_start, sweep.frame_end = 0, len(PREVIEW_DIRS) * 10 - 1
    arm.animation_data.action = bpy.data.actions['Robot_Idle']
    sc.frame_set(0)
    # preview scene
    old = bpy.data.scenes.get('SR_AimPreview')
    if old:
        for o in list(old.collection.all_objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.scenes.remove(old)
    ps = bpy.data.scenes.new('SR_AimPreview'); ps.render.fps = sc.render.fps
    ps.frame_start, ps.frame_end = 0, len(PREVIEW_DIRS) * 10 - 1
    for i, (name, yaw, pitch) in enumerate(PREVIEW_DIRS):
        ps.timeline_markers.new(f'{name} (yaw {yaw:+d}, pitch {pitch:+d})', frame=i * 10)
    rig2 = arm.copy(); rig2.name = 'SR_AimRig'
    ps.collection.objects.link(rig2)
    rig2.animation_data.action = sweep
    if hasattr(rig2.animation_data, 'action_slot') and sweep.slots:
        rig2.animation_data.action_slot = sweep.slots[0]
    for src_name in ('SR_Body', 'SR_Visor'):
        o = bpy.data.objects[src_name].copy(); o.name = src_name.replace('SR_', 'SR_AimPreview_')
        ps.collection.objects.link(o)
        o.parent = rig2
        for m in o.modifiers:
            if m.type == 'ARMATURE':
                m.object = rig2
    tgt = bpy.data.objects.new('AIM_Target', None); tgt.empty_display_type = 'SPHERE'; tgt.empty_display_size = 0.08
    tgt.location = ar.MUZZLE_B + Vector((0, -3.0, 0))
    ps.collection.objects.link(tgt)
    mz = bpy.data.objects.new('AIM_HitscanMuzzle', None); mz.empty_display_type = 'ARROWS'; mz.empty_display_size = 0.1
    mz.location = ar.MUZZLE_B; mz.parent = None
    ps.collection.objects.link(mz)
    lt = bpy.data.objects.new('SR_AimPreview_Sun', bpy.data.lights.new('SR_AimPreview_Sun', 'SUN'))
    lt.data.energy = 3.0; lt.rotation_euler = (math.radians(50), 0, math.radians(-30)); ps.collection.objects.link(lt)
    cam = bpy.data.objects.new('SR_AimPreview_Cam', bpy.data.cameras.new('SR_AimPreview_Cam'))
    cam.location = (-2.6, -3.4, 1.7); cam.rotation_euler = (Vector((0, -0.3, 1.0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    ps.collection.objects.link(cam); ps.camera = cam
    ps.world = sc.world
    ps.frame_set(0)
    set_active_scene(ps)                                          # the file opens on the aim preview, not on the export scene
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                area.spaces[0].shading.type = 'MATERIAL'
    txt = bpy.data.texts.get(PANEL_TEXT) or bpy.data.texts.new(PANEL_TEXT)
    txt.clear(); txt.write(open(os.path.join(T, 'robot_v02_aimrig.py'), encoding='utf-8').read())
    txt.use_module = False                                       # never auto-runs; the user presses Run Script
    put_facts('preview', reports)
    save()

# ---------------------------------------------------------------- export (same FBX settings as v01; five takes only)
def step_export():
    open_v02()
    os.makedirs(os.path.dirname(FBX_OUT), exist_ok=True)
    sc = bpy.data.scenes['SecurityRobot']
    set_active_scene(sc)
    assert bpy.context.scene == sc
    arm = bpy.data.objects['SR_Rig']
    for o in sc.objects:
        o.select_set(o.name in ('SR_Rig', 'SR_Body', 'SR_Visor'))
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
    tracks = []
    for name in CLIPS:
        tr = arm.animation_data.nla_tracks.new(); tr.name = name
        st = tr.strips.new(name, 0, bpy.data.actions[name]); st.name = name; st.extrapolation = 'HOLD'
        if hasattr(st, 'action_slot') and st.action_slot is None and len(st.action.slots):
            st.action_slot = st.action.slots[0]
        tracks.append(tr)
    bpy.ops.export_scene.fbx(filepath=FBX_OUT, use_selection=True, object_types={'ARMATURE', 'MESH'},
                             axis_forward='-Z', axis_up='Y', apply_unit_scale=True, apply_scale_options='FBX_SCALE_ALL',
                             global_scale=1.0, bake_space_transform=False, use_mesh_modifiers=False, mesh_smooth_type='FACE',
                             use_tspace=True, use_armature_deform_only=False, add_leaf_bones=False,
                             primary_bone_axis='Y', secondary_bone_axis='X', armature_nodetype='NULL',
                             bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=True,
                             bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0,
                             bake_anim_simplify_factor=0.0, path_mode='RELATIVE', embed_textures=False)
    for tr in tracks:
        arm.animation_data.nla_tracks.remove(tr)
    arm.animation_data.action = bpy.data.actions['Robot_Idle']
    print('exported', FBX_OUT, os.path.getsize(FBX_OUT))
    if 'SR_AimPreview' in bpy.data.scenes:
        set_active_scene(bpy.data.scenes['SR_AimPreview'])
    save()

STEPS = {'init': step_init, 'arm': step_arm, 'uvfold': step_uvfold, 'weights': step_weights, 'uv': step_uv, 'normals': step_normals,
         'bake': step_bake, 'anim': step_anim, 'preview': step_preview, 'export': step_export}

if __name__ == '__main__':
    for st in sys.argv[sys.argv.index('--') + 1:]:
        print('=' * 20, st)
        STEPS[st]()
