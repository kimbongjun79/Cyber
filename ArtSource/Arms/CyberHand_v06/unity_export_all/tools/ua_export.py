"""Unity hand-off of CyberArm_v06 with every approved motion (read-only on the opened file; nothing is saved).
  blender -b --factory-startup --disable-autoexec CyberArm_v06_allmotions.blend --python tools/ua_export.py -- OUTDIR

OUTDIR/fbx/CyberArm_v06.fbx                 model: 6 CA6 game meshes (rigid, one bone per vertex) + RArm_Rig + Katana_Cyber_v01 (child of
                                            Katana_HandSlot) + scabbard socket empties + FX hierarchy empties + CAM_FP_Anim, no animation
OUTDIR/fbx/CyberArm_v06@<take>.fbx          one take each (16): same hierarchy without meshes / katana / camera; every bone baked per frame
                                            (Mech_* constraint / driver results included), the scabbard mouth baked (Draw / Sheathe)
OUTDIR/fx/                                  CamFX / BodyFX tables (copied unchanged from the approved animation exports), CyberFX tables
                                            (Combo3: copied from CyberHand_v06/unity_export; moves6: written here, same columns)
OUTDIR/textures/                            CA6 normal map (copied) and the katana textures (packed in the file, written as PNG)
OUTDIR/events.json, OUTDIR/materials_urp.json, OUTDIR/export_log.json
FX layers (FX_CamShake / FX_Body / FX_Cyber) are at rest in every FBX: the effect layers are applied from the tables (as for v06 / combo3)."""
import bpy, sys, os, json, math, shutil, csv
import numpy as np
from mathutils import Matrix
OUTD = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
ART = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", ".."))           # .../ArtSource
SRC_C3 = os.path.join(ART, "Anim", "Katana", "combo3", "anim_v04", "unity_export")
SRC_M6 = os.path.join(ART, "Anim", "Katana", "moves6", "anim_v05", "unity_export")
SRC_V6 = os.path.join(ART, "Arms", "CyberHand_v06", "unity_export")
for d in ("fbx", "fx", "textures"):
    os.makedirs(os.path.join(OUTD, d), exist_ok=True)
scn = bpy.context.scene; O = bpy.data.objects
rig = O["RArm_Rig"]; kat = O["Katana_Cyber_v01"]; fxc = O["FX_Cyber"]
MESHES = sorted([o for o in bpy.data.collections["CA_CyberArm"].objects if o.type == "MESH"], key=lambda o: o.name)
FXH = ["FX_CamBase", "FX_CamShake", "FX_BodyBase", "FX_Body"]
SCAB = ["M6_ScabbardProxy_Mouth", "M6_ScabbardSocket", "Katana_ScabbardSlot", "Katana_HandSlot"]
TAKES = [("Katana_Attack3", "Combo3_Attack3"), ("Katana_Recover_After1", "Combo3_Recover_After1"), ("Katana_Recover_After2", "Combo3_Recover_After2")] + \
        [(a, a) for a in ("Katana_Dash", "Katana_GuardEnter", "Katana_GuardHold", "Katana_GuardHit", "Katana_GuardHitHeavy", "Katana_GuardHitLeft",
                          "Katana_GuardExit", "Katana_GuardSlam", "Katana_JumpStart", "Katana_JumpAir", "Katana_JumpLand", "Katana_Draw", "Katana_Sheathe")]
LOG = {"file": bpy.data.filepath, "takes": {}, "files": []}


def setact(ob, a):
    if ob.animation_data is None:
        ob.animation_data_create()
    ob.animation_data.action = a
    if a is not None:
        ob.animation_data.action_slot = a.slots[0]


def fx_rest():
    for n in ("FX_CamShake", "FX_Body", "FX_Cyber", "M6_ScabbardProxy_Mouth"):
        setact(O[n], None)
    O["FX_CamShake"].matrix_basis = Matrix.Identity(4); O["FX_Body"].matrix_basis = Matrix.Identity(4)
    for k in ("CF_Glow", "CF_VentOpen"):
        if k in fxc.keys():
            fxc[k] = 0.0
    m = O["M6_ScabbardProxy_Mouth"]; b = Matrix(json.load(open(os.path.join(os.path.dirname(bpy.data.filepath), "evidence", "build_allmotions.json")))["scabbard_mouth_rest_basis"])
    m.location, m.rotation_quaternion = b.to_translation(), b.to_quaternion()


