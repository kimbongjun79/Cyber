"""CyberArm v03 build: the arm is made only of rigid machine parts, one part = one bone (weight 1.0); no rubber skin.
Parts come from VARCO 3D GLBs (generated without texture) placed by axis mapping + box scaling into each bone frame (no wrapping /
bending), plus exact procedural hardware (axle pins on the real joint pivots, telescoping core tubes, collars, pistons, ball joint).

  blender -b --factory-startup --disable-autoexec ../CyberHand_build/CyberArm_v01.blend --python tools/c9_build.py -- OUT.blend

Steps: 0 remove the v01 arm meshes   1 place parts (high = scaled GLB, low = decimated copy)   2 katana clearance fit (palmar squeeze,
then radial shrink, 0.25-frame poses of the three actions)   3 non-adjacent part clearance (shrink both)   4 procedural hardware   5 layers
(chrome / dark chrome / gunmetal by openness)   6 objects, vertex groups, materials, UV atlas   -> evidence/build_log_v09.json"""
import bpy, bmesh, sys, os, json, math, glob, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(args[0])
IDEA = int(os.environ.get("C9_IDEA", "9"))           # v09 final = 9 (idea 3 "drive modules" as confirmed in the GPT concept); 1-3 = idea stage
PREVIEW = bool(os.environ.get("C9_PREVIEW"))        # look development: stop after the parts (no clearance rounds), log katana distances
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
scn = bpy.context.scene
rig = bpy.data.objects["RArm_Rig"]; KAT = bpy.data.objects["Katana_Cyber_v01"]; SKIN0 = bpy.data.objects["RArm_Mesh"]
RB = rig.data.bones
MM = 0.001
CHAINS = ("Index", "Middle", "Ring", "Pinky")
LOG = {"out": OUT, "parts": {}, "joints": [], "fit": {}, "notes": [], "sources": {}}
T0 = time.time()


def say(*a):
    print("C3B %6.1fs" % (time.time() - T0), *a, flush=True)


# ------------------------------------------------------------------ 0. clear the v01 arm meshes
CA = bpy.data.collections["CA_CyberArm"]
for o in list(CA.objects):
    if o.type == "MESH":
        bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.users == 0:
        bpy.data.meshes.remove(m)
HC = bpy.data.collections.new("CA8_High"); scn.collection.children.link(HC)


def assign(an):
    a = bpy.data.actions[an]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    for ob, suf in (("FX_CamShake", "_CamFX"), ("FX_Body", "_BodyFX"), ("FX_Cyber", "_CyberFX")):
        fa = bpy.data.actions.get(an + suf)
        if fa and ob in bpy.data.objects:
            bpy.data.objects[ob].animation_data.action = fa; bpy.data.objects[ob].animation_data.action_slot = fa.slots[0]
    if bpy.data.actions.get(an + "_CyberFX") is None:            # moves6 actions: no FX layer, glow / vent at rest
        fx = bpy.data.objects["FX_Cyber"]; fx.animation_data.action = None
        for k in ("CF_Glow", "CF_VentOpen"):
            if k in fx.keys():
                fx[k] = 0.0


# v08: the moves6 v05 arm actions are appended (same RArm_Rig bone names) so the clearance fit, the coupling ranges, the checks, renders and
# the baked FBX cover them; the katana of every moves6 sample (hand / scabbard socket) comes from evidence/m6_samples.json (tools/c9_m6_sample.py)
M6S = json.load(open(os.path.join(ROOT, "evidence", os.environ.get("C9_M6", "m6_samples.json"))))   # every moves6 v05 action (C9_M6: subset for look dev)
with bpy.data.libraries.load(M6S["file"], link=False) as (src_, dst_):         # v08b: + their _CamFX / _BodyFX layers (game-camera renders)
    dst_.actions = [a for an in M6S["actions"] for a in (an, an + "_CamFX", an + "_BodyFX") if a in src_.actions and a not in bpy.data.actions]
for a_ in bpy.data.actions:
    if a_.name in M6S["actions"] or a_.name[:-6] in M6S["actions"] or a_.name[:-7] in M6S["actions"]:
        a_.use_fake_user = True
LOG["moves6"] = {"file": M6S["file"], "actions": {an: [r[0]["f"], r[-1]["f"]] for an, r in M6S["actions"].items()}}


# rest skin extents per dominant bone (bone-local mm)
me0 = SKIN0.data; vgn = {g.index: g.name for g in SKIN0.vertex_groups}; dom = {}
for v in me0.vertices:
    if v.groups:
        g = max(v.groups, key=lambda g: g.weight); dom.setdefault(vgn[g.group], []).append(v.co.copy())
SKB = {}
for n, pts in dom.items():
    if n in RB:
        Mi = RB[n].matrix_local.inverted(); P = np.array([(Mi @ p)[:] for p in pts]) / MM
        SKB[n] = (P.min(0), P.max(0))


# ------------------------------------------------------------------ mesh helpers
def mesh_arrays(me):
    me.calc_loop_triangles()
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V)
    T = np.empty(len(me.loop_triangles) * 3, dtype=np.int64); me.loop_triangles.foreach_get("vertices", T)
    return V.reshape(-1, 3), T.reshape(-1, 3)


def mk_mesh(name, V, T):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(V, dtype=float).tolist(), [], np.asarray(T, dtype=np.int64).tolist())
    me.update()
    return me


def weld(V, T, d):
    me = mk_mesh("tmp_weld", V, T); bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=d); bm.to_mesh(me); bm.free()
    V2, T2 = mesh_arrays(me); bpy.data.meshes.remove(me); return V2, T2


def decimate(V, T, tgt):
    if len(T) <= tgt:
        return V.copy(), T.copy()
    me = mk_mesh("tmp_dec", V, T); ob = bpy.data.objects.new("tmp_dec", me); scn.collection.objects.link(ob)
    md = ob.modifiers.new("D", "DECIMATE"); md.ratio = tgt / len(T); md.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get(); oe = ob.evaluated_get(dg); m2 = oe.to_mesh(); V2, T2 = mesh_arrays(m2); oe.to_mesh_clear()
    bpy.data.objects.remove(ob, do_unlink=True); bpy.data.meshes.remove(me)
    return V2, T2


GLBC = {}


def load_glb(key):
    if key in GLBC:
        return GLBC[key]
    p = (glob.glob(os.path.join(ROOT, "glb", key + "_from_*.glb")) +               # v04 plates, then the v03 frame parts (read only)
         glob.glob(os.path.join(ROOT, "..", "CyberHand_v04", "glb", key + "_from_*.glb")) +
         glob.glob(os.path.join(ROOT, "..", "CyberHand_v03", "glb", key + "_from_*.glb")))[0]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=p)
    new = [o for o in bpy.data.objects if o not in before]
    V, T = [], []
    for o in new:
        if o.type == "MESH":
            M = np.array(o.matrix_world); va, ta = mesh_arrays(o.data)
            off = sum(len(x) for x in V); V.append(va @ M[:3, :3].T + M[:3, 3]); T.append(ta + off)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    V, T = weld(np.vstack(V), np.vstack(T), 1e-6)
    GLBC[key] = (V, T); LOG["sources"][key] = {"file": os.path.basename(p), "verts": len(V), "tris": len(T)}
    return V, T


def src_rot(long, up):
    long = np.array(long, float); up = np.array(up, float); lat = np.cross(long, up)
    S = np.stack([lat, long, up], 1)
    Tt = np.array([[-1, 0, 0], [0, 1, 0], [0, 0, -1]], float).T
    return Tt @ S.T


def fit_box(V, R, box):
    W = V @ R.T; lo = W.min(0); hi = W.max(0)
    b0 = np.array([b[0] for b in box]); b1 = np.array([b[1] for b in box])
    return b0 + (W - lo) / (hi - lo) * (b1 - b0)


def M_np(M):
    return np.array(M, dtype=float)


PARTS = {}
TGT = {"F1": 1500, "F2": 1200, "F3": 1100, "T1": 1800, "H1": 3000, "H2": 3000, "W1": 3000, "FA": 12500, "E1": 1300, "U1": 4500}


def add_varco(name, key, bone, TF, box, ori, group, tgt, grip=False, mirror_y=False):
    V, T = load_glb(key); U = fit_box(V, src_rot(*ori), box)
    if mirror_y:
        U[:, 1] = -U[:, 1]; T = T[:, ::-1].copy()
    Ul, Tl = decimate(U, T, tgt)
    PARTS[name] = dict(name=name, src=key, bone=bone, TF=M_np(TF), Uh=U, Th=T, Ul=Ul, Tl=Tl, group=group, grip=grip, kind="varco",
                       box=[list(map(float, b)) for b in box], layer=None, sx=1.0, sz=1.0, spalm=1.0)
    return PARTS[name]


def add_proc(name, bone, TF, U, T, group, layer):
    PARTS[name] = dict(name=name, src="procedural", bone=bone, TF=M_np(TF), Uh=U, Th=T, Ul=U.copy(), Tl=T.copy(), group=group, grip=False,
                       kind="proc", box=None, layer=layer, sx=1.0, sz=1.0, spalm=1.0)
    return PARTS[name]


def cur_U(p, hi=False):
    """part coordinates after the fit factors: rs radial scale about the TF Y axis (nested shells), sx / sz scale about the part centre sc
    (links: the TF axis), spalm squeeze of the palmar (z > 0) side, dz slide along z (grip pads)."""
    U = (p["Uh"] if hi else p["Ul"]).copy()
    rs = p.get("rs", 1.0)
    if rs != 1.0:
        U[:, 0] *= rs; U[:, 2] *= rs
    cx, cz = p.get("sc", (0.0, 0.0))
    U[:, 0] = cx + (U[:, 0] - cx) * p["sx"]; U[:, 2] = cz + (U[:, 2] - cz) * p["sz"]
    m = U[:, 2] > 0; U[m, 2] *= p["spalm"]
    U[:, 2] += p.get("dz", 0.0)
    return U


