"""Read-only dump of a .blend (nothing is saved).
  blender -b --factory-startup --disable-autoexec <file.blend> --python dg_inspect.py -- OUT.json"""
import sys, json
import bpy

out = sys.argv[sys.argv.index("--") + 1:][0]
D = {"objects": [], "actions": [], "collections": {}, "scene": {}}
scn = bpy.context.scene
D["scene"] = {"name": scn.name, "fps": scn.render.fps, "frame": [scn.frame_start, scn.frame_end], "camera": scn.camera.name if scn.camera else None,
              "unit_scale": scn.unit_settings.scale_length}
for c in bpy.data.collections:
    D["collections"][c.name] = {"objects": [o.name for o in c.objects], "children": [ch.name for ch in c.children],
                                "hide_render": c.hide_render}
for o in bpy.data.objects:
    e = {"name": o.name, "type": o.type, "parent": o.parent.name if o.parent else None, "parent_type": o.parent_type,
         "parent_bone": o.parent_bone, "loc": list(o.location), "rot": list(o.rotation_euler), "scale": list(o.scale),
         "world_t": list(o.matrix_world.translation), "hide_render": o.hide_render, "hide_viewport": o.hide_viewport,
         "collections": [c.name for c in o.users_collection],
         "modifiers": [(m.type, m.name, getattr(m, "object", None) and m.object.name) for m in o.modifiers],
         "constraints": [(c.type, c.name, getattr(c, "target", None) and c.target.name, getattr(c, "subtarget", "")) for c in o.constraints],
         "action": o.animation_data.action.name if o.animation_data and o.animation_data.action else None,
         "drivers": len(o.animation_data.drivers) if o.animation_data else 0,
         "props": {k: str(o[k])[:60] for k in o.keys()}}
    if o.type == "MESH":
        me = o.data
        e["verts"] = len(me.vertices); e["tris"] = sum(len(p.vertices) - 2 for p in me.polygons)
        e["vgroups"] = len(o.vertex_groups); e["materials"] = [m.name if m else None for m in me.materials]
        e["shape_keys"] = [k.name for k in me.shape_keys.key_blocks] if me.shape_keys else []
        e["mesh_drivers"] = len(me.shape_keys.animation_data.drivers) if me.shape_keys and me.shape_keys.animation_data else 0
    if o.type == "CAMERA":
        e["lens"] = o.data.lens; e["sensor"] = o.data.sensor_width; e["clip"] = [o.data.clip_start, o.data.clip_end]
        e["matrix_world"] = [list(r) for r in o.matrix_world]
    if o.type == "ARMATURE":
        bones = []
        for pb in o.pose.bones:
            b = pb.bone
            bones.append({"name": pb.name, "parent": b.parent.name if b.parent else None, "deform": b.use_deform,
                          "head": [round(x, 5) for x in b.head_local], "tail": [round(x, 5) for x in b.tail_local],
                          "roll_mat": [[round(x, 4) for x in r] for r in b.matrix_local.to_3x3()],
                          "rot_mode": pb.rotation_mode,
                          "lock": [list(pb.lock_location), list(pb.lock_rotation)],
                          "ik": [pb.use_ik_limit_x, pb.use_ik_limit_y, pb.use_ik_limit_z,
                                 [round(pb.ik_min_x, 3), round(pb.ik_max_x, 3)], [round(pb.ik_min_y, 3), round(pb.ik_max_y, 3)],
                                 [round(pb.ik_min_z, 3), round(pb.ik_max_z, 3)]],
                          "constraints": [{"type": c.type, "name": c.name, "target": getattr(c, "target", None) and c.target.name,
                                           "subtarget": getattr(c, "subtarget", ""), "pole": getattr(c, "pole_target", None) and c.pole_target.name,
                                           "pole_sub": getattr(c, "pole_subtarget", ""), "influence": c.influence, "mute": c.mute}
                                          for c in pb.constraints],
                          "props": {k: str(pb[k])[:40] for k in pb.keys()}})
        e["bones"] = bones
        e["data_props"] = {k: str(o.data[k])[:60] for k in o.data.keys()}
        if o.animation_data:
            e["driver_list"] = [(d.data_path, d.array_index, d.driver.type, d.driver.expression[:120],
                                 [(v.name, v.type, [(t.id.name if t.id else None, t.bone_target, t.data_path, t.transform_type, t.transform_space)
                                                     for t in v.targets]) for v in d.driver.variables]) for d in o.animation_data.drivers]
    D["objects"].append(e)
for a in bpy.data.actions:
    n = 0
    groups = set()
    try:
        for sl in a.layers:
            for st in sl.strips:
                for cb in st.channelbags:
                    n += len(cb.fcurves)
                    for fc in cb.fcurves:
                        groups.add(fc.data_path.split('"')[1] if '"' in fc.data_path else fc.data_path)
    except Exception as ex:
        n = -1
    D["actions"].append({"name": a.name, "range": list(a.frame_range), "fcurves": n, "slots": [s.identifier for s in a.slots],
                         "users": a.users, "fake": a.use_fake_user, "targets": sorted(groups)[:200]})
D["texts"] = [t.name for t in bpy.data.texts]
D["materials"] = [m.name for m in bpy.data.materials]
json.dump(D, open(out, "w"), indent=1)
print("WROTE", out)
