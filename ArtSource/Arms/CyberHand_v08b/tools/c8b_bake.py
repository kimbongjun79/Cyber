"""Normal map for the CyberArm_v03 game meshes: the VARCO high meshes (CA8_High_*, same placement) are baked onto the decimated game
meshes (selected to active, rest pose), one shared 4096 atlas + 2048 copy, wired into the three chrome materials (and teal).
Nothing else is textured: colour / metal / roughness stay procedural constants per material.
  blender -b --factory-startup --disable-autoexec CyberArm_v03.blend --python tools/c8b_bake.py -- [RES]"""
import bpy, sys, os, json, time
import numpy as np
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RES = int(args[0]) if args else 4096
scn = bpy.context.scene; rig = bpy.data.objects["RArm_Rig"]
ROOT = os.path.dirname(bpy.data.filepath); TEX = os.path.join(ROOT, "textures"); os.makedirs(TEX, exist_ok=True)
lows = [o for o in bpy.data.collections["CA_CyberArm"].objects if o.type == "MESH"]
HC = bpy.data.collections["CA8_High"]
MATS = [m for m in bpy.data.materials if m.name.startswith("M_CA8_")]
LOG = {"res": RES, "objects": {}}
rig.data.pose_position = "REST"
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = 4; scn.cycles.use_denoising = False
bk = scn.render.bake; bk.margin = 8; bk.margin_type = "EXTEND"
img = bpy.data.images.get("CA8_Normal_%d" % RES)
if img:
    bpy.data.images.remove(img)
img = bpy.data.images.new("CA8_Normal_%d" % RES, RES, RES, alpha=False, float_buffer=False)
img.colorspace_settings.name = "Non-Color"; img.generated_color = (0.5, 0.5, 1.0, 1.0)
for m in MATS:
    nt = m.node_tree
    n = nt.nodes.get("BAKE_TARGET") or nt.nodes.new("ShaderNodeTexImage"); n.name = "BAKE_TARGET"; n.image = img
    for x in nt.nodes:
        x.select = False
    n.select = True; nt.nodes.active = n
HC.hide_render = False
t0 = time.time()
for lo in lows:
    hi = bpy.data.objects[lo.name.replace("CA8_", "CA8_High_")]
    for o in list(bpy.context.selected_objects):
        o.select_set(False)
    hi.hide_set(False); hi.hide_render = False; lo.hide_set(False)
    hi.select_set(True); lo.select_set(True); bpy.context.view_layer.objects.active = lo
    bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", normal_r="POS_X", normal_g="POS_Y", normal_b="POS_Z", use_selected_to_active=True,
                        cage_extrusion=0.0015, max_ray_distance=0.008, use_clear=False, margin=8)
    LOG["objects"][lo.name] = {"high": hi.name, "high_tris": len(hi.data.polygons), "low_tris": len(lo.data.polygons), "sec": round(time.time() - t0, 1)}
    print("C3BAKE", lo.name, "%.0fs" % (time.time() - t0), flush=True)
    hi.hide_set(True)
HC.hide_render = True
p4 = os.path.join(TEX, img.name + ".png"); img.filepath_raw = p4; img.file_format = "PNG"; img.save()
g = img.copy(); g.name = "CA8_Normal_2048"; g.scale(2048, 2048); p2 = os.path.join(TEX, g.name + ".png"); g.filepath_raw = p2; g.file_format = "PNG"; g.save()
a = np.empty(RES * RES * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(-1, 4)
LOG["flat_fraction"] = float((np.abs(a[:, :3] - np.array([0.5, 0.5, 1.0])).max(1) < 0.01).mean())
# wire: normal map in every material (teal included); the baked image now reads its PNG
bpy.data.images.remove(g)
img.filepath = bpy.path.relpath(p4); img.source = "FILE"; img.reload(); img.colorspace_settings.name = "Non-Color"; nimg = img
for m in MATS:
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["BAKE_TARGET"])
    for k in ("T_Normal", "NormalMap", "UV"):
        if k in nt.nodes:
            nt.nodes.remove(nt.nodes[k])
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.name = "UV"; uv.uv_map = "UVMap"
    t = nt.nodes.new("ShaderNodeTexImage"); t.name = "T_Normal"; t.image = nimg
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.name = "NormalMap"; nm.uv_map = "UVMap"
    nt.links.new(uv.outputs[0], t.inputs["Vector"]); nt.links.new(t.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs[0], nt.nodes["BSDF"].inputs["Normal"])
LOG["image_name"] = nimg.name
rig.data.pose_position = "POSE"
LOG["files"] = [os.path.basename(p4), os.path.basename(p2)]
json.dump(LOG, open(os.path.join(ROOT, "evidence", "bake_log_v08b.json"), "w"), indent=1)
bpy.ops.wm.save_mainfile(compress=True)
print("C3_BAKE_DONE", json.dumps(LOG)[:600])
