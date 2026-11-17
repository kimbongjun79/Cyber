"""Shared helpers for the dagger throw tools (imported inside Blender)."""
import math
import bpy
from mathutils import Vector, Matrix, Quaternion

ACTION = "Dagger_Throw_L"
GRIP_DIAL = 'constraints["GRIP CLOSE  0=open  1=sword grasp"].eval_time'
RIGHT_IDLE = ("Combo3_Attack3", 0.0)          # approved katana idle = Attack3 f0
RIGHT_GUARD = ("Katana_GuardHold", 0.0)        # guard hold (loop f0-30)
FPS = 30


def fset(scn, f):
    scn.frame_set(int(math.floor(f)), subframe=f - math.floor(f))


def set_right(an, fx=True):
    """put the right arm (and, when fx, its own FX layers) on action an; the left arm overlay never writes FX layers."""
    R = bpy.data.objects["RArm_Rig"]
    a = bpy.data.actions[an]; R.animation_data.action = a; R.animation_data.action_slot = a.slots[0]
    for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX")):
        o = bpy.data.objects[ob]; fa = bpy.data.actions.get(an + suf)
        if fx and fa:
            o.animation_data.action = fa; o.animation_data.action_slot = fa.slots[0]
        else:
            if o.animation_data:
                o.animation_data.action = None
            if ob == "FX_Cyber":
                o["CF_VentOpen"] = 0.0; o["CF_Glow"] = 0.0
            else:
                o.matrix_basis = Matrix.Identity(4)


def pin_right(scn, an, f):
    """hold the right arm on one frame of its action while the timeline plays the throw: a one-key copy of the pose."""
    R = bpy.data.objects["RArm_Rig"]
    name = "DG_Hold_%s_f%g" % (an, f)
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    src = bpy.data.actions[an]; act = bpy.data.actions.new(name); act.use_fake_user = False
    slot = act.slots.new(id_type="OBJECT", name="RArm_Rig")
    ly = act.layers.new("L"); st = ly.strips.new(type="KEYFRAME"); cb = st.channelbag(slot, ensure=True)
    for sly in src.layers:
        for sst in sly.strips:
            for scb in sst.channelbags:
                for fc in scb.fcurves:
                    nf = cb.fcurves.new(fc.data_path, index=fc.array_index)
                    nf.keyframe_points.insert(0, fc.evaluate(f)); nf.keyframe_points[0].interpolation = "CONSTANT"
    R.animation_data.action = act; R.animation_data.action_slot = slot
    for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX")):
        o = bpy.data.objects[ob]; fa = bpy.data.actions.get(an + suf)
        if o.animation_data:
            o.animation_data.action = None
        if ob != "FX_Cyber":
            o.matrix_basis = Matrix.Identity(4)
        if fa:                                       # freeze the FX layer value of that frame
            for sly in fa.layers:
                for sst in sly.strips:
                    for scb in sst.channelbags:
                        for fc in scb.fcurves:
                            if fc.data_path.startswith('["'):
                                o[fc.data_path[2:-2]] = fc.evaluate(f)
                            else:
                                getattr(o, fc.data_path)[fc.array_index] = fc.evaluate(f)
        else:
            if ob == "FX_Cyber":
                o["CF_VentOpen"] = 0.0; o["CF_Glow"] = 0.0
            else:
                o.matrix_basis = Matrix.Identity(4)
    return act


def look_at(cam, eye, target, up=Vector((0, 0, 1))):
    f = (target - eye).normalized(); r = f.cross(up).normalized(); u = r.cross(f)
    cam.matrix_world = Matrix((r, u, -f)).transposed().to_4x4(); cam.matrix_world.translation = eye
