"""Build ArtSource/Arms/RArm_SwordRig/RArm_SwordRig_v01.blend: low-poly right arm joined to the approved v02 firm-grip
hand + Katana_Cyber_v01, two-bone IK with elbow pole, distributed forearm twist, wrist limits, pose presets.

  blender -b --factory-startup --python tools/ra_build.py -- load rebase rig mesh controls scene save

The approved v02 file is only opened (load) and the result is written under a new name (save refuses the protected
source paths).  Design numbers (pose targets / poles) come from work/design.json (tools/ra_design.py).
All drivers are AVERAGE / MIN (no Python expression), so every control works with Python auto-run disabled.
"""
import bpy, bmesh, os, sys, json, math
import numpy as np
from mathutils import Matrix, Vector, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A

DESIGN = json.load(open(os.path.join(A.WORK, 'design.json')))
POSES = ('normal', 'forward', 'forward_exact', 'ready', 'finish')
# in-limit targets between presets: SWORD POSE 0.25 / 0.5 / 0.625 / 0.75 shared by both forward variants (view path),
# then the 'exact' path's own waypoints nx1.. spread over 0.75..1 (ra_design.py expath), SWING CHECK 0.75
EXACT_WAYPOINTS = tuple(sorted((k for k in DESIGN['res'] if k.startswith('nx')), key=lambda k: int(k[2:])))
WAYPOINTS = ('nf25', 'nf50', 'nf62', 'nf75') + EXACT_WAYPOINTS + ('rf50',)
POLE_DIST = 0.35                     # pole sits this far beyond the elbow, away from the shoulder-wrist line
STUMP_S = 0.035                      # the v02 wrist stump ring lies 35 mm proximal of the wrist pivot (Hand.R head)


def geo(p):
    r = DESIGN['res'][p]
    S, E, W = A.SHOULDER.copy(), Vector(r['E']), Vector(r['W'])
    u = (E - S).normalized()
    F = (W - E).normalized()
    n = u.cross(F).normalized()
    Zf = n.cross(F)
    a = (W - S).normalized()
    foot = S + a * (E - S).dot(a)
    pole = E + (E - foot).normalized() * POLE_DIST
    Ht = Matrix(r['H']).to_4x4()
    Ht.translation = W
    return dict(S=S, E=E, W=W, u=u, F=F, n=n, Zf=Zf, N=Matrix((Zf, F, -n)).transposed(), Ht=Ht, pole=pole,
                elbow=math.degrees(u.angle(F)), r=r)


def bone_matrix(x, y, head):
    x = (x - y * x.dot(y)).normalized()
    M = Matrix((x, y, x.cross(y))).transposed().to_4x4()
    M.translation = head
    return M


def set_bone(eb, head, tail, xaxis):
    eb.head, eb.tail = head, tail
    y = (tail - head).normalized()
    eb.matrix = bone_matrix(xaxis, y, head)


def obj_mode(rig, mode):
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects:
        o.select_set(o is rig)
    bpy.ops.object.mode_set(mode=mode)


# ---------------------------------------------------------------------------------------------------------------- rebase
def rebase():
    """Rename, then move hand + katana rigidly so the rig object sits at the world origin and the hand rest is the
    neutral wrist of the 'normal' arm configuration (forearm straight into the hand, no twist)."""
    scn = bpy.context.scene
    scn.name = A.SCENE
    rig = bpy.data.objects['RHand_Rig']
    mesh = bpy.data.objects['RHand_Mesh']
    rig.name = rig.data.name = A.RIG
    mesh.name = mesh.data.name = A.MESH
    rig.constraints[A.DIAL_POSE].eval_time = 0.0
    rig.constraints[A.DIAL_CLOSE].eval_time = 1.0
    g = geo('normal')
    B_h = rig.data.bones['Hand.R'].matrix_local.copy()
    T = bone_matrix(g['N'].col[0].xyz, g['N'].col[1].xyz, g['W']) @ B_h.inverted()
    M_old = rig.matrix_world.copy()
    Mm = M_old.inverted() @ mesh.matrix_world
    mesh.data.transform(T @ Mm, shape_keys=True)
    rig.data.transform(T)
    rig.matrix_world = Matrix.Identity(4)
    mesh.matrix_parent_inverse = Matrix.Identity(4)
    mesh.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    hb = rig.data.bones['Hand.R'].matrix_local
    print('rebase: Hand.R rest head', tuple(round(x, 4) for x in hb.translation), 'vs design wrist', tuple(round(x, 4) for x in g['W']),
          ' rotation error %.2g' % max(abs(a - b) for ra, rb in zip(hb.to_3x3(), g['N']) for a, b in zip(ra, rb)))
    rig['ra_rebase_matrix_from_v02_rig_space'] = json.dumps([list(r) for r in T])


# ---------------------------------------------------------------------------------------------------------------- rig
def _remove_sword_pose(rig):
    ad = rig.animation_data
    gone = 0
    for fc in list(ad.drivers):
        if 'SG pose' in fc.data_path:
            ad.drivers.remove(fc)
            gone += 1
    for b in ('Hand.R', 'Forearm_Stump.R'):
        pb = rig.pose.bones[b]
        for c in list(pb.constraints):
            if c.type == 'ACTION' and c.name.startswith('SG pose'):
                pb.constraints.remove(c)
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
    act = bpy.data.actions.get('SG_PoseForward')
    if act:
        bpy.data.actions.remove(act)
    if 'sg_pose_values' in rig.keys():
        del rig['sg_pose_values']
    print('old SWORD POSE bone constraints removed (Hand.R, Forearm_Stump.R), drivers removed:', gone)


