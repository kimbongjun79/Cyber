"""Key dump + body-proxy check of a key-pose file (read-only; nothing is saved).

  blender -b --factory-startup --disable-autoexec FILE.blend --python v09/tools/v9_keydump.py -- TABLE.json OUT.json [ACTION ...]

For each action (default: the assigned one): every key of every F-curve (data path, index, frame, value, interpolation), and for every pose
of the table the nearest part to the body proxies (c3_lib.body_clearance: head sphere, neck and chest capsules) with its clearance.
v09: used to compare the keys of Combo3_keyposes_v09.blend with those of Combo3_keyposes_v08.blend pose by pose.
"""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', 'slashgrip', 'tools')))
import bpy, json
import sl_lib as S
L, V = S.L, S.V
rig = S.rig
args = sys.argv[sys.argv.index('--') + 1:]
poses = json.load(open(args[0], encoding='utf-8'))['poses']
names = args[2:] or [rig.animation_data.action.name]
out = dict(file=bpy.data.filepath, actions={})
scn = bpy.context.scene
for an in names:
    a = bpy.data.actions[an]
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]
    keys = [dict(path=fc.data_path, index=fc.array_index, keys=[(float(k.co[0]), float(k.co[1]), k.interpolation) for k in fc.keyframe_points]) for fc in S.fcurves_of(a)]
    body = {}
    for P in poses:
        scn.frame_set(P['scene_frame'])
        L.update()
        c, who = L.body_clearance(V.measure())
        body[P['id']] = dict(clear_mm=c * 1000.0, part=who)
    out['actions'][an] = dict(fcurves=keys, body=body)
    print('V9K', an, 'fcurves', len(keys), 'closest to the body proxies:', sorted(((round(v['clear_mm'], 1), k, v['part']) for k, v in body.items()))[:3])
json.dump(out, open(args[1], 'w', encoding='utf-8'), indent=0)
print('V9K_DONE dirty=%s' % bpy.data.is_dirty)
