# SecurityRobot_v01 build steps. Isolated background Blender only (never the user's live session):
#   blender -b --factory-startup --disable-autoexec [SecurityRobot_v01.blend] --python tools/robot_build.py -- STEP [STEP ...]
# Steps run in order; each step that changes data ends with save. Coordinates: Blender Z up, character faces -Y,
# character right = -X.  Unity (x, y, z) = (-bx, bz, -by).
import bpy, bmesh, sys, os, json, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion

T = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(T)
RAW_GLB = os.path.join(ROOT, 'VARCO_raw', 'Robot_VARCO_raw_A_b912ec38.glb')
RIG_FBX = os.path.join(ROOT, 'VARCO_raw', 'Robot_VARCO_rig_6cd04cdc.fbx')
BLEND = os.path.join(ROOT, 'SecurityRobot_v01.blend')
JOINTS = os.path.join(ROOT, 'work', 'joints.json')
TARGET_H = 1.88

def u2b(u):
    return Vector((-u[0], -u[2], u[1]))

def b2u(b):
    return (-b[0], b[2], -b[1])

def save():
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print('saved', BLEND)

# ---------------------------------------------------------------- prep
def step_prep():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = 'SecurityRobot'
    sc.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=RAW_GLB)
    body = [o for o in sc.objects if o.type == 'MESH'][0]
    body.name = body.data.name = 'SR_Body'
    before = set(sc.objects)
    bpy.ops.import_scene.fbx(filepath=RIG_FBX)
    new = [o for o in sc.objects if o not in before]
    arm = [o for o in new if o.type == 'ARMATURE'][0]
    fmesh = [o for o in new if o.type == 'MESH'][0]
    # align the VARCO rig (grounded) to the raw GLB (centred) by bounding boxes
    def bb(o):
        ws = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices])
        return ws.min(0), ws.max(0)
    gmn, gmx = bb(body); fmn, fmx = bb(fmesh)
    print('glb bbox', gmn, gmx, 'fbx bbox', fmn, fmx)
    off = Vector(((gmn + gmx) / 2 - (fmn + fmx) / 2).tolist())
    for o in new:
        if o.parent is None:
            o.location += off
    bpy.context.view_layer.update()
    # joints (raw glb space) before scaling
    joints = {b.name: [list(arm.matrix_world @ b.head_local), list(arm.matrix_world @ b.tail_local)] for b in arm.data.bones}
    # weight transfer: nearest vertex, by group name
    for g in fmesh.vertex_groups:
        body.vertex_groups.new(name=g.name)
    mod = body.modifiers.new('wt', 'DATA_TRANSFER')
    mod.object = fmesh
    mod.use_vert_data = True
    mod.data_types_verts = {'VGROUP_WEIGHTS'}
    mod.vert_mapping = 'NEAREST'
    mod.layers_vgroup_select_src = 'ALL'
    mod.layers_vgroup_select_dst = 'NAME'
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    # scale to TARGET_H, feet on z=0, centred on x / pelvis y
    mn, mx = bb(body)
    s = TARGET_H / (mx[2] - mn[2])
    hips = Vector(joints['Hips'][0])
    shift = Vector((-(mn[0] + mx[0]) / 2, -hips.y, -mn[2]))
    M = Matrix.Scale(s, 4) @ Matrix.Translation(shift)
    body.data.transform(M)
    body.matrix_world = Matrix.Identity(4)
    J = {k: [list(M @ Vector(h)), list(M @ Vector(t))] for k, (h, t) in joints.items()}
    json.dump({'scale': s, 'shift': list(shift), 'joints': J}, open(JOINTS, 'w'), indent=1)
    print('scale', s, 'shift', tuple(shift))
    for k, (h, t) in J.items():
        print('J', k, tuple(round(v, 4) for v in h), 'U', tuple(round(v, 4) for v in b2u(h)))
    mn, mx = bb(body)
    print('body bbox', mn, mx, 'tris', sum(len(p.vertices) - 2 for p in body.data.polygons))
    save()

# ---------------------------------------------------------------- barrel (VARCO lost the arm weapon in its T-pose step)
CUT_X = -0.765                      # right hand removed beyond this x (Blender)
COLLAR = 0.065                      # wrist adapter: cut centre -> barrel pivot
BARREL_LEN = 0.35                   # Barrel_R pivot -> MuzzleSocket (contract)

def img_np(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)

