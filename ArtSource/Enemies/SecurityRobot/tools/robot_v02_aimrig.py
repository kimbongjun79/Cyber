# SecurityRobot aim preview: a Blender port of Assets/Tutorial/Scripts/EnemyArmAim.cs (Apply), used
#   1) by tools/robot_v02_build.py (step 'preview') to bake the SR_AimPreview_* actions, and
#   2) inside SecurityRobot_v02.blend as the text block 'SR_AimPreview_panel.py' (Text Editor > Run Script) which adds a
#      sidebar panel  View3D > N > "SR Aim"  to pose the preview rig toward a yaw / pitch or toward the AIM_Target empty.
# The port follows the C# step by step (arm 2-bone IK -> spine+chest twist -> clavicle swing -> slide along the shot line,
# barrel pointed exactly along the shot). Gameplay never reads these bones; this only previews what the runtime will pose.
# Coordinates: Blender world, robot faces -Y, up +Z, robot right = -X.  Unity (x, y, z) = (-bx, bz, -by).
import bpy, math
from mathutils import Vector, Quaternion, Matrix

MUZZLE_B = Vector((-0.25, -0.8, 1.25))          # hit-scan Muzzle, Unity (0.25, 1.25, 0.8), fixed child of the enemy root
ELBOW_POLE_B = Vector((-1.0, 0.0, -1.0))        # EnemyArmAim.elbowPole = (1, -1, 0) in root space
MAX_YAW, MAX_PITCH, MAX_CLAV = 60.0, 40.0, 35.0
SEARCH_STEPS = 10
DRIVEN = ('Spine', 'Chest', 'Clavicle_R', 'UpperArm_R', 'Forearm_R', 'Barrel_R')


def unity_dir(yaw_deg, pitch_deg):
    """Shot direction for a yaw (+ = robot's right) / pitch (+ = up) relative to the robot, in Blender world space."""
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    return Vector((-math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)))


