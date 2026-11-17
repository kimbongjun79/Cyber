"""Fingerprint of the evaluated key poses of a file (read-only): per pose frame the evaluated arm mesh vertices and the katana matrix.

  blender -b --factory-startup --disable-autoexec FILE.blend --python slashgrip/tools/sl_fingerprint.py -- OUT.json

Used to show that two builds render the same key poses (and the same dial 0 / 0.5 / 1 close-up states at frame 0): the renders of the
sheets were made from the first build; the delivered build differs only in the finger keys of the dial values 0.25 and 0.30.
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, json, hashlib
import numpy as np
import sl_lib as S
T = S.T
ref = json.load(open(S.REF3, encoding='utf-8'))
scn = bpy.context.scene
out = dict(file=bpy.data.filepath, sha256=T.sha(bpy.data.filepath), poses={}, dial_states={})
for P in ref['poses']:
    scn.frame_set(P['scene_frame'])
    S.update()
    co = S.eval_world()
    out['poses'][P['id']] = dict(mesh_md5=hashlib.md5(np.round(co, 7).astype(np.float64).tobytes()).hexdigest(), mesh=np.round(co, 7).tolist(),
                                 katana=[list(r) for r in S.sword.matrix_world], dial=S.rig.constraints[S.DIAL_SLASH].eval_time)
scn.frame_set(0)
for fc in S.fcurves_of(S.rig.animation_data.action):
    if S.DIAL_SLASH in fc.data_path:
        fc.mute = True
for v in (0.0, 0.5, 1.0):
    S.rig.constraints[S.DIAL_SLASH].eval_time = v
    S.update()
    co = S.eval_world()
    out['dial_states']['%.2f' % v] = dict(mesh=np.round(co, 7).tolist(), katana=[list(r) for r in S.sword.matrix_world])
with open(os.path.abspath(sys.argv[sys.argv.index('--') + 1]), 'w', encoding='utf-8') as f:
    json.dump(out, f)
print('SLF_DONE', out['sha256'])
