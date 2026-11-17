"""QA floor / occlusion probe (read-only). blender -b --factory-startup --disable-autoexec FILE --python q_floor.py -- OUT.json
Per integer frame: lowest katana / arm vertex Z vs floor Z, and how many katana/arm vertices inside the FP frustum are
actually visible from the camera (ray cast against the scene; hits on the floor = occluded by the floor)."""
import bpy, sys, json, math
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
out = sys.argv[sys.argv.index('--') + 1]
scn = bpy.context.scene
rig = bpy.data.objects['RArm_Rig']
kat = bpy.data.objects['Katana_Cyber_v01']
arm = bpy.data.objects['RArm_Mesh']
cam = bpy.data.objects['CAM_FP_Fixed_VFOV60']
floor = bpy.data.objects['SG_Floor_Reference']
fz = max((floor.matrix_world @ v.co).z for v in floor.data.vertices)
fb = [floor.matrix_world @ v.co for v in floor.data.vertices]
R = dict(floor_z=fz, floor_xy_bounds=[min(v.x for v in fb), max(v.x for v in fb), min(v.y for v in fb), max(v.y for v in fb)],
         cam_loc=list(cam.matrix_world.translation), actions={})
for name in ('Combo3_Attack3', 'Combo3_Recover_After1', 'Combo3_Recover_After2'):
    a = bpy.data.actions[name]
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]
    rows = []
    for f in range(int(a.frame_range[0]), int(a.frame_range[1]) + 1):
        scn.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        cpos = cam.matrix_world.translation
        res = {}
        for ob, step in ((kat, 25), (arm, 2)):
            oe = ob.evaluated_get(dg)
            me = oe.to_mesh()
            V = [oe.matrix_world @ v.co for v in me.vertices]
            oe.to_mesh_clear()
            infr = vis = by_floor = 0
            for p in V[::step]:
                c = world_to_camera_view(scn, cam, p)
                if not (c.z > cam.data.clip_start and 0 <= c.x <= 1 and 0 <= c.y <= 1):
                    continue
                infr += 1
                d = p - cpos
                hit, loc, nor, idx, hob, mtx = scn.ray_cast(dg, cpos, d.normalized(), distance=d.length - 1e-3)
                if not hit:
                    vis += 1
                elif hob.name == floor.name:
                    by_floor += 1
                else:
                    vis += 1  # self/other-object occlusion still means the object is on screen
            res[ob.name] = dict(min_z=min(p.z for p in V), in_frustum=infr, visible=vis, hidden_by_floor=by_floor, below_floor=sum(1 for p in V if p.z < fz))
        rows.append(dict(f=f, **{k: v for k, v in res.items()}))
    R['actions'][name] = rows
json.dump(R, open(out, 'w', encoding='utf-8'), indent=0)
print('QFLOOR_DONE dirty=%s' % bpy.data.is_dirty)
