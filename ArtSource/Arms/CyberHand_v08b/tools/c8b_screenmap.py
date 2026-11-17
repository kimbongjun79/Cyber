"""First-person screen map of an arm file (read-only, nothing saved): which part covers which pixel of the game camera, its depth and its
shading normal, plus the beauty frame, all at 1280x720 from CAM_FP_Anim.
  blender -b --factory-startup --disable-autoexec <CyberArm_v0X.blend> --python tools/c8b_screenmap.py -- OUTPREFIX ACTION FRAME [SPP]
writes OUTPREFIX_beauty.png (Cycles SPP, AgX, studio world, same as c8b_look / c8b_render_seq), OUTPREFIX_maps.npz
(obj: object slot, part: ca_part + 1 (0 = not an arm part), depth_mm: camera distance, nrm: camera-space shading normal, alpha) and
OUTPREFIX_meta.json (object slots, part names / bones from the file's evidence/build_log_v0*.json, camera position in the forearm frame).
Pass renders: emission-only material override, 1 sample, filter width 0.01 px (no edge blending), written as 32-bit EXR and read back."""
import sys, os, json, glob, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector, Matrix
from c8b_world import studio_world, arm_objects
args = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(args[0]); AN = args[1]; FR = float(args[2]); SPP = int(args[3]) if len(args) > 3 else 32
os.makedirs(os.path.dirname(OUT), exist_ok=True)
scn = bpy.context.scene; rig = bpy.data.objects["RArm_Rig"]
studio_world(scn)
for o in arm_objects():
    o.hide_render = False
if "RArm_Mesh" in bpy.data.objects:
    bpy.data.objects["RArm_Mesh"].hide_render = True
for c in bpy.data.collections:
    if c.name in ("SG_Guides", "CA3_High", "CA2_High", "CA5_High", "CA6_High", "CA7_High", "CA8_High"):
        c.hide_render = True
a = bpy.data.actions[AN]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
miss = [AN + s for s in ("_CamFX", "_BodyFX") if AN.startswith("Katana_") and AN + s not in bpy.data.actions]
if miss:                                          # files without the moves6 effect layers (v08): load them in memory (nothing is saved)
    with bpy.data.libraries.load("C:/dev/Cyber/ArtSource/Anim/Katana/moves6/Moves6_anim_v05.blend", link=False) as (src_, dst_):
        dst_.actions = [m for m in miss if m in src_.actions]
for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX")):
    fa = bpy.data.actions.get(AN + suf); o = bpy.data.objects.get(ob)
    if o is None or o.animation_data is None:
        continue
    o.animation_data.action = fa
    if fa:
        o.animation_data.action_slot = fa.slots[0]
    elif ob == "FX_Cyber":
        for k in ("CF_Glow", "CF_VentOpen"):
            if k in o.keys():
                o[k] = 0.0
    else:
        o.matrix_basis = o.matrix_basis.Identity(4)
scn.frame_set(int(math.floor(FR)), subframe=FR - math.floor(FR))
cam = bpy.data.objects["CAM_FP_Anim"]; scn.camera = cam
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"
scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = 1280, 720, 100
scn.view_settings.view_transform = "AgX"
# ---- beauty (same settings as the look / sequence renders)
scn.cycles.samples = SPP; scn.cycles.use_denoising = True
scn.render.image_settings.file_format = "PNG"; scn.render.image_settings.color_depth = "8"
scn.render.filepath = OUT + "_beauty.png"; bpy.ops.render.render(write_still=True)
# ---- pass renders
vis = [o for o in scn.objects if o.type == "MESH" and not o.hide_render and all(not c.hide_render for c in o.users_collection)]
slots = {}
for i, o in enumerate(sorted(vis, key=lambda o: o.name)):
    o.pass_index = i + 1; slots[o.name] = i + 1
    me = o.data
    if "ca_part" in me.attributes and "ca_part_f" not in me.attributes:
        src = np.empty(len(me.polygons), np.int32); me.attributes["ca_part"].data.foreach_get("value", src)
        at = me.attributes.new("ca_part_f", "FLOAT", "FACE"); at.data.foreach_set("value", (src + 1).astype(np.float32))


