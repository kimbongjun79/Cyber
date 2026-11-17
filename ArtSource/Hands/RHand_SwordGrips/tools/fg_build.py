"""Build RHand_SwordGrips_v02.blend (firm grip) from the approved v01 file. v01 is only read (open + save-as).

  blender -b --factory-startup --python tools/fg_build.py -- STEP [STEP ...]
STEP  load[:path]      open a blend (default RHand_SwordGrips_v01.blend, UI kept)
      refine           palm refinement: 2+2 edge loops in the two palm bands the handle crosses (all quads)
      socket           seat the handle 1.5 mm deeper into the palm (socket bone), keep the katana's world placement
                       in both approved poses by moving the rig object (pose 0) and the forearm key (pose 1)
      controls         SG_GripClose keys from fg_solution.json (env FG_SOLUTION overrides the path), MCP rotation
                       order ZYX, FG_GripConform shape key + its GRIP CLOSE driver (AVERAGE, no Python)
      conform          FG_GripConform data (palm wrap + pad compression) computed at the solved firm grasp
      scene            README text, UI state (RHand_Rig active/selected, Properties on the constraint tab)
      save[:path]      save (default RHand_SwordGrips_v02.blend; refuses the v01 path)
Full order: load refine socket save:work_v02/fg_base.blend | fg_solve.py write | load:work_v02/fg_base.blend
            controls conform scene save
"""
import bpy, bmesh, os, sys, json, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sg_lib as L

V01 = os.path.join(L.ROOT, 'RHand_SwordGrips_v01.blend')
V02 = os.path.join(L.ROOT, 'RHand_SwordGrips_v02.blend')
FG_SOLUTION = os.environ.get('FG_SOLUTION') or os.path.join(L.HERE, 'fg_solution.json')
SEAT = 0.0015                 # handle moved 1.5 mm towards the palm (rig rest +Z = dorsal)
SHAPE = 'FG_GripConform'


def refine():
    """Two extra edge loops in each of the two palm bands the handle crosses (rest rows y 45->65 and 65->MCP row),
    i.e. loop cuts at about y 52/58 and 70/75 mm. Full rings keep the palm all-quad; weights/UVs are interpolated
    by the edge split."""
    mesh = bpy.data.objects[L.MESH]
    me = mesh.data
    bm = bmesh.new()
    bm.from_mesh(me)
    n0 = len(bm.verts)
    groups = L.dominant_groups(mesh)
    palm = {'Hand.R', L.STUMP, 'Thumb_1_CMC.R'}

    def ring(y_lo, y_hi_min, y_hi_max):
        out = []
        for e in bm.edges:
            a, b = sorted(e.verts, key=lambda v: v.co.y)
            if a.index < n0 and b.index < n0 and groups[a.index] in palm and groups[b.index] in palm \
                    and abs(a.co.y - y_lo) < 0.0015 and y_hi_min < b.co.y < y_hi_max and abs(a.co.x - b.co.x) < 0.006:
                out.append(e)
        return out
    r1 = ring(0.045, 0.060, 0.070)
    r2 = ring(0.065, 0.068, 0.090)
    print('edge rings: 45->65 %d edges, 65->MCP %d edges' % (len(r1), len(r2)))
    bmesh.ops.subdivide_edges(bm, edges=r1 + r2, cuts=2, use_grid_fill=False, quad_corner_type='STRAIGHT_CUT')
    bm.to_mesh(me)
    bm.free()
    me.update()
    print('refine: verts %d -> %d, faces %d (%s)' % (n0, len(me.vertices), len(me.polygons),
          {n: sum(1 for p in me.polygons if len(p.vertices) == n) for n in (3, 4, 5, 6)}))
    empty = [v.index for v in me.vertices if not v.groups]
    print('vertices without weights:', empty)


def _sword_world(pose):
    L.set_dials(pose=pose)
    return Matrix(bpy.data.objects[L.SWORD].matrix_world)


def _act_fcurves(act):
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


