"""Render an ALTERNATIVE solution of one pose that is NOT keyed in the delivered file (applied in memory only; nothing is saved).

  blender -b --factory-startup --disable-autoexec Combo3_keyposes_v03_slashgrip.blend --python slashgrip/tools/sl_render_alt.py -- POSES_ALT.json POSE_ID OUTDIR TAG [W_FP] [W_SIDE]

POSES_ALT.json = a result of sl_pose_solve.py.  The pose action is detached in memory, the channels of POSE_ID (IK_Hand.R, IK_ElbowPole.R, the
dial) are set, and the pose is rendered with the same settings and cameras as tools/c3v2_render.py (Cycles CPU 48 spp + denoise, AgX;
fp = the file camera, side = the same temporary left-side orthographic camera).  A JSON with the measured values is written next to it.
"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, json, math
from mathutils import Vector, Matrix
import sl_lib as S
import sl_meas as M
L, A, T, V = S.L, S.A, S.T, S.V
rig, pb = S.rig, S.pb
args = sys.argv[sys.argv.index('--') + 1:]
sol = json.load(open(args[0], encoding='utf-8'))
pid, outdir, tag = args[1], os.path.abspath(args[2]), args[3]
WF = int(args[4]) if len(args) > 4 else 1920
WS = int(args[5]) if len(args) > 5 else 1600
os.makedirs(outdir, exist_ok=True)
ref = json.load(open(S.REF3, encoding='utf-8'))
P = [p for p in ref['poses'] if p['id'] == pid][0]
scn = bpy.context.scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
scn.frame_set(P['scene_frame'])
rig.animation_data.action = None
ch = sol[pid]['channels']
rig.constraints[S.DIAL_SLASH].eval_time = float(ch.get('dial', 0.0))
L.set_channels(ch)
m = V.measure()
fr = M.Frame()
fr.eval()
rep = fr.report(area=False)
ea = V.edge_scr_angle(m)
ts, gs = L.scr(m['tip']), L.scr(m['guard'])
rb, bs = V.ref_blade(P), V.blade_scr(m)
info = dict(pose=pid, tag=tag, source=args[0], channels=ch, tip=ts and list(ts), guard=gs and list(gs), angles=m['ang'], swivel=m['swivel'], margin=min(m['margin'].values()),
            tip_d=(None if not (ts and P['tip'][0] is not None) else [ts[0] - P['tip'][0], ts[1] - P['tip'][1]]),
            guard_d=(None if not (gs and P['guard'][0] is not None) else [gs[0] - P['guard'][0], gs[1] - P['guard'][1]]),
            blade_angle_ref=(V.scr_angle(rb[0], rb[1]) if rb else None), blade_angle_rig=(V.scr_angle(bs[0], bs[1]) if bs else None),
            length_ratio=(math.hypot((bs[1][0] - bs[0][0]) * 16, (bs[1][1] - bs[0][1]) * 9) / math.hypot((rb[1][0] - rb[0][0]) * 16, (rb[1][1] - rb[0][1]) * 9) if (rb and bs and bs[2] == 1.0) else None),
            chord_heading_deg=math.degrees(math.atan2(m['chord'].x, m['chord'].y)), chord_elev_deg=math.degrees(math.asin(m['chord'].z)),
            fore_heading_deg=math.degrees(math.atan2(m['fore_dir'].x, m['fore_dir'].y)), fore_elev_deg=math.degrees(math.asin(m['fore_dir'].z)),
            blade_fore_deg=m['blade_fore_deg'], flat_visibility=V.flat_visibility(m), edge_screen_angle=ea,
            edge_side_error=(V.ang_diff(ea, P['edge_scr'][0]) if (ea is not None and P.get('edge_scr')) else None),
            dir3d_diff_deg=(math.degrees(m['chord'].angle(Vector(P['dir']).normalized())) if P.get('dir') else None),
            gap_mm=m['gap_mm'], turn_deg=m['turn_deg'], hand_vs_katana=rep['hand_vs_katana_tri_pairs'], arm_vs_katana=rep['arm_vs_katana_tri_pairs'], self_pairs=rep['self_tri_pairs'],
            collisions=T.collisions(), world={k: S.vec(m[k]) for k in ('tip', 'guard', 'pommel', 'hand', 'wrist', 'elbow')})
print('SLALT', json.dumps({k: v for k, v in info.items() if k not in ('channels', 'world', 'collisions')}))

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
for v, cam, res in (('fp', cam_fp, (WF, WF * 9 // 16)), ('side', cam_side, (WS, WS * 3 // 4))):
    scn.camera = cam
    scn.render.resolution_x, scn.render.resolution_y = res
    scn.render.filepath = os.path.join(outdir, '%s_%s_%s.png' % (pid, tag, v))
    bpy.ops.render.render(write_still=True)
with open(os.path.join(outdir, '%s_%s.json' % (pid, tag)), 'w', encoding='utf-8') as f:
    json.dump(info, f, indent=1)
print('SLALT_DONE dirty=%s (nothing saved)' % bpy.data.is_dirty)
