"""Right-arm companion takes for the v08b hand-off (read-only on the opened file; nothing is saved).
  blender -b --factory-startup --disable-autoexec Dagger_Throw_v03.blend --python dg_export_right.py -- <abs unity_export>
Writes fbx/CyberArm_v08b@Katana_ThrowLower.fbx and fbx/CyberArm_v08b@Katana_ThrowLower_FromGuard.fbx with the conventions of
ArtSource/Arms/CyberHand_v08b/unity_export_all/tools/ua_export.py: FX empties at rest, export rig RArm_Rig whose stretch-bone children hang
from Shoulder_Root.R (Copy Transforms from the source rig, inherit scale FULL), static values = rest pose (Copy Transforms influence 0 at f-1),
keys on every whole frame 0..21, axis -Z / Y, FBX_SCALE_ALL.  Also evidence/ref_pose_right.json for dg_fbx_check_right."""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Matrix
OUTD = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
scn = bpy.context.scene; O = bpy.data.objects
rig = O["RArm_Rig"]; fxc = O["FX_Cyber"]
FXH = ["FX_CamBase", "FX_CamShake", "FX_BodyBase", "FX_Body"]
TAKES = ["Katana_ThrowLower", "Katana_ThrowLower_FromGuard"]
mx = lambda m: [[round(float(x), 7) for x in r] for r in m]
LOG = {"file": bpy.data.filepath, "takes": {}}
for n in ("FX_CamShake", "FX_Body", "FX_Cyber", "LArm_Rig"):
    if O[n].animation_data:
        O[n].animation_data.action = None
O["FX_CamShake"].matrix_basis = Matrix.Identity(4); O["FX_Body"].matrix_basis = Matrix.Identity(4); fxc["CF_Glow"] = 0.0; fxc["CF_VentOpen"] = 0.0
STRETCH = ["UpperArm.R", "Forearm.R", "ForearmTwist_Mid.R", "ForearmTwist_Wrist.R"]
rig.name = "RArm_Rig_src"
exr = rig.copy(); exr.data = rig.data.copy(); exr.name = "RArm_Rig"; exr.data.name = "RArm_Rig_export"
scn.collection.objects.link(exr); exr.animation_data_clear()
for c in list(exr.constraints):
    exr.constraints.remove(c)
for o in bpy.context.selected_objects:
    o.select_set(False)
exr.select_set(True); bpy.context.view_layer.objects.active = exr
bpy.ops.object.mode_set(mode="EDIT")
moved = []
for eb in exr.data.edit_bones:
    if eb.parent and eb.parent.name in STRETCH:
        moved.append(eb.name); eb.use_connect = False; eb.parent = exr.data.edit_bones["Shoulder_Root.R"]
bpy.ops.object.mode_set(mode="OBJECT")
for b in exr.data.bones:
    b.inherit_scale = "FULL"
for pb in exr.pose.bones:
    for c in list(pb.constraints):
        pb.constraints.remove(c)
    c = pb.constraints.new("COPY_TRANSFORMS"); c.target = rig; c.subtarget = pb.name
    c.influence = 0.0; c.keyframe_insert("influence", frame=-1); c.influence = 1.0; c.keyframe_insert("influence", frame=0)
for fc in exr.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = "CONSTANT"
LOG["export_rig"] = {"bones": len(exr.data.bones), "reparented_to_Shoulder_Root": moved}
ref = {}
for take in TAKES:
    a = bpy.data.actions[take]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    fr = {}; diff = 0.0
    for f in range(0, 22):
        scn.frame_set(f)
        fr[f] = {pb.name: mx(pb.matrix) for pb in exr.pose.bones}
        diff = max(diff, max(float(np.abs(np.array(exr.pose.bones[n].matrix) - np.array(rig.pose.bones[n].matrix)).max()) for n in fr[f]))
    ref[take] = fr
    for o in bpy.context.selected_objects:
        o.select_set(False)
    objs = [O[n] for n in FXH] + [exr]
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = exr
    scn.frame_start, scn.frame_end = 0, 21; scn.name = take; scn.frame_set(-1)
    path = os.path.join(OUTD, "fbx", "CyberArm_v08b@%s.fbx" % take)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH", "EMPTY", "CAMERA"}, use_mesh_modifiers=False,
                             mesh_smooth_type="FACE", add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
                             armature_nodetype="NULL", bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                             bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0,
                             bake_anim_simplify_factor=0.0, path_mode="STRIP", embed_textures=False, axis_forward="-Z", axis_up="Y",
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", use_custom_props=False)
    LOG["takes"][take] = {"fbx": os.path.relpath(path, OUTD), "frames": [0, 21], "export_vs_source_maxdiff": diff, "size": os.path.getsize(path)}
    print("DGXR", take, os.path.getsize(path), diff, flush=True)
json.dump(ref, open(os.path.join(OUTD, "evidence", "ref_pose_right.json"), "w"))
json.dump(LOG, open(os.path.join(OUTD, "evidence", "export_right_log.json"), "w"), indent=1)
# ---- re-import check (fresh scene)
res = {}
for take in TAKES:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUTD, "fbx", "CyberArm_v08b@%s.fbx" % take))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); s = bpy.context.scene
    st = int(round(arm.animation_data.action.frame_range[0])); w = 0.0; at = None
    for f, bones in ref[take].items():
        s.frame_set(st + int(f))
        for n, m in bones.items():
            if n in arm.pose.bones:
                d = float(np.abs(np.array(arm.pose.bones[n].matrix) - np.array(m)).max())
                if d > w:
                    w, at = d, (f, n)
    res[take] = {"bones": len(arm.data.bones), "nodes": sorted(o.name for o in bpy.data.objects), "frames": len(ref[take]), "pose_maxdiff": w, "at": at}
    print("FBXR", take, json.dumps({k: v for k, v in res[take].items() if k != "nodes"}), flush=True)
json.dump(res, open(os.path.join(OUTD, "evidence", "fbx_check_right.json"), "w"), indent=1)
