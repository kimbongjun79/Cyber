"""VARCO dagger GLB -> game dagger (new file; the raw GLB is only read).
  blender -b --factory-startup --python dg_dagger_clean.py -- RAW.glb OUT.blend OUT.glb LOG.json [LENGTH_M] [TRIS]

Steps
 1. import; merge split vertices (glTF splits at UV seams); principal axis -> +Y with the tip at +Y (tip = thinner end), blade flat normal -> X,
    crossguard / edges in the Y-Z plane; uniform scale to LENGTH_M (default 0.28 m).
 2. origin = grip point: on the long axis, half way between the back face of the crossguard (widest slice in Z) and the pommel end.
 3. low = copy of high, Decimate (collapse) to <= TRIS triangles (default 4,800), smooth shading with sharp edges > 35 deg, new UV unwrap.
 4. bake high -> low (Cycles, selected to active): base colour, ORM, tangent normal (2048).  Emission mask = blue pixels of the baked base
    colour (hue 200-235 deg, saturation > 0.45, value > 0.30) -> emission colour #2F7BFF (linear 0.028, 0.198, 1.0).
 5. material M_Dagger_v01 (metallic workflow) and GLB export (+Y up conversion by the exporter; Blender -Z forward / Y up like the arm FBX)."""
import sys, os, json, math, colorsys
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

a = sys.argv[sys.argv.index("--") + 1:]
RAW, OUTB, OUTG, LOGP = [os.path.abspath(x) for x in a[:4]]
LEN = float(a[4]) if len(a) > 4 else 0.28
TRIS = int(a[5]) if len(a) > 5 else 4800
TEX = 2048
TEXDIR = os.path.join(os.path.dirname(OUTB), "textures"); os.makedirs(TEXDIR, exist_ok=True)
LOG = {"raw": os.path.basename(RAW), "length_m": LEN, "tris_target": TRIS}
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=RAW)
hi = next(o for o in scn.objects if o.type == "MESH"); hi.name = "Dagger_High"; hi.data.name = "Dagger_High"
for o in list(scn.objects):
    if o != hi and o.type != "MESH" and not o.children:
        bpy.data.objects.remove(o)
mw = hi.matrix_world.copy(); hi.parent = None; hi.matrix_world = mw
hi.data.transform(hi.matrix_world); hi.matrix_world = Matrix.Identity(4)
LOG["raw_tris"] = sum(len(p.vertices) - 2 for p in hi.data.polygons); LOG["raw_verts"] = len(hi.data.vertices)

# ---- 1. merge + orient + scale
bm = bmesh.new(); bm.from_mesh(hi.data)
n0 = len(bm.verts); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); LOG["merged_verts"] = n0 - len(bm.verts)
bm.to_mesh(hi.data); bm.free()
for _a in [x.name for x in hi.data.attributes if x.name == "custom_normal"]:   # drop imported custom normals (recomputed below)
    hi.data.attributes.remove(hi.data.attributes[_a])
P = np.array([v.co[:] for v in hi.data.vertices]); c = P.mean(0)
w, V = np.linalg.eigh((P - c).T @ (P - c))
ax = V[:, 2]; mid = V[:, 1]; thin = V[:, 0]                     # long axis, crossguard/edge axis, blade-flat normal
t = (P - c) @ ax
# tip = end whose last 10 % has the smaller cross section
lo_, hi_ = t.min(), t.max(); L0 = hi_ - lo_
end_hi = P[t > hi_ - 0.1 * L0]; end_lo = P[t < lo_ + 0.1 * L0]
spread = lambda Q: np.ptp((Q - c) @ mid) + np.ptp((Q - c) @ thin)
if spread(end_hi) > spread(end_lo):
    ax = -ax
