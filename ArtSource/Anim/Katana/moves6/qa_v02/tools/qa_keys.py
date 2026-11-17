"""모든 액션의 F커브 키 덤프 + 루프 이음매 F커브 값/기울기 (읽기 전용).
blender -b --factory-startup --disable-autoexec <blend> --python qa_keys.py -- out.json
"""
import sys, json, bpy
sys.dont_write_bytecode = True
OUT = sys.argv[sys.argv.index("--") + 1]


def fcurves(a):
    out = []
    if hasattr(a, "layers") and a.layers:
        for l in a.layers:
            for st in l.strips:
                for cb in st.channelbags:
                    out += list(cb.fcurves)
    else:
        out = list(getattr(a, "fcurves", []))
    return out


LOOPS = {"Katana_Dash": (10, 22), "Katana_Dash_CamFX": (10, 22), "Katana_Dash_BodyFX": (10, 22),
         "Katana_GuardHold": (0, 30), "Katana_GuardHold_CamFX": (0, 30), "Katana_GuardHold_BodyFX": (0, 30),
         "Katana_JumpAir": (0, 20), "Katana_JumpAir_CamFX": (0, 20), "Katana_JumpAir_BodyFX": (0, 20)}
res = {"file": bpy.data.filepath, "actions": {}}
for a in bpy.data.actions:
    d = {"range": list(a.frame_range), "markers": [[m.frame, m.name] for m in a.pose_markers], "fcurves": {}}
    for fc in fcurves(a):
        key = "%s[%d]" % (fc.data_path, fc.array_index)
        d["fcurves"][key] = dict(
            keys=[[round(k.co[0], 5), k.co[1], k.interpolation, list(k.handle_left), list(k.handle_right), k.handle_left_type, k.handle_right_type] for k in fc.keyframe_points],
            extrapolation=fc.extrapolation, modifiers=[m.type for m in fc.modifiers])
        if a.name in LOOPS:
            s, e = LOOPS[a.name]
            h = 0.01
            d["fcurves"][key]["seam"] = dict(v_start=fc.evaluate(s), v_end=fc.evaluate(e),
                                             slope_start=(fc.evaluate(s + h) - fc.evaluate(s)) / h,
                                             slope_end=(fc.evaluate(e) - fc.evaluate(e - h)) / h)
    res["actions"][a.name] = d
json.dump(res, open(OUT, "w", encoding="utf-8"), indent=0)
print("QA_KEYS_DONE", len(res["actions"]), "dirty", bpy.data.is_dirty)