def fbx(path, objs, anim, f0=0, f1=0, take=None):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = O["RArm_Rig"]
    scn.frame_start, scn.frame_end = int(f0), int(f1)
    if take:
        scn.name = take                  # the FBX take (AnimStack) is named after the scene
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH", "EMPTY", "CAMERA"}, use_mesh_modifiers=False,
                             mesh_smooth_type="FACE", add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
                             armature_nodetype="NULL", bake_anim=anim, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                             bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0,
                             bake_anim_simplify_factor=0.0, path_mode="STRIP", embed_textures=False, axis_forward="-Z", axis_up="Y",
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", use_custom_props=False)
    LOG["files"].append(os.path.relpath(path, OUTD)); print("UAX", os.path.basename(path), os.path.getsize(path), flush=True)
    return os.path.getsize(path)


# ---- export rig.  RArm_Rig stretches UpperArm.R / Forearm.R / ForearmTwist_Mid.R / ForearmTwist_Wrist.R by bone scale (ARM_STRETCH) and
# their children do not inherit scale (inherit_scale NONE).  FBX / Unity always inherit the parent's scale, so those children would come out
# sheared (re-import: up to 0.21 matrix error at Attack3 f39).  The FBX therefore carries a copy of the rig in which every child of a
# stretch bone hangs from Shoulder_Root.R (unscaled); each bone copies the original bone's transform (Copy Transforms, world space), so the
# baked keys reproduce the Blender evaluation.  Bone names, rest matrices and the rest of the hierarchy are unchanged.
STRETCH = ["UpperArm.R", "Forearm.R", "ForearmTwist_Mid.R", "ForearmTwist_Wrist.R"]
rig.name = "RArm_Rig_src"
exr = rig.copy(); exr.data = rig.data.copy(); exr.name = "RArm_Rig"; exr.data.name = "RArm_Rig_export"
scn.collection.objects.link(exr)
exr.animation_data_clear()
for c in list(exr.constraints):
    exr.constraints.remove(c)
for o in bpy.context.selected_objects:
    o.select_set(False)
exr.select_set(True); bpy.context.view_layer.objects.active = exr
bpy.ops.object.mode_set(mode="EDIT")
moved = []
for eb in exr.data.edit_bones:
    if eb.parent and eb.parent.name in STRETCH:
        moved.append([eb.name, eb.parent.name]); eb.use_connect = False; eb.parent = exr.data.edit_bones["Shoulder_Root.R"]
bpy.ops.object.mode_set(mode="OBJECT")
for b in exr.data.bones:
    b.inherit_scale = "FULL"
for pb in exr.pose.bones:
    for c in list(pb.constraints):
        pb.constraints.remove(c)
    pb.matrix_basis = Matrix.Identity(4)
    c = pb.constraints.new("COPY_TRANSFORMS"); c.target = rig; c.subtarget = pb.name
LOG["export_rig"] = {"reparented_to_Shoulder_Root": moved, "rest_maxdiff": float(max(np.abs(np.array(exr.data.bones[b.name].matrix_local) - np.array(b.matrix_local)).max() for b in rig.data.bones))}
hs = O["Katana_HandSlot"]; hw = hs.matrix_world.copy()
for m in MESHES:
    m.parent = exr
    for md in m.modifiers:
        if md.type == "ARMATURE":
            md.object = exr
hs.parent = exr; hs.parent_type = "BONE"; hs.parent_bone = "Katana_Socket.R"; bpy.context.view_layer.update(); hs.matrix_world = hw

# ---- model FBX: katana re-parented in memory under Katana_HandSlot (same world matrix -> identity local)
fx_rest(); setact(rig, None); rig["ARM_STRETCH"] = 1.0
for pb in rig.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
scn.frame_set(0)
w = kat.matrix_world.copy(); kat.parent = O["Katana_HandSlot"]; kat.parent_type = "OBJECT"; kat.matrix_parent_inverse = Matrix.Identity(4)
kat.matrix_basis = Matrix.Identity(4); bpy.context.view_layer.update()
LOG["katana_reparent_maxdiff"] = float(np.abs(np.array(kat.matrix_world) - np.array(w)).max())
model_objs = [O[n] for n in FXH + SCAB + ["RArm_Rig", "CAM_FP_Anim"]] + MESHES + [kat]
LOG["model"] = {"fbx": "fbx/CyberArm_v06.fbx", "objects": [o.name for o in model_objs],
                "size_bytes": fbx(os.path.join(OUTD, "fbx", "CyberArm_v06.fbx"), model_objs, False)}

