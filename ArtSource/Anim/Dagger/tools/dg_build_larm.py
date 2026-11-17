"""Build the left arm (LArm) by X-mirroring the v08b right arm, verify the mirror numerically, save a NEW file.
  blender -b --factory-startup --disable-autoexec ArtSource/Arms/CyberHand_v08b/CyberArm_v08b.blend --python dg_build_larm.py -- OUT.blend OUT_CHECK.json
The source file is opened read-only (never saved).  See dg_mirror.py for the mirror rules.

What is copied: RArm_Rig (bones, constraints, drivers, object-level dial constraints), the six game meshes CA8_* (not the CA8_High bake
sources), the finger / preset / slash-grip driver actions (mirrored copies with .L channel names).  The katana, the right-arm actions and the
FX layers stay as they are and are shared (both arms hang under FX_Body; FX_Cyber drives vents and glow of both)."""
import sys, os, json, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector
from dg_mirror import S4, lname, rename_path, mirror_action, mirror_transform_constraint, mirror_limit_rotation, mirror_ik_limits, fcurve_sign

args = sys.argv[sys.argv.index("--") + 1:]
OUT, OUTJ = os.path.abspath(args[0]), os.path.abspath(args[1])
scn = bpy.context.scene
R = bpy.data.objects["RArm_Rig"]
SRC = bpy.data.filepath
LOG = {"source": SRC}

