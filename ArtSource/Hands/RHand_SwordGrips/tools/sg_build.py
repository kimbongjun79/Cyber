"""Build RHand_SwordGrips_v01.blend from the untouched sources (background Blender, factory startup).

  blender -b --factory-startup --python tools/sg_build.py -- STEP ...

STEP  assemble        new scene, append RHand_Rig/RHand_Mesh copy (Fist constraints removed), import final katana GLB
      measure         print handle/hand measurements (read only)
      save:<path>     save (compressed) to <path>; default RHand_SwordGrips_v01.blend
Sources are only read: RHand_FistRig_v01.blend (append) and Katana_Cyber_v01_post_4K.glb (import).
"""
import bpy, os, sys, hashlib, math
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sg_lib as L


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def assemble():
    # empty factory scene -> named review scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    scn = bpy.context.scene
    scn.name = L.SCENE
    scn.unit_settings.length_unit = 'MILLIMETERS'
    col_hand = bpy.data.collections.new('RHand_Collection')
    col_sword = bpy.data.collections.new('Katana_Collection')
    scn.collection.children.link(col_hand)
    scn.collection.children.link(col_sword)

    # --- hand copy (append; the source file is only read) ---
    with bpy.data.libraries.load(L.HAND_SRC, link=False) as (src, dst):
        dst.objects = [L.RIG, L.MESH]
    rig = bpy.data.objects[L.RIG]
    mesh = bpy.data.objects[L.MESH]
    for o in (rig, mesh):
        col_hand.objects.link(o)
    # the original fist chain is not carried over (no double additive curl in this scene)
    for pb in rig.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
    for name in ('RHand_FistSlider',):
        o = bpy.data.objects.get(name)
        if o:
            bpy.data.objects.remove(o)
    for a in list(bpy.data.actions):
        if a.users == 0 or a.name.startswith('RHand_FistSlider'):
            bpy.data.actions.remove(a)
    rig['sg_source'] = 'appended copy of RHand_FistRig_v01.blend RHand_Rig (sha256 %s)' % sha256(L.HAND_SRC)[:16]

    # --- final slim katana (GLB import; geometry, UV, textures as exported) ---
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=L.KATANA_GLB)
    new = [o for o in bpy.data.objects if o not in before]
    sword = [o for o in new if o.type == 'MESH'][0]
    for o in new:
        for c in o.users_collection:
            c.objects.unlink(o)
        if o is not sword:
            bpy.data.objects.remove(o)
    col_sword.objects.link(sword)
    sword.name = L.SWORD
    sword.parent = None
    sword.matrix_world = Matrix.Identity(4)
    sword['sg_source'] = 'Katana_Cyber_v01_post_4K.glb sha256 %s' % sha256(L.KATANA_GLB)[:16]
    for im in bpy.data.images:
        if not im.packed_file and im.source == 'FILE':
            im.pack()
    print('assembled: rig bones', len(rig.data.bones), 'hand verts', len(mesh.data.vertices),
          'sword verts/tris', len(sword.data.vertices), sum(len(p.vertices) - 2 for p in sword.data.polygons))


def measure():
    sword = bpy.data.objects[L.SWORD]
    co = np.array([v.co[:] for v in sword.data.vertices])
    print('sword local bbox', co.min(0).round(5), co.max(0).round(5))
    tip = co[np.argmax(co[:, 2])]
    butt = co[np.argmin(co[:, 2])]
    print('tip', tip.round(5), 'butt', butt.round(5), 'length', round(float(np.linalg.norm(tip - butt)) * 1000, 2), 'mm')
    for z in (-0.15, -0.1, -0.05, 0.0, 0.03, 0.045, 0.05, 0.056, 0.06):
        sl = co[np.abs(co[:, 2] - z) < 0.0008]
        if len(sl):
            print('slice z=%5.1f mm  x %.2f..%.2f  y %.2f..%.2f mm' % (z * 1000, sl[:, 0].min() * 1000, sl[:, 0].max() * 1000,
                                                                     sl[:, 1].min() * 1000, sl[:, 1].max() * 1000))
    print('materials', [m.name for m in sword.data.materials], 'uv', [u.name for u in sword.data.uv_layers])
    print('images', [(i.name, i.size[:], bool(i.packed_file)) for i in bpy.data.images])


