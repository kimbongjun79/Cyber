"""Evidence renders of RArm_SwordRig_v01.blend (nothing is saved).

  blender -b --factory-startup --disable-autoexec <blend> --python tools/ra_render.py -- OUTDIR ENGINE PCT JOB ...
ENGINE  WB (Workbench, studio light) | CY (Cycles CPU, 48 spp + denoise, the file's lights)
JOB     view=<fp|side|front|top|elbow_out|elbow_in|wrist_dorsal|wrist_palm|wrist_ulnar>,pose=<normal|forward|ready|finish>
        [,dials=close:pose:check[:variant]] [,ik=dx:dy:dz] (world offset of IK_Hand.R) [,rot=X|Y|Z:deg] (IK_Hand.R turned
        about its own axis, e.g. a request past the wrist limits) [,design=<name>] [,name=stem] [,guide=1]
        design=<name> puts IK_Hand.R / IK_ElbowPole.R on a target from work/design.json that is not a preset (comparison
        candidates such as forward_exact), through the same pose-bone matrices a user would set.
        @file = one job per line.
fp = the saved fixed camera CAM_FP_Fixed_VFOV60 (1920x1080).  side/front/top = saved orthographic world cameras
(1200x1200, 1.5 m).  Joint close-ups are built here per state from the evaluated bones (50 mm lens, 1200x1200):
elbow_out looks at the elbow from the outside of the bend, elbow_in from the inside, wrist_* look at the wrist pivot
from the back of the hand / palm / little-finger side.
"""
import bpy, os, sys, math, json
from mathutils import Matrix, Vector, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A

args = sys.argv[sys.argv.index('--') + 1:]
outdir, engine, pct = os.path.abspath(args[0]), args[1], int(args[2])
JOBS = [j for a in args[3:] for j in (open(a[1:]).read().split() if a.startswith('@') else [a])]
os.makedirs(outdir, exist_ok=True)
scn = bpy.context.scene
rig = bpy.data.objects[A.RIG]
pb = rig.pose.bones
PRESETS = {'normal': (1.0, 0.0, 0.0, 0.0), 'forward': (1.0, 1.0, 0.0, 0.0), 'forward_exact': (1.0, 1.0, 0.0, 1.0),
           'ready': (1.0, 0.0, 0.5, 0.0), 'finish': (1.0, 0.0, 1.0, 0.0)}
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

scn.render.resolution_percentage = pct
if engine == 'CY':
    scn.render.engine = 'CYCLES'
    scn.cycles.device = 'CPU'
    scn.cycles.samples = 48
    scn.cycles.use_denoising = True
else:
    scn.render.engine = 'BLENDER_WORKBENCH'
    sh = scn.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'MATERIAL'
    sh.show_cavity = True
    sh.cavity_type = 'WORLD'
    sh.show_object_outline = False
    sh.show_specular_highlight = True
    scn.display.render_aa = '8'
DESIGN = json.load(open(os.path.join(A.WORK, 'design.json')))['res']


def design_override(name):
    r = DESIGN[name]
    S, E, W = A.SHOULDER, Vector(r['E']), Vector(r['W'])
    a = (W - S).normalized()
    foot = S + a * (E - S).dot(a)
    pole = E + (E - foot).normalized() * 0.35
    Ht = Matrix(r['H']).to_4x4()
    Ht.translation = W
    pb[A.IK_HAND].matrix = Ht
    bpy.context.view_layer.update()
    pb[A.IK_POLE].matrix = Matrix.Translation(pole) @ rig.data.bones[A.IK_POLE].matrix_local.to_3x3().to_4x4()
    bpy.context.view_layer.update()


scn.view_settings.view_transform = 'AgX' if engine == 'CY' else 'Standard'
ccol = bpy.data.collections.new('RA_TmpCams')
scn.collection.children.link(ccol)
tmp = bpy.data.objects.new('RA_TmpCam', bpy.data.cameras.new('RA_TmpCam'))
ccol.objects.link(tmp)
tmp.data.lens = 50
tmp.data.clip_start = 0.01


def look(cam, pos, aim, up):
    fwd = (aim - pos).normalized()
    upv = (up - fwd * up.dot(fwd)).normalized()
    right = fwd.cross(upv)
    M = Matrix((right, upv, -fwd)).transposed().to_4x4()
    M.translation = pos
    cam.matrix_world = M