def socket():
    rig = bpy.data.objects[L.RIG]
    L.set_dials(close=1.0)
    ref = {p: _sword_world(p) for p in (0.0, 0.5, 1.0)}
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects:
        o.select_set(o is rig)
    bpy.ops.object.mode_set(mode='EDIT')
    sb = rig.data.edit_bones[L.SOCKET]
    sb.head = sb.head + Vector((0, 0, SEAT))
    sb.tail = sb.tail + Vector((0, 0, SEAT))
    bpy.ops.object.mode_set(mode='OBJECT')
    # pose 0: move the rig object so the katana is where v01 had it
    d0 = _sword_world(0.0).translation - ref[0.0].translation
    rig.matrix_world.translation -= d0
    # pose 1: correct the forearm stump forward location key (bone-local of the parentless stump bone)
    d1 = _sword_world(1.0).translation - ref[1.0].translation
    Rs = (rig.matrix_world.to_3x3() @ rig.data.bones[L.STUMP].matrix_local.to_3x3())
    dloc = Rs.inverted() @ (-d1)
    act = bpy.data.actions[L.ACT_POSE]
    for fc in _act_fcurves(act):
        if fc.data_path == 'pose.bones["%s"].location' % L.STUMP:
            for k in fc.keyframe_points:
                if abs(k.co.x - 100) < 1e-3:
                    k.co.y += dloc[fc.array_index]
                    k.handle_left.y += dloc[fc.array_index]
                    k.handle_right.y += dloc[fc.array_index]
            fc.update()
    pv = json.loads(rig['sg_pose_values'])
    pv['stump_forward_loc'] = [a + b for a, b in zip(pv['stump_forward_loc'], dloc)]
    pv['fg_seat_mm'] = SEAT * 1000
    rig['sg_pose_values'] = json.dumps(pv)
    bpy.context.view_layer.update()
    for p in (0.0, 0.5, 1.0):
        S = _sword_world(p)
        dt = (S.translation - ref[p].translation).length
        dr = max(abs(a - b) for ra, rb in zip(S.to_3x3(), ref[p].to_3x3()) for a, b in zip(ra, rb))
        print('socket seat: katana world vs v01 at pose %.1f  translation %.4f mm  rotation matrix max diff %.2g' % (p, dt * 1000, dr))
    L.set_dials(close=1.0, pose=0.0)


# ---------------------------------------------------------------- controls: new SG_GripClose keys + conform driver
DRIVER_KEYS = ((0.45, 0.0), (0.70, 1.0))     # GRIP CLOSE -> FG_GripConform value (fingers arrive at 0.70)


def controls():
    sol = json.load(open(FG_SOLUTION))
    rig = bpy.data.objects[L.RIG]
    mesh = bpy.data.objects[L.MESH]
    for b in ('Index_1_MCP.R', 'Middle_1_MCP.R', 'Ring_1_MCP.R', 'Pinky_1_MCP.R'):
        rig.pose.bones[b].rotation_mode = 'ZYX'          # ab/adduction (z) before flexion (x)
    act = bpy.data.actions[L.ACT_CLOSE]
    done = 0
    for fc in _act_fcurves(act):
        bone = fc.data_path.split('"')[1]
        keys = sol['close_keys'][bone]
        fc.keyframe_points.clear()
        for fr, val in keys:
            k = fc.keyframe_points.insert(fr, math.radians(val[fc.array_index]), options={'FAST'})
            k.interpolation = 'LINEAR'
        fc.update()
        done += 1
    print('SG_GripClose: rewrote %d fcurves from fg_solution.json' % done)
    # conform shape key, driven by the GRIP CLOSE dial (AVERAGE driver + F-curve mapping, no Python)
    if mesh.data.shape_keys is None:
        mesh.shape_key_add(name='Basis', from_mix=False)
    kb = mesh.data.shape_keys.key_blocks.get(SHAPE) or mesh.shape_key_add(name=SHAPE, from_mix=False)
    kb.slider_min, kb.slider_max = 0.0, 1.0
    kb.driver_remove('value')
    fc = kb.driver_add('value')
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    d = fc.driver
    d.type = 'AVERAGE'
    v = d.variables.new()
    v.name = 'grip_close'
    v.type = 'SINGLE_PROP'
    v.targets[0].id_type = 'OBJECT'
    v.targets[0].id = rig
    v.targets[0].data_path = 'constraints["%s"].eval_time' % L.DIAL_CLOSE
    for x, y in DRIVER_KEYS:
        k = fc.keyframe_points.insert(x, y)
        k.interpolation = 'BEZIER'
        k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
    fc.extrapolation = 'CONSTANT'
    fc.update()
    bpy.context.view_layer.update()
    print('shape key driver', fc.data_path, d.type, 'valid', d.is_valid, 'mapping', DRIVER_KEYS)


