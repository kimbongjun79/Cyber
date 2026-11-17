# ch_inspect.py — CyberHand 계획용 읽기 전용 조사 (저장하지 않음)
# 사용: blender -b --factory-startup --disable-autoexec <blend> --python ch_inspect.py -- <out.json>
import bpy, json, sys, math
from mathutils import Vector

out_path = sys.argv[sys.argv.index("--") + 1]
R = {"file": bpy.data.filepath, "blender": bpy.app.version_string}

R["scenes"] = [s.name for s in bpy.data.scenes]
R["objects"] = [{"name": o.name, "type": o.type, "parent": o.parent.name if o.parent else None,
                 "parent_bone": o.parent_bone or None} for o in bpy.data.objects]
R["actions"] = [{"name": a.name, "range": list(a.frame_range), "fcurves": len(getattr(a, "fcurves", []) or [])}
                for a in bpy.data.actions]
R["materials"] = [m.name for m in bpy.data.materials]
R["texts"] = [t.name for t in bpy.data.texts]

rig = bpy.data.objects.get("RArm_Rig")
if rig:
    arm = rig.data
    bones = []
    for b in arm.bones:
        bones.append({
            "name": b.name, "parent": b.parent.name if b.parent else None,
            "len_mm": round(b.length * 1000, 2), "deform": b.use_deform,
            "head_mm": [round(v * 1000, 1) for v in b.head_local],
            "tail_mm": [round(v * 1000, 1) for v in b.tail_local],
            "inherit_scale": b.inherit_scale,
            "collections": [c.name for c in b.collections],
        })
    R["bones"] = bones
    R["rig_props"] = {k: (rig[k] if isinstance(rig[k], (int, float, str)) else str(rig[k])) for k in rig.keys()}
    R["rig_constraints"] = [c.name for c in rig.constraints]
    R["pose_constraints"] = {pb.name: [f"{c.type}:{c.name}" for c in pb.constraints] for pb in rig.pose.bones if pb.constraints}
    ad = rig.animation_data
    R["rig_action"] = ad.action.name if ad and ad.action else None
    R["rig_drivers"] = len(ad.drivers) if ad else 0

for mo in [o for o in bpy.data.objects if o.type == "MESH"]:
    me = mo.data
    info = {"verts": len(me.vertices), "faces": len(me.polygons),
            "tris": sum(len(p.vertices) - 2 for p in me.polygons),
            "dims_mm": [round(d * 1000, 1) for d in mo.dimensions],
            "materials": [m.name if m else None for m in me.materials],
            "uv_layers": [u.name for u in me.uv_layers],
            "vgroups": [g.name for g in mo.vertex_groups][:80],
            "shape_keys": [k.name for k in me.shape_keys.key_blocks] if me.shape_keys else [],
            "modifiers": [f"{m.type}:{m.name}" for m in mo.modifiers]}
    R.setdefault("meshes", {})[mo.name] = info

json.dump(R, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("WROTE", out_path)
