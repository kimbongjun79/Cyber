"""Cycles renders of the throw (read-only, nothing saved).  Same look as the v08b renders: studio world (c8b_world), the file's SG lights,
AgX, CPU + denoise.
  blender -b --factory-startup --disable-autoexec Dagger_Throw_v01.blend --python dg_render.py -- OUTDIR VIEW RIGHT (F0 F1 STEP | list:f,f,.. x x) [SPP] [RES]
VIEW : fp (CAM_FP_Anim, game camera) | side (left side, both arms) | top (from above) | hand (close-up following the left hand)
RIGHT: idle  = right arm held on Combo3_Attack3 f0 (approved katana idle), FX frozen on that frame
       guard = right arm playing Katana_GuardHold from f0 with its own FX layers (loop f0-30)
Output OUTDIR/<view>_<right>/s<frame*100, 5 digits>.png"""
import sys, os, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "C:/dev/Cyber/ArtSource/Arms/CyberHand_v08b/tools")
import bpy
from mathutils import Vector, Matrix
from c8b_world import studio_world
from dg_common import pin_right, set_right, fset, look_at, RIGHT_IDLE

a = sys.argv[sys.argv.index("--") + 1:]
OUT, VIEW, RIGHT = os.path.abspath(a[0]), a[1], a[2]
FLIST = [float(x) for x in a[3][5:].split(",")] if a[3].startswith("list:") else None
F0, F1, STEP = (0.0, 0.0, 1.0) if FLIST else (float(a[3]), float(a[4]), float(a[5])); SPP = int(a[6]) if len(a) > 6 else 16
RES = a[7] if len(a) > 7 else "1280x720"
scn = bpy.context.scene
studio_world(scn)
for c in bpy.data.collections:
    if c.name in ("SG_Guides", "CA3_High", "CA2_High", "CA5_High", "CA6_High", "CA7_High", "CA8_High", "SG_QA_Cameras"):
        c.hide_render = True
for o in bpy.data.objects:
    if o.name in ("RArm_Mesh", "SG_Floor_Reference") or o.name.startswith("CA8_High") or o.type == "EMPTY":
        o.hide_render = True
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = SPP; scn.cycles.use_denoising = True
scn.view_settings.view_transform = "AgX"; scn.render.film_transparent = False; scn.render.use_persistent_data = True
scn.render.resolution_x, scn.render.resolution_y = [int(x) for x in RES.split("x")]; scn.render.resolution_percentage = 100
if RIGHT == "idle":
    pin_right(scn, *RIGHT_IDLE)
elif RIGHT in ("throw", "throwguard"):                     # v03: right arm plays its companion clip (no FX layers -> rest)
    set_right("Katana_ThrowLower" if RIGHT == "throw" else "Katana_ThrowLower_FromGuard", fx=True)
else:
    set_right("Katana_GuardHold", fx=True)
    bpy.data.actions["Katana_GuardHold"].frame_range  # loop handled by the action's cyclic range? keep frames 0-18 < 30
L = bpy.data.objects["LArm_Rig"]
if VIEW == "fp":
    cam = bpy.data.objects["CAM_FP_Anim"]
else:
    cam = bpy.data.objects.new("DG_" + VIEW, bpy.data.cameras.new("DG_" + VIEW)); scn.collection.objects.link(cam); cam.data.clip_start = 0.01
    if VIEW == "side":
        cam.data.lens = 35; look_at(cam, Vector((-1.20, 0.24, 1.42)), Vector((0.0, 0.24, 1.38)))
    elif VIEW == "top":
        cam.data.type = "ORTHO"; cam.data.ortho_scale = 1.45; look_at(cam, Vector((-0.08, 0.25, 3.2)), Vector((-0.08, 0.25, 1.3)), up=Vector((0, 1, 0)))
    elif VIEW == "hand":
        cam.data.lens = 50
scn.camera = cam
os.makedirs(os.path.join(OUT, "%s_%s" % (VIEW, RIGHT)), exist_ok=True)
FR = FLIST or [F0 + i * STEP for i in range(int(round((F1 - F0) / STEP)) + 1)]
n = len(FR)
for f in FR:
    fset(scn, f)
    if VIEW == "hand":
        h = L.matrix_world @ L.pose.bones["Hand.L"].matrix; c = h @ Vector((0, 0.06, 0))
        look_at(cam, c + Vector((-0.30, -0.25, 0.12)), c)
    scn.render.filepath = os.path.join(OUT, "%s_%s" % (VIEW, RIGHT), "s%05d.png" % int(round(f * 100)))
    bpy.ops.render.render(write_still=True)
print("DGRENDER_DONE", VIEW, RIGHT, n)
