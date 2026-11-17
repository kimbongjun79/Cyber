"""Sample the moves6 v05 file (read-only): for every arm action Katana_* (with its _CamFX / _BodyFX / _ScabbardProxy / _SwordParent layers
assigned as the moves6 tools do), every 0.25 frame: the katana world matrix expressed in the armature space of RArm_Rig, and the armature-space
pose matrix of every bone of that file's rig.  The CyberArm files carry the same rig (same bone names); tools/c8b_check.py / c8b_build.py replay
the arm action there and place the katana from these matrices (in the CyberArm files the katana is parented to Katana_Socket.R, while in
moves6 it switches between hand and scabbard - Draw f<0, Sheathe f>=19).
  blender -b --factory-startup --disable-autoexec <ArtSource>/Anim/Katana/moves6/Moves6_anim_v05.blend --python tools/c8b_m6_sample.py -- OUT.json"""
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
        rows.append({"f": round(f, 2), "K": [list(r) for r in K], "hand_influence": hand[0] if hand else None, "stretch": rig.get("ARM_STRETCH", 1.0),
                     "pose": {b.name: [list(r) for r in b.matrix] for b in rig.pose.bones}})
    out["actions"][an] = rows
    print("M6S", an, len(rows), flush=True)
json.dump(out, open(OUT, "w"))
print("M6S_DONE", len(ARM))
