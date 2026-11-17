"""Grip fit search (read-only): hand/finger penetration into the dagger and contact area for grip dial values and dagger offsets in the fist.
Inside test = ray parity in 3 directions, majority.  Offsets are Dagger_Grip.L pose location (bone axes = dagger axes: X blade-flat normal,
Y blade, Z edge / finger-groove axis).
  blender -b ... work/Dagger_Throw_try.blend --python dg_grip_fit.py -- OUT.json FRAME"""
import sys, os, json, itertools
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from dg_common import fset, pin_right

a = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(a[0]); FR = float(a[1])
scn = bpy.context.scene
L = bpy.data.objects["LArm_Rig"]; D = bpy.data.objects["Dagger_v01"]
pin_right(scn, "Combo3_Attack3", 0.0)
act = L.animation_data.action
gfc = next(fc for ly in act.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves if "GRIP CLOSE" in fc.data_path)
HANDM = [bpy.data.objects["LA8_Hand"], bpy.data.objects["LA8_Fingers"]]
DIRS = [Vector((1, 0.0137, 0.0071)).normalized(), Vector((0.011, 1, 0.023)).normalized(), Vector((0.017, 0.009, 1)).normalized()]


def mesh(o):
    dg = bpy.context.evaluated_depsgraph_get(); oe = o.evaluated_get(dg); me = oe.to_mesh(); me.calc_loop_triangles()
    co = np.array([list(o.matrix_world @ v.co) for v in me.vertices]); tr = np.array([list(t.vertices) for t in me.loop_triangles])
    lab = [o.name] * len(co)
    oe.to_mesh_clear(); return co, tr, lab


def parity(db, p, d):
    n = 0; q = p.copy()
    for _ in range(60):
        h = db.ray_cast(q, d)
        if h[0] is None:
            break
        n += 1; q = h[0] + d * 1e-6
    return n % 2


def evaluate():
    bpy.context.view_layer.update()
    dco, dtr, _ = mesh(D)
    db = BVHTree.FromPolygons([tuple(p) for p in dco], [tuple(t) for t in dtr], all_triangles=True)
    lo, hi = dco.min(0) - 0.005, dco.max(0) + 0.005
    ins = 0; deep = 0.0; a1 = a3 = 0.0; where = {}
    for o in HANDM:
        co, tr, lab = mesh(o)
        sel = np.where(np.all((co > lo) & (co < hi), axis=1))[0]
        for i in sel:
            p = Vector(co[i]); 
            if sum(parity(db, p, d) for d in DIRS) >= 2:
                loc, nrm, idx, dd = db.find_nearest(p); ins += 1; deep = max(deep, dd)
                y = "%s y%.2f" % (o.name[4:], (D.matrix_world.inverted() @ p).y); where[y] = where.get(y, 0) + 1
        cen = co[tr].mean(1); s2 = np.where(np.all((cen > lo) & (cen < hi), axis=1))[0]
        for t in s2:
            loc, nrm, idx, dd = db.find_nearest(Vector(cen[t]))
            ar = 0.5 * np.linalg.norm(np.cross(co[tr[t][1]] - co[tr[t][0]], co[tr[t][2]] - co[tr[t][0]]))
            a1 += ar * (dd <= 0.001); a3 += ar * (dd <= 0.003)
    return {"inside": ins, "deepest_mm": round(deep * 1000, 2), "c1_mm2": round(float(a1) * 1e6, 1), "c3_mm2": round(float(a3) * 1e6, 1),
            "inside_by_dagger_y": dict(sorted(where.items()))}


fset(scn, FR)
GB = L.pose.bones["Dagger_Grip.L"]
rows = []
base = list(gfc.keyframe_points)
GRID = json.loads(a[2]) if len(a) > 2 else None
dials = GRID["dials"] if GRID else [1.0, 0.95, 0.9, 0.85, 0.8, 0.75, 0.7]
offs = [tuple(x) for x in GRID["offs"]] if GRID else [(0, 0, 0)] + [(dx, 0, dz) for dx in (-0.003, 0.0, 0.003) for dz in (-0.004, -0.002, 0.002, 0.004)]
for dial in dials:
    L.animation_data.action = None
    L.constraints["GRIP CLOSE  0=open  1=sword grasp"].eval_time = dial
    for o in offs:
        GB.location = o
        r = evaluate(); r.update(dial=dial, off_mm=[round(x * 1000, 1) for x in o]); rows.append(r)
        print("FIT", json.dumps(r), flush=True)
    GB.location = (0, 0, 0)
json.dump(rows, open(OUT, "w"), indent=1)
