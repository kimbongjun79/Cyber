"""검·팔 메시 구성 조사(읽기 전용)."""
import sys, bpy
sys.dont_write_bytecode = True
from collections import Counter
sw = bpy.data.objects["Katana_Cyber_v01"]
me = sw.data
print("SWORD mats", [m.name if m else None for m in me.materials])
cnt = Counter(p.material_index for p in me.polygons)
for mi, n in sorted(cnt.items()):
    vs = {v for p in me.polygons if p.material_index == mi for v in p.vertices}
    cs = [me.vertices[v].co for v in vs]
    lo = [min(c[i] for c in cs) for i in range(3)]
    hi = [max(c[i] for c in cs) for i in range(3)]
    print("  mat", mi, me.materials[mi].name if me.materials[mi] else None, "polys", n, "verts", len(vs), "lo", [round(x, 4) for x in lo], "hi", [round(x, 4) for x in hi])
print("SWORD obj bbox", [tuple(round(x, 4) for x in c) for c in (sw.bound_box[0], sw.bound_box[6])])
arm = bpy.data.objects["RArm_Mesh"]
print("ARM mats", [m.name if m else None for m in arm.data.materials], "vgroups", [g.name for g in arm.vertex_groups])
cnt = Counter()
for v in arm.data.vertices:
    if v.groups:
        g = max(v.groups, key=lambda x: x.weight)
        cnt[arm.vertex_groups[g.group].name] += 1
print("ARM dominant groups", dict(cnt))
rig = bpy.data.objects["RArm_Rig"]
for n in ("UpperArm.R", "Forearm.R", "Hand.R", "IK_Hand.R", "IK_ElbowPole.R", "Katana_Socket.R", "MCH_WristAim.R", "Shoulder_Root.R"):
    b = rig.data.bones.get(n)
    print("BONE", n, b and (tuple(round(x, 4) for x in b.head_local), tuple(round(x, 4) for x in b.tail_local), b.parent.name if b.parent else None))
print("custom props rig", {k: rig[k] for k in rig.keys() if not k.startswith("_")})
print("sword props", {k: sw[k] for k in sw.keys() if not k.startswith("_")})
for t in bpy.data.texts:
    print("TEXT", t.name, len(t.as_string()))
for ob in bpy.data.objects:
    if ob.animation_data:
        for d in ob.animation_data.drivers:
            pass
print("drivers", {ob.name: len(ob.animation_data.drivers) for ob in bpy.data.objects if ob.animation_data})
print("drivers rig data", len(rig.data.animation_data.drivers) if rig.data.animation_data else 0)
print("dirty", bpy.data.is_dirty)