def rig():
    rig = bpy.data.objects[A.RIG]
    _remove_sword_pose(rig)
    g = geo('normal')
    S, E, W, F, n, N = g['S'], g['E'], g['W'], g['F'], g['n'], g['N']
    obj_mode(rig, 'EDIT')
    eb = rig.data.edit_bones
    eb.remove(eb['Forearm_Stump.R'])
    root = eb.new(A.ROOT_BONE)
    root.head, root.tail = S, S + Vector((0, 0, 0.06))
    root.use_deform = False
    up = eb.new(A.UPPER)
    set_bone(up, S, E, n)
    up.parent = root
    fo = eb.new(A.FORE)
    set_bone(fo, E, W, n)
    fo.parent = up
    fo.use_connect = True
    hand = eb['Hand.R']
    hx = N.col[0].xyz
    for name, h, t in ((A.TW_MID, E + F * (0.5 * A.L_FORE), E + F * (0.72 * A.L_FORE)), (A.TW_WRIST, W - F * STUMP_S, W)):
        b = eb.new(name)
        set_bone(b, h, t, hx)
        b.parent = fo
        b.use_deform = True
    # Hand.R hangs under the (clamped) wrist twist bone; MCH_WristAim.R has the Hand.R rest frame inside the forearm and
    # only carries the requested orientation that the twist / swing constraints read
    hand.parent = eb[A.TW_WRIST]
    hand.use_connect = False
    aim = eb.new(A.WRIST_AIM)
    aim.head, aim.tail, aim.roll = hand.head.copy(), hand.tail.copy(), hand.roll
    aim.parent = fo
    aim.use_deform = False
    Ht = g['Ht']
    for name, parent, length in ((A.PRE_HAND, root, 0.05), (A.IK_HAND, None, 0.08)):
        b = eb.new(name)
        b.head = Ht.translation
        b.tail = Ht.translation + Ht.col[1].xyz * length
        b.matrix = Ht
        b.parent = parent or eb[A.PRE_HAND]
        b.use_deform = False
    for name, parent in ((A.PRE_POLE, root), (A.IK_POLE, None)):
        b = eb.new(name)
        b.head, b.tail = g['pole'], g['pole'] + Vector((0, 0, 0.04))
        b.parent = parent or eb[A.PRE_POLE]
        b.use_deform = False
    bpy.ops.object.mode_set(mode='OBJECT')

    pb = rig.pose.bones
    for b in (A.ROOT_BONE, A.PRE_HAND, A.PRE_POLE, A.WRIST_AIM):
        pb[b].lock_location = pb[b].lock_rotation = pb[b].lock_scale = (True, True, True)
        pb[b].lock_rotation_w = True
    pb[A.IK_HAND].lock_scale = (True, True, True)
    pb[A.IK_POLE].lock_rotation = pb[A.IK_POLE].lock_scale = (True, True, True)
    pb[A.IK_POLE].lock_rotation_w = True
    for b in (A.UPPER, A.FORE, A.TW_MID, A.TW_WRIST, 'Hand.R'):
        pb[b].rotation_mode = 'QUATERNION'
        pb[b].lock_scale = (True, True, True)
    # elbow: hinge about Forearm.R X (local +X rotation = more flexion), limits relative to the rest flexion
    fo_pb = pb[A.FORE]
    fo_pb.lock_ik_y = fo_pb.lock_ik_z = True
    fo_pb.use_ik_limit_x = True
    fo_pb.ik_min_x = math.radians(A.LIM_ELBOW[0] - g['elbow'])
    fo_pb.ik_max_x = math.radians(A.LIM_ELBOW[1] - g['elbow'])
    for b in (A.UPPER, A.FORE):
        pb[b].ik_stretch = 0.0
    ik = fo_pb.constraints.new('IK')
    ik.name = 'RA arm IK (target IK_Hand.R, pole IK_ElbowPole.R)'
    ik.target, ik.subtarget = rig, A.IK_HAND
    ik.pole_target, ik.pole_subtarget = rig, A.IK_POLE
    ik.chain_count = 2
    ik.use_tail = True
    ik.use_stretch = False
    ik.use_rotation = False
    ik.iterations = 500
    ik.pole_angle = 0.0
    # wrist (see ra_lib): requested orientation -> clamped forearm twist -> swing of the finger axis -> swing limits.
    # No euler decomposition of the full request, so an over-limit request never jumps to another euler branch.
    aim = pb[A.WRIST_AIM]
    aim.rotation_mode = 'QUATERNION'
    cr = aim.constraints.new('COPY_ROTATION')
    cr.name = 'RA requested hand orientation = IK_Hand.R'
    cr.target, cr.subtarget = rig, A.IK_HAND
    cr.target_space = cr.owner_space = 'WORLD'
    cr.mix_mode = 'REPLACE'
    # forearm twist: swing/twist decomposition of the requested orientation, Y twist only, clamped to LIM_TWIST,
    # shared out (ForearmTwist_Wrist.R = 100 % = the frame Hand.R swings in)
    for name, share in ((A.TW_MID, A.TWIST_SHARE_MID), (A.TW_WRIST, 1.0)):
        c = pb[name].constraints.new('TRANSFORM')
        c.name = 'RA forearm twist %d%% of requested twist, clamped %+d..%+d' % (round(share * 100), *A.LIM_TWIST)
        c.target, c.subtarget = rig, A.WRIST_AIM
        c.target_space = c.owner_space = 'LOCAL'
        c.map_from = 'ROTATION'
        c.from_rotation_mode = 'SWING_TWIST_Y'
        c.from_min_y_rot, c.from_max_y_rot = (math.radians(v) for v in A.LIM_TWIST)
        c.use_motion_extrapolate = False                        # outside the range the input is clamped
        c.map_to = 'ROTATION'
        c.map_to_x_from, c.map_to_y_from, c.map_to_z_from = 'Y', 'Y', 'Y'
        c.to_min_x_rot = c.to_max_x_rot = 0.0
        c.to_min_z_rot = c.to_max_z_rot = 0.0
        c.to_min_y_rot, c.to_max_y_rot = (math.radians(v) * share for v in A.LIM_TWIST)
        c.mix_mode_rot = 'REPLACE'
    # hand: shortest-arc swing of the finger axis towards the requested one (no twist added), then flexion / deviation
    # limits on that pure swing (euler XYZ, Y free: |Y| < 90 deg for every swing below 180 deg)
    hd = pb['Hand.R']
    dt = hd.constraints.new('DAMPED_TRACK')
    dt.name = 'RA hand swing = requested finger axis'
    dt.target, dt.subtarget = rig, A.WRIST_AIM
    dt.head_tail = 1.0
    dt.track_axis = 'TRACK_Y'
    lr = hd.constraints.new('LIMIT_ROTATION')
    lr.name = 'RA wrist swing limits (local %s: X flex, Z dev)' % A.EULER
    lr.owner_space = 'LOCAL'
    lr.euler_order = A.EULER
    lr.use_legacy_behavior = False
    lr.use_limit_x = lr.use_limit_z = True
    lr.use_limit_y = False
    lr.min_x, lr.max_x = (math.radians(v) for v in A.LIM_FLEX)
    lr.min_z, lr.max_z = (math.radians(v) for v in A.LIM_DEV)
    bpy.context.view_layer.update()
    solve_pole_angle(rig, g)


