"""Read-only probe of the v08b scene: camera, katana and right-arm extents in the idle (Combo3_Attack3 f0) and guard (Katana_GuardHold) poses.
  blender -b --factory-startup --disable-autoexec CyberArm_v08b.blend --python dg_probe.py -- OUT.json"""
import sys, json
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

out = sys.argv[sys.argv.index("--") + 1:][0]
scn = bpy.context.scene
rig = bpy.data.objects["RArm_Rig"]; kat = bpy.data.objects["Katana_Cyber_v01"]; cam = bpy.data.objects["CAM_FP_Anim"]


def setact(an):
    a = bpy.data.actions[an]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX")):
        fa = bpy.data.actions.get(an + suf); o = bpy.data.objects[ob]
        if fa:
            o.animation_data.action = fa; o.animation_data.action_slot = fa.slots[0]
        else:
            o.animation_data.action = None


def pts(ob, step=1):
    dg = bpy.context.evaluated_depsgraph_get(); oe = ob.evaluated_get(dg); me = oe.to_mesh()
    P = [ob.matrix_world @ v.co for v in list(me.vertices)[::step]]; oe.to_mesh_clear(); return P


R = {"camera": {"lens": cam.data.lens, "sensor_w": cam.data.sensor_width, "sensor_fit": cam.data.sensor_fit, "angle_y_deg": cam.data.angle_y * 57.29578,
                "angle_x_deg": cam.data.angle_x * 57.29578, "res": [scn.render.resolution_x, scn.render.resolution_y]}}
arm = [o for o in bpy.data.collections["CA_CyberArm"].objects if o.type == "MESH"]
for an, frames in (("Combo3_Attack3", [0]), ("Katana_GuardHold", [0, 10, 20, 30]), ("Katana_GuardEnter", [0, 11]), ("Katana_GuardExit", [0, 13])):
    setact(an)
    for f in frames:
        scn.frame_set(f)
        k = pts(kat, 7); A = []
        for o in arm:
            A += pts(o, 23)
        key = "%s_f%d" % (an, f)
        kb = [[min(p[i] for p in k) for i in range(3)], [max(p[i] for p in k) for i in range(3)]]
        ab = [[min(p[i] for p in A) for i in range(3)], [max(p[i] for p in A) for i in range(3)]]
        # katana samples along its length in camera space (u,v,depth) for the left half of the screen
        kc = [tuple(world_to_camera_view(scn, cam, p)) for p in k]
        left = [p for p, c in zip(k, kc) if c[0] < 0.5 and c[2] > 0]
        H = rig.matrix_world @ rig.pose.bones["Hand.R"].head
        R[key] = {"katana_bbox": kb, "arm_bbox": ab, "hand_R": list(H), "cam_world": [list(r) for r in cam.matrix_world],
                  "katana_left_half_pts": [list(p) for p in left[::max(1, len(left) // 60)]],
                  "katana_minx_point": list(min(k, key=lambda p: p.x)),
                  "katana_screen_u_range": [min(c[0] for c in kc), max(c[0] for c in kc)],
                  "arm_screen_u_min": min(world_to_camera_view(scn, cam, p)[0] for p in A)}
json.dump(R, open(out, "w"), indent=1)
print("WROTE", out)