# ---------------------------------------------------------------- FG_GripConform: palm wrap + pad compression
GAP = 0.00012               # contact target (m)
CLASS = {'palm': dict(full=0.0030, max=0.0070, cap=0.0035), 'pad': dict(full=0.0010, max=0.0022, cap=0.0013)}
PALMISH = {'Hand.R', L.STUMP, 'Thumb_1_CMC.R'}
ELL_A, ELL_B = 0.01125, 0.0145
WRAP_Z = (-0.150, 0.0450)
_T = np.linspace(0, 2 * np.pi, 2880, endpoint=False)
_E = np.stack([ELL_A * np.cos(_T), ELL_B * np.sin(_T)], 1)


def _eval_co_nor():
    dg = L.depsgraph()
    mesh = bpy.data.objects[L.MESH]
    ev = mesh.evaluated_get(dg)
    me = ev.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get('co', co)
    no = np.empty(n * 3); me.vertex_normals.foreach_get('vector', no)
    ev.to_mesh_clear()
    return co.reshape(n, 3), no.reshape(n, 3)


def _handle_sd(cs, field):
    """signed distance + outward normal of katana-local points: analytic wrap ellipse inside the wrap span (the wrap
    mesh vertices lie on it), nearest katana face elsewhere."""
    sd = np.zeros(len(cs)); nor = np.zeros((len(cs), 3))
    for i, p in enumerate(cs):
        if WRAP_Z[0] < p[2] < WRAP_Z[1]:
            d2 = np.sum((_E - p[:2]) ** 2, 1)
            k = int(np.argmin(d2))
            q = _E[k]
            g = np.array([q[0] / ELL_A ** 2, q[1] / ELL_B ** 2, 0.0]); g /= np.linalg.norm(g)
            inside = (p[0] / ELL_A) ** 2 + (p[1] / ELL_B) ** 2 < 1
            sd[i] = -math.sqrt(d2[k]) if inside else math.sqrt(d2[k])
            nor[i] = g
        else:
            hit = field.bvh.find_nearest(Vector(p), 0.03)
            if hit[0] is None:
                sd[i] = 0.03; continue
            v = Vector(p) - hit[0]
            sd[i] = hit[3] if v.dot(hit[1]) >= 0 else -hit[3]
            nor[i] = np.array(hit[1])
    return sd, nor


def _smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _jacobian(mesh, basis, P0, h=1e-4):
    """d(evaluated vertex)/d(rest vertex) at the current dials, from three 0.1 mm test shape keys (rig space)."""
    J = np.zeros((len(basis), 3, 3))
    for ax in range(3):
        tk = mesh.shape_key_add(name='_fg_tmp', from_mix=False)
        off = basis.copy(); off[:, ax] += h
        tk.data.foreach_set('co', off.ravel())
        tk.value = 1.0
        P1, _ = _eval_co_nor()
        J[:, :, ax] = (P1 - P0) / h
        mesh.shape_key_remove(tk)
    return J