class Aim:
    def __init__(self, rig):
        self.rig = rig
        self.pb = rig.pose.bones
        self.M = rig.matrix_world

    def upd(self):
        bpy.context.view_layer.update()

    def pos(self, name):
        return self.M @ self.pb[name].head

    def wrot(self, name):
        return (self.M @ self.pb[name].matrix).to_quaternion()

    def set_wrot(self, name, q):
        """Set the world rotation of a bone, keeping its head where it is (Unity transform.rotation)."""
        pb = self.pb[name]
        mw = self.M @ pb.matrix
        h = mw.translation.copy()
        new = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Diagonal(mw.to_scale().to_4d())
        pb.matrix = self.M.inverted() @ new
        self.upd()

    def turn(self, name, q):
        self.set_wrot(name, q @ self.wrot(name))

    def reachable(self, wrist, reach):
        return (wrist - self.pos('UpperArm_R')).length_squared <= reach * reach

    def pose_fraction(self, first, first_start, second, second_start, turn, f):
        q = Quaternion().slerp(turn, f)
        self.pb[first].matrix_basis = first_start; self.upd()
        self.turn(first, q)
        if second:
            self.pb[second].matrix_basis = second_start; self.upd()
            self.turn(second, q)

    def turn_minimally(self, first, second, turn, wrist, reach):
        fs = self.pb[first].matrix_basis.copy()
        ss = self.pb[second].matrix_basis.copy() if second else None
        self.pose_fraction(first, fs, second, ss, turn, 1.0)
        if not self.reachable(wrist, reach):
            return
        lo, hi = 0.0, 1.0
        for _ in range(SEARCH_STEPS):
            mid = 0.5 * (lo + hi)
            self.pose_fraction(first, fs, second, ss, turn, mid)
            if self.reachable(wrist, reach):
                hi = mid
            else:
                lo = mid
        self.pose_fraction(first, fs, second, ss, turn, hi)

    @staticmethod
    def elevation(v, up):
        return math.degrees(math.asin(max(-1.0, min(1.0, v.normalized().dot(up)))))

    @staticmethod
    def signed_angle(a, b, axis):
        a = a.normalized(); b = b.normalized()
        ang = math.degrees(a.angle(b, 0.0))
        return ang if a.cross(b).dot(axis) >= 0 else -ang

    def twist_torso(self, wrist, reach):
        up = (self.M.to_3x3() @ Vector((0, 0, 1))).normalized()
        pivot = self.pos('Chest')
        to_sh = self.pos('UpperArm_R') - pivot
        to_wr = wrist - pivot
        proj = lambda v: v - up * v.dot(up)
        yaw = max(-MAX_YAW, min(MAX_YAW, self.signed_angle(proj(to_sh), proj(to_wr), up)))
        flat = Quaternion(up, math.radians(yaw)) @ proj(to_sh)
        pitch = max(-MAX_PITCH, min(MAX_PITCH, self.elevation(to_wr, up) - self.elevation(to_sh, up)))
        full = Quaternion(flat.cross(up).normalized(), math.radians(pitch)) @ Quaternion(up, math.radians(yaw))
        self.turn_minimally('Spine', 'Chest', Quaternion().slerp(full, 0.5), wrist, reach)
        return yaw, pitch

    def swing_clavicle(self, wrist, reach):
        pivot = self.pos('Clavicle_R')
        toward = (self.pos('UpperArm_R') - pivot).rotation_difference(wrist - pivot)
        ang = math.degrees(toward.angle)
        lim = toward if ang <= MAX_CLAV else Quaternion().slerp(toward, MAX_CLAV / ang)
        self.turn_minimally('Clavicle_R', None, lim, wrist, reach)

    def slide_along_shot(self, wrist, d, reach, blen):
        u = wrist - self.pos('UpperArm_R')
        ud = u.dot(d)
        disc = ud * ud - u.length_squared + reach * reach
        s = -ud if disc < 0 else -ud - math.sqrt(disc)
        return max(0.0, min(blen, s))

    def solve_arm(self, wrist, a, b):
        sh = self.pos('UpperArm_R')
        to_w = wrist - sh
        dist = max(abs(a - b) + 1e-4, min(a + b - 1e-4, to_w.length))
        axis = to_w.normalized()
        pole = (self.M.to_3x3() @ ELBOW_POLE_B)
        pole = pole - axis * pole.dot(axis)
        if pole.length_squared < 1e-6:
            r = self.M.to_3x3() @ Vector((-1, 0, 0))
            pole = r - axis * r.dot(axis)
        pole.normalize()
        c = max(-1.0, min(1.0, (a * a + dist * dist - b * b) / (2 * a * dist)))
        elbow = sh + axis * (a * c) + pole * (a * math.sqrt(1 - c * c))
        self.turn('UpperArm_R', (self.pos('Forearm_R') - sh).rotation_difference(elbow - sh))
        self.turn('Forearm_R', (self.pos('Barrel_R') - self.pos('Forearm_R')).rotation_difference(wrist - self.pos('Forearm_R')))

    def apply(self, direction, muzzle=None, weight=1.0):
        """EnemyArmAim.Apply on top of the current pose. Returns a report dict (what had to be used to reach)."""
        muzzle = (self.M @ MUZZLE_B) if muzzle is None else muzzle
        anim = {n: self.pb[n].matrix_basis.copy() for n in DRIVEN}
        d = direction.normalized()
        blen = (self.pos('MuzzleSocket') - self.pos('Barrel_R')).length
        a = (self.pos('Forearm_R') - self.pos('UpperArm_R')).length
        b = (self.pos('Barrel_R') - self.pos('Forearm_R')).length
        reach = (a + b) * 0.999
        wrist = muzzle - d * blen
        rep = {'torso': False, 'clavicle': False, 'slide_m': 0.0}
        if not self.reachable(wrist, reach):
            rep['torso'] = True; self.twist_torso(wrist, reach)
        if not self.reachable(wrist, reach):
            rep['clavicle'] = True; self.swing_clavicle(wrist, reach)
        if not self.reachable(wrist, reach):
            s = self.slide_along_shot(wrist, d, reach, blen); rep['slide_m'] = s; wrist = wrist + d * s
        self.solve_arm(wrist, a, b)
        self.turn('Barrel_R', (self.pos('MuzzleSocket') - self.pos('Barrel_R')).rotation_difference(d))
        if weight < 1.0:
            for n in DRIVEN:
                lo, hi = anim[n], self.pb[n].matrix_basis.copy()
                self.pb[n].matrix_basis = Matrix.LocRotScale(lo.to_translation().lerp(hi.to_translation(), weight),
                                                             lo.to_quaternion().slerp(hi.to_quaternion(), weight), lo.to_scale())
            self.upd()
        mz = self.pos('MuzzleSocket'); br = self.pos('Barrel_R')
        rep['muzzle_err_cm'] = round(((mz - muzzle) - d * (mz - muzzle).dot(d)).length * 100, 3)   # off the shot line
        rep['muzzle_ahead_cm'] = round((mz - muzzle).dot(d) * 100, 2)
        rep['barrel_err_deg'] = round(math.degrees((mz - br).angle(d)), 3)
        return rep


