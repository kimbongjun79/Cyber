"""Repeatability: import the take FBX files of two export runs (same file names in DIR_A and DIR_B) and compare the armature-space pose matrix of
every bone at every key frame, plus the scabbard socket; prints / writes the max abs difference per file.
  blender -b --factory-startup --python tools/ua_fbx_pair.py -- OUT.json DIR_A DIR_B"""
import bpy, sys, os, json
import numpy as np
OUT, DA, DB = sys.argv[sys.argv.index("--") + 1:][:3]


def sample(p):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=p, use_anim=True, automatic_bone_orientation=False, ignore_leaf_bones=False)
    rg = next(o for o in bpy.data.objects if o.type == "ARMATURE"); sock = bpy.data.objects.get("M6_ScabbardSocket")
    kf = [k.co[0] for a in bpy.data.actions for lay in a.layers for st in lay.strips for cb in st.channelbags for fc in cb.fcurves for k in fc.keyframe_points]
    rows = []
    for f in range(int(min(kf)), int(max(kf)) + 1):
        bpy.context.scene.frame_set(f)
        rows.append(np.array([np.array(b.matrix) for b in rg.pose.bones] + [np.array(rg.matrix_world.inverted() @ sock.matrix_world)]))
    return np.array(rows)


res = {}
for fn in sorted(f for f in os.listdir(DA) if "@" in f and f.endswith(".fbx")):
    A, B = sample(os.path.join(DA, fn)), sample(os.path.join(DB, fn))
    res[fn] = {"frames": [len(A), len(B)], "max_abs_diff": float(np.abs(A - B).max()) if A.shape == B.shape else "shape differs"}
    print("PAIR", fn, res[fn], flush=True)
json.dump({"dir_a": DA, "dir_b": DB, "files": res, "max": max(v["max_abs_diff"] for v in res.values())}, open(OUT, "w"), indent=1)
print("PAIR_DONE", max(v["max_abs_diff"] for v in res.values()))
