"""How much of the telescoping stretch gaps is crossed by parts (read-only).  For each 0.25-frame sample of the three Combo3 actions, in the
middle plane of gap A-B (between A y 91 and B y 93 of the rest frame, carried by the posed segments) and of gap B-C, 72 rays go out
radially from 13 mm (outside the v06 and v07 cores) to 45 mm (outer shells included); a ray that meets any game-mesh face counts as covered.  coverage = covered / 72.
  blender -b --factory-startup --disable-autoexec <CyberArm_v0X.blend> --python tools/c8b_gapfill.py -- OUT.json"""
import bpy, sys, json, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["RArm_Rig"]; RB = rig.data.bones; PB = rig.pose.bones; scn = bpy.context.scene
MESH = [o for o in bpy.data.objects if o.type == "MESH" and o.name.split("_")[0] in ("CA3", "CA4", "CA5", "CA6", "CA7", "CA8") and "High" not in o.name and o.users_collection]
TFA = RB["Forearm.R"].matrix_local


def W(b):
    return rig.matrix_world @ PB[b].matrix @ RB[b].matrix_local.inverted()


res = {"file": bpy.data.filepath, "actions": {}}
for an in ("Combo3_Attack3", "Combo3_Recover_After1", "Combo3_Recover_After2"):
    a = bpy.data.actions[an]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]; f0, f1 = a.frame_range; rows = []
    for i in range(int(round((f1 - f0) * 4)) + 1):
        f = f0 + i / 4.0; scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
        dg = bpy.context.evaluated_depsgraph_get(); V, T = [], []
        for o in MESH:
            oe = o.evaluated_get(dg); me = oe.to_mesh(); me.calc_loop_triangles(); off = len(V)
            V += [o.matrix_world @ v.co for v in me.vertices]; T += [tuple(off + k for k in t.vertices) for t in me.loop_triangles]; oe.to_mesh_clear()
        bvh = BVHTree.FromPolygons(V, T, all_triangles=True); r = {"f": round(f, 2), "stretch": round(rig.get("ARM_STRETCH", 1.0), 4)}
        for g, (sa, ya, sb, yb) in (("AB", ("Mech_SleeveA", 0.091, "Mech_SleeveB", 0.093)), ("BC", ("Mech_SleeveB", 0.151, "Mech_SleeveC", 0.153))):
            pa = W(sa) @ (TFA @ Vector((0, ya, 0))); pb = W(sb) @ (TFA @ Vector((0, yb, 0))); c = 0.5 * (pa + pb)
            ax = (W(sa).to_3x3() @ (TFA.to_3x3() @ Vector((0, 1, 0)))).normalized(); u = ax.orthogonal().normalized(); v = ax.cross(u)
            hit = 0
            for k in range(72):
                t = 2 * math.pi * k / 72; d = (math.cos(t) * u + math.sin(t) * v); o = c + d * 0.013
                h = bvh.ray_cast(o, d, 0.032)
                hit += h[0] is not None
            r["gap_" + g + "_mm"] = round((pb - pa).length * 1000, 1); r["cover_" + g] = round(hit / 72, 3)
        rows.append(r)
    res["actions"][an] = rows
    big = [x for x in rows if x["gap_AB_mm"] > 10]
    res.setdefault("summary", {})[an] = {"samples_gap_over_10mm": len(big),
                                         "cover_AB_when_gap_over_10mm": [min((x["cover_AB"] for x in big), default=None), max((x["cover_AB"] for x in big), default=None)],
                                         "cover_BC_when_gap_over_10mm": [min((x["cover_BC"] for x in big), default=None), max((x["cover_BC"] for x in big), default=None)],
                                         "max_gap_row": max(rows, key=lambda x: x["gap_AB_mm"])}
    print("C7GAP", an, json.dumps(res["summary"][an]), flush=True)
json.dump(res, open(OUT, "w"), indent=0)
