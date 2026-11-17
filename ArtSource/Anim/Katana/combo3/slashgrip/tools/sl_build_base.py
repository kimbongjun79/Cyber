"""Work file for the pose search: Combo3_keyposes_v02.blend + the SLASH GRIP dial, poses and keys untouched (dial 0 everywhere).

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v02.blend --python slashgrip/tools/sl_build_base.py -- GRIP.json OUT_WORK.blend

Opens the v02 key-pose file read-only and saves a NEW file under slashgrip/work/ (refuses any other place and any existing file).
After building it checks, at every solved key, that the dial reproduces the solver's state (mesh vertices and katana matrix), and that
dial 0 is identical to the v02 file.
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, json
import numpy as np
import sl_lib as S
import sl_dial as D
T = S.T

args = sys.argv[sys.argv.index('--') + 1:]
grip = json.load(open(args[0], encoding='utf-8'))
out = os.path.abspath(args[1])
src = os.path.abspath(bpy.data.filepath)
assert os.path.normcase(src) == os.path.normcase(os.path.abspath(S.V02_BLEND)), src
assert os.path.normcase(os.path.dirname(out)) == os.path.normcase(os.path.abspath(S.WORK)) and not os.path.exists(out), 'work files go to slashgrip/work and are never overwritten: ' + out
sha0 = T.sha(src)
scn = bpy.context.scene
scn.frame_set(0)
S.update()
co0 = S.eval_world()
Ms0 = np.array(S.sword.matrix_world)
D.build_dial(grip, release_end=grip.get('release_end'))
D.set_dial(0.0)
co1 = S.eval_world()
print('SLB dial 0 vs v02: mesh max %.3e m, katana matrix max %.3e' % (np.abs(co1 - co0).max(), np.abs(np.array(S.sword.matrix_world) - Ms0).max()))
for k in sorted(grip['keys'], key=lambda k: k['s']):
    D.set_dial(k['s'])
    a = S.eval_world()
    Ma = np.array(S.sword.matrix_world)
    kb = S.ob.data.shape_keys.key_blocks[S.SHAPE_RELEASE]
    b, Mb = D.direct_state(k)
    print('SLB dial %.2f vs solver state: mesh max %.4f mm, katana matrix max %.2e (release value %.3f)' % (k['s'], np.abs(a - b).max() * 1000, np.abs(Ma - np.array(Mb)).max(), kb.value))
D.set_dial(0.0)
drv = S.rig.animation_data.drivers
print('SLB drivers %d valid %d python %d' % (len(drv), sum(1 for d in drv if d.is_valid), sum(1 for d in drv if d.driver.type == 'SCRIPTED')))
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, copy=True)
print('SLB saved copy', out, T.sha(out))
print('SLB source', 'unchanged' if T.sha(src) == sha0 else 'CHANGED', sha0)
