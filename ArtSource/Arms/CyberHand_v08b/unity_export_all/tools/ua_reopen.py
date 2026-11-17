"""Re-open check of CyberArm_v08b_allmotions.blend (read-only): run once with --disable-autoexec and once with --enable-autoexec; every take is
evaluated at every whole frame (all pose bone matrices, scabbard socket, FX_Cyber values) and written to OUT.json; compare the two files with
  python tools/ua_reopen.py --compare A.json B.json
  blender -b --factory-startup --disable-autoexec CyberArm_v08b_allmotions.blend --python tools/ua_reopen.py -- OUT.json"""
import sys, json
if "--compare" in sys.argv:
    i = sys.argv.index("--compare"); A, B = (json.load(open(p)) for p in sys.argv[i + 1:i + 3])
    md = 0.0; n = 0
    for an in A["poses"]:
        for fa, fb in zip(A["poses"][an], B["poses"][an]):
            for k in fa:
                va, vb = fa[k], fb[k]
                fl = lambda v: [x for r in v for x in (r if isinstance(r, list) else [r])] if isinstance(v, list) else [v]
                md = max(md, max(abs(x - y) for x, y in zip(fl(va), fl(vb)))); n += 1
    print(json.dumps({"compared_values": n, "max_abs_diff": md, "A": {k: A[k] for k in A if k != "poses"}, "B": {k: B[k] for k in B if k != "poses"}}))
    sys.exit(0)
import bpy
OUT = sys.argv[sys.argv.index("--") + 1]
scn = bpy.context.scene; O = bpy.data.objects; rig = O["RArm_Rig"]
ACTS = ["Combo3_Attack3", "Combo3_Recover_After1", "Combo3_Recover_After2"] + sorted(a.name for a in bpy.data.actions if a.name.startswith("Katana_")
                                                                                    and not a.name.endswith(("_CamFX", "_BodyFX", "_ScabbardProxy", "_SwordParent")))


def setact(ob, a):
    ob.animation_data.action = a
    if a is not None:
        ob.animation_data.action_slot = a.slots[0]


res = {"autoexec_fail": bool(bpy.app.autoexec_fail), "autoexec_fail_message": bpy.app.autoexec_fail_message, "fps": scn.render.fps, "actions": len(ACTS),
       "python_drivers": [f.data_path for o in list(O) + list(bpy.data.materials) for ad in [getattr(o, "animation_data", None) if not hasattr(o, "node_tree") else (o.node_tree.animation_data if o.node_tree else None)]
                          if ad for f in ad.drivers if f.driver.type == "SCRIPTED" and not f.driver.is_simple_expression],
       "poses": {}}
for an in ACTS:
    a = bpy.data.actions[an]; setact(rig, a)
    for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX"), ("M6_ScabbardProxy_Mouth", "_ScabbardProxy")):
        o = O[ob]
        if o.animation_data is None:
            o.animation_data_create()
        setact(o, bpy.data.actions.get(an + suf))
    f0, f1 = (int(round(v)) for v in a.frame_range); rows = []
    for f in range(f0, f1 + 1):
        scn.frame_set(f)
        r = {b.name: [[round(x, 7) for x in row] for row in b.matrix] for b in rig.pose.bones}
        r["_socket"] = [[round(x, 7) for x in row] for row in O["M6_ScabbardSocket"].matrix_world]
        r["_fx"] = [round(O["FX_Cyber"][k], 7) for k in ("CF_VentOpen", "CF_Glow", "CF_GlowBase")] + [round(rig["ARM_STRETCH"], 7)]
        r["_socket_rig"] = [[round(x, 7) for x in row] for row in rig.matrix_world.inverted() @ O["M6_ScabbardSocket"].matrix_world]
        rows.append(r)
    res["poses"][an] = rows
json.dump(res, open(OUT, "w"))
print("UAR_DONE", len(ACTS), "autoexec_fail", res["autoexec_fail"], "python_drivers", len(res["python_drivers"]))