Y = Vector(ax.tolist()).normalized(); Z = Vector(mid.tolist()); Z = (Z - Y * Z.dot(Y)).normalized(); X = Y.cross(Z)
Rm = Matrix((X, Y, Z))                                          # rows: world -> (x along X, y along Y, z along Z)
t = (P - c) @ ax; sc = LEN / (t.max() - t.min())
M = Matrix.Scale(sc, 4) @ Rm.to_4x4() @ Matrix.Translation(-Vector(c.tolist()))
hi.data.transform(M)
P = np.array([v.co[:] for v in hi.data.vertices])
# ---- 2. grip point
ys = P[:, 1]; y0, y1 = ys.min(), ys.max()
bins = np.linspace(y0, y1, 141); hz = []
for i in range(140):
    s = P[(ys >= bins[i]) & (ys < bins[i + 1])]
    hz.append(np.ptp(s[:, 2]) if len(s) > 2 else 0.0)
hz = np.array(hz); yc = 0.5 * (bins[:-1] + bins[1:])
guard_i = int(np.argmax(hz)); guard_y = yc[guard_i]
# back face of the crossguard: first bin behind the guard whose height falls below 60 % of the guard height
back = guard_i
while back > 0 and hz[back] > 0.6 * hz[guard_i]:
    back -= 1
guard_back_y = bins[back + 1]
grip_y = 0.5 * (guard_back_y + y0)
sec = P[(ys > grip_y - 0.01) & (ys < grip_y + 0.01)]
grip = Vector((0.5 * (sec[:, 0].min() + sec[:, 0].max()), grip_y, 0.5 * (sec[:, 2].min() + sec[:, 2].max())))
hi.data.transform(Matrix.Translation(-grip))
P = np.array([v.co[:] for v in hi.data.vertices])
LOG.update(scale_from_raw=sc, guard_y_from_grip=float(guard_y - grip_y), guard_back_y_from_grip=float(guard_back_y - grip_y),
           pommel_y_from_grip=float(P[:, 1].min()), tip_y_from_grip=float(P[:, 1].max()),
           dims_m=[float(np.ptp(P[:, i])) for i in range(3)], guard_height_m=float(hz[guard_i]),
           grip_section_mm=[float(np.ptp(sec[:, 0]) * 1000), float(np.ptp(sec[:, 2]) * 1000)],
           profile_y_hz=[[float(yc[i] - grip_y), float(hz[i])] for i in range(0, 140, 4)])
# ---- 3. low
lo = hi.copy(); lo.data = hi.data.copy(); lo.name = "Dagger_v01"; lo.data.name = "Dagger_v01"; scn.collection.objects.link(lo)
for m in list(lo.data.materials):
    pass
lo.data.materials.clear()
dm = lo.modifiers.new("dec", "DECIMATE"); dm.decimate_type = "COLLAPSE"; dm.use_collapse_triangulate = True
dm.ratio = TRIS / LOG["raw_tris"]
bpy.context.view_layer.objects.active = lo
for _ in range(6):
    dg = bpy.context.evaluated_depsgraph_get(); me = lo.evaluated_get(dg).to_mesh(); n = len(me.polygons); lo.evaluated_get(dg).to_mesh_clear()
    if n <= TRIS:
        break
    dm.ratio *= 0.97 * TRIS / n
bpy.ops.object.modifier_apply(modifier="dec")
me = lo.data
bm = bmesh.new(); bm.from_mesh(me)
for e in bm.edges:
    if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(35):
        e.smooth = False
    else:
        e.smooth = True
for f in bm.faces:
    f.smooth = True
bm.to_mesh(me); bm.free()
for uv in list(me.uv_layers):
    me.uv_layers.remove(uv)
me.uv_layers.new(name="UVMap")
bpy.ops.object.select_all(action="DESELECT"); lo.select_set(True); bpy.context.view_layer.objects.active = lo
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0, scale_to_bounds=False)
bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
bpy.ops.object.mode_set(mode="OBJECT")
LOG["low_tris"] = sum(len(p.vertices) - 2 for p in me.polygons); LOG["low_verts"] = len(me.vertices)
# shape deviation low vs high (closest point distance from high verts to low surface)
from mathutils.bvhtree import BVHTree
bl = BVHTree.FromObject(lo, bpy.context.evaluated_depsgraph_get())
dev = []
for v in hi.data.vertices[::3] if False else list(hi.data.vertices)[::3]:
    loc, nrm, idx, d = bl.find_nearest(v.co); dev.append(d)