# ---------------------------------------------------------------- rig additions on the copy
STUMP_BLEND = (-0.016, 0.002)   # wrist blend zone (rest y, m): proximal of it follows the forearm stump bone


def rig():
    """Copy-only rig changes: forearm stump bone (wrist pivot), katana socket bone, sword parented to the socket."""
    import json
    sol = json.load(open(L.SOLUTION))
    rig = bpy.data.objects[L.RIG]
    mesh = bpy.data.objects[L.MESH]
    sword = bpy.data.objects[L.SWORD]
    M_sw = Matrix(sol['sword_matrix_rig'])
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects:
        o.select_set(o is rig)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    hand = eb['Hand.R']
    st = eb.new(L.STUMP)
    st.head = hand.head + Vector((0, -0.035, 0))
    st.tail = hand.head.copy()
    st.align_roll(hand.z_axis)
    st.use_deform = True
    hand.parent = st
    hand.use_connect = False
    so = eb.new(L.SOCKET)
    so.head = M_sw.translation
    so.tail = M_sw.translation + M_sw.col[2].xyz * 0.06          # along the blade axis
    so.align_roll(M_sw.col[1].xyz)                                # bone Z = sword spine (+Y_s)
    so.parent = hand
    so.use_deform = False
    bpy.ops.object.mode_set(mode='OBJECT')
    for name in (L.STUMP, 'Hand.R'):
        rig.pose.bones[name].rotation_mode = 'QUATERNION'
    rig.data.bones[L.SOCKET].hide = False

    # wrist weights: Hand.R weight of the stump part is handed over to the stump bone (smoothstep in rest y)
    vg_h = mesh.vertex_groups['Hand.R']
    vg_s = mesh.vertex_groups.new(name=L.STUMP)
    a, b = STUMP_BLEND
    moved = 0
    for v in mesh.data.vertices:
        w = next((g.weight for g in v.groups if g.group == vg_h.index), 0.0)
        if w <= 0:
            continue
        t = min(1.0, max(0.0, (b - v.co.y) / (b - a)))
        s = t * t * (3 - 2 * t)
        if s > 0:
            vg_s.add([v.index], w * s, 'REPLACE')
            if w * (1 - s) > 1e-6:
                vg_h.add([v.index], w * (1 - s), 'REPLACE')
            else:
                vg_h.remove([v.index])
            moved += 1
    print('stump weights on', moved, 'vertices')

    # katana rides on the socket bone (bone parent, keeps the solved grip placement)
    bpy.context.view_layer.update()
    pb = rig.pose.bones[L.SOCKET]
    sword.parent = rig
    sword.parent_type = 'BONE'
    sword.parent_bone = L.SOCKET
    sword.matrix_parent_inverse = Matrix.Identity(4)
    bone_tail = rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))
    sword.matrix_basis = bone_tail.inverted() @ (rig.matrix_world @ M_sw)
    bpy.context.view_layer.update()
    err = (Matrix(sword.matrix_world) - rig.matrix_world @ M_sw)
    print('sword placement error', max(abs(x) for r in err for x in r))
    sword.lock_location = (True, True, True)
    sword.lock_rotation = (True, True, True)
    sword.lock_scale = (True, True, True)


