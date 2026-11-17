# SecurityRobot mesh / UV / normal / weight / deformation / penetration audit. Read-only (never saves).
#   blender -b --factory-startup --disable-autoexec <blend> --python tools/robot_v02_audit.py -- <out_json> [action:frame ...]
# Regions come from the dominant deform bone of each SR_Body vertex (same rule for v01 and v02).
import bpy, bmesh, sys, os, math, json
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(argv[0]); POSES = argv[1:]
sc = bpy.data.scenes['SecurityRobot']                  # v02 opens on SR_AimPreview; audit the export scene
for wm in bpy.data.window_managers:
    for w in wm.windows:
        w.scene = sc
assert bpy.context.scene == sc, bpy.context.scene.name
arm = bpy.data.objects['SR_Rig']; body = bpy.data.objects['SR_Body']
me = body.data
REG = {'forearm_R': ('Forearm_R',), 'barrel_R': ('Barrel_R', 'BarrelKick_R'), 'upperarm_R': ('UpperArm_R',),
       'shoulder_R': ('Clavicle_R',), 'chest': ('Chest',), 'spine': ('Spine',), 'hips': ('Hips',), 'head': ('Head', 'Neck'),
       'arm_L': ('Clavicle_L', 'UpperArm_L', 'Forearm_L', 'Hand_L'), 'legs': ('UpLeg_R', 'UpLeg_L', 'Leg_R', 'Leg_L', 'Foot_R', 'Foot_L', 'Toe_R', 'Toe_L')}
gname = {g.index: g.name for g in body.vertex_groups}
dom = []
for v in me.vertices:
    g = max(v.groups, key=lambda g: g.weight) if v.groups else None
    dom.append(gname[g.group] if g else '')
region = np.array([next((r for r, bs in REG.items() if d in bs), 'other') for d in dom], dtype='<U16')
# barrel parts in front of the ball (the ball itself sits inside the collar by design): wrist clearance probe
_pv = arm.data.bones['Barrel_R'].head_local
for i, v in enumerate(me.vertices):
    if region[i] == 'barrel_R' and (v.co - _pv).length > 0.05:
        region[i] = 'barrel_shaft'
R = {}

def per_region(vals_by_vert, fn):
    return {r: fn(vals_by_vert[region == r]) for r in REG if (region == r).any()}

# ---------------- topology
bm = bmesh.new(); bm.from_mesh(me)
bnd = [e for e in bm.edges if e.is_boundary]
nonman = [e for e in bm.edges if not e.is_manifold and not e.is_boundary]
co = np.array([v.co[:] for v in me.vertices])
kd_pairs = 0
from mathutils.kdtree import KDTree
kd = KDTree(len(co))
for i, c in enumerate(co):
    kd.insert(c, i)
kd.balance()
coincident = sum(1 for i, c in enumerate(co) if len(kd.find_range(c, 1e-5)) > 1)
me.calc_loop_triangles()
R['topology'] = {'verts': len(me.vertices), 'tris': len(me.loop_triangles), 'polys': len(me.polygons),
                 'boundary_edges': len(bnd), 'nonmanifold_edges': len(nonman), 'coincident_verts': coincident,
                 'sharp_edges': int(sum(1 for e in me.edges if e.use_edge_sharp)), 'custom_normals': me.has_custom_normals,
                 'boundary_edges_by_region': {}}
for e in bnd:
    r = region[e.verts[0].index]
    R['topology']['boundary_edges_by_region'][r] = R['topology']['boundary_edges_by_region'].get(r, 0) + 1
bm.free()

# ---------------- shading normals: loop normal vs face normal deviation (faceting / shading artefacts)
dev = np.zeros(len(me.vertices)); cnt = np.zeros(len(me.vertices))
corner_n = me.corner_normals
for p in me.polygons:
    fn = p.normal
    for li in p.loop_indices:
        a = math.degrees(fn.angle(corner_n[li].vector, 0.0))
        vi = me.loops[li].vertex_index
        dev[vi] = max(dev[vi], a); cnt[vi] += 1
