"""0.25-frame check of CyberArm_v08b_allmotions.blend over Combo3_Attack3 / Recover_After1 / Recover_After2 and, with M6_SAMPLES
(tools/ua_m6_sample.py), every moves6 v05 arm action (read-only; nothing is saved).  Same test as CyberHand_v08b/tools/c8b_check.py (the v08b
report check; the code below is that check, docstring aside).

  blender -b --factory-startup --disable-autoexec CyberArm_v08b_allmotions.blend --python tools/ua_check.py -- OUT.json [STEP] [M6_SAMPLES.json]

moves6: the arm actions (stored in the file; appended from the moves6 file only if missing) are played on this rig; the katana is unparented
and placed every sample from the moves6 sample (katana matrix in armature space, as the moves6 file has it: hand or scabbard socket); the pose
of the shared bones is compared with the sample (pose_diff_max).

Per sample (game meshes = every mesh of CA_CyberArm, triangle labels = ca_part -> evidence/build_log_v08b.json part_names):
  katana      triangle-pair intersections part vs katana
  part_part   triangle-pair intersections between different parts, classified by the bones the parts ride on:
                static      same bone (bolted assembly, never moves relative to each other)
                allowed     bones joined by a joint of build_log 'joints' and the intersection lies within r_allow of the posed pivot
                            (the parts are coaxial hub / clevis / pin pieces of that joint)
                VIOLATION   anything else (non-adjacent bones, or an adjacent pair beyond r_allow)
  joints      pivot drift (pivot carried by the parent bone vs by the child bone), pin drift (pin ends, same), and the gap between the
              parent part(s) and the child part (closest distance; > 1 mm would show the links coming apart)
  min distance mech - katana, sleeve gaps, piston length, digest of the original bones.
Grip contact (Attack3 f0, f15): area of mech faces whose centre is within 1 / 3 mm of the katana."""
import sys, os, math, json
sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(args[0]); STEP = float(args[1]) if len(args) > 1 else 0.25
M6 = json.load(open(args[2])) if len(args) > 2 else None
scn = bpy.context.scene
rig = bpy.data.objects["RArm_Rig"]; kat = bpy.data.objects["Katana_Cyber_v01"]; RB = rig.data.bones
import glob as _glob
LOG = json.load(open(sorted(_glob.glob(os.path.join(os.path.dirname(bpy.data.filepath), "evidence", "build_log_v0*.json")))[-1]))
PN = LOG["part_names"]; PB = {n: LOG["parts"][n]["bone"] for n in PN}
JOINTS = LOG["joints"]
JBY = {}
for j in JOINTS:
    JBY.setdefault(frozenset((j["parent"], j["child"])), j)
ORIG_BONES = [b.name for b in RB if not b.name.startswith("Mech_")]
ACTIONS = [("Combo3_Attack3", 0, 45), ("Combo3_Recover_After1", 0, 12), ("Combo3_Recover_After2", 0, 12)]
if M6:
    with bpy.data.libraries.load(M6["file"], link=False) as (src, dst):
        dst.actions = [a for a in M6["actions"] if a not in bpy.data.actions]
    for an, rows_ in M6["actions"].items():
        ACTIONS.append((an, rows_[0]["f"], rows_[-1]["f"]))
    pass                                          # the katana is unparented when the first moves6 action starts (Combo3 keeps the socket)
KSET = {an: {round(r["f"], 2): r for r in rows_} for an, rows_ in M6["actions"].items()} if M6 else {}
MECH = [o for o in bpy.data.collections["CA_CyberArm"].objects if o.type == "MESH"]
REAL = [j for j in JOINTS if "~" not in j["name"] and j["name"] != "Piston" and not j["name"].startswith("Forearm_")]


def assign(an):
    a = bpy.data.actions[an]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX")):
        fa = bpy.data.actions.get(an + suf)
        if ob in bpy.data.objects and bpy.data.objects[ob].animation_data:
            bpy.data.objects[ob].animation_data.action = fa
            if fa:
                bpy.data.objects[ob].animation_data.action_slot = fa.slots[0]
    if bpy.data.actions.get(an + "_CyberFX") is None and "FX_Cyber" in bpy.data.objects:
        for k in ("CF_Glow", "CF_VentOpen"):
            if k in bpy.data.objects["FX_Cyber"].keys():
                bpy.data.objects["FX_Cyber"][k] = 0.0


