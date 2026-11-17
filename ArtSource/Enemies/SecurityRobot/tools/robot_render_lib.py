# Shared render helpers for SecurityRobot evidence (background Blender only). exec'd by other tool scripts.
import bpy, os, math, mathutils

def world_bbox(objs):
    ws = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        ws += [oe.matrix_world @ v.co for v in me.vertices]
        oe.to_mesh_clear()
    mn = mathutils.Vector([min(w[i] for w in ws) for i in range(3)])
    mx = mathutils.Vector([max(w[i] for w in ws) for i in range(3)])
    return mn, mx

def setup_render(res=(900, 1200), color_type='TEXTURE'):
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'STUDIO'
    sc.display.shading.color_type = color_type
    sc.display.shading.show_cavity = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new('w')
    cam = bpy.data.objects.get('EvidenceCam')
    if cam is None:
        cam = bpy.data.objects.new('EvidenceCam', bpy.data.cameras.new('EvidenceCam'))
        sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = 'ORTHO'
    return cam

def shoot(cam, target, view_dir, ortho, path, dist=10.0):
    """view_dir: direction FROM target TO camera (Blender world)."""
    dv = mathutils.Vector(view_dir).normalized()
    cam.location = mathutils.Vector(target) + dv * dist
    up = 'Y'
    cam.rotation_euler = (-dv).to_track_quat('-Z', up).to_euler()
    cam.data.ortho_scale = ortho
    cam.data.clip_end = dist * 3
    bpy.context.scene.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)
