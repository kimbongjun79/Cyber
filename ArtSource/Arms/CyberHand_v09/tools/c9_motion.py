"""Coupling evidence of the v09 forearm / wrist (read-only; nothing is saved): every 0.25 frame of every arm action in the file (Combo3 x3 +
moves6 v05 x13), evaluated by Blender's own constraint solver in the opened file (run it with --disable-autoexec: proves no Python is needed;
run it again with --enable-autoexec and compare: same numbers).
  blender -b --factory-startup --disable-autoexec CyberArm_v09.blend --python tools/c9_motion.py -- OUT.json
Sources:   wrist_flex / wrist_dev (Hand.R local X / Z, deg), twist (ForearmTwist_Wrist.R swing-twist Y, deg), elbow (Forearm.R local X, deg),
           elbow_angle (deg between upper arm and forearm), stretch (ARM_STRETCH), seam_AC (mm, elbow block end collar y 58 -> wrist section
           start collar y 62), rot_C / rot_B (deg, wrist section / rotation band about the forearm axis relative to the elbow block),
           curl_<f> (MCP local X, deg)
Responses: hyd_y = piston rod end position along the piston line (wrist section frame, forearm y mm), hyd_off = its distance from the line (mm),
           link_len = rod end -> hinge on the hand (mm, constant = link length), link_aim = angle between the link bone and the rod end -> hinge
           line (deg), piston = elbow piston (mm), len_Bic / len_Tri (mm), HT_<f> = hand tendon slide (mm)
Saturation: for every Transformation constraint, samples whose source value lies outside the mapped range (the slider would sit at its end
value) - 'saturated' in the output; the ranges were taken over the same actions, so the expected count is 0."""
import bpy, sys, json, math
from mathutils import Vector
OUT = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["RArm_Rig"]; RB = rig.data.bones; PB = rig.pose.bones; scn = bpy.context.scene
TFA = RB["Forearm.R"].matrix_local; YAX = (TFA.to_3x3() @ Vector((0, 1, 0))).normalized()
SL = [b.name for b in RB if b.name.startswith("Mech_Ana_") and b.name + "_T" in RB and b.name + "_L" in RB]     # v09 slider-crank rod ends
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
out = {"actions": {}, "sliders": SL, "transform_constraints": [list(t) for t in TR]}
for an in ACTS:
    a = bpy.data.actions[an]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    f0, f1 = a.frame_range; rows = []
    for i in range(int(round((f1 - f0) * 4)) + 1):
        f = f0 + i / 4.0; scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
        r = {"f": round(f, 2), "wrist_flex": round(src("Hand.R", "X"), 2), "wrist_dev": round(src("Hand.R", "Z"), 2),
             "twist": round(src("ForearmTwist_Wrist.R", "Y"), 2), "elbow": round(src("Forearm.R", "X"), 2),
             "elbow_angle": round(math.degrees(PB["UpperArm.R"].matrix.to_3x3().col[1].angle(PB["Forearm.R"].matrix.to_3x3().col[1])), 2),
             "stretch": round(rig.get("ARM_STRETCH", 1.0), 4)}
        Wa, Wb, Wc = W("Mech_SleeveA"), W("Mech_SleeveB"), W("Mech_SleeveC")
        r["seam_AC"] = round(((Wc @ (TFA @ Vector((0, 0.062, 0)))) - (Wa @ (TFA @ Vector((0, 0.058, 0))))).length * 1000, 2)
        for nm, Wx in (("rot_C", Wc), ("rot_B", Wb)):
            xa = (Wa @ TFA).to_3x3() @ Vector((1, 0, 0)); xb = (Wx @ TFA).to_3x3() @ Vector((1, 0, 0)); ya = ((Wa @ TFA).to_3x3() @ Vector((0, 1, 0))).normalized()
            xa = (xa - ya * xa.dot(ya)).normalized(); xb = (xb - ya * xb.dot(ya)).normalized()
            r[nm] = round(math.degrees(math.atan2(xa.cross(xb).dot(ya), xa.dot(xb))), 2)
        for s in SL:
            Ci = (Wc @ TFA).inverted(); h = PB[s].head; t = PB[s + "_T"].head
            hc = (Ci @ h) * 1000.0; h0 = (TFA.inverted() @ RB[s].head_local) * 1000.0
            r["hyd_y"] = round(hc.y, 3)
            r["hyd_off"] = round(math.hypot(hc.x - h0.x, hc.z - h0.z), 4)
            r["link_len"] = round((t - h).length * 1000, 3)
            r["link_aim"] = round(math.degrees(PB[s + "_L"].vector.angle(t - PB[s + "_L"].head)) if (t - PB[s + "_L"].head).length > 1e-9 else 0.0, 4)
        for c in ("Index", "Middle", "Ring", "Pinky"):
            r["curl_" + c] = round(src(c + "_1_MCP.R", "X"), 2)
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
    print("C9MOT", an, len(rows), json.dumps({k: v for k, v in rng.items() if k.startswith(("hyd", "link", "rot_", "seam", "twist", "wrist", "elbow"))})[:1500], flush=True)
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
print("C9MOT_DONE actions", len(ACTS), "saturated", len(sat), "python_needed", len(out["drivers"]["python_needed"]) + len(out["drivers"]["material_python_needed"]))
