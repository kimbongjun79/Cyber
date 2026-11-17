"""X-mirror of the v08b right arm into a left arm (LArm): rest bones, meshes, constraints, drivers and actions.

Mirror plane: world X = 0 (CAM_FP_Anim sits at x = 0 and looks +Y, so the plane is the camera's own vertical centre plane).
S = diag(-1, 1, 1).  Bone rest frames R' = S R S (Y axis = mirrored bone direction, X axis negated so the frame stays right-handed;
this is the frame Blender's Symmetrize builds).  With that frame the local pose rule is the standard flip rule:
  location (x, y, z) -> (-x, y, z);  quaternion (w, x, y, z) -> (w, x, -y, -z);  euler (x, y, z) -> (x, -y, -z);  scale unchanged.
Bone names: '.R' -> '.L'; names without a side suffix get '.L' appended (Mech_SleeveB -> Mech_SleeveB.L) so both arms can live in one
engine hierarchy without name clashes.  Meshes: vertices x -> -x and winding flipped (the meshes carry no custom split normals, so normals
follow the geometry and sharp_edge flags)."""
import re
import bpy
from mathutils import Matrix

S3 = Matrix(((-1, 0, 0), (0, 1, 0), (0, 0, 1)))
S4 = S3.to_4x4()
LOC_SIGN = (-1, 1, 1)
ROT_SIGN = (1, -1, -1)                  # euler x, y, z / swing-twist x, y(twist), z
BONE_RE = re.compile(r'pose\.bones\["([^"]+)"\]')


def lname(n):
    if n.endswith(".R"):
        return n[:-2] + ".L"
    if n.endswith(".L"):
        return n
    return n + ".L"


def rename_path(p, names):
    return BONE_RE.sub(lambda m: 'pose.bones["%s"]' % names.get(m.group(1), m.group(1)), p)


def fcurve_sign(path, idx):
    tail = path.rsplit(".", 1)[-1]
    if not path.startswith("pose.bones["):
        return 1.0
    if tail == "location":
        return LOC_SIGN[idx]
    if tail == "rotation_quaternion" or tail == "rotation_axis_angle":
        return -1.0 if idx in (2, 3) else 1.0
    if tail == "rotation_euler":
        return ROT_SIGN[idx]
    return 1.0


def channelbags(a):
    for ly in a.layers:
        for st in ly.strips:
            for cb in st.channelbags:
                yield cb


def mirror_action(src, names, new_name):
    old = bpy.data.actions.get(new_name)
    if old:
        bpy.data.actions.remove(old)
    a = src.copy(); a.name = new_name; a.use_fake_user = True
    for cb in channelbags(a):
        for g in cb.groups:
            g.name = names.get(g.name, g.name)
        for fc in cb.fcurves:
            s = fcurve_sign(fc.data_path, fc.array_index)
            fc.data_path = rename_path(fc.data_path, names)
            if s < 0:
                for k in fc.keyframe_points:
                    k.co[1] = -k.co[1]; k.handle_left[1] = -k.handle_left[1]; k.handle_right[1] = -k.handle_right[1]
            fc.update()
    a["dg_mirrored_from"] = src.name
    return a


def mirror_transform_constraint(c):
    sf = {"LOCATION": LOC_SIGN, "ROTATION": ROT_SIGN, "SCALE": (1, 1, 1)}[c.map_from]
    st = {"LOCATION": LOC_SIGN, "ROTATION": ROT_SIGN, "SCALE": (1, 1, 1)}[c.map_to]
    fs = {"LOCATION": "", "ROTATION": "_rot", "SCALE": "_scale"}[c.map_from]
    ts = {"LOCATION": "", "ROTATION": "_rot", "SCALE": "_scale"}[c.map_to]
    AX = "xyz"
    src_of = {d: getattr(c, "map_to_%s_from" % d).lower() for d in AX}
    fr = {a: (getattr(c, "from_min_%s%s" % (a, fs)), getattr(c, "from_max_%s%s" % (a, fs))) for a in AX}
    to = {d: (getattr(c, "to_min_%s%s" % (d, ts)), getattr(c, "to_max_%s%s" % (d, ts))) for d in AX}
    for a in AX:
        if sf[AX.index(a)] < 0:
            setattr(c, "from_min_%s%s" % (a, fs), -fr[a][1]); setattr(c, "from_max_%s%s" % (a, fs), -fr[a][0])
    for d in AX:
        a = src_of[d]; lo, hi = to[d]
        if sf[AX.index(a)] < 0:
            lo, hi = hi, lo
        k = st[AX.index(d)]
        setattr(c, "to_min_%s%s" % (d, ts), k * lo); setattr(c, "to_max_%s%s" % (d, ts), k * hi)


def mirror_limit_rotation(c):
    for a, s in zip("xyz", ROT_SIGN):
        if s < 0:
            lo, hi = getattr(c, "min_" + a), getattr(c, "max_" + a)
            setattr(c, "min_" + a, -hi); setattr(c, "max_" + a, -lo)


def mirror_ik_limits(pb):
    for a, s in zip("xyz", ROT_SIGN):
        if s < 0:
            lo, hi = getattr(pb, "ik_min_" + a), getattr(pb, "ik_max_" + a)
            setattr(pb, "ik_min_" + a, -hi); setattr(pb, "ik_max_" + a, -lo)
