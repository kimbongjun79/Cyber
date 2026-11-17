"""Cycles evidence renders for the v01 / v02 comparison (same settings as tools/sg_render.py; nothing is saved).

  blender -b --factory-startup --disable-autoexec <blend> --python tools/fg_render.py -- OUTDIR PREFIX SCALE JOB ...
JOB  cam=<camera>,close=<0..1>,pose=<0..1>,name=<stem>
Cameras: the saved QA_* / CAM_FP_Fixed_VFOV60 cameras, plus QA_Grip_UlnarSide, built here the same way as the saved
close-up cameras (riding on Katana_Socket.R, 50 mm lens, 0.30 m away), looking at the grip from the little-finger
(ulnar) side of the hand: along the Hand.R bone's -X axis, i.e. obliquely from the butt end onto the hypothenar and
the little finger. Because the katana's world placement and the socket-relative cameras are the same in v01
and v02, every camera frames both files identically. Cycles CPU, 48 samples + denoise, AgX, the file's own lights.
"""
import bpy, os, sys
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sg_lib as L

args = sys.argv[sys.argv.index('--') + 1:]
outdir, prefix, scale = os.path.abspath(args[0]), args[1], int(args[2])
JOBS = [j for a in args[3:] for j in (open(a[1:]).read().split() if a.startswith('@') else [a])]   # @file: one job per line
os.makedirs(outdir, exist_ok=True)
scn = bpy.context.scene
rig = bpy.data.objects[L.RIG]


def ulnar_camera():
    L.set_dials(close=1.0, pose=0.0)
    sock = rig.matrix_world @ rig.pose.bones[L.SOCKET].matrix
    hand = rig.matrix_world @ rig.pose.bones['Hand.R'].matrix
    Zs = sock.to_3x3().col[1].normalized()          # blade axis (socket bone Y)
    # little-finger (ulnar) side of the hand (Hand.R bone -X), turned 35 deg towards the palm (bone +Z) so the handle
    # butt does not hide the hypothenar heel and the curled little finger
    d = (hand.to_3x3() @ Vector((-1.0, 0.0, 0.70))).normalized()
    # aim 13 mm from the handle centre towards the back of the hand (the palm/handle overlap). Only the socket position
    # and the hand's rotation are used, both identical in v01 and v02, so both files get the same camera.
    aim = sock.translation + hand.to_3x3() @ Vector((0, 0, -0.013))
    pos = aim + d * 0.26
    fwd = (aim - pos).normalized()
    upv = (Zs - fwd * Zs.dot(fwd)).normalized()
    right = fwd.cross(upv)
    M = Matrix((right, upv, -fwd)).transposed().to_4x4()
    M.translation = pos
    c = bpy.data.objects.new('QA_Grip_UlnarSide', bpy.data.cameras.new('QA_Grip_UlnarSide'))
    scn.collection.objects.link(c)
    c.data.lens = 50
    c.data.clip_start = 0.01
    c.parent = rig
    c.parent_type = 'BONE'
    c.parent_bone = L.SOCKET
    bpy.context.view_layer.update()
    c.matrix_world = M


ulnar_camera()
scn.render.resolution_percentage = scale
scn.cycles.device = 'CPU'
scn.cycles.samples = 48
scn.cycles.use_denoising = True
scn.render.engine = 'CYCLES'
bpy.data.collections['SG_Guides'].hide_render = True
for job in JOBS:
    kv = dict(p.split('=') for p in job.split(','))
    L.set_dials(close=float(kv['close']), pose=float(kv['pose']))
    cam = bpy.data.objects[kv['cam']]
    scn.camera = cam
    if cam.name != L.CAM_FP:
        scn.render.resolution_x, scn.render.resolution_y = 1200, 1200
    else:
        scn.render.resolution_x, scn.render.resolution_y = 1920, 1080
    scn.render.filepath = os.path.join(outdir, '%s%s.png' % (prefix, kv['name']))
    bpy.ops.render.render(write_still=True)
    print('rendered', scn.render.filepath)