def arm_of(p, hi=False, U=None):
    U = cur_U(p, hi) if U is None else U
    M = p["TF"]; return (U * MM) @ M[:3, :3].T + M[:3, 3]


# ------------------------------------------------------------------ procedural geometry (TF mm coordinates)
def frame_from(p0, p1):
    p0 = np.array(p0, float); p1 = np.array(p1, float); a = p1 - p0; L = np.linalg.norm(a); a /= L
    t = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 0, 1.0])
    u = np.cross(a, t); u /= np.linalg.norm(u); w = np.cross(a, u)
    return p0, a, u, w, L


def cyl(p0, p1, r, seg=16, cap0=True, cap1=True, r1=None, step=8.0):
    """cylinder (mm), split along its length every ~step mm so no triangle is long (contact tests locate hits by triangle)."""
    o, a, u, w, L = frame_from(p0, p1); r1 = r if r1 is None else r1
    ang = np.linspace(0, 2 * np.pi, seg, endpoint=False); nl = max(1, int(math.ceil(L / step)))
    rings = []
    for k in range(nl + 1):
        t = k / nl; rr = r + (r1 - r) * t
        rings.append(o + a * L * t + rr * (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * w))
    V = list(rings); T = []
    for k in range(nl):
        b0, b1 = k * seg, (k + 1) * seg
        for i in range(seg):
            j = (i + 1) % seg; T += [(b0 + i, b0 + j, b1 + j), (b0 + i, b1 + j, b1 + i)]
    n = (nl + 1) * seg
    if cap0:
        V.append(o[None]); T += [(n, (i + 1) % seg, i) for i in range(seg)]; n += 1
    if cap1:
        V.append((o + a * L)[None]); T += [(n, nl * seg + i, nl * seg + (i + 1) % seg) for i in range(seg)]; n += 1
    return np.vstack(V), np.array(T)


def band(y0, y1, r_out, r_in, seg=48, axis_c=(0, 0)):
    """closed annular band around the TF Y axis (collars / rings)."""
    ang = np.linspace(0, 2 * np.pi, seg, endpoint=False); c, s = np.cos(ang), np.sin(ang)
    V = []
    for y, r in ((y0, r_out), (y1, r_out), (y1, r_in), (y0, r_in)):
        V.append(np.stack([axis_c[0] + r * c, np.full(seg, y), axis_c[1] + r * s], 1))
    V = np.vstack(V); T = []
    for k in range(4):
        a0, b0 = k * seg, ((k + 1) % 4) * seg
        for i in range(seg):
            j = (i + 1) % seg; T += [(a0 + i, b0 + i, b0 + j), (a0 + i, b0 + j, a0 + j)]
    return V, np.array(T)


def sphere(c, r, sub=2):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    V = np.array([v.co[:] for v in bm.verts]) + np.array(c); T = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free()
    return V, T


def merge(*parts):
    V, T, off = [], [], 0
    for v, t in parts:
        V.append(v); T.append(t + off); off += len(v)
    return np.vstack(V), np.vstack(T)


# ------------------------------------------------------------------ 1. place the parts
SEL = dict(F1="G_F1_b", F2="G_F2_b", F3="G_F3_b", T1="G_T1_b", H1="G_H1_a", H2="G_H2_a", W1="G_W1_a", FA="G_FA1_b", E1="G_E1_a", U1="G_U1_a")
ORI = {"G_F1_b": ((0, 1, 0), (0, 0, 1)), "G_F2_b": ((0, 1, 0), (0, 0, 1)), "G_F3_b": ((0, 1, 0), (0, 0, 1)), "G_T1_b": ((0, 1, 0), (0, 0, 1)),
       "G_H1_a": ((0, -1, 0), (0, 0, 1)), "G_H2_a": ((0, 1, 0), (0, 0, -1)), "G_W1_a": ((0, 1, 0), (0, 0, 1)), "G_FA1_b": ((0, -1, 0), (0, 0, 1)),
       "G_E1_a": ((1, 0, 0), (0, 0, 1)), "G_U1_a": ((0, -1, 0), (0, 0, 1))}
LOG["selection"] = SEL; LOG["orientation_long_up"] = ORI
WFR = 0.40          # link half width / skin width
EXT = 0.30          # link end past the pivot / link height
JOINTS = []         # (name, parent_bone, child_bone, pivot arm(m), axis arm, R_allow mm, pin half length mm)


def BMx(n):
    return RB[n].matrix_local.copy()


def link_dims(b):
    lo, hi = SKB[b]; return lo, hi, hi[2] - lo[2], hi[0] - lo[0], RB[b].length / MM


for c in CHAINS:
    bn = ["%s_1_MCP.R" % c, "%s_2_PIP.R" % c, "%s_3_DIP.R" % c]
    for i, (b, k) in enumerate(zip(bn, ("F1", "F2", "F3"))):
        lo, hi, h, w, L = link_dims(b)
        y1 = L + EXT * link_dims(bn[i + 1])[2] if i < 2 else max(L + 1.5, hi[1])
        box = ((-WFR * w, WFR * w), (-EXT * h, y1), (lo[2] * 0.97, hi[2]))
        add_varco("%s_%d" % (c, i + 1), SEL[k], b, BMx(b), box, ORI[SEL[k]], "CA8_Fingers", TGT[k], grip=True)
# thumb: base gimbal + metacarpal (T1), MCP link (F1), IP tip (F3)
lo, hi, h2, w2, L2 = link_dims("Thumb_2_MCP.R"); lo3, hi3, h3, w3, L3 = link_dims("Thumb_3_IP.R")
add_varco("Thumb_1", SEL["T1"], "Thumb_1_CMC.R", BMx("Thumb_1_CMC.R"), ((-11.5, 11.5), (-8.0, RB["Thumb_1_CMC.R"].length / MM + EXT * h2), (-10.5, 10.5)),
          ORI[SEL["T1"]], "CA8_Fingers", TGT["T1"], grip=True)
add_varco("Thumb_2", SEL["F1"], "Thumb_2_MCP.R", BMx("Thumb_2_MCP.R"), ((-WFR * w2, WFR * w2), (-EXT * h2, L2 + EXT * h3), (lo[2] * 0.97, hi[2])),
          ORI[SEL["F1"]], "CA8_Fingers", TGT["F1"], grip=True)
add_varco("Thumb_3", SEL["F3"], "Thumb_3_IP.R", BMx("Thumb_3_IP.R"), ((-WFR * w3, WFR * w3), (-EXT * h3, max(L3 + 1.5, hi3[1])), (lo3[2] * 0.97, hi3[2])),
          ORI[SEL["F3"]], "CA8_Fingers", TGT["F3"], grip=True)

# hand chassis (Hand.R frame): dorsal frame H1 (z<0), palm frame H2 (z>0); knuckle hubs of H1 on the MCP pivots
TH = BMx("Hand.R"); THi = TH.inverted()
PM = {c: np.array((THi @ RB["%s_1_MCP.R" % c].head_local)[:]) / MM for c in CHAINS}
xs = [PM[c][0] for c in CHAINS]; ymcp = float(np.mean([PM[c][1] for c in CHAINS])); hlo, hhi = SKB["Hand.R"]
wI = link_dims("Index_1_MCP.R")[3]; wP = link_dims("Pinky_1_MCP.R")[3]
x_lo, x_hi = min(xs) - 0.45 * wP, max(xs) + 0.45 * wI
LOG["hand_mcp_local_mm"] = {c: PM[c].round(1).tolist() for c in CHAINS}
add_varco("Hand_Dorsal", SEL["H1"], "Hand.R", TH, ((x_lo, x_hi), (12.0, ymcp + 5.0), (hlo[2] - 1.0, -2.6)), ORI[SEL["H1"]], "CA8_Hand", TGT["H1"])
add_varco("Hand_Palm", SEL["H2"], "Hand.R", TH, ((min(xs) - 0.35 * wP, max(xs) + 0.2 * wI), (9.0, ymcp - 8.0), (2.6, hhi[2])), ORI[SEL["H2"]], "CA8_Hand",
          TGT["H2"], grip=True)
# wrist: gimbal ring on Mech_SleeveC around the wrist pivot (Hand head), ring axis = Hand Y
add_varco("Wrist_Ring", SEL["W1"], "Mech_SleeveC", TH, ((-28.0, 28.0), (-19.0, -3.0), (-21.0, 21.0)), ORI[SEL["W1"]], "CA8_Wrist", TGT["W1"])
# forearm: v09 builds the tapered plated wrist section, piston / link, motor pod and three-ring wrist module in tools/c9_i9_parts.py (via
# c9_anatomy_parts.py); that file removes the Wrist_Ring above (replaced by the ring module + ball socket)
TFA = BMx("Forearm.R")
R_CORE = 14.0


