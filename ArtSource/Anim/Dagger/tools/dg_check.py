"""Checks of Dagger_Throw_L (read-only, nothing saved).
  blender -b --factory-startup --disable-autoexec Dagger_Throw_v01.blend --python dg_check.py -- OUT.json [STEP] [extra]
1. every STEP (0.25) frame of the clip, against the right arm held on: Combo3_Attack3 f0 (idle), Katana_GuardHold f0 / f10 / f20 (guard loop):
   - triangle intersections (BVH overlap) left arm + dagger  x  katana + right arm meshes            -> must be 0
   - minimum distance (left vertices near the right side, exact closest point on the right surfaces) and samples closer than 0.01 m
   - camera: distance from the CAM_FP_Anim origin to the left arm / dagger surfaces (near clip 0.01 m)
2. grip (dagger held, grab..release): hand + finger vertices inside the dagger (ray parity), deepest penetration, contact area of the hand /
   finger faces whose centre is within 1 mm / 3 mm of the dagger surface
3. joints: wrist flex / deviation vs the Hand.L limit, forearm twist vs +-80, elbow angle vs the IK limit, IK reach / turn gaps
4. (extra) coarse sweep: every whole frame of the throw against every 2nd frame of all 16 right-arm actions: intersections only."""
import sys, os, json, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from dg_common import pin_right, set_right, fset, ACTION

a = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(a[0]); STEP = float(a[1]) if len(a) > 1 else 0.25; EXTRA = len(a) > 2 and a[2] == "extra"
scn = bpy.context.scene
L = bpy.data.objects["LArm_Rig"]; D = bpy.data.objects["Dagger_v01"]; K = bpy.data.objects["Katana_Cyber_v01"]
cam = bpy.data.objects["CAM_FP_Anim"]
act = L.animation_data.action
F_END = act.frame_range[1]; F_GRAB = act["DG_grab_frame"]; F_REL = act["DG_release_frame"]
LMESH = [o for o in bpy.data.collections["LA_LeftArm"].objects if o.type == "MESH"]
RMESH = [o for o in bpy.data.collections["CA_CyberArm"].objects if o.type == "MESH"]
HANDM = [bpy.data.objects["LA8_Hand"], bpy.data.objects["LA8_Fingers"]]


def world_mesh(o):
    dg = bpy.context.evaluated_depsgraph_get(); oe = o.evaluated_get(dg); me = oe.to_mesh(); me.calc_loop_triangles()
    mw = o.matrix_world
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    co = co @ np.array(mw.to_3x3()).T.astype(np.float32) + np.array(mw.translation, np.float32)
    tr = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", tr); tr = tr.reshape(-1, 3)
    oe.to_mesh_clear()
    return co, tr


def bvh(parts):
    cos, trs, off, lab = [], [], 0, []
    for nm, (co, tr) in parts:
        cos.append(co); trs.append(tr + off); off += len(co); lab += [nm] * len(tr)
    co = np.concatenate(cos); tr = np.concatenate(trs)
    return BVHTree.FromPolygons([tuple(map(float, p)) for p in co], [tuple(map(int, t)) for t in tr], all_triangles=True, epsilon=0.0), co, lab


def left_parts(f):
    parts = [(o.name, world_mesh(o)) for o in LMESH]
    if D.constraints["DG_in_hand"].influence > 0.5 or (f >= F_REL):
        parts.append(("Dagger", world_mesh(D)))
    return parts


def right_parts():
    return [(o.name, world_mesh(o)) for o in RMESH] + [("Katana", world_mesh(K))]


def min_dist(lco, rb, rbox, margin=0.03):
    lo = rbox[0] - margin; hi = rbox[1] + margin
    sel = np.all((lco > lo) & (lco < hi), axis=1)
    best = (9.0, None)
    for p in lco[sel]:
        hit = rb.find_nearest(Vector(p.tolist()))
        if hit[0] is not None and hit[3] < best[0]:
            best = (hit[3], [round(float(x), 4) for x in p])
    return best, int(sel.sum())


