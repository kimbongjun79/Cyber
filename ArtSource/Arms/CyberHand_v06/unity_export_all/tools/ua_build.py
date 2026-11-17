"""Build CyberArm_v06_allmotions.blend: CyberArm_v06.blend (opened read-only, saved under a new name) + every moves6 v05 action.
  blender -b --factory-startup --disable-autoexec ../CyberArm_v06.blend --python tools/ua_build.py -- <MOVES6.blend> <m6_samples.json> <OUT.blend> <LOG.json>
Mesh, rig, bones, constraints, drivers and the Combo3 actions of v06 are not changed.  Added:
  - from the moves6 file: the 13 arm actions Katana_*, their _CamFX / _BodyFX layers, Katana_Draw/Sheathe_ScabbardProxy (scabbard mouth motion) and
    Katana_Draw/Sheathe_SwordParent (katana Child Of influence keys, kept for reference: in this file the katana stays on Katana_Socket.R), fake user;
  - empties M6_ScabbardProxy_Mouth (child of FX_Body, as in moves6) and M6_ScabbardSocket (child of the mouth), with the moves6 parent inverse / basis;
  - empties Katana_HandSlot (child of bone Katana_Socket.R) and Katana_ScabbardSlot (child of M6_ScabbardSocket) = where the katana origin sits in the
    hand / in the scabbard (from the moves6 samples); Unity re-parents the katana between them with an identity local transform.
Checks written to LOG: rig compatibility (bone names / parents / rest matrices / constraints / drivers vs the moves6 rig), FX / camera rest matrices
vs moves6, katana-in-hand offset v06 vs moves6, scabbard offset constancy."""
import bpy, sys, json, os
import numpy as np
from mathutils import Matrix
args = sys.argv[sys.argv.index("--") + 1:]
M6F, SAMP, OUT, LOGP = [os.path.abspath(a) for a in args[:4]]
S = json.load(open(SAMP))
rig = bpy.data.objects["RArm_Rig"]; kat = bpy.data.objects["Katana_Cyber_v01"]; scn = bpy.context.scene
LOG = {"source_blend": bpy.data.filepath, "moves6_blend": M6F}
mx = lambda m: np.array([list(r) for r in m], dtype=float)

# ---- append the actions (no objects are appended: the scabbard empties are rebuilt below, so no moves6 FX / rig copies come along)
with bpy.data.libraries.load(M6F, link=False) as (src, dst):
    want = [n for n in src.actions if n.startswith("Katana_")]
    clash = [n for n in want if n in bpy.data.actions]
    dst.actions = [n for n in want if n not in clash]
for a in dst.actions:
    a.use_fake_user = True
LOG["appended_actions"] = sorted(a.name for a in dst.actions); LOG["name_clashes"] = clash

# ---- rig compatibility: the moves6 rig (rest data recorded by ua_m6_sample.py) vs this rig
RR = S["rig_rest"]; RB = rig.data.bones
shared = [b for b in RR["bones"] if b in RB]
v06_drv = sorted([f.data_path, f.array_index, f.driver.type, f.driver.expression] for f in rig.animation_data.drivers)
LOG["rig_compat"] = {
    "moves6_bones": len(RR["bones"]), "v06_bones": len(RB), "missing_in_v06": [b for b in RR["bones"] if b not in RB],
    "v06_only": [b.name for b in RB if b.name not in RR["bones"]],
    "rest_matrix_maxdiff": float(max(np.abs(mx(RB[b].matrix_local) - np.array(RR["bones"][b]["matrix_local"])).max() for b in shared)),
    "parent_diff": [b for b in shared if (RB[b].parent.name if RB[b].parent else None) != RR["bones"][b]["parent"]],
    "inherit_scale_or_connect_diff": [b for b in shared if RB[b].inherit_scale != RR["bones"][b]["inherit_scale"] or RB[b].use_connect != RR["bones"][b]["use_connect"]],
    "pose_constraint_diff": [b for b in shared if [[c.type, c.name, getattr(c, "subtarget", "")] for c in rig.pose.bones[b].constraints] != RR["pose_constraints"][b]],
    "object_constraints_same": [[c.type, c.name] for c in rig.constraints] == RR["object_constraints"],
    "drivers_only_v06": [d for d in v06_drv if d not in RR["drivers"]], "drivers_only_moves6": [d for d in RR["drivers"] if d not in v06_drv],
    "props_only_moves6": [p for p in RR["props"] if p not in rig.keys()]}

# ---- FX / camera rest: remove every effect layer here and compare with the moves6 rest matrices
for ob in ("FX_CamShake", "FX_Body", "FX_Cyber", "RArm_Rig"):
    bpy.data.objects[ob].animation_data.action = None
for ob in ("FX_CamShake", "FX_Body"):                # effect layers at rest = identity (every _CamFX / _BodyFX table starts at 0)
    bpy.data.objects[ob].matrix_basis = Matrix.Identity(4)
scn.frame_set(0)
LOG["fx_rest_maxdiff"] = {n: float(np.abs(mx(bpy.data.objects[n].matrix_world) - np.array(S["fx_rest"][n])).max())
                          for n in ("RArm_Rig", "FX_CamBase", "FX_CamShake", "FX_BodyBase", "FX_Body", "CAM_FP_Anim")}