# ---- takes
take_objs = [O[n] for n in FXH + SCAB + ["RArm_Rig"]]
for take, an in TAKES:
    fx_rest()
    a = bpy.data.actions[an]; setact(rig, a)
    sp = bpy.data.actions.get(an + "_ScabbardProxy")
    if sp:
        setact(O["M6_ScabbardProxy_Mouth"], sp)
    cf = bpy.data.actions.get(an + "_CyberFX")          # Combo3: vents (Mech_VentB / C, driven by FX_Cyber) open as in the v06 export
    if cf:
        setact(fxc, cf)
    f0, f1 = (int(round(v)) for v in a.frame_range)
    # CyberFX table of the moves6 takes (FX_Cyber at rest: vents closed, glow at its base level; ARM_STRETCH as keyed by the action)
    if an.startswith("Katana_"):
        for step, suf in ((1.0, ""), (0.25, "_q")):
            rows = ["frame,CF_VentOpen,CF_Glow,emission_strength,ARM_STRETCH"]
            for i in range(int(round((f1 - f0) / step)) + 1):
                f = f0 + i * step; scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
                rows.append("%.2f,%.4f,%.4f,%.4f,%.4f" % (f, fxc["CF_VentOpen"], fxc["CF_Glow"], fxc["CF_GlowBase"] * 1.5 + fxc["CF_Glow"] * 6.0, rig["ARM_STRETCH"]))
            p = os.path.join(OUTD, "fx", "%s_CyberFX%s.csv" % (an, suf)); open(p, "w").write("\n".join(rows) + "\n"); LOG["files"].append("fx/" + os.path.basename(p))
    md = 0.0; still = None                               # export rig vs source rig over the take (armature space, every whole frame)
    for f in range(f0, f1 + 1):
        scn.frame_set(f)
        md = max(md, max(float(np.abs(np.array(exr.pose.bones[b.name].matrix) - np.array(b.matrix)).max()) for b in rig.pose.bones))
        if still is None and abs(rig["ARM_STRETCH"] - 1.0) < 1e-6:
            still = f
    # the exporter writes the static node transforms from the frame current at export time; a stretched pose there (Recover_After1 f0,
    # ARM_STRETCH 1.15) gave a sheared default pose and wrong re-imported keys, so the take is exported from its first unstretched frame
    scn.frame_set(still)
    path = os.path.join(OUTD, "fbx", "CyberArm_v06@%s.fbx" % take)
    LOG["takes"][take] = {"action": an, "frames": [f0, f1], "keys": f1 - f0 + 1, "seconds": round((f1 - f0) / 30.0, 4),
                          "scabbard_layer": sp.name if sp else None, "fbx": "fbx/" + os.path.basename(path), "export_rig_vs_source_maxdiff": md,
                          "static_frame": still, "size_bytes": fbx(path, take_objs, True, f0, f1, take)}

# ---- FX tables: copy unchanged + compare with the effect layers stored in this file
copied = []
for src, pref in ((SRC_C3, "Combo3_"), (SRC_M6, "Katana_")):
    for fn in sorted(os.listdir(src)):
        if fn.endswith(".csv") and fn.startswith(pref):
            shutil.copy2(os.path.join(src, fn), os.path.join(OUTD, "fx", fn)); copied.append(fn)
for fn in sorted(os.listdir(SRC_V6)):
    if fn.endswith(".csv"):
        shutil.copy2(os.path.join(SRC_V6, fn), os.path.join(OUTD, "fx", fn)); copied.append(fn)
shutil.copy2(os.path.join(SRC_C3, "fx_tables.json"), os.path.join(OUTD, "fx", "fx_tables_combo3.json"))
shutil.copy2(os.path.join(SRC_M6, "fx_tables.json"), os.path.join(OUTD, "fx", "fx_tables_moves6.json"))
LOG["fx_copied"] = copied
cmp = {}
for take, an in TAKES:
    for suf, ob in (("_CamFX", "FX_CamShake"), ("_BodyFX", "FX_Body")):
        p = os.path.join(OUTD, "fx", "%s%s_q.csv" % (an, suf))
        fa = bpy.data.actions.get(an + suf)
        if not (os.path.exists(p) and fa):
            cmp[an + suf] = "missing"; continue
        setact(O[ob], fa); o = O[ob]; md = 0.0; n = 0
        for row in csv.DictReader(open(p)):
            f = float(row["frame"]); scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
            r = [math.degrees(v) for v in o.rotation_euler]; l = list(o.location)
            if suf == "_CamFX":
                got = [r[0], -r[1], -r[2]] + ([l[2]] if "z_m" in row else [])          # combo3 tables have no z column
                ref = [float(row[k]) for k in ("pitch_deg", "yaw_deg", "roll_deg", "z_m") if k in row]
            else:
                got = r + l; ref = [float(row[k]) for k in ("rx_deg", "ry_deg", "rz_deg", "x_m", "y_m", "z_m")]
            md = max(md, max(abs(x - y) for x, y in zip(got, ref))); n += 1
        cmp[an + suf] = {"rows": n, "max_abs_diff": round(md, 7)}
        setact(O[ob], None)
LOG["fx_tables_vs_file"] = cmp

