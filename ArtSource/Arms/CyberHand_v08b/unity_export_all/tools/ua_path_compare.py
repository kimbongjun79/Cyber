"""Controller re-use check: import the v06 and v08b model FBX files and compare the hierarchy path of every node / bone (what Unity binds
animation curves to) and the take names of the take FBX files.
  blender -b --factory-startup --python tools/ua_path_compare.py -- OUT.json V06_FBX_DIR V08B_FBX_DIR"""
import bpy, sys, os, json
OUT, D6, D8 = sys.argv[sys.argv.index("--") + 1:][:3]


def paths(p):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=p, use_anim=True, automatic_bone_orientation=False, ignore_leaf_bones=False)
    out = {}
    for o in bpy.data.objects:
        chain = []; x = o
        while x is not None:
            chain.append(x.name); x = x.parent
        if o.parent_bone:
            pb = o.parent.data.bones[o.parent_bone]; bc = []
            while pb is not None:
                bc.append(pb.name); pb = pb.parent
            chain = chain[:1] + bc + chain[1:]
        out[o.name] = "/".join(reversed(chain))
        if o.type == "ARMATURE":
            for b in o.data.bones:
                bc = []; pb = b
                while pb is not None:
                    bc.append(pb.name); pb = pb.parent
                out["bone:" + b.name] = "/".join(reversed(chain)) + "/" + "/".join(reversed(bc))
    stacks = sorted({a.name.split("|")[-1] for a in bpy.data.actions})
    return out, stacks


m6, _ = paths(os.path.join(D6, "CyberArm_v06.fbx")); m8, _ = paths(os.path.join(D8, "CyberArm_v08b.fbx"))
shared = sorted(set(m6) & set(m8))
res = {"v06_nodes": len(m6), "v08b_nodes": len(m8), "shared": len(shared), "path_diff": [[k, m6[k], m8[k]] for k in shared if m6[k] != m8[k]],
       "only_v06": sorted(set(m6) - set(m8)), "only_v08b": sorted(set(m8) - set(m6)), "takes": {}}
for fn in sorted(os.listdir(D6)):
    if "@" in fn:
        t = fn.split("@")[1][:-4]; f8 = os.path.join(D8, "CyberArm_v08b@%s.fbx" % t)
        _, s6 = paths(os.path.join(D6, fn)); _, s8 = paths(f8) if os.path.exists(f8) else (None, None)
        res["takes"][t] = {"v06_stacks": s6, "v08b_stacks": s8, "same": s6 == s8}
json.dump(res, open(OUT, "w"), indent=1)
print("PATHS_DONE", json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in res.items() if k != "takes"}),
      "takes_same", sum(v["same"] for v in res["takes"].values()), "/", len(res["takes"]))
