"""Read-only reopen check for RHand_FistRig_v01.blend.

Run (does not save anything):
  blender -b --factory-startup --disable-autoexec RHand_FistRig_v01.blend --python tools/verify_reopen.py
"""
import bpy

scn = bpy.data.scenes["RHand_FistRig"]
rig = bpy.data.objects["RHand_Rig"]
mesh = bpy.data.objects["RHand_Mesh"]
slider = bpy.data.objects["RHand_FistSlider"]
con = slider.constraints["FIST slider: Evaluation Time 0=open 1=fist"]
vl = scn.view_layers[0]
print("python auto-exec enabled:", bpy.context.preferences.filepaths.use_scripts_auto_execute)
print("active scene on open:", bpy.context.scene.name)
print("drivers on rig:", 0 if rig.animation_data is None else len(rig.animation_data.drivers))
print("mesh verts/faces:", len(mesh.data.vertices), len(mesh.data.polygons), "uv layers:", len(mesh.data.uv_layers))
print("deform bones:", [b.name for b in rig.data.bones if b.use_deform])
print("armature modifier:", [(m.type, m.object.name) for m in mesh.modifiers])


def evaluated_coords():
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = mesh.evaluated_get(dg)
    me = ev.to_mesh()
    co = [v.co.copy() for v in me.vertices]
    ev.to_mesh_clear()
    return co


def max_dev(a, b):
    return max((x - y).length for x, y in zip(a, b))


states = {}
for value in (0.0, 0.5, 1.0, 0.5, 0.0):
    con.eval_time = value
    vl.update()
    co = evaluated_coords()
    tip = rig.pose.bones["Index_3_DIP.R"].tail
    states.setdefault(value, []).append(co)
    print(f"Fist={value:.1f} index tip=({tip.x:.4f},{tip.y:.4f},{tip.z:.4f}) "
          f"max move from rest={max_dev(co, [v.co for v in mesh.data.vertices]):.4f} m")

print("0 -> 1 -> 0 return deviation:", max_dev(states[0.0][0], states[0.0][1]))
print("0.5 up vs 0.5 down deviation:", max_dev(states[0.5][0], states[0.5][1]))