def tex_images(mat):
    out = {}
    for n in mat.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image:
            for l in n.outputs[0].links:
                if l.to_node.type == 'BSDF_PRINCIPLED' and l.to_socket.name == 'Base Color':
                    out['base'] = n.image
                elif l.to_node.type == 'NORMAL_MAP':
                    out['normal'] = n.image
                elif l.to_node.type == 'SEPARATE_COLOR':
                    out['orm'] = n.image
    return out

def arm_frame(J):
    body = bpy.data.objects['SR_Body']
    co = np.array([v.co[:] for v in body.data.vertices])
    def centre(x0, x1):
        m = (co[:, 2] > 1.3) & (co[:, 0] <= x0) & (co[:, 0] > x1)
        c = co[m]
        return Vector(((x0 + x1) / 2, (c[:, 1].min() + c[:, 1].max()) / 2, (c[:, 2].min() + c[:, 2].max()) / 2))
    E = centre(-0.49, -0.51)
    C0 = centre(CUT_X + 0.02, CUT_X)
    C0.x = CUT_X
    d = (C0 - E).normalized()
    return E, C0, d

def pick_spots(body, imgs):
    base = img_np(imgs['base']); H, W = base.shape[:2]
    lum = base[..., :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    me = body.data
    uv = me.uv_layers.active.data
    gi = body.vertex_groups['RightForeArm'].index
    cand = []
    for p in me.polygons:
        ws = [g.weight for g in me.vertices[p.vertices[0]].groups if g.group == gi]
        if not ws or ws[0] < 0.9:
            continue
        u = sum((uv[li].uv for li in p.loop_indices), Vector((0, 0))) / p.loop_total
        x, y = int(u.x * (W - 1)), int(u.y * (H - 1))
        if 6 <= x < W - 6 and 6 <= y < H - 6:
            win = lum[y - 6:y + 7, x - 6:x + 7]
            cand.append((float(win.mean()), float(win.std()), (u.x, u.y)))
    L = np.array([c[0] for c in cand])
    def best(lo, hi):
        a, b = np.percentile(L, lo), np.percentile(L, hi)
        pool = [c for c in cand if a <= c[0] <= b]
        return min(pool, key=lambda c: c[1])
    plate, dark = best(80, 95), best(2, 12)
    print('spots plate', plate, 'dark', dark, 'forearm lum pct', np.percentile(L, [5, 50, 95]))
    return Vector(plate[2]), Vector(dark[2])

def add_part(bm_fn, name, group, spot, parts):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bm_fn(bm)
    for f in bm.faces:                      # smooth cylinders, keep caps / rings crisp
        f.smooth = True
    for e in bm.edges:
        if e.is_manifold and e.calc_face_angle(0) > math.radians(35):
            e.smooth = False
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode='OBJECT')
    for l in me.uv_layers.active.data:     # squeeze into a flat 12-texel patch of the VARCO atlas at `spot`
        l.uv = spot + (l.uv - Vector((0.5, 0.5))) * 0.003
    vg = o.vertex_groups.new(name=group)
    vg.add(range(len(me.vertices)), 1.0, 'REPLACE')
    parts.append(o)
    return o

def cyl(bm, p0, p1, r, seg=20, cap=True):
    axis = (p1 - p0)
    q = Vector((0, 0, 1)).rotation_difference(axis.normalized())
    m = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=cap, segments=seg, radius1=r, radius2=r, depth=axis.length, matrix=m)