def _elbow_err(rig, g):
    bpy.context.view_layer.update()
    pb = rig.pose.bones[A.FORE]
    return (Vector(rig.matrix_world @ pb.head) - g['E']).length


def solve_pole_angle(rig, g):
    ik = rig.pose.bones[A.FORE].constraints[0]
    best = min(((_set(ik, a) or _elbow_err(rig, g)), a) for a in range(-180, 180, 5))
    a0 = best[1]
    best = min(((_set(ik, a0 + d * 0.1) or _elbow_err(rig, g)), a0 + d * 0.1) for d in range(-60, 61))
    _set(ik, best[1])
    err = _elbow_err(rig, g)
    hand = rig.pose.bones['Hand.R']
    print('IK pole_angle %.1f deg: normal-pose elbow error %.2f mm, wrist error %.2f mm' % (
        best[1], err * 1000, (Vector(hand.head) - g['W']).length * 1000))


def _set(ik, deg):
    ik.pole_angle = math.radians(deg)
    return None


# ---------------------------------------------------------------------------------------------------------------- mesh
# ring table: (kind, distance, A1 half-width in the bend plane, A2 half-width along the elbow hinge axis) in metres.
# kind 'f' = forearm ring at distance s from the wrist pivot; 'e1' / 'e2' / 'e3' = elbow loops; 'u' = upper arm ring at
# distance d from the elbow; 'd' = shoulder dome ring at height h beyond the shoulder joint centre.
RINGS = [('f', 0.065, 0.0305, 0.0175), ('f', 0.100, 0.0320, 0.0230), ('f', 0.140, 0.0340, 0.0280), ('f', 0.180, 0.0345, 0.0310),
         ('e1', 0.035, 0.0320, 0.0325), ('e2', 0.0, 0.0300, 0.0340), ('e3', 0.035, 0.0325, 0.0350),
         ('u', 0.080, 0.0360, 0.0360), ('u', 0.140, 0.0400, 0.0370), ('u', 0.200, 0.0410, 0.0380), ('u', 0.250, 0.0430, 0.0410),
         ('u', 0.290, 0.0460, 0.0450), ('u', A.L_UP, 0.0480, 0.0470),
         ('d', 0.020, 0.0450, 0.0440), ('d', 0.036, 0.0360, 0.0355), ('d', 0.048, 0.0220, 0.0215)]