# ---------------------------------------------------------------- the two poses (camera space targets)
EYE = Vector((0.0, 0.0, 1.6))
SHOULDER = Vector((0.19, -0.06, -0.20))   # assumed right shoulder (camera space) - only used to score the forearm
UPPER_ARM, FOREARM = 0.30, 0.26
POSES = {
    # W: wrist pivot (camera space, m); t: blade target (grip -> tip); dev: wrist ulnar deviation (deg, Hand.R local Z)
    # normal: wrist near neutral, blade raised obliquely and leaning in; forward: tip along the camera forward
    'normal': dict(W=Vector((0.16, 0.42, -0.165)), elev=52.0, yaw=-35.0, dev=10.0, elbow=Vector((0.33, 0.22, -0.18))),
    'forward': dict(W=Vector((0.15, 0.45, -0.13)), t=Vector((0, 1, 0)), dev=35.0, elbow=Vector((0.28, 0.28, 0.015))),
}


def blade_local():
    co = np.array([v.co[:] for v in bpy.data.objects[L.SWORD].data.vertices])
    tip = Vector(co[np.argmax(co[:, 2])])
    return tip, tip.normalized()


def pose_target(p):
    if 't' in p:
        return p['t'].normalized()
    e, y = math.radians(p['elev']), math.radians(p['yaw'])
    return Vector((math.cos(e) * math.sin(y), math.cos(e) * math.cos(y), math.sin(e)))


def frame(a, b):
    """orthonormal frame (columns) from a primary and a secondary direction."""
    e1 = a.normalized()
    e2 = (b - e1 * b.dot(e1)).normalized()
    return Matrix((e1, e2, e1.cross(e2))).transposed()


def solve_pose(name, p, b_hb, e_hb):
    """Forearm (stump bone) orientation for a given wrist deviation that puts the blade exactly on the target.
    The forearm direction F lies on the cone around t whose half-angle is the blade/forearm angle after the
    deviation; the position on the cone (where the elbow ends up) is chosen by score: distance to a wanted elbow
    position (or upper-arm length to the assumed shoulder), with the cutting edge facing down (edge z < -0.3)."""
    t = pose_target(p)
    W = EYE + p['W']
    dev = math.radians(p['dev'])
    Rd = Matrix.Rotation(dev, 3, 'Z')
    b_f = Rd @ b_hb                                       # blade in stump-bone axes after the deviation
    Yb = Vector((0, 1, 0))
    alpha = b_f.angle(Yb)
    u1 = t.orthogonal().normalized()
    u2 = t.cross(u1)
    local = frame(Yb, b_f)
    best = None
    for k in range(720):
        phi = math.radians(k * 0.5)
        F = t * math.cos(alpha) + (u1 * math.cos(phi) + u2 * math.sin(phi)) * math.sin(alpha)
        R = frame(F, t) @ local.transposed()               # R @ Y = F, R @ b_f = t
        edge = R @ Rd @ e_hb
        if edge.z > -0.3:
            continue
        E = W - F * FOREARM
        stump_cam = math.degrees((-F).angle((EYE - W).normalized()))
        if p['elbow'] is not None:
            score = (E - (EYE + p['elbow'])).length
        else:
            score = abs((E - (EYE + SHOULDER)).length - UPPER_ARM) + max(0.0, (W.x - E.x) - 0.03) + max(0.0, 55 - stump_cam) * 0.002
        if best is None or score < best[0]:
            best = (score, R, F, E, edge, stump_cam)
    score, R, F, E, edge, stump_cam = best
    Sw = R.to_4x4()
    Sw.translation = W - F * 0.035                        # stump bone head; its tail is the wrist pivot W
    dorsal = R @ Rd @ Vector((0, 0, -1))                  # Hand.R bone -Z = back of the hand
    print('pose %-8s dev %5.1f  forearm F %s  elbow (cam space) %s  upper arm %.3f m  stump-to-camera %.0f deg  edge dir %s  back of hand %s' % (
        name, p['dev'], tuple(round(x, 3) for x in F), tuple(round(x, 3) for x in (E - EYE)),
        (E - EYE - SHOULDER).length, stump_cam, tuple(round(x, 2) for x in edge), tuple(round(x, 2) for x in dorsal)))
    return Sw, dev


