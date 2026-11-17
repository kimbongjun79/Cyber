"""Re-import every exported FBX into an empty scene (Blender's FBX importer) and record what a game engine would get.
  blender -b --factory-startup --python tools/ua_fbx_check.py -- OUT.json [--ref REOPEN.json EVENTS.json] fbx/*.fbx
Per file: objects (type / parent / parent bone), armature bones, meshes (triangles, materials), takes (imported actions = FBX AnimStacks),
key frame range per take, bones with keys, bones whose keys change (Mech_* listed), animated empties.  With --ref (tools/ua_reopen.py output
of the .blend and events.json for the take -> action names): every whole frame of the imported take vs the Blender evaluation, max abs
difference of the armature-space pose matrices of all bones (metres / matrix units) and of the scabbard socket world matrix."""
import bpy, sys, os, json
import numpy as np
args = sys.argv[sys.argv.index("--") + 1:]; OUT = args[0]; FILES = args[1:]
REF = None
if "--ref" in args:
    i = args.index("--ref"); REF = json.load(open(args[i + 1])); TAKE2ACT = json.load(open(args[i + 2]))["take_names"]
    FILES = [f for f in FILES if f not in args[i:i + 3]]
res = {}


def fcurves(a):
    return [fc for lay in a.layers for st in lay.strips for cb in st.channelbags for fc in cb.fcurves]


for p in FILES:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    before = set(bpy.data.actions.keys())
    bpy.ops.import_scene.fbx(filepath=p, use_anim=True, automatic_bone_orientation=False, ignore_leaf_bones=False)
    r = {"objects": {o.name: {"type": o.type, "parent": o.parent.name if o.parent else None, "parent_bone": o.parent_bone or None}
                     for o in bpy.data.objects}, "scene_fps": bpy.context.scene.render.fps}
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    r["bones"] = len(arm[0].data.bones) if arm else 0
    r["mech_bones"] = sorted(b.name for b in arm[0].data.bones if b.name.startswith("Mech_")) if arm else []
    r["meshes"] = {o.name: {"tris": sum(len(q.vertices) - 2 for q in o.data.polygons), "materials": [m.name for m in o.data.materials if m],
                            "vgroups": len(o.vertex_groups), "armature_mod": any(m.type == "ARMATURE" for m in o.modifiers)} for o in bpy.data.objects if o.type == "MESH"}
    takes = {}
    for a in bpy.data.actions:
        if a.name in before:
            continue
        fcs = fcurves(a)
        bones = {}
        objs = set()
        for fc in fcs:
            if fc.data_path.startswith("pose.bones["):
                b = fc.data_path.split('"')[1]
                vals = [k.co[1] for k in fc.keyframe_points]
                bones.setdefault(b, 0.0); bones[b] = max(bones[b], (max(vals) - min(vals)) if vals else 0.0)
        users = [o.name for o in bpy.data.objects if o.animation_data and o.animation_data.action == a]
        obj_change = max(((max(k.co[1] for k in fc.keyframe_points) - min(k.co[1] for k in fc.keyframe_points))
                          for fc in fcs if not fc.data_path.startswith("pose.bones[") and len(fc.keyframe_points)), default=0.0)
        kf = [k.co[0] for fc in fcs for k in fc.keyframe_points]
        takes[a.name] = {"fcurves": len(fcs), "frame_range": [min(kf), max(kf)] if kf else None, "keys_per_curve_max": max((len(fc.keyframe_points) for fc in fcs), default=0),
                         "bones_keyed": len(bones), "bones_changing": sum(1 for v in bones.values() if v > 1e-6), "object_curve_change_max": round(obj_change, 6),
                         "mech_changing": sorted(b for b, v in bones.items() if b.startswith("Mech_") and v > 1e-6), "used_by": users}
    if REF and arm and takes:
        take = os.path.basename(p).split("@")[1][:-4]; ref = REF["poses"][TAKE2ACT[take]]; rg = arm[0]
        sock = bpy.data.objects.get("M6_ScabbardSocket"); md = 0.0; ms = 0.0; per = {}
        for i, rr in enumerate(ref):
            bpy.context.scene.frame_set(i + 1)                 # the importer starts the take at frame 1
            for b in rg.pose.bones:
                d = float(np.abs(np.array(b.matrix) - np.array(rr[b.name])).max())
                md = max(md, d); per[b.name] = max(per.get(b.name, 0.0), d)
            if sock:                                           # relative to the armature (the FX layers are at rest in the FBX)
                ms = max(ms, float(np.abs(np.array(rg.matrix_world.inverted() @ sock.matrix_world) - np.array(rr["_socket_rig"])).max()))
        r["vs_blend"] = {"frames": len(ref), "pose_matrix_maxdiff": md, "scabbard_socket_in_rig_maxdiff": ms,
                         "worst_bones": sorted(([k, v] for k, v in per.items()), key=lambda x: -x[1])[:8]}
    r["takes"] = takes
    res[os.path.basename(p)] = r
    print("UAF", os.path.basename(p), r["bones"], len(r["meshes"]), {k: (v["frame_range"], v["bones_keyed"], v["bones_changing"]) for k, v in takes.items()}, flush=True)
json.dump(res, open(OUT, "w"), indent=1)
print("UAF_DONE", len(res))