DOME_TIP = 0.054


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def mesh():
    rig = bpy.data.objects[A.RIG]
    ob = bpy.data.objects[A.MESH]
    me = ob.data
    g = geo('normal')
    S, E, W, F, u, n = g['S'], g['E'], g['W'], g['F'], g['u'], g['n']
    vg_old = ob.vertex_groups['Forearm_Stump.R']
    vg_old.name = A.TW_WRIST
    for name in (A.UPPER, A.FORE, A.TW_MID):
        if name not in ob.vertex_groups:
            ob.vertex_groups.new(name=name)
    gi = {vg.name: vg.index for vg in ob.vertex_groups}

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    orig_index = {v: v.index for v in bm.verts}
    dl = bm.verts.layers.deform.active
    uvl = bm.loops.layers.uv.active
    shape_layers = list(bm.verts.layers.shape.values())
    smooth_flag = any(f.smooth for f in bm.faces)
    n_hand_v, n_hand_f = len(bm.verts), len(bm.faces)

    # --- remove the flat wrist cap (faces whose verts all lie >= 31 mm proximal of the wrist pivot)
    prox = {v: (W - v.co).dot(F) for v in bm.verts}
    cap = [f for f in bm.faces if all(prox[v] > 0.031 for v in f.verts)]
    cap_set = set(cap)
    cap_verts = {v for f in cap for v in f.verts}
    interior = [v for v in cap_verts if all(f in cap_set for f in v.link_faces)]
    boundary = [v for v in cap_verts if v not in interior]
    bmesh.ops.delete(bm, geom=interior, context='VERTS')
    bmesh.ops.delete(bm, geom=[f for f in cap if f.is_valid], context='FACES_ONLY')
    # order the open boundary loop
    bset = set(boundary)
    ring0 = [boundary[0]]
    prev = None
    while True:
        cur = ring0[-1]
        nxt = [e.other_vert(cur) for e in cur.link_edges if e.is_boundary and e.other_vert(cur) in bset and e.other_vert(cur) is not prev]
        if not nxt or nxt[0] is ring0[0]:
            break
        prev = cur
        ring0.append(nxt[0])
    assert len(ring0) == len(boundary), (len(ring0), len(boundary))
    N_SEG = len(ring0)

    C0 = W - F * STUMP_S
    a1_0 = F.cross(n)
    q = [(v.co - C0) for v in ring0]
    x1 = np.array([p.dot(a1_0) for p in q])
    x2 = np.array([p.dot(n) for p in q])
    c1, c2 = (x1.max() + x1.min()) / 2, (x2.max() + x2.min()) / 2
    A10, A20 = (x1.max() - x1.min()) / 2, (x2.max() - x2.min()) / 2
    th = np.unwrap(np.arctan2((x2 - c2) / A20, (x1 - c1) / A10))
    if th[-1] < th[0]:                                       # make the angle increase along the ring order
        ring0.reverse(); x1, x2, th = x1[::-1], x2[::-1], th[::-1]
        th = np.unwrap(np.arctan2((x2 - c2) / A20, (x1 - c1) / A10))
    th_uni = th[0] + np.arange(N_SEG) * (2 * math.pi / N_SEG)
    print('wrist stump ring: %d verts, half widths %.1f x %.1f mm (bend plane x hinge axis), cap faces removed %d, cap verts removed %d' % (
        N_SEG, A10 * 1000, A20 * 1000, len(cap), len(interior)))

    # --- ring frames along the rest arm
    def frame(kind, dist):
        if kind == 'f':
            return W - F * dist, F, W.copy() - F * dist, 1.0
        if kind == 'e1':
            return E + F * dist, (F * 0.8 + u * 0.2).normalized(), None, 1.0
        if kind == 'e2':
            t = (F + u).normalized()
            return E.copy(), t, None, 1.0 / math.cos(math.radians(g['elbow']) / 2)
        if kind == 'e3':
            return E - u * dist, (u * 0.8 + F * 0.2).normalized(), None, 1.0
        if kind == 'u':
            return E - u * dist, u, None, 1.0
        if kind == 'd':
            return S - u * dist, u, None, 1.0

    rings = [ring0]
    path_s = [STUMP_S]
    ring_meta = [('stump', STUMP_S)]
    ring_w = []
    for j, (kind, dist, A1, A2) in enumerate(RINGS):
        C, t, _, miter = frame(kind, dist)
        a1 = t.cross(n).normalized()
        blend = min(1.0, (j + 1) / 3.0)                  # ring 1..3: from the stump shape to an ellipse
        thj = (1 - blend) * th + blend * th_uni
        ex1, ex2 = A1 * miter * np.cos(thj), A2 * np.sin(thj)
        sx1 = (x1 - c1) * (A1 / A10) * miter
        sx2 = (x2 - c2) * (A2 / A20)
        k = min(1.0, (j + 1) / 2.5)
        off = 1 - blend
        P1 = (1 - k) * sx1 + k * ex1 + off * c1
        P2 = (1 - k) * sx2 + k * ex2 + off * c2
        ring = []
        for i in range(N_SEG):
            v = bm.verts.new(C + a1 * float(P1[i]) + n * float(P2[i]))
            for sl in shape_layers:
                v[sl] = v.co.copy()
            ring.append(v)
        rings.append(ring)
        ring_meta.append((kind, dist))
    tip_C = S - u * DOME_TIP
    tip = bm.verts.new(tip_C)
    for sl in shape_layers:
        tip[sl] = tip.co.copy()

    # --- faces
    new_faces = []
    for j in range(len(rings) - 1):
        ra, rb = rings[j], rings[j + 1]
        band = []
        for i in range(N_SEG):
            i2 = (i + 1) % N_SEG
            band.append(bm.faces.new((ra[i], ra[i2], rb[i2], rb[i])))
        new_faces.append(band)
    cap_tris = [bm.faces.new((rings[-1][(i + 1) % N_SEG], rings[-1][i], tip)) for i in range(N_SEG)]
    bm.normal_update()
    # outward check: face normal vs direction from the arm axis (band centre) to the face centre
    flips = 0
    for j, band in enumerate(new_faces):
        cen = sum((v.co for v in rings[j + 1]), Vector()) / N_SEG
        f = band[0]
        if f.normal.dot(f.calc_center_median() - cen) < 0:
            for f in band:
                f.normal_flip()
            flips += 1
    f = cap_tris[0]
    if f.normal.dot(f.calc_center_median() - (S - u * 0.02)) < 0:
        for f in cap_tris:
            f.normal_flip()
    all_new = [f for band in new_faces for f in band] + cap_tris
    for f in all_new:
        f.smooth = smooth_flag
        f.material_index = 0
    print('arm faces %d quads + %d cap triangles, %d bands flipped to face outward' % (
        sum(len(b) for b in new_faces), len(cap_tris), flips))

    # --- weights (rest-pose path parameter)
    def weights(kind, dist):
        w = {}
        if kind in ('f', 'e1'):
            s = dist if kind == 'f' else A.L_FORE - dist
            t = 1 - s / A.L_FORE
            f_tw = min(1.0, max(0.0, (t - 0.15) / (0.86 - 0.15)))
            w_up = 0.2 if kind == 'e1' else 0.0
        elif kind == 'e2':
            f_tw, w_up = 0.0, 0.5
        elif kind == 'e3':
            f_tw, w_up = 0.0, 0.8
        else:
            return {A.UPPER: 1.0}
        rest = 1 - w_up
        if f_tw <= 0.5:
            w[A.FORE], w[A.TW_MID] = rest * (1 - 2 * f_tw), rest * 2 * f_tw
        else:
            w[A.TW_MID], w[A.TW_WRIST] = rest * (2 - 2 * f_tw), rest * (2 * f_tw - 1)
        if w_up:
            w[A.UPPER] = w_up
        return {k: v for k, v in w.items() if v > 1e-6}

    for ring, (kind, dist) in zip(rings[1:], ring_meta[1:]):
        wt = weights(kind, dist)
        for v in ring:
            for k, val in wt.items():
                v[dl][gi[k]] = val
        ring_w.append((kind, dist, {k: round(v, 3) for k, v in wt.items()}))
    tip[dl][gi[A.UPPER]] = 1.0
    for r in ring_w:
        print('  ring %-3s %.3f  weights %s' % r)

    # --- UVs: hand islands scaled into the left half, the arm unwrapped as one cylinder on the right
    hand_loops = [l for f in bm.faces if f not in set(all_new) for l in f.loops]
    uv = np.array([l[uvl].uv[:] for l in hand_loops])
    uv_area = sum(abs(_tri_area2d([l[uvl].uv for l in f.loops])) for f in bm.faces if f not in set(all_new))
    area3 = sum(f.calc_area() for f in bm.faces if f not in set(all_new))
    dens_h = math.sqrt(uv_area / area3)
    arm_len = sum((sum((v.co for v in rings[j + 1]), Vector()) / N_SEG - sum((v.co for v in rings[j]), Vector()) / N_SEG).length
                  for j in range(len(rings) - 1)) + DOME_TIP * 0.6
    circ = max(_ring_len(r) for r in rings)
    D = min(0.96 / arm_len, 0.42 / circ)
    span = uv.max(0) - uv.min(0)
    sh = min(D / dens_h, 0.48 / span.max())
    D = min(D, sh * dens_h)
    lo = uv.min(0)
    for l in hand_loops:
        l[uvl].uv = (Vector(l[uvl].uv) - Vector(lo)) * sh + Vector((0.01, 0.01))
    vcum = [0.0]
    for j in range(len(rings) - 1):
        vcum.append(vcum[-1] + (sum((v.co for v in rings[j + 1]), Vector()) / N_SEG - sum((v.co for v in rings[j]), Vector()) / N_SEG).length)
    vtip = vcum[-1] + DOME_TIP * 0.6
    idx = {}
    for j, r in enumerate(rings):
        L = _ring_len(r)
        for i, v in enumerate(r):
            idx[v] = (j, i, L)
    U0 = 0.52 + 0.46 / 2

    def uv_of(v, i_override=None):
        if v is tip:
            return Vector((U0, 0.01 + vtip * D))
        j, i, L = idx[v]
        i = i if i_override is None else i_override
        return Vector((U0 + (i / N_SEG - 0.5) * L * D, 0.01 + vcum[j] * D))

    for f in all_new:
        ids = [idx[v][1] if v is not tip else None for v in f.verts]
        wrap = any(i == N_SEG - 1 for i in ids if i is not None) and any(i == 0 for i in ids if i is not None)
        for l in f.loops:
            i = idx[l.vert][1] if l.vert is not tip else None
            l[uvl].uv = uv_of(l.vert, N_SEG if (wrap and i == 0) else None)
    print('UV: hand islands scaled x%.3f into u,v < %.2f; arm cylinder %.3f m long, max girth %.3f m, %.2f UV/m (hand %.2f UV/m)' % (
        sh, float((span * sh).max()) + 0.01, arm_len, circ, D, dens_h * sh))

    # new vertices may reuse the freed slots of the removed cap: put the v02 hand vertices first, in their v02 order
    new_order = {v: k for k, v in enumerate([v for r in rings[1:] for v in r] + [tip])}
    bm.verts.sort(key=lambda v: 1000000 + new_order[v] if v in new_order else orig_index[v])
    bm.verts.index_update()
    bm.to_mesh(me)
    bm.free()
    me.update()
    print('mesh: %d -> %d verts, %d -> %d faces (hand + arm), shape keys %s' % (
        n_hand_v, len(me.vertices), n_hand_f, len(me.polygons), [k.name for k in me.shape_keys.key_blocks]))
    ob['ra_rings'] = json.dumps(ring_w)
    ob['ra_hand_verts'] = n_hand_v - len(interior)          # v02 hand vertices keep their order and come first
    _check_manifold(me)


