"""Unity hand-off of the left arm + Dagger_Throw_L (read-only on the opened file; nothing is saved).
  blender -b --factory-startup --disable-autoexec Dagger_Throw_v02.blend --python dg_export.py -- <abs OUTDIR>
Same conventions as ArtSource/Arms/CyberHand_v08b/unity_export_all (ua_export.py): one model FBX + one FBX per take (model@take),
axis_forward -Z / axis_up Y, 1 unit = 1 m (FBX_SCALE_ALL), 30 fps, keys on every whole frame, primary bone axis Y / secondary X, no leaf bones,
armature node = Null, FX empties at rest, export rig whose stretch-bone children hang from Shoulder_Root.L (Copy Transforms from the source
rig, inherit scale FULL), model at the rest pose (pose basis identity, ARM_STRETCH 1).
Writes: fbx/LArm_v08b.fbx, fbx/LArm_v08b@Dagger_Throw_L.fbx, fbx/Dagger_v01.fbx, textures/, events.json, materials_urp.json,
evidence/export_log.json, evidence/ref_pose.json (reference for dg_fbx_check.py)."""
import bpy, sys, os, json, math, shutil
import numpy as np
from mathutils import Matrix, Vector, Quaternion

OUTD = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
for d in ("fbx", "textures", "evidence"):
    os.makedirs(os.path.join(OUTD, d), exist_ok=True)
scn = bpy.context.scene; O = bpy.data.objects
rig = O["LArm_Rig"]; dag = O["Dagger_v01"]; cam = O["CAM_FP_Anim"]; fxc = O["FX_Cyber"]
ACT = bpy.data.actions["Dagger_Throw_L"]; F1 = int(round(ACT.frame_range[1])); F_REL = ACT["DG_release_frame"]; F_GRAB = ACT["DG_grab_frame"]
MESHES = sorted([o for o in bpy.data.collections["LA_LeftArm"].objects if o.type == "MESH"], key=lambda o: o.name)
FXH = ["FX_CamBase", "FX_CamShake", "FX_BodyBase", "FX_Body"]
LOG = {"file": bpy.data.filepath, "files": []}
mx = lambda m: [[round(float(x), 7) for x in r] for r in m]


def fset(f):
    scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))


def fx_rest():
    for n in ("FX_CamShake", "FX_Body", "FX_Cyber", "RArm_Rig"):
        if O[n].animation_data:
            O[n].animation_data.action = None
    O["FX_CamShake"].matrix_basis = Matrix.Identity(4); O["FX_Body"].matrix_basis = Matrix.Identity(4)
    for k in ("CF_Glow", "CF_VentOpen"):
        if k in fxc.keys():
            fxc[k] = 0.0


def fbx(path, objs, anim, f0=0, f1=0, take=None):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.hide_set(False); o.hide_viewport = False; o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    scn.frame_start, scn.frame_end = f0, f1
    if anim:
        scn.frame_set(-1)                      # static values = rest (see the take section)
    if take:
        scn.name = take
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH", "EMPTY", "CAMERA"}, use_mesh_modifiers=False,
                             mesh_smooth_type="FACE", add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
                             armature_nodetype="NULL", bake_anim=anim, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                             bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0,
                             bake_anim_simplify_factor=0.0, path_mode="STRIP", embed_textures=False, axis_forward="-Z", axis_up="Y",
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", use_custom_props=False)
    LOG["files"].append(os.path.relpath(path, OUTD)); print("DGX", os.path.basename(path), os.path.getsize(path), flush=True)
    return os.path.getsize(path)


# ---------------------------------------------------------------- release / grab values from the source (FX at rest)
fx_rest()
GRIP = lambda: rig.matrix_world @ rig.pose.bones["Dagger_Grip.L"].matrix
fset(F_REL - 1e-3); held = GRIP().copy()
fset(F_REL); fly0 = dag.matrix_world.copy()
REL = {"frame": F_REL, "time_s": F_REL / 30.0, "socket_world_blender": mx(held), "socket_in_camera_blender": mx(cam.matrix_world.inverted() @ held),
       "flight_start_world_blender": mx(fly0), "held_vs_flight_start_maxdiff": float(np.abs(np.array(held) - np.array(fly0)).max())}
fset(F_GRAB); REL_G = {"frame": F_GRAB, "time_s": F_GRAB / 30.0, "socket_world_blender": mx(GRIP())}