# ---- textures
tex = {}
for img in bpy.data.images:
    if img.name in ("Render Result", "Viewer Node"):
        continue
    dst = os.path.join(OUTD, "textures", img.name + ".png")
    if img.packed_file:
        img.filepath_raw = dst; img.file_format = "PNG"; img.save(filepath=dst)
        tex[img.name] = {"file": "textures/" + os.path.basename(dst), "source": "packed in CyberArm_v06.blend", "size": list(img.size), "colorspace": img.colorspace_settings.name}
    elif img.filepath:
        src = bpy.path.abspath(img.filepath); shutil.copy2(src, dst)
        tex[img.name] = {"file": "textures/" + os.path.basename(dst), "source": os.path.relpath(src, ART), "size": list(img.size), "colorspace": img.colorspace_settings.name}
LOG["textures"] = tex

# ---- materials -> URP Lit
def node_inputs(mat):
    b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    links = {(l.to_node.name, l.to_socket.name): l.from_node for l in mat.node_tree.links}
    def tex_of(sock):
        n = links.get((b.name, sock))
        while n is not None and n.type != "TEX_IMAGE":
            ins = [l.from_node for l in mat.node_tree.links if l.to_node == n]
            n = ins[0] if ins else None
        return n.image.name if n is not None else None
    return b, tex_of


mats = {}
for o in MESHES + [kat]:
    for s in o.material_slots:
        m = s.material
        if not m or m.name in mats:
            continue
        b, tex_of = node_inputs(m)
        rough = b.inputs["Roughness"].default_value
        em_col = list(b.inputs["Emission Color"].default_value[:3]); em_str = b.inputs["Emission Strength"].default_value
        drv = [f.driver.expression for f in (m.node_tree.animation_data.drivers if m.node_tree.animation_data else [])]
        mats[m.name] = {"used_by": sorted({x.name for x in MESHES + [kat] if any(ss.material == m for ss in x.material_slots)}),
                        "base_color_linear": [round(x, 4) for x in b.inputs["Base Color"].default_value[:3]],
                        "base_color_texture": tex_of("Base Color"), "metallic": round(b.inputs["Metallic"].default_value, 4),
                        "metallic_roughness_texture": tex_of("Metallic") or tex_of("Roughness"),
                        "roughness": round(rough, 4), "smoothness": round(1.0 - rough, 4), "normal_texture": tex_of("Normal"),
                        "emission_color_linear": [round(x, 4) for x in em_col], "emission_strength_blender": round(em_str, 4),
                        "emission_texture": tex_of("Emission Color"), "emission_driver": drv}
json.dump({"note": "URP Lit: Base Map colour = base_color_linear (linear; Unity colour pickers are sRGB - convert, or set via script in linear), "
                   "Metallic / Smoothness = values below (smoothness = 1 - roughness; source alpha of the metallic map if a texture is given), "
                   "Normal Map = normal_texture (OpenGL +Y, import as Normal map), Emission = HDR colour x strength.  Glow strength follows "
                   "fx/<action>_CyberFX.csv emission_strength (= CF_GlowBase*1.5 + CF_Glow*6, the driver of the Blender file); Blender strength 1 ~ "
                   "Unity intensity 0 EV (tune by eye, not checked in Unity).  Chrome needs a reflection probe.",
           "materials": mats}, open(os.path.join(OUTD, "materials_urp.json"), "w"), indent=1)
LOG["materials"] = sorted(mats)

# ---- events
ev = json.load(open(os.path.join(SRC_M6, "events.json")))
json.dump({"fps": 30, "take_names": {t: a for t, a in TAKES},
           "sword_parent": [{"take": "Katana_Draw", "frame": 0, "katana_parent": "Katana_HandSlot", "from": "Katana_ScabbardSlot",
                             "note": "the take starts with the katana already in the hand (moves6: hand influence 1 from f0; scabbard only before f0)"},
                            {"take": "Katana_Sheathe", "frame": 19, "katana_parent": "Katana_ScabbardSlot", "from": "Katana_HandSlot",
                             "note": "moves6: Child Of hand 1 -> 0 between f18 and f19; from f19 the katana stays in the scabbard"}],
           "reparent_rule": "Set Katana_Cyber_v01.parent = <slot> with localPosition = 0, localRotation = identity, localScale = 1 "
                            "(both slots are placed at the katana origin; worldPositionStays = false)",
           "loops": ev["loops"], "loop_note": "inclusive frame ranges of the take to loop (moves6 v05 events.json)",
           "source_events": "Anim/Katana/moves6/anim_v05/unity_export/events.json"}, open(os.path.join(OUTD, "events.json"), "w"), indent=1)
json.dump(LOG, open(os.path.join(OUTD, "evidence", "export_log.json"), "w"), indent=1)
print("UAX_DONE dirty=%s" % bpy.data.is_dirty, json.dumps(LOG["fx_tables_vs_file"])[:1500])