def emit_mat(name, build):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); em.inputs[1].default_value = 1.0
    nt.links.new(em.outputs[0], out.inputs["Surface"]); build(nt, em.inputs[0]); return m


def b_id(nt, sock):
    oi = nt.nodes.new("ShaderNodeObjectInfo"); at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_type = "GEOMETRY"; at.attribute_name = "ca_part_f"
    cd = nt.nodes.new("ShaderNodeCameraData"); cmb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(oi.outputs["Object Index"], cmb.inputs[0]); nt.links.new(at.outputs["Fac"], cmb.inputs[1]); nt.links.new(cd.outputs["View Distance"], cmb.inputs[2])
    nt.links.new(cmb.outputs[0], sock)


def b_nrm(nt, sock):
    g = nt.nodes.new("ShaderNodeNewGeometry"); vt = nt.nodes.new("ShaderNodeVectorTransform"); vt.vector_type = "NORMAL"
    vt.convert_from = "WORLD"; vt.convert_to = "CAMERA"; nt.links.new(g.outputs["Normal"], vt.inputs[0]); nt.links.new(vt.outputs[0], sock)


scn.cycles.samples = 1; scn.cycles.use_denoising = False; scn.cycles.filter_width = 0.01; scn.render.film_transparent = True
scn.render.image_settings.file_format = "OPEN_EXR"; scn.render.image_settings.color_depth = "32"; scn.render.image_settings.exr_codec = "ZIP"
vl = bpy.context.view_layer; arrs = {}
for key, fn in (("id", b_id), ("nrm", b_nrm)):
    vl.material_override = emit_mat("SM_" + key, fn)
    p = OUT + "_%s.exr" % key; scn.render.filepath = p; bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(p); img.colorspace_settings.name = "Non-Color"
    A = np.empty(img.size[0] * img.size[1] * 4, np.float32); img.pixels.foreach_get(A); A = A.reshape(img.size[1], img.size[0], 4)[::-1]
    arrs[key] = A; bpy.data.images.remove(img); os.remove(p)
vl.material_override = None
I = arrs["id"]; alpha = I[..., 3] > 0.5
np.savez_compressed(OUT + "_maps.npz", obj=np.where(alpha, np.rint(I[..., 0]), 0).astype(np.int16), part=np.where(alpha, np.rint(I[..., 1]), 0).astype(np.int16),
                    depth_mm=np.where(alpha, I[..., 2] * 1000.0, 0).astype(np.float32), nrm=arrs["nrm"][..., :3].astype(np.float32), alpha=alpha)
# ---- meta: part names / bones, camera in the forearm frame (per sleeve bone) -> azimuth of the camera about the forearm axis
bl = glob.glob(os.path.join(os.path.dirname(bpy.data.filepath), "evidence", "build_log_v0*.json"))
L = json.load(open(bl[0])) if bl else {}
names = L.get("part_names", []); bones = {n: L["parts"][n]["bone"] for n in names if n in L.get("parts", {})}
zones = {n: L["parts"][n].get("zone") for n in names if n in L.get("parts", {})}
RB = rig.data.bones; Mw = rig.matrix_world; cw = cam.matrix_world.translation
TFA = RB["Forearm.R"].matrix_local; camaz = {}
for b in ("Mech_SleeveA", "Mech_SleeveB", "Mech_SleeveC", "Hand.R"):
    W = rig.pose.bones[b].matrix @ RB[b].matrix_local.inverted()
    pt = TFA.inverted() @ (W.inverted() @ (Mw.inverted() @ cw)); P = np.array(pt[:]) / 0.001
    camaz[b] = {"cam_tf_mm": P.round(1).tolist(), "roll_facing_cam_deg": round(math.degrees(math.atan2(-P[0], -P[2])) % 360, 1)}
meta = {"file": bpy.data.filepath, "action": AN, "frame": FR, "res": [1280, 720], "slots": slots, "part_names": names, "part_bones": bones, "part_zones": zones,
        "camera_in_forearm_frame": camaz, "build_log": bl[0] if bl else None, "lens_mm": cam.data.lens, "sensor_mm": cam.data.sensor_width}
json.dump(meta, open(OUT + "_meta.json", "w"), indent=1)
print("C6MAP", OUT, json.dumps(camaz), flush=True)
