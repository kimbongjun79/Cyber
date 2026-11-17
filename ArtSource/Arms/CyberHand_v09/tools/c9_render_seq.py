"""Render an action (read-only on the opened file; nothing is saved).  v03 copy of CyberHand_build/tools/cb_render_seq.py: same scene camera
CAM_FP_Anim 1280x720 and forearm follow camera, Cycles + denoise, AgX, CPU, with the c9_world.py studio world forced (v02 and v03 files
rendered alike), plus 'joints' = a close-up that follows the hand from the little-finger / back-of-hand side (finger links and pins).
  blender -b --factory-startup --disable-autoexec <file.blend> --python tools/c9_render_seq.py -- OUTDIR ACTION F0 F1 STEP VIEWS [SAMPLES]
VIEWS: fp, fore, joints, fparm, hand, wrist (v09 wrist close-up carried by section A) joined with '+'.  Output OUTDIR/<view>/s<frame x 100, 5 digits>.png"""
import sys, os, math, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector
from c9_world import studio_world, arm_objects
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
    if c.name in ("SG_Guides", "CA3_High", "CA2_High", "CA5_High", "CA6_High", "CA7_High", "CA8_High"):
        c.hide_render = True
a = bpy.data.actions[action]
rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
miss = [action + s for s in ("_CamFX", "_BodyFX") if action.startswith("Katana_") and action + s not in bpy.data.actions]
if miss:                                          # files without the moves6 effect layers (v08): load them in memory (nothing is saved)
    with bpy.data.libraries.load("C:/dev/Cyber/ArtSource/Anim/Katana/moves6/Moves6_anim_v05.blend", link=False) as (src_, dst_):
        dst_.actions = [m for m in miss if m in src_.actions]
for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX")):
    fa = bpy.data.actions.get(action + suf)
    if ob in bpy.data.objects and fa:
        bpy.data.objects[ob].animation_data.action = fa; bpy.data.objects[ob].animation_data.action_slot = fa.slots[0]
    elif ob in bpy.data.objects and bpy.data.objects[ob].animation_data:      # no layer for this action: rest values
        bpy.data.objects[ob].animation_data.action = None
        for k in ("CF_Glow", "CF_VentOpen"):
            if k in bpy.data.objects[ob].keys():
                bpy.data.objects[ob][k] = 0.0
        if ob != "FX_Cyber":
            bpy.data.objects[ob].matrix_basis = Matrix.Identity(4)
scn.render.resolution_percentage = 100
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = samples; scn.cycles.use_denoising = True
scn.view_settings.view_transform = "AgX"; scn.render.film_transparent = False
scn.render.use_persistent_data = True
cam_fp = bpy.data.objects["CAM_FP_Anim"]


def mk(name, lens):
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); scn.collection.objects.link(c); c.data.lens = lens; c.data.clip_start = 0.02
    return c


cam_fore = mk("C3_TmpCam_Fore", 40.0); cam_j = mk("C3_TmpCam_Joints", 50.0); cam_fa = mk("C7_TmpCam_FPArm", 20.7846 * 3.0); cam_h = mk("C7_TmpCam_Hand", 50.0)


def seg_world(bone, x, y, z):
    RBn = rig.data.bones; W = rig.pose.bones[bone].matrix @ RBn[bone].matrix_local.inverted()
    return rig.matrix_world @ (W @ (RBn["Forearm.R"].matrix_local @ Vector((x * 0.001, y * 0.001, z * 0.001))))


def place_fparm():
    """the game camera's own position, 3x zoom on the forearm / wrist (segment B y150 .. segment C y215)."""
    tgt = 0.5 * (seg_world("Mech_SleeveB", 0.0, 150.0, 0.0) + seg_world("Mech_SleeveC", 0.0, 215.0, 0.0))
    aim(cam_fa, cam_fp.matrix_world.translation.copy(), tgt, up=(cam_fp.matrix_world.to_3x3() @ Vector((0, 1, 0))))


def place_hand():
    """back of the hand (extensor tendons) and the wrist, following the hand."""
    Mh = rig.matrix_world @ rig.pose.bones["Hand.R"].matrix; ax = Mh.to_3x3().normalized()
    c = Mh @ Vector((0.0, 0.035, -0.012)); d = (ax @ Vector((0.25, -0.55, -0.80))).normalized()
    aim(cam_h, c + d * 0.22, c, up=(ax @ Vector((0, 1, 0))))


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


cam_w = mk("C9_TmpCam_Wrist", 50.0)


def place_wrist():
    """v09: wrist module / piston close-up carried by the elbow block A (no twist): the wrist section's rotation, the piston stroke and the
    link are seen against a still frame.  Aim forearm y 195, from A azimuth C9_WAZ (default 230 deg), C9_WDIST mm (default 360), 50 mm lens."""
    waz = float(os.environ.get("C9_WAZ", "230")); dist = float(os.environ.get("C9_WDIST", "360"))
    c = seg_world("Mech_SleeveA", 0.0, 195.0, 0.0); a = math.radians(waz)
    eye = seg_world("Mech_SleeveA", -math.sin(a) * dist, 195.0 - 0.25 * dist, -math.cos(a) * dist)
    ax = (seg_world("Mech_SleeveA", 0.0, 196.0, 0.0) - c).normalized(); f = (c - eye).normalized()
    aim(cam_w, eye, c, up=f.cross(ax))


CAMS = dict(fp=cam_fp, fore=cam_fore, joints=cam_j, fparm=cam_fa, hand=cam_h, wrist=cam_w)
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
        if v == "fparm":
            place_fparm()
        if v == "hand":
            place_hand()
        if v == "wrist":
            place_wrist()
        scn.camera = CAMS[v]
        p = os.path.join(outdir, v, "s%05d.png" % int(round(f * 100)))
        if os.path.exists(p):
            continue
        scn.render.filepath = p
        bpy.ops.render.render(write_still=True)
    print("C3R", action, "%.2f" % f, "%.0fs" % (time.time() - t0), flush=True)
print("C3R_DONE dirty=%s (nothing saved)" % bpy.data.is_dirty)
