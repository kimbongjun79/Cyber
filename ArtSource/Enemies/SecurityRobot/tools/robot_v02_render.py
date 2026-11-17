# SecurityRobot material (PBR) evidence renders. Read-only: opens a blend, renders, never saves.
#   blender -b --factory-startup --disable-autoexec <SecurityRobot_v01.blend|SecurityRobot_v02.blend> --python tools/robot_v02_render.py -- <out_dir> <label> <set> [<set> ...]
# sets (checker and raw change the scene: give each of them its own run, or put them last):
#   pbr      rest pose + aim-end pose, full (front / q3r / side) and close-ups, lit EEVEE, real material
#   quick    rest + aim-end close-ups only
#   nrm      the close-ups with the normal map ON and OFF (Normal Map strength 0)
#   checker  UV checker (base color replaced by a generated checker) full + close-ups
#   raw      the untouched VARCO 30k GLB (hides SR_Body / SR_Visor) full + close-ups, normal map on / off
#   clips    key frames of the five game clips, q3r + side, real material
#   aimcmp   Robot_Idle f0 vs Robot_AimTelegraph f30, full body
#   sil      alpha silhouettes of the same two poses (IoU readability measure)
#   aim      every SR_AimPreview_<direction> action: full body + close-ups
# Camera rules are identical for every blend so before/after images line up: targets are read from the rig (bone heads), never hard-coded per file.
import bpy, sys, os, math
import numpy as np
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, LABEL, SETS = os.path.abspath(argv[0]), argv[1], argv[2:]
os.makedirs(OUT, exist_ok=True)
sc = bpy.data.scenes['SecurityRobot']                  # v02 opens on SR_AimPreview; evidence is rendered from the export scene
for wm in bpy.data.window_managers:
    for w in wm.windows:
        w.scene = sc
assert bpy.context.scene == sc, bpy.context.scene.name
arm = bpy.data.objects['SR_Rig']
body = bpy.data.objects['SR_Body']
CLIP_FRAMES = {'Robot_Idle': (0, 45), 'Robot_AimTelegraph': (0, 5, 12, 21, 30), 'Robot_Fire': (0, 4, 9),
               'Robot_Hit': (0, 2, 11), 'Robot_Exit': (0, 12, 24, 42)}

def set_engine():
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    ee = sc.eevee
    for k, v in (('taa_render_samples', 48), ('use_shadows', True), ('use_gtao', True)):
        if hasattr(ee, k):
            setattr(ee, k, v)
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'None'
    sc.render.resolution_x = sc.render.resolution_y = 1000
    sc.render.film_transparent = False

