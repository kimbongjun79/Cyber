"""Shared names, paths and arm dimensions for the RArm_SwordRig scripts (Blender 5.2, bpy + numpy)."""
import os, math
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))                         # ArtSource/Arms/RArm_SwordRig
ART = os.path.normpath(os.path.join(ROOT, '..', '..'))                    # ArtSource
V02 = os.path.join(ART, 'Hands', 'RHand_SwordGrips', 'RHand_SwordGrips_v02.blend')
SG_TOOLS = os.path.join(ART, 'Hands', 'RHand_SwordGrips', 'tools')
OUT_BLEND = os.path.join(ROOT, 'RArm_SwordRig_v01.blend')
WORK = os.path.join(ROOT, 'work')
EVID = os.path.join(ROOT, 'evidence')
PROTECTED = [V02, os.path.join(ART, 'Hands', 'RHand_SwordGrips', 'RHand_SwordGrips_v01.blend'),
             os.path.join(ART, 'Hands', 'RHand_FistRig', 'RHand_FistRig_v01.blend'),
             os.path.join(ART, 'Weapons', 'Katana', 'Export', 'Katana_Cyber_v01_post_4K.glb')]

# ---------------------------------------------------------------- fixed first-person camera (from v02, unchanged)
EYE = Vector((0.0, 0.0, 1.6))            # CAM_FP_Fixed_VFOV60: looks along world +Y, up +Z, vertical FOV 60, 16:9
TAN_V = math.tan(math.radians(30))
TAN_H = TAN_V * 16 / 9

# ---------------------------------------------------------------- arm dimensions (joint centre to joint centre)
# The v02 hand is 186 mm wrist pivot -> middle fingertip. Segment ratios of stature (Drillis & Contini / Winter):
# hand 0.108 H, forearm 0.146 H, upper arm 0.186 H, eye height ~0.936 H.  Hand 0.186 m and eye 1.60 m both give
# H ~ 1.71 m -> forearm 0.250 m, upper arm 0.318 m; the upper arm is taken 0.310 m (shoulder joint centre, not acromion).
L_UP = 0.310
L_FORE = 0.250
# right shoulder joint centre: 0.195 m right of the eye, 0.07 m behind it, 0.20 m below it (shoulder height 0.818 H)
SHOULDER = EYE + Vector((0.195, -0.07, -0.20))
REACH = L_UP + L_FORE

# ---------------------------------------------------------------- names in the new file
SCENE = 'RArm_SwordRig'
RIG = 'RArm_Rig'
MESH = 'RArm_Mesh'
SWORD = 'Katana_Cyber_v01'
SOCKET = 'Katana_Socket.R'
CAM_FP = 'CAM_FP_Fixed_VFOV60'
ROOT_BONE = 'Shoulder_Root.R'
UPPER = 'UpperArm.R'
FORE = 'Forearm.R'
TW_MID = 'ForearmTwist_Mid.R'
TW_WRIST = 'ForearmTwist_Wrist.R'
HAND = 'Hand.R'
WRIST_AIM = 'MCH_WristAim.R'       # hidden: copies the IK_Hand.R orientation inside the forearm (= the requested wrist)
IK_HAND = 'IK_Hand.R'
IK_POLE = 'IK_ElbowPole.R'
PRE_HAND = 'PRESET_Hand.R'
PRE_POLE = 'PRESET_ElbowPole.R'

DIAL_CLOSE = 'GRIP CLOSE  0=open  1=sword grasp'
DIAL_POSE = 'SWORD POSE  0=normal  1=forward'
DIAL_CHECK = 'SWING CHECK 0=off .5=ready 1=end'         # 0.5 = upper-right ready, 1 = lower-left finish (end)
# which forward target SWORD POSE 1 uses (both provisional until the user decides).  A switch, not a blend:
# eval_time < 0.5 = 'view' preset (blade 16 deg off the view axis, hand in the upper right of the frame),
# >= 0.5 = 'exact' (blade on the view axis, elbow raised).  Both paths share their keys up to SWORD POSE 0.75.
DIAL_VARIANT = 'FWD SWITCH <.5 view >=.5 exact'           # short enough to show whole in the Properties header
READ_GAP = 'IK reach gap (mm)'                              # driven read-outs (custom properties on RArm_Rig)
READ_TURN = 'IK turn gap (deg)'
PROP_CAP = 'mech SWORD POSE cap (driven)'                   # driven by SWING CHECK: 1 -> 0 while SWING CHECK 0 -> 0.25
ACT_DIAL = 'SG_Dial_NoMotion'
ACT_CLOSE = 'SG_GripClose'
ACT_POSE = 'RA_Preset_SwordPose'                # normal -> forward 'view' variant
ACT_POSE_EXACT = 'RA_Preset_SwordPose_Exact'    # normal -> forward 'exact' variant
ACT_CHECK = 'RA_Preset_SwingCheck'
CON_POSE = 'RA preset SWORD POSE (view)'
CON_POSE_EXACT = 'RA preset SWORD POSE (exact)'
CON_CHECK = 'RA preset SWING CHECK'

# joint limits (initial values, degrees). Hand.R axes (from the v02 rig): X = thumb (radial) side, Y = fingers,
# Z = palm side.  The requested hand rotation R relative to its rest in the forearm (neutral forearm = thumb side up
# when the forearm points forward, straight wrist) is split as R = Ry(twist) . S (swing-twist about the finger axis Y):
#   twist  = forearm rotation, clamped by the ForearmTwist_Wrist.R Transformation constraint (Hand.R's parent);
#   S      = pure swing of the finger axis, rebuilt on Hand.R by a Damped Track and limited by Limit Rotation in
#            Blender euler order EULER 'XYZ' = Rz(deviation) . Ry(.) . Rx(flexion), Y left free.
# Every step is continuous (no euler branch change) for any request whose swing is below 180 deg and whose twist is
# not exactly +-180 deg; requests beyond a limit stop at the limit and the rest shows in 'IK turn gap (deg)'.
# Signs (right arm): twist +supination / -pronation, X +flexion (palmar) / -extension, Z +ulnar / -radial.
# Elbow: IK hinge about Forearm.R X.  Max flexion 125: this low-poly arm's forearm and upper-arm surfaces start to
# intersect between 125 and 130 deg (verify sweep), i.e. the limit stands in for soft-tissue contact, not bone.
EULER = 'XYZ'
LIM_TWIST = (-80.0, 80.0)
LIM_FLEX = (-60.0, 70.0)
LIM_DEV = (-20.0, 35.0)
LIM_ELBOW = (0.0, 125.0)
TWIST_SHARE_MID = 0.5        # ForearmTwist_Mid.R takes half of the hand twist, ForearmTwist_Wrist.R all of it