# ------------------------------------------------------------------ sidebar panel (only when run from the Text Editor)
def _rig(context):
    """The preview rig only (never SR_Rig, whose actions are the exported game clips)."""
    return context.scene.objects.get('SR_AimRig')


def _assign(rig, action):
    ad = rig.animation_data or rig.animation_data_create()
    ad.action = action
    if hasattr(ad, 'action_slot') and action.slots and ad.action_slot is None:
        ad.action_slot = action.slots[0]


def _presets(self, context):
    return [(a.name, a.name.replace('SR_AimPreview_', ''), '') for a in bpy.data.actions
            if a.name.startswith('SR_AimPreview_') and a.name not in ('SR_AimPreview_Base', 'SR_AimPreview_User')] or [('', '-', '')]


class SR_OT_aim_preset(bpy.types.Operator):
    """Show a baked runtime-aim preset on SR_AimRig"""
    bl_idname = 'sr.aim_preset'
    bl_label = 'Show preset'
    preset: bpy.props.EnumProperty(items=_presets)

    def execute(self, context):
        rig = _rig(context)
        if rig is None or self.preset not in bpy.data.actions:
            self.report({'ERROR'}, 'open the SR_AimPreview scene first'); return {'CANCELLED'}
        _assign(rig, bpy.data.actions[self.preset]); context.scene.frame_set(0)
        return {'FINISHED'}


class SR_OT_aim_apply(bpy.types.Operator):
    """Pose SR_AimRig like EnemyArmAim does at runtime: AimTelegraph end pose, then the runtime solver"""
    bl_idname = 'sr.aim_apply'
    bl_label = 'Aim (runtime solver)'
    bl_options = {'REGISTER', 'UNDO'}
    use_target: bpy.props.BoolProperty(default=False)

    def execute(self, context):
        sc = context.scene; rig = _rig(context)
        if rig is None or 'SR_AimPreview_Base' not in bpy.data.actions:
            self.report({'ERROR'}, 'open the SR_AimPreview scene first'); return {'CANCELLED'}
        _assign(rig, bpy.data.actions['SR_AimPreview_Base'])
        sc.frame_set(30)                                             # AimTelegraph end pose = what the runtime IK starts from
        mz = rig.matrix_world @ MUZZLE_B
        if self.use_target and sc.objects.get('AIM_Target'):
            d = sc.objects['AIM_Target'].matrix_world.translation - mz
        else:
            d = rig.matrix_world.to_3x3() @ unity_dir(sc.sr_aim_yaw, sc.sr_aim_pitch)
        rep = Aim(rig).apply(d, mz)
        if sc.sr_aim_key:                                            # keep the solved pose in its own action
            snap = {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy()) for pb in rig.pose.bones}
            user = bpy.data.actions.get('SR_AimPreview_User') or bpy.data.actions.new('SR_AimPreview_User')
            user.use_fake_user = True
            _assign(rig, user)
            for pb in rig.pose.bones:
                pb.location, pb.rotation_quaternion = snap[pb.name]
                pb.keyframe_insert('location', frame=sc.frame_current, group=pb.name)
                pb.keyframe_insert('rotation_quaternion', frame=sc.frame_current, group=pb.name)
        self.report({'INFO'}, str(rep))
        return {'FINISHED'}


class SR_PT_aim(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = 'SR Aim'; bl_label = 'SecurityRobot aim preview'

    def draw(self, context):
        sc = context.scene; col = self.layout.column()
        if _rig(context) is None:
            col.label(text='Switch to scene SR_AimPreview'); return
        col.operator_menu_enum('sr.aim_preset', 'preset', text='Baked presets')
        col.separator()
        col.prop(sc, 'sr_aim_yaw'); col.prop(sc, 'sr_aim_pitch')
        col.operator('sr.aim_apply', text='Aim at yaw / pitch').use_target = False
        col.operator('sr.aim_apply', text='Aim at AIM_Target').use_target = True
        col.prop(sc, 'sr_aim_key')


def register():
    bpy.types.Scene.sr_aim_yaw = bpy.props.FloatProperty(name='Yaw (+ right)', default=0.0, min=-180, max=180)
    bpy.types.Scene.sr_aim_pitch = bpy.props.FloatProperty(name='Pitch (+ up)', default=0.0, min=-89, max=89)
    bpy.types.Scene.sr_aim_key = bpy.props.BoolProperty(name='Keep result (SR_AimPreview_User)', default=False)
    for c in (SR_OT_aim_preset, SR_OT_aim_apply, SR_PT_aim):
        bpy.utils.register_class(c)


if __name__ == '__main__':                     # Text Editor > Run Script
    register()