def lights():
    for o in list(sc.objects):
        if o.type in ('LIGHT', 'CAMERA') or o.name.startswith('QA_'):
            bpy.data.objects.remove(o, do_unlink=True)
    w = bpy.data.worlds.new('QA_World'); w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.16, 0.17, 0.19, 1); bg.inputs['Strength'].default_value = 0.35
    def L(name, kind, energy, loc, aim, size=1.0, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color
        if kind == 'AREA':
            ld.size = size
        o = bpy.data.objects.new(name, ld); sc.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    L('QA_Key', 'AREA', 320, (-2.2, -3.0, 3.2), (0, 0, 1.2), 2.0, (1.0, 0.97, 0.92))
    L('QA_Fill', 'AREA', 110, (2.8, -2.2, 1.6), (0, 0, 1.2), 3.0, (0.85, 0.9, 1.0))
    L('QA_Rim', 'AREA', 300, (0.5, 3.0, 2.8), (0, 0, 1.3), 1.5)
    fl = bpy.data.meshes.new('QA_Floor'); fl.from_pydata([(-4, -4, 0), (4, -4, 0), (4, 4, 0), (-4, 4, 0)], [], [(0, 1, 2, 3)])
    fo = bpy.data.objects.new('QA_Floor', fl); sc.collection.objects.link(fo)
    fm = bpy.data.materials.new('QA_FloorMat'); fm.use_nodes = True
    fb = next(n for n in fm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    fb.inputs['Base Color'].default_value = (0.05, 0.05, 0.055, 1); fb.inputs['Roughness'].default_value = 0.8
    fl.materials.append(fm)
    cd = bpy.data.cameras.new('QA_Cam'); cam = bpy.data.objects.new('QA_Cam', cd); sc.collection.objects.link(cam)
    sc.camera = cam
    return cam

def shoot(cam, target, view_dir, path, lens=50.0, dist=4.0):
    dv = Vector(view_dir).normalized()
    cam.location = Vector(target) + dv * dist
    cam.rotation_euler = (-dv).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens; cam.data.clip_start = 0.05; cam.data.clip_end = 50
    sc.render.filepath = path
    import time
    def good():
        if not os.path.exists(path):
            return False
        im = bpy.data.images.load(path, check_existing=False)
        px = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
        rgb = px.reshape(-1, 4)
        return bool((rgb[:, 3].max() > 0.5) if sc.render.film_transparent else (rgb[:, :3].mean() > 0.01))
    for attempt in range(3):                       # the shared iGPU sometimes returns all-black EEVEE frames
        bpy.ops.render.render(write_still=True)
        if good():
            print('RENDER', path, 'ok'); return
        print('BLACK FRAME, retry', attempt + 1, path)
        time.sleep(3)
    print('RENDER FAILED (GPU context lost) - rerun this set:', path)
    sys.exit(3)

def rest_pose():
    if arm.animation_data:
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()

def pose(action, frame):
    rest_pose()
    arm.animation_data.action = bpy.data.actions[action]
    sc.frame_set(frame)
    bpy.context.view_layer.update()

def P(name, tail=False):
    pb = arm.pose.bones[name]
    return arm.matrix_world @ (pb.tail if tail else pb.head)

def closeups(cam, tag):
    """elbow / wrist / chest / barrel close-ups. Targets and arm-camera directions follow the current pose: the arm cameras look
    perpendicular to the forearm from the outer-front-upper side, so rest and aim poses are both framed side-on."""
    el, wr, mz = P('Forearm_R'), P('Barrel_R'), P('MuzzleSocket')
    ch = (P('Chest') + P('Neck')) / 2 + Vector((0, -0.12, 0))
    a = (wr - el).normalized()
    def perp(v):
        v = Vector(v); return (v - a * v.dot(a)).normalized()
    out = []
    for name, tgt, vd, lens, dist in (
            ('elbow', el, perp((-1.0, -0.6, 0.35)), 85, 1.6),
            ('elbowtop', el, perp((-0.3, -0.2, 1.0)), 85, 1.6),
            ('wrist', wr, perp((-1.0, -0.9, 0.3)) + a * 0.35, 85, 1.3),
            ('chest', ch, (-0.25, -1.0, 0.15), 70, 1.9),
            ('barrel', (wr + mz) / 2, perp((0.3, -1.0, 0.45)) - a * 0.25, 85, 1.5),
            ('guard', P('Hand_L'), (0.55, -1.0, 0.45), 70, 1.7),
            ('armpit', P('UpperArm_R') + Vector((0, -0.05, -0.12)), (-0.8, -1.0, -0.15), 70, 1.6),
            ('headside', P('Head') + Vector((0, -0.1, -0.12)), (-1.0, -0.15, 0.1), 60, 1.8)):
        p = os.path.join(OUT, f'{LABEL}_{tag}_{name}.png')
        shoot(cam, tgt, vd, p, lens, dist)
        out.append(p)
    return out

def fulls(cam, tag):
    for name, vd in (('front', (0, -1, 0.08)), ('q3r', (-0.75, -0.75, 0.2)), ('side', (-1, 0, 0.05))):
        shoot(cam, (0, -0.15, 0.95), vd, os.path.join(OUT, f'{LABEL}_{tag}_{name}.png'), 50, 3.9)

def aim_end():
    pose('Robot_AimTelegraph', 30)

def normal_nodes():
    out = []
    for m in bpy.data.materials:
        if m.node_tree:
            out += [n for n in m.node_tree.nodes if n.type == 'NORMAL_MAP']
    return out

def checker_on():
    img = bpy.data.images.new('QA_Checker', 2048, 2048)
    img.generated_type = 'COLOR_GRID'
    for m in (body.data.materials[0],):
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
        uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = body.data.uv_layers.active.name
        nt.links.new(uvn.outputs['UV'], t.inputs['Vector'])
        nt.links.new(t.outputs['Color'], bsdf.inputs['Base Color'])
        for s in ('Metallic',):
            for l in list(bsdf.inputs[s].links):
                nt.links.remove(l)
            bsdf.inputs[s].default_value = 0.0
        for l in list(bsdf.inputs['Roughness'].links):
            nt.links.remove(l)
        bsdf.inputs['Roughness'].default_value = 0.6
    for n in normal_nodes():
        n.inputs['Strength'].default_value = 0.0

set_engine()
cam = lights()
for s in SETS:
    if s == 'pbr':
        rest_pose(); fulls(cam, 'rest'); closeups(cam, 'rest')
        aim_end(); fulls(cam, 'aim'); closeups(cam, 'aim')
    elif s == 'aimcmp':                   # Idle f0 vs AimTelegraph f30, same full-body cameras (silhouette read)
        for act, f, tag in (('Robot_Idle', 0, 'idle'), ('Robot_AimTelegraph', 30, 'aim')):
            pose(act, f); fulls(cam, f'cmp_{tag}')
    elif s == 'sil':                      # alpha silhouettes (no floor) of Idle f0 / AimTelegraph f30 for an IoU readability measure
        sc.render.film_transparent = True
        bpy.data.objects['QA_Floor'].hide_render = True
        sc.render.resolution_x = sc.render.resolution_y = 600
        for act, f, tag in (('Robot_Idle', 0, 'idle'), ('Robot_AimTelegraph', 30, 'aim')):
            pose(act, f)
            for name, vd in (('front', (0, -1, 0.0)), ('side', (-1, 0, 0.0))):
                cam.data.type = 'ORTHO'; cam.data.ortho_scale = 2.4
                shoot(cam, (0, -0.15, 0.95), vd, os.path.join(OUT, f'{LABEL}_sil_{tag}_{name}.png'), 50, 6.0)
        cam.data.type = 'PERSP'; sc.render.film_transparent = False; bpy.data.objects['QA_Floor'].hide_render = False
        sc.render.resolution_x = sc.render.resolution_y = 1000
    elif s == 'quick':                    # working check: rest + aim-end close-ups only
        rest_pose(); closeups(cam, 'rest')
        aim_end(); closeups(cam, 'aim')
    elif s == 'nrm':
        for strength, tag in ((1.0, 'nrmON'), (0.0, 'nrmOFF')):
            for n in normal_nodes():
                n.inputs['Strength'].default_value = strength
            rest_pose(); closeups(cam, f'rest_{tag}')
            aim_end(); closeups(cam, f'aim_{tag}')
        for n in normal_nodes():
            n.inputs['Strength'].default_value = 1.0
    elif s == 'checker':
        checker_on()
        rest_pose(); fulls(cam, 'checker_rest'); closeups(cam, 'checker_rest')
        aim_end(); closeups(cam, 'checker_aim')
    elif s == 'clips':
        sc.render.resolution_x, sc.render.resolution_y = 700, 800
        for act, frames in CLIP_FRAMES.items():
            for f in frames:
                pose(act, f)
                for name, vd in (('q3r', (-0.75, -0.75, 0.2)), ('side', (-1, 0, 0.05))):
                    shoot(cam, (0, -0.25, 0.9), vd, os.path.join(OUT, f'{LABEL}_clip_{act}_{f:02d}_{name}.png'), 50, 4.2)
        sc.render.resolution_x = sc.render.resolution_y = 1000
    elif s == 'aim':
        for act in sorted(a.name for a in bpy.data.actions if a.name.startswith('SR_AimPreview_')
                          and a.name not in ('SR_AimPreview_Base', 'SR_AimPreview_User')):
            pose(act, 0)
            tag = act.replace('SR_AimPreview_', 'aimprev_')
            fulls(cam, tag)
            closeups(cam, tag)
    elif s == 'raw':                      # the untouched VARCO 30k GLB, aligned exactly like robot_build.py prep (joints.json scale/shift)
        import json
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        info = json.load(open(os.path.join(root, 'work', 'joints.json')))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(root, 'VARCO_raw', 'Robot_VARCO_raw_A_b912ec38.glb'))
        raw = next(o for o in bpy.data.objects if o not in before and o.type == 'MESH')
        raw.data.transform(Matrix.Scale(info['scale'], 4) @ Matrix.Translation(Vector(info['shift'])))
        raw.matrix_world = Matrix.Identity(4)
        for o in (body, bpy.data.objects['SR_Visor']):
            o.hide_render = True
        rest_pose(); fulls(cam, 'raw'); closeups(cam, 'raw')
        for n in [n for m in raw.data.materials for n in m.node_tree.nodes if n.type == 'NORMAL_MAP']:
            n.inputs['Strength'].default_value = 0.0
        closeups(cam, 'raw_nrmOFF')
print('DONE', LABEL, SETS)