def _seat_bake():
    """The seated handle (SEAT) sits 1.2 mm into the flat v01 palm in EVERY dial state (the katana never leaves the
    palm, also with the hand open). That contact trough is therefore part of the base mesh, not of the GRIP CLOSE
    shape: palm vertices inside the wrap are moved out to GAP (with a short fall-off) at GRIP CLOSE 0."""
    rig = bpy.data.objects[L.RIG]
    mesh = bpy.data.objects[L.MESH]
    sword = bpy.data.objects[L.SWORD]
    me = mesh.data
    kb = me.shape_keys.key_blocks[SHAPE]
    basis_kb = me.shape_keys.key_blocks[0]
    groups = L.dominant_groups(mesh)
    palm = np.array([g in PALMISH for g in groups])
    kb.mute = True
    sco = np.array([v.co[:] for v in sword.data.vertices])
    sword.data.calc_loop_triangles()
    field = L.SignedField(sco, [tuple(t.vertices) for t in sword.data.loop_triangles])
    me.calc_loop_triangles()
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    nbr = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices
        if palm[a] and palm[b]:
            nbr[a].append(b); nbr[b].append(a)
    BARY = [(a / 6, b / 6, 1 - (a + b) / 6) for a in range(7) for b in range(7 - a)]
    for state in ((0.0, 0.0), (0.5, 0.0)):
        for it in range(8):
            L.set_dials(close=state[0], pose=state[1])
            basis = np.array([v.co[:] for v in basis_kb.data])
            P0, _ = _eval_co_nor()
            Msw = rig.matrix_world.inverted() @ sword.matrix_world
            A = np.array(Msw.inverted()); R = np.array(Msw.to_3x3())
            cs = P0 @ A[:3, :3].T + A[:3, 3]
            sd, hn = _handle_sd(cs, field)
            dlt = np.zeros_like(cs)
            hard = (sd < GAP) & palm
            dlt[hard] = (GAP - sd[hard])[:, None] * hn[hard]
            # faces of the palm still crossing the wrap between their corners
            hb = BVHTree.FromPolygons([Vector(c) for c in cs], tris, all_triangles=True)
            bad = {t for t, _ in hb.overlap(field.bvh)}
            for t in tris:
                pts = cs[list(t)]
                if min(sd[j] for j in t) < 0.003 and min(field.sd(pts[0] * w[0] + pts[1] * w[1] + pts[2] * w[2]) for w in BARY) < 0.00004:
                    bad.add(tris.index(t))
            for ti in bad:
                for j in tris[ti]:
                    if palm[j]:
                        dlt[j] += 0.00008 * hn[j]
                        hard[j] = True
            if not hard.any():
                print('seat bake at close %.1f: clean after %d passes' % (state[0], it))
                break
            for _ in range(2):                       # short fall-off ring (palm only)
                new = dlt.copy()
                for i in range(len(cs)):
                    if not hard[i] and palm[i] and nbr[i]:
                        new[i] = 0.5 * np.mean(dlt[nbr[i]], axis=0)
                dlt = new
            J = _jacobian(mesh, basis, P0)
            d_rig = dlt @ R.T
            rest = np.array([np.linalg.solve(J[i], d_rig[i]) if np.any(d_rig[i]) else np.zeros(3) for i in range(len(d_rig))])
            new_basis = basis + rest
            basis_kb.data.foreach_set('co', new_basis.ravel())
            me.vertices.foreach_set('co', new_basis.ravel())
            me.update()
            print('seat bake at close %.1f pass %d: pushed %d palm verts, max %.2f mm, wrap-crossing faces %d' % (
                state[0], it, int(hard.sum()), np.linalg.norm(rest, axis=1).max() * 1000, len(bad)))
    kb.mute = False


