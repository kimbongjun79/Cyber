"""Render an action (read-only on the opened file; nothing is saved).  v03 copy of CyberHand_build/tools/cb_render_seq.py: same scene camera
CAM_FP_Anim 1280x720 and forearm follow camera, Cycles + denoise, AgX, CPU, with the c6_world.py studio world forced (v02 and v03 files
rendered alike), plus 'joints' = a close-up that follows the hand from the little-finger / back-of-hand side (finger links and pins).
  blender -b --factory-startup --disable-autoexec <file.blend> --python tools/c6_render_seq.py -- OUTDIR ACTION F0 F1 STEP VIEWS [SAMPLES]
VIEWS: fp, fore, joints joined with '+'.  Output OUTDIR/<view>/s<frame x 100, 5 digits>.png"""
import sys, os, math, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector
from c6_world import studio_world, arm_objects
args = sys.argv[sys.argv.index("--") + 1:]
outdir, action, F0, F1, STEP, views = os.path.abspath(args[0]), args[1], float(args[2]), float(args[3]), float(args[4]), args[5].split("+")
samples = int(args[6]) if len(args) > 6 else 16
scn = bpy.context.scene
rig = bpy.data.objects["RArm_Rig"]
studio_world(scn)
for o in arm_objects():
    o.hide_render = False
if "RArm_Mesh" in bpy.data.objects:
    bpy.data.objects["RArm_Mesh"].hide_render = True
for c in bpy.data.collections:
    if c.name in ("SG_Guides", "CA3_High", "CA2_High", "CA5_High", "CA6_High"):
        c.hide_render = True
a = bpy.data.actions[action]
rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX")):
    fa = bpy.data.actions.get(action + suf)
    if ob in bpy.data.objects and fa:
        bpy.data.objects[ob].animation_data.action = fa; bpy.data.objects[ob].animation_data.action_slot = fa.slots[0]
scn.render.resolution_percentage = 100
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = samples; scn.cycles.use_denoising = True
scn.view_settings.view_transform = "AgX"; scn.render.film_transparent = False
scn.render.use_persistent_data = True
cam_fp = bpy.data.objects["CAM_FP_Anim"]


def mk(name, lens):
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); scn.collection.objects.link(c); c.data.lens = lens; c.data.clip_start = 0.02
    return c


cam_fore = mk("C3_TmpCam_Fore", 40.0); cam_j = mk("C3_TmpCam_Joints", 50.0)


def aim(cam, eye, c, up=Vector((0, 0, 1))):
    f = (c - eye).normalized(); r = f.cross(up).normalized(); u = r.cross(f)
    cam.matrix_world = Matrix((r, u, -f)).transposed().to_4x4(); cam.matrix_world.translation = eye


def place_fore():
    pbf = rig.pose.bones["Forearm.R"]
    M = rig.matrix_world @ pbf.matrix
    R = M.to_3x3().normalized()
    c = rig.matrix_world @ (pbf.head + (pbf.tail - pbf.head) * 0.62)
    d = (R @ Vector((1.0, 0.0, 0.0))) * 0.62 + (R @ Vector((0.0, 0.0, 1.0))) * 0.30 + Vector((0, 0, 0.22))
    aim(cam_fore, c + d.normalized() * 0.62, c)


def place_joints():
    Mh = rig.matrix_world @ rig.pose.bones["Hand.R"].matrix; ax = Mh.to_3x3().normalized()
    c = Mh @ Vector((-0.012, 0.10, 0.004)); d = (ax @ Vector((-0.92, 0.20, -0.33))).normalized()
    aim(cam_j, c + d * 0.24, c, up=(ax @ Vector((0, 1, 0))))


CAMS = dict(fp=cam_fp, fore=cam_fore, joints=cam_j)
scn.render.resolution_x, scn.render.resolution_y = 1280, 720
for v in views:
    os.makedirs(os.path.join(outdir, v), exist_ok=True)
n = int(round((F1 - F0) / STEP))
t0 = time.time()
for i in range(n + 1):
    f = F0 + i * STEP
    scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
    bpy.context.view_layer.update()
    for v in views:
        if v == "fore":
            place_fore()
        if v == "joints":
            place_joints()
        scn.camera = CAMS[v]
        p = os.path.join(outdir, v, "s%05d.png" % int(round(f * 100)))
        if os.path.exists(p):
            continue
        scn.render.filepath = p
        bpy.ops.render.render(write_still=True)
    print("C3R", action, "%.2f" % f, "%.0fs" % (time.time() - t0), flush=True)
print("C3R_DONE dirty=%s (nothing saved)" % bpy.data.is_dirty)