R['loopnormal_vs_face_deg'] = per_region(dev, lambda a: {'p50': float(np.percentile(a, 50)), 'p95': float(np.percentile(a, 95)),
                                                        'frac_gt45': float((a > 45).mean())})
# adjacent smooth face pairs with big dihedral (shading smear) per region
bm = bmesh.new(); bm.from_mesh(me)
dih = {}
for e in bm.edges:
    if e.is_manifold and e.smooth:
        a = math.degrees(e.calc_face_angle(0))
        r = region[e.verts[0].index]
        dih.setdefault(r, []).append(a)
R['smooth_edge_dihedral_deg'] = {r: {'p95': float(np.percentile(v, 95)), 'n_gt40': int((np.array(v) > 40).sum()), 'n': len(v)} for r, v in dih.items()}
bm.free()

# ---------------- UV: texel density, flips, overlaps
uvl = me.uv_layers.active.data
TEX = 4096
dens = {}; flips = {}
uvtri = []
for t in me.loop_triangles:
    p = [me.vertices[i].co for i in t.vertices]
    a3 = ((p[1] - p[0]).cross(p[2] - p[0])).length / 2
    u = [uvl[li].uv for li in t.loops]
    au = ((u[1].x - u[0].x) * (u[2].y - u[0].y) - (u[2].x - u[0].x) * (u[1].y - u[0].y)) / 2
    r = region[t.vertices[0]]
    if a3 > 1e-10:
        dens.setdefault(r, []).append(math.sqrt(abs(au) * TEX * TEX / a3) / 100.0)     # texels per cm
    if au < 0:
        flips[r] = flips.get(r, 0) + 1
    uvtri.append((t.index, r, [(x.x, x.y) for x in u], au))
R['uv_texel_per_cm'] = {r: {'p10': float(np.percentile(v, 10)), 'p50': float(np.percentile(v, 50)), 'p90': float(np.percentile(v, 90))} for r, v in dens.items()}
R['uv_flipped_tris'] = flips
# overlap raster (1024 grid): texels covered by >1 triangle with different 3D location
G = 1024
owner = -np.ones((G, G), np.int32); over = np.zeros((G, G), bool)
from itertools import product
for ti, r, u, au in uvtri:
    xs = [c[0] * G for c in u]; ys = [c[1] * G for c in u]
    x0, x1 = max(0, int(min(xs))), min(G - 1, int(max(xs)) + 1); y0, y1 = max(0, int(min(ys))), min(G - 1, int(max(ys)) + 1)
    if x1 - x0 > 200 or y1 - y0 > 200:
        continue
    X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
    (ax, ay), (bx, by), (cx, cy) = [(c[0] * G, c[1] * G) for c in u]
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(d) < 1e-9:
        continue
    l1 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / d
    l2 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / d
    inside = (l1 > 0.02) & (l2 > 0.02) & (1 - l1 - l2 > 0.02)
    sub = owner[y0:y1 + 1, x0:x1 + 1]
    over[y0:y1 + 1, x0:x1 + 1] |= inside & (sub >= 0)
    sub[inside] = ti
R['uv_overlap_texels_1k'] = int(over.sum())
ov_region = {}
for ti, r, u, au in uvtri:
    cx = int(sum(c[0] for c in u) / 3 * G); cy = int(sum(c[1] for c in u) / 3 * G)
    if 0 <= cx < G and 0 <= cy < G and over[cy, cx]:
        ov_region[r] = ov_region.get(r, 0) + 1
R['uv_overlap_tris_by_region'] = ov_region
np.save(OUT.replace('.json', '_uvoverlap.npy'), over)

# ---------------- weights: hard-armour rigidity
names = [g.name for g in body.vertex_groups]
W = np.zeros((len(me.vertices), len(names)))
for v in me.vertices:
    for g in v.groups:
        W[v.index, g.group] = g.weight
mx = W.max(1)
R['weights_max_share'] = per_region(mx, lambda a: {'p10': float(np.percentile(a, 10)), 'frac_lt_0.95': float((a < 0.95).mean())})
ci = names.index('Clavicle_R') if 'Clavicle_R' in names else None
if ci is not None:
    R['chest_verts_with_ClavicleR_weight'] = int(((region == 'chest') & (W[:, ci] > 0.05)).sum())

