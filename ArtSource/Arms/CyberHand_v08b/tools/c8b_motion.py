"""Coupling evidence of the v08 forearm press (read-only; nothing is saved): every 0.25 frame of every arm action in the file (Combo3 x3 +
moves6 v05 x13), evaluated by Blender's own constraint solver in the opened file (run it with --disable-autoexec: proves no Python is needed).
  blender -b --factory-startup --disable-autoexec CyberArm_v08.blend --python tools/c8b_motion.py -- OUT.json
Sources:   wrist_flex / wrist_dev (Hand.R local X / Z, deg), twist (ForearmTwist_Wrist.R swing-twist Y, deg), elbow (Forearm.R local X, deg),
           elbow_angle (deg between upper arm and forearm), stretch (ARM_STRETCH), gap_AB / gap_BC (mm), curl_<f> (MCP local X, deg)
Responses: cyl_<k> = hydraulic cylinder k end-to-end length (A slider ball -> C slider ball, mm), slideA_<k> / slideC_<k> = slider travel in its
           rail (mm), ram = press ram extension (A -> C axial distance minus rest, mm), hose_<k> = hose length (mm), piston = elbow piston (mm),
           len_Bic / len_Tri (mm), HT_<f> = hand tendon slide (mm)
Saturation: for every Transformation constraint, samples whose source value lies outside the mapped range (the slider would sit at its end
value) - 'saturated' in the output; the ranges were taken over the same actions, so the expected count is 0."""
import bpy, sys, json, math
from mathutils import Vector
OUT = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["RArm_Rig"]; RB = rig.data.bones; PB = rig.pose.bones; scn = bpy.context.scene
TFA = RB["Forearm.R"].matrix_local; YAX = (TFA.to_3x3() @ Vector((0, 1, 0))).normalized()
NCYL = len([b for b in RB if b.name.startswith("Mech_Ana_PA_")]); NHOSE = len([b for b in RB if b.name.startswith("Mech_Ana_H_")])
ACTS = [a.name for a in bpy.data.actions if a.name.startswith("Combo3_") and not a.name.endswith(("_BodyFX", "_CamFX", "_CyberFX"))
        or (a.name.startswith("Katana_") and not a.name.endswith(("_CamFX", "_BodyFX", "_ScabbardProxy", "_SwordParent")))]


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


TR = []                                           # (owner, source bone, axis, lo, hi) of every Transformation constraint of the helper bones
for pb in PB:
    for c in pb.constraints:
        if c.type == "TRANSFORM" and pb.name.startswith("Mech_Ana_"):
            ax = c.map_to_y_from
            TR.append((pb.name, c.subtarget, ax, math.degrees(getattr(c, "from_min_%s_rot" % ax.lower())), math.degrees(getattr(c, "from_max_%s_rot" % ax.lower()))))
