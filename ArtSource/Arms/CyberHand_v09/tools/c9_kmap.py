"""v09 katana proximity map (read-only; nothing is saved): minimum katana distance (mm) of grid points (azimuth 10 deg x y 10 mm x radius) carried
by Mech_SleeveA / B / C (forearm frame) and Hand.R (hand frame) over Combo3 x3 (0.5-frame steps) and every other moves6 v05 sample (katana from
evidence/m6_samples.json), plus the slide / turn of B, C and the hand relative to A per sample ("stat").  Used to shape the wrist section and the
open side of the wrist rings.
  blender -b --factory-startup --disable-autoexec CyberHand_v08b/CyberArm_v08b.blend --python tools/c9_kmap.py -- evidence/kmap_v09.json"""
import bpy, sys, json, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
OUT = sys.argv[sys.argv.index("--") + 1]
S = json.load(open("C:/dev/Cyber/ArtSource/Arms/CyberHand_v09/evidence/m6_samples.json"))
with bpy.data.libraries.load(S["file"], link=False) as (src, dst):
    dst.actions = [a for a in S["actions"] if a not in bpy.data.actions]
scn = bpy.context.scene; rig = bpy.data.objects["RArm_Rig"]; RB = rig.data.bones; PB = rig.pose.bones; kat = bpy.data.objects["Katana_Cyber_v01"]
me = kat.data; V = [v.co.copy() for v in me.vertices]; T = [tuple(p.vertices) for p in me.polygons]
bvh = BVHTree.FromPolygons(V, T)
TFA = RB["Forearm.R"].matrix_local; TH = RB["Hand.R"].matrix_local
def azv(a, r):
    a = math.radians(a); return np.array([-math.sin(a) * r, 0.0, -math.cos(a) * r])
azs = list(range(0, 360, 10))
SETS = {"A": ("Mech_SleeveA", TFA, [(a, y, r) for a in azs for y in range(30, 211, 10) for r in (26, 30, 34, 38, 42)]),
        "C": ("Mech_SleeveC", TFA, [(a, y, r) for a in azs for y in range(90, 251, 10) for r in (20, 24, 28, 32, 36)]),
        "B": ("Mech_SleeveB", TFA, [(a, y, r) for a in azs for y in range(90, 211, 10) for r in (20, 24, 28, 32)]),
        "H": ("Hand.R", TH, [(a, y, r) for a in azs for y in range(-5, 31, 5) for r in (20, 26, 32)])}
STAT = []
PTS = {k: [M @ Vector(((np.array([0, y, 0]) + azv(a, r)) * 0.001).tolist()) for a, y, r in L] for k, (bn, M, L) in SETS.items()}
D = {k: np.full(len(L), 1e3) for k, (bn, M, L) in SETS.items()}
WH = {k: [""] * len(L) for k, (bn, M, L) in SETS.items()}
def setact(o, a):
    o.animation_data.action = a
    if a: o.animation_data.action_slot = a.slots[0]
samples = []
for an, n in (("Combo3_Attack3", 45), ("Combo3_Recover_After1", 12), ("Combo3_Recover_After2", 12)):
    for i in range(2 * n + 1):
        samples.append((an, i / 2.0, None))
for an, rows in S["actions"].items():
    for j, r in enumerate(rows):
        if j % 2 == 0:
            samples.append((an, r["f"], r["K"]))
for an, f, K in samples:
    setact(rig, bpy.data.actions[an]); scn.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
    Rw = rig.matrix_world
    Kw = kat.matrix_world if K is None else Rw @ Matrix(K)
    Ki = Kw.inverted()
    for k, (bn, M, L) in SETS.items():
        W = Ki @ Rw @ PB[bn].matrix @ RB[bn].matrix_local.inverted()
        d = D[k]
        for i, p in enumerate(PTS[k]):
            q = bvh.find_nearest(W @ p, 0.04)
            if q[0] is not None:
                x = q[3] * 1000
                if x < d[i]:
                    d[i] = x; WH[k][i] = "%s@%g" % (an, f)
    FW = {b: PB[b].matrix @ RB[b].matrix_local.inverted() @ TFA for b in ("Mech_SleeveA", "Mech_SleeveB", "Mech_SleeveC", "Hand.R")}
    row = [an, f]
    for b in ("Mech_SleeveB", "Mech_SleeveC", "Hand.R"):
        R_ = FW["Mech_SleeveA"].inverted() @ FW[b]
        t = R_.translation * 1000; x = R_.to_3x3() @ Vector((1, 0, 0))
        row += [round(t.y, 2), round(math.degrees(math.atan2(x.z, x.x)), 2)]
    STAT.append(row)
out = {k: [[a, y, r, round(float(x), 1), w] for (a, y, r), x, w in zip(SETS[k][2], D[k], WH[k])] for k in SETS}
out["samples"] = len(samples); out["stat"] = STAT
json.dump(out, open(OUT, "w"))
print("KMAP2 done", len(samples))
