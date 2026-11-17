"""Still renders for v03 sheets (read-only on the opened file; nothing is saved).  v03 copy of CyberHand_build/tools/cb_look.py with the
studio world of c6_world.py forced (so v02 and v03 files see the same reflections) and a finger-joint camera.
  blender -b --factory-startup --disable-autoexec <file.blend> --python tools/c6_look.py -- OUTDIR spec[,spec...] [samples] [res%]
spec = ACTION@FRAME@CAMERA  (CAMERA: FP, FPZOOM, QA_* camera, ORBIT<deg> (around the hand), ELBOW, FOREARM, JOINTS (ulnar-dorsal finger joints))"""
import sys, os, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Matrix
from c6_world import studio_world, arm_objects
args = sys.argv[sys.argv.index("--") + 1:]
out = os.path.abspath(args[0]); os.makedirs(out, exist_ok=True)
specs = args[1].split(",")
samples = int(args[2]) if len(args) > 2 else 12
pct = int(args[3]) if len(args) > 3 else 50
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
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = samples; scn.cycles.use_denoising = True
scn.view_settings.view_transform = "AgX"
scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = 1920, 1080, pct
cam_fp = bpy.data.objects["CAM_FP_Anim"]


def assign(an):
    a = bpy.data.actions[an]
    rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX")):
        fa = bpy.data.actions.get(an + suf)
        if fa and ob in bpy.data.objects:
            bpy.data.objects[ob].animation_data.action = fa
            bpy.data.objects[ob].animation_data.action_slot = fa.slots[0]


def tmp_cam(name, lens=50.0):
    c = bpy.data.objects.get(name) or bpy.data.objects.new(name, bpy.data.cameras.new(name))
    if c.name not in scn.collection.objects:
        scn.collection.objects.link(c)
    c.data.lens = lens; c.data.clip_start = 0.01; c.data.clip_end = 20
    return c


def look_at(cam, eye, target, up=Vector((0, 0, 1))):
    f = (target - eye).normalized()
    r = f.cross(up).normalized(); u = r.cross(f)
    cam.matrix_world = Matrix((r, u, -f)).transposed().to_4x4()
    cam.matrix_world.translation = eye



def seg_world(bone, x, y, z):
    """forearm-frame (Forearm.R rest, mm) point carried by a sleeve bone -> world."""
    RBn = rig.data.bones; W = rig.pose.bones[bone].matrix @ RBn[bone].matrix_local.inverted()
    return rig.matrix_world @ (W @ (RBn["Forearm.R"].matrix_local @ Vector((x * 0.001, y * 0.001, z * 0.001))))

