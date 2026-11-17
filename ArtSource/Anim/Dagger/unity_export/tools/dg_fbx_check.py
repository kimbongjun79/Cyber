"""Re-import check of the hand-off FBXs in an empty scene (Blender FBX importer).
  blender -b --factory-startup --python dg_fbx_check.py -- <abs unity_export dir>
Model: node / bone names, triangle counts.  Take: AnimStack count, per whole frame armature-space pose matrices of every bone and the
Dagger_HandSlot (rig space) against evidence/ref_pose.json (Blender evaluation of the export rig; the importer starts at frame 1).
Dagger: triangles, bbox, origin.  Writes evidence/fbx_check.json."""
import bpy, sys, os, json
import numpy as np
D = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
ref = json.load(open(os.path.join(D, "evidence", "ref_pose.json")))
R = {}


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


clear(); bpy.ops.import_scene.fbx(filepath=os.path.join(D, "fbx", "LArm_v08b.fbx"))
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
R["model"] = {"objects": sorted(o.name for o in bpy.data.objects), "bones": len(arm.data.bones),
              "mesh_tris": {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH"},
              "dagger_parent": bpy.data.objects["Dagger_v01"].parent.name if "Dagger_v01" in bpy.data.objects and bpy.data.objects["Dagger_v01"].parent else None}
clear(); bpy.ops.import_scene.fbx(filepath=os.path.join(D, "fbx", "LArm_v08b@Dagger_Throw_L.fbx"))
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); scn = bpy.context.scene
R["take"] = {"actions": [a.name for a in bpy.data.actions], "frame_range": list(arm.animation_data.action.frame_range) if arm.animation_data and arm.animation_data.action else None}
hs = bpy.data.objects.get("Dagger_HandSlot")
worst = 0.0; worst_at = None; slot = 0.0; nb = 0; per = {}; pos = 0.0; rot = 0.0
start = int(round(R["take"]["frame_range"][0])) if R["take"]["frame_range"] else 1
for f, bones in ref["frames"].items():
    scn.frame_set(start + int(f))
    for n, m in bones.items():
        if n.startswith("__"):
            continue
        if n not in arm.pose.bones:
            continue
        nb += 1
        A = np.array(arm.pose.bones[n].matrix); Bm = np.array(m)
        d = float(np.abs(A - Bm).max()); per[n] = max(per.get(n, 0.0), d)
        pos = max(pos, float(np.abs(A[:3, 3] - Bm[:3, 3]).max()))
        na = A[:3, :3] / np.linalg.norm(A[:3, :3], axis=0); nb_ = Bm[:3, :3] / np.linalg.norm(Bm[:3, :3], axis=0)
        rot = max(rot, float(np.abs(na - nb_).max()))
        if d > worst:
            worst, worst_at = d, (f, n)
    if hs:
        slot = max(slot, float(np.abs(np.array(arm.matrix_world.inverted() @ hs.matrix_world) - np.array(bones["__Dagger_HandSlot_rigspace"])).max()))
R["take"].update({"bones_compared_per_frame": nb // max(1, len(ref["frames"])), "frames": len(ref["frames"]), "pose_maxdiff": worst, "pose_maxdiff_at": worst_at,
                  "hand_slot_maxdiff": slot, "head_position_maxdiff_m": pos, "unit_axes_maxdiff": rot, "per_bone_over_1e-3": {k: v for k, v in sorted(per.items(), key=lambda x: -x[1]) if v > 1e-3}})
clear(); bpy.ops.import_scene.fbx(filepath=os.path.join(D, "fbx", "Dagger_v01.fbx"))
d = next(o for o in bpy.data.objects if o.type == "MESH")
P = np.array([list(d.matrix_world @ v.co) for v in d.data.vertices])
R["dagger"] = {"name": d.name, "tris": sum(len(p.vertices) - 2 for p in d.data.polygons), "bbox_min": P.min(0).tolist(), "bbox_max": P.max(0).tolist(),
               "origin_world": list(d.matrix_world.translation), "materials": [m.name for m in d.data.materials]}
json.dump(R, open(os.path.join(D, "evidence", "fbx_check.json"), "w"), indent=1)
print("FBXCHK", json.dumps({"model_bones": R["model"]["bones"], "tris": R["model"]["mesh_tris"], "take": {k: R["take"][k] for k in ("frames", "pose_maxdiff", "pose_maxdiff_at", "hand_slot_maxdiff", "bones_compared_per_frame", "head_position_maxdiff_m", "unit_axes_maxdiff", "per_bone_over_1e-3")}, "dagger": R["dagger"]}))