def step_barrel():
    J = json.load(open(JOINTS))['joints']
    body = bpy.data.objects['SR_Body']
    E, C0, d = arm_frame(J)
    P = C0 + d * COLLAR
    print('elbow centre', tuple(E), 'cut centre', tuple(C0), 'axis', tuple(d), 'pivot', tuple(P))
    # 1) remove the generated right hand
    bm = bmesh.new(); bm.from_mesh(body.data)
    kill = [v for v in bm.verts if v.co.x < CUT_X and v.co.z > 1.3]
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    bm.to_mesh(body.data); bm.free()
    hg = body.vertex_groups.get('RightHand'); fg = body.vertex_groups['RightForeArm']
    if hg:
        for v in body.data.vertices:
            for g in v.groups:
                if g.group == hg.index and g.weight > 0:
                    fg.add([v.index], g.weight, 'ADD')
        body.vertex_groups.remove(hg)
    imgs = tex_images(body.data.materials[0])
    plate, dark = pick_spots(body, imgs)
    parts = []
    b = d
    def at(t):
        return P + b * t
    # 2) wrist collar (forearm side) + ball pivot + barrel assembly, design follows the concept image
    add_part(lambda bm: (cyl(bm, C0 - d * 0.015, C0 + d * 0.045, 0.054, 20),
                         cyl(bm, C0 + d * 0.030, C0 + d * 0.050, 0.058, 20)), 'SR_Collar', 'RightForeArm', plate, parts)
    add_part(lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.046, matrix=Matrix.Translation(P)),
             'SR_BarrelBall', 'Barrel_R', dark, parts)
    def shroud(bm):
        cyl(bm, at(0.030), at(0.240), 0.043, 20)
        cyl(bm, at(0.030), at(0.060), 0.050, 20)          # rear clamp ring
    add_part(shroud, 'SR_BarrelShroud', 'Barrel_R', plate, parts)
    def fins(bm):
        for i in range(7):
            t = 0.080 + i * 0.022
            cyl(bm, at(t), at(t + 0.009), 0.051, 20)
    add_part(fins, 'SR_BarrelFins', 'Barrel_R', dark, parts)
    def inner(bm):
        cyl(bm, at(0.190), at(0.312), 0.021, 16)
        cyl(bm, at(0.300), at(BARREL_LEN), 0.029, 16)     # muzzle brake, front face = muzzle point
        cyl(bm, at(0.318), at(0.330), 0.031, 16)
    add_part(inner, 'SR_BarrelInner', 'BarrelKick_R', dark, parts)
    for o in parts:
        o.data.materials.append(body.data.materials[0])
    for x in bpy.context.selected_objects:
        x.select_set(False)
    for o in parts:
        o.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    info = json.load(open(JOINTS))
    info['arm'] = {'elbow': list(E), 'cut': list(C0), 'axis': list(d), 'pivot': list(P), 'muzzle': list(P + b * BARREL_LEN)}
    json.dump(info, open(JOINTS, 'w'), indent=1)
    print('muzzle rest', tuple(P + b * BARREL_LEN), 'tris', sum(len(p.vertices) - 2 for p in body.data.polygons))
    save()
# ---------------------------------------------------------------- lod (body only, before the barrel parts are joined)
LOD_TRIS = 13600

def step_lod():
    body = bpy.data.objects['SR_Body']
    n0 = sum(len(p.vertices) - 2 for p in body.data.polygons)
    m = body.modifiers.new('lod', 'DECIMATE')
    m.decimate_type = 'COLLAPSE'
    m.ratio = LOD_TRIS / n0
    m.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier=m.name)
    print('lod tris', n0, '->', sum(len(p.vertices) - 2 for p in body.data.polygons))
    save()