# ---------------------------------------------------------------- export rig (stretch children under Shoulder_Root.L)
STRETCH = ["UpperArm.L", "Forearm.L", "ForearmTwist_Mid.L", "ForearmTwist_Wrist.L"]
rig.name = "LArm_Rig_src"
exr = rig.copy(); exr.data = rig.data.copy(); exr.name = "LArm_Rig"; exr.data.name = "LArm_Rig_export"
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
        moved.append([eb.name, eb.parent.name]); eb.use_connect = False; eb.parent = exr.data.edit_bones["Shoulder_Root.L"]
bpy.ops.object.mode_set(mode="OBJECT")
for b in exr.data.bones:
    b.inherit_scale = "FULL"
for pb in exr.pose.bones:
    for c in list(pb.constraints):
        pb.constraints.remove(c)
    c = pb.constraints.new("COPY_TRANSFORMS"); c.target = rig; c.subtarget = pb.name
LOG["export_rig"] = {"bones": len(exr.data.bones), "reparented_to_Shoulder_Root": moved,
                     "rest_maxdiff": float(max(np.abs(np.array(exr.data.bones[b.name].matrix_local) - np.array(b.matrix_local)).max() for b in rig.data.bones))}
for m in MESHES:
    w = m.matrix_world.copy(); m.parent = exr; m.matrix_world = w
    for md in m.modifiers:
        if md.type == "ARMATURE":
            md.object = exr
hand = bpy.data.objects.new("Dagger_HandSlot", None); scn.collection.objects.link(hand)
sheath_src = O["DG_Sheath.L"]
sheath = bpy.data.objects.new("Dagger_SheathSlot", None); scn.collection.objects.link(sheath)
sheath.parent = O["FX_Body"]; bpy.context.view_layer.update()

# ---------------------------------------------------------------- model FBX at the rest pose
fx_rest(); rig.animation_data.action = None; rig["ARM_STRETCH"] = 1.0
for pb in rig.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
rig.constraints["GRIP CLOSE  0=open  1=sword grasp"].eval_time = 0.0
scn.frame_set(0); bpy.context.view_layer.update()
hand.parent = exr; hand.parent_type = "BONE"; hand.parent_bone = "Dagger_Grip.L"; bpy.context.view_layer.update()
hand.matrix_world = exr.matrix_world @ exr.pose.bones["Dagger_Grip.L"].matrix
sheath.matrix_world = sheath_src.matrix_world.copy()
# dagger in the hand slot for the model FBX (local identity)
for c in list(dag.constraints):
    dag.constraints.remove(c)
dag.animation_data_clear(); dag.parent = hand; dag.parent_type = "OBJECT"; dag.matrix_parent_inverse = Matrix.Identity(4); dag.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()
LOG["dagger_in_slot_maxdiff"] = float(np.abs(np.array(dag.matrix_world) - np.array(hand.matrix_world)).max())
model_objs = [O[n] for n in FXH] + [exr, hand, sheath, cam] + MESHES + [dag]
LOG["model"] = {"fbx": "fbx/LArm_v08b.fbx", "objects": [o.name for o in model_objs], "size_bytes": fbx(os.path.join(OUTD, "fbx", "LArm_v08b.fbx"), model_objs, False)}

# ---------------------------------------------------------------- take FBX
fx_rest(); rig.animation_data.action = ACT; rig.animation_data.action_slot = ACT.slots[0]
scn.frame_set(0)
ref = {"fps": 30, "frames": {}}
for f in range(0, F1 + 1):
    scn.frame_set(f)
    ref["frames"][f] = {pb.name: mx(pb.matrix) for pb in exr.pose.bones}
    ref["frames"][f]["__Dagger_HandSlot_rigspace"] = mx(exr.matrix_world.inverted() @ hand.matrix_world)
    srcd = max(float(np.abs(np.array(exr.pose.bones[n].matrix) - np.array(rig.pose.bones[n].matrix)).max()) for n in (b.name for b in rig.pose.bones))
    LOG.setdefault("export_vs_source_maxdiff", 0.0); LOG["export_vs_source_maxdiff"] = max(LOG["export_vs_source_maxdiff"], srcd)
json.dump(ref, open(os.path.join(OUTD, "evidence", "ref_pose.json"), "w"))
# static (non-animated) node values of the take = REST pose, as in the v08b hand-off: the Stretch To helpers are never at scale 1 inside
# the take, and the importer divides the scale keys by the static value.  Copy Transforms influence 0 at f-1, 1 from f0 (constant); export at f-1.
for pb in exr.pose.bones:
    c = pb.constraints[0]
    c.influence = 0.0; c.keyframe_insert("influence", frame=-1)
    c.influence = 1.0; c.keyframe_insert("influence", frame=0)
