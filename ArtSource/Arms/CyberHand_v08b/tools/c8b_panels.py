# v05 procedural armor panels (exec'd inside c8b_build.py; uses bpy, bmesh, np, math, scn, mesh_arrays, merge).
# A panel is built flat in its own frame - x across [-W/2, W/2], y along [0, L], z outward (base face z = 0) - from real geometry:
#   stacked slabs (base + 1-2 raised steps, 0.8-1.4 mm each) with rounded corners (bevel by edge weight) and chamfered edges (angle bevel),
#   V / U grooves and vent slots cut by an EXACT boolean, rivets (small cylinders) added on top;
# then sliced across x and either arched (finger / hand plates: edges lowered) or wrapped onto a cylinder (forearm shells, cuff, lames).
# Every panel gets its own variant (seeded by its name) so no two plates are the same.
import zlib
PANEL_LOG = {}
DECOR = False      # v07: no surface pattern (cross / long grooves, vent slots, rivets) - the plates keep their steps and chamfers; pad grip ribs stay


def _from_pydata(name, V, F):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F]); me.update()
    return me


def _eval_arrays(ob):
    dg = bpy.context.evaluated_depsgraph_get(); oe = ob.evaluated_get(dg); m = oe.to_mesh(); V, T = mesh_arrays(m); oe.to_mesh_clear()
    return V, T


def _drop(ob):
    me = ob.data; bpy.data.objects.remove(ob, do_unlink=True)
    if me.users == 0:
        bpy.data.meshes.remove(me)


def slab(x0, x1, y0, y1, z0, z1, rc_back=0.0, rc_front=0.0, chamfer=0.3, cap=0.3):
    """box with rounded vertical corners (back / front radius) and chamfered edges (width <= cap x height) -> (V, T)."""
    V = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = _from_pydata("tmp_slab", V, F)
    lim = 0.49 * min(x1 - x0, y1 - y0)
    rc_back, rc_front = min(rc_back, lim), min(rc_front, lim)
    rcm = max(rc_back, rc_front, 1e-4)
    att = me.attributes.new("bevel_weight_edge", "FLOAT", "EDGE"); w = []
    for e in me.edges:
        a, b = (me.vertices[i].co for i in e.vertices)
        if abs(a.x - b.x) < 1e-6 and abs(a.y - b.y) < 1e-6:
            w.append((rc_front if a.y > 0.5 * (y0 + y1) else rc_back) / rcm)
        else:
            w.append(0.0)
    att.data.foreach_set("value", w)
    ob = bpy.data.objects.new("tmp_slab", me); scn.collection.objects.link(ob)
    if rcm > 0.05:
        m1 = ob.modifiers.new("R", "BEVEL"); m1.limit_method = "WEIGHT"; m1.width = rcm; m1.segments = 4; m1.affect = "EDGES"
    if chamfer > 0:
        m2 = ob.modifiers.new("C", "BEVEL"); m2.limit_method = "ANGLE"; m2.angle_limit = math.radians(40); m2.width = min(chamfer, cap * (z1 - z0))
        m2.segments = 1
    out = _eval_arrays(ob); _drop(ob)
    return out


def prism_groove(axis, pos, a0, a1, ztop, depth, kind="V"):
    """cutter along `axis` ('x' or 'y') at `pos` on the other axis, spanning a0..a1, cutting `depth` below ztop."""
    if kind == "V":
        h = depth + 0.6
        sec = [(pos, ztop - depth), (pos + h * 0.9, ztop + 0.6), (pos - h * 0.9, ztop + 0.6)]     # (other, z)
        V, F = [], []
        for a in (a0, a1):
            for o, z in sec:
                V.append((a, o, z) if axis == "x" else (o, a, z))
        F = [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
        if axis == "x":                                                     # (x, other, z) is a mirror of (other, y, z): flip the winding
            F = [tuple(reversed(f)) for f in F]
        me = _from_pydata("tmp_cut", V, F); ob = bpy.data.objects.new("tmp_cut", me); scn.collection.objects.link(ob)
        out = _eval_arrays(ob); _drop(ob); return out
    r = 0.6 + 0.5 * depth                                                   # U groove: cylinder
    zc = ztop + r - depth
    p0 = (a0, pos, zc) if axis == "x" else (pos, a0, zc); p1 = (a1, pos, zc) if axis == "x" else (pos, a1, zc)
    return cyl(p0, p1, r, 10, step=1e3)


def rivet(x, y, ztop, r=0.6, h=0.45):
    return cyl((x, y, ztop - 0.3), (x, y, ztop + h), r, 10, step=1e3)


def boolean_cut(parts, cutters):
    V, T = merge(*parts)
    if not cutters:
        return V, T
    Vc, Tc = merge(*cutters)
    a = bpy.data.objects.new("tmp_A", _from_pydata("tmp_A", V, T)); scn.collection.objects.link(a)
    c = bpy.data.objects.new("tmp_C", _from_pydata("tmp_C", Vc, Tc)); scn.collection.objects.link(c); c.hide_render = True
    m = a.modifiers.new("B", "BOOLEAN"); m.operation = "DIFFERENCE"; m.solver = "EXACT"; m.object = c; m.use_self = True
    V2, T2 = _eval_arrays(a); _drop(a); _drop(c)
    if len(T2) < 0.5 * len(T):                                              # failed boolean -> keep the uncut stack
        PANEL_LOG.setdefault("_boolean_fallbacks", 0); PANEL_LOG["_boolean_fallbacks"] += 1
        return V, T
    return V2, T2


def slice_x(V, T, step):
    me = _from_pydata("tmp_sl", V, T); bm = bmesh.new(); bm.from_mesh(me)
    x0, x1 = V[:, 0].min(), V[:, 0].max()
    for x in np.arange(math.ceil(x0 / step) * step, x1, step):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(float(x), 0, 0), plane_no=(1, 0, 0))
    bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free()
    V2, T2 = mesh_arrays(me); bpy.data.meshes.remove(me)
    return V2, T2




