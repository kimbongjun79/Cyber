"""영상에 없는 동작을 1인칭 카메라로 간이 렌더(Workbench, 640x360). 렌더 결과만 qa_v02에 쓰고 .blend는 저장하지 않음.
blender -b --factory-startup --disable-autoexec <blend> --python qa_render.py -- <out_dir> <action> <start> <end> <step>
"""
import sys, os, math
sys.dont_write_bytecode = True
import bpy
a = sys.argv[sys.argv.index("--") + 1:]
OUT, AN, S, E, ST = os.path.abspath(a[0]), a[1], float(a[2]), float(a[3]), float(a[4])
os.makedirs(OUT, exist_ok=True)
scn = bpy.context.scene
A = bpy.data.actions
objs = {"RArm_Rig": "", "FX_CamShake": "_CamFX", "FX_Body": "_BodyFX", "M6_ScabbardProxy_Mouth": "_ScabbardProxy", "Katana_Cyber_v01": "_SwordParent"}
for on, suf in objs.items():
    ob = bpy.data.objects[on]
    act = A.get(AN + suf)
    if ob.animation_data is None:
        ob.animation_data_create()
    ob.animation_data.action = act
    if act is not None and act.slots:
        ob.animation_data.action_slot = act.slots[0]
scn.render.engine = "BLENDER_WORKBENCH"
scn.display.shading.light = "STUDIO"
scn.display.shading.color_type = "MATERIAL"
scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = 640, 360, 100
scn.render.image_settings.file_format = "PNG"
n = int(round((E - S) / ST))
for i in range(n + 1):
    t = S + i * ST
    f = math.floor(t)
    scn.frame_set(int(f), subframe=t - f)
    scn.render.filepath = os.path.join(OUT, "%04d.png" % i)
    bpy.ops.render.render(write_still=True)
print("QA_RENDER_DONE", n + 1, "dirty", bpy.data.is_dirty)