def conform():
    _seat_bake()
    rig = bpy.data.objects[L.RIG]
    mesh = bpy.data.objects[L.MESH]
    sword = bpy.data.objects[L.SWORD]
    me = mesh.data
    kb = me.shape_keys.key_blocks[SHAPE]
    basis = np.array([v.co[:] for v in me.shape_keys.key_blocks[0].data])
    for i, v in enumerate(kb.data):
        v.co = basis[i]
    groups = L.dominant_groups(mesh)
    cls = ['palm' if g in PALMISH else 'pad' for g in groups]
    L.set_dials(close=1.0, pose=0.0)
    kb.mute = True
    P0, N0 = _eval_co_nor()
    J = _jacobian(mesh, basis, P0)
    Msw = rig.matrix_world.inverted() @ sword.matrix_world
    A = np.array(Msw.inverted()); R = np.array(Msw.to_3x3())
    cs = P0 @ A[:3, :3].T + A[:3, 3]
    ns = N0 @ A[:3, :3].T
    sco = np.array([v.co[:] for v in sword.data.vertices])
    sword.data.calc_loop_triangles()
    field = L.SignedField(sco, [tuple(t.vertices) for t in sword.data.loop_triangles])
    sd, hn = _handle_sd(cs, field)
    dlt = np.zeros_like(cs)
    anchored = np.zeros(len(cs), bool)
    for i in range(len(cs)):
        c = CLASS[cls[i]]
        facing = float(np.dot(ns[i], -hn[i])) / (np.linalg.norm(ns[i]) + 1e-12)
        if sd[i] < GAP:
            dlt[i] = (GAP - sd[i]) * hn[i]; anchored[i] = True
        elif facing > 0.35 and sd[i] < c['max'] and WRAP_Z[0] < cs[i][2] < WRAP_Z[1]:
            w = 1.0 if sd[i] <= c['full'] else _smoothstep((c['max'] - sd[i]) / (c['max'] - c['full']))
            w *= _smoothstep((facing - 0.35) / 0.3)
            dlt[i] = -(sd[i] - GAP) * w * hn[i]
            anchored[i] = w > 0.999
    # thumb counter-pressure: thumb vertices vs the (rigid) finger surfaces, rig space
    fin = {b for f in ('Index', 'Middle', 'Ring', 'Pinky') for b in L.FINGERS[f]}
    me.calc_loop_triangles()
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    tg = [max(set(groups[i] for i in t), key=[groups[i] for i in t].count) for t in tris]
    fbvh = BVHTree.FromPolygons([Vector(c) for c in P0], [t for t, g in zip(tris, tg) if g in fin], all_triangles=True)
    Rinv = np.linalg.inv(R)
    nthumb = 0
    for b in L.FINGERS['Thumb']:
        for i in (j for j, g in enumerate(groups) if g == b):
            hit = fbvh.find_nearest(Vector(P0[i]), 0.01)
            if hit[0] is None:
                continue
            n = np.array(hit[1]); s = hit[3] if np.dot(P0[i] - np.array(hit[0]), n) >= 0 else -hit[3]
            facing = float(np.dot(N0[i], -n)) / (np.linalg.norm(N0[i]) + 1e-12)
            if s < GAP:
                dlt[i] += Rinv @ ((GAP - s) * n); anchored[i] = True; nthumb += 1
            elif b == L.FINGERS['Thumb'][2] and facing > 0.35 and s < 0.0018:
                w = 1.0 if s <= 0.0009 else _smoothstep((0.0018 - s) / 0.0009)
                dlt[i] += Rinv @ (-(s - GAP) * w * n); nthumb += 1
    # soft fall-off ring around the contact patches (same region class only, decaying diffusion)
    nbr = [[] for _ in range(len(cs))]
    for e in me.edges:
        a, b = e.vertices
        if cls[a] == cls[b] and F_region(groups[a]) == F_region(groups[b]):
            nbr[a].append(b); nbr[b].append(a)
    moving = np.linalg.norm(dlt, axis=1) > 1e-7
    for _ in range(3):
        new = dlt.copy()
        for i in range(len(cs)):
            if anchored[i] or not nbr[i]:
                continue
            m = np.mean(dlt[nbr[i]], axis=0)
            new[i] = 0.5 * dlt[i] + 0.5 * m if moving[i] else 0.55 * m
        dlt = new
    for i in range(len(cs)):
        cap = CLASS[cls[i]]['cap']
        L_ = np.linalg.norm(dlt[i])
        if L_ > cap:
            dlt[i] *= cap / L_

    def write(d_sw):
        d_rig = d_sw @ R.T
        rest = np.array([np.linalg.solve(J[i], d_rig[i]) for i in range(len(d_rig))])
        kb.data.foreach_set('co', (basis + rest).ravel())
        me.update()
        return rest

    rigid_self = set(L.self_overlaps(P0, tris))
    print('rigid pose (conform muted): self intersecting triangle pairs %d' % len(rigid_self))
    kb.mute = False
    kb_val = kb.value
    BARY = [(a / 6, b / 6, 1 - (a + b) / 6) for a in range(7) for b in range(7 - a)]
    for it in range(12):
        rest = write(dlt)
        bpy.context.view_layer.update()
        P, _ = _eval_co_nor()
        c2 = P @ A[:3, :3].T + A[:3, 3]
        worst, fixes = 1.0, 0
        bump = np.zeros(len(cs))
        for t in tris:
            pts = c2[list(t)]
            if min(field.sd(p) for p in pts) > 0.003:
                continue
            m = min(field.sd(pts[0] * w[0] + pts[1] * w[1] + pts[2] * w[2]) for w in BARY)
            worst = min(worst, m)
            if m < 0.00004:
                for j in t:
                    bump[j] = max(bump[j], 0.00009 - m)
                fixes += 1
        hb = BVHTree.FromPolygons([Vector(c) for c in c2], tris, all_triangles=True)
        hs = hb.overlap(field.bvh)
        for ti, _ in hs:
            for j in tris[ti]:
                bump[j] = max(bump[j], 0.00012)
        selfx = [p for p in L.self_overlaps(P, tris) if p not in rigid_self]
        print('conform iter %d: faces too close %d (worst sampled sd %.3f mm), hand/katana tri pairs %d, new self intersections %d, '
              'max rest offset %.2f mm' % (it, fixes, worst * 1000, len(hs), len(selfx), np.linalg.norm(rest, axis=1).max() * 1000))
        if not fixes and not selfx and not hs:
            break
        for i in np.nonzero(bump)[0]:
            dlt[i] += bump[i] * hn[i]
        for a_, b_ in selfx:                 # back off the conform on triangles it made touch
            for j in set(tris[a_]) | set(tris[b_]):
                dlt[j] *= 0.7
    mags = np.linalg.norm(dlt, axis=1)
    print('FG_GripConform: moved verts %d (palm %d, fingers/thumb %d), max %.2f mm (palm %.2f, pads %.2f), thumb-vs-finger verts %d' % (
        int((mags > 1e-5).sum()), int(sum(1 for i in range(len(cs)) if mags[i] > 1e-5 and cls[i] == 'palm')),
        int(sum(1 for i in range(len(cs)) if mags[i] > 1e-5 and cls[i] == 'pad')), mags.max() * 1000,
        max((mags[i] for i in range(len(cs)) if cls[i] == 'palm'), default=0) * 1000,
        max((mags[i] for i in range(len(cs)) if cls[i] == 'pad'), default=0) * 1000, nthumb))
    kb.value = kb_val


