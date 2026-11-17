"""Real Blender UI screenshots of RArm_SwordRig_v01.blend in a separate GUI Blender (Python auto-run off).

  blender --factory-startup --disable-autoexec --enable-event-simulate RArm_SwordRig_v01.blend
          --python tools/ra_ui_shot.py -- OUTDIR

Nothing is saved.  The window is captured exactly as the file opens, then each state is set through the same RNA
properties the UI edits (dial 'Evaluation Time', IK_Hand.R / IK_ElbowPole.R pose-bone location / rotation), the UI is
redrawn and the full window + the Properties editor are captured.  'overview' states turn the viewport from the saved
camera view to a perspective view of the whole arm with bone names on (display only); the read-out state opens the
collapsed Custom Properties panel with two simulated clicks (this is why --enable-event-simulate is needed).
Writes UI_screenshot_log.txt.
"""
import bpy, os, sys, json, math
from mathutils import Vector, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ra_lib as A

OUT = os.path.abspath(sys.argv[sys.argv.index('--') + 1])
os.makedirs(OUT, exist_ok=True)


def ik_world(dx, dy, dz):
    rig = bpy.data.objects[A.RIG]
    return rig.data.bones[A.IK_HAND].matrix_local.to_3x3().inverted() @ Vector((dx, dy, dz))


# name, dials (close, pose, check, variant) | None = as opened, IK_Hand.R location, IK_Hand.R rotation (axis, deg),
# pole location, properties tab, viewport ('cam' | 'overview'), properties scroll steps
STATES = [
    ('a_as_opened', None, None, None, None, None, 'cam', 0),
    ('b_as_opened_overview_named_controls', (1, 0, 0), None, None, None, 'CONSTRAINT', 'overview', 0),
    ('c_ik_target_moved_left_up', (1, 0, 0), ik_world(-0.08, 0.0, 0.06), None, None, 'CONSTRAINT', 'overview', 0),
    ('d_ik_target_turned_fp', (1, 0, 0), None, ((0, 1, 0), -40), None, 'CONSTRAINT', 'cam', 0),
    ('e_elbow_pole_moved_down', (1, 0, 0), None, None, Vector((0.0, 0.0, -0.25)), 'CONSTRAINT', 'overview', 0),
    ('f_sword_pose_1_forward', (1, 1, 0), None, None, None, 'CONSTRAINT', 'cam', 0),
    ('f2_sword_pose_1_variant_exact', (1, 1, 0, 1), None, None, None, 'CONSTRAINT', 'cam', 3),
    ('f3_sword_pose_0875_exact_elbow_rising', (1, 0.875, 0, 1), None, None, None, 'CONSTRAINT', 'overview', 3),
    ('g_swing_check_05_ready', (1, 0, 0.5), None, None, None, 'CONSTRAINT', 'cam', 9),
    ('g2_swing_check_0125_from_exact_unwinding', (1, 1, 0.125, 1), None, None, None, 'CONSTRAINT', 'overview', 9),
    ('h_swing_check_1_finish', (1, 0, 1.0), None, None, None, 'CONSTRAINT', 'cam', 9),
    ('i_grip_close_0_at_ready', (0, 0, 0.5), None, None, None, 'CONSTRAINT', 'cam', 0),
    ('j_out_of_reach_readout', (1, 0, 0), ik_world(0.10, 0.22, 0.0), None, None, 'OBJECT', 'overview', 0),
    ('l_wrist_over_limit_turn_gap_readout', (1, 0, 0), None, ((0, 0, 1), 60), None, 'OBJECT', 'overview', 0),
    ('k_back_to_normal', (1, 0, 0), None, None, None, 'CONSTRAINT', 'cam', 0),
]
log = []
step = {'i': -1, 'sub': 0}


def ctx():
    win = bpy.context.window_manager.windows[0]
    scr = win.screen
    props = next(a for a in scr.areas if a.type == 'PROPERTIES')
    v3d = next(a for a in scr.areas if a.type == 'VIEW_3D')
    return win, scr, props, v3d


def click(win, area, y_from_top):
    x, y = area.x + 160, area.y + area.height - y_from_top
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    win.event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
    win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)


SAVED = {}


def set_view(v3d, mode):
    r3d = v3d.spaces.active.region_3d
    rig = bpy.data.objects[A.RIG]
    if not SAVED:
        SAVED.update(persp=r3d.view_perspective, loc=r3d.view_location.copy(), rot=r3d.view_rotation.copy(),
                     dist=r3d.view_distance)
    if mode == 'cam':
        r3d.view_perspective = 'CAMERA'
        rig.data.show_names = False
        return
    centre = (A.SHOULDER + rig.pose.bones['Hand.R'].head) / 2
    eye_dir = Vector((0.95, 1.25, 0.75)).normalized()
    r3d.view_perspective = 'PERSP'
    r3d.view_location = centre
    r3d.view_rotation = eye_dir.to_track_quat('Z', 'Y')
    r3d.view_distance = 1.35
    rig.data.show_names = True