# ---------------- deformation strain + penetration per pose
rest_co = co.copy()
edges = np.array([e.vertices[:] for e in me.edges])
rest_len = np.linalg.norm(rest_co[edges[:, 0]] - rest_co[edges[:, 1]], axis=1)
e_reg = region[edges[:, 0]]
same = region[edges[:, 0]] == region[edges[:, 1]]
# hard-armour zones defined from the rig's rest joints (identical rule for v01 and v02): plates away from the joints
Bn = arm.data.bones
zone = {}
for s in ('R', 'L'):
    sh = Bn[f'UpperArm_{s}'].head_local; el = Bn[f'Forearm_{s}'].head_local
    wr = (Bn['Barrel_R'] if s == 'R' else Bn['Hand_L']).head_local
    dU = (el - sh).normalized(); dF = (wr - el).normalized(); Lu = (el - sh).length; Lf = (wr - el).length
    a = co - np.array(el[:])
    uU = a @ np.array(dU[:]); uF = a @ np.array(dF[:])
    rU = np.linalg.norm(a - np.outer(uU, dU[:]), axis=1); rF = np.linalg.norm(a - np.outer(uF, dF[:]), axis=1)
    zone[f'forearm{s}_plate'] = (uF > 0.05) & (uF < Lf - (0.025 if s == 'R' else 0.05)) & (rF < 0.105)
    zone[f'upperarm{s}_plate'] = (uU < -0.05) & (uU > -(Lu - 0.09)) & (rU < 0.105)
cz = Bn['Chest'].head_local.z
zone['chest_plate'] = (np.abs(co[:, 0]) < 0.13) & (co[:, 2] > cz + 0.05) & (co[:, 2] < 1.58) & (co[:, 1] < 0.0)
pa = me.attributes.get('sr_part')
if pa:
    pk = np.zeros(len(me.polygons), np.int32); pa.data.foreach_get('value', pk)
    pv = np.zeros(len(co), bool)
    for p in me.polygons:
        if pk[p.index]:
            pv[list(p.vertices)] = True
    for k in zone:
        zone[k] &= ~pv
R['zone_verts'] = {k: int(v.sum()) for k, v in zone.items()}

def deformed():
    dg = bpy.context.evaluated_depsgraph_get()
    oe = body.evaluated_get(dg); m2 = oe.to_mesh()
    c = np.array([(oe.matrix_world @ v.co)[:] for v in m2.vertices]); oe.to_mesh_clear()
    return c

TORSO = ('chest', 'spine', 'hips', 'legs', 'head')
GUN = ('forearm_R', 'barrel_R', 'barrel_shaft')
PAIRS = {'gunarm_in_torso': (GUN, TORSO),
         'upperarmR_in_torso': (('upperarm_R',), TORSO),
         'armL_in_gunarm': (('arm_L',), GUN + ('upperarm_R',)),
         'gunarm_in_armL': (GUN + ('upperarm_R',), ('arm_L',)),
         'armL_in_torso': (('arm_L',), TORSO),
         'gunarm_in_head': (GUN, ('head',)),
         'head_in_gunarm': (('head',), GUN + ('upperarm_R',)),
         'armL_in_head': (('arm_L',), ('head',)),
         'head_in_armL': (('head',), ('arm_L',)),
         'wrist_barrel_in_forearm': (('barrel_shaft',), ('forearm_R',))}
tris_all = [t.vertices[:] for t in me.loop_triangles]

RAYS = [Vector(v) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1),
                            (0.577, 0.577, 0.577), (-0.577, -0.577, 0.577))]