for sp in specs:
    an, fr, cn = sp.split("@")
    assign(an)
    f = float(fr)
    scn.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
    bpy.context.view_layer.update()
    pbh = rig.pose.bones["Hand.R"]
    hand_c = rig.matrix_world @ (pbh.head + (pbh.tail - pbh.head) * 0.9)
    Mh = rig.matrix_world @ pbh.matrix
    if cn == "FP":
        cam = cam_fp
    elif cn == "FPZOOM":
        cam = tmp_cam("CB_FPZoom", 20.7846 * 2.6)
        cam.matrix_world = cam_fp.matrix_world.copy()
        look_at(cam, cam_fp.matrix_world.translation, hand_c, up=(cam_fp.matrix_world.to_3x3() @ Vector((0, 1, 0))))
    elif cn.startswith("FPARM"):                       # FPARM[<zoom>]: the game camera's own position, zoomed on the forearm / wrist (B y150 .. C y215)
        zoom = float(cn[5:]) if len(cn) > 5 else 3.0
        cam = tmp_cam("C6_FPArm", 20.7846 * zoom)
        tgt = 0.5 * (seg_world("Mech_SleeveB", 0.0, 150.0, 0.0) + seg_world("Mech_SleeveC", 0.0, 215.0, 0.0))
        look_at(cam, cam_fp.matrix_world.translation, tgt, up=(cam_fp.matrix_world.to_3x3() @ Vector((0, 1, 0))))
    elif cn.startswith("SEG"):                         # SEG<A|B|C><az>_<y mm>[_<dist mm>]: close view of a forearm segment from azimuth az (forearm frame)
        s_ = cn[3]; parts = cn[4:].split("_"); az = math.radians(float(parts[0])); yy = float(parts[1]); dist = float(parts[2]) if len(parts) > 2 else 170.0
        bn = {"A": "Mech_SleeveA", "B": "Mech_SleeveB", "C": "Mech_SleeveC"}[s_]
        c0 = seg_world(bn, 0.0, yy, 0.0); eye = seg_world(bn, -math.sin(az) * dist, yy - 0.35 * dist, -math.cos(az) * dist)
        cam = tmp_cam("C6_Seg", 50); look_at(cam, eye, c0, up=Vector((0, 0, 1)))
    elif cn.startswith("CLOSE"):                       # CLOSE<deg>[_<y mm>]: close orbit (0.22 m, 85 mm lens) around a point on the hand axis
        parts = cn[5:].split("_"); deg = float(parts[0]); yy = float(parts[1]) / 1000.0 if len(parts) > 1 else 0.07
        ax = Mh.to_3x3(); c0 = Mh @ Vector((0, yy, 0))
        d = (ax @ Vector((0, 0, -1))) * math.cos(math.radians(deg)) + (ax @ Vector((1, 0, 0))) * math.sin(math.radians(deg)) + ax @ Vector((0, -0.35, 0))
        cam = tmp_cam("C5_Close", 85)
        look_at(cam, c0 + d.normalized() * 0.22, c0, up=(ax @ Vector((0, 1, 0))))
    elif cn.startswith("WRIST"):                       # WRIST<deg>: close orbit around the wrist cuff (forearm y 215 mm)
        deg = float(cn[5:]); pbf = rig.pose.bones["Forearm.R"]; Mf = rig.matrix_world @ pbf.matrix; ax = Mf.to_3x3().normalized()
        c0 = Mf @ Vector((0, 0.215, 0))
        d = (ax @ Vector((1, 0, 0))) * math.cos(math.radians(deg)) + (ax @ Vector((0, 0, 1))) * math.sin(math.radians(deg)) + ax @ Vector((0, 0.25, 0))
        cam = tmp_cam("C5_Wrist", 85)
        look_at(cam, c0 + d.normalized() * 0.26, c0)
    elif cn.startswith("ORBIT"):
        deg = float(cn[5:]); ax = Mh.to_3x3()
        c0 = Mh @ Vector((0, 0.07, 0))
        d = (ax @ Vector((0, 0, -1))) * math.cos(math.radians(deg)) + (ax @ Vector((1, 0, 0))) * math.sin(math.radians(deg))
        cam = tmp_cam("CB_Orbit", 50)
        look_at(cam, c0 + d.normalized() * 0.55, c0, up=(ax @ Vector((0, 1, 0))))
    elif cn == "JOINTS":
        ax = Mh.to_3x3().normalized(); c0 = Mh @ Vector((-0.012, 0.10, 0.004))
        d = (ax @ Vector((-0.92, 0.20, -0.33))).normalized()
        cam = tmp_cam("C3_Joints", 50)
        look_at(cam, c0 + d * 0.24, c0, up=(ax @ Vector((0, 1, 0))))
    elif cn in ("ELBOW", "FOREARM"):
        pbf = rig.pose.bones["Forearm.R"]
        Mf = rig.matrix_world @ pbf.matrix
        c0 = Mf @ Vector((0, 0.03 if cn == "ELBOW" else 0.16, 0))
        side = (Mf.to_3x3() @ Vector((0, 0, 1))).normalized()
        cam = tmp_cam("CB_Fore", 50)
        look_at(cam, c0 + side * 0.5 + Vector((0, 0, 0.25)), c0)
    else:
        cam = bpy.data.objects[cn]
    scn.camera = cam
    scn.render.filepath = os.path.join(out, "%s_%s_%s.png" % (an.replace("Combo3_", ""), fr.replace(".", "p"), cn))
    bpy.ops.render.render(write_still=True)
    print("LOOK", scn.render.filepath, flush=True)