def apply(state):
    _, dials, loc, rot, pole, tab, view, scroll = state
    win, scr, props, v3d = ctx()
    rig = bpy.data.objects[A.RIG]
    pb = rig.pose.bones
    d = tuple(dials) + (0,) * (4 - len(dials))
    (rig.constraints[A.DIAL_CLOSE].eval_time, rig.constraints[A.DIAL_POSE].eval_time, rig.constraints[A.DIAL_CHECK].eval_time,
     rig.constraints[A.DIAL_VARIANT].eval_time) = d
    pb[A.IK_HAND].location = loc if loc is not None else (0, 0, 0)
    pb[A.IK_HAND].rotation_quaternion = Quaternion(Vector(rot[0]), math.radians(rot[1])) if rot else (1, 0, 0, 0)
    pb[A.IK_POLE].location = pole if pole is not None else (0, 0, 0)
    props.spaces.active.context = tab
    bpy.context.view_layer.update()
    set_view(v3d, view)
    reg = next(r for r in props.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win, area=props, region=reg):
        bpy.ops.view2d.scroll_up(page=True)
        bpy.ops.view2d.scroll_up(page=True)
        for _ in range(scroll):
            bpy.ops.view2d.scroll_down(page=False)


def shots():
    win, scr, props, v3d = ctx()
    i = step['i']
    if i >= 0 and STATES[i][0].startswith('j_') and step['sub'] < 2:
        # Object tab as opened: Transform open, the rest collapsed. Close Transform, open Custom Properties.
        click(win, props, (226, 604)[step['sub']])
        step['sub'] += 1
        with bpy.context.temp_override(window=win, screen=scr):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        return 1.0
    if i >= 0:
        name = STATES[i][0]
        with bpy.context.temp_override(window=win, screen=scr):
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, 'UI_%s_window.png' % name))
        with bpy.context.temp_override(window=win, screen=scr, area=props):
            bpy.ops.screen.screenshot_area(filepath=os.path.join(OUT, 'UI_%s_properties.png' % name))
        rig = bpy.data.objects[A.RIG]
        pb = rig.pose.bones
        sw = bpy.data.objects[A.SWORD]
        log.append(json.dumps({
            'state': name, 'file': bpy.data.filepath, 'python_autorun': bpy.context.preferences.filepaths.use_scripts_auto_execute,
            'active_object': bpy.context.view_layer.objects.active.name, 'mode': rig.mode,
            'active_bone': rig.data.bones.active.name if rig.data.bones.active else None,
            'selected_bones': [p.name for p in pb if p.select], 'properties_tab': props.spaces.active.context,
            'viewport': v3d.spaces.active.region_3d.view_perspective,
            'dials': [round(rig.constraints[n].eval_time, 3) for n in (A.DIAL_CLOSE, A.DIAL_POSE, A.DIAL_CHECK, A.DIAL_VARIANT)],
            'ik_hand_location': [round(x, 4) for x in pb[A.IK_HAND].location],
            'ik_pole_location': [round(x, 4) for x in pb[A.IK_POLE].location],
            'wrist_world': [round(x, 4) for x in (rig.matrix_world @ pb['Hand.R'].head)],
            'elbow_world': [round(x, 4) for x in (rig.matrix_world @ pb[A.FORE].head)],
            'sword_axis_world': [round(x, 4) for x in sw.matrix_world.col[2].xyz],
            'readout_reach_gap_mm': round(rig[A.READ_GAP], 2), 'readout_turn_gap_deg': round(rig[A.READ_TURN], 2),
            'sword_pose_cap': round(rig[A.PROP_CAP], 3)}))
    step['i'] = i = i + 1
    step['sub'] = 0
    if i >= len(STATES):
        with open(os.path.join(OUT, 'UI_screenshot_log.txt'), 'w') as f:
            f.write('\n'.join(log) + '\n')
        bpy.ops.wm.quit_blender()
        return None
    if STATES[i][1] is not None:
        apply(STATES[i])
    with bpy.context.temp_override(window=win, screen=scr):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
    return 1.5


def safe(fn):
    def run():
        try:
            return fn()
        except Exception:
            import traceback
            traceback.print_exc()
            bpy.ops.wm.quit_blender()
            return None
    return run


bpy.app.timers.register(safe(shots), first_interval=4.0)