def inside_flags(c):
    """Per pair: {vertex: depth} for probe vertices enclosed by the host surface: the first host hit along at least 7 of 8
    directions is a back face (we are leaving the host). Depth = distance to the nearest host surface. Nested shells are
    handled because a point between an inner body and an outer armour shell first meets the armour's front face."""
    out = {}
    for name, (probe, host) in PAIRS.items():
        ht = [t for t in tris_all if all(region[i] in host for i in t)]
        pt = [t for t in tris_all if all(region[i] in probe for i in t)]
        verts = [Vector(x) for x in c]
        bvh = BVHTree.FromPolygons(verts, ht, epsilon=0.0)
        pbvh = BVHTree.FromPolygons(verts, pt, epsilon=0.0)
        d = {}
        for i in np.where(np.isin(region, probe))[0]:
            p = Vector(c[i])
            near = bvh.find_nearest(p, 0.10)
            if near[0] is None:
                continue
            back = 0
            for r in RAYS:
                hit, nrm, fi, dist = bvh.ray_cast(p, r, 0.6)
                if hit is not None and nrm.dot(r) > 0:
                    back += 1
            if back >= 7:
                d[int(i)] = near[3]
        # surface crossings (catches thin parts passing through each other without a vertex ending up inside)
        crossings = {(tuple(sorted(pt[a])), tuple(sorted(ht[b]))) for a, b in pbvh.overlap(bvh)}
        out[name] = (d, crossings)
    return out

REST_IN = None

def penetration(c):
    """Vertices inside a host surface, and probe/host triangle crossings, in this pose that were not present at rest
    (rest = the model's own overlapping shells)."""
    now = inside_flags(c)
    res = {}
    for name, (d, cr) in now.items():
        new = {i: v for i, v in d.items() if i not in REST_IN[name][0]}
        newc = cr - REST_IN[name][1]
        res[name] = {'new_verts_inside': len(new), 'max_depth_cm': round(max(new.values()) * 100, 2) if new else 0.0,
                     'new_tri_crossings': len(newc)}
        if newc:   # where: rest-pose distance of the crossing triangles from the barrel ball pivot, and their mean rest position
            pd = [min((me.vertices[i].co - _pv).length for i in a) * 100 for a, b in newc]
            hd = [min((me.vertices[i].co - _pv).length for i in b) * 100 for a, b in newc]
            res[name]['probe_pivot_dist_cm'] = [round(min(pd), 1), round(max(pd), 1)]
            res[name]['host_pivot_dist_cm'] = [round(min(hd), 1), round(max(hd), 1)]
            res[name]['probe_rest_center'] = [round(float(np.mean([me.vertices[i].co[k] for a, b in newc for i in a])), 3) for k in range(3)]
    return res

R['poses'] = {}
for spec in ['REST'] + POSES:
    if spec == 'REST':
        arm.animation_data.action = None
        for pb in arm.pose.bones:
            pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0)
        bpy.context.view_layer.update()
    else:
        act, f = spec.split(':')
        arm.animation_data.action = bpy.data.actions[act]
        sc.frame_set(int(f))
    c = deformed()
    if spec == 'REST':
        REST_IN = inside_flags(c)
    ln = np.linalg.norm(c[edges[:, 0]] - c[edges[:, 1]], axis=1)
    strain = np.abs(ln / np.maximum(rest_len, 1e-6) - 1)
    st = {}
    for r in REG:
        m = (e_reg == r) & same
        if m.any():
            st[r] = {'p95_pct': round(float(np.percentile(strain[m], 95)) * 100, 2), 'max_pct': round(float(strain[m].max()) * 100, 1)}
    zs = {}
    for k, zm in zone.items():
        m = zm[edges[:, 0]] & zm[edges[:, 1]]
        if m.any():
            zs[k] = {'p95_pct': round(float(np.percentile(strain[m], 95)) * 100, 2), 'max_pct': round(float(strain[m].max()) * 100, 2)}
    R['poses'][spec] = {'edge_strain': st, 'armour_zone_strain': zs, 'penetration': penetration(c), 'zmin': float(c[:, 2].min())}
    print('POSE', spec, 'zones', json.dumps(zs), 'penetration', json.dumps(R['poses'][spec]['penetration']))
json.dump(R, open(OUT, 'w'), indent=1)
print('topology', json.dumps(R['topology']))
print('WROTE', OUT)
