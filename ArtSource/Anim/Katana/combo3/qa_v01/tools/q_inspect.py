"""QA inspect (read-only; never saves). blender -b --factory-startup --disable-autoexec FILE --python q_inspect.py -- OUT.json"""
import bpy, sys, json
out = sys.argv[sys.argv.index('--') + 1]
scn = bpy.context.scene
R = dict(fps=scn.render.fps, fps_base=scn.render.fps_base, frame=[scn.frame_start, scn.frame_end], camera=scn.camera.name if scn.camera else None,
         objects=[], actions={}, markers=[(m.name, m.frame) for m in scn.timeline_markers], texts=[t.name for t in bpy.data.texts])
for o in bpy.data.objects:
    d = dict(name=o.name, type=o.type, parent=o.parent.name if o.parent else None, parent_type=o.parent_type, parent_bone=o.parent_bone,
             constraints=[(c.type, c.name, getattr(getattr(c, 'target', None), 'name', None), getattr(c, 'subtarget', None)) for c in o.constraints],
             modifiers=[(m.type, m.name, getattr(getattr(m, 'object', None), 'name', None)) for m in o.modifiers], hide_render=o.hide_render,
             action=(o.animation_data.action.name if o.animation_data and o.animation_data.action else None),
             drivers=(len(o.animation_data.drivers) if o.animation_data else 0), props=[k for k in o.keys()])
    if o.type == 'MESH': d['verts'] = len(o.data.vertices); d['vgroups'] = [g.name for g in o.vertex_groups][:40]
    if o.type == 'ARMATURE':
        d['bones'] = []
        for pb in o.pose.bones:
            d['bones'].append(dict(name=pb.name, parent=pb.parent.name if pb.parent else None, rotmode=pb.rotation_mode,
                                   cons=[(c.type, c.name, getattr(getattr(c, 'target', None), 'name', None), getattr(c, 'subtarget', None), c.influence, c.mute) for c in pb.constraints],
                                   deform=pb.bone.use_deform, inherit_scale=pb.bone.inherit_scale))
        if o.animation_data:
            d['drv'] = [(dr.data_path, dr.array_index, dr.driver.type, dr.driver.expression, dr.is_valid, [(v.name, v.type, [(t.id.name if t.id else None, t.data_path, t.bone_target, t.transform_type) for t in v.targets]) for v in dr.driver.variables]) for dr in o.animation_data.drivers]
    R['objects'].append(d)
for a in bpy.data.actions:
    chans = []
    try:
        fcs = list(a.fcurves)
    except AttributeError:
        fcs = []
        for layer in a.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    fcs += list(cb.fcurves)
    for fc in fcs:
        kps = fc.keyframe_points
        chans.append(dict(path=fc.data_path, idx=fc.array_index, n=len(kps), frames=[round(k.co.x, 4) for k in kps],
                          interp=sorted(set(k.interpolation for k in kps)), easing=sorted(set(k.easing for k in kps)),
                          extrap=fc.extrapolation, mods=[m.type for m in fc.modifiers]))
    R['actions'][a.name] = dict(range=list(a.frame_range), manual=a.use_frame_range, users=a.users, slots=[s.identifier for s in getattr(a, 'slots', [])], nch=len(chans), chans=chans)
json.dump(R, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('QINSPECT_DONE dirty=%s' % bpy.data.is_dirty)
