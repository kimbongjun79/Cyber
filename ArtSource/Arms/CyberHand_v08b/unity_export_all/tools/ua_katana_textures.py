"""Katana textures for URP Lit (read-only on the opened file; nothing is saved).
  blender -b --factory-startup --disable-autoexec CyberArm_v08b_allmotions.blend --python tools/ua_katana_textures.py -- OUTDIR/textures
1. Emission mask: in the Blender material the katana glow is not a texture - two thin bands chosen by the katana's object-space Z
   (0.0466-0.0490 m and -0.1815 - -0.1790 m) get the colour (0, 0.85, 0.72) linear, strength = CF_GlowBase*1.5 + CF_Glow*6 (driver).
   The bands are baked here (Cycles, EMIT pass, strength 1, UV0) into Katana_Cyber_v01_EmissionMask_2K.png (sRGB, colour x 1).
2. URP maps from the packed ORM texture (R occlusion, G roughness, B metallic):
   Katana_Cyber_v01_MetallicSmoothness_4K.png (R = metallic, G = B = 0, A = 1 - roughness) and Katana_Cyber_v01_Occlusion_4K.png (grey = R)."""
import bpy, sys, os
import numpy as np
OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1]); os.makedirs(OUT, exist_ok=True)
scn = bpy.context.scene; kat = bpy.data.objects["Katana_Cyber_v01"]; m = kat.material_slots[0].material; nt = m.node_tree
# ---- 1. emission mask bake
if nt.animation_data:
    for f in list(nt.animation_data.drivers):
        if "KG_Glow" in f.data_path:
            nt.driver_remove(f.data_path, f.array_index)
nt.nodes["KG_Glow"].outputs[0].default_value = 1.0
img = bpy.data.images.new("Katana_Cyber_v01_EmissionMask_2K", 2048, 2048, alpha=False, float_buffer=False)
img.colorspace_settings.name = "sRGB"
tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img
for n in nt.nodes:
    n.select = False
tn.select = True; nt.nodes.active = tn
for o in bpy.context.view_layer.objects:
    o.select_set(False)
kat.hide_render = False; kat.hide_set(False); kat.select_set(True); bpy.context.view_layer.objects.active = kat
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = 1
scn.render.bake.margin = 8; scn.render.bake.use_clear = True
bpy.ops.object.bake(type="EMIT")
p = os.path.join(OUT, img.name + ".png"); img.filepath_raw = p; img.file_format = "PNG"; img.save()
px = np.array(img.pixels[:]).reshape(-1, 4)
print("KTEX emission", p, "lit texels", int((px[:, :3].max(1) > 0.05).sum()), "max", px[:, :3].max(0).round(3).tolist(), flush=True)
# ---- 2. ORM -> URP maps
orm = bpy.data.images["Katana_Cyber_v01_ORM_4K"]
w, h = orm.size; a = np.array(orm.pixels[:], dtype=np.float32).reshape(h, w, 4)
ms = np.zeros_like(a); ms[..., 0] = a[..., 2]; ms[..., 3] = 1.0 - a[..., 1]
oc = np.ones_like(a); oc[..., 0] = oc[..., 1] = oc[..., 2] = a[..., 0]
for name, arr in (("Katana_Cyber_v01_MetallicSmoothness_4K", ms), ("Katana_Cyber_v01_Occlusion_4K", oc)):
    im = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False); im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(arr.ravel()); q = os.path.join(OUT, name + ".png"); im.filepath_raw = q; im.file_format = "PNG"; im.save()
    print("KTEX", name, q, flush=True)
print("KTEX_DONE")
