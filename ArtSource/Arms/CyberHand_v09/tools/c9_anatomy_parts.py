# v08b parts: the forearm of tools/c9_forearm.py (structural frame around one exposed hydraulic press cylinder) + the v07 elbow (biceps /
# triceps) and hand extensor tendons, and the joint allowances of the attachment points
# (exec'd inside c9_build.py; uses its helpers and ANA / PT / HT / RS / SAT_AZ / HOSE_AZ / RH from c9_anatomy_rig.py).
# Every part is real geometry with one bone (weight 1.0).  Value layers: 1 satin plates, 2 gunmetal frame, 3 dark (core, hoses), 4 blue glow,
# 5 cavity, 6 edge light (lips, ridges, rails, pins, bolts), 7 bright metal (rods).
ANA_PARTS = []; ANA_LOG = {}
L_PLATE, L_FRAME, L_CORE, L_GLOW, L_CAV, L_EDGE, L_BRIGHT = 1, 2, 3, 4, 5, 6, 7


def solid(V, F):
    """closed mesh from polygons -> (V, T) with outward normals (recomputed) and triangles."""
    me = bpy.data.meshes.new("tmp_sd"); me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F]); me.update()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free(); V2, T2 = mesh_arrays(me); bpy.data.meshes.remove(me); return V2, T2


def add_ana(name, bone, TF, parts, group, zone, nested=False):
    """parts = [(V, T, layer or per-face array)] in TF mm coordinates -> one rigid part on `bone`."""
    Vs, Ts, Fs = [], [], []
    off = 0
    for V, T, lay in parts:
        Vs.append(V); Ts.append(T + off); off += len(V); Fs.append(np.full(len(T), lay) if np.isscalar(lay) else np.asarray(lay))
    U = np.vstack(Vs); T = np.vstack(Ts); FL = np.concatenate(Fs); c = 0.5 * (U.min(0) + U.max(0))
    PARTS[name] = dict(name=name, src="procedural", bone=bone, TF=M_np(TF), Uh=U, Th=T, Ul=U.copy(), Tl=T.copy(), group=group, grip=False,
                       kind="plate" if nested else "proc", fit="radial", box=[[float(U[:, i].min()), float(U[:, i].max())] for i in range(3)],
                       layer=None, fl=FL, sx=1.0, sz=1.0, spalm=1.0, sc=(float(c[0]), float(c[2])), dz=0.0, rs=1.0, roll=0.0, tilt=0.0,
                       ana=not nested, nested=nested, zone=zone)
    ANA_PARTS.append(name); ANA_LOG[name] = {"bone": bone, "tris": int(len(T)), "zone": zone}
    return PARTS[name]


def ring(p0, p1, r_out, r_in, seg=24):
    """closed annulus between p0 and p1 (any axis)."""
    o, a, u, w, L = frame_from(p0, p1); ang = np.linspace(0, 2 * np.pi, seg, endpoint=False); cs, sn = np.cos(ang), np.sin(ang)
    V = [o + a * L * t + r * (cs[:, None] * u + sn[:, None] * w) for t, r in ((0, r_out), (1, r_out), (1, r_in), (0, r_in))]
    V = np.vstack(V); T = []
    for k in range(4):
        a0, b0 = k * seg, ((k + 1) % 4) * seg
        for i in range(seg):
            j = (i + 1) % seg; T += [(a0 + i, b0 + i, b0 + j), (a0 + i, b0 + j, a0 + j)]
    return V, np.array(T)


