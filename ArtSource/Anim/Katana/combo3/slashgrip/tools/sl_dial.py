"""Builds the SLASH GRIP dial into the opened rig (in memory; the caller decides where to save).

Structure (same mechanism as the existing GRIP CLOSE dial, no Python expressions):
  * dial            Action constraint 'SLASH GRIP 0=approved 1=slash' on the RArm_Rig object (copy of the GRIP CLOSE dial: action
                    SG_Dial_NoMotion, Evaluation Time 0..1).  It only holds the value; keyable as constraints["..."].eval_time
  * action          SL_SlashGrip: keys at frame 100 * dial value for
                      Katana_Socket.R location + rotation_quaternion   (where the katana sits in the hand)
                      every finger / thumb bone rotation_euler          (rotation applied AFTER the GRIP CLOSE rotation)
  * bone constraint 'SL slash (driven by SLASH GRIP)' (Action, mix AFTER_SPLIT, local space) on the socket bone and the 15 finger
                    bones, stacked after 'SG close'; its Evaluation Time is driven by the dial (AVERAGE driver, linear, clamped 0..1)
  * shape key       SL_ReleasePalmWrap (see sl_lib.ensure_release_key), driven by the dial: 0 at 0, 1 from RELEASE_END on
                    optional SL_SlashConform (palm seat of the slash grip), driven by the dial: 0 up to CONFORM_START, 1 at 1
Dial 0 leaves every bone and vertex exactly as before (all keys at frame 0 are identity / zero).
"""
import sys, os
sys.dont_write_bytecode = True
import bpy, math, json
import numpy as np
from mathutils import Euler, Matrix, Quaternion
import sl_lib as S
A = S.A
rig, pb, ob = S.rig, S.pb, S.ob
MCP_ZYX = ('Index_1_MCP.R', 'Middle_1_MCP.R', 'Ring_1_MCP.R', 'Pinky_1_MCP.R')
SHAPE_CONFORM = 'SL_SlashConform'


def mode_of(b):
    return 'ZYX' if b in MCP_ZYX else 'XYZ'


def approved_abs():
    act = bpy.data.actions['SG_GripClose']
    out = {}
    for fc in S.fcurves_of(act):
        b = fc.data_path.split('"')[1]
        out.setdefault(b, [0.0, 0.0, 0.0])[fc.array_index] = math.degrees(fc.keyframe_points[-1].co[1])
    return out


def delta_euler(b, approved_deg, abs_deg, compat=None):
    """rotation applied after the GRIP CLOSE rotation so that the bone ends at the absolute angles: close^-1 @ abs, as euler (radians)."""
    m = mode_of(b)
    Rc = Euler([math.radians(a) for a in approved_deg], m).to_matrix()
    Ra = Euler([math.radians(a) for a in abs_deg], m).to_matrix()
    D = Rc.inverted() @ Ra
    return D.to_euler(m, compat) if compat is not None else D.to_euler(m)


def _driver(owner, prop, keys, extrap='CONSTANT'):
    fc = owner.driver_add(prop)
    d = fc.driver
    d.type = 'AVERAGE'
    for v in list(d.variables):
        d.variables.remove(v)
    v = d.variables.new()
    v.name = 'slash'
    v.type = 'SINGLE_PROP'
    v.targets[0].id = rig
    v.targets[0].data_path = 'constraints["%s"].eval_time' % S.DIAL_SLASH
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    fc.keyframe_points.add(len(keys))
    for i, (x, y) in enumerate(keys):
        fc.keyframe_points[i].co = (x, y)
    fc.extrapolation = extrap
    fc.update()
    for i in range(len(fc.keyframe_points)):          # set after update(): the first key otherwise stays BEZIER (eased mapping)
        fc.keyframe_points[i].interpolation = 'LINEAR'
    fc.update()
    for (x0, y0), (x1, y1) in zip(keys[:-1], keys[1:]):
        xm = 0.3 * x0 + 0.7 * x1
        assert abs(fc.evaluate(xm) - (0.3 * y0 + 0.7 * y1)) < 1e-6, ('driver mapping is not linear', prop, xm, fc.evaluate(xm))
    return fc