def F_region(g):
    if g is None or g in PALMISH:
        return 'palm'
    return g.split('_')[0]


README = """RHand_SwordGrips_v02 - FIRM grip version of the approved v01 (right hand + Katana_Cyber_v01 slim GLB)

HOW TO USE (same two dials as v01)
1. Click RHand_Rig (Outliner > RHand_Collection > RHand_Rig). Stay in Object Mode.
2. Properties editor > Object Constraint Properties tab.
3. Two panels on RHand_Rig itself, drag  Evaluation Time  0..1:
   'GRIP CLOSE  0=open  1=sword grasp'  -> 0 open hand, 1 = FIRM grasp (v02). Fingers close 0..0.70,
                                          the thumb wraps 0.70..1. Continuous in between.
   'SWORD POSE  0=normal  1=forward'    -> unchanged approved normal / forward poses.
4. Look through CAM_FP_Fixed_VFOV60 (Numpad 0).

What v02 changes (v01 file is untouched and stays the light-grip reference):
 - palm: 4 extra edge loops across the handle band (682 -> 786 verts, all quads), handle seated 1.5 mm into the
   palm (Katana_Socket.R); the katana's world placement in both poses equals v01 (rig object + forearm key moved).
 - finger MCPs use ZYX euler (ab/adduction before flexion): fingers close together; little/ring press most.
 - thumb IP flexed ~40 deg: the thumb pad presses down on the index/middle middle phalanges.
 - shape key FG_GripConform on RHand_Mesh (palm wraps the handle, finger/thumb pads flatten on contact).
   Its value is driven by GRIP CLOSE (AVERAGE driver + F-curve: 0 at 0.45, 1 at 0.70). Do not edit it by hand.
All drivers are AVERAGE (no Python expression): works with Python auto-run disabled.
Do not rename the two dial constraints (drivers point at their names).
"""


def scene():
    txt = bpy.data.texts.get('README_SwordGrips') or bpy.data.texts.new('README_SwordGrips')
    txt.clear()
    txt.write(README)
    txt.use_fake_user = True
    rig = bpy.data.objects[L.RIG]
    L.set_dials(close=1.0, pose=0.0)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == 'PROPERTIES':
                area.spaces.active.context = 'CONSTRAINT'
    print('UI: active', bpy.context.view_layer.objects.active.name, 'selected', [o.name for o in bpy.context.selected_objects],
          'properties contexts', sorted({a.spaces.active.context for s in bpy.data.screens for a in s.areas if a.type == 'PROPERTIES'}))


STEPS = {'refine': refine, 'socket': socket, 'controls': controls, 'conform': conform, 'scene': scene}

if __name__ == '__main__':
    for step in sys.argv[sys.argv.index('--') + 1:]:
        name, _, arg = step.partition(':')
        print('=' * 20, step)
        if name == 'save':
            path = arg or V02
            if os.path.abspath(path) == os.path.abspath(V01):
                raise SystemExit('refusing to overwrite the approved v01 file')
            bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
            print('saved', path)
        elif name == 'load':
            bpy.ops.wm.open_mainfile(filepath=arg or V01, load_ui=True)
        else:
            STEPS[name]()
