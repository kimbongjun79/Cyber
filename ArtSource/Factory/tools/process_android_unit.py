"""Blender (background): security robot FBX -> static "unpowered product unit" with LOD0-2 for the factory line.

Run:  blender -b --factory-startup -P ArtSource/Factory/tools/process_android_unit.py
In :  Assets/Tutorial/Enemies/SecurityRobot/SecurityRobot_v02.fbx   (rigged enemy; read only)
Out:  Assets/Factory/Props/Models/android_unit.fbx   (android_unit_LOD0.._LOD2, no rig, pivot bottom-centre,
      material slots as in the source so the robot's own UVs/textures are reused)
The mesh is frozen in the first frame of the robot's idle clip (standing, weapon lowered) instead of the T-shaped rest pose.
"""
import bpy, json, os
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SRC = os.path.join(ROOT, "Assets", "Tutorial", "Enemies", "SecurityRobot", "SecurityRobot_v02.fbx")
OUT = os.path.join(ROOT, "Assets", "Factory", "Props", "Models", "android_unit.fbx")
BUDGET = (6000, 2000, 700)
POSE_CLIP = "Robot_Idle"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC, use_anim=True)
scene = bpy.context.scene
armature = next(o for o in scene.objects if o.type == "ARMATURE")
meshes = [o for o in scene.objects if o.type == "MESH"]

# Pose: first frame of the idle clip.
action = next((a for a in bpy.data.actions if POSE_CLIP in a.name), None)
pose = "rest"
if action is not None:
    if armature.animation_data is None:
        armature.animation_data_create()
    armature.animation_data.action = action
    slots = getattr(action, "slots", None)
    if slots and hasattr(armature.animation_data, "action_slot"):
        armature.animation_data.action_slot = slots[0]
    scene.frame_set(int(action.frame_range[0]))
    pose = action.name
bpy.context.view_layer.update()

# Freeze the deformation into the meshes, then drop the rig.
deps = bpy.context.evaluated_depsgraph_get()
for o in meshes:
    baked = bpy.data.meshes.new_from_object(o.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
    world = o.matrix_world.copy()
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    o.data = baked
    o.parent = None
    o.matrix_world = world
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.join()
obj = bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for g in list(obj.vertex_groups):
    obj.vertex_groups.remove(g)

co = [v.co for v in obj.data.vertices]
mn = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
mx = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
obj.data.transform(Matrix.Translation(Vector((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z))))
obj.data.calc_loop_triangles()
raw = len(obj.data.loop_triangles)
info = {"pose": pose, "size_blender_xyz": [round(v, 3) for v in (mx - mn)], "tris_raw": raw, "materials": [m.name for m in obj.data.materials]}

lods = []
for i, target in enumerate(BUDGET):
    lod = obj.copy()
    lod.data = obj.data.copy()
    scene.collection.objects.link(lod)
    lod.name = lod.data.name = f"android_unit_LOD{i}"
    mod = lod.modifiers.new("Decimate", "DECIMATE")
    mod.ratio = min(1.0, target / raw)
    bpy.ops.object.select_all(action="DESELECT")
    lod.select_set(True)
    bpy.context.view_layer.objects.active = lod
    bpy.ops.object.modifier_apply(modifier=mod.name)
    lod.data.calc_loop_triangles()
    info[f"tris_lod{i}"] = len(lod.data.loop_triangles)
    lods.append(lod)
for o in list(scene.objects):
    if o not in lods:
        bpy.data.objects.remove(o)
bpy.ops.object.select_all(action="DESELECT")
for lod in lods:
    lod.select_set(True)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={"MESH"}, axis_forward="-Z", axis_up="Y",
                         bake_space_transform=True, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE",
                         add_leaf_bones=False, bake_anim=False, path_mode="STRIP")
print("UNIT", json.dumps(info))
