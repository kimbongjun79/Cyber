"""Evidence renders of the combo3 key poses (nothing is saved to a .blend).

  blender -b --factory-startup --disable-autoexec <blend> --python tools/c3_render.py -- SRC OUTDIR ENGINE VIEWS [W] [ids...]
SRC     frames            the opened file is Combo3_keyposes_v01.blend: each pose = scene.frame_set(scene_frame) of its keys
        path/to.json      the opened file is RArm_SwordRig_v03.blend: each pose = the channels in a c3_solve.py result
ENGINE  WB (Workbench, studio light) | CY (Cycles CPU 48 spp + denoise, AgX, the file's lights: same as ra_render.py)
VIEWS   fp, side or fp+side
          fp   = the file's own CAM_FP_Fixed_VFOV60, unchanged (16:9, vertical FOV 60), W x W*9/16 px (default 1920)
          side = temporary orthographic camera on the character's LEFT (-X) looking along +X, up +Z (world forward +Y is
                 image LEFT), same framing for every pose: centre (y 0.375, z 1.72) m, image width 2.0 m, 4:3
Next to each PNG a JSON is written with the measured world points and their pixel positions in that image.
"""
import bpy, os, sys, json
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c3_lib as L
A, T = L.A, L.T

args = sys.argv[sys.argv.index('--') + 1:]
src, outdir, engine, views = args[0], os.path.abspath(args[1]), args[2], args[3].split('+')
W = int(args[4]) if len(args) > 4 else 1920
only = args[5:]
os.makedirs(outdir, exist_ok=True)
scn = T.scn
ref = L.load_ref()
sol = None if src == 'frames' else json.load(open(src, encoding='utf-8'))
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
scn.render.resolution_percentage = 100
if engine == 'CY':
    scn.render.engine = 'CYCLES'
    scn.cycles.device = 'CPU'
    scn.cycles.samples = 48
    scn.cycles.use_denoising = True
else:
    scn.render.engine = 'BLENDER_WORKBENCH'
    sh = scn.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'MATERIAL'
    sh.show_cavity = True
    sh.cavity_type = 'WORLD'
    sh.show_object_outline = True
    sh.show_specular_highlight = True
    scn.display.render_aa = '8'
scn.view_settings.view_transform = 'AgX' if engine == 'CY' else 'Standard'
scn.render.film_transparent = False
bpy.data.collections['SG_Guides'].hide_render = True

SIDE = dict(name='C3_TmpCam_SideLeft', position=(-3.0, 0.375, 1.72), looks_along=(1.0, 0.0, 0.0), up=(0.0, 0.0, 1.0), ortho_scale=2.0,
            resolution=(W, W * 3 // 4), clip=(0.1, 10.0))
cam_fp = bpy.data.objects[A.CAM_FP]
cam_side = bpy.data.objects.new(SIDE['name'], bpy.data.cameras.new(SIDE['name']))
scn.collection.objects.link(cam_side)
cam_side.data.type = 'ORTHO'
cam_side.data.ortho_scale = SIDE['ortho_scale']
cam_side.data.clip_start, cam_side.data.clip_end = SIDE['clip']
fwd, up = Vector(SIDE['looks_along']), Vector(SIDE['up'])
M = Matrix((fwd.cross(up), up, -fwd)).transposed().to_4x4()
M.translation = Vector(SIDE['position'])
cam_side.matrix_world = M


def px(cam, res, P):
    v = world_to_camera_view(scn, cam, Vector(P))
    return [v.x * res[0], (1.0 - v.y) * res[1], v.z]


for P in ref['poses']:
    if only and P['id'] not in only:
        continue
    if sol is None:
        scn.frame_set(P['scene_frame'])
    else:
        L.set_channels(sol[P['id']]['channels'])
    L.update()
    m = L.measure()
    pts = {k: L.vec(m[k]) for k in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')}
    pts['shoulder'] = L.vec(L.S)
    for v in views:
        cam, res = (cam_fp, (W, W * 9 // 16)) if v == 'fp' else (cam_side, SIDE['resolution'])
        scn.camera = cam
        scn.render.resolution_x, scn.render.resolution_y = res
        name = '%s_%s' % (P['id'], v)
        scn.render.filepath = os.path.join(outdir, name + '.png')
        bpy.ops.render.render(write_still=True)
        info = dict(id=P['id'], view=v, engine=engine, file=bpy.data.filepath, source=src, scene_frame=P['scene_frame'], resolution=res,
                    camera=(dict(name=cam.name, note='file camera, unchanged') if v == 'fp' else SIDE),
                    world=pts, pixels={k: px(cam, res, q) for k, q in pts.items()}, channels=L.get_channels())
        with open(os.path.join(outdir, name + '.json'), 'w', encoding='utf-8') as f:
            json.dump(info, f, indent=1)
    print('C3RENDER', P['id'], 'tip fp %', L.scr(m['tip']) and [round(x, 1) for x in L.scr(m['tip'])[:2]])
print('C3RENDER_DONE dirty=%s' % bpy.data.is_dirty)