def tris_of(ob):
    dg = bpy.context.evaluated_depsgraph_get(); oe = ob.evaluated_get(dg); me = oe.to_mesh(); me.calc_loop_triangles()
    M = oe.matrix_world
    co = [M @ v.co for v in me.vertices]; tris = [tuple(t.vertices) for t in me.loop_triangles]
    lab = None
    if "ca_part" in me.attributes:
        pv = [0] * len(me.polygons); me.attributes["ca_part"].data.foreach_get("value", pv)
        lab = [PN[pv[t.polygon_index]] for t in me.loop_triangles]
    cen = [M @ p.center for p in me.polygons]; area = [p.area for p in me.polygons]
    plab = None
    if "ca_part" in me.attributes:
        plab = [PN[x] for x in pv]
    oe.to_mesh_clear()
    return co, tris, lab, cen, area, plab


def W(b):
    return rig.matrix_world @ rig.pose.bones[b].matrix @ RB[b].matrix_local.inverted()


res = {"file": bpy.data.filepath, "step": STEP, "actions": {}, "summary": {}, "contact": {}}
for an, f0, f1 in ACTIONS:
    assign(an); rows = []
    if an in KSET and kat.parent is not None:
        kat.parent = None
    for i in range(int(round((f1 - f0) / STEP)) + 1):
        f = f0 + i * STEP
        scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
        if an in KSET:
            sm = KSET[an][round(f, 2)]
            from mathutils import Matrix as _M
            kat.matrix_world = rig.matrix_world @ _M(sm["K"]); bpy.context.view_layer.update()
            pdm = max(float(np.abs(np.array(rig.pose.bones[b].matrix) - np.array(m)).max()) for b, m in sm["pose"].items() if b in rig.pose.bones)
        r = {"f": round(f, 3), "digest": [round(x, 7) for nm in ORIG_BONES for row in rig.pose.bones[nm].matrix for x in row]}
        if an in KSET:
            r["pose_diff_max"] = round(pdm, 7); r["katana_hand_influence"] = sm["hand_influence"]
        kc, kt, _, _, _, _ = tris_of(kat); kb = BVHTree.FromPolygons(kc, kt, all_triangles=True)
        Vv, T, L = [], [], []
        for ob in MECH:
            co, tris, lab, _, _, _ = tris_of(ob)
            off = len(Vv); Vv += co; T += [tuple(j + off for j in t) for t in tris]; L += lab
        mb = BVHTree.FromPolygons(Vv, T, all_triangles=True)
        pk = {}
        for a, _ in mb.overlap(kb):
            pk[L[a]] = pk.get(L[a], 0) + 1
        st, al, vi = {}, {}, {}
        Wc = {}
        for a, b in mb.overlap(mb):
            if a >= b or L[a] == L[b] or (set(T[a]) & set(T[b])):
                continue
            ba, bb = PB[L[a]], PB[L[b]]; key = "|".join(sorted((L[a], L[b])))
            if ba == bb:
                st[key] = st.get(key, 0) + 1; continue
            j = JBY.get(frozenset((ba, bb)))
            if j is not None:
                if j["name"] not in Wc:
                    Wc[j["name"]] = W(j["child"]) @ Vector(j["pivot"])
                ta = [Vv[x] for x in T[a]]; tb = [Vv[x] for x in T[b]]
                aa = (ta[1] - ta[0]).cross(ta[2] - ta[0]).length; ab = (tb[1] - tb[0]).cross(tb[2] - tb[0]).length
                c = sum(ta if aa <= ab else tb, Vector()) / 3.0          # hit located on the smaller triangle of the pair
                if (c - Wc[j["name"]]).length * 1000 <= j["r_allow"]:
                    al[key] = al.get(key, 0) + 1; continue
            vi[key] = vi.get(key, 0) + 1
        dmin, dvi = 1e9, None
        for k in range(len(Vv)):
            q = kb.find_nearest(Vv[k], 0.03)
            if q[0] is not None and q[3] < dmin:
                dmin, dvi = q[3], k
        dpart = next((L[ti] for ti, t in enumerate(T) if dvi in t), None) if dvi is not None else None
        # joints
        jr = {}
        for j in REAL:
            pv = Vector(j["pivot"]); Wp, Wch = W(j["parent"]), W(j["child"])
            d = {"pivot_drift_mm": round(((Wp @ pv) - (Wch @ pv)).length * 1000, 3)}
            if j["pin_half"] > 0:
                ax = Vector(j["axis"]).normalized() * j["pin_half"] / 1000.0
                d["pin_drift_mm"] = round(max(((Wp @ (pv + s * ax)) - (Wch @ (pv + s * ax))).length for s in (-1, 1)) * 1000, 3)
            jr[j["name"]] = d
        # link gap: child part to parent parts (fingers / thumb / wrist)
        byb = {}
        for ti, t in enumerate(T):
            byb.setdefault(PB[L[ti]], []).append(ti)
        for j in REAL:
            if j["parent"] not in byb or j["child"] not in byb or j["name"] == "Elbow":
                continue
            pt = byb[j["parent"]]; ct = byb[j["child"]]
            pbv = BVHTree.FromPolygons(Vv, [T[x] for x in pt], all_triangles=True)
            cverts = sorted({v for x in ct for v in T[x]})[::3]
            g = min((pbv.find_nearest(Vv[v], 0.05)[3] if pbv.find_nearest(Vv[v], 0.05)[0] is not None else 0.05) for v in cverts)
            jr[j["name"]]["link_gap_mm"] = round(g * 1000, 2)
        A_end = W("Mech_SleeveA") @ (RB["Forearm.R"].matrix_local @ Vector((0, 0.091, 0)))
        B0 = W("Mech_SleeveB") @ (RB["Forearm.R"].matrix_local @ Vector((0, 0.093, 0)))
        B1 = W("Mech_SleeveB") @ (RB["Forearm.R"].matrix_local @ Vector((0, 0.151, 0)))
        C0 = W("Mech_SleeveC") @ (RB["Forearm.R"].matrix_local @ Vector((0, 0.153, 0)))
        plen = ((rig.matrix_world @ rig.pose.bones["Mech_PistonBarrel"].head) - (rig.matrix_world @ rig.pose.bones["Mech_PistonRod"].head)).length
        r.update(katana=pk, static=st, allowed=al, violation=vi, joints=jr, mech_katana_min_mm=round(dmin * 1000, 2), mech_katana_part=dpart,
                 gap_AB_mm=round((B0 - A_end).length * 1000, 1), gap_BC_mm=round((C0 - B1).length * 1000, 1), piston_len_mm=round(plen * 1000, 1),
                 stretch=round(rig["ARM_STRETCH"], 4))
        if an == "Combo3_Attack3" and abs(f - round(f)) < 1e-9 and int(round(f)) in (0, 15):
            a1 = a3 = 0.0; per = {}
            for ob in MECH:
                _, _, _, cen, area, plab = tris_of(ob)
                for c, ar, pl in zip(cen, area, plab):
                    q = kb.find_nearest(c, 0.004)
                    if q[0] is not None:
                        if q[3] <= 0.001:
                            a1 += ar
                        if q[3] <= 0.003:
                            a3 += ar; per[pl] = per.get(pl, 0.0) + ar * 1e6
            res["contact"]["f%d" % int(round(f))] = {"le1mm_mm2": round(a1 * 1e6, 1), "le3mm_mm2": round(a3 * 1e6, 1),
                                                     "le3mm_by_part_mm2": {k: round(v, 1) for k, v in sorted(per.items(), key=lambda x: -x[1])}}
        rows.append(r)
    res["actions"][an] = rows
    summ = {"samples": len(rows)}
    for k in ("katana", "violation", "allowed", "static"):
        summ["samples_with_" + k] = sum(1 for r in rows if r[k])
        agg = {}
        for r in rows:
            for kk, v in r[k].items():
                a = agg.setdefault(kk, {"samples": 0, "max_pairs": 0, "frames": []}); a["samples"] += 1; a["max_pairs"] = max(a["max_pairs"], v)
                if len(a["frames"]) < 8:
                    a["frames"].append(r["f"])
        summ["where_" + k] = agg
    m = min(rows, key=lambda r: r["mech_katana_min_mm"]); summ["mech_katana_min"] = [m["mech_katana_min_mm"], m["f"], m["mech_katana_part"]]
    jm = {}
    for r in rows:
        for jn, d in r["joints"].items():
            e = jm.setdefault(jn, {})
            for kk, v in d.items():
                e[kk] = max(e.get(kk, 0.0), v)
    summ["joints_max"] = jm
    for k in ("gap_AB_mm", "gap_BC_mm", "piston_len_mm", "stretch"):
        summ[k] = [min(r[k] for r in rows), max(r[k] for r in rows)]
    res["summary"][an] = summ
    print("C3CHK", an, json.dumps({k: v for k, v in summ.items() if not k.startswith("where") and k != "joints_max"}), flush=True)
    for k in ("where_katana", "where_violation", "where_allowed"):
        print("   ", k, json.dumps(summ[k])[:1500], flush=True)
    print("    joints_max", json.dumps(jm)[:2500], flush=True)
print("CONTACT", json.dumps({k: {kk: v for kk, v in d.items() if kk != "le3mm_by_part_mm2"} for k, d in res["contact"].items()}))
json.dump(res, open(OUT, "w"), indent=0)
print("C3CHK_DONE dirty=%s" % bpy.data.is_dirty)