def tube_path(o, a, u, w, L, cen, rad, ts, seg):
    """generic swept tube: centre cen(t) (3-vector), radius rad(t), t over ts; capped by fans."""
    ang = np.linspace(0, 2 * np.pi, seg, endpoint=False); cs, sn = np.cos(ang), np.sin(ang)
    rings = [cen(t) + rad(t) * (cs[:, None] * u + sn[:, None] * w) for t in ts]
    V = list(rings); T = []; nl = len(ts) - 1
    for k in range(nl):
        b0, b1 = k * seg, (k + 1) * seg
        for i in range(seg):
            j = (i + 1) % seg; T += [(b0 + i, b0 + j, b1 + j), (b0 + i, b1 + j, b1 + i)]
    n = (nl + 1) * seg
    V.append(cen(ts[0])[None]); T += [(n, (i + 1) % seg, i) for i in range(seg)]; n += 1
    V.append(cen(ts[-1])[None]); T += [(n, nl * seg + i, nl * seg + (i + 1) % seg) for i in range(seg)]
    return np.vstack(V), np.array(T)


def bundle(p0, p1, prof, t0, t1, nf=6, centre=True, seg=8, rings=16, twist=28.0, ring_r=None, fr=None):
    """fibre bundle along p0 -> p1 (v07 biceps / triceps sheaths): nf fibres of radius fr(t) on a ring of radius ring_r(t) around the axis."""
    o, a, u, w, L = frame_from(p0, p1); ts = np.linspace(t0, t1, rings); out = []
    for k in range(nf + (1 if centre and ring_r is None else 0)):
        if k < nf:
            def cen(t, k=k):
                phi = 2 * np.pi * k / nf + math.radians(twist) * t
                rr = ring_r(t) if ring_r is not None else 2.0 * prof(t) / 3.0
                return o + a * L * t + rr * (math.cos(phi) * u + math.sin(phi) * w)
        else:
            def cen(t):
                return o + a * L * t
        rad = (lambda t: fr(t)) if ring_r is not None else (lambda t: prof(t) / 3.0)
        out.append(tube_path(o, a, u, w, L, cen, rad, ts, seg))
    return merge(*out)


def classify_flat(V, T, top, base):
    tri = V[T]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-12)
    FL = np.full(len(T), L_CAV); FL[(n[:, 2] > 0.9) & (np.abs(tri[:, :, 2].mean(1) - top) < 0.12)] = base; FL[(n[:, 2] > 0.3) & (n[:, 2] <= 0.9)] = L_EDGE
    return FL


AJ = []          # joint allowances for the attachment points (same rule as tools/c9_check.py: within r_allow of the posed pivot)


def allow(name, parent, child, p_arm, r):
    AJ.append(dict(name="Ana~" + name, parent=parent, child=child, pivot=[float(x) for x in p_arm], axis=[0.0, 0.0, 1.0], r_allow=r, pin_half=0.0,
                   pin_r=0.0, pin_k=1.0))


def tfa_arm(p):
    return (TFA @ Vector((p[0] * MM, p[1] * MM, p[2] * MM)))[:]


def twrap(V, Rref, Rfun, roll=0.0):
    """flat (x = arc length at Rref, y = forearm y, z outward) -> forearm frame, radius Rfun(y) + z, centred on azimuth roll (rad)."""
    th = -V[:, 0] / Rref; r = Rfun(V[:, 1]) + V[:, 2]
    X = r * np.sin(th); Z = -r * np.cos(th); c, s = math.cos(roll), math.sin(roll)
    return np.stack([c * X + s * Z, V[:, 1], -s * X + c * Z], 1)


def strip(p0, p1, w, z0, z1):
    """straight flat bar (flat frame) from p0 to p1 (x, y), width w, depth z0..z1 -> (V, T) closed prism."""
    p0 = np.array(p0, float); p1 = np.array(p1, float); d = p1 - p0; d /= np.linalg.norm(d); n = np.array([-d[1], d[0]]) * 0.5 * w
    poly = [p0 + n, p1 + n, p1 - n, p0 - n]
    V = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    F = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return solid(V, F)


def box_at(c, rad_dir, tan_dir, ax_dir, hr, ht, ha):
    """box centred at c with half sizes along the radial / tangential / axial directions."""
    V = [c + sr * hr * rad_dir + st * ht * tan_dir + sa * ha * ax_dir for sr in (-1, 1) for st in (-1, 1) for sa in (-1, 1)]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return solid(np.array(V), F)


