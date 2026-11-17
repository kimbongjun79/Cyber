"""Blender UI pass on RHand_SwordGrips_v01.blend in a separate GUI Blender process (Python auto-run off).

  blender --factory-startup --disable-autoexec RHand_SwordGrips_v01.blend --python tools/sg_ui_shot.py -- layout
      widens the Properties editor of the saved Layout screen (so the dial names are readable), keeps the dials at
      their defaults (GRIP CLOSE 1, SWORD POSE 0), saves the file in place, quits.
  blender --factory-startup --disable-autoexec RHand_SwordGrips_v01.blend --python tools/sg_ui_shot.py -- shots OUTDIR
      changes nothing in the layout: screenshots the window exactly as the file opens, then sets the two dial values
      through the same RNA property the 'Evaluation Time' slider edits, lets the UI redraw and screenshots each state
      (full window + Properties editor only), writes UI_screenshot_log.txt and quits without saving.
"""
import bpy, os, sys, json

ARGS = sys.argv[sys.argv.index('--') + 1:]
MODE = ARGS[0]
OUT = os.path.abspath(ARGS[1]) if MODE == 'shots' else None
RIG = 'RHand_Rig'
DC = 'GRIP CLOSE  0=open  1=sword grasp'
DP = 'SWORD POSE  0=normal  1=forward'
STATES = [('a_as_opened_close1_pose0', None, None), ('b_close0_pose0', 0.0, 0.0), ('c_close05_pose0', 0.5, 0.0),
          ('d_close1_pose05', 1.0, 0.5), ('e_close1_pose1', 1.0, 1.0), ('f_close0_pose1', 0.0, 1.0),
          ('g_back_close1_pose0', 1.0, 0.0)]
log = []
step = {'i': -1}


def ctx():
    win = bpy.context.window_manager.windows[0]
    scr = win.screen
    props = next(a for a in scr.areas if a.type == 'PROPERTIES')
    v3d = next(a for a in scr.areas if a.type == 'VIEW_3D')
    return win, scr, props, v3d


def layout():
    """area_move only polls when the mouse is not inside a region, so the cursor is warped onto the vertical
    edge between the 3D viewport and the Properties editor (or off the window) and the edge is then moved."""
    win, scr, props, v3d = ctx()
    y = props.y + props.height // 2
    tries = [(v3d.x + v3d.width + d, y) for d in (0, 1, 2, -1)] + [(-30, -30), (win.width + 30, y)]
    if step['i'] < 0:
        step['before'] = props.width
        step['edge'] = v3d.x + v3d.width + 1
    elif props.width <= step['before']:
        try:
            with bpy.context.temp_override(window=win, screen=scr):
                r = bpy.ops.screen.area_move(x=step['edge'], y=y, delta=-(780 - props.width))
            print('SG_UI area_move after cursor at', tries[step['i']], r)
        except RuntimeError as e:
            print('SG_UI area_move after cursor at', tries[step['i']], 'poll failed')
    if props.width <= step['before'] and step['i'] + 1 < len(tries):
        step['i'] += 1
        win.cursor_warp(*tries[step['i']])
        return 0.6
    rig = bpy.data.objects[RIG]
    rig.constraints[DC].eval_time = 1.0
    rig.constraints[DP].eval_time = 0.0
    print('SG_UI properties width %d -> %d px, window %dx%d, screen %s' % (step['before'], props.width, win.width, win.height, scr.name))
    if props.width > step['before']:
        bpy.ops.wm.save_mainfile(compress=True)
        print('SG_UI saved', bpy.data.filepath)
    else:
        print('SG_UI layout unchanged, not saved')
    bpy.ops.wm.quit_blender()
    return None


def shots():
    win, scr, props, v3d = ctx()
    i = step['i']
    if i >= 0:
        name = STATES[i][0]
        with bpy.context.temp_override(window=win, screen=scr):
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, 'UI_%s_window.png' % name))
        with bpy.context.temp_override(window=win, screen=scr, area=props):
            bpy.ops.screen.screenshot_area(filepath=os.path.join(OUT, 'UI_%s_properties.png' % name))
        rig = bpy.data.objects[RIG]
        sword = bpy.data.objects['Katana_Cyber_v01']
        log.append(json.dumps({'state': name, 'file': bpy.data.filepath, 'active_object': bpy.context.view_layer.objects.active.name,
                               'selected': [o.name for o in bpy.context.view_layer.objects if o.select_get()],
                               'properties_tab': props.spaces.active.context, 'properties_width_px': props.width,
                               'grip_close': rig.constraints[DC].eval_time, 'sword_pose': rig.constraints[DP].eval_time,
                               'index_tip_world': [round(x, 4) for x in (rig.matrix_world @ rig.pose.bones['Index_3_DIP.R'].tail)],
                               'sword_axis_world': [round(x, 4) for x in sword.matrix_world.col[2].xyz],
                               'python_autorun': bpy.context.preferences.filepaths.use_scripts_auto_execute}))
    step['i'] = i = i + 1
    if i >= len(STATES):
        with open(os.path.join(OUT, 'UI_screenshot_log.txt'), 'w') as f:
            f.write('\n'.join(log) + '\n')
        bpy.ops.wm.quit_blender()
        return None
    _, c, p = STATES[i]
    if c is not None:
        rig = bpy.data.objects[RIG]
        rig.constraints[DC].eval_time = c
        rig.constraints[DP].eval_time = p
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


if MODE == 'layout':
    bpy.app.timers.register(safe(layout), first_interval=3.0)
else:
    os.makedirs(OUT, exist_ok=True)
    bpy.app.timers.register(safe(shots), first_interval=3.0)
