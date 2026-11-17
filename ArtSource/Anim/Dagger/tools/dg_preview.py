"""Quick Workbench previews of the throw (read-only).  For each frame: FP with the right arm idle, FP with the right arm in guard, left side,
top.  Output OUTDIR/<view>/p<frame*100>.png and a contact sheet OUTDIR/sheet.png
  blender -b --factory-startup --disable-autoexec FILE.blend --python dg_preview.py -- OUTDIR F0,F1,...  [W]"""
import sys, os, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Matrix
from dg_common import pin_right, fset, look_at, RIGHT_IDLE, RIGHT_GUARD

a = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(a[0]); FR = [float(x) for x in a[1].split(",")]; WID = int(a[2]) if len(a) > 2 else 640
scn = bpy.context.scene
scn.render.engine = "BLENDER_WORKBENCH"; scn.display.shading.light = "STUDIO"; scn.display.shading.color_type = "MATERIAL"
scn.display.shading.show_shadows = False; scn.display.shading.show_cavity = True
scn.render.resolution_x, scn.render.resolution_y = WID, WID * 9 // 16; scn.render.resolution_percentage = 100
for c in bpy.data.collections:
    if c.name in ("SG_Guides", "CA8_High", "Dagger_VARCO_High"):
        c.hide_render = True
for o in bpy.data.objects:
    if o.name in ("RArm_Mesh",) or o.name.startswith("CA8_High") or o.name == "SG_Floor_Reference":
        o.hide_render = True
side = bpy.data.objects.new("DGP_Side", bpy.data.cameras.new("DGP_Side")); scn.collection.objects.link(side)
side.data.type = "ORTHO"; side.data.ortho_scale = 1.5
look_at(side, Vector((-2.5, 0.22, 1.35)), Vector((0.0, 0.22, 1.35)))
top = bpy.data.objects.new("DGP_Top", bpy.data.cameras.new("DGP_Top")); scn.collection.objects.link(top)
top.data.type = "ORTHO"; top.data.ortho_scale = 1.5
look_at(top, Vector((-0.1, 0.25, 3.5)), Vector((-0.1, 0.25, 1.3)), up=Vector((0, 1, 0)))
fp = bpy.data.objects["CAM_FP_Anim"]
for v in ("fp_idle", "fp_guard", "side", "top"):
    os.makedirs(os.path.join(OUT, v), exist_ok=True)
for v, (an, f0), cam in (("fp_idle", RIGHT_IDLE, fp), ("fp_guard", RIGHT_GUARD, fp), ("side", RIGHT_GUARD, side), ("top", RIGHT_GUARD, top)):
    pin_right(scn, an, f0); scn.camera = cam
    for f in FR:
        fset(scn, f)
        scn.render.filepath = os.path.join(OUT, v, "p%05d.png" % int(round(f * 100)))
        bpy.ops.render.render(write_still=True)
print("DGPREV_DONE")
