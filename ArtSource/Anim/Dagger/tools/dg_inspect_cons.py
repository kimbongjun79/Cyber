"""Read-only: every RNA property of every constraint on RArm_Rig (object + pose bones), plus action fcurve value ranges.
  blender -b --factory-startup --disable-autoexec <v08b.blend> --python dg_inspect_cons.py -- OUT.json"""
import sys, json
import bpy

out = sys.argv[sys.argv.index("--") + 1:][0]
rig = bpy.data.objects["RArm_Rig"]


def props(c):
    d = {}
    for p in c.bl_rna.properties:
        if p.identifier in ("rna_type",):
            continue
        try:
            v = getattr(c, p.identifier)
        except Exception:
            continue
        if hasattr(v, "name") and hasattr(v, "bl_rna"):
            v = "ID:" + v.name
        elif hasattr(v, "__len__") and not isinstance(v, str):
            try:
                v = [round(x, 6) if isinstance(x, float) else x for x in v]
            except Exception:
                v = str(v)
        elif isinstance(v, float):
            v = round(v, 6)
        d[p.identifier] = v
    return d


D = {"object": [props(c) for c in rig.constraints], "bones": {}}
for pb in rig.pose.bones:
    if pb.constraints:
        D["bones"][pb.name] = [props(c) for c in pb.constraints]
D["pose_values"] = {pb.name: {"loc": list(pb.location), "q": list(pb.rotation_quaternion), "e": list(pb.rotation_euler), "s": list(pb.scale),
                              "ik_stretch": pb.ik_stretch} for pb in rig.pose.bones}
acts = {}
for a in bpy.data.actions:
    fcs = []
    for sl in a.layers:
        for st in sl.strips:
            for cb in st.channelbags:
                for fc in cb.fcurves:
                    vals = [k.co[1] for k in fc.keyframe_points]
                    fcs.append([fc.data_path, fc.array_index, len(vals), round(min(vals), 5) if vals else None, round(max(vals), 5) if vals else None])
    acts[a.name] = fcs
D["actions"] = acts
D["shape_keys"] = {o.name: bool(o.data.shape_keys) for o in bpy.data.objects if o.type == "MESH"}
D["mesh_mods"] = {o.name: [props(m) for m in o.modifiers] for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("CA8_")}
D["mesh_attr"] = {o.name: [(a.name, a.domain, a.data_type) for a in o.data.attributes] for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("CA8_")}
D["uv"] = {o.name: [u.name for u in o.data.uv_layers] for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("CA8_")}
D["vgroups"] = {o.name: [g.name for g in o.vertex_groups] for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("CA8_")}
D["mat_drivers"] = {}
for m in bpy.data.materials:
    if m.node_tree and m.node_tree.animation_data:
        D["mat_drivers"][m.name] = [(dr.data_path, dr.driver.expression, [(v.name, [(t.id.name if t.id else None, t.data_path) for t in v.targets]) for v in dr.driver.variables]) for dr in m.node_tree.animation_data.drivers]
D["fx_cyber_props"] = {k: str(bpy.data.objects["FX_Cyber"][k]) for k in bpy.data.objects["FX_Cyber"].keys()}
D["rig_props"] = {k: str(rig[k])[:200] for k in rig.keys()}
D["bone_collections"] = [c.name for c in rig.data.collections_all]
json.dump(D, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
print("WROTE", out)
