"""Sample the moves6 v05 file (read-only): for every arm action Katana_* (with its _CamFX / _BodyFX / _ScabbardProxy / _SwordParent layers
assigned as the moves6 tools do), every 0.25 frame: the katana world matrix expressed in the armature space of RArm_Rig, the armature-space
pose matrix of every bone of that file's rig and the scabbard socket in armature space.  CyberArm_v08b carries the same 27 rig bones (same names);
tools/ua_check.py replays the arm action there and places the katana from these matrices (in CyberArm_v08b the katana is parented to
Katana_Socket.R, while in moves6 it switches between hand and scabbard - Draw f<0, Sheathe f>=19).  'fx_rest': world matrices of the rig, the
FX empties, the scabbard mouth / socket and the game camera with every effect / scabbard layer removed (compared with CyberArm_v08b in ua_build.py).
  blender -b --factory-startup --disable-autoexec <ArtSource>/Anim/Katana/moves6/Moves6_anim_v05.blend --python tools/ua_m6_sample.py -- OUT.json"""
import bpy, sys, json, math
OUT = sys.argv[sys.argv.index("--") + 1]
scn = bpy.context.scene; rig = bpy.data.objects["RArm_Rig"]; kat = bpy.data.objects["Katana_Cyber_v01"]


def assign(ob, a):
    if ob.animation_data is None:
        ob.animation_data_create()
    ob.animation_data.action = a
    if a is not None:
        ob.animation_data.action_slot = a.slots[0]


ARM = sorted(a.name for a in bpy.data.actions if a.name.startswith("Katana_") and not a.name.endswith(("_CamFX", "_BodyFX", "_ScabbardProxy", "_SwordParent")))
out = {"file": bpy.data.filepath, "step": 0.25, "bones": [b.name for b in rig.data.bones], "actions": {}}
for an in ARM:
    a = bpy.data.actions[an]; assign(rig, a)
    for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("M6_ScabbardProxy_Mouth", "_ScabbardProxy"), ("Katana_Cyber_v01", "_SwordParent")):
        assign(bpy.data.objects[ob], bpy.data.actions.get(an + suf))
    f0, f1 = a.frame_range; rows = []
    for i in range(int(round((f1 - f0) * 4)) + 1):
        f = f0 + i / 4.0; scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
        K = rig.matrix_world.inverted() @ kat.matrix_world
        hand = [c.influence for c in kat.constraints if c.name == "M6_ChildOf_Hand"]
        S = rig.matrix_world.inverted() @ bpy.data.objects["M6_ScabbardSocket"].matrix_world
        rows.append({"f": round(f, 2), "K": [list(r) for r in K], "S": [list(r) for r in S], "hand_influence": hand[0] if hand else None,
                     "stretch": rig.get("ARM_STRETCH", 1.0), "pose": {b.name: [list(r) for r in b.matrix] for b in rig.pose.bones}})
    out["actions"][an] = rows
    print("M6S", an, len(rows), flush=True)
out["rig_rest"] = {"bones": {b.name: {"parent": b.parent.name if b.parent else None, "matrix_local": [list(r) for r in b.matrix_local],
                                       "inherit_scale": b.inherit_scale, "use_connect": b.use_connect} for b in rig.data.bones},
                   "pose_constraints": {pb.name: [[c.type, c.name, getattr(c, "subtarget", "")] for c in pb.constraints] for pb in rig.pose.bones},
                   "object_constraints": [[c.type, c.name] for c in rig.constraints],
                   "drivers": sorted([f.data_path, f.array_index, f.driver.type, f.driver.expression] for f in rig.animation_data.drivers),
                   "props": sorted(rig.keys())}
for ob in ("RArm_Rig", "FX_CamShake", "FX_Body", "M6_ScabbardProxy_Mouth", "Katana_Cyber_v01"):
    assign(bpy.data.objects[ob], None)
for ob in ("FX_CamShake", "FX_Body"):                # effect layers at rest = identity (every _CamFX / _BodyFX table starts at 0)
    bpy.data.objects[ob].matrix_basis = bpy.data.objects[ob].matrix_basis.Identity(4)
for c in kat.constraints:                         # rest = the katana in the hand (as the file is saved between actions)
    c.influence = 1.0 if c.name == "M6_ChildOf_Hand" else 0.0
scn.frame_set(0)
out["fx_rest"] = {n: [list(r) for r in bpy.data.objects[n].matrix_world] for n in ("RArm_Rig", "FX_CamBase", "FX_CamShake", "FX_BodyBase", "FX_Body",
                                                                                    "M6_ScabbardProxy_Mouth", "M6_ScabbardSocket", "CAM_FP_Anim")}
out["scabbard_objects"] = {n: {"parent": bpy.data.objects[n].parent.name, "matrix_parent_inverse": [list(r) for r in bpy.data.objects[n].matrix_parent_inverse],
                                "matrix_basis": [list(r) for r in bpy.data.objects[n].matrix_basis]} for n in ("M6_ScabbardProxy_Mouth", "M6_ScabbardSocket")}
json.dump(out, open(OUT, "w"))
print("M6S_DONE", len(ARM))