def seg_cut(U, T, y_lo, y_hi, rc=None):
    """bisect the cage between two planes (2 mm gaps at the cuts, so twisting / telescoping segments never touch) and clear the core space."""
    me = mk_mesh("tmp_seg", U, T); bm = bmesh.new(); bm.from_mesh(me)
    if y_lo > -1e8:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, y_lo, 0), plane_no=(0, 1, 0), clear_inner=True)
    if y_hi < 1e8:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, y_hi, 0), plane_no=(0, 1, 0), clear_outer=True)
    rc = R_CORE if rc is None else rc
    def inner(f):                                   # any vertex, edge midpoint or the centre inside rc (end-cap triangles span the axis)
        pts = [v.co for v in f.verts]; pts += [(pts[i] + pts[(i + 1) % len(pts)]) * 0.5 for i in range(len(pts))] + [f.calc_center_median()]
        return any(math.hypot(p.x, p.z) < rc for p in pts)
    bad = [f for f in bm.faces if inner(f)]
    bmesh.ops.delete(bm, geom=bad, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free(); V2, T2 = mesh_arrays(me); bpy.data.meshes.remove(me)
    return V2, T2


LOG["forearm"] = {"note": "v09: elbow block / rotation band / tapered plated wrist section, top piston + link to the hand, motor pod, three-ring wrist module (c9_i9_parts.py)"}
# upper arm sleeve on Mech_ElbowHubU (does not stretch); its shoulder end opens a gap on ARM_STRETCH (core visible)
TUA = BMx("UpperArm.R")
add_varco("UpperArm", SEL["U1"], "Mech_ElbowHubU", TUA, ((-40.0, 40.0), (100.0, 283.0), (-40.0, 40.0)), ORI[SEL["U1"]], "CA8_UpperArm", TGT["U1"])
R_CORE_U = 19.5
for k_ in (("Uh", "Th"), ("Ul", "Tl")):          # clear the inside for the (stretching) upper-arm core
    PARTS["UpperArm"][k_[0]], PARTS["UpperArm"][k_[1]] = seg_cut(PARTS["UpperArm"][k_[0]], PARTS["UpperArm"][k_[1]], -1e9, 1e9, R_CORE_U)


# elbow axis from the motion (Forearm vs UpperArm, Attack3)
def rel_axis(parent, child, an="Combo3_Attack3", f1=45):
    assign(an); best = (0.0, None)
    for f in range(0, f1 + 1):
        scn.frame_set(f)
        pp = rig.pose.bones[parent].matrix; pc = rig.pose.bones[child].matrix
        rel = (pp.inverted() @ pc).to_3x3().normalized(); rest = (RB[parent].matrix_local.inverted() @ RB[child].matrix_local).to_3x3()
        q = (rest.inverted() @ rel).to_quaternion(); ax, ang = q.to_axis_angle()
        if ang > best[0]:
            best = (ang, ax.copy())
    scn.frame_set(0)
    return best


ang_e, ax_e = rel_axis("UpperArm.R", "Forearm.R")
AXE = (RB["Forearm.R"].matrix_local.to_3x3() @ ax_e).normalized()
PE = RB["Forearm.R"].head_local.copy()
ze = (RB["Forearm.R"].matrix_local.to_3x3() @ Vector((0, 1, 0))); ze = (ze - ze.dot(AXE) * AXE).normalized(); xe = AXE.cross(ze)
TE = Matrix((xe, AXE, ze)).transposed().to_4x4(); TE.translation = PE
LOG["elbow_axis"] = {"deg_max": round(math.degrees(ang_e), 1), "axis_arm": [round(x, 4) for x in AXE]}
DE = 42.0

# ------------------------------------------------------------------ 1b. v04 armor plates on the v03 frame (rigid, one bone each)
PL = dict(LAME="G_A1_a", CAP="G_A2_a", HAND="G_A3_a", EDGE="G_A4_a", CUFF="G_A5_a", SHELL="G_A6_a", COP="G_A7_b", LAMES="G_A8_b")
ORI4 = {}           # GLB (long, up) per plate source, filled from the GLB inspection views (work/glbviews)
exec(open(os.path.join(ROOT, "tools", "c9_orient.py")).read())
TGT.update(LAME=520, CAP=520, PAD=300, HAND=3600, EDGE=700, CUFF=2600, SHELL=1600, COP=1800, LAMES=2600)
LOG["plate_sources"] = PL; LOG["plate_orientation_long_up"] = ORI4


def rot_to(src_long, src_up, dst_long, dst_up):
    def fr(l, u):
        l = np.array(l, float); u = np.array(u, float); return np.stack([np.cross(l, u), l, u], 1)
    return fr(dst_long, dst_up) @ fr(src_long, src_up).T


def rot_x(U, y_p, z_p, ang):
    """rigid tilt about the TF X axis through (y_p, z_p)."""
    c, s = math.cos(ang), math.sin(ang); V = U.copy(); y = U[:, 1] - y_p; z = U[:, 2] - z_p
    V[:, 1] = y_p + c * y - s * z; V[:, 2] = z_p + s * y + c * z; return V


def rot_y(U, ang):
    c, s = math.cos(ang), math.sin(ang); V = U.copy(); V[:, 0] = c * U[:, 0] + s * U[:, 2]; V[:, 2] = -s * U[:, 0] + c * U[:, 2]; return V


def add_plate(name, key, bone, TF, box, group, tgt, dst=((0, 1, 0), (0, 0, -1)), roll=0.0, fit="radial", layer=1):
    V, T = load_glb(key); U = fit_box(V, rot_to(*ORI4[key], *dst), box)
    if roll:
        U = rot_y(U, roll)
    Ul, Tl = decimate(U, T, tgt)
    c = 0.5 * (U.min(0) + U.max(0))
    PARTS[name] = dict(name=name, src=key, bone=bone, TF=M_np(TF), Uh=U, Th=T, Ul=Ul, Tl=Tl, group=group, grip=False, kind="plate", fit=fit,
                       box=[list(map(float, b)) for b in box], layer=layer, sx=1.0, sz=1.0, spalm=1.0, sc=(float(c[0]), float(c[2])), dz=0.0,
                       rs=1.0, roll=round(math.degrees(roll), 1), tilt=0.0)
    return PARTS[name]


def tilt_plate(p, ang, y_p, z_p):
    p["Uh"] = rot_x(p["Uh"], y_p, z_p, ang); p["Ul"] = rot_x(p["Ul"], y_p, z_p, ang); p["tilt"] = round(p["tilt"] + math.degrees(ang), 2)


exec(open(os.path.join(ROOT, "tools", "c9_panels.py")).read())     # procedural panels: slabs, steps, V/U grooves, slots, rivets


def add_panel(name, bone, TF, U, T, FL, group, fit="radial", layer=None, box=None):
    """procedural panel (already in TF mm coordinates); hi = lo (exact geometry, no decimation); FL = per-face layer (1 plate, 2 rivets)."""
    n0 = len(T); U, T, FL = planar_by_label(U, T, np.asarray(FL))
    PANEL_LOG.setdefault(name.split("|")[0], {})["tris_before_after_dissolve"] = [int(n0), int(len(T))]
    c = 0.5 * (U.min(0) + U.max(0))
    if box is None:
        box = [[float(U[:, i].min()), float(U[:, i].max())] for i in range(3)]
    PARTS[name] = dict(name=name, src="procedural panel", bone=bone, TF=M_np(TF), Uh=U, Th=T, Ul=U.copy(), Tl=T.copy(), group=group, grip=False,
                       kind="plate", fit=fit, box=box, layer=layer, fl=np.asarray(FL), sx=1.0, sz=1.0, spalm=1.0, sc=(float(c[0]), float(c[2])),
                       dz=0.0, rs=1.0, roll=0.0, tilt=0.0)
    return PARTS[name]


def to_bone_back(V, y0, zbase, W, drop):
    """panel (x, y, z outward) -> bone frame on the back (-Z): y + y0, z = zbase - z, edges lowered by the arch."""
    V = arch(V, W, drop); U = V.copy(); U[:, 0] = -V[:, 0]; U[:, 1] = V[:, 1] + y0; U[:, 2] = zbase - V[:, 2]; return U      # x mirrored: keeps the winding (outward normals)


def to_bone_palm(V, y0, zbase):
    U = V.copy(); U[:, 1] = V[:, 1] + y0; U[:, 2] = zbase + V[:, 2]; return U


# finger / thumb lames (v05: thin and slim): one procedural plate per segment on the back (TF -Z), width = 1.18 x the v03 link's own
# cross-section width at mid segment (target: finger silhouette +10..25 % over v03), base 1.1-1.4 mm + one or two raised steps
# (0.6-0.9 mm), own variant per segment; shingled as in v04 (overhang radius about the next pivot > next plate + 0.8 mm), with a short
# overhang so the plates sit close to the links; thin grip pads with ribs under segments 1-2 and the thumb MCP.
PWK, POV, PTU = 1.18, 0.12, 0.06
MAXTILT = 7.0
PLATES_CHAIN = {}; PLATE_W = {}


def link_mid_width(nm, y):
    p = PARTS[nm]; U = cur_U(p, True); T = p["Th"]; xs = []
    for a, b_ in ((0, 1), (1, 2), (2, 0)):
        pa, pb = U[T[:, a]], U[T[:, b_]]; da, db = pa[:, 1] - y, pb[:, 1] - y; m = da * db < 0
        t = da[m] / (da[m] - db[m]); xs.append(pa[m, 0] + (pb[m, 0] - pa[m, 0]) * t)
    xs = np.concatenate(xs); return float(np.ptp(xs)) if len(xs) else 0.0


# the thumb wraps the handle with its -Z side (katana on -Z in its bone frame, unlike the fingers): its plates go on +Z, built in the bone
# frame turned 180 deg about Y (x -> -x, z -> -z; same pivot line), so the code below stays "back = -Z"
RY180 = Matrix(((-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, -1, 0), (0, 0, 0, 1)))
for c in list(CHAINS) + ["Thumb"]:
    bn = ["%s_1_MCP.R" % c, "%s_2_PIP.R" % c, "%s_3_DIP.R" % c] if c != "Thumb" else ["Thumb_2_MCP.R", "Thumb_3_IP.R"]
    PLATES_CHAIN[c] = []
    for i, b in enumerate(bn):
        lo, hi, h, w, L = link_dims(b)
        TFb = BMx(b)
        if c == "Thumb":
            TFb = TFb @ RY180; lo, hi = lo.copy(), hi.copy(); lo[2], hi[2] = -hi[2], -lo[2]
        last = i == len(bn) - 1
        Ln = link_dims(bn[i + 1])[4] if not last else 0.0
        ztop = lo[2] * 0.97
        y0 = -PTU * L if i > 0 else 2.0
        y1 = L + POV * Ln if not last else max(L + 1.0, hi[1] - 0.5)
        nm = "PL_%s_%d" % (c, i + 1 if c != "Thumb" else i + 2)
        lw = link_mid_width("%s_%d" % (c, i + 1) if c != "Thumb" else "Thumb_%d" % (i + 2), 0.5 * L)
        W = min(max(PWK * lw, lw + 2.0), 0.86 * w); t0 = 1.1 + 0.02 * h
        PLATE_W[nm] = {"link_mid_width_mm": round(lw, 2), "plate_width_mm": round(W, 2)}
        steps = (0.9,) if last else ((0.8,) if (i + len(c)) % 2 else (0.7, 0.6))
        V, T, FL, var = panel(nm, W, y1 - y0, t0, "lame", steps, rc=(0.9, 1.6), tip=last)
        V, T, FL = finish(V, T, FL, 2.5)
        U = to_bone_back(V, y0, ztop + 0.8, W, 0.12 * W)
        add_panel(nm, b, TFb, U, T, FL, "CA8_Fingers", layer=None, box=[[-0.5 * W, 0.5 * W], [y0, y1], [float(U[:, 2].min()), ztop + 0.8]])
        PARTS[nm]["chain"] = (c, i, b, L, y0, ztop + 0.8)
        PLATES_CHAIN[c].append(nm)
        if i < 2 and not (c == "Thumb" and i > 0):
            pn = "PD_%s_%d" % (c, i + 1 if c != "Thumb" else 2); Wp = 0.70 * w
            V, T, FL, var = panel(pn, Wp, 0.56 * L, 1.6, "pad", (), rc=(1.2, 1.2))
            add_panel(pn, b, TFb, to_bone_palm(V, 0.22 * L, hi[2] - 1.0), T, np.full(len(T), 2), "CA8_Fingers", fit="slide", layer=2)


def axis_radius(P):
    """distance (mm) from the pivot axis = parent-local line through (0, L, 0) along X, P given as (y - L, z)."""
    return np.sqrt(P[:, 0] ** 2 + P[:, 1] ** 2)


shingle = {}
for c, names in PLATES_CHAIN.items():
    for k in range(len(names) - 2, -1, -1):                  # tip first: the child plate is final when its parent is tilted
        par, ch = PARTS[names[k]], PARTS[names[k + 1]]
        _, _, bpar, Lp, y0p, zp = par["chain"]; _, _, bch, Lc, _, _ = ch["chain"]
        Rpc = np.linalg.inv(par["TF"]) @ ch["TF"]                                      # child plate frame -> parent plate frame (armature units)
        ov_end = par["box"][1][1] - Lp + 2.0
        Uc = cur_U(ch, True); Uc = Uc[Uc[:, 1] <= ov_end]
        Pc = (Uc * MM) @ Rpc[:3, :3].T + Rpc[:3, 3]; Pc /= MM                       # parent-local mm
        r_child = float(axis_radius(np.c_[Pc[:, 1] - Lp, Pc[:, 2]]).max())
        ang = 0.0; lift = 0.0
        for it in range(80):
            Up = cur_U(par, True); m = Up[:, 1] >= Lp - PTU * Lc - 0.5
            r_par = float(axis_radius(np.c_[Up[m, 1] - Lp, Up[m, 2]]).min())
            if r_par >= r_child + 0.8:
                break
            if ang < MAXTILT:                        # distal end up (toward -Z, the back), at most MAXTILT deg ...
                tilt_plate(par, -math.radians(0.5), y0p, zp); ang += 0.5
            else:                                    # ... then the whole plate stands off the link
                for k_ in ("Uh", "Ul"):
                    par[k_] = par[k_].copy(); par[k_][:, 2] -= 0.2
                lift += 0.2
        shingle["%s>%s" % (names[k], names[k + 1])] = {"r_child_mm": round(r_child, 2), "r_parent_mm": round(r_par, 2), "tilt_deg": ang, "standoff_mm": round(lift, 2)}
LOG["fit"]["shingle"] = shingle; LOG["fit"]["plate_widths"] = PLATE_W

# back of the hand: v07 drops the stepped hand-back plate (surface panel); the extensor tendons of c9_anatomy_*.py run over the H1 frame
# little-finger edge of the hand (outer side, back half of the hand thickness; the katana runs through the palm half)
We = 15.0; Le = (ymcp - 14.0) - 18.0
V, T, FL, var = panel("PL_HandEdge", We, Le, 1.2, "edge", (0.7,), rc=(2.0, 3.0))
U = np.stack([x_lo + 0.8 - V[:, 2], V[:, 1] + 18.0, V[:, 0] - 5.0], 1)
add_panel("PL_HandEdge", "Hand.R", TH, U, T, FL, "CA8_Hand")
# elbow: v07 drops the VARCO cop (a cover plate over the pin end); a bearing ring on the upper side carries the pin end instead (below), and
# the triceps runs past it on the same side
say("placed", len(PARTS), "parts")
exec(open(os.path.join(ROOT, "tools", "c9_anatomy_rig.py")).read())       # v07 helper bones + constraints (before the poses are sampled)

# ------------------------------------------------------------------ 2. katana clearance fit
STEP = 0.25
POSES = []
BONES = [b.name for b in RB]
for an, f1 in (("Combo3_Attack3", 45), ("Combo3_Recover_After1", 12), ("Combo3_Recover_After2", 12)):
    assign(an)
    for i in range(int(round(f1 / STEP)) + 1):
        f = i * STEP; scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
        Kinv = M_np(KAT.matrix_world.inverted()); Rw = M_np(rig.matrix_world)
        POSES.append({"an": an, "f": f, "K": {b: Kinv @ Rw @ M_np(rig.pose.bones[b].matrix) @ M_np(RB[b].matrix_local.inverted()) for b in BONES},
                      "W": {b: Rw @ M_np(rig.pose.bones[b].matrix) @ M_np(RB[b].matrix_local.inverted()) for b in BONES}})
for an, rows_ in M6S["actions"].items():                    # moves6: katana placed from the moves6 sample (hand or scabbard socket)
    assign(an)
    for r_ in rows_:
        f = r_["f"]; scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
        Rw = M_np(rig.matrix_world); Kinv = np.linalg.inv(Rw @ np.array(r_["K"]))
        POSES.append({"an": an, "f": f, "K": {b: Kinv @ Rw @ M_np(rig.pose.bones[b].matrix) @ M_np(RB[b].matrix_local.inverted()) for b in BONES},
                      "W": {b: Rw @ M_np(rig.pose.bones[b].matrix) @ M_np(RB[b].matrix_local.inverted()) for b in BONES}})
assign("Combo3_Attack3"); scn.frame_set(0)
dg = bpy.context.evaluated_depsgraph_get(); ke = KAT.evaluated_get(dg); kme = ke.to_mesh(); KV, KT = mesh_arrays(kme); ke.to_mesh_clear()
KBV = BVHTree.FromPolygons([Vector(v) for v in KV], [tuple(t) for t in KT], all_triangles=True)
KC = KV.mean(0); KR = float(np.linalg.norm(KV - KC, axis=1).max())
say("poses", len(POSES), "katana tris", len(KT))


# thumb base swings through the palm plate's thumb-side edge: pull that edge in to the thumb's swept volume (Hand frame) and refit
def hand_local_sweep(p):
    A = arm_of(p); Ti = np.linalg.inv(M_np(TH)); out = []
    for ps in POSES:
        Wt, Wh = ps["W"][p["bone"]], ps["W"]["Hand.R"]
        P = A @ Wt[:3, :3].T + Wt[:3, 3]; Hi = np.linalg.inv(Wh); P = P @ Hi[:3, :3].T + Hi[:3, 3]
        out.append((P @ Ti[:3, :3].T + Ti[:3, 3]) / MM)
    return np.vstack(out)


SW = hand_local_sweep(PARTS["Thumb_1"]); hb = PARTS["Hand_Palm"]["box"]
m_ = (SW[:, 1] > hb[1][0] - 2) & (SW[:, 1] < hb[1][1] + 2) & (SW[:, 2] > hb[2][0] - 2) & (SW[:, 2] < hb[2][1] + 2)
if m_.any():
    x_new = min(hb[0][1], float(SW[m_, 0].min()) - 1.5)
    LOG["palm_thumb_clearance"] = {"x_hi_before_mm": round(hb[0][1], 1), "x_hi_after_mm": round(x_new, 1)}
    if x_new - hb[0][0] > 0.6 * (hb[0][1] - hb[0][0]):
        add_varco("Hand_Palm", SEL["H2"], "Hand.R", TH, ((hb[0][0], x_new), tuple(hb[1]), tuple(hb[2])), ORI[SEL["H2"]], "CA8_Hand", TGT["H2"], grip=True)
    else:
        LOG["notes"].append("palm plate not narrowed: the thumb sweep would leave < 60 % of its width")
MARG = 0.6  # mm


def to_k(P_arm, M):
    return P_arm @ M[:3, :3].T + M[:3, 3]


def signed(P):
    out = np.full(len(P), 1e3)
    for i, p in enumerate(P):
        q = KBV.find_nearest(Vector(p), 0.02)
        if q[0] is not None:
            d = q[3] * 1000; out[i] = d if (Vector(p) - q[0]).dot(q[1]) >= 0 else -d
    return out


def near_sets(p, U):
    """per pose: indices of vertices within 10 mm of the katana (signed distances), for the current factors."""
    A = arm_of(p, U=U); c = A.mean(0); rad = float(np.linalg.norm(A - c, axis=1).max())
    res = []
    for k, ps in enumerate(POSES):
        M = ps["K"][p["bone"]]; ck = to_k(c[None], M)[0]
        q = KBV.find_nearest(Vector(ck), rad + 0.012)
        if q[0] is None:
            continue
        P = to_k(A, M); d = signed(P); m = np.where(d < 10.0)[0]
        if len(m):
            res.append((k, m))
    return res


def min_d(p, U, NS):
    A = arm_of(p, U=U); best = 1e9
    for k, m in NS:
        P = to_k(A[m], POSES[k]["K"][p["bone"]]); d = signed(P); best = min(best, float(d.min()))
    return best


def kat_overlap(p, NSa, U=None):
    """number of triangle pairs part x katana over the near poses (NSa = [(pose, all vertex idx)])."""
    A = arm_of(p, U=U); n = 0
    for k, _ in NSa:
        P = to_k(A, POSES[k]["K"][p["bone"]])
        bv = BVHTree.FromPolygons([Vector(v) for v in P], [tuple(t) for t in p["Tl"]], all_triangles=True)
        n += len(bv.overlap(KBV))
    return n


fitlog = {}
for nm, p in PARTS.items():
    if p["kind"] not in ("varco", "plate"):
        continue
    NS = near_sets(p, cur_U(p))
    if not NS:
        fitlog[nm] = {"near_poses": 0}; continue
    d0 = min_d(p, cur_U(p), NS); rec = {"near_poses": len(NS), "min_d_before_mm": round(d0, 2)}
    if p.get("fit") == "slide":
        # grip pad: slide toward the back (-z) until it clears the katana by MARG (bisection on dz), shape unchanged
        lo_, hi_ = -14.0, 0.0
        for _ in range(12):
            mid = 0.5 * (lo_ + hi_); p["dz"] = mid
            if min_d(p, cur_U(p), NS) >= MARG:
                lo_ = mid
            else:
                hi_ = mid
        p["dz"] = lo_
        NSa = [(k, None) for k, _ in NS]; it = 0
        while kat_overlap(p, NSa) and it < 20:
            p["dz"] -= 0.3; it += 1
        rec.update(dz_mm=round(p["dz"], 2), tri_overlap_iterations=it, tri_overlap_left=kat_overlap(p, NSa), min_d_after_mm=round(min_d(p, cur_U(p), NS), 2))
        fitlog[nm] = rec; say("katana fit", nm, rec); continue
    if d0 < MARG and p["grip"]:
        # palmar squeeze: largest spalm with clearance (bisection)
        lo_, hi_ = 0.15, 1.0
        p0 = p["spalm"]
        for _ in range(9):
            mid = 0.5 * (lo_ + hi_); p["spalm"] = mid
            if min_d(p, cur_U(p), NS) >= MARG:
                lo_ = mid
            else:
                hi_ = mid
        p["spalm"] = lo_
        if min_d(p, cur_U(p), NS) < MARG:
            p["spalm"] = p0 if lo_ <= 0.151 else lo_
        rec["spalm"] = round(p["spalm"], 3)
    d1 = min_d(p, cur_U(p), NS)
    if d1 < MARG:
        sx0, sz0 = p["sx"], p["sz"]; lo_, hi_ = 0.4, 1.0
        for _ in range(9):
            mid = 0.5 * (lo_ + hi_); p["sx"], p["sz"] = sx0 * mid, sz0 * mid
            if min_d(p, cur_U(p), NS) >= MARG:
                lo_ = mid
            else:
                hi_ = mid
        p["sx"], p["sz"] = sx0 * lo_, sz0 * lo_
        rec["radial"] = round(lo_, 3)
    NSa = [(k, np.arange(len(p["Ul"]))) for k, _ in NS]
    it = 0
    while kat_overlap(p, NSa) and it < 14:            # triangle-level: katana edges can pass between clear vertices
        if p["grip"] and p["spalm"] > 0.3:
            p["spalm"] *= 0.93
        else:
            p["sx"] *= 0.97; p["sz"] *= 0.97
        it += 1
    rec["tri_overlap_iterations"] = it; rec["tri_overlap_left"] = kat_overlap(p, NSa)
    rec["min_d_after_mm"] = round(min_d(p, cur_U(p), NS), 2); rec["spalm_final"] = round(p["spalm"], 3); rec["radial_final"] = round(p["sx"], 3)
    fitlog[nm] = rec
    say("katana fit", nm, rec)
LOG["fit"]["katana"] = fitlog

# ------------------------------------------------------------------ joints (pivots on the real bone heads)
BONE_PART = {p["bone"]: n for n, p in PARTS.items() if p["kind"] == "varco" and not n.startswith("FA_")}
for c in CHAINS:
    bn = ["Hand.R", "%s_1_MCP.R" % c, "%s_2_PIP.R" % c, "%s_3_DIP.R" % c]
    for i in range(3):
        par, ch = bn[i], bn[i + 1]; h = link_dims(ch)[2]; w = link_dims(ch)[3]
        JOINTS.append(dict(name="%s_%s" % (c, ("MCP", "PIP", "DIP")[i]), parent=par, child=ch, pivot=list(RB[ch].head_local),
                           axis=list(RB[ch].matrix_local.to_3x3() @ Vector((1, 0, 0))), r_allow=round(EXT * h + 0.6 * h, 2), pin_half=round(WFR * w, 2),
                           pin_r=round(0.16 * h, 2), owner=BONE_PART[ch]))
for i, (par, ch) in enumerate((("Hand.R", "Thumb_1_CMC.R"), ("Thumb_1_CMC.R", "Thumb_2_MCP.R"), ("Thumb_2_MCP.R", "Thumb_3_IP.R"))):
    h = 20.0 if i == 0 else link_dims(ch)[2]; w = 23.0 if i == 0 else link_dims(ch)[3]
    JOINTS.append(dict(name="Thumb_" + ("CMC", "MCP", "IP")[i], parent=par, child=ch, pivot=list(RB[ch].head_local),
                       axis=list(RB[ch].matrix_local.to_3x3() @ Vector((1, 0, 0))), r_allow=round(14.0 if i == 0 else EXT * h + 0.6 * h, 2),
                       pin_half=0.0 if i == 0 else round(WFR * w, 2), pin_r=0.0 if i == 0 else round(0.16 * h, 2), owner=BONE_PART[ch]))
JOINTS.append(dict(name="Wrist", parent="Mech_SleeveC", child="Hand.R", pivot=list(RB["Hand.R"].head_local), axis=list(RB["Hand.R"].matrix_local.to_3x3() @ Vector((1, 0, 0))),
                   r_allow=30.0, pin_half=0.0, pin_r=0.0))
JOINTS.append(dict(name="Elbow", parent="Mech_ElbowHubU", child="Mech_ElbowHubF", pivot=list(PE), axis=list(AXE), r_allow=55.0, pin_half=38.0, pin_r=6.5,
                   pin_neg=34.0))
# hinge clusters: every upper-side bone against every forearm-side bone turns about the elbow pivot; the piston telescopes; the thumb base
# gimbal sits next to the wrist ring; the upper-arm sleeve slides along its core
for a in ("UpperArm.R", "Mech_ElbowHubU", "Mech_PistonBarrel"):
    for b in ("Forearm.R", "Mech_ElbowHubF", "Mech_SleeveA", "Mech_PistonRod"):
        if {a, b} != {"Mech_ElbowHubU", "Mech_ElbowHubF"}:
            JOINTS.append(dict(name="Elbow~%s~%s" % (a, b), parent=a, child=b, pivot=list(PE), axis=list(AXE), r_allow=55.0, pin_half=0.0, pin_r=0.0))
JOINTS.append(dict(name="Piston", parent="Mech_PistonBarrel", child="Mech_PistonRod", pivot=list(RB["Mech_PistonBarrel"].head_local),
                   axis=list(RB["Mech_PistonBarrel"].matrix_local.to_3x3() @ Vector((0, 1, 0))), r_allow=140.0, pin_half=0.0, pin_r=0.0))
JOINTS.append(dict(name="Wrist~Thumb", parent="Mech_SleeveC", child="Thumb_1_CMC.R", pivot=list(RB["Hand.R"].head_local),
                   axis=list(RB["Hand.R"].matrix_local.to_3x3() @ Vector((1, 0, 0))), r_allow=30.0, pin_half=0.0, pin_r=0.0))
for nm_, a, b, pv_ in (("Forearm_AB", "Mech_SleeveA", "Mech_SleeveB", "Mech_SleeveB"), ("Forearm_BC", "Mech_SleeveB", "Mech_SleeveC", "Mech_SleeveC"),
                       ("Forearm_AC", "Mech_SleeveA", "Mech_SleeveC", "Mech_SleeveC"), ("UpperArm_Core", "UpperArm.R", "Mech_ElbowHubU", "Mech_ElbowHubU")):
    JOINTS.append(dict(name=nm_, parent=a, child=b, pivot=list(RB[pv_].head_local), axis=list(RB["Forearm.R"].matrix_local.to_3x3() @ Vector((0, 1, 0))),
                       r_allow=0.0, pin_half=0.0, pin_r=0.0))
for j in JOINTS:
    j["pivot"] = [float(x) for x in j["pivot"]]; j["axis"] = [float(x) for x in j["axis"]]; j.setdefault("pin_k", 1.0)
ADJ = {frozenset((j["parent"], j["child"])) for j in JOINTS}


def adjacent(b1, b2):
    return b1 == b2 or frozenset((b1, b2)) in ADJ


# ------------------------------------------------------------------ 3. procedural hardware (fixed sizes)
def to_frame(V, Tsrc, Tdst):
    A = (V * MM) @ Tsrc[:3, :3].T + Tsrc[:3, 3]; Ti = np.linalg.inv(Tdst)
    return (A @ Ti[:3, :3].T + Ti[:3, 3]) / MM


# hand inner layer: metacarpal rods (kept 9 mm short of the knuckle pivots) + cross bar + wrist ball joint
rods = [cyl((PM[c][0] * 0.45, 10.0, 0.0), (PM[c][0], PM[c][1] - 9.0, PM[c][2] * 0.5), 2.1, 12) for c in CHAINS]
bar = cyl((min(xs) - 2, 0.55 * ymcp, 0.0), (max(xs) + 2, 0.55 * ymcp, 0.0), 1.7, 12)
add_proc("Hand_Metacarpals", "Hand.R", TH, *merge(*rods, bar), "CA8_Hand", 3)
add_proc("Wrist_Ball", "Hand.R", TH, *merge(sphere((0, 0, 0), 8.5, 2), cyl((0, 0, 0), (0, 12.0, 0), 5.0, 16), cyl((-13, 0, 0), (13, 0, 0), 2.6, 12)), "CA8_Hand", 3)
# thumb base mount: a ball on the CMC pivot (inside the VARCO gimbal) and a strut back to the index metacarpal rod, so the thumb chain is
# carried by the hand chassis (without it the gimbal floats up to 6.5 mm away from every hand part in some poses)
PCMC = np.array((THi @ RB["Thumb_1_CMC.R"].head_local)[:]) / MM
LOG["thumb_cmc_local_mm"] = PCMC.round(1).tolist()
add_proc("Thumb_Mount", "Hand.R", TH, *merge(sphere(PCMC, 5.5, 2), cyl(PCMC, (PM["Index"][0] * 0.45, 10.0, 0.0), 2.4, 12)), "CA8_Hand", 3)


def radial_at(p, y0, hw=4.0):
    U = cur_U(p, True); m = np.abs(U[:, 1] - y0) < hw
    return float(np.sqrt(U[m, 0] ** 2 + U[m, 2] ** 2).max()) if m.any() else 30.0


# v08 forearm (P1b) / v07 elbow / hand tendon parts
exec(open(os.path.join(ROOT, "tools", "c9_anatomy_parts.py")).read())
# upper arm core (stretches with UpperArm.R; plain cylinder, ends 20 mm short of the elbow pivot) + collar
add_proc("Core_U", "UpperArm.R", TUA, *cyl((0, 6.0, 0), (0, 290.0, 0), 17.0, 24), "CA8_UpperArm", 3)
ru = radial_at(PARTS["UpperArm"], 102.0) + 0.8
add_proc("Collar_U0", "Mech_ElbowHubU", TUA, *band(100.0, 106.0, ru, ru - 3.2, 48), "CA8_UpperArm", 1)
# elbow piston (v01 bones): barrel open at the rod end, rod, anchor eyes
# v08: three-stage elbow piston - the moves6 guard / dash poses bend the elbow until the anchors are 70 mm apart (Combo3: 90.6), where the
# v01 two-stage rod (80 mm) ran through the barrel end; barrel 55 + middle sleeve 55 (Mech_Ana_PistonMid, mid point) + rod 55 mm
add_proc("Piston_Barrel", "Mech_PistonBarrel", BMx("Mech_PistonBarrel"), *merge(cyl((0, -2.0, 0), (0, 55.0, 0), 5.5, 20, cap0=True, cap1=False),
                                                                                    sphere((0, 0, 0), 5.2, 2)), "CA8_Elbow", 3)
add_proc("Piston_Rod", "Mech_PistonRod", BMx("Mech_PistonRod"), *merge(cyl((0, 0, 0), (0, 55.0, 0), 3.0, 16), sphere((0, 0, 0), 4.6, 2)), "CA8_Elbow", 1)
_pu = np.array(RB["Mech_PistonAnchorU"].head_local[:]) / MM; _pf = np.array(RB["Mech_PistonAnchorF"].head_local[:]) / MM; _pm = 0.5 * (_pu + _pf)
_dp = (_pf - _pu) / np.linalg.norm(_pf - _pu)
add_proc("Piston_Mid", "Mech_Ana_PistonMid", Matrix.Identity(4), *cyl(_pm - _dp * 27.5, _pm + _dp * 27.5, 4.4, 18, cap0=False, cap1=False), "CA8_Elbow", 2)
# elbow bearing (v07, replaces the cop): ring on the upper side around the pin end (pin on the forearm hub turns inside it)
add_proc("Elbow_Bearing", "Mech_ElbowHubU", TE, *merge(band(30.0, 36.0, 19.0, 8.6, 48), band(30.0, 31.5, 21.0, 19.0, 48)), "CA8_Elbow", 6)


# ------------------------------------------------------------------ 3b. v04 nested outer shells (forearm A/B, wrist cuff, upper-arm lames)
# Each shell is a VARCO partial-cylinder plate scaled to a radius about the TF Y axis.  Telescoping / twisting segments only rotate about
# and slide along that axis, so a shell whose inner radius clears every part of the next segment under its overhang never touches it.
# A covers its segment and OVH mm of segment B's bare cage, B covers its back part and OVH mm of C's bare cage (hides the stretch gap
# up to OVH mm); C carries the multi-ring wrist cuff.  Faces of a shell left inside the clearance radius (VARCO inner rims / end disks)
# are cut away; faces that the katana or a part on another bone would pass through over the 0.25-frame poses are cut away (carve).
def radial_max(names, y_lo, y_hi):
    r = 0.0
    for n in names:
        U = cur_U(PARTS[n], True); m = (U[:, 1] >= y_lo) & (U[:, 1] <= y_hi)
        if m.any():
            r = max(r, float(np.sqrt(U[m, 0] ** 2 + U[m, 2] ** 2).max()))
    return r


def shell_box(key, R, y_lo, y_hi, dst=((0, 1, 0), (0, 0, -1))):
    V, _ = load_glb(key); W = V @ rot_to(*ORI4[key], *dst).T
    a = 0.5 * (W[:, 0].max() - W[:, 0].min()); d = W[:, 2].max() - W[:, 2].min()
    Rg = (a * a + d * d) / (2 * d) if d < a else a
    k = R / Rg
    return ((-a * k, a * k), (y_lo, y_hi), (-R, -R + d * k))


def keep_faces(p, keep_lo, keep_hi):
    for kU, kT, keep in (("Ul", "Tl", keep_lo), ("Uh", "Th", keep_hi)):
        T = p[kT][keep]; used = np.unique(T); remap = -np.ones(len(p[kU]), np.int64); remap[used] = np.arange(len(used))
        p[kU] = p[kU][used]; p[kT] = remap[T]
    if "fl" in p:
        p["fl"] = p["fl"][keep_lo]


def nest(n, need, q=4.0):
    """radial scale so the q-th percentile radius of the shell sits at `need`, then cut the faces still inside need - 0.3."""
    p = PARTS[n]; U = cur_U(p, True); r = np.sqrt(U[:, 0] ** 2 + U[:, 2] ** 2)
    p["rs"] = p.get("rs", 1.0) * need / float(np.percentile(r, q))
    k = []
    for hi in (False, True):
        U = cur_U(p, hi); r = np.sqrt(U[:, 0] ** 2 + U[:, 2] ** 2); T = p["Th"] if hi else p["Tl"]
        k.append(~(r[T] < need - 0.3).any(1))
    cut = int((~k[0]).sum()); keep_faces(p, k[0], k[1])
    return cut


def carve(n, others=(), katana=False, margin=0.8, step=1):
    """cut the faces of plate n that pass through `others` (posed low meshes, other bones) or come within `margin` mm of the katana."""
    p = PARTS[n]; ks = []
    NS = near_sets(p, cur_U(p)) if katana else []
    for hi in (False, True):
        U = cur_U(p, hi); T = p["Th"] if hi else p["Tl"]; A = arm_of(p, U=U); bad = np.zeros(len(T), bool)
        for k in range(0, len(POSES), step):
            if not others:
                break
            M = POSES[k]["W"][p["bone"]]; P = A @ M[:3, :3].T + M[:3, 3]
            bv = BVHTree.FromPolygons([Vector(v) for v in P], [tuple(t) for t in T], all_triangles=True)
            for o in others:
                bo = BVHTree.FromPolygons([Vector(v) for v in posed(PARTS[o], k)], [tuple(t) for t in PARTS[o]["Tl"]], all_triangles=True)
                for a_, _ in bv.overlap(bo):
                    bad[a_] = True
        for k, _ in NS:
            P = to_k(A, POSES[k]["K"][p["bone"]])
            bv = BVHTree.FromPolygons([Vector(v) for v in P], [tuple(t) for t in T], all_triangles=True)
            for a_, _ in bv.overlap(KBV):
                bad[a_] = True
            d = signed(P); bad |= (d[T] < margin).any(1)
        ks.append(~bad)
    cut = int((~ks[0]).sum()); keep_faces(p, ks[0], ks[1])
    p.setdefault("carved", {})
    for o in (list(others) + (["katana"] if katana else [])):
        p["carved"][o] = p["carved"].get(o, 0) + cut
    return cut


def posed(p, k, U=None):
    A = arm_of(p, U=U); M = POSES[k]["W"][p["bone"]]; return A @ M[:3, :3].T + M[:3, 3]


# thin procedural plates wrapped at a clearance radius (upper-arm lames; the v08 forearm lattices / plate are nested parts of c9_anatomy_parts.py)
nest_log = {}; roll_log = {}


def wrapped(name, R, arc_deg, y0, y1, t0, steps, kind="shell", step=5.0):
    W = R * math.radians(arc_deg)
    V, T, FL, var = panel(name, W, y1 - y0, t0, kind, steps, rc=(2.0, 2.0))
    V, T, FL = finish(V, T, FL, step)
    V = V.copy(); V[:, 1] += y0
    return V, T, FL


# upper arm lames: four thin overlapping bands, v07 as two 120 deg arcs (front / back, azimuth 0 and 180 in the upper-arm frame) so the
# biceps sheath (piston side, azimuth 270) and the triceps (azimuth 90) run free between them; plain stepped bands (no surface pattern)
need = radial_max(["UpperArm", "Collar_U0", "Core_U"], 118.0, 272.0) + 1.0
parts_u = []; fls = []
for k in range(4):
    yk = 118.0 + k * 38.5; Rk = need + 1.0 * (3 - k)
    for side, rl in (("f", 0.0), ("b", math.pi)):
        Vk, Tk, Fk = wrapped("PL_UpperLames_%d%s" % (k, side), Rk, 120.0, yk, yk + 42.0, 1.1, (0.5,), "edge", step=8.0)
        parts_u.append((wrap(Vk, Rk, rl), Tk)); fls.append(Fk)
Vu, Tu = merge(*parts_u)
add_panel("PL_UpperLames", "Mech_ElbowHubU", TUA, Vu, Tu, np.concatenate(fls), "CA8_UpperArm")
nest_log["PL_UpperLames"] = {"y_mm": [118, 272], "inner_r": round(need, 2), "arcs_deg": "2 x 120 (centred 0 / 180)", "bands": 4, "thickness_mm": 1.6}
for n in [n for n in ("PL_UpperLames", "Plate_A", "Lame_A", "Plate_B1", "Plate_B2") if n in PARTS]:
    p = PARTS[n]; p["nested"] = True; nest_log.setdefault(n, {})
    nest_log[n]["katana_faces_cut"] = carve(n, katana=True)
    NS = near_sets(p, cur_U(p)); nest_log[n]["katana_min_mm"] = round(min_d(p, cur_U(p), NS), 2) if NS else None
    nest_log[n]["low_tris"] = int(len(p["Tl"]))
LOG["fit"]["nested_shells"] = nest_log; LOG["shell_roll_trials"] = roll_log
say("shells", nest_log)


# ------------------------------------------------------------------ 4. axle pins (on the real pivots) + clearance rounds
def make_pins():
    """axle pin + end caps per joint, on the parent bone (elbow: on the forearm hub); the pin spans the current width of the child link."""
    for n in [n for n in PARTS if n.startswith("Pin_") or n.startswith("PinCap_")]:
        del PARTS[n]
    for j in JOINTS:
        if j["pin_half"] <= 0 or j.get("pin_drop"):
            continue
        par = j["parent"]; Tp = M_np(RB[par].matrix_local); Ti = np.linalg.inv(Tp)
        pv = (Ti @ np.array(j["pivot"] + [1.0]))[:3] / MM; ax = Ti[:3, :3] @ np.array(j["axis"]); ax /= np.linalg.norm(ax)
        if "owner" in j:
            hp = hn = (j["pin_half"] * PARTS[j["owner"]]["sx"] + 0.5) * j["pin_k"]
        else:
            hp, hn = j["pin_half"], j.get("pin_neg", j["pin_half"])
        r = j["pin_r"]
        pinV, pinT = cyl(pv - ax * hn, pv + ax * hp, r, 16)
        capV, capT = merge(cyl(pv - ax * (hn + 0.7), pv - ax * hn, r * 1.4, 16), cyl(pv + ax * hp, pv + ax * (hp + 0.7), r * 1.4, 16))
        grp = "CA8_Elbow" if j["name"] == "Elbow" else ("CA8_Hand" if par == "Hand.R" else "CA8_Fingers")
        bone = "Mech_ElbowHubF" if j["name"] == "Elbow" else par
        Tb = M_np(RB[bone].matrix_local)
        add_proc("Pin_" + j["name"], bone, Tb, to_frame(pinV, Tp, Tb), pinT, grp, 2)["joint"] = j["name"]
        add_proc("PinCap_" + j["name"], bone, Tb, to_frame(capV, Tp, Tb), capT, grp, 1)["joint"] = j["name"]


def posed(p, k, U=None):
    A = arm_of(p, U=U); M = POSES[k]["W"][p["bone"]]; return A @ M[:3, :3].T + M[:3, 3]


JBY = {}
for j_ in JOINTS:
    JBY.setdefault(frozenset((j_["parent"], j_["child"])), j_)


def pair_hits(names, pose_idx):
    """part pairs whose low meshes intersect, per pose subset: different non-adjacent bones (any hit), or bones of one joint with a hit
    farther than r_allow from the posed pivot (located on the smaller triangle) - the same rule as tools/c9_check.py."""
    hits = {}
    for k in pose_idx:
        P = {n: posed(PARTS[n], k) for n in names}
        S = {n: (P[n].mean(0), float(np.linalg.norm(P[n] - P[n].mean(0), axis=1).max())) for n in names}
        B = {}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                ba, bb = PARTS[a]["bone"], PARTS[b]["bone"]
                if ba == bb:
                    continue
                if np.linalg.norm(S[a][0] - S[b][0]) > S[a][1] + S[b][1]:
                    continue
                for n in (a, b):
                    if n not in B:
                        B[n] = BVHTree.FromPolygons([Vector(v) for v in P[n]], [tuple(t) for t in PARTS[n]["Tl"]], all_triangles=True)
                ov = B[a].overlap(B[b])
                j = JBY.get(frozenset((ba, bb)))
                if ov and j is not None:
                    Mc = POSES[k]["W"][j["child"]]; pv = Mc[:3, :3] @ np.array(j["pivot"]) + Mc[:3, 3]; far = 0
                    for ia, ib in ov:
                        ta = P[a][PARTS[a]["Tl"][ia]]; tb = P[b][PARTS[b]["Tl"][ib]]
                        ar_a = np.linalg.norm(np.cross(ta[1] - ta[0], ta[2] - ta[0])); ar_b = np.linalg.norm(np.cross(tb[1] - tb[0], tb[2] - tb[0]))
                        c = (ta if ar_a <= ar_b else tb).mean(0)
                        if np.linalg.norm(c - pv) * 1000 > j["r_allow"]:
                            far += 1
                    ov = [None] * far
                if ov:
                    key = (a, b); hits[key] = max(hits.get(key, 0), len(ov))
    return hits


JBN = {j["name"]: j for j in JOINTS}
pp_log = []
if PREVIEW:                                       # katana distance of every v09 idea part over all poses (look development)
    KD = {}
    for n in ANA_PARTS:
        p = PARTS[n]; NS = near_sets(p, cur_U(p)); KD[n] = round(min_d(p, cur_U(p), NS), 2) if NS else None
    LOG["preview_katana_min_mm"] = KD; say("preview katana", {k: v for k, v in KD.items() if v is not None and v < 3.0})
for rnd in range(0 if PREVIEW else 12):
    make_pins()
    pk = {}
    for n in [n for n in PARTS if n.startswith("Pin")]:          # pins / caps against the katana: shorten, then drop
        p = PARTS[n]; NS = near_sets(p, cur_U(p))
        if NS and kat_overlap(p, [(k, None) for k, _ in NS]):
            j = JBN[p["joint"]]; j["pin_k"] *= 0.85; pk[n] = round(j["pin_k"], 3)
            if j["pin_k"] < 0.5:
                j["pin_drop"] = True
    hits = pair_hits(sorted(PARTS), range(0, len(POSES), 1 if rnd >= 2 else 2))
    pp_log.append({"round": rnd, "pairs": {"|".join(k): v for k, v in hits.items()}, "pins_vs_katana": pk})
    say("clearance round", rnd, {"|".join(k): v for k, v in hits.items()}, pk)
    ana_hits = {k: v for k, v in hits.items() if (PARTS[k[0]].get("ana") or PARTS[k[1]].get("ana"))
                and not (PARTS[k[0]].get("nested") or PARTS[k[1]].get("nested")) and "UpperArm" not in k}
    pp_log[-1]["anatomy_pairs_left"] = {"|".join(k): v for k, v in ana_hits.items()}
    hits = {k: v for k, v in hits.items() if k not in ana_hits}       # moving anatomy parts are never shrunk: reported, fixed in the layout;
    #                                                                    pairs with a nested plate / lattice are carved below
    if not hits and not pk:
        break
    shrink = set(); palm = set(); pshrink = set(); carves = []
    for (a, b) in hits:
        adj = JBY.get(frozenset((PARTS[a]["bone"], PARTS[b]["bone"]))) is not None
        nested = [n for n in (a, b) if PARTS[n].get("nested")]
        plates = [n for n in (a, b) if PARTS[n]["kind"] == "plate" and not PARTS[n].get("nested")]
        if "UpperArm" in (a, b) and (PARTS[a].get("ana") or PARTS[b].get("ana")):   # v08: forearm press / hub parts reach the upper-arm sleeve
            carves.append(("UpperArm", b if a == "UpperArm" else a)); continue       # end only in the moves6 deep elbow bends -> clearance cut
        if nested:                                  # nested shells / lattices: cut the faces the other part passes through (prefer the
            nn = [n for n in nested if n == "PL_UpperLames"] or nested          # upper-arm lames, then the lattice)
            carves.append((nn[0], b if nn[0] == a else a)); continue
        if plates:                                  # v04 plates give way first (the v03 frame keeps its sizes): shrink, later cut
            if rnd < 3:
                pshrink.update(plates)
            else:
                carves += [(n, b if n == a else a) for n in plates]
            continue
        for n in (a, b):
            p = PARTS[n]
            if p["kind"] == "varco" and not n.startswith("FA_"):
                (palm if adj and p["grip"] else shrink).add(n)
            elif "joint" in p and "owner" in JBN[p["joint"]]:
                shrink.add(JBN[p["joint"]]["owner"])
    for n in shrink:
        PARTS[n]["sx"] *= 0.93
    for n in palm:                                  # neighbouring links of one finger meeting beyond the hub: thinner palmar side
        PARTS[n]["spalm"] *= 0.93
    for n in pshrink:
        p = PARTS[n]; p["sx"] *= 0.94; p["sz"] *= 0.94
        if p.get("fit") == "slide":
            p["dz"] -= 0.4
    cut_log = {}
    for n, o in carves:
        if n in PARTS and len(PARTS[n]["Tl"]):
            cut_log["%s<-%s" % (n, o)] = carve(n, others=(o,))
    pp_log[-1]["carved_faces"] = cut_log
make_pins()
LOG["fit"]["clearance_rounds"] = pp_log
LOG["fit"]["pins"] = {j["name"]: {"pin_k": round(j["pin_k"], 3), "dropped": bool(j.get("pin_drop"))} for j in JOINTS if j["pin_half"] > 0}


# teal indicators: small discs on the dorsal surface of a few parts (ray cast in TF coordinates)
def indicator(name, host, x, y, z, d, r=1.6):
    """small teal disc where a ray from (x, y, z) along d (TF mm) first meets the host part."""
    p = PARTS[host]; U = cur_U(p, True)
    bv = BVHTree.FromPolygons([Vector(v) for v in U], [tuple(t) for t in p["Th"]], all_triangles=True)
    hit = bv.ray_cast(Vector((x, y, z)), Vector(d).normalized(), 200.0)
    if hit[0] is None:
        LOG["notes"].append("indicator %s: no hit" % name); return
    n = Vector(hit[1]); n = n if n.dot(Vector(d)) < 0 else -n
    c0 = np.array(hit[0]) + np.array(n) * 0.05; c1 = c0 + np.array(n) * 0.7
    add_proc(name, p["bone"], p["TF"], *cyl(c0, c1, r, 16), p["group"], 4)


indicator("Glow_Hand", "Hand_Dorsal", 0.5 * (x_lo + x_hi), 0.45 * ymcp, -80.0, (0, 0, 1))
if "Wrist_Ring" in PARTS:                          # v09 final: the VARCO gimbal is replaced by the three-ring wrist module
    indicator("Glow_Wrist", "Wrist_Ring", 0.0, -11.0, -80.0, (0, 0, 1), r=1.3)
say("procedural done", len(PARTS))

# ------------------------------------------------------------------ 5. layers by openness (rest pose, all lows)
names = sorted(PARTS); ALLV, ALLT, own = [], [], []
off = 0
for n in names:
    A = arm_of(PARTS[n]); ALLV.append(A); ALLT.append(PARTS[n]["Tl"] + off); off += len(A)
ALLV = np.vstack(ALLV); ALLT = np.vstack(ALLT)
BALL = BVHTree.FromPolygons([Vector(v) for v in ALLV], [tuple(t) for t in ALLT], all_triangles=True)
rng = np.random.default_rng(3); DIRS = rng.normal(size=(24, 3)); DIRS /= np.linalg.norm(DIRS, axis=1)[:, None]
LAYER_NAMES = {1: "light satin (outer plates)", 2: "gunmetal (frame / linkage)", 3: "black (core)", 4: "blue glow (emission)",
               5: "cavity (groove floors / side walls / under-layer)", 6: "edge light (chamfers / bevels)", 7: "bright metal (bolt heads / fittings / rods)",
               8: "dark satin (v09 forearm / wrist armour plates)"}
for n in names:
    p = PARTS[n]
    if "fl" in p and p.get("layer") is None:
        p["face_layer"] = np.asarray(p["fl"]); continue
    if p["layer"] is not None:
        p["face_layer"] = np.full(len(p["Tl"]), p["layer"]); continue
    A = arm_of(p); tri = A[p["Tl"]]; cen = tri.mean(1); nr = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nr /= np.maximum(np.linalg.norm(nr, axis=1)[:, None], 1e-12)
    op = np.zeros(len(cen))
    for i, (c, nn) in enumerate(zip(cen, nr)):
        o = Vector(c + nn * 2e-5); free = 0; tot = 0
        for d in DIRS:
            if d @ nn <= 0.05:
                continue
            tot += 1
            if BALL.ray_cast(o, Vector(d), 0.012)[0] is None:
                free += 1
        op[i] = free / max(tot, 1)
    p["face_layer"] = np.where(op > 0.45, 1, np.where(op > 0.20, 2, 3))
    p["openness_mean"] = float(op.mean())
say("layers done")

# ------------------------------------------------------------------ 6. objects
MATS = {}
exec(open(os.path.join(ROOT, "tools", "c9_matdef.py")).read())      # MATDEF: satin / brushed metal table (shared with c9_apply_materials.py)
for k, (nm, base, rough, emit) in MATDEF.items():
    m = bpy.data.materials.get(nm) or bpy.data.materials.new(nm); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.name = "OUT"; bs = nt.nodes.new("ShaderNodeBsdfPrincipled"); bs.name = "BSDF"
    nt.links.new(bs.outputs[0], out.inputs["Surface"])
    bs.inputs["Base Color"].default_value = base + (1.0,); bs.inputs["Metallic"].default_value = 0.0 if k == 4 else 1.0
    bs.inputs["Roughness"].default_value = rough
    if emit:
        bs.inputs["Emission Color"].default_value = emit + (1.0,); bs.inputs["Emission Strength"].default_value = 3.0
        fd = bs.inputs["Emission Strength"].driver_add("default_value"); dv = fd.driver; dv.type = "SCRIPTED"
        for vn, prop in (("g", "CF_Glow"), ("b", "CF_GlowBase")):
            var = dv.variables.new(); var.name = vn; var.targets[0].id = bpy.data.objects["FX_Cyber"]; var.targets[0].data_path = '["%s"]' % prop
        dv.expression = GLOW_EXPR
    MATS[k] = m
LOG["materials"] = {MATS[k].name: LAYER_NAMES[k] for k in MATS}
LOG["materials_def"] = {nm: {"role": LAYER_NAMES[k], "base": list(base), "metallic": 0.0 if k == 4 else 1.0, "roughness": rough, "emission": emit}
                        for k, (nm, base, rough, emit) in MATDEF.items()}

GROUPS = {}
for n in names:
    GROUPS.setdefault(PARTS[n]["group"], []).append(n)
PART_NAMES = names
LOG["part_names"] = PART_NAMES
objs = {}
for g, mem in GROUPS.items():
    for hi in (False, True):
        V, T, PI, FL, VB = [], [], [], [], []
        off = 0
        for n in mem:
            p = PARTS[n]; A = arm_of(p, hi); Tn = p["Th"] if hi else p["Tl"]
            V.append(A); T.append(Tn + off); off += len(A); PI.append(np.full(len(Tn), PART_NAMES.index(n)))
            FL.append(p["face_layer"] if not hi else np.zeros(len(Tn), int)); VB += [p["bone"]] * len(A)
        V = np.vstack(V); T = np.vstack(T); PI = np.concatenate(PI); FL = np.concatenate(FL)
        nm = (g.replace("CA8_", "CA8_High_") if hi else g)
        me = mk_mesh(nm, V, T); ob = bpy.data.objects.new(nm, me)
        (HC if hi else CA).objects.link(ob)
        ob.parent = rig; ob.matrix_parent_inverse = Matrix.Identity(4)
        at = me.attributes.new("ca_part", "INT", "FACE"); at.data.foreach_set("value", PI.astype(np.int32))
        if not hi:
            for k in sorted(MATS):
                me.materials.append(MATS[k])
            me.polygons.foreach_set("material_index", (FL - 1).astype(np.int32))
            for bn in sorted(set(VB)):
                vg = ob.vertex_groups.new(name=bn); idx = [i for i, b in enumerate(VB) if b == bn]; vg.add(idx, 1.0, "REPLACE")
            md = ob.modifiers.new("Armature", "ARMATURE"); md.object = rig
            me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(35))
            objs[g] = ob
        else:
            for bn in sorted(set(VB)):
                vg = ob.vertex_groups.new(name=bn); idx = [i for i, b in enumerate(VB) if b == bn]; vg.add(idx, 1.0, "REPLACE")
            md = ob.modifiers.new("Armature", "ARMATURE"); md.object = rig
            me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(35))