# ---------------------------------------------------------------- visor (separate emissive renderer)
def step_visor():
    body = bpy.data.objects['SR_Body']
    imgs = tex_images(body.data.materials[0])
    base = img_np(imgs['base']); H, W = base.shape[:2]
    me = body.data
    uv = me.uv_layers.active.data
    def is_red(c):
        return c[0] > 0.30 and c[0] > 2.2 * c[1] and c[0] > 2.2 * c[2]
    red = []
    for p in me.polygons:
        if p.center.z < 1.62:
            continue
        cols = []
        for li in p.loop_indices:
            u = uv[li].uv
            cols.append(base[min(H - 1, max(0, int(u.y * (H - 1)))), min(W - 1, max(0, int(u.x * (W - 1)))), :3])
        if sum(is_red(c) for c in cols) >= 2 or is_red(np.mean(cols, 0)):
            red.append(p.index)
    print('visor faces', len(red))
    # the body keeps its own (red-textured) visor faces; SR_Visor is a 1.5 mm offset shell of them with its own emissive material
    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    keep = set(red)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context='FACES')
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.0015
    vme = bpy.data.meshes.new('SR_Visor')
    bm.to_mesh(vme); bm.free()
    visor = bpy.data.objects.new('SR_Visor', vme)
    bpy.context.scene.collection.objects.link(visor)
    for g in body.vertex_groups:
        visor.vertex_groups.new(name=g.name)
    vm = body.data.materials[0].copy()
    vm.name = 'M_SecurityRobot_Visor'
    bsdf = next(n for n in vm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Emission Color'].default_value = (1.0, 0.06, 0.03, 1.0)
    bsdf.inputs['Emission Strength'].default_value = 4.0
    visor.data.materials.clear(); visor.data.materials.append(vm)
    body.data.materials[0].name = 'M_SecurityRobot_Body'
    vs = [visor.matrix_world @ v.co for v in visor.data.vertices]
    c = sum(vs, Vector()) / len(vs)
    front = min(v.y for v in vs)
    info = json.load(open(JOINTS))
    info['visor'] = {'centre': list(c), 'front_y': front, 'faces': len(red),
                     'x': [min(v.x for v in vs), max(v.x for v in vs)], 'z': [min(v.z for v in vs), max(v.z for v in vs)]}
    json.dump(info, open(JOINTS, 'w'), indent=1)
    print('visor centre B', tuple(c), 'U', b2u(c), 'x', info['visor']['x'], 'z', info['visor']['z'])
    save()

# ---------------------------------------------------------------- rig (contract bone names, IK DOFs)
GROUP_MAP = {'Root': 'Hips', 'Hips': 'Hips', 'Spine': 'Spine', 'Spine1': 'Chest', 'Spine2': 'Chest', 'Neck': 'Neck', 'Head': 'Head',
             'RightShoulder': 'Clavicle_R', 'RightArm': 'UpperArm_R', 'RightForeArm': 'Forearm_R',
             'LeftShoulder': 'Clavicle_L', 'LeftArm': 'UpperArm_L', 'LeftForeArm': 'Forearm_L', 'LeftHand': 'Hand_L',
             'RightUpLeg': 'UpLeg_R', 'RightLeg': 'Leg_R', 'RightFoot': 'Foot_R', 'RightToeBase': 'Toe_R',
             'LeftUpLeg': 'UpLeg_L', 'LeftLeg': 'Leg_L', 'LeftFoot': 'Foot_L', 'LeftToeBase': 'Toe_L',
             'Barrel_R': 'Barrel_R', 'BarrelKick_R': 'BarrelKick_R'}

def step_rig():
    info = json.load(open(JOINTS))
    J = {k: Vector(v[0]) for k, v in info['joints'].items()}
    A = {k: Vector(v) for k, v in info['arm'].items()}
    d = A['axis']
    vc = Vector(info['visor']['centre']); vf = info['visor']['front_y']
    top = 1.88
    amd = bpy.data.armatures.new('SR_Rig')
    arm = bpy.data.objects.new('SR_Rig', amd)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    for x in bpy.context.selected_objects:
        x.select_set(False)
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = amd.edit_bones
    FWD, UP = Vector((0, -1, 0)), Vector((0, 0, 1))
    def bone(name, head, tail, parent=None, deform=True, roll_to=FWD, connect=False):
        b = eb.new(name)
        b.head, b.tail = head, tail
        b.align_roll(roll_to)
        b.use_deform = deform
        if parent:
            b.parent = eb[parent]
            b.use_connect = connect
        return b
    hip = Vector((0.0, 0.0, 1.06))
    bone('Hips', hip, J['Spine'])
    bone('Spine', J['Spine'], J['Spine1'], 'Hips')
    bone('Chest', J['Spine1'], J['Neck'], 'Spine')
    bone('Neck', J['Neck'], J['Head'], 'Chest')
    bone('Head', J['Head'], Vector((J['Head'].x, J['Head'].y, top)), 'Neck')
    bone('VisorSocket', Vector((0.0, vf, vc.z)), Vector((0.0, vf - 0.05, vc.z)), 'Head', deform=False, roll_to=UP)
    for s, S in (('R', 'Right'), ('L', 'Left')):
        bone(f'Clavicle_{s}', J[f'{S}Shoulder'], J[f'{S}Arm'], 'Chest', roll_to=UP)
    bone('UpperArm_R', J['RightArm'], A['elbow'], 'Clavicle_R', roll_to=UP)
    bone('Forearm_R', A['elbow'], A['pivot'], 'UpperArm_R', roll_to=UP)
    bone('Barrel_R', A['pivot'], A['muzzle'], 'Forearm_R', roll_to=UP)
    bone('BarrelKick_R', A['pivot'] + d * 0.19, A['muzzle'], 'Barrel_R', roll_to=UP)
    bone('MuzzleSocket', A['muzzle'], A['muzzle'] + d * 0.05, 'Barrel_R', deform=False, roll_to=UP)
    bone('UpperArm_L', J['LeftArm'], J['LeftForeArm'], 'Clavicle_L', roll_to=UP)
    bone('Forearm_L', J['LeftForeArm'], J['LeftHand'], 'UpperArm_L', roll_to=UP)
    bone('Hand_L', J['LeftHand'], J['LeftHand'] + Vector((0.2, -0.04, -0.03)), 'Forearm_L', roll_to=UP)
    for s, S in (('R', 'Right'), ('L', 'Left')):
        bone(f'UpLeg_{s}', J[f'{S}UpLeg'], J[f'{S}Leg'], 'Hips')
        bone(f'Leg_{s}', J[f'{S}Leg'], J[f'{S}Foot'], f'UpLeg_{s}')
        bone(f'Foot_{s}', J[f'{S}Foot'], J[f'{S}ToeBase'], f'Leg_{s}', roll_to=UP)
        toe = J[f'{S}ToeBase']
        bone(f'Toe_{s}', toe, toe + Vector((0, -0.07, 0)), f'Foot_{s}', roll_to=UP)
    bpy.ops.object.mode_set(mode='OBJECT')
    # weights: VARCO groups -> contract bones
    for name in ('SR_Body', 'SR_Visor'):
        o = bpy.data.objects[name]
        old = {g.index: g.name for g in o.vertex_groups}
        acc = {}
        for v in o.data.vertices:
            for g in v.groups:
                tgt = GROUP_MAP.get(old[g.group])
                if tgt and g.weight > 0:
                    acc.setdefault(tgt, {}).setdefault(v.index, 0.0)
                    acc[tgt][v.index] += g.weight
        for g in list(o.vertex_groups):
            o.vertex_groups.remove(g)
        for tgt, vw in acc.items():
            vg = o.vertex_groups.new(name=tgt)
            for vi, w in vw.items():
                vg.add([vi], min(1.0, w), 'REPLACE')
        unknown = sorted(set(old.values()) - set(GROUP_MAP))
        if unknown and name == 'SR_Body':
            raise SystemExit(f'unmapped groups on {name}: {unknown}')
        if name == 'SR_Visor':                       # visor is rigid with the head
            for g in list(o.vertex_groups):
                o.vertex_groups.remove(g)
            o.vertex_groups.new(name='Head').add(range(len(o.data.vertices)), 1.0, 'REPLACE')
        o.parent = arm
        mod = o.modifiers.new('Armature', 'ARMATURE')
        mod.object = arm
        bpy.context.view_layer.objects.active = o
        for x in bpy.context.selected_objects:
            x.select_set(False)
        o.select_set(True)
        bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    for b in amd.bones:
        h = b.head_local
        print('BONE %-13s head B(%.4f %.4f %.4f) U(%.4f %.4f %.4f) len %.4f parent %s deform %s' % (
            b.name, *h, *b2u(h), b.length, b.parent.name if b.parent else None, b.use_deform))
    save()

# ---------------------------------------------------------------- animation (hand-keyed on the contract rig; VARCO Animate retargets onto its own
# hand rig and its combat clips hold a two-handed rifle, which does not fit the arm-integrated barrel / runtime IK contract)
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)   # +X rot: lean forward / swing a hanging limb back; +Z rot: turn to the robot's left
MUZZLE_U = (0.25, 1.25, 0.8)
FWD_B = Vector((0, -1, 0))
FPS = 30

