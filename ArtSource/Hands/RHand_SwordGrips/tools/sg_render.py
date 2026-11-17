"""Render evidence images from RHand_SwordGrips_v01.blend by setting the two dials (nothing is saved).

  blender -b --factory-startup --disable-autoexec <blend> --python tools/sg_render.py -- OUTDIR PREFIX SCALE JOB ...
JOB  cam=<camera>,close=<0..1>,pose=<0..1>,name=<file stem>[,engine=CYCLES|EEVEE|WORKBENCH]
Default engine is Cycles on the CPU (48 samples + denoise): on this workstation EEVEE returned black frames at full
resolution while other Blender sessions held the GPU.
"""
import bpy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sg_lib as L

args = sys.argv[sys.argv.index('--') + 1:]
outdir, prefix, scale = os.path.abspath(args[0]), args[1], int(args[2])
scn = bpy.context.scene
scn.render.resolution_percentage = scale
scn.eevee.taa_render_samples = 32
scn.cycles.device = 'CPU'
scn.cycles.samples = 48
scn.cycles.use_denoising = True
for job in args[3:]:
    kv = dict(p.split('=') for p in job.split(','))
    L.set_dials(close=float(kv['close']), pose=float(kv['pose']))
    cam = bpy.data.objects[kv['cam']]
    scn.camera = cam
    engine = kv.get('engine', 'CYCLES')
    if engine == 'WORKBENCH':
        scn.render.engine = 'BLENDER_WORKBENCH'
        scn.display.shading.light = 'STUDIO'
        scn.display.shading.color_type = 'MATERIAL'
    else:
        scn.render.engine = 'BLENDER_EEVEE' if engine == 'EEVEE' else 'CYCLES'
    bpy.data.collections['SG_Guides'].hide_render = kv.get('guides', '0') != '1'
    if cam.name != L.CAM_FP:
        scn.render.resolution_x, scn.render.resolution_y = 1200, 1200
    else:
        scn.render.resolution_x, scn.render.resolution_y = 1920, 1080
    scn.render.filepath = os.path.join(outdir, '%s%s.png' % (prefix, kv['name']))
    bpy.ops.render.render(write_still=True)
    print('rendered', scn.render.filepath)