def poses():
    import json
    sol = json.load(open(L.SOLUTION))
    rig = bpy.data.objects[L.RIG]
    M_sw = Matrix(sol['sword_matrix_rig'])
    B_s = rig.data.bones[L.STUMP].matrix_local.copy()
    B_h = rig.data.bones['Hand.R'].matrix_local.copy()
    tip, b_s = blade_local()
    b_hb = (B_h.inverted().to_3x3() @ M_sw.to_3x3() @ b_s).normalized()   # blade in Hand.R bone axes (rest)
    e_hb = (B_h.inverted().to_3x3() @ M_sw.to_3x3() @ Vector((0, -1, 0))).normalized()   # cutting edge
    res = {name: solve_pose(name, p, b_hb, e_hb) for name, p in POSES.items()}
    Sw_n, dev_n = res['normal']
    Sw_f, dev_f = res['forward']
    rig.matrix_world = Sw_n @ B_s.inverted()            # rest of the stump bone == normal pose forearm
    P_s = Sw_n.inverted() @ Sw_f
    q_n = Matrix.Rotation(dev_n, 4, 'Z').to_quaternion()
    q_f = Matrix.Rotation(dev_f, 4, 'Z').to_quaternion()
    rig['sg_pose_values'] = json.dumps({
        'stump_forward_loc': list(P_s.translation), 'stump_forward_quat': list(P_s.to_quaternion()),
        'hand_normal_quat': list(q_n), 'hand_forward_quat': list(q_f),
        'wrist_dev_deg': [math.degrees(dev_n), math.degrees(dev_f)]})
    print('stump forward delta loc (bone local, mm)', [round(x * 1000, 1) for x in P_s.translation],
          'rot deg', round(math.degrees(P_s.to_quaternion().angle), 2))


# ---------------------------------------------------------------- controls: actions, constraints, drivers

def _key_action(rig, name, keys_fn):
    """Key pose bones on the rig, then take the action off the rig (it is only used by Action constraints)."""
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


def _fcurves(act):
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