# ---- scabbard empties (moves6 parent inverse / basis), then the katana slots
def empty(name, parent, kind, size):
    o = bpy.data.objects.get(name) or bpy.data.objects.new(name, None)
    if o.name not in scn.collection.objects:
        scn.collection.objects.link(o)
    o.empty_display_type = kind; o.empty_display_size = size
    o.parent = parent
    return o


SO = S["scabbard_objects"]
mouth = empty("M6_ScabbardProxy_Mouth", bpy.data.objects["FX_Body"], "ARROWS", 0.08)
mouth.rotation_mode = "QUATERNION"
mouth.matrix_parent_inverse = Matrix(SO["M6_ScabbardProxy_Mouth"]["matrix_parent_inverse"])
sb = Matrix(SO["M6_ScabbardProxy_Mouth"]["matrix_basis"])
mouth.location, mouth.rotation_quaternion, mouth.scale = sb.to_translation(), sb.to_quaternion(), (1.0, 1.0, 1.0)
sock = empty("M6_ScabbardSocket", mouth, "PLAIN_AXES", 0.04)
sock.matrix_parent_inverse = Matrix(SO["M6_ScabbardSocket"]["matrix_parent_inverse"]); sock.matrix_basis = Matrix(SO["M6_ScabbardSocket"]["matrix_basis"])
bpy.context.view_layer.update()
LOG["scabbard_rest_maxdiff"] = {n: float(np.abs(mx(bpy.data.objects[n].matrix_world) - np.array(S["fx_rest"][n])).max())
                                for n in ("M6_ScabbardProxy_Mouth", "M6_ScabbardSocket")}
# the moves6 rest basis of the mouth is the Draw f0 / Sheathe f0-8 value (keys) - recorded for the report
LOG["scabbard_mouth_rest_basis"] = [list(r) for r in sb]

# katana relative to the socket bone: moves6 (every hand sample) vs this file
PB = rig.pose.bones
inv = np.linalg.inv
rel_m6 = []; rel_scab = []
for an, rows in S["actions"].items():
    for r in rows:
        K = np.array(r["K"]); sp = np.array(r["pose"]["Katana_Socket.R"])
        if r["hand_influence"] is not None and r["hand_influence"] > 0.999:
            rel_m6.append(inv(sp) @ K)
        elif r["hand_influence"] is not None and r["hand_influence"] < 0.001:
            rel_scab.append(inv(np.array(r["S"])) @ K)
rel_m6 = np.array(rel_m6); rel_scab = np.array(rel_scab)
a3 = bpy.data.actions["Combo3_Attack3"]; rig.animation_data.action = a3; rig.animation_data.action_slot = a3.slots[0]; scn.frame_set(0)
rel_v06 = inv(mx(PB["Katana_Socket.R"].matrix)) @ (inv(mx(rig.matrix_world)) @ mx(kat.matrix_world))
LOG["katana_in_hand"] = {"moves6_samples": int(len(rel_m6)), "moves6_spread": float(np.abs(rel_m6 - rel_m6[0]).max()),
                         "v06_vs_moves6_maxdiff": float(np.abs(rel_v06 - rel_m6[0]).max()), "v06_rel_socket": rel_v06.round(6).tolist()}
LOG["katana_in_scabbard"] = {"moves6_samples": int(len(rel_scab)), "spread": float(np.abs(rel_scab - rel_scab[0]).max()) if len(rel_scab) else None,
                             "rel_socket": rel_scab[0].round(6).tolist() if len(rel_scab) else None}
hs = empty("Katana_HandSlot", rig, "PLAIN_AXES", 0.03); hs.parent_type = "BONE"; hs.parent_bone = "Katana_Socket.R"
bpy.context.view_layer.update()
# a bone-parented object's world = rig @ bone pose (tail) @ parent_inverse @ basis; set the world matrix directly = the katana's (same pose)
hs.matrix_world = kat.matrix_world.copy()
ss = empty("Katana_ScabbardSlot", sock, "PLAIN_AXES", 0.03); ss.matrix_parent_inverse = Matrix.Identity(4); ss.matrix_basis = Matrix(rel_scab[0].tolist())
bpy.context.view_layer.update()
LOG["handslot_vs_katana_maxdiff"] = float(np.abs(mx(hs.matrix_world) - mx(kat.matrix_world)).max())
LOG["slots"] = {"Katana_HandSlot": "child of RArm_Rig bone Katana_Socket.R; world = katana origin in the hand (v06 grip)",
                "Katana_ScabbardSlot": "child of M6_ScabbardSocket; local = moves6 katana-in-scabbard offset"}

# ---- leave the file as v06 was saved (Combo3 actions on the rig / FX), the new actions on fake users
for ob, suf in (("RArm_Rig", ""), ("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX")):
    a = bpy.data.actions["Combo3_Recover_After2" + suf]; o = bpy.data.objects[ob]; o.animation_data.action = a; o.animation_data.action_slot = a.slots[0]
scn.frame_set(0)
bpy.ops.wm.save_as_mainfile(filepath=OUT, relative_remap=True, compress=False)
LOG["out"] = OUT; LOG["images"] = {i.name: i.filepath for i in bpy.data.images}
json.dump(LOG, open(LOGP, "w"), indent=1)
print("UA_BUILD_DONE", json.dumps({k: LOG[k] for k in ("rig_compat", "fx_rest_maxdiff", "scabbard_rest_maxdiff", "katana_in_hand", "katana_in_scabbard",
                                                         "handslot_vs_katana_maxdiff")})[:3000])
