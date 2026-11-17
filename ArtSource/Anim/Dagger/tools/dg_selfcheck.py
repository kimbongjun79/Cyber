"""Self-penetration of the mirrored left arm during the throw, against the right arm's approved baseline (read-only).
Mesh pairs (6 game meshes -> 15 pairs between different meshes): triangle intersections (BVH overlap).  Baseline = the maximum count of the
same pair on the RIGHT arm over every whole frame of the 16 approved actions (Combo3 x3 + moves6 v05 x13) in this file; parts that touch
by design (elbow collar / upper arm etc.) show up there.  A throw sample is flagged when a pair has more intersections than its baseline max.
Also: the dagger against the left forearm / upper arm / elbow / wrist (the hand and fingers hold it: see dg_check grip).
  blender -b --factory-startup --disable-autoexec Dagger_Throw_v01.blend --python dg_selfcheck.py -- OUT.json"""
import sys, os, json, math, itertools
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from dg_common import fset, pin_right

OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
scn = bpy.context.scene
R = bpy.data.objects["RArm_Rig"]; L = bpy.data.objects["LArm_Rig"]; D = bpy.data.objects["Dagger_v01"]
PARTS = ["Elbow", "Fingers", "Forearm", "Hand", "UpperArm", "Wrist"]


def bvh(o):
    dg = bpy.context.evaluated_depsgraph_get(); oe = o.evaluated_get(dg); me = oe.to_mesh(); me.calc_loop_triangles()
    mw = o.matrix_world
    co = [tuple(mw @ v.co) for v in me.vertices]; tr = [tuple(t.vertices) for t in me.loop_triangles]
    oe.to_mesh_clear(); return BVHTree.FromPolygons(co, tr, all_triangles=True)


def pair_counts(prefix):
    T = {p: bvh(bpy.data.objects[prefix + p]) for p in PARTS}
    return {"%s|%s" % (a, b): len(T[a].overlap(T[b])) for a, b in itertools.combinations(PARTS, 2)}, T


base = {}; base_where = {}
acts = [a for a in bpy.data.actions if (a.name.startswith("Katana_") or a.name.startswith("Combo3_")) and not a.name.endswith(("_CamFX", "_BodyFX", "_CyberFX"))]
for a in acts:
    R.animation_data.action = a; R.animation_data.action_slot = a.slots[0]
    for f in range(int(a.frame_range[0]), int(a.frame_range[1]) + 1):
        scn.frame_set(f)
        c, _ = pair_counts("CA8_")
        for k, v in c.items():
            if v > base.get(k, -1):
                base[k] = v; base_where[k] = (a.name, f)
print("BASELINE", json.dumps(base), flush=True)
L.animation_data.action = bpy.data.actions["Dagger_Throw_L"]
pin_right(scn, "Combo3_Attack3", 0.0)
F_END = L.animation_data.action.frame_range[1]; F_REL = L.animation_data.action["DG_release_frame"]
rows = []; flagged = []; dag = []
for i in range(int(round(F_END * 4)) + 1):
    f = i / 4.0; fset(scn, f)
    c, T = pair_counts("LA8_")
    over = {k: v for k, v in c.items() if v > base.get(k, 0)}
    if over:
        flagged.append({"f": f, "over": over})
    if f < F_REL:
        db = bvh(D)
        dag.append({"f": f, **{p: len(db.overlap(T[p])) for p in ("Forearm", "UpperArm", "Elbow", "Wrist")}})
    rows.append({"f": f, "pairs": c})
res = {"baseline_max_right_16_actions": base, "baseline_where": base_where, "throw_max": {k: max(r["pairs"][k] for r in rows) for k in base},
       "flagged_samples": flagged, "dagger_vs_arm": dag, "dagger_vs_arm_total": sum(sum(v for k, v in d.items() if k != "f") for d in dag), "samples": len(rows)}
json.dump(res, open(OUT, "w"), indent=1)
print("SELF", json.dumps({k: res[k] for k in ("throw_max", "dagger_vs_arm_total", "samples")}), "flagged", len(flagged))
