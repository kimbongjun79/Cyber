"""Read-only inspection of a rig file: bones, constraints, drivers, shape keys, actions.  Never saves.
  blender -b --factory-startup --disable-autoexec FILE.blend --python slashgrip/tools/sl_inspect.py
"""
import sys
sys.dont_write_bytecode = True
import bpy, math

rig = bpy.data.objects['RArm_Rig']
ob = bpy.data.objects['RArm_Mesh']
print('INS file', bpy.data.filepath, 'version', bpy.app.version_string)
print('INS rig object constraints:')
for c in rig.constraints:
    print('   ', repr(c.name), c.type, 'action', c.action.name if getattr(c, 'action', None) else None, 'eval', getattr(c, 'eval_time', None),
          'use_eval_time', getattr(c, 'use_eval_time', None), 'mix', getattr(c, 'mix_mode', None), 'frames', getattr(c, 'frame_start', None), getattr(c, 'frame_end', None))
print('INS bones:')
for b in rig.pose.bones:
    bone = b.bone
    print('   %-26s parent %-24s rotmode %-10s deform %s len %.4f' % (b.name, b.parent.name if b.parent else None, b.rotation_mode, bone.use_deform, bone.length))
    for c in b.constraints:
        extra = ''
        if c.type == 'ACTION':
            extra = 'action %s eval %.3f use_eval %s mix %s frames %s-%s target %s space %s/%s slot %s' % (
                c.action.name if c.action else None, c.eval_time, c.use_eval_time, c.mix_mode, c.frame_start, c.frame_end, c.target.name if c.target else None,
                c.owner_space, c.target_space, getattr(c, 'action_slot', None))
        print('        con %r %s mute %s infl %.2f %s' % (c.name, c.type, c.mute, c.influence, extra))
print('INS drivers on rig:')
ad = rig.animation_data
if ad:
    print('   action', ad.action.name if ad.action else None, 'slot', getattr(ad, 'action_slot', None))
    for d in ad.drivers:
        dv = d.driver
        print('    %s[%d] type %s expr %r valid %s vars %s | fcurve keys %s mods %s extrap %s' % (
            d.data_path, d.array_index, dv.type, dv.expression, dv.is_valid,
            [(v.name, v.type, [(t.id.name if t.id else None, t.data_path, t.bone_target, t.transform_type) for t in v.targets]) for v in dv.variables],
            [(k.co[0], k.co[1], k.interpolation) for k in d.keyframe_points], [m.type for m in d.modifiers], d.extrapolation))
print('INS mesh:', len(ob.data.vertices), 'verts', 'modifiers', [(m.name, m.type) for m in ob.modifiers])
sk = ob.data.shape_keys
if sk:
    print('INS shape keys:', [(k.name, k.value, k.slider_min, k.slider_max, k.relative_key.name, k.vertex_group) for k in sk.key_blocks], 'relative', sk.use_relative)
    if sk.animation_data:
        for d in sk.animation_data.drivers:
            dv = d.driver
            print('    SK driver %s type %s expr %r vars %s keys %s mods %s extrap %s' % (
                d.data_path, dv.type, dv.expression,
                [(v.name, v.type, [(t.id.name if t.id else None, t.data_path) for t in v.targets]) for v in dv.variables],
                [(k.co[0], k.co[1], k.interpolation, tuple(k.handle_left), tuple(k.handle_right)) for k in d.keyframe_points], [m.type for m in d.modifiers], d.extrapolation))
print('INS actions:')
for a in bpy.data.actions:
    fcs = [fc for layer in a.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]
    print('    %-30s users %d fake %s slots %s fcurves %d range %s' % (a.name, a.users, a.use_fake_user, [(s.name_display, s.target_id_type) for s in a.slots], len(fcs), tuple(a.frame_range)))
    if a.name in ('SG_GripClose', 'SG_Dial_NoMotion'):
        for fc in fcs:
            print('        %s[%d] %s' % (fc.data_path, fc.array_index, [(round(k.co[0], 2), round(k.co[1], 5), k.interpolation) for k in fc.keyframe_points]))
print('INS custom props', {k: (rig[k] if not hasattr(rig[k], 'to_dict') else '...') for k in rig.keys() if not k.startswith('c3_')})
print('INS scene', bpy.context.scene.name, 'frame', bpy.context.scene.frame_current, 'objects', [(o.name, o.type, o.parent.name if o.parent else None, o.parent_bone) for o in bpy.context.scene.objects])
print('INS texts', [t.name for t in bpy.data.texts])
print('INS dirty', bpy.data.is_dirty)