def controls():
    import json
    sol = json.load(open(L.SOLUTION))
    rig = bpy.data.objects[L.RIG]
    pv = json.loads(rig['sg_pose_values'])

    def rot(vals):
        return [math.radians(a) for a in vals]

    # --- SG_GripClose: frame 0 = open hand, 100 = sword grasp; keys from sg_solve.py (collision-checked paths:
    #     fingers close over 0..70, the opened thumb waits and then wraps over 70..100) ---
    def keys_close():
        for b, keys in sol['close_keys'].items():
            pb = rig.pose.bones[b]
            for fr, val in keys:
                pb.rotation_euler = rot(val)
                pb.keyframe_insert('rotation_euler', frame=fr, group=b)
    act_close, slot_close = _key_action(rig, L.ACT_CLOSE, keys_close)

    # --- SG_PoseForward: frame 0 = normal ready, 100 = forward point (forearm stump + wrist deviation) ---
    def keys_pose():
        st, hd = rig.pose.bones[L.STUMP], rig.pose.bones['Hand.R']
        st.location = (0, 0, 0); st.rotation_quaternion = (1, 0, 0, 0)
        hd.rotation_quaternion = pv['hand_normal_quat']
        for pb in (st, hd):
            pb.keyframe_insert('location', frame=0, group=pb.name)
            pb.keyframe_insert('rotation_quaternion', frame=0, group=pb.name)
        st.location = pv['stump_forward_loc']; st.rotation_quaternion = pv['stump_forward_quat']
        hd.rotation_quaternion = pv['hand_forward_quat']
        for pb in (st, hd):
            pb.keyframe_insert('location', frame=100, group=pb.name)
            pb.keyframe_insert('rotation_quaternion', frame=100, group=pb.name)
    act_pose, slot_pose = _key_action(rig, L.ACT_POSE, keys_pose)
    for pb in rig.pose.bones:   # the actions carry the values; the editable pose stays at rest (user offsets add on top)
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0)

    # --- the dial action: one constant object key, i.e. the dial constraints never move the object ---
    tmp = bpy.data.objects.new('SG_tmp_dial', None)
    bpy.context.scene.collection.objects.link(tmp)
    act_dial, slot_dial = _key_action(tmp, L.ACT_DIAL, lambda: (tmp.keyframe_insert('location', frame=0),
                                                                tmp.keyframe_insert('location', frame=100)))
    bpy.data.objects.remove(tmp)

    # --- the two dials on RHand_Rig (Object Constraint Properties tab) ---
    for name, default in ((L.DIAL_CLOSE, 1.0), (L.DIAL_POSE, 0.0)):
        c = rig.constraints.new('ACTION')
        c.name = name
        c.action = act_dial
        c.action_slot = slot_dial
        c.use_eval_time = True
        c.frame_start, c.frame_end = 0, 100
        c.mix_mode = 'BEFORE_FULL'
        c.eval_time = default
        c.show_expanded = True

    # --- per-bone Action constraints, eval_time driven by the dials (AVERAGE driver: no Python needed) ---
    def add(bone, con_name, act, slot, dial):
        c = rig.pose.bones[bone].constraints.new('ACTION')
        c.name = con_name
        c.action = act
        c.action_slot = slot
        c.use_eval_time = True
        c.frame_start, c.frame_end = 0, 100
        c.mix_mode = 'BEFORE_SPLIT'
        c.owner_space = 'LOCAL'
        c.show_expanded = False
        fc = c.driver_add('eval_time')
        for m in list(fc.modifiers):
            fc.modifiers.remove(m)
        d = fc.driver
        d.type = 'AVERAGE'
        v = d.variables.new()
        v.name = 'dial'
        v.type = 'SINGLE_PROP'
        v.targets[0].id_type = 'OBJECT'
        v.targets[0].id = rig
        v.targets[0].data_path = 'constraints["%s"].eval_time' % dial
    for b in L.FINGER_BONES:
        add(b, L.BONE_CON_CLOSE, act_close, slot_close, L.DIAL_CLOSE)
    for b in (L.STUMP, 'Hand.R'):
        add(b, L.BONE_CON_POSE, act_pose, slot_pose, L.DIAL_POSE)
    bpy.context.view_layer.update()
    print('drivers', len(rig.animation_data.drivers), 'valid', all(fc.driver.is_valid for fc in rig.animation_data.drivers),
          'simple/non-python', all(fc.driver.type == 'AVERAGE' for fc in rig.animation_data.drivers))


# ---------------------------------------------------------------- cameras, light, UI state
README = """RHand_SwordGrips_v01 - right hand + Katana_Cyber_v01 (final slim, post_4K GLB) sword grips

HOW TO USE
1. Click RHand_Rig (the armature; Outliner > RHand_Collection > RHand_Rig). Stay in Object Mode.
2. Properties editor > Object Constraint Properties tab (the tab with the two-link icon).
3. Two panels on RHand_Rig itself:
   'GRIP CLOSE  0=open  1=sword grasp'  -> drag  Evaluation Time  0..1
   'SWORD POSE  0=normal  1=forward'    -> drag  Evaluation Time  0..1
   GRIP CLOSE: 0 = open hand (thumb opened off the handle), 1 = sword grasp (all phalanges on the wrap).
   SWORD POSE: 0 = normal ready (blade raised obliquely), 1 = forward point (tip along the camera forward).
   Both dials combine freely (pose moves forearm stump + wrist, close moves fingers + thumb).
4. Look through CAM_FP_Fixed_VFOV60 (Numpad 0) for the first-person view.
Script / RNA paths:
   bpy.data.objects["RHand_Rig"].constraints["GRIP CLOSE  0=open  1=sword grasp"].eval_time
   bpy.data.objects["RHand_Rig"].constraints["SWORD POSE  0=normal  1=forward"].eval_time
The dial constraints do not move the object (their action has one constant key). Every hand bone has an
Action constraint whose eval_time is driven by an AVERAGE driver (no Python expression), so the dials
work with Python auto-run disabled. Do not rename the two dial constraints (the drivers point at the names).
The sword is bone-parented to Katana_Socket.R and locked; it keeps its grip position when the hand opens.
"""


