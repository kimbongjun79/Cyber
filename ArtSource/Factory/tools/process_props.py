"""Blender (background) batch: VARCO GLB -> game-ready FBX with LOD0-2 + extracted PBR textures.

Run:  blender -b --factory-startup -P ArtSource/Factory/tools/process_props.py
In :  ArtSource/Factory/VARCO_raw/<name>.glb
Out:  Assets/Factory/Props/Models/<name>.fbx      (objects <name>_LOD0.._LOD2, pivot bottom-centre, longest horizontal axis = Unity Z)
      ArtSource/Factory/work/<name>_{base,orm,normal}.png   (converted to Unity maps by the caller)
      ArtSource/Factory/work/report.json
Each model is scaled uniformly so its largest dimension is 1 m; the Unity builder fits it to the gameplay collider.
"""
import bpy, json, math, os
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
RAW = os.path.join(ROOT, "ArtSource", "Factory", "VARCO_raw")
WORK = os.path.join(ROOT, "ArtSource", "Factory", "work")
OUT = os.path.join(ROOT, "Assets", "Factory", "Props", "Models")
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

# name -> LOD0 triangle budget (instances in the map: container 14, pod 18, robotarm 6, tank 3, console 6, server 8, crucible 1, drone 5)
BUDGET = {"container": 5000, "pod": 5000, "robotarm": 12000, "tank": 8000, "console": 6000, "server": 6000, "crucible": 8000, "drone": 8000,
          "turret": 8000, "gundrone": 8000, "cannon": 8000, "ammocrate": 4000}
LOD_RATIOS = (1.0, 0.3, 0.08)
report = {}


def tri_count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def image_of(socket):
    """First image texture found upstream of a node socket."""
    seen, stack = set(), [l.from_node for l in socket.links]
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        if n.type == "TEX_IMAGE" and n.image:
            return n.image
        for s in n.inputs:
            stack.extend(l.from_node for l in s.links)
    return None


def save_image(img, path):
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


ONLY = [n for n in os.environ.get("PROPS", "").split(",") if n]  # e.g. PROPS=server to redo one model
for name, budget in BUDGET.items():
    if ONLY and name not in ONLY:
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(RAW, name + ".glb"))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.parent = None
    obj.matrix_world = obj.matrix_world  # keep world transform after unparenting
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Textures.
    info = {"materials": len(obj.data.materials)}
    mat = obj.data.materials[0]
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for key, sock in (("base", "Base Color"), ("orm", "Roughness"), ("normal", "Normal")):
        img = image_of(bsdf.inputs[sock])
        info[key] = bool(img)
        if img:
            info[key + "_size"] = list(img.size)
            save_image(img, os.path.join(WORK, f"{name}_{key}.png"))

    # Clean-up: weld, drop loose bits.
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode="OBJECT")

    # Orientation: longest horizontal extent along Blender Y (= Unity Z after export).
    co = [v.co for v in obj.data.vertices]
    mn = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
    mx = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
    size = mx - mn
    rot = Matrix.Rotation(math.radians(90), 4, "Z") if size.x > size.y * 1.05 else Matrix.Identity(4)
    obj.data.transform(rot)
    co = [v.co for v in obj.data.vertices]
    mn = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
    mx = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
    size = mx - mn
    k = 1.0 / max(size)
    obj.data.transform(Matrix.Scale(k, 4) @ Matrix.Translation(Vector((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z))))
    obj.data.update()
    info["size_unity_xyz"] = [round(size.x * k, 4), round(size.z * k, 4), round(size.y * k, 4)]
    info["tris_raw"] = tri_count(obj)

    # Where the mass above 55 % height leans (used to aim the robot arm): Unity x/z.
    hi = [v.co for v in obj.data.vertices if v.co.z > 0.55 * size.z * k]
    if hi:
        c = sum(hi, Vector()) / len(hi)
        info["upper_lean_unity_xz"] = [round(c.x, 3), round(c.y, 3)]

    # LODs.
    lods = []
    for i, ratio in enumerate(LOD_RATIOS):
        lod = obj.copy()
        lod.data = obj.data.copy()
        bpy.context.scene.collection.objects.link(lod)
        lod.name = f"{name}_LOD{i}"
        lod.data.name = lod.name
        target = budget * ratio
        mod = lod.modifiers.new("Decimate", "DECIMATE")
        mod.ratio = min(1.0, target / info["tris_raw"])
        mod.use_collapse_triangulate = True
        bpy.ops.object.select_all(action="DESELECT")
        lod.select_set(True)
        bpy.context.view_layer.objects.active = lod
        bpy.ops.object.modifier_apply(modifier=mod.name)
        info[f"tris_lod{i}"] = tri_count(lod)
        lods.append(lod)
    bpy.data.objects.remove(obj)

    bpy.ops.object.select_all(action="DESELECT")
    for lod in lods:
        lod.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH"},
        axis_forward="-Z", axis_up="Y", bake_space_transform=True, apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, path_mode="STRIP")
    report[name] = info
    print("PROP", name, json.dumps(info))

with open(os.path.join(WORK, "report.json"), "w") as f:
    json.dump(report, f, indent=1)
print("DONE")
