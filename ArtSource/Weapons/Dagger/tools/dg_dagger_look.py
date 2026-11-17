"""Look renders of a cleaned dagger file (read-only, nothing saved).  Cycles, studio world of the arm reports (c8b_world).
  blender -b --factory-startup --python dg_dagger_look.py -- FILE.blend OUTDIR TAG [high|low|wire] [SAMPLES]
Views (dagger local: tip +Y, crossguard / edges in Y-Z, blade flat normal X):
  side_a (from +X), side_b (from -X), edge (from +Z), q34, grip (handle close-up from +X / below), tip (blade tip close-up)."""
import sys, os, math
import bpy
from mathutils import Vector, Matrix

a = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT, TAG = os.path.abspath(a[0]), os.path.abspath(a[1]), a[2]
MODE = a[3] if len(a) > 3 else "low"; SPP = int(a[4]) if len(a) > 4 else 32
sys.path.insert(0, "C:/dev/Cyber/ArtSource/Arms/CyberHand_v08b/tools")
sys.dont_write_bytecode = True
from c8b_world import studio_world
os.makedirs(OUT, exist_ok=True)
scn = bpy.context.scene
lo = bpy.data.objects["Dagger_v01"]; hi = bpy.data.objects["Dagger_High"]
for c in bpy.data.collections:
    c.hide_render = False
tgt = hi if MODE == "high" else lo
for o in (lo, hi):
    o.hide_render = o is not tgt; o.hide_set(o is not tgt)
if MODE == "wire":
    w = lo.modifiers.new("wire", "WIREFRAME"); w.thickness = 0.00018; w.use_replace = False; w.use_even_offset = False
    wm = bpy.data.materials.new("WIRE"); wm.use_nodes = True
    bs = next(n for n in wm.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); bs.inputs["Base Color"].default_value = (1.0, 0.55, 0.05, 1)
    bs.inputs["Emission Color"].default_value = (1.0, 0.45, 0.0, 1); bs.inputs["Emission Strength"].default_value = 1.5
    lo.data.materials.append(wm); w.material_offset = len(lo.data.materials) - 1
studio_world(scn)
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = SPP; scn.cycles.use_denoising = True
scn.view_settings.view_transform = "AgX"; scn.render.resolution_x, scn.render.resolution_y = 1600, 640
for nm, loc, e, s in (("K", (0.5, 0.1, 0.6), 7, 0.6), ("F", (-0.6, -0.1, 0.2), 2.5, 0.8), ("Rm", (0.1, 0.5, -0.4), 4, 0.4)):
    L = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "AREA")); L.data.energy = e; L.data.size = s
    L.location = Vector(loc); scn.collection.objects.link(L)
    L.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); scn.collection.objects.link(cam); scn.camera = cam
cam.data.clip_start = 0.005



def shoot(name, eye, look, right, ortho=None, lens=50):
    f = (look - eye).normalized(); r = right.normalized(); r = (r - f * r.dot(f)).normalized(); u = r.cross(f)
    cam.matrix_world = Matrix((r, u, -f)).transposed().to_4x4(); cam.matrix_world.translation = eye
    if ortho:
        cam.data.type = "ORTHO"; cam.data.ortho_scale = ortho
    else:
        cam.data.type = "PERSP"; cam.data.lens = lens
    scn.render.filepath = os.path.join(OUT, "%s_%s.png" % (TAG, name)); bpy.ops.render.render(write_still=True)


bb = [tgt.matrix_world @ Vector(c) for c in tgt.bound_box]
mid = sum(bb, Vector()) / 8                                   # bbox centre of the rendered mesh
shoot("side_a", mid + Vector((0.6, 0, 0)), mid, Vector((0, 1, 0)), ortho=0.30)
shoot("side_b", mid + Vector((-0.6, 0, 0)), mid, Vector((0, 1, 0)), ortho=0.30)
shoot("edge", mid + Vector((0, 0, 0.6)), mid, Vector((0, 1, 0)), ortho=0.30)
shoot("q34", mid + Vector((0.32, -0.12, 0.22)), mid, Vector((0, 1, 0)), lens=60)
shoot("grip", Vector((0.16, -0.01, -0.10)), Vector((0, 0.0, -0.005)), Vector((0, 1, 0)), lens=70)
shoot("tip", Vector((0.10, 0.20, 0.06)), Vector((0, 0.17, 0)), Vector((0, 1, 0)), lens=70)
print("LOOK_DONE", TAG)