def scene_setup():
    scn = bpy.context.scene
    rig = bpy.data.objects[L.RIG]
    col = bpy.data.collections.new('SG_Cameras_Lights')
    scn.collection.children.link(col)
    cam = bpy.data.objects.new(L.CAM_FP, bpy.data.cameras.new(L.CAM_FP))
    col.objects.link(cam)
    cam.location = EYE
    cam.rotation_euler = (math.radians(90), 0, 0)      # looks along world +Y, up +Z
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.sensor_height = 24.0
    cam.data.lens = 12.0 / math.tan(math.radians(30))   # vertical FOV 60 deg
    cam.data.clip_start = 0.01
    cam.lock_location = (True, True, True)
    cam.lock_rotation = (True, True, True)
    scn.camera = cam
    scn.render.resolution_x, scn.render.resolution_y = 1920, 1080
    scn.render.engine = 'BLENDER_EEVEE'
    scn.view_settings.view_transform = 'AgX'
    world = bpy.data.worlds.new('SG_World')
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (0.085, 0.09, 0.10, 1)
    bg.inputs[1].default_value = 1.0
    scn.world = world
    for name, typ, energy, loc, size in (('SG_Key', 'AREA', 60, (0.6, 0.3, 0.9), 0.6), ('SG_Fill', 'AREA', 18, (-0.7, 0.1, 0.2), 0.8),
                                         ('SG_Rim', 'AREA', 45, (0.3, 1.2, 0.6), 0.5)):
        ld = bpy.data.lights.new(name, typ)
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        col.objects.link(lo)
        lo.location = EYE + Vector(loc)
        d = (EYE + Vector((0.15, 0.45, -0.1))) - lo.location
        lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

    # spatial reference: checker floor 1.6 m below the eye (its perspective lines meet at the camera's forward point)
    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0, 20.0, 0))
    floor = bpy.context.active_object
    floor.name = 'SG_Floor_Reference'
    for c in floor.users_collection:
        c.objects.unlink(floor)
    col.objects.link(floor)
    fm = bpy.data.materials.new('SG_Floor_Checker')
    fm.use_nodes = True
    nt = fm.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    chk = nt.nodes.new('ShaderNodeTexChecker')
    chk.inputs['Scale'].default_value = 40.0              # 1 m checks on the 40 m plane (generated coordinates)
    chk.inputs['Color1'].default_value = (0.20, 0.20, 0.21, 1)
    chk.inputs['Color2'].default_value = (0.11, 0.11, 0.12, 1)
    nt.links.new(chk.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.9
    floor.data.materials.append(fm)

    # camera forward guide (render-hidden; the side/top QA renders switch it on): rod from the eye along +Y
    gcol = bpy.data.collections.new('SG_Guides')
    scn.collection.children.link(gcol)
    gcol.hide_render = True
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.002, depth=1.4, location=EYE + Vector((0, 0.7, 0)),
                                        rotation=(math.radians(90), 0, 0))
    rod = bpy.context.active_object
    rod.name = 'SG_Guide_CameraForward'
    for c in rod.users_collection:
        c.objects.unlink(rod)
    gcol.objects.link(rod)
    gm = bpy.data.materials.new('SG_Guide_Yellow')
    gm.use_nodes = True
    gb = next(n for n in gm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    gb.inputs['Base Color'].default_value = (1.0, 0.75, 0.05, 1)
    gb.inputs['Emission Color'].default_value = (1.0, 0.75, 0.05, 1)
    gb.inputs['Emission Strength'].default_value = 2.0
    rod.data.materials.append(gm)
    for name, rot, loc, scale in (('QA_World_SideRight', (math.radians(90), 0, math.radians(90)), (1.6, 0.55, -0.15), 1.5),
                                  ('QA_World_Top', (0, 0, 0), (0.0, 0.55, 1.0), 1.5)):
        c = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        col.objects.link(c)
        c.data.type = 'ORTHO'
        c.data.ortho_scale = scale
        c.location = EYE + Vector(loc)
        c.rotation_euler = rot
    # close-up cameras ride on the socket bone (they frame the grip in every pose)
    bpy.context.view_layer.update()
    sock = rig.matrix_world @ rig.pose.bones[L.SOCKET].matrix
    R = sock.to_3x3()
    Zs, Ys = R.col[1], R.col[2]          # bone Y = blade axis, bone Z = spine
    Xs = Ys.cross(Zs)
    o = sock.translation
    cams = {'QA_Grip_PalmSide': (Xs, Zs, 0.30, 0.0), 'QA_Grip_Dorsal': (-Xs, Zs, 0.30, 0.0),
            'QA_Grip_ThumbContact': ((Xs + Ys * 0.8).normalized(), Zs, 0.20, 0.025),
            'QA_Grip_EdgeSide': (-Ys, Zs, 0.30, 0.0), 'QA_Grip_ButtAxial': (-Zs, Ys, 0.32, 0.0),
            'QA_Grip_GuardIndex': ((Xs - Ys * 0.6 + Zs * 0.9).normalized(), Zs, 0.20, 0.035)}
    qcol = bpy.data.collections.new('SG_QA_Cameras')
    scn.collection.children.link(qcol)
    for name, (d, up, dist, shift) in cams.items():
        c = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        qcol.objects.link(c)
        c.data.lens = 50
        c.data.clip_start = 0.01
        aim = o + Zs * shift
        pos = aim + d * dist
        fwd = (aim - pos).normalized()
        upv = (up - fwd * up.dot(fwd)).normalized()
        right = fwd.cross(upv)
        M = Matrix((right, upv, -fwd)).transposed().to_4x4()
        M.translation = pos
        c.parent = rig
        c.parent_type = 'BONE'
        c.parent_bone = L.SOCKET
        bpy.context.view_layer.update()
        c.matrix_world = M

    txt = bpy.data.texts.new('README_SwordGrips')
    txt.write(README)
    txt.use_fake_user = True

    # saved UI state: RHand_Rig active+selected, Properties on the Object Constraint tab, viewport through the FP camera
    for o_ in bpy.context.view_layer.objects:
        o_.select_set(False)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    rig.data.display_type = 'WIRE'          # thin bones: the selected rig stays visible without hiding the fingers
    # camera/light helpers stay renderable but are not drawn over the hand in the viewport
    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name in ('SG_QA_Cameras', 'SG_Cameras_Lights', 'SG_Guides'):
            lc.hide_viewport = True
    for scr in bpy.data.screens:
        for area in scr.areas:
            sp = area.spaces.active
            if area.type == 'PROPERTIES':
                try:
                    sp.context = 'CONSTRAINT'
                except TypeError as e:
                    print('properties context', e)
            elif area.type == 'VIEW_3D':
                sp.region_3d.view_perspective = 'CAMERA'
                sp.region_3d.view_camera_zoom = 18.0
                sp.region_3d.view_camera_offset = (0.08, -0.12)
                sp.shading.type = 'MATERIAL'
                sp.overlay.show_relationship_lines = False
    print('UI: active', bpy.context.view_layer.objects.active.name,
          'properties contexts', sorted({a.spaces.active.context for s in bpy.data.screens for a in s.areas if a.type == 'PROPERTIES'}))


STEPS = {'assemble': assemble, 'measure': measure, 'rig': rig, 'poses': poses, 'controls': controls, 'scene': scene_setup}

if __name__ == '__main__':
    for step in sys.argv[sys.argv.index('--') + 1:]:
        name, _, arg = step.partition(':')
        print('=' * 20, step)
        if name == 'save':
            path = arg or L.OUT_BLEND
            bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
            print('saved', path)
        elif name == 'load':
            bpy.ops.wm.open_mainfile(filepath=arg)
        else:
            STEPS[name]()
