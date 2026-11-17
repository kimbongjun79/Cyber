"""v02 구조 조사(읽기 전용, 저장 안 함). blender -b --factory-startup --disable-autoexec <blend> --python qa_inspect.py -- out.json"""
import sys, json, bpy
sys.dont_write_bytecode = True
out_path = sys.argv[sys.argv.index("--") + 1]
o = {"file": bpy.data.filepath, "autoexec": bpy.app.driver_namespace is not None and bpy.context.preferences.filepaths.use_scripts_auto_execute,
     "scene": {}, "objects": {}, "actions": {}}
s = bpy.context.scene
o["scene"] = dict(name=s.name, fps=s.render.fps, fps_base=s.render.fps_base, start=s.frame_start, end=s.frame_end,
                  camera=s.camera.name if s.camera else None, res=[s.render.resolution_x, s.render.resolution_y])
for ob in bpy.data.objects:
    ad = ob.animation_data
    o["objects"][ob.name] = dict(
        type=ob.type, parent=ob.parent.name if ob.parent else None, parent_bone=ob.parent_bone,
        hide_render=ob.hide_render, hide_viewport=ob.hide_viewport, hide_get=ob.hide_get() if ob.name in bpy.context.view_layer.objects else None,
        visible_get=ob.visible_get() if ob.name in bpy.context.view_layer.objects else None,
        collections=[c.name for c in ob.users_collection],
        constraints=[(c.type, c.name, getattr(c, "subtarget", None), getattr(getattr(c, "target", None), "name", None), c.influence, c.mute) for c in ob.constraints],
        action=ad.action.name if ad and ad.action else None,
        nla=[(t.name, [(st.name, st.action.name if st.action else None) for st in t.strips]) for t in ad.nla_tracks] if ad else [],
        drivers=len(ad.drivers) if ad else 0,
        verts=len(ob.data.vertices) if ob.type == "MESH" else None,
        modifiers=[(m.type, m.name) for m in ob.modifiers],
    )
    if ob.type == "ARMATURE":
        o["objects"][ob.name]["bones"] = {
            pb.name: dict(parent=pb.parent.name if pb.parent else None, rotmode=pb.rotation_mode,
                          cons=[(c.type, c.name, getattr(c, "subtarget", None), c.influence, c.mute,
                                 {k: getattr(c, k) for k in ("min_x", "max_x", "min_y", "max_y", "min_z", "max_z", "use_limit_x", "use_limit_y", "use_limit_z", "owner_space", "chain_count", "pole_subtarget", "pole_angle") if hasattr(c, k)})
                                for c in pb.constraints],
                          ik=dict(lock=[pb.lock_ik_x, pb.lock_ik_y, pb.lock_ik_z], use=[pb.use_ik_limit_x, pb.use_ik_limit_y, pb.use_ik_limit_z],
                                  lim=[pb.ik_min_x, pb.ik_max_x, pb.ik_min_y, pb.ik_max_y, pb.ik_min_z, pb.ik_max_z]))
            for pb in ob.pose.bones}
for a in bpy.data.actions:
    fcs = []
    try:
        chans = [fc for l in a.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]
    except Exception:
        chans = list(getattr(a, "fcurves", []))
    for fc in chans:
        fcs.append(fc.data_path + "[%d]" % fc.array_index)
    frames = sorted({round(k.co[0], 4) for l in a.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves for k in fc.keyframe_points}) if hasattr(a, "layers") else []
    o["actions"][a.name] = dict(range=list(a.frame_range), use_cyclic=getattr(a, "use_cyclic", None), manual=a.use_frame_range,
                                n_fcurves=len(fcs), key_frames=frames, markers=[(m.frame, m.name) for m in a.pose_markers],
                                slots=[sl.identifier for sl in a.slots] if hasattr(a, "slots") else None, paths_sample=sorted({f.split('"]')[0] for f in fcs})[:60])
o["texts"] = [t.name for t in bpy.data.texts]
o["cameras"] = {c.name: dict(lens=c.lens, sensor=c.sensor_width, fit=c.sensor_fit, angle_y=c.angle_y) for c in bpy.data.cameras}
o["is_dirty"] = bpy.data.is_dirty
json.dump(o, open(out_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
print("QA_INSPECT_DONE", len(o["objects"]), len(o["actions"]))