HC.hide_render = True
for o in HC.objects:
    o.hide_set(True)
# UV atlas over all game meshes (smart project per object, one shared pack); normal map is baked by c9_bake.py
lows = list(objs.values())
for o in list(bpy.context.selected_objects):
    o.select_set(False)
for o in lows:
    o.select_set(True)
    if not o.data.uv_layers:
        o.data.uv_layers.new(name="UVMap")
bpy.context.view_layer.objects.active = lows[0]
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.002, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True, margin_method="FRACTION", margin=0.002)
bpy.ops.object.mode_set(mode="OBJECT")

# chrome needs something to reflect: studio gradient world (horizon band) for the renders of this file
w = bpy.data.worlds.new("C3_StudioEnv"); w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
o_ = nt.nodes.new("ShaderNodeOutputWorld"); bg = nt.nodes.new("ShaderNodeBackground"); tc = nt.nodes.new("ShaderNodeTexCoord")
sx_ = nt.nodes.new("ShaderNodeSeparateXYZ"); cr = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(tc.outputs["Generated"], sx_.inputs[0]); nt.links.new(sx_.outputs["Z"], cr.inputs[0]); nt.links.new(cr.outputs[0], bg.inputs[0])
nt.links.new(bg.outputs[0], o_.inputs[0])
el = cr.color_ramp.elements; el[0].position = 0.0; el[0].color = (0.015, 0.016, 0.02, 1); el[1].position = 1.0; el[1].color = (0.30, 0.31, 0.33, 1)
for pos, col in ((0.47, (0.06, 0.065, 0.07, 1)), (0.52, (0.85, 0.87, 0.9, 1)), (0.58, (0.20, 0.21, 0.23, 1)), (0.80, (0.55, 0.56, 0.6, 1))):
    e = el.new(pos); e.color = col
