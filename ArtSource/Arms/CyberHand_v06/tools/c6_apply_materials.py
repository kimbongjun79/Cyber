"""Apply tools/c6_matdef.py to the materials of CyberArm_v06.blend (base colour, roughness; metallic 1 except teal) and save, and update
evidence/build_log_v06.json materials_def, so a material retune does not need the 15-minute build + bake (c6_build.py reads the same table).
  blender -b --factory-startup --disable-autoexec CyberArm_v06.blend --python tools/c6_apply_materials.py -- "note" """
import bpy, os, sys, json
ROOT = os.path.dirname(bpy.data.filepath)
exec(open(os.path.join(ROOT, "tools", "c6_matdef.py")).read())
note = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else ""
p = os.path.join(ROOT, "evidence", "build_log_v06.json"); L = json.load(open(p))
for k, (nm, base, rough, emit) in MATDEF.items():
    b = bpy.data.materials[nm].node_tree.nodes["BSDF"]
    b.inputs["Base Color"].default_value = base + (1.0,); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = 0.0 if k == 4 else 1.0
    L["materials_def"][nm].update(base=list(base), roughness=rough, metallic=0.0 if k == 4 else 1.0, emission=emit)
L.setdefault("materials_retune", []).append(note)
json.dump(L, open(p, "w"), indent=1, default=float)
bpy.ops.wm.save_mainfile(compress=True)
print("C6MAT_DONE", json.dumps(L["materials_def"]))
