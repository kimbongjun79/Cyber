"""Left-side orthographic evidence render of a RArm_SwordRig file (nothing is saved to a .blend).

  blender -b --factory-startup --disable-autoexec <blend> --python tools/ra_fwd_render_side.py -- OUTDIR ENGINE JOB ...
ENGINE  CY (Cycles CPU, 48 spp + denoise, AgX, the file's lights: same settings as ra_render.py) | WB (Workbench, studio light)
JOB     name[=close:pose:check:variant]   dial values, default 1:0:0:0 = the normal preset; IK control offsets are zeroed

The camera is ra_fwd_lib.SIDE_L, built here identically for every file: it stands on the character's left (-X), looks
along +X (towards the character's right) with +Z up, orthographic, so in the image world forward (+Y) points LEFT.
Next to each OUTDIR/name.png a name.json is written with the camera, the dials and the measured world points (shoulder,
elbow, wrist, katana guard and tip, blade axis; ra_tip_lib / ra_fwd_lib definitions) and their pixel positions in the image.
"""
import bpy, os, sys, json
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A
import ra_tip_lib as T
import ra_fwd_lib as F

args = sys.argv[sys.argv.index('--') + 1:]
outdir, engine, jobs = os.path.abspath(args[0]), args[1], args[2:]
os.makedirs(outdir, exist_ok=True)
scn = T.scn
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
    sh.show_object_outline = False
    sh.show_specular_highlight = True
    scn.display.render_aa = '8'
scn.view_settings.view_transform = 'AgX' if engine == 'CY' else 'Standard'
bpy.data.collections['SG_Guides'].hide_render = True

S = F.SIDE_L
cam = bpy.data.objects.new(S['name'], bpy.data.cameras.new(S['name']))
scn.collection.objects.link(cam)
cam.data.type = 'ORTHO'
cam.data.ortho_scale = S['ortho_scale']
cam.data.clip_start, cam.data.clip_end = S['clip']
fwd, up = Vector(S['looks_along']), Vector(S['up'])
M = Matrix((fwd.cross(up), up, -fwd)).transposed().to_4x4()
M.translation = Vector(S['position'])
cam.matrix_world = M
scn.camera = cam
scn.render.resolution_x, scn.render.resolution_y = S['resolution']


def px(P):
    v = world_to_camera_view(scn, cam, Vector(P))
    return v.x * S['resolution'][0], (1.0 - v.y) * S['resolution'][1]


for job in jobs:
    name, _, d = job.partition('=')
    dials = tuple(float(x) for x in d.split(':')) if d else T.PRESETS['normal']
    T.dials(*dials)
    T.reset_controls()
    s = T.state()
    pts = {k: list(s[k]) for k in ('shoulder', 'elbow', 'wrist', 'guard', 'tip')}
    for k, P in pts.items():
        a, b = px(P), F.side_px(P)
        assert abs(a[0] - b[0]) < 0.01 and abs(a[1] - b[1]) < 0.01, (k, a, b)
    scn.render.filepath = os.path.join(outdir, name + '.png')
    bpy.ops.render.render(write_still=True)
    out = dict(file=bpy.data.filepath, sha256=T.sha(bpy.data.filepath), dials=dials, engine=engine,
               camera=dict(S, matrix_world=[list(r) for r in cam.matrix_world], type=cam.data.type,
                           image_right_is_world=list(fwd.cross(up)), image_up_is_world=list(up)),
               world=pts, pixels={k: px(P) for k, P in pts.items()}, blade=F.blade_facts(s),
               wrist_angles=dict(twist=s['twist'], flex=s['flex'], dev=s['dev']), elbow_flex=s['elbow_flex'], swivel=s['swivel'],
               tip_screen_fp=s['tip_screen'][:2])
    with open(os.path.join(outdir, name + '.json'), 'w') as f:
        json.dump(out, f, indent=1)
    print('rendered', scn.render.filepath, '| tip px', out['pixels']['tip'], '| blade side angle %.2f deg' % out['blade']['axis_side_deg'])