bg.inputs[1].default_value = 1.0
scn.world = w
LOG["world"] = "C3_StudioEnv (gradient by direction Z with a bright horizon band, for chrome reflections)"

# ------------------------------------------------------------------ log
LOG["joints"] = JOINTS
for n in names:
    p = PARTS[n]
    LOG["parts"][n] = {"src": p["src"], "bone": p["bone"], "group": p["group"], "kind": p["kind"], "box_mm": p["box"], "sx": round(p["sx"], 3),
                       "sz": round(p["sz"], 3), "spalm": round(p["spalm"], 3), "high_tris": int(len(p["Th"])), "low_tris": int(len(p["Tl"])),
                       "layers": {LAYER_NAMES[k]: int((p["face_layer"] == k).sum()) for k in sorted(LAYER_NAMES) if (p["face_layer"] == k).any()},
                       "openness_mean": round(p.get("openness_mean", -1), 3), "zone": p.get("zone")}
    for k_ in ("tilt", "rs", "dz", "roll", "fit"):
        if k_ in p:
            LOG["parts"][n][k_] = round(p[k_], 3) if isinstance(p[k_], float) else p[k_]
LOG["objects"] = {o.name: {"tris": len(o.data.polygons), "verts": len(o.data.vertices), "bones": [g.name for g in o.vertex_groups]} for o in lows}
LOG["total_tris"] = sum(len(o.data.polygons) for o in lows)
EVD = os.path.join(os.path.dirname(OUT), "evidence"); os.makedirs(EVD, exist_ok=True)
json.dump(LOG, open(os.path.join(EVD, "build_log_v09.json"), "w"), indent=1, default=float)
bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
say("C3_BUILD_DONE", json.dumps(LOG["objects"]), LOG["total_tris"])