class Poser:
    def __init__(self, arm):
        self.arm = arm
        self.pb = arm.pose.bones
        self.last_q = {}

    def upd(self):
        bpy.context.view_layer.update()

    def rest(self):
        for pb in self.pb:
            pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
        self.upd()

    def rot(self, name, axis, deg):
        pb = self.pb[name]
        m = pb.matrix.copy(); h = m.translation.copy()
        pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis)) @ Matrix.Translation(-h) @ m
        self.upd()

    def move(self, name, vec):
        pb = self.pb[name]
        m = pb.matrix.copy(); m.translation += Vector(vec)
        pb.matrix = m
        self.upd()

    def head(self, name):
        return self.pb[name].matrix.translation.copy()

    def _ik(self, bone, target, pole, chain=2):
        """Solve a 2-bone chain ending at `bone` tail onto `target`, bending toward `pole`; bake to FK."""
        chain_b = [bone, self.pb[bone].parent.name]
        tgt = bpy.data.objects.new('_ikT', None); pol = bpy.data.objects.new('_ikP', None)
        for e in (tgt, pol):
            bpy.context.scene.collection.objects.link(e)
        tgt.location, pol.location = target, pole
        best = None
        for pa in (-90, 0, 90, 180):
            c = self.pb[bone].constraints.new('IK')
            c.target = tgt; c.pole_target = pol; c.pole_angle = math.radians(pa); c.chain_count = chain
            c.iterations = 500; c.use_stretch = False
            self.upd()
            mats = {n: self.pb[n].matrix.copy() for n in chain_b}
            s, m_, e = mats[chain_b[1]].translation, mats[bone].translation, target
            axis = (e - s).normalized()
            def perp(p):
                v = p - s
                return (v - axis * v.dot(axis)).normalized()
            score = perp(m_).dot(perp(pol.location))
            reach = (self.pb[bone].matrix @ Vector((0, self.pb[bone].length, 0, 1))).to_3d()
            err = (reach - target).length
            self.pb[bone].constraints.remove(c)
            self.upd()
            if best is None or (err < best[2] + 1e-4 and score > best[1]):
                best = (mats, score, err)
        bpy.data.objects.remove(tgt); bpy.data.objects.remove(pol)
        for n in reversed(chain_b):
            self.pb[n].matrix = best[0][n]
            self.upd()
        return best[2]

    def orient(self, name, direction):
        pb = self.pb[name]
        m = pb.matrix.copy(); h = m.translation.copy()
        y = Vector(m.col[1][:3]).normalized()
        q = y.rotation_difference(direction.normalized())
        pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ m
        self.upd()

    def plant_feet(self):
        for s in ('R', 'L'):
            fb = self.arm.data.bones[f'Foot_{s}']
            ank = fb.head_local.copy()
            knee_rest = self.arm.data.bones[f'Leg_{s}'].head_local
            pole = knee_rest + Vector((0, -0.6, 0))
            self._ik(f'Leg_{s}', ank, pole)
            self.pb[f'Foot_{s}'].matrix = Matrix.Translation(self.head(f'Foot_{s}')) @ fb.matrix_local.to_3x3().to_4x4()
            self.upd()

    def aim(self, muzzle_u=MUZZLE_U, dir_b=FWD_B):
        mz = u2b(muzzle_u)
        w = mz - dir_b * BARREL_LEN
        sh = self.head('UpperArm_R')
        pole = (sh + w) / 2 + Vector((-0.35, 0.15, -0.35))
        err = self._ik('Forearm_R', w, pole)
        self.orient('Barrel_R', dir_b)
        return err

    def key(self, f, kick=0.0):
        for pb in self.pb:
            q = pb.rotation_quaternion.copy()
            if pb.name in self.last_q and self.last_q[pb.name].dot(q) < 0:
                q.negate()
            pb.rotation_quaternion = q
            self.last_q[pb.name] = q.copy()
            pb.keyframe_insert('rotation_quaternion', frame=f, group=pb.name)
            pb.keyframe_insert('location', frame=f, group=pb.name)