def build_dial(grip, release_end=None):
    """grip = result of sl_grip_solve.py (keys: s, grip, pose).  Returns the dial constraint."""
    assert S.DIAL_SLASH not in rig.constraints, 'dial already present'
    keys = sorted(grip['keys'], key=lambda k: k['s'])
    assert abs(keys[-1]['s'] - 1.0) < 1e-9
    appr = approved_abs()
    release_end = keys[0]['s'] if release_end is None else release_end
    # ---- the dial on the rig object
    src = rig.constraints[A.DIAL_CLOSE]
    dial = rig.constraints.new('ACTION')
    dial.name = S.DIAL_SLASH
    dial.action = src.action
    dial.action_slot = src.action_slot
    dial.use_eval_time = True
    dial.frame_start, dial.frame_end = src.frame_start, src.frame_end
    dial.mix_mode = src.mix_mode
    dial.eval_time = 0.0
    # ---- the action
    act = bpy.data.actions.new(S.ACT_SLASH)
    act.use_fake_user = True
    slot = act.slots.new(id_type='OBJECT', name=rig.name)
    layer = act.layers.new('Layer')
    strip = layer.strips.new(type='KEYFRAME')
    bag = strip.channelbag(slot, ensure=True)

    def curve(path, index, pts, group):
        fc = bag.fcurves.new(path, index=index, group_name=group)
        fc.keyframe_points.add(len(pts))
        for i, (x, y) in enumerate(pts):
            fc.keyframe_points[i].co = (x, y)
        fc.extrapolation = 'CONSTANT'
        fc.update()
        for i in range(len(fc.keyframe_points)):
            fc.keyframe_points[i].interpolation = 'LINEAR'
        fc.update()

    frames = [0.0] + [100.0 * k['s'] for k in keys]
    # socket: location + quaternion (same hemisphere along the keys)
    locs, quats = [(0.0, 0.0, 0.0)], [Quaternion((1, 0, 0, 0))]
    for k in keys:
        B = S.socket_basis(k['grip'])
        q = B.to_quaternion()
        if q.dot(quats[-1]) < 0:
            q.negate()
        locs.append(tuple(B.to_translation()))
        quats.append(q)
    for i in range(3):
        curve('pose.bones["%s"].location' % S.SOCK, i, [(f, l[i]) for f, l in zip(frames, locs)], S.SOCK)
    for i in range(4):
        curve('pose.bones["%s"].rotation_quaternion' % S.SOCK, i, [(f, q[i]) for f, q in zip(frames, quats)], S.SOCK)
    # fingers: delta eulers after GRIP CLOSE
    for b in S.FINGER_BONES:
        es = [Euler((0.0, 0.0, 0.0), mode_of(b))]
        for k in keys:
            es.append(delta_euler(b, appr[b], k['pose'][b], es[-1]))
        for i in range(3):
            curve('pose.bones["%s"].rotation_euler' % b, i, [(f, e[i]) for f, e in zip(frames, es)], b)
    # ---- bone constraints + drivers
    for b in [S.SOCK] + S.FINGER_BONES:
        assert pb[b].rotation_mode == ('QUATERNION' if b == S.SOCK else mode_of(b)), (b, pb[b].rotation_mode)
        c = pb[b].constraints.new('ACTION')
        c.name = S.BONE_CON_SLASH
        c.action = act
        c.action_slot = slot
        c.use_eval_time = True
        c.frame_start, c.frame_end = 0, 100
        c.mix_mode = 'AFTER_SPLIT'
        c.owner_space = 'LOCAL'
        c.eval_time = 0.0
        _driver(c, 'eval_time', [(0.0, 0.0), (1.0, 1.0)])
    # ---- palm release shape key
    kb = S.ensure_release_key()
    kb.value = 0.0
    _driver(kb, 'value', [(0.0, 0.0), (release_end, 1.0)])
    rig['sl_slash_grip'] = json.dumps(dict(tilt_deg=grip.get('tilt'), place=grip.get('best'), keys=[dict(s=k['s'], grip=k['grip'], pose=k['pose']) for k in keys],
                                           release_end=release_end, note='SLASH GRIP dial data (sl_dial.build_dial); pose = absolute finger angles in degrees'))
    bpy.context.view_layer.update()
    return dial


def add_conform_key(delta_rest, start):
    """delta_rest (N,3) rest-space offsets of the slash-grip conform -> shape key SL_SlashConform driven 0 at dial <= start, 1 at dial 1."""
    keys = ob.data.shape_keys.key_blocks
    n = len(ob.data.vertices)
    basis = np.empty(n * 3)
    keys[0].data.foreach_get('co', basis)
    kb = keys.get(SHAPE_CONFORM) or ob.shape_key_add(name=SHAPE_CONFORM, from_mix=False)
    kb.data.foreach_set('co', (basis.reshape(n, 3) + delta_rest).ravel())
    kb.slider_min, kb.slider_max = 0.0, 1.0
    kb.value = 0.0
    if not any(d.data_path == 'key_blocks["%s"].value' % SHAPE_CONFORM for d in (ob.data.shape_keys.animation_data.drivers if ob.data.shape_keys.animation_data else [])):
        _driver(kb, 'value', [(start, 0.0), (1.0, 1.0)])
    ob.data.update()
    return kb


def set_dial(v):
    rig.constraints[S.DIAL_SLASH].eval_time = v
    bpy.context.view_layer.update()


def direct_state(key):
    """mesh vertices (world) when a solved key is applied directly (SG close muted, absolute eulers, socket basis): the solver's state."""
    for b in S.FINGER_BONES:
        pb[b].constraints['SG close (driven by GRIP CLOSE)'].mute = True
        pb[b].constraints[S.BONE_CON_SLASH].mute = True
        pb[b].rotation_euler = [math.radians(a) for a in key['pose'][b]]
    pb[S.SOCK].constraints[S.BONE_CON_SLASH].mute = True
    S.set_socket(key['grip'])
    bpy.context.view_layer.update()
    co = S.eval_world()
    Ms = S.sword.matrix_world.copy()
    for b in S.FINGER_BONES:
        pb[b].constraints['SG close (driven by GRIP CLOSE)'].mute = False
        pb[b].constraints[S.BONE_CON_SLASH].mute = False
        pb[b].rotation_euler = (0, 0, 0)
    pb[S.SOCK].constraints[S.BONE_CON_SLASH].mute = False
    pb[S.SOCK].location, pb[S.SOCK].rotation_quaternion = (0, 0, 0), (1, 0, 0, 0)
    bpy.context.view_layer.update()
    return co, Ms