# ---------------------------------------------------------------- reference: right side state before anything is built
RMESH = [o for o in bpy.data.collections["CA_CyberArm"].objects if o.type == "MESH"]
for o in RMESH:
    assert (o.matrix_world - Matrix.Identity(4)).to_scale().length < 10 and all(abs(o.matrix_world[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(4) for j in range(4)), o.name
    assert o.parent == R and all(abs(o.matrix_parent_inverse[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(4) for j in range(4)), o.name
assert all(abs(R.matrix_basis[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(4) for j in range(4))


def snap_right(frames):
    out = {}
    for f in frames:
        scn.frame_set(f)
        out[f] = {pb.name: pb.matrix.copy() for pb in R.pose.bones}
    return out


R_ACT = R.animation_data.action
REF_FRAMES = [0, 7, 15, 22, 30, 39, 45]
REF_BEFORE = snap_right(REF_FRAMES)

# ---------------------------------------------------------------- copy rig
col = bpy.data.collections.new("LA_LeftArm"); scn.collection.children.link(col)
L = R.copy(); L.data = R.data.copy(); L.name = "LArm_Rig"; L.data.name = "LArm_Rig"
col.objects.link(L)
L.animation_data.action = None
L.parent = R.parent; L.matrix_parent_inverse = R.matrix_parent_inverse.copy(); L.matrix_basis = R.matrix_basis.copy()
for c in list(L.constraints):
    if getattr(c, "target", None) == R:
        c.target = L
for pb in L.pose.bones:
    for c in pb.constraints:
        if getattr(c, "target", None) == R:
            c.target = L
        if getattr(c, "pole_target", None) == R:
            c.pole_target = L
for d in L.animation_data.drivers:
    for v in d.driver.variables:
        for t in v.targets:
            if t.id == R:
                t.id = L

# ---------------------------------------------------------------- copy meshes
LMESH = []
for o in RMESH:
    m = o.copy(); m.data = o.data.copy(); m.name = o.name.replace("CA8_", "LA8_"); m.data.name = m.name
    col.objects.link(m)
    m.parent = L; m.matrix_parent_inverse = Matrix.Identity(4)
    m.data.transform(S4); m.data.flip_normals(); m.data.update()
    for md in m.modifiers:
        if md.type == "ARMATURE":
            md.object = L
    LMESH.append(m)

# ---------------------------------------------------------------- mirror rest bones
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = L; L.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
REST = {eb.name: (eb.matrix.copy(), eb.length) for eb in L.data.edit_bones}      # read all first: moving a connected child's head
for eb in L.data.edit_bones:                                                     # moves its parent's tail
    M, ln = REST[eb.name]
    eb.matrix = S4 @ M @ S4
    eb.length = ln
bpy.ops.object.mode_set(mode="OBJECT")

# ---------------------------------------------------------------- names (.R -> .L, unsided -> + '.L', katana socket -> dagger socket)
NAMES = {b.name: lname(b.name) for b in R.data.bones}
NAMES["Katana_Socket.R"] = "Dagger_Socket.L"


def action_paths():
    return {a.name: [(fc.data_path, fc.array_index, tuple(round(k.co[1], 7) for k in fc.keyframe_points))
                     for ly in a.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves] for a in bpy.data.actions}


ORIG_PATHS = action_paths()
# driver actions of the ACTION constraints: mirrored copies with .L channel names, assigned BEFORE the bones are renamed (Blender's bone
# rename rewrites the channel paths of every action the renamed rig's constraints use; the originals must stay untouched)
ACT_MAP = {}
for pb in L.pose.bones:
    for c in pb.constraints:
        if c.type == "ACTION" and c.action is not None:
            src = c.action
            if src.name not in ACT_MAP:
                ACT_MAP[src.name] = mirror_action(src, NAMES, "LA_" + src.name)
            c.action = ACT_MAP[src.name]; c.action_slot = ACT_MAP[src.name].slots[0]
LOG["mirrored_driver_actions"] = {k: v.name for k, v in ACT_MAP.items()}
for b in list(L.data.bones):
    b.name = NAMES[b.name]
# explicit fix-ups (whatever the automatic rename already did)
for pb in L.pose.bones:
    for c in pb.constraints:
        for at in ("subtarget", "pole_subtarget"):
            if hasattr(c, at) and getattr(c, at) in NAMES:
                setattr(c, at, NAMES[getattr(c, at)])
for d in L.animation_data.drivers:
    d.data_path = rename_path(d.data_path, NAMES)
    for v in d.driver.variables:
        for t in v.targets:
            if t.bone_target in NAMES:
                t.bone_target = NAMES[t.bone_target]
            if t.data_path:
                t.data_path = rename_path(t.data_path, NAMES)
for m in LMESH:
    for g in m.vertex_groups:
        if g.name in NAMES:
            g.name = NAMES[g.name]
AFTER_PATHS = action_paths()
LOG["original_actions_changed"] = [n for n in ORIG_PATHS if ORIG_PATHS[n] != AFTER_PATHS.get(n)]
print("ORIG ACTIONS CHANGED:", LOG["original_actions_changed"], flush=True)

# ---------------------------------------------------------------- mirror constraint parameters
for pb in L.pose.bones:
    mirror_ik_limits(pb)
    for c in pb.constraints:
        if c.type == "TRANSFORM" and c.owner_space == "LOCAL":
            mirror_transform_constraint(c)
        elif c.type == "LIMIT_ROTATION" and c.owner_space == "LOCAL":
            mirror_limit_rotation(c)
# drivers whose value is a signed bone channel (vents: rotation_euler[0] -> sign +1)
LOG["driver_signs"] = [(d.data_path, d.array_index, fcurve_sign(d.data_path, d.array_index)) for d in L.animation_data.drivers]

# ---------------------------------------------------------------- verification: drive L with a mirrored copy of every right action
def pose_err(act_r, frames, tag):
    act_l = mirror_action(act_r, NAMES, "TMP_mirror_" + act_r.name)
    # object-level dial channels (constraints[...] on the rig object) are copied unchanged by mirror_action
    R.animation_data.action = act_r; R.animation_data.action_slot = act_r.slots[0]
    L.animation_data.action = act_l; L.animation_data.action_slot = act_l.slots[0]
    worst = {"bone": 0.0, "bone_name": None, "frame": None, "vert_mm": 0.0, "vert_obj": None, "normal_deg": 0.0}
    dg = bpy.context.evaluated_depsgraph_get()
    for f in frames:
        scn.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
        for pb in R.pose.bones:
            ml = L.pose.bones[NAMES[pb.name]].matrix
            mr = S4 @ pb.matrix @ S4
            e = max(abs(ml[i][j] - mr[i][j]) for i in range(3) for j in range(4))
            if e > worst["bone"]:
                worst.update(bone=e, bone_name=pb.name, frame=f)
        for o, m in zip(RMESH, LMESH):
            a = o.evaluated_get(dg).to_mesh(); b = m.evaluated_get(dg).to_mesh()
            n = len(a.vertices)
            assert n == len(b.vertices)
            vm = 0.0
            for i in range(0, n, 3):
                p = a.vertices[i].co; q = b.vertices[i].co
                vm = max(vm, (Vector((-p.x, p.y, p.z)) - q).length)
            nd = 0.0; nbad = 0; ncnt = 0
            for i in range(0, len(a.polygons), 3):
                pa = a.polygons[i]; pb_ = b.polygons[i]
                if pa.area < 1e-8:                                     # < 0.01 mm^2: normal undefined
                    continue
                na = pa.normal; nb = pb_.normal; ncnt += 1
                d = math.degrees(Vector((-na.x, na.y, na.z)).angle(nb, 0.0))
                nd = max(nd, d); nbad += d > 1.0
            cd = 0.0
            ca, cb_ = a.corner_normals, b.corner_normals              # flip_normals reverses corner order: match corners by vertex
            for i in range(0, len(a.polygons), 5):
                pa = a.polygons[i]; pb_ = b.polygons[i]
                mb = {b.loops[li].vertex_index: li for li in pb_.loop_indices}
                for li in pa.loop_indices:
                    u = ca[li].vector; w = cb_[mb[a.loops[li].vertex_index]].vector
                    if u.length > 0.5 and w.length > 0.5:
                        cd = max(cd, math.degrees(Vector((-u.x, u.y, u.z)).angle(w, 0.0)))
            o.evaluated_get(dg).to_mesh_clear(); m.evaluated_get(dg).to_mesh_clear()
            if vm * 1000 > worst["vert_mm"]:
                worst.update(vert_mm=vm * 1000, vert_obj=o.name)
            worst["normal_deg"] = max(worst["normal_deg"], nd)
            worst["corner_normal_deg"] = max(worst.get("corner_normal_deg", 0.0), cd)
            worst["faces_over_1deg"] = worst.get("faces_over_1deg", 0) + nbad
            worst["faces_checked"] = worst.get("faces_checked", 0) + ncnt
    L.animation_data.action = None
    bpy.data.actions.remove(act_l)
    return worst


VER = {}
for an, f1 in (("Combo3_Attack3", 45), ("Katana_GuardHold", 30), ("Katana_GuardHitHeavy", 20), ("Katana_GuardSlam", 21), ("Katana_Dash", 30)):
    VER[an] = pose_err(bpy.data.actions[an], [x * 0.5 for x in range(0, 2 * f1 + 1)] if an == "Combo3_Attack3" else list(range(0, f1 + 1)), an)
    print("MIRROR", an, json.dumps(VER[an]), flush=True)
LOG["mirror_check"] = VER

# helper-bone drive check on the mirror (cylinder length L vs R over Attack3)
R.animation_data.action = R_ACT; R.animation_data.action_slot = R_ACT.slots[0]
REF_AFTER = snap_right(REF_FRAMES)
LOG["right_unchanged_max"] = max(max(abs(REF_BEFORE[f][n][i][j] - REF_AFTER[f][n][i][j]) for i in range(4) for j in range(4))
                                 for f in REF_FRAMES for n in REF_BEFORE[f])
# normals outward sanity: fraction of faces whose normal points away from the bone axis centroid, R vs L
LOG["vertex_groups_L"] = {m.name: sorted(g.name for g in m.vertex_groups) for m in LMESH}
LOG["bones_L"] = [b.name for b in L.data.bones]
LOG["constraint_targets_not_L"] = [(pb.name, c.name) for pb in L.pose.bones for c in pb.constraints
                                   if getattr(c, "target", None) not in (None, L) or getattr(c, "pole_target", None) not in (None, L)]
LOG["subtargets_still_R"] = [(pb.name, c.name, getattr(c, "subtarget", "")) for pb in L.pose.bones for c in pb.constraints
                             if getattr(c, "subtarget", "").endswith(".R")]
LOG["drivers_ref_R"] = [d.data_path for d in L.animation_data.drivers for v in d.driver.variables for t in v.targets if t.id == R or ".R\"" in (t.data_path or "") or t.bone_target.endswith(".R")]
LOG["tris_L"] = {m.name: sum(len(p.vertices) - 2 for p in m.data.polygons) for m in LMESH}
L["dg_note"] = "X-mirror of RArm_Rig (CyberArm_v08b.blend). Rest R' = S R S, S = diag(-1,1,1). Built by ArtSource/Anim/Dagger/tools/dg_build_larm.py"
scn.frame_set(0)
json.dump(LOG, open(OUTJ, "w"), indent=1, default=str)
bpy.ops.wm.save_as_mainfile(filepath=OUT, copy=False)
print("DG_LARM_DONE", OUT, flush=True)