def strip_line(p0, p1, nrm, w, h):
    """thin bar from p0 to p1 lying on a surface with normal nrm: width w, height h (sight-glass line)."""
    d = (p1 - p0) / np.linalg.norm(p1 - p0); s = np.cross(d, nrm); s /= np.linalg.norm(s); L = float(np.linalg.norm(p1 - p0))
    return box_at(0.5 * (p0 + p1) + nrm * 0.5 * h, nrm, s, d, 0.5 * h, 0.5 * w, 0.5 * L)


# ---------------------------------------------------------------- v08b forearm
exec(open(os.path.join(ROOT, "tools", "c9_common.py")).read())
exec(open(os.path.join(ROOT, "tools", "c9_i%d_parts.py" % IDEA)).read())

# ---------------------------------------------------------------- elbow (v07): biceps sheath around the piston, triceps rod + sheath + levers
TUi = np.linalg.inv(M_np(TUA))
aUa = np.array(RB["Mech_PistonAnchorU"].head_local[:]); aFa = np.array(RB["Mech_PistonAnchorF"].head_local[:])
aU = (TUi @ np.append(aUa, 1.0))[:3] / MM; aF = (TUi @ np.append(aFa, 1.0))[:3] / MM; Lb = float(np.linalg.norm(aF - aU))
Vb, Tb = bundle(aU, aF, None, 0.08, 0.92, nf=12, ring_r=lambda t: 7.2 + 1.1 * math.sin(math.pi * t), fr=lambda t: 0.7 + 0.4 * math.sin(math.pi * t),
                rings=14, twist=0.0)
db = (aF - aU) / Lb
add_ana("Biceps", "Mech_Ana_Bic", TUA, [(Vb, Tb, L_FRAME), (*ring(aU + db * Lb * 0.05, aU + db * Lb * 0.09, 8.3, 6.3, 24), L_EDGE),
                                         (*ring(aU + db * Lb * 0.91, aU + db * Lb * 0.95, 8.3, 6.3, 24), L_EDGE)], "CA8_UpperArm", "upper")
allow("Bic~U", "Mech_ElbowHubU", "Mech_Ana_Bic", aUa, 9.0); allow("Bic~F", "Mech_Ana_Bic", "Mech_ElbowHubF", aFa, 9.0)
allow("Bic~Barrel", "Mech_Ana_Bic", "Mech_PistonBarrel", aUa, 9.0); allow("Bic~Rod", "Mech_Ana_Bic", "Mech_PistonRod", aFa, 9.0)
tUa = np.array(RB["Mech_Ana_TriP"].head_local[:]); tFa = np.array(RB["Mech_Ana_TriD"].head_local[:])
tU = (TUi @ np.append(tUa, 1.0))[:3] / MM; tF = (TUi @ np.append(tFa, 1.0))[:3] / MM
Dt = []
for P in POSES:
    WU = P["W"]["Mech_ElbowHubU"]; WF = P["W"]["Mech_ElbowHubF"]
    Dt.append(np.linalg.norm((WU @ np.append(tUa, 1.0))[:3] - (WF @ np.append(tFa, 1.0))[:3]) / MM)
Dmin, Dmax = min(Dt), max(Dt); LT = min(Dmin - 5.0, 0.5 * Dmax + 8.0); Lt = float(np.linalg.norm(tF - tU)); dt = (tF - tU) / Lt
add_ana("Triceps_Tube", "Mech_Ana_TriP", TUA, [(*cyl(tU, tU + dt * LT, 2.8, 14, cap0=True, cap1=False), L_PLATE), (*sphere(tU, 3.4, 2), L_EDGE)],
        "CA8_UpperArm", "upper")
add_ana("Triceps_Rod", "Mech_Ana_TriD", TUA, [(*cyl(tF, tF - dt * LT, 1.8, 12), L_BRIGHT), (*sphere(tF, 3.4, 2), L_EDGE)], "CA8_UpperArm", "upper")
Vt, Tt = bundle(tU, tF, None, 0.13, 0.87, nf=10, ring_r=lambda t: 5.6 + 0.9 * math.sin(math.pi * t), fr=lambda t: 0.8 + 0.4 * math.sin(math.pi * t),
                rings=12, twist=0.0)