def body_idle(p, breath=0.0):
    p.rest()
    p.move('Hips', (0, 0, -0.02 + 0.006 * breath))
    p.rot('Spine', Z, 5); p.rot('Spine', X, 3)
    p.rot('Chest', Z, 5); p.rot('Chest', X, 2 - 1.5 * breath)
    p.rot('Clavicle_R', Z, 18); p.rot('Clavicle_R', Y, -4)
    p.rot('Neck', Z, -5); p.rot('Head', Z, -6); p.rot('Head', X, 3 + 1.5 * breath)
    p.rot('Clavicle_L', Y, 4 + 2 * breath)
    p.rot('UpperArm_L', Y, 72); p.rot('UpperArm_L', X, -12 - 3 * breath)
    p.rot('Forearm_L', X, -35); p.rot('Hand_L', Y, 10)
    p.plant_feet()

def body_brace(p, settle=1.0):
    p.rest()
    p.move('Hips', (0, 0.01, -0.05 - 0.008 * (settle - 1.0)))
    p.rot('Spine', Z, 8); p.rot('Spine', X, 6)
    p.rot('Chest', Z, 8); p.rot('Chest', X, 4 + (settle - 1.0) * 2)
    p.rot('Clavicle_R', Z, 24); p.rot('Clavicle_R', Y, -6)
    p.rot('Neck', Z, -8); p.rot('Head', Z, -10); p.rot('Head', X, 6)
    p.rot('Clavicle_L', Z, 8)
    p.rot('UpperArm_L', Y, 55); p.rot('UpperArm_L', X, -42); p.rot('UpperArm_L', Z, -18)
    p.rot('Forearm_L', Z, -70); p.rot('Forearm_L', X, -20)
    p.rot('Hand_L', Y, 20)
    p.plant_feet()

def recoil(p, a):
    p.rot('Spine', X, -0.3 * a); p.rot('Chest', X, -1.0 * a)
    p.rot('Clavicle_R', Z, -2 * a)
    p.rot('Forearm_R', X, -1.2 * a); p.rot('Barrel_R', X, -1.8 * a)
    p.rot('Head', X, -1.5 * a)
    p.pb['BarrelKick_R'].location = (0, -0.035 * a, 0)
    p.upd()

def jolt(p, a, plant=True):
    p.move('Hips', (0, 0.015 * a, -0.02 * a))
    p.rot('Spine', X, -7 * a); p.rot('Chest', X, -5 * a); p.rot('Chest', Z, -6 * a)
    p.rot('Neck', X, -4 * a); p.rot('Head', X, -10 * a); p.rot('Head', Y, 5 * a)
    p.rot('UpperArm_L', X, 15 * a); p.rot('UpperArm_L', Y, -10 * a); p.rot('Forearm_L', X, 12 * a)
    if plant:
        p.plant_feet()