dev = np.array(dev); LOG["hausdorff_high_to_low_mm"] = {"max": float(dev.max() * 1000), "p99": float(np.percentile(dev, 99) * 1000), "mean": float(dev.mean() * 1000)}

# ---- 4. bake
hm = hi.data.materials[0]; nt = hm.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); outn = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")


def src_socket(inp):
    return inp.links[0].from_socket if inp.is_linked else None


base_s = src_socket(bsdf.inputs["Base Color"])
rough_s = src_socket(bsdf.inputs["Roughness"]); metal_s = src_socket(bsdf.inputs["Metallic"])
LOG["high_material"] = {"base": base_s.node.name if base_s else None, "rough": rough_s and (rough_s.node.name, rough_s.name),
                        "metal": metal_s and (metal_s.node.name, metal_s.name), "nodes": [(n.type, n.name, getattr(getattr(n, "image", None), "name", None)) for n in nt.nodes]}
orm_img = None
for n in nt.nodes:                                   # the image feeding roughness / metallic through a Separate Color node
    if n.type == "TEX_IMAGE" and any(l.to_node.type in ("SEPARATE_COLOR", "SEPRGB", "SEPARATE_RGB") for l in n.outputs[0].links):
        orm_img = n
emit = nt.nodes.new("ShaderNodeEmission")
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = 4
bk = scn.render.bake; bk.use_selected_to_active = True; bk.cage_extrusion = 0.0015; bk.max_ray_distance = 0.004; bk.margin = 8
lm = bpy.data.materials.new("M_Dagger_v01"); lm.use_nodes = True; lo.data.materials.append(lm)
lt = lm.node_tree; tn = lt.nodes.new("ShaderNodeTexImage")