sat = {}
out = {"actions": {}, "cylinders": NCYL, "transform_constraints": [list(t) for t in TR]}
for an in ACTS:
    a = bpy.data.actions[an]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    f0, f1 = a.frame_range; rows = []
    for i in range(int(round((f1 - f0) * 4)) + 1):
        f = f0 + i / 4.0; scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
        r = {"f": round(f, 2), "wrist_flex": round(src("Hand.R", "X"), 2), "wrist_dev": round(src("Hand.R", "Z"), 2),
             "twist": round(src("ForearmTwist_Wrist.R", "Y"), 2), "elbow": round(src("Forearm.R", "X"), 2),
             "elbow_angle": round(math.degrees(PB["UpperArm.R"].matrix.to_3x3().col[1].angle(PB["Forearm.R"].matrix.to_3x3().col[1])), 2),
             "stretch": round(rig.get("ARM_STRETCH", 1.0), 4)}
        A_end = W("Mech_SleeveA") @ (TFA @ Vector((0, 0.091, 0))); B0 = W("Mech_SleeveB") @ (TFA @ Vector((0, 0.093, 0)))
        B1 = W("Mech_SleeveB") @ (TFA @ Vector((0, 0.151, 0))); C0 = W("Mech_SleeveC") @ (TFA @ Vector((0, 0.153, 0)))
        r["gap_AB"] = round((B0 - A_end).length * 1000, 2); r["gap_BC"] = round((C0 - B1).length * 1000, 2)
        r["ram"] = round(((W("Mech_SleeveC") @ (TFA @ Vector((0, 0.0, 0)))) - (W("Mech_SleeveA") @ (TFA @ Vector((0, 0.0, 0))))).length * 1000, 2)
        for c in ("Index", "Middle", "Ring", "Pinky"):
            r["curl_" + c] = round(src(c + "_1_MCP.R", "X"), 2)
        for k in range(NCYL):
            pa = PB["Mech_Ana_PA_%d" % k]; pc = PB["Mech_Ana_PC_%d" % k]
            r["cyl_%d" % k] = round((pc.head - pa.head).length * 1000, 2)
            r["slideA_%d" % k] = round((W("Mech_SleeveA").inverted() @ pa.head - RB[pa.name].head_local).dot(YAX) * 1000, 3)
            r["slideC_%d" % k] = round((W("Mech_SleeveC").inverted() @ pc.head - RB[pc.name].head_local).dot(YAX) * 1000, 3)
        for k in range(NHOSE):
            r["hose_%d" % k] = round(PB["Mech_Ana_H_%d" % k].length * 1000, 2)
        r["piston"] = round((PB["Mech_PistonAnchorU"].head - PB["Mech_PistonAnchorF"].head).length * 1000, 2)
        r["len_Bic"] = round(PB["Mech_Ana_Bic"].length * 1000, 2); r["len_Tri"] = round(PB["Mech_Ana_TriS"].length * 1000, 2)
        for k in ("I", "M", "R", "P"):
            b = "Mech_Ana_HT_" + k; r["HT_" + k] = round((W("Hand.R").inverted() @ PB[b].head - RB[b].head_local).length * 1000.0, 3)
        for (own, sb, ax, lo, hi) in TR:
            v = src(sb, ax)
            if v < lo - 1e-3 or v > hi + 1e-3:
                sat.setdefault(own + ":" + sb + "." + ax, {}).setdefault(an, 0)
                sat[own + ":" + sb + "." + ax][an] += 1
        rows.append(r)
    out["actions"][an] = rows
    rng = {k: [min(x[k] for x in rows), max(x[k] for x in rows)] for k in rows[0] if k != "f"}
    out.setdefault("ranges", {})[an] = rng
    print("C8MOT", an, len(rows), json.dumps({k: v for k, v in rng.items() if k.startswith(("cyl_", "slide", "ram", "stretch", "twist", "wrist", "elbow"))})[:1500], flush=True)
out["saturated"] = sat
drv = [(f.data_path, f.driver.type, f.driver.expression, f.driver.is_simple_expression) for f in (rig.animation_data.drivers if rig.animation_data else [])]
mat_drv = []
for m in bpy.data.materials:
    if m.node_tree and m.node_tree.animation_data:
        mat_drv += [(m.name, f.data_path, f.driver.expression, f.driver.is_simple_expression) for f in m.node_tree.animation_data.drivers]
out["drivers"] = {"rig_total": len(drv), "python_needed": [d[:3] for d in drv if d[1] == "SCRIPTED" and not d[3]],
                  "material": mat_drv, "material_python_needed": [d for d in mat_drv if not d[3]]}
out["helper_constraints"] = {b.name: [c.type for c in b.constraints] for b in PB if b.name.startswith("Mech_Ana_")}
out["autoexec"] = {"autoexec_fail": bool(bpy.app.autoexec_fail), "message": bpy.app.autoexec_fail_message}
json.dump(out, open(OUT, "w"), indent=0)
print("C8MOT_DONE actions", len(ACTS), "saturated", len(sat), "python_needed", len(out["drivers"]["python_needed"]) + len(out["drivers"]["material_python_needed"]))
