"""Import a VARCO GLB into an empty scene (nothing saved), report mesh stats and render 4 views.
  blender -b --factory-startup --python dg_glb_inspect.py -- IN.glb OUTDIR TAG"""
import sys, os, json, math
import bpy, bmesh
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT, TAG = os.path.abspath(args[0]), os.path.abspath(args[1]), args[2]
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
scn = bpy.context.scene
meshes = [o for o in scn.objects if o.type == "MESH"]
R = {"file": os.path.basename(SRC), "objects": []}
allp = []
for o in meshes:
    me = o.data
    bm = bmesh.new(); bm.from_mesh(me)
    nm = sum(1 for e in bm.edges if not e.is_manifold); bnd = sum(1 for e in bm.edges if e.is_boundary)
    bm.free()
    P = [o.matrix_world @ v.co for v in me.vertices]; allp += P
    imgs = []
    for m in me.materials:
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    imgs.append((n.image.name, list(n.image.size)))
    R["objects"].append({"name": o.name, "verts": len(me.vertices), "tris": sum(len(p.vertices) - 2 for p in me.polygons), "non_manifold_edges": nm,
                         "boundary_edges": bnd, "materials": [m.name for m in me.materials if m], "images": imgs, "uv": [u.name for u in me.uv_layers]})
lo = Vector([min(p[i] for p in allp) for i in range(3)]); hi = Vector([max(p[i] for p in allp) for i in range(3)])
R["bbox_min"], R["bbox_max"], R["dims"] = list(lo), list(hi), list(hi - lo)
# principal axis
c = sum(allp, Vector()) / len(allp)
import numpy as np
A = np.array([list(p - c) for p in allp]); w, v = np.linalg.eigh(A.T @ A)
ax = Vector(v[:, 2]); R["principal_axis"] = list(ax)
proj = [(p - c).dot(ax) for p in allp]; R["length_along_axis"] = max(proj) - min(proj)
json.dump(R, open(os.path.join(OUT, "%s_stats.json" % TAG), "w"), indent=1)
print("STATS", json.dumps(R))
# render setup
scn.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
scn.render.resolution_x, scn.render.resolution_y = 1200, 600
w = bpy.data.worlds.new("W"); scn.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.32, 0.33, 0.35, 1); bg.inputs[1].default_value = 0.8
for nm_, loc, e in (("K", (1, -1, 2), 3.0), ("F", (-1.5, -0.5, 0.5), 1.2), ("Rm", (0, 2, 1), 2.0)):
    L = bpy.data.objects.new(nm_, bpy.data.lights.new(nm_, "AREA")); L.data.energy = e * 40; L.data.size = 1.5
    L.location = c + Vector(loc) * 0.6; scn.collection.objects.link(L)
    d = (c - L.location).normalized(); L.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C")); scn.collection.objects.link(cam); scn.camera = cam
cam.data.type = "ORTHO"; size = max(hi - lo) * 1.15; cam.data.ortho_scale = size
scn.view_settings.view_transform = "AgX"
views = {"front": Vector((0, -1, 0)), "top": Vector((0, 0, 1)), "side": Vector((1, 0, 0)), "q34": Vector((0.6, -0.7, 0.45)).normalized()}
for nmv, d in views.items():
    cam.location = c + d * 2.0
    cam.rotation_euler = (-d).to_track_quat("-Z", "Z" if abs(d.z) < 0.9 else "Y").to_euler()
    scn.render.filepath = os.path.join(OUT, "%s_%s.png" % (TAG, nmv))
    bpy.ops.render.render(write_still=True)
print("DONE")