def _tri_area2d(pts):
    a = 0.0
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[0], pts[i], pts[i + 1]
        a += ((x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)) / 2
    return a


def _ring_len(r):
    return sum((r[i].co - r[(i + 1) % len(r)].co).length for i in range(len(r)))


def _check_manifold(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    nb = sum(1 for e in bm.edges if e.is_boundary)
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    empty = sum(1 for v in me.vertices if not v.groups)
    print('closed mesh: boundary edges %d, non-manifold edges %d, vertices without weights %d' % (nb, nm, empty))


# ---------------------------------------------------------------------------------------------------------------- controls
def _fcurves(act):
    return [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]


def _key_action(rig, name, keys_fn):
    ad = rig.animation_data_create()
    ad.action = None
    act = bpy.data.actions.new(name)
    ad.action = act
    keys_fn()
    slot = ad.action_slot
    ad.action = None
    act.use_fake_user = True
    for fc in _fcurves(act):
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    return act, slot


def _local(rig, bone, M_target):
    """pose-bone basis (loc, quat) that puts a bone with a resting parent at armature-space matrix M_target."""
    B = rig.data.bones[bone].matrix_local
    L = B.inverted() @ M_target
    return L.translation.copy(), L.to_quaternion()


def _driver(owner, path, dial, keys=None, name='dial', interp='LINEAR', extra=None, dtype='AVERAGE'):
    """AVERAGE (or MAX) driver reading dial eval_time(s) / rig custom properties, optional mapping curve. No Python."""
    rig = bpy.data.objects[A.RIG]
    owner.driver_remove(path)
    fc = owner.driver_add(path)
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    d = fc.driver
    d.type = dtype
    for vname, dpath in [(name, 'constraints["%s"].eval_time' % dial)] + list(extra or []):
        v = d.variables.new()
        v.name = vname
        v.type = 'SINGLE_PROP'
        v.targets[0].id_type = 'OBJECT'
        v.targets[0].id = rig
        v.targets[0].data_path = dpath
    if keys:
        fc.keyframe_points.clear()               # Blender 5 adds (0,0),(1,1) keys to new driver curves
        for x, y in keys:
            k = fc.keyframe_points.insert(x, y)
            k.interpolation = interp
        fc.extrapolation = 'CONSTANT'
    fc.update()
    return fc


def _dial(rig, name, value):
    """a dial = Action constraint on the rig object with the v02 no-motion action; it only holds eval_time."""
    c = rig.constraints.get(name) or rig.constraints.new('ACTION')
    c.name = name
    c.action = bpy.data.actions[A.ACT_DIAL]
    c.action_slot = rig.constraints[A.DIAL_POSE].action_slot
    c.use_eval_time = True
    c.frame_start, c.frame_end = 0, 100
    c.mix_mode = 'BEFORE_FULL'
    c.eval_time = value
    c.show_expanded = True
    return c


def controls():
    rig = bpy.data.objects[A.RIG]
    G = {p: geo(p) for p in POSES + WAYPOINTS if p in DESIGN['res']}
    pb = rig.pose.bones

    def put(p):
        lh, qh = _local(rig, A.PRE_HAND, G[p]['Ht'])
        Mp = Matrix.Translation(G[p]['pole']) @ rig.data.bones[A.PRE_POLE].matrix_local.to_3x3().to_4x4()
        lp, _ = _local(rig, A.PRE_POLE, Mp)
        return lh, qh, lp

    vals = {p: put(p) for p in G}
    vals['normal'] = (Vector(), Quaternion(), Vector())            # PRESET_*.R rest = the normal preset

    def chain(seq):
        """keep consecutive quaternion keys in the same hemisphere so the linear key interpolation takes the short way."""
        for a, b in zip(seq, seq[1:]):
            if vals[b][1].dot(vals[a][1]) < 0:
                vals[b] = (vals[b][0], -vals[b][1], vals[b][2])

    shared = [(0, 'normal')] + [(fr, w) for fr, w in ((25, 'nf25'), (50, 'nf50'), (62.5, 'nf62'), (75, 'nf75')) if w in vals]
    pose_frames = shared + [(100, 'forward')]
    # exact: the same keys up to 0.75, then its own in-limit waypoints (elbow swings up over the top, not through the
    # shoulder-wrist line), so the variant switch changes nothing below SWORD POSE 0.75.  The waypoints are spaced over
    # 0.75..1 in proportion to how much each leg moves (largest of swivel deg, hand turn deg, wrist travel / 5 mm) so the
    # elbow swings up at an even rate instead of fastest in the first leg.
    leg = ['nf75'] + list(EXACT_WAYPOINTS) + ['forward_exact']

    def leg_len(a, b):
        ra, rb = DESIGN['res'][a], DESIGN['res'][b]
        turn = math.degrees(Matrix(ra['H']).to_quaternion().rotation_difference(Matrix(rb['H']).to_quaternion()).angle)
        return max(abs(rb['phi'] - ra['phi']), min(turn, 360 - turn), (Vector(rb['W']) - Vector(ra['W'])).length * 1000 / 5)
    lens = [leg_len(a, b) for a, b in zip(leg, leg[1:])]
    cum = [sum(lens[:i + 1]) / sum(lens) for i in range(len(lens))]
    exact_frames = shared + [(75 + 25 * c, w) for c, w in zip(cum[:-1], EXACT_WAYPOINTS)] + [(100, 'forward_exact')]
    chk_frames = [(0, 'ready'), (50, 'ready')] + ([(75, 'rf50')] if 'rf50' in vals else []) + [(100, 'finish')]
    chain([p for _, p in pose_frames])
    chain([p for _, p in exact_frames])
    chain([p for _, p in chk_frames][1:])
    print('preset keys: SWORD POSE (view)', pose_frames, '\n             SWORD POSE (exact)', exact_frames,
          '\n             SWING CHECK', chk_frames)

    def keyer(frames):
        def run():
            for fr, p in frames:
                lh, qh, lp = vals[p]
                h, o = pb[A.PRE_HAND], pb[A.PRE_POLE]
                h.location, h.rotation_quaternion = lh, qh
                o.location = lp
                h.keyframe_insert('location', frame=fr, group=A.PRE_HAND)
                h.keyframe_insert('rotation_quaternion', frame=fr, group=A.PRE_HAND)
                o.keyframe_insert('location', frame=fr, group=A.PRE_POLE)
        return run

    act_pose, slot_pose = _key_action(rig, A.ACT_POSE, keyer(pose_frames))
    act_exact, slot_exact = _key_action(rig, A.ACT_POSE_EXACT, keyer(exact_frames))
    act_chk, slot_chk = _key_action(rig, A.ACT_CHECK, keyer(chk_frames))
    for b in (A.PRE_HAND, A.PRE_POLE):
        pb[b].location = (0, 0, 0)
        pb[b].rotation_quaternion = (1, 0, 0, 0)

    _dial(rig, A.DIAL_VARIANT, 0.0)
    _dial(rig, A.DIAL_CHECK, 0.0)
    # (the two v02 dials already exist; the new ones use the same no-motion mechanism)
    # SWING CHECK 0 -> 0.25 first caps SWORD POSE down to 0 (a forward pose runs back to normal along its own in-limit
    # preset path), then 0.25 -> 0.5 fades normal into ready (mix REPLACE).  Sequential on purpose: cross-fading a
    # forward-path pose with ready (concurrently or directly) lets the hand slerp take the other way round once the two
    # orientations are > 180 deg apart (measured: a 54 deg hand jump from forward_exact) and, directly, turns the
    # forearm through 180 deg.  The only cross-fade left is normal -> ready.  The cap is a driven custom property; the
    # SWORD POSE actions run at MIN(SWORD POSE, cap).  At SWORD POSE 0 the dial does nothing below 0.25.
    rig[A.PROP_CAP] = 1.0
    rig.id_properties_ui(A.PROP_CAP).update(
        min=0.0, max=1.0, precision=3,
        description='mechanism, driven by SWING CHECK (do not edit): the SWORD POSE presets run at MIN(SWORD POSE, this); '
                    'SWING CHECK 0 -> 0.25 takes it 1 -> 0 so a forward pose returns to normal before ready fades in')
    _driver(rig, '["%s"]' % A.PROP_CAP, A.DIAL_CHECK, keys=((0.0, 1.0), (0.25, 0.0)), name='check')
    check_ramp = ((0.25, 0.0), (0.5, 1.0))
    # FORWARD VARIANT is a switch at 0.5 (CONSTANT keys): exactly one SWORD POSE action has influence 1, never a blend
    view_on, exact_on = ((0.0, 1.0), (0.5, 0.0)), ((0.0, 0.0), (0.5, 1.0))
    for b in (A.PRE_HAND, A.PRE_POLE):
        for con_name, act, slot, dial, mix, infl_dial, infl, interp in (
                (A.CON_POSE, act_pose, slot_pose, A.DIAL_POSE, 'BEFORE_SPLIT', A.DIAL_VARIANT, view_on, 'CONSTANT'),
                (A.CON_POSE_EXACT, act_exact, slot_exact, A.DIAL_POSE, 'BEFORE_SPLIT', A.DIAL_VARIANT, exact_on, 'CONSTANT'),
                (A.CON_CHECK, act_chk, slot_chk, A.DIAL_CHECK, 'REPLACE', A.DIAL_CHECK, check_ramp, 'LINEAR')):
            k = pb[b].constraints.new('ACTION')
            k.name = con_name
            k.action, k.action_slot = act, slot
            k.use_eval_time = True
            k.frame_start, k.frame_end = 0, 100
            k.mix_mode = mix
            k.owner_space = 'LOCAL'
            k.show_expanded = False
            if dial == A.DIAL_POSE:
                _driver(k, 'eval_time', dial, extra=[('cap', '["%s"]' % A.PROP_CAP)], dtype='MIN')
            else:
                _driver(k, 'eval_time', dial)
            _driver(k, 'influence', infl_dial, keys=infl, name='switch', interp=interp)

    # read-outs: how far the hand is from the IK target (reach / limits), no Python (AVERAGE + mapping curve)
    for prop, vtype, keys, desc in ((A.READ_GAP, 'LOC_DIFF', ((0.0, 0.0), (1.0, 1000.0)),
                                     'distance from IK_Hand.R to the actual wrist (Hand.R head); > 0 = target out of reach'),
                                    (A.READ_TURN, 'ROTATION_DIFF', ((0.0, 0.0), (math.pi, 180.0)),
                                     'angle between IK_Hand.R and Hand.R; > 0 = wrist / forearm-rotation limit reached')):
        rig[prop] = 0.0
        rig.id_properties_ui(prop).update(description=desc, precision=2)
        rig.driver_remove('["%s"]' % prop)
        fc = rig.driver_add('["%s"]' % prop)
        for m in list(fc.modifiers):
            fc.modifiers.remove(m)
        d = fc.driver
        d.type = 'AVERAGE'
        v = d.variables.new()
        v.name = 'gap'
        v.type = vtype
        for t, bone in zip(v.targets, (A.IK_HAND, 'Hand.R')):
            t.id = rig
            t.bone_target = bone
            t.transform_space = 'WORLD_SPACE'
        fc.keyframe_points.clear()
        for x, y in keys:
            k = fc.keyframe_points.insert(x, y)
            k.interpolation = 'LINEAR'
        fc.extrapolation = 'LINEAR'
        fc.update()
    bpy.context.view_layer.update()
    drv = rig.animation_data.drivers
    print('controls: drivers %d (types %s, python expressions %d, valid %s)' % (
        len(drv), sorted({f.driver.type for f in drv}), sum(1 for f in drv if f.driver.type == 'SCRIPTED'),
        all(f.driver.is_valid for f in drv)))
    for p in POSES:
        set_pose(p)
        h = rig.pose.bones['Hand.R']
        print('  preset %-8s wrist error %.2f mm  elbow error %.2f mm  read-outs %.2f mm / %.2f deg' % (
            p, (Vector(h.head) - G[p]['W']).length * 1000, (Vector(rig.pose.bones[A.FORE].head) - G[p]['E']).length * 1000,
            rig[A.READ_GAP], rig[A.READ_TURN]))
    set_pose('normal')


# (SWORD POSE, SWING CHECK, FORWARD VARIANT)
PRESET_DIALS = {'normal': (0.0, 0.0, 0.0), 'forward': (1.0, 0.0, 0.0), 'forward_exact': (1.0, 0.0, 1.0),
                'ready': (0.0, 0.5, 0.0), 'finish': (0.0, 1.0, 0.0)}


def set_pose(p, close=1.0):
    rig = bpy.data.objects[A.RIG]
    sp, ck, var = PRESET_DIALS[p]
    rig.constraints[A.DIAL_CLOSE].eval_time = close
    rig.constraints[A.DIAL_POSE].eval_time = sp
    rig.constraints[A.DIAL_CHECK].eval_time = ck
    rig.constraints[A.DIAL_VARIANT].eval_time = var
    bpy.context.view_layer.update()


# ---------------------------------------------------------------------------------------------------------------- scene
README = """RArm_SwordRig_v01 - low-poly right arm joined to the approved RHand_SwordGrips_v02 firm grip + Katana_Cyber_v01

OPEN: the file opens with RArm_Rig in Pose Mode, IK_Hand.R selected, Properties on the Object Constraint tab.

CONTROLS (all work with Python auto-run disabled; drivers are AVERAGE / MIN only, no Python expression)
 IK_Hand.R      (circle + axes at the wrist)  G / R in Pose Mode: moves / turns the hand and katana. The arm follows (IK).
 IK_ElbowPole.R (small diamond beyond the elbow)  G: swings the elbow around the shoulder-wrist line.
                Alt+G / Alt+R on either control returns it to the active preset (your moves are offsets on top of it).
 Object Constraint tab of RArm_Rig, drag  Evaluation Time:
   'GRIP CLOSE  0=open  1=sword grasp'   unchanged from v02 (fingers 0..0.70, thumb 0.70..1, FG_GripConform).
   'SWORD POSE  0=normal  1=forward'     moves the IK target + pole presets from normal to the forward the switch below
                                         selects, through in-limit waypoints (0.25 / 0.5 / 0.625 / 0.75 shared by both;
                                         exact adds its own between 0.75 and 1 where the elbow swings up over the top).
   'FWD SWITCH <.5 view >=.5 exact'      FORWARD VARIANT, a SWITCH, not a blend (both forwards PROVISIONAL, user decision
                                         pending): below 0.5 = view (blade 16 deg off the camera axis, hand upper right,
                                         forearm visible); 0.5 and above = exact (blade on the camera axis, elbow raised,
                                         forearm across the upper frame).  Both paths are identical up to SWORD POSE 0.75,
                                         so flipping it there changes nothing; above 0.75 it jumps to the other path.
   'SWING CHECK 0=off .5=ready 1=end'    review poses for a diagonal slash: 0.5 = ready at the upper right of the
                                         screen, 1 = finish at the lower left. 0 = off (SWORD POSE in charge);
                                         0..0.25 runs SWORD POSE back to 0 along its own path (from a forward pose the
                                         arm returns to normal; at SWORD POSE 0 nothing moves), 0.25..0.5 fades normal into ready,
                                         0.5..1 = ready -> finish (interpolated target + pole through one in-limit
                                         waypoint at 0.75; a diagnostic transition, not an animation).
 Object Properties > Custom Properties of RArm_Rig (read-only, driven; open the collapsed panel):
   'IK reach gap (mm)'   distance target -> actual wrist. > 0 when the target is out of reach (the arm never stretches).
   'IK turn gap (deg)'   > 0 when a wrist / forearm-rotation limit stops the hand from matching the target's turn.
   'mech SWORD POSE cap (driven)'   mechanism of SWING CHECK (above); not a control.

WRIST LIMITS: the IK_Hand.R turn is split into forearm rotation (twist about the fingers, -80..+80, shared by the
forearm twist bones) and a swing of the finger axis (flexion -60..+70, deviation -20 radial..+35 ulnar). A turn past a
limit stops the hand at that limit and grows 'IK turn gap'; it does not flip to another solution. Only a request that
points the fingers straight back along the forearm (swing 180) or turns the forearm exactly 180 has no defined answer.

OWNERSHIP: PRESET_Hand.R / PRESET_ElbowPole.R (hidden) carry the dial presets; IK_Hand.R / IK_ElbowPole.R are their
children and hold only your offsets. Arm bones are IK / constraint driven; do not pose them by hand.
Fingers keep the v02 GRIP CLOSE mechanism (manual finger rotations add on top, as in v02).
"""


def _widget(name, verts, edges, col):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, edges, [])
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def scene():
    scn = bpy.context.scene
    rig = bpy.data.objects[A.RIG]
    arm = rig.data
    # widgets (never rendered)
    wcol = bpy.data.collections.get('RA_Widgets') or bpy.data.collections.new('RA_Widgets')
    if wcol.name not in scn.collection.children:
        scn.collection.children.link(wcol)
    wcol.hide_render = True
    k = 24
    circ = [(math.cos(2 * math.pi * i / k), 0.0, math.sin(2 * math.pi * i / k)) for i in range(k)]
    verts = circ + [(0, 0, 0), (0, 1.3, 0), (0.0, 0, 0), (0.6, 0, 0), (0, 0, 0), (0, 0, 0.6)]
    edges = [(i, (i + 1) % k) for i in range(k)] + [(k, k + 1), (k + 2, k + 3), (k + 4, k + 5)]
    w_hand = bpy.data.objects.get('WGT_IK_Hand') or _widget('WGT_IK_Hand', verts, edges, wcol)
    oct_v = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    oct_e = [(a, b) for a in (0, 1) for b in (2, 3, 4, 5)] + [(2, 4), (4, 3), (3, 5), (5, 2)]
    w_pole = bpy.data.objects.get('WGT_IK_Pole') or _widget('WGT_IK_Pole', oct_v, oct_e, wcol)
    pb = rig.pose.bones
    pb[A.IK_HAND].custom_shape = w_hand
    pb[A.IK_HAND].custom_shape_scale_xyz = (0.75, 0.75, 0.75)       # bone length 0.08 -> circle radius 60 mm
    pb[A.IK_HAND].use_custom_shape_bone_size = True
    pb[A.IK_POLE].custom_shape = w_pole
    pb[A.IK_POLE].custom_shape_scale_xyz = (0.5, 0.5, 0.5)          # bone length 0.04 -> 20 mm
    for b, theme in ((A.IK_HAND, 'THEME09'), (A.IK_POLE, 'THEME03')):
        arm.bones[b].color.palette = theme
        pb[b].color.palette = theme
    wcol.hide_viewport = True
    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name == 'RA_Widgets':
            lc.exclude = True
    # bone collections
    for bc in list(arm.collections_all):
        arm.collections.remove(bc)
    cols = {}
    for name, vis in (('Arm IK Controls', True), ('Hand Fingers', True), ('Arm Deform (constraint driven)', False),
                      ('Mechanism (presets, root, socket)', False)):
        cols[name] = arm.collections.new(name)
        cols[name].is_visible = vis
    for b in arm.bones:
        if b.name in (A.IK_HAND, A.IK_POLE):
            c = 'Arm IK Controls'
        elif b.name in (A.UPPER, A.FORE, A.TW_MID, A.TW_WRIST, 'Hand.R'):
            c = 'Arm Deform (constraint driven)'
        elif b.name in (A.ROOT_BONE, A.PRE_HAND, A.PRE_POLE, A.SOCKET, A.WRIST_AIM):
            c = 'Mechanism (presets, root, socket)'
        else:
            c = 'Hand Fingers'
        cols[c].assign(b)
    rig.show_in_front = True
    arm.display_type = 'WIRE'
    # cameras: world orthos (side existed in v02, add front), joint close-ups riding on the arm bones
    col = bpy.data.collections['SG_Cameras_Lights']
    front = bpy.data.objects.get('QA_World_Front') or bpy.data.objects.new('QA_World_Front', bpy.data.cameras.new('QA_World_Front'))
    if front.name not in col.objects:
        col.objects.link(front)
    front.data.type = 'ORTHO'
    front.data.ortho_scale = 1.5
    front.location = A.EYE + Vector((0.0, 2.0, -0.15))
    front.rotation_euler = (math.radians(90), 0, math.radians(180))
    for cam in ('QA_World_SideRight', 'QA_World_Top'):
        bpy.data.objects[cam].data.ortho_scale = 1.5
    bpy.data.objects['QA_World_SideRight'].location = A.EYE + Vector((1.6, 0.25, -0.15))
    bpy.data.objects['QA_World_Top'].location = A.EYE + Vector((0.0, 0.25, 1.0))
    txt = bpy.data.texts.get('README_ArmRig') or bpy.data.texts.new('README_ArmRig')
    txt.clear()
    txt.write(README)
    txt.use_fake_user = True
    old = bpy.data.texts.get('README_SwordGrips')
    if old:
        bpy.data.texts.remove(old)
    # saved UI state: rig active in Pose Mode, IK_Hand.R selected, Object Constraint tab, FP camera view
    set_pose('normal')
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    for p in rig.pose.bones:
        p.select = False
    rig.pose.bones[A.IK_HAND].select = True
    arm.bones.active = arm.bones[A.IK_HAND]
    for scr in bpy.data.screens:
        for area in scr.areas:
            sp = area.spaces.active
            if area.type == 'PROPERTIES':
                sp.context = 'CONSTRAINT'
            elif area.type == 'VIEW_3D':
                sp.region_3d.view_perspective = 'CAMERA'
                sp.region_3d.view_camera_zoom = 0.0
                sp.region_3d.view_camera_offset = (0.0, 0.0)
                sp.shading.type = 'SOLID'
                sp.overlay.show_relationship_lines = False
            elif area.type == 'TEXT_EDITOR':
                sp.text = txt
    print('UI: active', bpy.context.view_layer.objects.active.name, 'mode', rig.mode, 'active bone', arm.bones.active.name,
          'properties contexts', sorted({a.spaces.active.context for s in bpy.data.screens for a in s.areas if a.type == 'PROPERTIES'}))


STEPS = {'rebase': rebase, 'rig': rig, 'mesh': mesh, 'controls': controls, 'scene': scene}

if __name__ == '__main__':
    for step in sys.argv[sys.argv.index('--') + 1:]:
        name, _, arg = step.partition(':')
        print('=' * 20, step)
        if name == 'save':
            path = os.path.abspath(arg or A.OUT_BLEND)
            if any(os.path.normcase(path) == os.path.normcase(os.path.abspath(p)) for p in A.PROTECTED):
                raise SystemExit('refusing to overwrite a protected source file: ' + path)
            if bpy.context.object and bpy.context.object.mode != 'POSE' and bpy.context.object.type == 'ARMATURE':
                pass
            bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
            print('saved', path)
        elif name == 'load':
            bpy.ops.wm.open_mainfile(filepath=arg or A.V02, load_ui=True)
        else:
            STEPS[name]()
