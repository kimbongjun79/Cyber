"""Unity hand-off for CyberArm_v03 (v03 copy of CyberHand_v02/tools/c2_unity_export.py; no skin, so no blend shapes) (read-only on the
opened file; nothing is saved).

  blender -b --factory-startup --disable-autoexec CyberArm_v03.blend --python tools/c6_unity_export.py -- OUTDIR

Per action (Combo3_Attack3 0-45, Combo3_Recover_After1 0-12, Combo3_Recover_After2 0-12):
  CyberArm_v03_<action>.fbx   RArm_Rig + every CA3_* game mesh (rigid parts, one bone per vertex, weight 1.0); one take, every bone baked
                              per frame (Mech_* helper bones included -> plain bone keys in Unity).  FX_Body / FX_CamShake are left at rest.
  <action>_CyberFX.csv / _q.csv  per whole frame / 0.25 frame: CF_VentOpen, CF_Glow, teal emission strength (= CF_GlowBase*1.5 + CF_Glow*6),
                              ARM_STRETCH.
  unity_handoff.json          bone list (Mech_* = added in v01), materials -> texture files, axis / unit notes."""
import sys, os, json, math
import bpy

OUTD = os.path.abspath(sys.argv[sys.argv.index("--") + 1]); os.makedirs(OUTD, exist_ok=True)
scn = bpy.context.scene
rig = bpy.data.objects["RArm_Rig"]; fx = bpy.data.objects["FX_Cyber"]
MESHES = [o for o in bpy.data.collections["CA_CyberArm"].objects if o.type == "MESH"]
ACTIONS = [("Combo3_Attack3", 0, 45), ("Combo3_Recover_After1", 0, 12), ("Combo3_Recover_After2", 0, 12)]
for ob in ("FX_Body", "FX_CamShake"):
    bpy.data.objects[ob].animation_data.action = None
out = {"actions": {}, "files": []}
for an, f0, f1 in ACTIONS:
    a = bpy.data.actions[an]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    fa = bpy.data.actions[an + "_CyberFX"]; fx.animation_data.action = fa; fx.animation_data.action_slot = fa.slots[0]
    scn.frame_start, scn.frame_end = f0, f1
    rows = {}
    for step, suf in ((1.0, ""), (0.25, "_q")):
        lines = ["frame,CF_VentOpen,CF_Glow,emission_strength,ARM_STRETCH"]
        n = int(round((f1 - f0) / step))
        for i in range(n + 1):
            f = f0 + i * step
            scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
            g = fx["CF_Glow"]; base = fx["CF_GlowBase"]
            lines.append("%.2f,%.4f,%.4f,%.4f,%.4f" % (f, fx["CF_VentOpen"], g, base * 1.5 + g * 6.0, rig["ARM_STRETCH"]))
        p = os.path.join(OUTD, "%s_CyberFX%s.csv" % (an, suf))
        open(p, "w").write("\n".join(lines) + "\n")
        out["files"].append(os.path.basename(p))
    for o in bpy.context.selected_objects:
        o.select_set(False)
    rig.select_set(True)
    for m in MESHES:
        m.select_set(True)
    bpy.context.view_layer.objects.active = rig
    fbx = os.path.join(OUTD, "CyberArm_v06_%s.fbx" % an.replace("Combo3_", ""))
    scn.name = an                       # the FBX take is named "<armature>|<scene>" -> RArm_Rig|Combo3_Attack3 (in memory only)
    bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=False,
                             mesh_smooth_type="FACE", add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
                             armature_nodetype="NULL", bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                             bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0,
                             bake_anim_simplify_factor=0.0, path_mode="RELATIVE", embed_textures=False, axis_forward="-Z", axis_up="Y",
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL")
    out["files"].append(os.path.basename(fbx))
    out["actions"][an] = {"frames": [f0, f1], "fbx": os.path.basename(fbx), "size_bytes": os.path.getsize(fbx)}
    print("CBX", an, os.path.getsize(fbx), flush=True)
out["bones"] = {"original": [b.name for b in rig.data.bones if not b.name.startswith("Mech_")],
                "added_Mech": [{"name": b.name, "parent": b.parent.name if b.parent else None, "inherit_scale": b.inherit_scale, "deform": b.use_deform,
                                "driven_by": [c.type + ":" + c.name for c in rig.pose.bones[b.name].constraints]} for b in rig.data.bones if b.name.startswith("Mech_")]}
out["materials"] = {}
for m in MESHES:
    for mat in m.data.materials:
        if mat and mat.use_nodes and mat.name not in out["materials"]:
            b = mat.node_tree.nodes.get("BSDF")
            out["materials"][mat.name] = {"textures": sorted({n.image.filepath for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}),
                                          "base_color_linear": [round(x, 3) for x in b.inputs["Base Color"].default_value[:3]],
                                          "metallic": round(b.inputs["Metallic"].default_value, 3), "roughness": round(b.inputs["Roughness"].default_value, 3),
                                          "emission_color_linear": [round(x, 3) for x in b.inputs["Emission Color"].default_value[:3]]}
out["mesh_material_slots"] = {m.name: [s.material.name for s in m.material_slots] for m in MESHES}
km = bpy.data.objects["Katana_Cyber_v01"].material_slots[0].material
out["katana_material_copy"] = {"name": km.name, "emission_texture": sorted({n.image.filepath for n in km.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and "Emission" in n.image.name})}
out["notes"] = ("Units metres, FBX axis forward -Z up Y (Unity default import).  Rigid parts: every vertex has one bone at weight 1.0.  "
                "Materials are untextured URP Lit constants (metallic 1, smoothness = 1 - roughness, base colour above) sharing one tangent-space "
                "normal map (OpenGL +Y, mark as Normal map, UV0).  Chrome needs a reflection probe / skybox to read as chrome.  Teal: HDR emission "
                "colour x emission_strength from the CSV (Blender strength 1 ~ Unity intensity 0 EV - tune by eye).  Mech_* bones carry baked keys only.")
json.dump(out, open(os.path.join(OUTD, "unity_handoff.json"), "w"), indent=1)
print("CBX_DONE dirty=%s" % bpy.data.is_dirty)