def bake(kind, name, colorspace, socket=None):
    img = bpy.data.images.new(name, TEX, TEX, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    tn.image = img; lt.nodes.active = tn
    for l in list(outn.inputs["Surface"].links):
        nt.links.remove(l)
    if kind == "EMIT":
        nt.links.new(socket, emit.inputs["Color"]); nt.links.new(emit.outputs[0], outn.inputs["Surface"])
    else:
        nt.links.new(bsdf.outputs[0], outn.inputs["Surface"])
    bpy.ops.object.select_all(action="DESELECT"); hi.select_set(True); lo.select_set(True); bpy.context.view_layer.objects.active = lo
    bpy.ops.object.bake(type=kind, normal_space="TANGENT", use_clear=True, margin=8)
    img.filepath_raw = os.path.join(TEXDIR, name + ".png"); img.file_format = "PNG"; img.save()
    return img


img_base = bake("EMIT", "T_Dagger_v01_BaseColor", "sRGB", base_s)
img_orm = bake("EMIT", "T_Dagger_v01_ORM", "Non-Color", orm_img.outputs[0]) if orm_img else None
img_nrm = bake("NORMAL", "T_Dagger_v01_Normal", "Non-Color")
nt.links.new(bsdf.outputs[0], outn.inputs["Surface"])
# emission mask
px = np.array(img_base.pixels[:]).reshape(TEX, TEX, 4)[:, :, :3]
hsv = np.array([colorsys.rgb_to_hsv(*p) for p in px.reshape(-1, 3)[:: 1]]).reshape(TEX, TEX, 3) if False else None
r, g, b = px[..., 0], px[..., 1], px[..., 2]
mx = px.max(-1); mn = px.min(-1); sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
hue = np.zeros_like(mx)
d = np.maximum(mx - mn, 1e-6)
hue = np.where(mx == b, (4.0 + (r - g) / d) / 6.0, hue)
hue = np.where(mx == g, (2.0 + (b - r) / d) / 6.0, hue)
hue = np.where(mx == r, ((g - b) / d % 6) / 6.0, hue)
mask = ((hue * 360 > 200) & (hue * 360 < 235) & (sat > 0.45) & (mx > 0.30)).astype(np.float32)
LOG["emission_mask_texels"] = int(mask.sum()); LOG["emission_mask_fraction_of_texture"] = float(mask.mean())
em = np.zeros((TEX, TEX, 4), np.float32); em[..., 3] = 1.0
# emission colour in sRGB for the PNG (#2F7BFF), mask as coverage
em[..., 0] = mask * (0x2F / 255.0); em[..., 1] = mask * (0x7B / 255.0); em[..., 2] = mask * 1.0
img_em = bpy.data.images.new("T_Dagger_v01_Emission", TEX, TEX, alpha=False); img_em.colorspace_settings.name = "sRGB"
img_em.pixels[:] = em.ravel(); img_em.filepath_raw = os.path.join(TEXDIR, "T_Dagger_v01_Emission.png"); img_em.file_format = "PNG"; img_em.save()

# ---- 5. low material
lt.nodes.clear()
o_ = lt.nodes.new("ShaderNodeOutputMaterial"); p_ = lt.nodes.new("ShaderNodeBsdfPrincipled")
lt.links.new(p_.outputs[0], o_.inputs[0])
tb = lt.nodes.new("ShaderNodeTexImage"); tb.image = img_base; lt.links.new(tb.outputs[0], p_.inputs["Base Color"])
if img_orm:
    to = lt.nodes.new("ShaderNodeTexImage"); to.image = img_orm; sp = lt.nodes.new("ShaderNodeSeparateColor")
    lt.links.new(to.outputs[0], sp.inputs[0]); lt.links.new(sp.outputs[1], p_.inputs["Roughness"]); lt.links.new(sp.outputs[2], p_.inputs["Metallic"])
tnr = lt.nodes.new("ShaderNodeTexImage"); tnr.image = img_nrm; nm_ = lt.nodes.new("ShaderNodeNormalMap")
lt.links.new(tnr.outputs[0], nm_.inputs["Color"]); lt.links.new(nm_.outputs[0], p_.inputs["Normal"])
te = lt.nodes.new("ShaderNodeTexImage"); te.image = img_em; lt.links.new(te.outputs[0], p_.inputs["Emission Color"])
p_.inputs["Emission Strength"].default_value = 2.5
# ---- stats, save, export
hi.hide_render = True; hi.hide_set(True)
col_hi = bpy.data.collections.new("Dagger_VARCO_High"); scn.collection.children.link(col_hi)
for cc in list(hi.users_collection):
    cc.objects.unlink(hi)
col_hi.objects.link(hi); col_hi.hide_render = True
for o in list(scn.objects):
    if o.type not in ("MESH",):
        bpy.data.objects.remove(o)
P = np.array([v.co[:] for v in lo.data.vertices])
LOG["low_bbox_min"] = P.min(0).tolist(); LOG["low_bbox_max"] = P.max(0).tolist()
bm = bmesh.new(); bm.from_mesh(lo.data)
LOG["low_non_manifold_edges"] = sum(1 for e in bm.edges if not e.is_manifold); LOG["low_boundary_edges"] = sum(1 for e in bm.edges if e.is_boundary)
bm.free()
lo["dg_note"] = "VARCO raw %s, cleaned by dg_dagger_clean.py: origin = grip point, tip +Y, metres" % os.path.basename(RAW)
for im in (img_base, img_orm, img_nrm, img_em):
    if im:
        im.filepath = im.filepath_raw; im.reload()
bpy.ops.wm.save_as_mainfile(filepath=OUTB)
bpy.ops.object.select_all(action="DESELECT"); lo.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUTG, use_selection=True, export_format="GLB", export_yup=True, export_apply=True)
json.dump(LOG, open(LOGP, "w"), indent=1)
print("DG_CLEAN_DONE", json.dumps({k: LOG[k] for k in ("low_tris", "dims_m", "hausdorff_high_to_low_mm", "emission_mask_texels", "grip_section_mm")}))
