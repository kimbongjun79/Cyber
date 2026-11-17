"""Reference poses for the Unity import check of unity_export_all (read-only on the opened file; nothing is saved).

  blender -b --factory-startup --disable-autoexec ../unity_export_all/CyberArm_v06_allmotions.blend --python uc_reference.py -- OUT.csv

For every take (events.json take_names) and every whole frame, writes the Blender world position (m, Blender axes) of
  - every pose bone head of RArm_Rig (46),
  - Katana_HandSlot, Katana_ScabbardSlot, M6_ScabbardSocket,
  - KatanaTip: the katana vertex farthest from the katana origin, carried by the slot that holds the katana (Sheathe f19+: scabbard),
  - CAM_FP_Anim position, CAM_FP_Anim.fwd / .up (unit view axes: local -Z / +Y),
in two modes: raw = effect layers at rest (what the FBX takes contain); fx = CamFX / BodyFX actions applied (what the tables add).
Rows: mode,take,frame,name,x,y,z
"""
import bpy, sys, os, json, math
from mathutils import Matrix, Vector

OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
HERE = os.path.dirname(bpy.data.filepath)
EV = json.load(open(os.path.join(HERE, "events.json")))
BUILD = json.load(open(os.path.join(HERE, "evidence", "build_allmotions.json")))
scn = bpy.context.scene; O = bpy.data.objects
rig = O["RArm_Rig"]; kat = O["Katana_Cyber_v01"]; fxc = O.get("FX_Cyber")


def setact(ob, a):
    if ob.animation_data is None:
        ob.animation_data_create()
    ob.animation_data.action = a
    if a is not None:
        ob.animation_data.action_slot = a.slots[0]


def rest():
    for n in ("FX_CamShake", "FX_Body", "FX_Cyber", "M6_ScabbardProxy_Mouth"):
        if n in O:
            setact(O[n], None)
    O["FX_CamShake"].matrix_basis = Matrix.Identity(4); O["FX_Body"].matrix_basis = Matrix.Identity(4)
    if fxc is not None:
        for k in ("CF_Glow", "CF_VentOpen"):
            if k in fxc.keys():
                fxc[k] = 0.0
    m = O["M6_ScabbardProxy_Mouth"]; b = Matrix(BUILD["scabbard_mouth_rest_basis"])
    m.location, m.rotation_quaternion = b.to_translation(), b.to_quaternion()


# katana tip in katana object space: farthest vertex from the origin
me = kat.data
tip_local = max((v.co for v in me.vertices), key=lambda c: c.length).copy()
switch = {e["take"]: (e["frame"], e["katana_parent"]) for e in EV["sword_parent"]}

rows = ["mode,take,frame,name,x,y,z"]
for take, an in EV["take_names"].items():
    a = bpy.data.actions[an]
    f0, f1 = (int(round(v)) for v in a.frame_range)
    for mode in ("raw", "fx"):
        rest(); setact(rig, a)
        sp = bpy.data.actions.get(an + "_ScabbardProxy")
        if sp:
            setact(O["M6_ScabbardProxy_Mouth"], sp)
        cf = bpy.data.actions.get(an + "_CyberFX")
        if cf and fxc is not None:
            setact(fxc, cf)
        if mode == "fx":
            for suf, ob in (("_CamFX", "FX_CamShake"), ("_BodyFX", "FX_Body")):
                fa = bpy.data.actions.get(an + suf)
                if fa:
                    setact(O[ob], fa)
        for f in range(f0, f1 + 1):
            scn.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            def wm(n):
                return O[n].evaluated_get(dg).matrix_world.copy()
            out = {}
            rw = rig.evaluated_get(dg).matrix_world
            for pb in rig.pose.bones:
                out[pb.name] = rw @ pb.head
            for n in ("Katana_HandSlot", "Katana_ScabbardSlot", "M6_ScabbardSocket"):
                out[n] = wm(n).to_translation()
            holder = "Katana_HandSlot"
            if take in switch and f >= switch[take][0]:
                holder = switch[take][1]
            out["KatanaTip"] = wm(holder) @ tip_local
            cam = wm("CAM_FP_Anim")
            out["CAM_FP_Anim"] = cam.to_translation()
            out["CAM_FP_Anim.fwd"] = (cam.to_3x3() @ Vector((0, 0, -1))).normalized()
            out["CAM_FP_Anim.up"] = (cam.to_3x3() @ Vector((0, 1, 0))).normalized()
            for n, p in out.items():
                rows.append("%s,%s,%d,%s,%.7f,%.7f,%.7f" % (mode, take, f, n, p.x, p.y, p.z))
    print("UCR", take, f0, f1, flush=True)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w").write("\n".join(rows) + "\n")
print("UCR_DONE rows=%d tip_local=%s dirty=%s" % (len(rows) - 1, tuple(round(x, 5) for x in tip_local), bpy.data.is_dirty), flush=True)
