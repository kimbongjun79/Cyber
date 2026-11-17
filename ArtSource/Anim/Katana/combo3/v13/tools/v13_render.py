"""Evidence renders of a key-pose file (Combo3_keyposes_v08.blend; also used on v07 for the top views). Nothing is saved to a .blend.

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v08.blend --python v08/tools/v8_render.py -- OUTDIR TABLE.json ACTION VIEWS TAG [ids...]
TABLE   v08/pose_table_v08.json (pose ids and their frames in the file)
ACTION  name of the action to render (assigned in memory), or '-' for the assigned one
VIEWS   fp, side, top or combinations with '+'.  Same settings and cameras as the v02..v07 renders: Cycles CPU 48 spp + denoise, AgX;
        fp = the file's CAM_FP_Fixed_VFOV60 unchanged at 1920x1080; side = temporary orthographic camera on the character's LEFT looking
        along +X, up +Z, centre (y 0.375, z 1.72) m, 2.0 m wide, 1600x1200; top = temporary orthographic camera above the character looking
        down (-Z), image up = forward (+Y), image right = the character's right (+X), centre (x 0, y 0.55) m, 2.0 m wide, 1600x1200
TAG     '' or a suffix for the file names (Pxx[_TAG]_fp.png)
"""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', 'slashgrip', 'tools')))
import bpy, json
from mathutils import Matrix, Vector
import sl_lib as S
L, A, T, V = S.L, S.A, S.T, S.V
rig = S.rig
args = sys.argv[sys.argv.index('--') + 1:]
outdir, table, action, views, tag = os.path.abspath(args[0]), args[1], args[2], args[3].split('+'), args[4]
only = args[5:]
os.makedirs(outdir, exist_ok=True)
scn = bpy.context.scene
poses = json.load(open(table, encoding='utf-8'))['poses']
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
if action != '-':
    a = bpy.data.actions[action]
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]
scn.render.resolution_percentage = 100
scn.render.engine = 'CYCLES'
scn.cycles.device = 'CPU'
scn.cycles.samples = 48
scn.cycles.use_denoising = True
scn.view_settings.view_transform = 'AgX'
scn.render.film_transparent = False
bpy.data.collections['SG_Guides'].hide_render = True
cam_fp = bpy.data.objects[A.CAM_FP]
cam_side = bpy.data.objects.new('C3_TmpCam_SideLeft', bpy.data.cameras.new('C3_TmpCam_SideLeft'))
scn.collection.objects.link(cam_side)
cam_side.data.type = 'ORTHO'
cam_side.data.ortho_scale = 2.0
cam_side.data.clip_start, cam_side.data.clip_end = 0.1, 10.0
fwd, up = Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))
Mc = Matrix((fwd.cross(up), up, -fwd)).transposed().to_4x4()
Mc.translation = Vector((-3.0, 0.375, 1.72))
cam_side.matrix_world = Mc
cam_top = bpy.data.objects.new('C3_TmpCam_Top', bpy.data.cameras.new('C3_TmpCam_Top'))
scn.collection.objects.link(cam_top)
cam_top.data.type = 'ORTHO'
cam_top.data.ortho_scale = 2.0
cam_top.data.clip_start, cam_top.data.clip_end = 0.1, 10.0
Mt = Matrix(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))).to_4x4()      # camera X = world +X, camera Y (image up) = world +Y, looks along -Z
Mt.translation = Vector((0.0, 0.55, 4.0))
cam_top.matrix_world = Mt
CAMS = dict(fp=(cam_fp, (1920, 1080)), side=(cam_side, (1600, 1200)), top=(cam_top, (1600, 1200)))
for P in poses:
    if only and P['id'] not in only:
        continue
    scn.frame_set(P['scene_frame'])
    L.update()
    for v in views:
        cam, res = CAMS[v]
        scn.camera = cam
        scn.render.resolution_x, scn.render.resolution_y = res
        scn.render.filepath = os.path.join(outdir, '%s%s_%s.png' % (P['id'], ('_' + tag) if tag else '', v))
        bpy.ops.render.render(write_still=True)
    m = V.measure()
    t = L.scr(m['tip'])
    print('V6R', P['id'], 'f%d' % P['scene_frame'], rig.animation_data.action.name, 'dial %.2f' % rig.constraints[S.DIAL_SLASH].eval_time, 'tip', t and [round(x, 1) for x in t[:2]])
print('V6R_DONE dirty=%s (nothing saved)' % bpy.data.is_dirty)