def submesh(V, T, m):
    Ts = T[m]; used = np.unique(Ts); remap = -np.ones(len(V), np.int64); remap[used] = np.arange(len(used))
    return V[used], remap[Ts]


def planar(V, T, deg=1.5):
    """limited dissolve of coplanar faces (slivers from the boolean / slicing) and re-triangulation: same shape, far fewer triangles."""
    me = _from_pydata("tmp_pl", V, T); bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(deg), use_dissolve_boundaries=False, verts=bm.verts[:], edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me); bm.free(); V2, T2 = mesh_arrays(me); bpy.data.meshes.remove(me)
    return V2, T2


def planar_by_label(V, T, FL, deg=1.5):
    out, fl = [], []
    for k in np.unique(FL):
        Vs, Ts = submesh(V, T, FL == k); Vs, Ts = planar(Vs, Ts, deg); out.append((Vs, Ts)); fl.append(np.full(len(Ts), int(k)))
    V2, T2 = merge(*out)
    return V2, T2, np.concatenate(fl)


def finish(V, T, FL, step):
    """slice the plate faces across x every `step` mm (so arch / wrap bend them smoothly); rivets kept as they are."""
    m = FL == 1
    Vp, Tp = submesh(V, T, m); Vp, Tp = slice_x(Vp, Tp, step)
    if (~m).any():
        Vr, Tr = submesh(V, T, ~m); V2, T2 = merge((Vp, Tp), (Vr, Tr)); FL2 = np.concatenate([np.ones(len(Tp), int), np.full(len(Tr), 2)])
    else:
        V2, T2, FL2 = Vp, Tp, np.ones(len(Tp), int)
    return V2, T2, FL2