res = {"file": bpy.data.filepath, "step": STEP, "clip": {"frames": [0, F_END], "grab": F_GRAB, "release": F_REL}, "poses": {}}
frames = [i * STEP for i in range(int(round(F_END / STEP)) + 1)]
for pose, (an, f0) in (("idle_Attack3_f0", ("Combo3_Attack3", 0.0)), ("guard_GuardHold_f0", ("Katana_GuardHold", 0.0)),
                       ("guard_GuardHold_f10", ("Katana_GuardHold", 10.0)), ("guard_GuardHold_f20", ("Katana_GuardHold", 20.0)),
                       ("guard_GuardHold_live", ("Katana_GuardHold", None))):
    live = f0 is None
    if live:                                      # GuardHold plays from its f0 together with the throw (own FX layers)
        set_right(an, fx=True)
    else:
        pin_right(scn, an, f0)
    fset(scn, 0)
    rp = right_parts(); rb, rco, rlab = bvh(rp)
    rbox = (rco.min(0), rco.max(0))
    rows = []; inter_total = 0; near = 0; worst = (9.0, None, None); camd = (9.0, None)
    for f in frames:
        fset(scn, f)
        if live:
            rb, rco, rlab = bvh(right_parts()); rbox = (rco.min(0), rco.max(0))
        lp = left_parts(f); lb, lco, llab = bvh(lp)
        pairs = lb.overlap(rb)
        (d, p), nsel = min_dist(lco, rb, rbox)
        cpos = cam.matrix_world.translation
        hit = lb.find_nearest(cpos); cd = hit[3] if hit[0] is not None else 9.0
        if d < 0.01:
            near += 1
        if d < worst[0]:
            worst = (d, f, p)
        if cd < camd[0]:
            camd = (cd, f)
        inter_total += len(pairs)
        rows.append({"f": f, "intersections": len(pairs), "pairs_sample": sorted({(llab[i], rlab[j]) for i, j in pairs})[:6],
                     "min_dist_mm": round(d * 1000, 2), "camera_dist_mm": round(cd * 1000, 1)})
    res["poses"][pose] = {"intersections_total": inter_total, "samples": len(frames), "samples_closer_than_10mm": near,
                          "min_dist_mm": round(worst[0] * 1000, 2), "min_dist_frame": worst[1], "min_dist_point": worst[2],
                          "camera_min_dist_mm": round(camd[0] * 1000, 1), "camera_min_frame": camd[1], "rows": rows}
    print("POSE", pose, json.dumps({k: v for k, v in res["poses"][pose].items() if k != "rows"}), flush=True)

# ---------------------------------------------------------------- grip
pin_right(scn, "Combo3_Attack3", 0.0)
grip = []
f = 0.0                                               # from the reach (fingers closing on the sheathed dagger) to the release
while f <= F_REL + 1e-6:
    fset(scn, f)
    dco, dtr = world_mesh(D)
    db = BVHTree.FromPolygons([tuple(map(float, p)) for p in dco], [tuple(map(int, t)) for t in dtr], all_triangles=True)
    dmin, dmax = dco.min(0) - 0.01, dco.max(0) + 0.01
    inside = 0; deepest = 0.0; a1 = a3 = 0.0; by = {}
    DIRS = [Vector((1, 0.0137, 0.0071)).normalized(), Vector((0.011, 1, 0.023)).normalized(), Vector((0.017, 0.009, 1)).normalized()]

    def parity(p, d):
        n = 0; q = p.copy()
        for _ in range(60):
            h = db.ray_cast(q, d)
            if h[0] is None:
                break
            n += 1; q = h[0] + d * 1e-6
        return n % 2
    for o in HANDM:
        co, tr = world_mesh(o)
        sel = np.where(np.all((co > dmin) & (co < dmax), axis=1))[0]
        for i in sel:                                 # inside = odd ray parity in at least 2 of 3 directions
            p = Vector(co[i].tolist())
            if sum(parity(p, d) for d in DIRS) >= 2:
                loc, nrm, idx, dd = db.find_nearest(p)
                inside += 1; deepest = max(deepest, dd); by[o.name] = by.get(o.name, 0) + 1
        # contact area: triangles of the hand whose centroid is within 1 / 3 mm of the dagger
        cen = co[tr].mean(1); sel = np.where(np.all((cen > dmin) & (cen < dmax), axis=1))[0]
        for t in sel:
            loc, nrm, idx, dd = db.find_nearest(Vector(cen[t].tolist()))
            if loc is None:
                continue
            ar = float(0.5 * np.linalg.norm(np.cross(co[tr[t][1]] - co[tr[t][0]], co[tr[t][2]] - co[tr[t][0]])))
            if dd <= 0.001:
                a1 += ar
            if dd <= 0.003:
                a3 += ar
    grip.append({"f": round(f, 2), "hand_verts_inside_dagger": inside, "inside_by_object": by, "deepest_mm": round(deepest * 1000, 2),
                 "contact_1mm_mm2": round(a1 * 1e6, 1), "contact_3mm_mm2": round(a3 * 1e6, 1)})
    print("GRIP", grip[-1], flush=True)
    f += STEP