add_ana("Triceps", "Mech_Ana_TriS", TUA, [(Vt, Tt, L_FRAME), (*ring(tU + dt * Lt * 0.10, tU + dt * Lt * 0.14, 7.0, 4.3, 20), L_EDGE),
                                          (*ring(tU + dt * Lt * 0.86, tU + dt * Lt * 0.90, 7.0, 4.3, 20), L_EDGE)], "CA8_UpperArm", "upper")
TFf = np.linalg.inv(M_np(TFA)); tFf = (TFf @ np.append(tFa, 1.0))[:3] / MM; tUu = tU
add_ana("Triceps_LeverF", "Mech_ElbowHubF", TFA, [(*cyl(tFf + np.array([3.6, 0, 0]), (-35.5, -2.0, 0.0), 2.6, 12), L_FRAME)], "CA8_Elbow", "upper")
add_ana("Triceps_MountU", "Mech_ElbowHubU", TUA, [(*cyl(tUu + np.array([3.6, 0, 0]), (-38.0, tUu[1], tUu[2]), 2.6, 12), L_FRAME)], "CA8_UpperArm", "upper")
allow("TriP~U", "Mech_ElbowHubU", "Mech_Ana_TriP", tUa, 6.0); allow("TriD~F", "Mech_ElbowHubF", "Mech_Ana_TriD", tFa, 6.0)
allow("TriS~U", "Mech_ElbowHubU", "Mech_Ana_TriS", tUa, 9.0); allow("TriS~F", "Mech_Ana_TriS", "Mech_ElbowHubF", tFa, 9.0)
allow("TriS~P", "Mech_Ana_TriP", "Mech_Ana_TriS", tUa, 9.0); allow("TriS~D", "Mech_Ana_TriS", "Mech_Ana_TriD", tFa, 9.0)
ANA_LOG["triceps"] = {"dist_range_mm": [round(Dmin, 1), round(Dmax, 1)], "tube_rod_length_mm": round(LT, 1)}
ANA_LOG["biceps"] = {"rest_length_mm": round(Lb, 1)}

# ---------------------------------------------------------------- hand (v07): extensor tendons sliding through guide rings
for k, src in HAND_T:
    p0, p1 = HT[k]; d = (p1 - p0) / np.linalg.norm(p1 - p0)
    add_ana("HandTendon_" + k, "Mech_Ana_HT_" + k, TH, [(*cyl(p0, p1, 1.0, 8, step=6.0), L_BRIGHT), (*cyl(p0, p0 + d * 2.5, 1.4, 10), L_EDGE),
                                                        (*cyl(p1 - d * 2.5, p1, 1.4, 10), L_EDGE)], "CA8_Hand", "hand")
    gp = []
    for s in (13.1, 29.1):
        q = p0 + d * s; gp.append((*ring(q, q + d * 1.8, 2.5, 1.6, 14), L_EDGE))
        gp.append((*cyl(q + d * 0.9 + np.array([0, 0, 2.3]), q + d * 0.9 + np.array([0, 0, 2.2 + 2.6]), 0.9, 8), L_FRAME))
    add_ana("HandGuide_" + k, "Hand.R", TH, gp, "CA8_Hand", "hand")

JOINTS.extend(AJ)
for j in AJ:
    j["pivot"] = [float(x) for x in j["pivot"]]
ADJ = {frozenset((j["parent"], j["child"])) for j in JOINTS}
LOG["anatomy"]["parts"] = ANA_LOG; LOG["anatomy"]["joint_allowances"] = [{k: j[k] for k in ("name", "parent", "child", "r_allow")} for j in AJ]
say("anatomy parts", len(ANA_PARTS), sum(len(PARTS[n]["Tl"]) for n in ANA_PARTS), "tris")
