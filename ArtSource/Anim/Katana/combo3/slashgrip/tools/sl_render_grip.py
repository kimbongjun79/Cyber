"""Close-up renders of the grip from cameras fixed to the HAND (temporary cameras, nothing is saved to a .blend).

  blender -b --factory-startup --disable-autoexec FILE.blend --python slashgrip/tools/sl_render_grip.py -- OUTDIR PREFIX ENGINE SIZE STATE [VIEWS]
STATE   approved                 dial 0 / the approved grip as the file has it
        dial:VALUE               the file's SLASH GRIP dial at VALUE (file built by sl_build.py)
        json:FILE.json:INDEX     a result of sl_grip_solve.py, key INDEX, applied in memory (SG close muted, absolute finger angles,
                                 FG_GripConform muted) - for looking at a solve before it is built
        frame:N[:dial]           scene frame N of the opened file as keyed
ENGINE  WB | CY
VIEWS   comma list of: dorsal palm thumb ulnar tips butt fpzoom fp   (default: dorsal,palm,thumb,ulnar,fpzoom)
Cameras (orthographic, 0.26 m wide, hand-fixed so the hand looks the same and only the katana / fingers change):
    dorsal  back of the hand, fingers up        palm   palm side, fingers up
    thumb   from the thumb (radial) side         ulnar  from the little-finger side
    tips    from the finger tips towards the wrist      butt   along the handle from the pommel end
    fpzoom  perspective camera AT THE FP EYE aimed at the hand (36 deg wide) - a zoomed first-person look, not the file camera
    fp      the file camera CAM_FP_Fixed_VFOV60 unchanged (16:9)
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math, json
from mathutils import Vector, Matrix
import sl_lib as S
L, A, T, V = S.L, S.A, S.T, S.V
pb, rig, ob = S.pb, S.rig, S.ob

args = sys.argv[sys.argv.index('--') + 1:]
outdir, prefix, engine, size, state = os.path.abspath(args[0]), args[1], args[2], int(args[3]), args[4]
views = (args[5] if len(args) > 5 else 'dorsal,palm,thumb,ulnar,fpzoom').split(',')
os.makedirs(outdir, exist_ok=True)
scn = bpy.context.scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

info = dict(state=state, file=bpy.data.filepath)
if state == 'approved':
    scn.frame_set(0)
    if S.DIAL_SLASH in rig.constraints:
        rig.constraints[S.DIAL_SLASH].eval_time = 0.0
elif state.startswith('dial:'):
    scn.frame_set(0)
    ad = rig.animation_data
    for fc in [fc for layer in ad.action.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]:
        if S.DIAL_SLASH in fc.data_path:
            fc.mute = True
    rig.constraints[S.DIAL_SLASH].eval_time = float(state.split(':')[1])
elif state.startswith('frame:'):
    scn.frame_set(int(state.split(':')[1]))
elif state.startswith('json:'):
    _, path, idx = state.rsplit(':', 2)[0], state[5:].rsplit(':', 1)[0], int(state.rsplit(':', 1)[1])
    res = json.load(open(path, encoding='utf-8'))
    k = res['keys'][idx]
    scn.frame_set(0)
    ob.data.shape_keys.key_blocks[S.SHAPE_OLD].mute = True
    for b in S.FINGER_BONES:
        pb[b].constraints['SG close (driven by GRIP CLOSE)'].mute = True
        pb[b].rotation_euler = [math.radians(a) for a in k['pose'][b]]
    S.set_socket(k['grip'])
    info['key'] = dict(s=k['s'], grip=k['grip'])
S.update()

scn.render.resolution_percentage = 100
if engine == 'CY':
    scn.render.engine = 'CYCLES'
    scn.cycles.device = 'CPU'
    scn.cycles.samples = 48
    scn.cycles.use_denoising = True
    scn.view_settings.view_transform = 'AgX'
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
    scn.view_settings.view_transform = 'Standard'
scn.render.film_transparent = False
bpy.data.collections['SG_Guides'].hide_render = True
for o in scn.objects:
    if o.name == 'SG_Floor_Reference':
        o.hide_render = True

Mh = (rig.matrix_world @ pb['Hand.R'].matrix).copy()
C = Mh @ Vector((0.0057, 0.068, 0.0246))             # grip centre of the approved grip in the hand
X, Y, Z = (Mh.to_3x3() @ Vector(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
Kb = (Mh.to_3x3() @ Vector((0.9613, 0.2756, 0.0))).normalized()      # approved handle axis
DEF = {'dorsal': (-Z, Y), 'palm': (Z, Y), 'thumb': (X, Y), 'ulnar': (-X, Y), 'tips': (Y, Z), 'butt': (-Kb, Z)}


def make_cam(name, pos, look, up, ortho=None, lens_deg=None):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    scn.collection.objects.link(cam)
    f = (look - pos).normalized()
    r = f.cross(up).normalized()
    u = r.cross(f)
    M = Matrix((r, u, -f)).transposed().to_4x4()
    M.translation = pos
    cam.matrix_world = M
    if ortho:
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = ortho
    else:
        cam.data.sensor_fit = 'HORIZONTAL'
        cam.data.angle = math.radians(lens_deg)
    cam.data.clip_start, cam.data.clip_end = 0.02, 10.0
    return cam


for v in views:
    if v == 'fp':
        cam = bpy.data.objects[A.CAM_FP]
        scn.render.resolution_x, scn.render.resolution_y = size * 16 // 9, size
    elif v == 'fpzoom':
        cam = make_cam('SL_tmp_fpzoom', Vector(S.EYE), C, Vector((0, 0, 1)), lens_deg=36.0)
        scn.render.resolution_x, scn.render.resolution_y = size, size
    else:
        d, up = DEF[v]
        cam = make_cam('SL_tmp_' + v, C + d * 0.6, C, up, ortho=0.26)
        scn.render.resolution_x, scn.render.resolution_y = size, size
    scn.camera = cam
    scn.render.filepath = os.path.join(outdir, '%s_%s.png' % (prefix, v))
    bpy.ops.render.render(write_still=True)
    print('SLR', scn.render.filepath)
with open(os.path.join(outdir, prefix + '_info.json'), 'w', encoding='utf-8') as f:
    json.dump(info, f, indent=1)
print('SLR_DONE dirty=%s (nothing saved)' % bpy.data.is_dirty)
