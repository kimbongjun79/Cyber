"""Look at pose candidates of sl_pose_solve.py before choosing (read-only work-file renders, Workbench; nothing saved to a .blend).

  blender -b --factory-startup --disable-autoexec slashgrip/work/BASE.blend --python slashgrip/tools/sl_candidates_render.py -- CANDS.json POSE_ID OUTDIR [W]

CANDS.json = the *_cands.json of a solver run (or {POSE_ID: [{p: [...8 params...]}]}).  Every candidate of POSE_ID is applied (same
parameter mapping as the solver: katana placed in the world, hand from the dial's grip, IK target snapped to the reached hand), measured
and rendered from the file's FP camera and from the left side (same temporary camera as tools/c3v2_render.py).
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
cands = json.load(open(args[0], encoding='utf-8'))[args[1]]
outdir = os.path.abspath(args[2])
W = int(args[3]) if len(args) > 3 else 960
os.makedirs(outdir, exist_ok=True)
ref = json.load(open(S.REF3, encoding='utf-8'))
P = [p for p in ref['poses'] if p['id'] == args[1]][0]
scn = bpy.context.scene
rig.animation_data.action = None
dial = rig.constraints[S.DIAL_SLASH]
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
scn.render.engine = 'BLENDER_WORKBENCH'
sh = scn.display.shading
sh.light, sh.color_type, sh.show_cavity, sh.show_object_outline = 'STUDIO', 'MATERIAL', True, True
scn.display.render_aa = '8'
scn.view_settings.view_transform = 'Standard'
bpy.data.collections['SG_Guides'].hide_render = True
cam_fp = bpy.data.objects[A.CAM_FP]
cam_side = bpy.data.objects.new('SL_TmpCam_SideLeft', bpy.data.cameras.new('SL_TmpCam_SideLeft'))
scn.collection.objects.link(cam_side)
cam_side.data.type = 'ORTHO'
cam_side.data.ortho_scale = 2.0
cam_side.data.clip_start, cam_side.data.clip_end = 0.1, 10.0
fwd, up = Vector((1, 0, 0)), Vector((0, 0, 1))
Mc = Matrix((fwd.cross(up), up, -fwd)).transposed().to_4x4()
Mc.translation = Vector((-3.0, 0.375, 1.72))
cam_side.matrix_world = Mc
fr = M.Frame()
out = []
for i, c in enumerate(cands):
    p = c['p']
    k = round(max(0.0, min(1.0, float(p[7]))), 2)
    dial.eval_time = k
    L.update()
    sih = ((rig.matrix_world @ pb['Hand.R'].matrix).inverted() @ S.sword.matrix_world).copy()
    L.apply(L.sword_matrix(p) @ sih.inverted(), p[6])
    Mh = (rig.matrix_world @ pb['Hand.R'].matrix).copy()
    pb[A.IK_HAND].matrix = Mh
    L.update()
    m = V.measure()
    fr.eval()
    rep = fr.report(area=False)
    ea = V.edge_scr_angle(m)
    ts, gs = L.scr(m['tip']), L.scr(m['guard'])
    row = dict(index=i, dial=k, p=p, channels=dict(L.get_channels(), dial=k), tip=ts and list(ts), guard=gs and list(gs), angles=m['ang'], swivel=m['swivel'],
               chord_heading=math.degrees(math.atan2(m['chord'].x, m['chord'].y)), chord_elev=math.degrees(math.asin(m['chord'].z)),
               fore_heading=math.degrees(math.atan2(m['fore_dir'].x, m['fore_dir'].y)), fore_elev=math.degrees(math.asin(m['fore_dir'].z)),
               blade_fore_deg=m['blade_fore_deg'], flat_visibility=V.flat_visibility(m), edge_screen_angle=ea,
               edge_side_error=(V.ang_diff(ea, P['edge_scr'][0]) if (ea is not None and P.get('edge_scr')) else None),
               hand_vs_katana=rep['hand_vs_katana_tri_pairs'], hit_groups=rep['hit_groups'], arm_vs_katana=rep['arm_vs_katana_tri_pairs'], self_pairs=rep['self_tri_pairs'],
               gap_mm=m['gap_mm'], turn_deg=m['turn_deg'], margin=min(m['margin'].values()), elbow_world=S.vec(m['elbow']), wrist_world=S.vec(m['wrist']))
    out.append(row)
    for v, cam, res in (('fp', cam_fp, (W, W * 9 // 16)), ('side', cam_side, (W * 3 // 4, W * 9 // 16))):
        scn.camera = cam
        scn.render.resolution_x, scn.render.resolution_y = res
        scn.render.resolution_percentage = 100
        scn.render.filepath = os.path.join(outdir, '%s_c%d_%s.png' % (P['id'], i, v))
        bpy.ops.render.render(write_still=True)
    print('SLC %s cand %d dial %.2f | chord head %+.0f elev %+.0f | fore head %+.0f elev %+.0f | tw %+.0f fx %+.0f dv %+.0f el %.0f sw %+.0f | tip %s guard %s | edge err %s flat vis %.2f | hits %d %s arm %d self %d | margin %.1f' % (
        P['id'], i, k, row['chord_heading'], row['chord_elev'], row['fore_heading'], row['fore_elev'], m['ang']['twist'], m['ang']['flex'], m['ang']['dev'], m['ang']['elbow'], m['swivel'],
        ts and [round(x, 1) for x in ts[:2]], gs and [round(x, 1) for x in gs[:2]], None if row['edge_side_error'] is None else round(row['edge_side_error']), row['flat_visibility'],
        row['hand_vs_katana'], row['hit_groups'], row['arm_vs_katana'], row['self_pairs'], row['margin']))
    sys.stdout.flush()
with open(os.path.join(outdir, '%s_candidates.json' % P['id']), 'w', encoding='utf-8') as f:
    json.dump(out, f, indent=1)
print('SLC_DONE dirty=%s (nothing saved)' % bpy.data.is_dirty)