def panel(name, W, L, t0, kind="lame", steps=(1.0,), rc=(1.0, 1.0), tip=False, ribs=False):
    """flat panel with a per-name variant. Returns V, T, face layer (1 plate, 2 rivets), variant record."""
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    x0, x1 = -0.5 * W, 0.5 * W
    rcb, rcf = rc
    if tip:
        rcf = 0.46 * W
    parts = [slab(x0, x1, 0.0, L, 0.0, t0, rcb, rcf, chamfer=0.35)]
    var = {"W": round(W, 2), "L": round(L, 2), "base_t": round(t0, 2), "steps": []}
    z = t0; isl = (x0, x1, 0.0, L)
    for k, h in enumerate(steps):                                           # raised steps, each inset from the one below
        mx = (0.10 + 0.12 * rng.random()) * W if kind != "shell" else (0.05 + 0.05 * rng.random()) * W
        my0 = (0.08 + 0.14 * rng.random()) * L; my1 = (0.06 + 0.16 * rng.random()) * L
        if tip and k == 0:
            my1 = 0.02 * L
        a0, a1, b0, b1 = isl[0] + mx, isl[1] - mx, isl[2] + my0, isl[3] - my1
        if a1 - a0 < 2.0 or b1 - b0 < 3.0:
            break
        shape = rng.choice(["round", "chamfer", "notch"])
        r_b = 0.4 * (a1 - a0) if shape == "round" else 0.6
        r_f = (0.46 * (a1 - a0) if tip else (0.25 * (a1 - a0) if shape != "chamfer" else 0.3))
        parts.append(slab(a0, a1, b0, b1, z - 0.05, z + h, r_b, r_f, chamfer=0.3 if shape == "chamfer" else 0.2))
        var["steps"].append({"h": round(h, 2), "inset_x": round(mx, 2), "inset_y": [round(my0, 2), round(my1, 2)], "shape": str(shape)})
        if shape == "notch" and a1 - a0 > 6 and k == len(steps) - 1:       # split the top step by a gap along y (two raised rails)
            parts[-1] = merge(slab(a0, 0.5 * (a0 + a1) - 0.6, b0, b1, z - 0.05, z + h, r_b * 0.5, r_f * 0.5, 0.2),
                              slab(0.5 * (a0 + a1) + 0.6, a1, b0, b1, z - 0.05, z + h, r_b * 0.5, r_f * 0.5, 0.2))
            var["steps"][-1]["split"] = True
        z += h; isl = (a0, a1, b0, b1)
    cutters = []; grooves = []
    ng = int(rng.integers(1, 4)) if (kind != "pad" and DECOR) else 0
    for g in range(ng):                                                     # cross grooves (V or U) on the top step / base
        kindg = str(rng.choice(["V", "U"])); yy = float(isl[2] + (0.2 + 0.6 * rng.random()) * (isl[3] - isl[2]))
        cutters.append(prism_groove("x", yy, x0 - 1, x1 + 1, z, 0.55 if kindg == "V" else 0.45, kindg)); grooves.append(("x", kindg, round(yy, 1)))
    if DECOR and rng.random() < 0.6 and kind != "pad":                     # one long groove along y
        xx = float((rng.random() - 0.5) * 0.4 * (isl[1] - isl[0]))
        cutters.append(prism_groove("y", xx, -1.0, L + 1.0, z, 0.5, "V")); grooves.append(("y", "V", round(xx, 1)))
    if kind == "pad":                                                       # grip ribs across the pad
        for yy in np.linspace(0.18 * L, 0.82 * L, 5):
            cutters.append(prism_groove("x", float(yy), x0 - 1, x1 + 1, t0, 0.45, "V")); grooves.append(("x", "V", round(float(yy), 1)))
    nslot = int(rng.integers(0, 4)) if (kind in ("lame", "shell", "hand") and DECOR) else 0
    slots = []
    if nslot and isl[1] - isl[0] > 5:
        sw = 0.9 + 0.4 * rng.random(); sl = min(0.3 * (isl[3] - isl[2]), 7.0 + 6 * rng.random())
        along = rng.random() < 0.5
        for s in range(nslot):
            if along:
                cx = isl[0] + (s + 1) * (isl[1] - isl[0]) / (nslot + 1); cy = isl[2] + 0.5 * (isl[3] - isl[2])
                cutters.append(slab(cx - 0.5 * sw, cx + 0.5 * sw, cy - 0.5 * sl, cy + 0.5 * sl, z - 0.9, z + 1.0, 0.49 * sw, 0.49 * sw, 0.0))
            else:
                cy = isl[2] + (s + 1) * (isl[3] - isl[2]) / (nslot + 1); cx = 0.0; ll = min(sl, 0.6 * (isl[1] - isl[0]))
                cutters.append(slab(cx - 0.5 * ll, cx + 0.5 * ll, cy - 0.5 * sw, cy + 0.5 * sw, z - 0.9, z + 1.0, 0.49 * sw, 0.49 * sw, 0.0))
        slots = {"n": nslot, "w": round(sw, 2), "len": round(sl, 2), "along_y": bool(along)}
    V, T = boolean_cut(parts, cutters)
    riv = []                                                                # rivets on the base margin around the first step
    nr = int(rng.choice([0, 2, 4])) if (kind in ("lame", "hand", "shell", "edge") and DECOR) else 0
    if kind in ("hand", "shell") and DECOR:
        nr = int(rng.choice([4, 6]))
    if nr and steps:
        mxr = 0.5 * (isl[0] - x0) if len(var["steps"]) else 0.2 * W
        cand = [(x0 + max(1.4, 0.45 * (W * 0.12)), 0.18 * L), (x1 - max(1.4, 0.45 * (W * 0.12)), 0.18 * L), (x0 + max(1.4, 0.06 * W), 0.82 * L),
                (x1 - max(1.4, 0.06 * W), 0.82 * L), (x0 + max(1.4, 0.06 * W), 0.5 * L), (x1 - max(1.4, 0.06 * W), 0.5 * L)]
        rr = 0.55 if kind in ("lame", "edge") else 0.8
        for (x, y) in cand[:nr]:
            riv.append(rivet(x, y, t0, rr, 0.35 + 0.15 * rr))
    FL = np.ones(len(T), int)
    if riv:
        Vr, Tr = merge(*riv); FL = np.concatenate([FL, np.full(len(Tr), 2)]); V, T = merge((V, T), (Vr, Tr))
    var.update(grooves=grooves, slots=slots, rivets=len(riv), height=round(z, 2))
    PANEL_LOG[name] = var
    return V, T, FL, var


def arch(V, W, drop):
    V = V.copy(); V[:, 2] -= drop * (2.0 * V[:, 0] / W) ** 2; return V


def wrap(V, R, roll=0.0):
    """flat panel (x = arc length at radius R, z outward) onto a cylinder about Y, centred on -Z, then rolled about Y."""
    th = -V[:, 0] / R; r = R + V[:, 2]                                       # x -> -theta keeps the winding (outward normals)
    X = r * np.sin(th); Z = -r * np.cos(th)
    c, s = math.cos(roll), math.sin(roll)
    return np.stack([c * X + s * Z, V[:, 1], -s * X + c * Z], 1)