def joint_cam(view):
    W = rig.matrix_world @ pb['Hand.R'].head
    E = rig.matrix_world @ pb[A.FORE].head
    S = rig.matrix_world @ pb[A.UPPER].head
    Hm = (rig.matrix_world @ pb['Hand.R'].matrix).to_3x3()
    u, f = (E - S).normalized(), (W - E).normalized()
    n = u.cross(f).normalized()
    inner = (-u + f).normalized()                      # inside of the bend (between the two segments)
    if view == 'elbow_out':
        look(tmp, E - inner * 0.42 + n * 0.10, E, n)
    elif view == 'elbow_in':
        look(tmp, E + inner * 0.42 + n * 0.12, E, n)
    elif view == 'wrist_dorsal':
        look(tmp, W - Hm.col[2] * 0.36 + f * -0.05, W - f * 0.03, Hm.col[1])
    elif view == 'wrist_palm':
        look(tmp, W + Hm.col[2] * 0.36 - f * 0.05, W - f * 0.03, Hm.col[1])
    elif view == 'wrist_ulnar':
        look(tmp, W - Hm.col[0] * 0.36 - f * 0.05, W - f * 0.03, Hm.col[2])
    tmp.data.lens = 50


for job in JOBS:
    kv = dict(p.split('=') for p in job.split(','))
    c, p, k, var = PRESETS[kv.get('pose', 'normal')]
    if 'dials' in kv:
        vals = [float(x) for x in kv['dials'].split(':')]
        c, p, k, var = (vals + [0.0])[:4]
    rig.constraints[A.DIAL_CLOSE].eval_time = c
    rig.constraints[A.DIAL_POSE].eval_time = p
    rig.constraints[A.DIAL_CHECK].eval_time = k
    rig.constraints[A.DIAL_VARIANT].eval_time = var
    for b in (A.IK_HAND, A.IK_POLE):
        pb[b].location = (0, 0, 0)
        pb[b].rotation_quaternion = (1, 0, 0, 0)
    if 'ik' in kv:
        d = Vector(float(x) for x in kv['ik'].split(':'))
        pb[A.IK_HAND].location = rig.data.bones[A.IK_HAND].matrix_local.to_3x3().inverted() @ d
    if 'rot' in kv:
        ax, deg = kv['rot'].split(':')
        pb[A.IK_HAND].rotation_quaternion = Quaternion(Vector({'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}[ax]), math.radians(float(deg)))
    bpy.context.view_layer.update()
    if kv.get('readout') == '1':
        print('readout %s: IK reach gap %.2f mm, IK turn gap %.2f deg' % (kv.get('name'), rig[A.READ_GAP], rig[A.READ_TURN]))
    if 'design' in kv:
        design_override(kv['design'])
    if kv.get('neutral') == '1':
        # straight wrist, no forearm rotation: IK_Hand.R turned so Hand.R sits at its rest inside the posed forearm
        rest_rel = rig.data.bones[A.FORE].matrix_local.inverted() @ rig.data.bones['Hand.R'].matrix_local
        M = pb[A.FORE].matrix @ rest_rel
        Mt = pb[A.IK_HAND].matrix.copy()
        pb[A.IK_HAND].matrix = Matrix.Translation(Mt.translation) @ M.to_3x3().to_4x4()
        bpy.context.view_layer.update()
    if 'twist' in kv:
        # turn IK_Hand.R about the current forearm axis through the wrist (pure forearm-rotation request)
        W = pb['Hand.R'].head.copy()
        F = (pb[A.FORE].tail - pb[A.FORE].head).normalized()
        Mt = pb[A.IK_HAND].matrix.copy()
        R = Matrix.Rotation(math.radians(float(kv['twist'])), 4, F)
        pb[A.IK_HAND].matrix = Matrix.Translation(W) @ R @ Matrix.Translation(-W) @ Mt
        bpy.context.view_layer.update()
    view = kv['view']
    bpy.data.collections['SG_Guides'].hide_render = kv.get('guide') != '1'
    if view == 'fp':
        scn.camera = bpy.data.objects[A.CAM_FP]
        scn.render.resolution_x, scn.render.resolution_y = 1920, 1080
    elif view in ('side', 'front', 'top'):
        scn.camera = bpy.data.objects[{'side': 'QA_World_SideRight', 'front': 'QA_World_Front', 'top': 'QA_World_Top'}[view]]
        scn.render.resolution_x, scn.render.resolution_y = 1200, 1200
    else:
        joint_cam(view)
        scn.camera = tmp
        scn.render.resolution_x, scn.render.resolution_y = 1200, 1200
    name = kv.get('name') or '%s_%s' % (kv.get('pose', 'dials'), view)
    scn.render.filepath = os.path.join(outdir, name + '.png')
    bpy.ops.render.render(write_still=True)
    print('rendered', scn.render.filepath)
