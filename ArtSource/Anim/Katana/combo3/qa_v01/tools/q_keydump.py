"""QA key dump (read-only). blender -b --factory-startup --disable-autoexec FILE --python q_keydump.py -- OUT.json"""
import bpy, sys, json
out = sys.argv[sys.argv.index('--') + 1]


def fcurves(a):
    try:
        return list(a.fcurves)
    except AttributeError:
        r = []
        for layer in a.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    r += list(cb.fcurves)
        return r


R = {}
for a in bpy.data.actions:
    R[a.name] = dict(fake_user=a.use_fake_user, users=a.users, range=list(a.frame_range),
                     ch={f'{fc.data_path}[{fc.array_index}]': [[k.co.x, k.co.y, k.interpolation, k.easing] for k in fc.keyframe_points] for fc in fcurves(a)})
json.dump(R, open(out, 'w', encoding='utf-8'), indent=0)
print('QKEYDUMP_DONE dirty=%s' % bpy.data.is_dirty)