def ground(p, objs, clearance=0.0):
    """Shift Hips so the deformed mesh just touches z=0."""
    dg = bpy.context.evaluated_depsgraph_get()
    zmin = 1e9
    for o in objs:
        oe = o.evaluated_get(dg); me = oe.to_mesh()
        zmin = min(zmin, min((oe.matrix_world @ v.co).z for v in me.vertices)); oe.to_mesh_clear()
    p.move('Hips', (0, 0, clearance - zmin))

def body_kneel(p, objs, slump):
    p.rest()
    p.move('Hips', (0, 0.03, -0.47))
    for s, sg in (('R', 1), ('L', -1)):
        p.rot(f'UpLeg_{s}', X, -6); p.rot(f'UpLeg_{s}', Y, 4 * sg)
        p.rot(f'Leg_{s}', X, 90); p.rot(f'Foot_{s}', X, 52)
    p.rot('Spine', X, 10 + 16 * slump); p.rot('Chest', X, 8 + 12 * slump); p.rot('Chest', Z, 4)
    p.rot('Neck', X, 6 + 6 * slump); p.rot('Head', X, 12 + 18 * slump); p.rot('Head', Y, -6 * slump)
    # arms hang under gravity in world space; the barrel comes to rest pointing down-forward
    for name, dvec in (('UpperArm_R', (-0.14, -0.12 - 0.1 * slump, -1)), ('Forearm_R', (-0.04, -0.35 - 0.2 * slump, -1)),
                       ('Barrel_R', (0.0, -0.9, -0.6)),
                       ('UpperArm_L', (0.14, -0.12 - 0.1 * slump, -1)), ('Forearm_L', (0.04, -0.4 - 0.2 * slump, -1)),
                       ('Hand_L', (0.0, -0.5, -1))):
        p.orient(name, Vector(dvec))
    ground(p, objs, 0.0)

def new_action(arm, name, f0, f1):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    act.use_frame_range = True
    act.frame_start, act.frame_end = f0, f1
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    return act

def step_anim():
    arm = bpy.data.objects['SR_Rig']
    objs = [bpy.data.objects['SR_Body'], bpy.data.objects['SR_Visor']]
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    sc = bpy.context.scene
    sc.render.fps = FPS
    p = Poser(arm)
    log = {}
    # Robot_Idle: 3 s loop, guard stance with the barrel already on the hitscan Muzzle (IK weight 0 in idle)
    new_action(arm, 'Robot_Idle', 0, 90); p.last_q = {}
    for f, br in ((0, 0.0), (45, 1.0), (90, 0.0)):
        body_idle(p, br); log[('Idle', f)] = p.aim(); p.key(f)
    # Robot_AimTelegraph: 1.0 s, brace by 0.15 s, settle, frames 21-30 (last 0.3 s) identical
    new_action(arm, 'Robot_AimTelegraph', 0, 30); p.last_q = {}
    body_idle(p); p.aim(); p.key(0)
    for f, st in ((5, 1.0), (12, 1.6), (21, 1.0), (30, 1.0)):
        body_brace(p, st); log[('Aim', f)] = p.aim(); p.key(f)
    # Robot_Fire: 0.3 s, hold aim until 0.08 s (IK fade), kick peak 0.133 s, back to aim pose
    new_action(arm, 'Robot_Fire', 0, 9); p.last_q = {}
    for f, a in ((0, 0), (2, 0), (4, 1.0), (6, 0.45), (9, 0)):
        body_brace(p); p.aim()
        if a:
            recoil(p, a)
        p.key(f)
    # Robot_Hit: 0.367 s from/to the idle pose; right-arm chain local rotations stay the idle values
    new_action(arm, 'Robot_Hit', 0, 11); p.last_q = {}
    for f, a in ((0, 0), (2, 1.0), (5, 0.45), (11, 0)):
        body_idle(p); p.aim()
        if a:
            jolt(p, a)
        p.key(f)
    # Robot_Exit: 1.4 s shutdown, jolt -> knees buckle -> kneel -> slump, last 6 frames frozen
    new_action(arm, 'Robot_Exit', 0, 42); p.last_q = {}
    body_idle(p); p.aim(); p.key(0)
    body_idle(p); p.aim(); jolt(p, 1.2); p.key(4)
    body_idle(p); p.aim()
    p.move('Hips', (0, 0.02, -0.16))
    p.rot('Spine', X, 8); p.rot('Chest', X, 6); p.rot('Head', X, 10)
    p.rot('UpperArm_R', X, 28); p.rot('UpperArm_L', X, 10)
    p.plant_feet(); p.key(12)
    for f, sl in ((24, 0.0), (30, 0.75), (36, 1.0), (42, 1.0)):
        body_kneel(p, objs, sl); p.key(f)
    arm.animation_data.action = bpy.data.actions['Robot_Idle']
    print('IK reach errors (m)', {f'{k[0]}@{k[1]}': round(v, 5) for k, v in log.items()})
    save()