res["grip"] = grip

# ---------------------------------------------------------------- joints
LIM = {"flex": (-60, 70), "dev": (-35, 20), "twist": (-80, 80)}
jr = []
f = 0.0


def local_euler(child, parent):
    m = (L.pose.bones[parent].matrix.inverted() @ L.pose.bones[child].matrix).to_3x3()
    rest = (L.data.bones[parent].matrix_local.inverted() @ L.data.bones[child].matrix_local).to_3x3()
    return (rest.inverted() @ m).to_euler("XYZ")


hl = L.pose.bones["Hand.L"].constraints
lim = next(c for c in hl if c.type == "LIMIT_ROTATION")
res["limits_from_rig"] = {"Hand.L_x_deg": [math.degrees(lim.min_x), math.degrees(lim.max_x)], "Hand.L_z_deg": [math.degrees(lim.min_z), math.degrees(lim.max_z)]}
fa = L.pose.bones["Forearm.L"]
res["limits_from_rig"]["Forearm.L_ik_x_deg"] = [math.degrees(fa.ik_min_x), math.degrees(fa.ik_max_x)] if fa.use_ik_limit_x else None
while f <= F_END + 1e-6:
    fset(scn, f)
    he = local_euler("Hand.L", "ForearmTwist_Wrist.L"); tw = local_euler("ForearmTwist_Wrist.L", "Forearm.L")
    sh = L.pose.bones["UpperArm.L"].head; el = L.pose.bones["Forearm.L"].head; wr = L.pose.bones["Hand.L"].head
    ea = math.degrees(math.pi - (el - sh).angle(wr - el))
    jr.append({"f": round(f, 2), "flex": math.degrees(he.x), "dev": math.degrees(he.z), "twist": math.degrees(tw.y), "elbow": ea,
               "reach_gap_mm": L["IK reach gap (mm)"], "turn_gap_deg": L["IK turn gap (deg)"]})
    f += STEP
res["joints"] = {"rows": jr,
                 "flex_range": [min(r["flex"] for r in jr), max(r["flex"] for r in jr)],
                 "dev_range": [min(r["dev"] for r in jr), max(r["dev"] for r in jr)],
                 "twist_range": [min(r["twist"] for r in jr), max(r["twist"] for r in jr)],
                 "elbow_range": [min(r["elbow"] for r in jr), max(r["elbow"] for r in jr)],
                 "max_reach_gap_mm": max(r["reach_gap_mm"] for r in jr), "max_turn_gap_deg": max(r["turn_gap_deg"] for r in jr),
                 "samples_at_or_over_wrist_limit": sum(1 for r in jr if r["flex"] <= LIM["flex"][0] + 0.05 or r["flex"] >= LIM["flex"][1] - 0.05
                                                       or r["dev"] <= LIM["dev"][0] + 0.05 or r["dev"] >= LIM["dev"][1] - 0.05),
                 "samples_at_twist_limit": sum(1 for r in jr if abs(r["twist"]) >= 79.95)}
print("JOINTS", json.dumps({k: v for k, v in res["joints"].items() if k != "rows"}), flush=True)

# ---------------------------------------------------------------- extra: all right actions
if EXTRA:
    ex = {}
    names = [x.name for x in bpy.data.actions if (x.name.startswith("Katana_") or x.name.startswith("Combo3_")) and not any(x.name.endswith(s) for s in ("_CamFX", "_BodyFX", "_CyberFX"))]
    for an in names:
        A = bpy.data.actions[an]; n_int = 0; first = None
        for rf in range(int(A.frame_range[0]), int(A.frame_range[1]) + 1, 2):
            pin_right(scn, an, float(rf)); fset(scn, 0)
            rb = bvh(right_parts())[0]                 # the right side is static while the throw plays (pinned frame)
            for f in range(0, int(F_END) + 1):
                fset(scn, f)
                k = len(bvh(left_parts(f))[0].overlap(rb))   # the left arm hangs under the same (pinned) FX_Body
                if k:
                    n_int += k; first = first or (rf, f)
        ex[an] = {"intersections": n_int, "first_hit_rightframe_throwframe": first}
        print("EXTRA", an, ex[an], flush=True)
    res["extra_all_right_actions"] = ex
json.dump(res, open(OUT, "w"), indent=1, default=float)
print("DG_CHECK_DONE")