for fc in exr.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = "CONSTANT"
scn.frame_set(-1)
take_objs = [O[n] for n in FXH] + [exr, hand, sheath]
LOG["take"] = {"fbx": "fbx/LArm_v08b@Dagger_Throw_L.fbx", "frames": [0, F1], "keys": F1 + 1,
               "size_bytes": fbx(os.path.join(OUTD, "fbx", "LArm_v08b@Dagger_Throw_L.fbx"), take_objs, True, 0, F1, "Dagger_Throw_L")}

# ---------------------------------------------------------------- dagger FBX (origin = grip point, tip +Y)
dag.parent = None; dag.matrix_world = Matrix.Identity(4); bpy.context.view_layer.update()
me = dag.data; P = np.array([v.co[:] for v in me.vertices])
LOG["dagger"] = {"fbx": "fbx/Dagger_v01.fbx", "tris": sum(len(p.vertices) - 2 for p in me.polygons), "bbox_min": P.min(0).tolist(), "bbox_max": P.max(0).tolist(),
                 "size_bytes": fbx(os.path.join(OUTD, "fbx", "Dagger_v01.fbx"), [dag], False)}

# ---------------------------------------------------------------- textures (dagger: copies + URP maps; arm normal map copied from the v08b hand-off)
TD = os.path.join(OUTD, "textures"); src_t = "C:/dev/Cyber/ArtSource/Weapons/Dagger/textures"
for n in ("T_Dagger_v01_BaseColor", "T_Dagger_v01_Normal", "T_Dagger_v01_ORM", "T_Dagger_v01_Emission"):
    shutil.copy2(os.path.join(src_t, n + ".png"), os.path.join(TD, n + ".png"))
shutil.copy2("C:/dev/Cyber/ArtSource/Arms/CyberHand_v08b/unity_export_all/textures/CA8_Normal_4096.png", os.path.join(TD, "CA8_Normal_4096.png"))
orm = bpy.data.images.load(os.path.join(TD, "T_Dagger_v01_ORM.png")); orm.colorspace_settings.name = "Non-Color"
W_, H_ = orm.size; px = np.array(orm.pixels[:], dtype=np.float32).reshape(H_, W_, 4)
ms = np.zeros_like(px); ms[..., 0] = px[..., 2]; ms[..., 1] = px[..., 2]; ms[..., 2] = px[..., 2]; ms[..., 3] = 1.0 - px[..., 1]
oc = np.ones_like(px); oc[..., 0] = px[..., 0]; oc[..., 1] = px[..., 0]; oc[..., 2] = px[..., 0]
for name, arr in (("T_Dagger_v01_MetallicSmoothness", ms), ("T_Dagger_v01_Occlusion", oc)):
    im = bpy.data.images.new(name, W_, H_, alpha=True, float_buffer=False); im.colorspace_settings.name = "Non-Color"
    im.pixels[:] = arr.ravel(); im.filepath_raw = os.path.join(TD, name + ".png"); im.file_format = "PNG"; im.save()
LOG["textures"] = sorted(os.listdir(TD))

# ---------------------------------------------------------------- materials
v8 = json.load(open("C:/dev/Cyber/ArtSource/Arms/CyberHand_v08b/unity_export_all/materials_urp.json"))
used = sorted({s.material.name for m in MESHES for s in m.material_slots if s.material})
mats = {k: dict(v8["materials"][k], used_by=[m.name for m in MESHES if any(s.material and s.material.name == k for s in m.material_slots)]) for k in used if k in v8["materials"]}
mats["M_Dagger_v01"] = {"used_by": ["Dagger_v01"], "base_color_texture": "textures/T_Dagger_v01_BaseColor.png (sRGB)",
                        "metallic_smoothness_texture": "textures/T_Dagger_v01_MetallicSmoothness.png (linear; R metallic, A smoothness = 1 - roughness)",
                        "occlusion_texture": "textures/T_Dagger_v01_Occlusion.png (linear)", "normal_texture": "textures/T_Dagger_v01_Normal.png (OpenGL +Y, Normal map)",
                        "emission_texture": "textures/T_Dagger_v01_Emission.png (sRGB, already #2F7BFF where it glows, black elsewhere)",
                        "emission_strength_rest": 2.5, "emission_color_linear": [0.028, 0.198, 1.0],
                        "note": "Blender: Principled, emission colour = emission texture, strength 2.5 (= arm glow rest value)"}
