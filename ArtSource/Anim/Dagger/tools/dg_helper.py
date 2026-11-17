"""Helper-bone drive of the mirrored left arm during Dagger_Throw_L (read-only).  Same measures as CyberHand_v08b/tools/c8b_motion.py, on
the .L bones: cylinder length, slider travel, hoses, elbow piston, biceps / triceps helpers, hand tendons, and Transformation-constraint
saturation (source value outside the constraint's mapped range).  Run with --disable-autoexec (no Python drivers needed).
  blender -b --factory-startup --disable-autoexec Dagger_Throw_v01.blend --python dg_helper.py -- OUT.json"""
import bpy, sys, json, math
from mathutils import Vector
OUT = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["LArm_Rig"]; RB = rig.data.bones; PB = rig.pose.bones; scn = bpy.context.scene
TFA = RB["Forearm.L"].matrix_local; YAX = (TFA.to_3x3() @ Vector((0, 1, 0))).normalized()
S = Vector((-1, 1, 1))


def W(b):
    return PB[b].matrix @ RB[b].matrix_local.inverted()


def local_rot(b):
    pb = PB[b]; par = pb.parent; rel = RB[par.name].matrix_local.inverted() @ RB[b].matrix_local
    return ((par.matrix @ rel).inverted() @ pb.matrix).to_3x3().normalized()


def src(b, ax):
    M = local_rot(b)
    if ax == "Y":
        q = M.to_quaternion(); return math.degrees(2.0 * math.atan2(q.y, q.w))
    e = M.to_euler("XYZ"); return math.degrees({"X": e.x, "Z": e.z}[ax])


TR = []
for pb in PB:
    for c in pb.constraints:
        if c.type == "TRANSFORM" and pb.name.startswith("Mech_Ana_"):
            ax = c.map_to_y_from
            TR.append((pb.name, c.subtarget, ax, math.degrees(getattr(c, "from_min_%s_rot" % ax.lower())), math.degrees(getattr(c, "from_max_%s_rot" % ax.lower()))))
act = rig.animation_data.action; f1 = act.frame_range[1]
rows = []; sat = {}
for i in range(int(round(f1 * 4)) + 1):
    f = i / 4.0; scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
    pa = PB["Mech_Ana_PA_0.L"]; pc = PB["Mech_Ana_PC_0.L"]
    r = {"f": f, "cyl_0": (pc.head - pa.head).length * 1000,
         "slideA_0": (W("Mech_SleeveA.L").inverted() @ pa.head - RB[pa.name].head_local).dot(YAX) * 1000,
         "slideC_0": (W("Mech_SleeveC.L").inverted() @ pc.head - RB[pc.name].head_local).dot(YAX) * 1000,
         "hose_0": PB["Mech_Ana_H_0.L"].length * 1000, "hose_1": PB["Mech_Ana_H_1.L"].length * 1000,
         "piston": (PB["Mech_PistonAnchorU.L"].head - PB["Mech_PistonAnchorF.L"].head).length * 1000,
         "len_Bic": PB["Mech_Ana_Bic.L"].length * 1000, "len_Tri": PB["Mech_Ana_TriS.L"].length * 1000}
    for k in ("I", "M", "R", "P"):
        b = "Mech_Ana_HT_%s.L" % k; r["HT_" + k] = (W("Hand.L").inverted() @ PB[b].head - RB[b].head_local).length * 1000.0
    for (own, sb, ax, lo, hi) in TR:
        v = src(sb, ax)
        if v < min(lo, hi) - 1e-3 or v > max(lo, hi) + 1e-3:
            key = own + ":" + sb + "." + ax; sat[key] = sat.get(key, 0) + 1
    rows.append({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
rng = {k: [min(x[k] for x in rows), max(x[k] for x in rows)] for k in rows[0] if k != "f"}
drv = [(d.data_path, d.driver.type, d.driver.is_simple_expression) for d in rig.animation_data.drivers]
out = {"rows": rows, "ranges": rng, "saturated": sat, "transform_constraints": TR,
       "drivers_total": len(drv), "python_needed": [d for d in drv if d[1] == "SCRIPTED" and not d[2]],
       "autoexec_fail": bool(bpy.app.autoexec_fail)}
json.dump(out, open(OUT, "w"), indent=0)
print("DGHELP", json.dumps({"ranges": rng, "saturated": sat, "drivers": len(drv), "python_needed": len(out["python_needed"])}))