# ---------------------------------------------------------------- textures (URP Lit maps from the VARCO PBR set)
TEX_DIR = os.path.join(ROOT, 'Textures')
EXPORT_DIR = os.path.join(ROOT, 'Export')
FBX_OUT = os.path.join(EXPORT_DIR, 'SecurityRobot_v01.fbx')

def write_png(name, arr):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.colorspace_settings.name = 'Non-Color' if 'BaseColor' not in name else 'sRGB'
    img.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).ravel())
    img.filepath_raw = os.path.join(TEX_DIR, name + '.png')
    img.file_format = 'PNG'
    img.save()
    print('wrote', img.filepath_raw, w, h)
    return img

def step_tex():
    os.makedirs(TEX_DIR, exist_ok=True)
    body = bpy.data.objects['SR_Body']
    mat = body.data.materials[0]
    nt = mat.node_tree
    imgs = tex_images(mat)
    chan = {}
    for sep in nt.nodes:
        if sep.type == 'SEPARATE_COLOR' and sep.inputs[0].links and getattr(sep.inputs[0].links[0].from_node, 'image', None) == imgs['orm']:
            for out in sep.outputs:
                for l in out.links:
                    chan[l.to_socket.name] = out.name
    print('ORM wiring', chan)
    idx = {'Red': 0, 'Green': 1, 'Blue': 2}
    orm = img_np(imgs['orm'])
    rough = orm[..., idx[chan['Roughness']]]
    metal = orm[..., idx[chan['Metallic']]]
    free = sorted(set(idx) - {chan['Roughness'], chan['Metallic']})
    ao = orm[..., idx[free[0]]] if len(free) == 1 else np.ones_like(rough)   # glTF ORM: the unused channel (R) is occlusion
    print('occlusion channel', free)
    base = img_np(imgs['base'])
    nrm = img_np(imgs['normal'])
    ms = np.dstack([metal, metal, metal, 1.0 - rough])
    occ = np.dstack([ao, ao, ao, np.ones_like(ao)])
    b = write_png('SR_BaseColor_4K', base)
    n = write_png('SR_Normal_2K', nrm)
    m = write_png('SR_MetallicSmoothness_4K', ms)
    write_png('SR_Occlusion_4K', occ)
    print('metal mean %.3f rough mean %.3f ao mean %.3f' % (metal.mean(), rough.mean(), ao.mean()))
    # point the Blender materials at the delivered files (FBX references them relatively)
    for mt in (mat, bpy.data.materials['M_SecurityRobot_Visor']):
        im = tex_images(mt)
        for node in mt.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image == im.get('base'):
                node.image = b
            elif node.type == 'TEX_IMAGE' and node.image == im.get('normal'):
                node.image = n
    for im in (b, n, m):
        im.filepath = bpy.path.relpath(im.filepath_raw)
    save()

# ---------------------------------------------------------------- export
def step_export():
    os.makedirs(EXPORT_DIR, exist_ok=True)
    arm = bpy.data.objects['SR_Rig']
    for o in bpy.context.scene.objects:
        o.select_set(o.name in ('SR_Rig', 'SR_Body', 'SR_Visor'))
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
    # one muted-by-exporter NLA strip per clip -> FBX take names are exactly the clip names (all-actions mode prefixes 'SR_Rig|')
    tracks = []
    for name in CLIPS:
        tr = arm.animation_data.nla_tracks.new()
        tr.name = name
        st = tr.strips.new(name, 0, bpy.data.actions[name])
        st.name = name
        st.extrapolation = 'HOLD'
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
    save()

CLIPS = ('Robot_Idle', 'Robot_AimTelegraph', 'Robot_Fire', 'Robot_Hit', 'Robot_Exit')

STEPS = {'prep': step_prep, 'lod': step_lod, 'barrel': step_barrel, 'visor': step_visor, 'rig': step_rig, 'anim': step_anim,
         'tex': step_tex, 'export': step_export}

if __name__ == '__main__':
    for st in sys.argv[sys.argv.index('--') + 1:]:
        print('=' * 20, st)
        STEPS[st]()