LOG["materials_missing_in_v08b_table"] = [k for k in used if k not in v8["materials"]]
json.dump({"note": v8["note"] + "  Left arm: same materials as the v08b right arm (mirrored meshes, same UVs). Dagger: textured PBR, see M_Dagger_v01.",
           "materials": mats}, open(os.path.join(OUTD, "materials_urp.json"), "w"), indent=1)


# ---------------------------------------------------------------- events
def unity_m(M):
    """Blender (x, y, z) -> Unity (x, z, y) for the axis_forward=-Z / axis_up=Y export (left-handed swap; rotation q -> (w, -x, -z, -y)).
    Computed here, not measured in Unity."""
    t = M.to_translation(); q = M.to_quaternion()
    return {"position": [round(t.x, 6), round(t.z, 6), round(t.y, 6)], "rotation_xyzw": [round(-q.x, 6), round(-q.z, 6), round(-q.y, 6), round(q.w, 6)]}


rel_h = Matrix(REL["socket_world_blender"]); rel_c = Matrix(REL["socket_in_camera_blender"])
spin_axis = Vector(json.load(open(os.path.join(os.path.dirname(bpy.data.filepath), "evidence", "metrics_v02.json")))["release"]["spin_axis_world"])
mt = json.load(open(os.path.join(os.path.dirname(bpy.data.filepath), "evidence", "metrics_v02.json")))["release"]
ev = {"fps": 30, "take": "Dagger_Throw_L", "take_file": "fbx/LArm_v08b@Dagger_Throw_L.fbx", "source_action": "Dagger_Throw_L (Dagger_Throw_v02.blend)",
      "length_frames": F1, "length_s": F1 / 30.0, "overlay": "left arm only; play on the left-arm rig while the right arm keeps its own clip; no camera / body FX",
      "dagger_parent": [
          {"frame": 0, "time_s": 0.0, "parent": "Dagger_SheathSlot", "note": "dagger waits in the (unmodelled) hip sheath"},
          {"frame": F_GRAB, "time_s": F_GRAB / 30.0, "parent": "Dagger_HandSlot", "from": "Dagger_SheathSlot", "note": "grab (fingers closed)"},
          {"frame": F_REL, "time_s": F_REL / 30.0, "parent": None, "from": "Dagger_HandSlot", "note": "release: hide the hand dagger, spawn the projectile at the hand slot"}],
      "reparent_rule": "parent = slot with localPosition 0, localRotation identity, localScale 1 (both slots sit at the dagger origin = grip point)",
      "release": {"frame": F_REL, "time_s": F_REL / 30.0, "game_value_before": 0.14, "note": "user-confirmed release 0.23 s (v02); update the game's 0.14 s",
                  "hand_slot_world_blender": REL["socket_world_blender"], "hand_slot_in_camera_blender": REL["socket_in_camera_blender"],
                  "hand_slot_in_camera_unity": unity_m(rel_c), "hand_slot_world_unity": unity_m(rel_h),
                  "flight_initial_rotation": "= hand slot rotation at the release (no pop)", "speed_mps": mt["speed_mps"],
                  "velocity": "towards the aim point (game), Blender preview aimed 20 m ahead of the camera", "velocity_dir_blender_preview": mt["velocity_dir"],
                  "spin_rev_s": mt["spin_rev_s"], "spin_axis": "held dagger tip (local +Y) x velocity, normalised; preview value (world, Blender) " + str([round(x, 4) for x in mt["spin_axis_world"]]),
                  "held_tip_dir_blender": mt["held_dir"], "held_vs_flight_dir_deg": mt["held_vs_flight_dir_deg"]},
      "grab": REL_G, "blocked_right_takes_during_throw": ["Katana_Attack3", "Katana_Recover_After1", "Katana_Recover_After2", "Katana_Dash", "Katana_Draw", "Katana_GuardSlam", "Katana_Sheathe"],
      "coordinates": "Blender values: world with FX at rest (= rig space; camera at (0,0,1.6) looking +Y). Unity values computed by (x,y,z)->(x,z,y), not checked in Unity."}
json.dump(ev, open(os.path.join(OUTD, "events.json"), "w"), indent=1)
LOG["release"] = REL; LOG["grab"] = REL_G
json.dump(LOG, open(os.path.join(OUTD, "evidence", "export_log.json"), "w"), indent=1)
print("DGX_DONE dirty", bpy.data.is_dirty, json.dumps({k: LOG[k] for k in ("export_rig", "dagger_in_slot_maxdiff", "export_vs_source_maxdiff")})[:1200])
