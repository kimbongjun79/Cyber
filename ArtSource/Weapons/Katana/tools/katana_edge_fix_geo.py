# Katana_Cyber_v01 edge + spine fix, step 1 (geometry). Run the passes PASS = 'edge', 'back', 'cap' in this order:
#   background: blender -b ... Katana_Cyber_v01.blend --python tools/katana_bg_run.py -- geo:edge geo:back geo:cap
#   MCP safe mode (no imports / argv): send katana_edge_fix_lib.py + "PASS = '...'" + this file.
# 'edge' restarts from mesh 'Katana_Cyber_v01_mesh_PreEdgeFix' (the surface-fix result, fake user); 'back' and 'cap'
# continue on 'Katana_Cyber_v01_mesh'. Faces made here carry the face attribute 'edgefix_new' until the cap pass;
# back-strip faces carry 'spinefix_strip' until katana_surface_fix_finalize.py materials().
#
# Cause (diagnosed 2026-11-10): the VARCO cutting edge was a single zig-zag vertex chain; katana_deform.py pushed
# each edge vertex to x = +-0.25 mm by the sign it happened to have, so the 0.5 mm edge flat was bridged by random
# triangles (normals swinging from -y to +-x) and verts within ~1.5 mm of the edge kept generator dents (up to
# 0.33 mm). The back (mune) top flat had the same zig-zag corners: its top verts kept random x between the corners
# (katana_deform keeps the VARCO ratio there), the corner edges were sharp + bevel-weighted, so the corner
# highlight broke into dashes.
# Fix per ridge ('edge', 'back'): delete the faces touching the ridge zone (d < D_DEL from the ridge outline in the
# blade plane), fill it again with a structured strip - two corner lines at x = +-a(t), a holding line HOLD mm up
# each bevel/shoulder (on the wide back flat also a holding line HOLD_TOP inside each corner and a centre line),
# constrained Delaunay to the untouched VARCO boundary, CDT pairs joined to quads - and put dented bevel verts back
# on the fitted bevel / shoulder plane.
# 'cap': the VARCO point was a 2 mm thick blunt stub with jagged facets (last ~6 mm): everything past a cut CAP_LEN
# mm before the point is replaced by a lofted cap - the cut section is carried along the edge curve and the VARCO
# back outline to a single point vertex on the centre plane (VARCO tip position in the blade plane).
PASSES = {
    # D_DEL: ridge zone that is rebuilt, mm; HOLD: holding line; A_FIXED: flat half-width (None = fitted);
    # FIT_D: depth window for the bevel/shoulder plane fit; DENT_MAX: bevel verts put back on the plane up to this
    # depth; CENTER: centre line on the flat (wide back flat, split into a +x and a -x half for UVs);
    # SYM: one plane fit for both sides (katana_deform.half_profile is symmetric); HOLD_TOP: holding line on the
    # flat this far inside each corner (None = none; keeps the wide back flat flat and the corner highlight narrow);
    # OWN_UV: None = the strip extends the neighbouring VARCO blade islands (affine fit, edge strip). The back strip
    # gets its own islands instead: the VARCO islands are sheared along their jagged back outline, so any extension
    # of them folded (affine: root / kissaki, pinned LSCM: z ~ 604). The strip is cut every PIECE mm, each piece is
    # unrolled in its (t, w) coordinates at TEXEL_MM and packed into free atlas space (MARGIN px);
    # katana_spine_fix_tex.py transfers the old texels by 3D position.
    'edge': dict(D_DEL=0.9, HOLD=0.3, A_FIXED=0.25, FIT_D=(1.2, 6.0), DENT_MAX=4.0, CENTER=False, SYM=False,
                 HOLD_TOP=None, OWN_UV=None),
    'back': dict(D_DEL=0.6, HOLD=0.3, A_FIXED=None, FIT_D=(0.15, 2.0), DENT_MAX=2.0, CENTER=True, SYM=True,
                 HOLD_TOP=0.3, OWN_UV=dict(PIECE=60.0, MARGIN=16)),
}
STEP_T = 3.0       # mm, station spacing along the ridge
TIP_CAP = 3.0      # mm before the point where the edge strip stops (inside the cap, so the cut crosses clean strip)
BACK_PAST_CUT = 4.0  # mm, the back strip runs this far past the cap cut
CAP_LEN = 16.0     # mm of edge arc length rebuilt as the lofted point cap
CAP_RINGS = 10     # loft rings (incl. the cut section), then a fan to the point vertex
CAP_KEEP = 1.5     # mm of the edge zone whose depth / bevel plane the cap keeps until it narrows
CAP_UV_PX = (1840, 24)   # free atlas cell for the cap island (4K px, x, y of the top-left corner)
CAP_CELL = 340     # px, cell size incl. a 16 px margin on every side
SHOULDER_FRAC = 0.08  # back: shoulder-plane fit / dent window ends at this fraction of the local blade width
TEXEL_MM = 11.75   # atlas texel density, px/mm at 4K (blade islands 11.75)
STUB_R = 6.0       # mm, the blunt VARCO stub at the point; its verts are not used to fit the bevel plane
Z_RING = 66.0      # bisect ring of the surface fix; rings 64/66 are moved in pairs
A_EDGE = 0.25      # mm, edge half-thickness of katana_deform.half_profile
BACK_Z_END = 752.0  # mm, the rough back outline is traced up to here

pre = bpy.data.meshes['Katana_Cyber_v01_mesh_PreEdgeFix']
dst = bpy.data.meshes['Katana_Cyber_v01_mesh']
ob = bpy.data.objects['Katana_Cyber_v01']
bm = bmesh.new(); bm.from_mesh(pre if PASS == 'edge' else dst)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
uvl = bm.loops.layers.uv['UV_Post']
pl = bm.faces.layers.int.get('part_id')
dl = bm.verts.layers.deform.verify()
# face layers (created before any face is kept in a Python container: adding a layer re-wraps faces)
isl_l = bm.faces.layers.int.new('edgefix_isl')   # temporary: UV island id, survives the bmesh ops below
tag = bm.faces.layers.int.new('edgefix_pass')    # temporary: faces made by this pass
newl = bm.faces.layers.int.get('edgefix_new') or bm.faces.layers.int.new('edgefix_new')   # all passes
# back strip faces (own islands) for katana_spine_fix_texmap.py; removed by katana_surface_fix_finalize materials()
strip_l = bm.faces.layers.int.get('spinefix_strip') or bm.faces.layers.int.new('spinefix_strip')
G_HARD = ob.vertex_groups['VG_HardSurface'].index

# source outline data always from the pre-fix mesh
bm0 = bmesh.new(); bm0.from_mesh(pre); bm0.verts.ensure_lookup_table()
ids0 = blade_vert_ids(bm0)
P = [mm(bm0.verts[i]) for i in ids0]
tipv = None
for i in ids0:
    if tipv is None or bm0.verts[i].co.z > bm0.verts[tipv].co.z:
        tipv = i
TIP = mm(bm0.verts[tipv])
bm0.free()
C_EDGE, ntips = refine_edge(rough_edge(P, (TIP[1], TIP[2])), P)
print('PASS %s: edge curve L %.2f mm (%d edge verts)' % (PASS, C_EDGE['L'], ntips))
ids = blade_vert_ids(bm)


def island_ids():
    """Union-find of faces sharing an edge with identical UVs -> face layer isl_l; big blade islands per side."""
    par = list(range(len(bm.faces)))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    bm.faces.ensure_lookup_table()
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) != 2:
            continue
        same = True
        for v in e.verts:
            uv0 = uv1 = None
            for l in lf[0].loops:
                if l.vert == v:
                    uv0 = l[uvl].uv.copy()
            for l in lf[1].loops:
                if l.vert == v:
                    uv1 = l[uvl].uv.copy()
            if (uv0 - uv1).length > 1e-6:
                same = False
        if same:
            ra, rb = find(lf[0].index), find(lf[1].index)
            if ra != rb:
                par[ra] = rb
    for f in bm.faces:
        f[isl_l] = find(f.index)
    area, nx, zr = {}, {}, {}
    for f in bm.faces:
        k = f[isl_l]
        if f[pl] != 0:
            continue
        area[k] = area.get(k, 0.0) + f.calc_area() * 1e6
        nx[k] = nx.get(k, 0.0) + f.normal.x * f.calc_area()
        zc = f.calc_center_median().z * 1000.0
        lo, hi = zr.get(k, (1e9, -1e9))
        zr[k] = (min(lo, zc), max(hi, zc))
    big = [k for k in area if area[k] > 1000.0]
    seg = {1: [], -1: []}
    for k in big:
        seg[1 if nx[k] > 0 else -1].append((zr[k][0], k))
    for sg in (1, -1):
        seg[sg] = [k for z0, k in sorted(seg[sg])]
    return big, nx, seg


def edge_dir(f, e):
    for l in f.loops:
        if l.edge == e:
            return (l.vert, l.link_loop_next.vert)


def fix_winding(faces):
    """Propagate the winding of the faces not made by this pass onto `faces`."""
    done = set(f for f in bm.faces if not f[tag])
    todo = list(faces)
    nflip = 0
    while todo:
        rest = []
        for f in todo:
            ref = None
            for e in f.edges:
                for g in e.link_faces:
                    if g is not f and g in done:
                        ref = (e, g)
                        break
                if ref:
                    break
            if ref is None:
                rest.append(f)
                continue
            e, g = ref
            if edge_dir(f, e) == edge_dir(g, e):
                f.normal_flip()
                nflip += 1
            done.add(f)
        if len(rest) == len(todo):
            print('WARNING faces not reached by winding propagation', len(rest))
            break
        todo = rest
    print('winding fixed on new faces', nflip)


def mark_seams(faces):
    n = 0
    for f in faces:
        for e in f.edges:
            lf = e.link_faces
            sm = False
            if len(lf) == 2:
                for v in e.verts:
                    u0 = [l[uvl].uv for l in lf[0].loops if l.vert == v][0]
                    u1 = [l[uvl].uv for l in lf[1].loops if l.vert == v][0]
                    if (u0 - u1).length > 1e-6:
                        sm = True
            e.seam = sm          # builtin 'uv_seam' (bmesh has no generic layer for it); LSCM cuts islands here
            n += sm
    print('seam edges on new faces', n)


def write_mesh(faces, extra_band=()):
    """Smooth normals for the new verts (out of VG_HardSurface), band vertex group, write."""
    bm.verts.index_update()
    band = set(v.index for f in faces for v in f.verts)
    for v in extra_band:
        if v.is_valid:
            band.add(v.index)
    nhard = 0
    for f in faces:
        f[newl] = 1
        for v in f.verts:
            # the strip / cap verts keep plain angle-weighted smooth normals: WeightedNormal (face area) after the
            # Triangulate modifier would weight each station differently depending on the quad diagonal
            if G_HARD in v[dl]:
                del v[dl][G_HARD]
                nhard += 1
    bm.faces.layers.int.remove(tag)
    bm.faces.layers.int.remove(isl_l)
    if PASS == 'cap':
        bm.faces.layers.int.remove(newl)
    bm.normal_update()
    bm.to_mesh(dst)
    dst.update()
    # LOD0 never decimates these (katana_surface_fix_finalize lod()): VG_EdgeBand = edge strip + point cap,
    # VG_BackBand = back strip; both include the snapped root-ring pairs and the hole boundary
    gname = 'VG_BackBand' if PASS == 'back' else 'VG_EdgeBand'
    if PASS == 'edge':
        for n in ('VG_EdgeBand', 'VG_BackBand'):
            g_ = ob.vertex_groups.get(n)
            if g_ is not None:
                g_.remove(list(range(len(dst.vertices))))
    vg = ob.vertex_groups.get(gname) or ob.vertex_groups.new(name=gname)
    if PASS == 'back':
        vg.remove(list(range(len(dst.vertices))))
    vg.add(sorted(band), 1.0, 'REPLACE')
    nb = sum(1 for v in dst.vertices for g in v.groups if g.group == vg.index and g.weight > 0.5)
    print('verts out of VG_HardSurface %d; mesh %d verts %d faces; %s %d' % (nhard, len(dst.vertices), len(dst.polygons), gname, nb))
    bm.free()


def atlas_free_place(sizes, margin, reserve=()):
    """First-fit placement of rectangles (w, h px at 4K) in the free space of the UV_Post atlas.
    Occupied = UVs of every face not made by this pass, rasterised on a 4 px grid and grown by `margin`, plus the
    `reserve` rectangles (x, y, w, h px). Each rectangle is tried as given and turned 90 deg; placed ones are
    grown by `margin` too. -> [(x, y, turned)] top-left px (image rows from the top)."""
    import numpy as np
    CELL, N = 4, 1024
    occ = np.zeros((N, N), bool)
    for f in bm.faces:
        if f[tag]:
            continue
        uv = [l[uvl].uv for l in f.loops]
        P_ = np.array([(q.x * N, (1.0 - q.y) * N) for q in uv])
        x0, x1 = max(int(P_[:, 0].min()) - 1, 0), min(int(P_[:, 0].max()) + 2, N)
        y0, y1 = max(int(P_[:, 1].min()) - 1, 0), min(int(P_[:, 1].max()) + 2, N)
        occ[y0:y1, x0:x1] = True          # face bounding box: conservative, faces are small
    for (rx, ry, rw, rh) in reserve:
        occ[ry // CELL:(ry + rh) // CELL + 1, rx // CELL:(rx + rw) // CELL + 1] = True
    g = int(math.ceil(margin / CELL))

    def grow(m, r):
        out = m.copy()
        for s in range(1, r + 1):
            out[s:, :] |= m[:-s, :]; out[:-s, :] |= m[s:, :]
        m2 = out.copy()
        for s in range(1, r + 1):
            out[:, s:] |= m2[:, :-s]; out[:, :-s] |= m2[:, s:]
        return out
    occ = grow(occ, g)
    print('atlas occupied (incl. margin) %.1f%%' % (100.0 * occ.mean()))
    res_ = []
    for (w, h) in sizes:
        best = None
        for turned in (False, True):
            cw, ch = (int(math.ceil((h if turned else w) / CELL)) + 1, int(math.ceil((w if turned else h) / CELL)) + 1)
            I = np.zeros((N + 1, N + 1), np.int32)
            I[1:, 1:] = occ.astype(np.int32).cumsum(0).cumsum(1)
            S = I[ch:, cw:] - I[:-ch, cw:] - I[ch:, :-cw] + I[:-ch, :-cw]
            ys, xs = np.nonzero(S == 0)
            if len(ys):
                j = int(np.lexsort((xs, ys))[0])     # topmost, then leftmost
                cand = (int(ys[j]), int(xs[j]), turned, cw, ch)
                if best is None or cand[0] < best[0]:
                    best = cand
        if best is None:
            raise RuntimeError('no free atlas space for a %.0f x %.0f px piece' % (w, h))
        cy, cx, turned, cw, ch = best
        blk = np.zeros((N, N), bool)
        blk[cy:cy + ch, cx:cx + cw] = True
        occ |= grow(blk, g)
        res_.append((cx * CELL, cy * CELL, turned))
    return res_



def band_pass():
    prm = PASSES[PASS]
    D_DEL, HOLD, A_FIXED, FIT_D, DENT_MAX = prm['D_DEL'], prm['HOLD'], prm['A_FIXED'], prm['FIT_D'], prm['DENT_MAX']
    if PASS == 'edge':
        C = C_EDGE
        T_END = C['L'] - TIP_CAP
    else:
        # sigma 6 (edge: 3): the VARCO back outline has 0.05 mm bumps every 12-25 mm past t 520 (wavy highlight)
        C, nb_ = refine_edge(rough_back(P, BACK_Z_END), P, sigma=6.0)
        # the back strip ends BACK_PAST_CUT mm past the plane of the cap cut
        (cy, cz), o = curve_at(C_EDGE, C_EDGE['L'] - CAP_LEN)
        tg = (o[1], -o[0])
        T_END = C['L']
        for m in range(len(C['p'])):
            q = C['p'][m]
            if (q[0] - cy) * tg[0] + (q[1] - cz) * tg[1] > 0.0:
                T_END = C['s'][m] + BACK_PAST_CUT
                break
        print('back curve L %.2f mm (%d ridge verts), strip ends at %.2f' % (C['L'], nb_, T_END))
    TN = {}
    for i in ids:
        x, y, z = mm(bm.verts[i])
        t, n, k = curve_project(C, y, z)
        TN[bm.verts[i]] = (t, -n, x)          # (arc length, depth d >= 0 inside, thickness x)

    # depth limit of the bevel / shoulder plane. Edge: the bevel runs to the shinogi, the PASSES values hold.
    # Back: katana_deform.half_profile has its spine shoulder only at h 0.9-1.0 (d < 0.1 W, W = local blade width);
    # deeper the shinogi-ji slope differs. In the kissaki W drops to ~8 mm, so a fixed 2 mm window pulled shinogi-ji
    # verts onto the shoulder plane (a dark groove under the back line). Limit = SHOULDER_FRAC * W(t).
    if PASS == 'back':
        Wk = []
        for kk in range(int(C['L'] / 2.0) + 2):
            (by_, bz_), _o = curve_at(C, kk * 2.0)
            Wk.append(abs(curve_project(C_EDGE, by_, bz_)[1]))

        def dlim(t, cap):
            f = min(len(Wk) - 1.0001, max(0.0, t / 2.0))
            j = int(f)
            return min(cap, SHOULDER_FRAC * (Wk[j] + (f - j) * (Wk[j + 1] - Wk[j])))
        print('blade width W at back t', [(int(t_), round(Wk[int(t_ / 2)], 2)) for t_ in (2, 100, 300, 500, 620, 660, 680, 685)])
    else:
        def dlim(t, cap):
            return cap

    # ---- bevel / shoulder plane |x| = a(t) + k(t) d per side (robust Gaussian regression; for the edge a is the
    # 0.25 mm half-thickness of katana_deform.half_profile, the clean flank fits give 0.250-0.265)
    FIT_STEP = 2.0
    fit = {1: [], -1: []}
    for sg in ((0,) if prm['SYM'] else (1, -1)):
        samp = sorted((q[0], q[1], abs(q[2])) for v, q in TN.items()
                      if FIT_D[0] < q[1] < dlim(q[0], FIT_D[1]) and (sg == 0 or q[2] * sg > 0) and v.co.z * 1000.0 > Z_RING + 0.01
                      and math.hypot(v.co.y * 1000.0 - TIP[1], v.co.z * 1000.0 - TIP[2]) > STUB_R)
        st = [q[0] for q in samp]
        NK = int(C['L'] / FIT_STEP) + 2
        res_k = [None] * NK
        # edge: every station starts from a plain fit. back (SYM): sparse, dented samples near the ends pulled the
        # plain start off (root: a 2.50 k 0.19 instead of 2.66 / 0.096), so each station is seeded with the fit of
        # its already solved neighbour, sweeping out from the middle of the blade.
        order = list(range(NK)) if not prm['SYM'] else list(range(NK // 2, NK)) + list(range(NK // 2 - 1, -1, -1))
        for kk in order:
            t0 = kk * FIT_STEP
            sigma = 10.0
            prev = None
            if prm['SYM'] and kk != NK // 2:
                prev = res_k[kk - 1] if kk > NK // 2 else res_k[kk + 1]
            for it in range(5 if prm['SYM'] else 3):
                lo, hi = bisect.bisect_left(st, t0 - 3 * sigma), bisect.bisect_right(st, t0 + 3 * sigma)
                sw = sd = sx = sdd = sdx = 0.0
                for tv, dv, xv in samp[lo:hi]:
                    if prev is not None and abs(xv - (prev[0] + prev[1] * dv)) > 0.06:
                        continue    # dented vert / point-stub vert, ignore
                    w = math.exp(-0.5 * ((tv - t0) / sigma) ** 2)
                    sw += w; sd += w * dv; sx += w * xv; sdd += w * dv * dv; sdx += w * dv * xv
                if sw < 1e-6:
                    break
                if A_FIXED is not None:
                    if sdd < 1e-9:
                        break
                    prev = (A_FIXED, (sdx - A_FIXED * sd) / sdd)
                else:
                    det = sw * sdd - sd * sd
                    if abs(det) < 1e-9:
                        break
                    kf = (sw * sdx - sd * sx) / det
                    prev = ((sx - kf * sd) / sw, kf)
            res_k[kk] = prev
        for sd_ in ((1, -1) if sg == 0 else (sg,)):
            fit[sd_] = list(res_k)
    for sg in (1, -1):    # fill gaps from neighbours
        arr = fit[sg]
        last = None
        for j in range(len(arr)):
            if arr[j] is None:
                arr[j] = last
            else:
                last = arr[j]
        last = None
        for j in range(len(arr) - 1, -1, -1):
            if arr[j] is None:
                arr[j] = last
            else:
                last = arr[j]

    def plane(sg, t):
        arr = fit[sg]
        f = min(len(arr) - 1.0001, max(0.0, t / FIT_STEP))
        j = int(f); u = f - j
        a0, k0 = arr[j]; a1, k1 = arr[j + 1]
        return a0 + u * (a1 - a0), k0 + u * (k1 - k0)

    for t0 in [0, 2, 6, 12, 20, 40] + [int(C['L'] * q) for q in (0.15, 0.4, 0.7, 0.9, 0.95)] + [int(T_END) - k for k in (30, 20, 10, 4, 0)]:
        print('plane t=%d  +x a %.3f k %.4f | -x a %.3f k %.4f' % ((t0,) + plane(1, t0) + plane(-1, t0)))

    def pos3(t, w):
        """(t, w) unfolded ridge coordinates -> Blender metres. |w| <= a: on the flat; else on a bevel."""
        sg = 1 if w >= 0.0 else -1
        a, k = plane(sg, t)
        (py, pz), o = curve_at(C, t)
        if abs(w) <= a:
            d, x = 0.0, w
        else:
            d = abs(w) - a
            x = sg * (a + k * d)
        return Vector((x / 1000.0, (py - o[0] * d) / 1000.0, (pz - o[1] * d) / 1000.0))

    def side_of(v):
        x = v.co.x
        if abs(x) > 2e-5:
            return 1 if x > 0 else -1
        s = 0.0
        for e in v.link_edges:
            s += e.other_vert(v).co.x
        return 1 if s >= 0 else -1

    def unfold(v):
        t, d, x = TN[v]
        if d > 0.05:
            sg = side_of(v)
            a, k = plane(sg, t)
            return t, sg * (a + d)
        a = plane(1 if x >= 0 else -1, t)[0]
        return t, max(-a, min(a, x))

    # ---- root rings (z = 64 / 66): snap the ridge-zone ring verts in xy pairs ----
    ring = {}
    for i in ids:
        v = bm.verts[i]
        if v.co.z * 1000.0 < Z_RING + 0.001 and TN[v][1] < D_DEL + 1.0:
            ring.setdefault((round(v.co.x, 7), round(v.co.y, 7)), []).append(v)
    r66 = [vs for vs in ring.values() if any(abs(v.co.z * 1000.0 - Z_RING) < 0.001 for v in vs)]
    tw = []
    for vs in r66:
        v66 = [v for v in vs if abs(v.co.z * 1000.0 - Z_RING) < 0.001][0]
        tw.append((unfold(v66)[1], id(vs), vs, v66))
    tw.sort()
    t_ring = TN[tw[0][3]][0]
    aP, kP = plane(1, t_ring); aN, kN = plane(-1, t_ring)
    best_P = best_N = None
    for w, _, vs, v66 in tw:
        if best_P is None or abs(w - aP) < abs(best_P[0] - aP):
            best_P = (w, vs, v66)
        if best_N is None or abs(w + aN) < abs(best_N[0] + aN):
            best_N = (w, vs, v66)
    ring_corner = {1: best_P[2], -1: best_N[2]}
    for w, _, vs, v66 in tw:
        if vs is best_P[1]:
            w2 = aP
        elif vs is best_N[1]:
            w2 = -aN
        elif best_N[0] < w < best_P[0]:
            w2 = max(-aN + 0.02, min(aP - 0.02, w))
        else:
            w2 = w
        for v in vs:
            tv = TN[v][0]
            p = pos3(tv, w2)
            v.co.x, v.co.y = p.x, p.y          # keep the ring plane z
            TN[v] = curve_project(C, v.co.y * 1000.0, v.co.z * 1000.0)[0], max(0.0, abs(w2) - (aP if w2 >= 0 else aN)), v.co.x * 1000.0
    print('root ring verts snapped', sum(len(q[2]) for q in tw))

    # ---- delete the ridge zone ----
    dele = set()
    for v, q in TN.items():
        t, d, x = q
        if v.co.z * 1000.0 > Z_RING + 0.001 and t < T_END and d < D_DEL:
            dele.add(v)
    kill = set()
    for v in dele:
        for f in v.link_faces:
            kill.add(f)
    print('ridge-zone verts %d, faces removed %d' % (len(dele), len(kill)))
    big, isl_nx, seg_isl = island_ids()
    isl_of = {f: f[isl_l] for f in bm.faces}
    print('blade islands +x', seg_isl[1], '-x', seg_isl[-1])

    # UV samples per island: (t, w) -> uv from verts of surviving faces near the ridge
    samples = {}
    for f in bm.faces:
        if f in kill or f[pl] != 0:
            continue
        k = isl_of[f]
        if k not in big:
            continue
        for l in f.loops:
            v = l.vert
            if v in TN and TN[v][1] < 8.0:
                t, w = unfold(v)
                samples.setdefault(k, {})[v] = (t, w, l[uvl].uv.x, l[uvl].uv.y)
    for k in samples:
        samples[k] = sorted(samples[k].values())

    bverts = set()
    for f in kill:
        for v in f.verts:
            if v not in dele:
                bverts.add(v)
    vuv = {}
    for v in bverts:
        for f in v.link_faces:
            if f in kill:
                continue
            for l in f.loops:
                if l.vert == v:
                    vuv[(v, isl_of[f])] = l[uvl].uv.copy()

    # transverse seams: walk each side's boundary verts by t; the seam vertex of the junction between segment
    # islands j and j+1 is the first boundary vert that touches island j+1 (it touches both when the junction is
    # clean; at z ~ 238 the 1-face islands of the surface fix sit in between).
    seams = {1: {}, -1: {}}
    for sg in (1, -1):
        order = seg_isl[sg]
        rows = []
        for v in bverts:
            ks = set(isl_of[f] for f in v.link_faces if f not in kill and isl_of[f] in order)
            if ks:
                rows.append((TN[v][0], v.index, v, ks))
        rows.sort()
        for j in range(len(order) - 1):
            for t, _, v, ks in rows:
                if order[j + 1] in ks:
                    seams[sg][j] = (t, v)
                    break
        print('seam verts', sg, [(j, round(q[0], 2), round(q[1].co.z * 1000, 2)) for j, q in sorted(seams[sg].items())])

    # ---- old geometry out ----
    bmesh.ops.delete(bm, geom=list(kill), context='FACES_ONLY')
    bmesh.ops.delete(bm, geom=[v for v in dele if v.is_valid], context='VERTS')
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context='EDGES')   # leftover wire edges
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()

    bedges = [e for e in bm.edges if e.is_boundary and all(v in bverts for v in e.verts)]
    adj = {}
    for e in bedges:
        a, b = e.verts
        adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    bad = [round(v.co.z * 1000, 2) for v in adj if len(adj[v]) != 2]
    print('hole boundary edges %d, verts %d, non-manifold %s' % (len(bedges), len(adj), bad[:10]))
    start = ring_corner[1]
    loop = [start]
    prev, cur = None, start
    while True:
        nxt = [w for w in adj[cur] if w is not prev][0]
        if nxt is start:
            break
        loop.append(nxt)
        prev, cur = cur, nxt
        if len(loop) > len(adj) + 2:
            break
    print('loop length', len(loop), 'of', len(adj))

    # ---- dents: put bevel verts back on the bevel plane (surviving verts only) ----
    moved = 0
    maxmove = 0.0
    for v in bm.verts:
        if v not in TN or v.co.z * 1000.0 <= Z_RING + 0.001 or TN[v][0] >= T_END + 3.0:
            continue
        t, d, x = TN[v]
        if d < D_DEL - 1e-6 or d > dlim(t, DENT_MAX):
            continue
        sg = side_of(v)
        a, k = plane(sg, t)
        xn = sg * (a + k * d)
        if abs(xn - x) > 0.005:
            maxmove = max(maxmove, abs(xn - x))
            v.co.x = xn / 1000.0
            TN[v] = (t, d, xn)
            moved += 1
    print('bevel verts put back on plane %d (max %.3f mm)' % (moved, maxmove))

    # ---- stations ----
    bidx = {v: j for j, v in enumerate(loop)}
    uvw_b = [unfold(v) for v in loop]
    t0 = TN[ring_corner[1]][0]
    seam_st = []
    OWN = prm['OWN_UV']
    if OWN is None:
        # UV junctions of the VARCO blade islands: the strip continues each island up to its junction
        for j in sorted(seams[1]):
            if j in seams[-1]:
                seam_st.append((0.5 * (seams[1][j][0] + seams[-1][j][0]), seams[1][j][1], seams[-1][j][1]))
            else:
                print('WARNING junction', j, 'has no -x seam vertex')
    else:
        # own islands: cut every PIECE mm between the nearest hole-boundary verts on the two shoulders
        npc = max(1, int(round((T_END - t0) / OWN['PIECE'])))
        for j in range(1, npc):
            tc = t0 + (T_END - t0) * j / npc
            pick = {}
            for v, (tv, wv) in zip(loop, uvw_b):
                sg = 1 if wv > 0 else -1
                if abs(wv) > plane(sg, tv)[0] + 0.05 and (sg not in pick or abs(tv - tc) < abs(pick[sg][0] - tc)):
                    pick[sg] = (tv, v)
            seam_st.append((0.5 * (pick[1][0] + pick[-1][0]), pick[1][1], pick[-1][1]))
        print('own-UV pieces %d, cuts at t' % npc, [round(s[0], 1) for s in seam_st])
    stations = []
    tt = t0 + STEP_T
    while tt < T_END - 1.5:
        if all(abs(tt - s[0]) > 1.2 for s in seam_st):
            stations.append((tt, None))
        tt += STEP_T
    for s in seam_st:
        stations.append((s[0], s))
    stations = sorted([(s[0], j, s[1]) for j, s in enumerate(stations)])
    verts2d = [Vector((q[0], q[1])) for q in uvw_b]
    edges2d = [(j, (j + 1) % len(loop)) for j in range(len(loop))]
    new_meta = []      # (t, w) for new verts, index offset len(loop)
    rows = {'c1': [bidx[ring_corner[1]]], 'c-1': [bidx[ring_corner[-1]]], 'h1': [], 'h-1': [], 't1': [], 't-1': [], 'm': []}
    seam_chains = []
    HT = prm['HOLD_TOP']
    for ts, _, s in stations:
        row = {}
        for sg in (1, -1):
            a, k = plane(sg, ts)
            lines = [('c%d' % sg, sg * a), ('h%d' % sg, sg * (a + HOLD))]
            if HT is not None:
                lines.append(('t%d' % sg, sg * (a - HT)))
            for key, w in lines:
                verts2d.append(Vector((ts, w)))
                new_meta.append((ts, w))
                row[key] = len(verts2d) - 1
                rows[key].append(row[key])
        if prm['CENTER']:
            verts2d.append(Vector((ts, 0.0)))
            new_meta.append((ts, 0.0))
            row['m'] = len(verts2d) - 1
            rows['m'].append(row['m'])
        if s is not None:
            vP, vN = s[1], s[2]
            mid = ([row['t1']] if HT is not None else []) + ([row['m']] if prm['CENTER'] else []) + \
                  ([row['t-1']] if HT is not None else [])
            ch = [bidx[vP], row['h1'], row['c1']] + mid + [row['c-1'], row['h-1'], bidx[vN]]
            seam_chains.append((ts, ch))
    for key, lst in rows.items():
        for j in range(len(lst) - 1):
            edges2d.append((lst[j], lst[j + 1]))
    for ts, ch in seam_chains:
        for j in range(len(ch) - 1):
            edges2d.append((ch[j], ch[j + 1]))
    face2d = [list(range(len(loop)))]
    res = mathutils.geometry.delaunay_2d_cdt(verts2d, edges2d, face2d, 1, 1e-6, True)
    out_v, out_f, orig_v = res[0], res[2], res[3]
    print('CDT in verts %d out verts %d tris %d' % (len(verts2d), len(out_v), len(out_f)))
    if len(out_v) != len(verts2d):
        extra = [j for j in range(len(out_v)) if not orig_v[j]]
        print('ABORT: CDT crossing points (t, w):', [(round(out_v[j].x, 2), round(out_v[j].y, 3)) for j in extra[:20]])
        bm.free()
        return
    omap = [orig_v[j][0] for j in range(len(out_v))]

    allv = list(loop)
    for (t, w) in new_meta:
        nv = bm.verts.new(pos3(t, w))
        nv[dl][G_HARD] = 1.0
        allv.append(nv)
    bm.verts.ensure_lookup_table()
    tw_all = [Vector((q[0], q[1])) for q in uvw_b] + [Vector(q) for q in new_meta]

    def seam_t_at(chain_pts, w):
        pts = sorted([(p_[1], p_[0]) for p_ in chain_pts])
        if w <= pts[0][0]:
            return pts[0][1]
        for j in range(len(pts) - 1):
            if pts[j][0] <= w <= pts[j + 1][0]:
                u = (w - pts[j][0]) / max(1e-9, pts[j + 1][0] - pts[j][0])
                return pts[j][1] + u * (pts[j + 1][1] - pts[j][1])
        return pts[-1][1]

    chains_tw = [[tw_all[j] for j in ch] for ts, ch in seam_chains]

    def uv_fit(k, t, w):
        S = samples[k]
        st = [q[0] for q in S]
        for sigma in (5.0, 10.0, 25.0, 60.0):
            lo, hi = bisect.bisect_left(st, t - 3 * sigma), bisect.bisect_right(st, t + 3 * sigma)
            if hi - lo < 6:
                continue
            A = [[0.0] * 3 for _ in range(3)]
            bu = [0.0] * 3; bv = [0.0] * 3
            for tv, wv, uu, vv in S[lo:hi]:
                g = math.exp(-0.5 * ((tv - t) / sigma) ** 2)
                ph = (1.0, tv - t, wv)
                for r in range(3):
                    for c in range(3):
                        A[r][c] += g * ph[r] * ph[c]
                    bu[r] += g * ph[r] * uu; bv[r] += g * ph[r] * vv
            M = mathutils.Matrix(A)
            if abs(M.determinant()) < 1e-12:
                continue
            Mi = M.inverted()
            cu = Mi @ Vector(bu); cv = Mi @ Vector(bv)
            return Vector((cu[0] + cu[2] * w, cv[0] + cv[2] * w))
        raise RuntimeError('no UV samples for island %s at t %.1f' % (k, t))

    nf = 0
    new_faces = []
    pending = []      # OWN_UV: (loop, piece, t, w), UVs set once all pieces are known
    for tri in out_f:
        vs = [allv[omap[j]] for j in tri]
        pts = [tw_all[omap[j]] for j in tri]
        ct = sum((q for q in pts), Vector((0.0, 0.0))) / 3.0
        if prm['CENTER']:
            sg = 1 if ct.y >= 0.0 else -1           # wide back flat: each half extends its own side island
        else:
            sg = 1 if ct.y > -plane(-1, ct.x)[0] + 1e-4 else -1   # 0.5 mm edge flat: +x island
        segn = 0
        for ch in chains_tw:
            if ct.x > seam_t_at(ch, ct.y):
                segn += 1
        k = seg_isl[sg][min(segn, len(seg_isl[sg]) - 1)]
        (py, pz), o = curve_at(C, ct.x)
        a_here = plane(1 if ct.y >= 0 else -1, ct.x)[0]
        exp_n = Vector((0.0, o[0], o[1])) if abs(ct.y) <= a_here else Vector((1.0 if ct.y > 0 else -1.0, 0.0, 0.0))
        p0, p1, p2 = vs[0].co, vs[1].co, vs[2].co
        if (p1 - p0).cross(p2 - p0).dot(exp_n) < 0:
            vs = [vs[0], vs[2], vs[1]]; pts = [pts[0], pts[2], pts[1]]
        try:
            f = bm.faces.new(vs)
        except ValueError:
            print('face exists', [v.index for v in vs])
            continue
        f[pl] = 0; f.smooth = True; f.material_index = 0; f[tag] = 1; f[strip_l] = int(OWN is not None)
        for l, q in zip(f.loops, pts):
            if OWN is not None:
                pending.append((l, segn, q.x, q.y))
                continue
            key = (l.vert, k)
            l[uvl].uv = vuv[key] if key in vuv else uv_fit(k, q.x, q.y)
        new_faces.append(f)
        nf += 1
    print('new faces', nf)
    if OWN is not None:
        # one island per piece, unrolled in (t, w) at the atlas texel density, placed in free atlas space
        box = {}
        for l, pc, t, w in pending:
            b = box.setdefault(pc, [t, t, w, w])
            b[0], b[1], b[2], b[3] = min(b[0], t), max(b[1], t), min(b[2], w), max(b[3], w)
        order = sorted(box)
        sizes = [((box[pc][1] - box[pc][0]) * TEXEL_MM, (box[pc][3] - box[pc][2]) * TEXEL_MM) for pc in order]
        cap_cell = (CAP_UV_PX[0], CAP_UV_PX[1], CAP_CELL, CAP_CELL)
        place = dict(zip(order, atlas_free_place(sizes, OWN['MARGIN'], reserve=[cap_cell])))
        for pc, sz in zip(order, sizes):
            print('  piece %d t %.1f-%.1f: %.0f x %.0f px at %s' % ((pc, box[pc][0], box[pc][1]) + sz + (place[pc],)))
        for l, pc, t, w in pending:
            x0, y0, turned = place[pc]
            du, dw = (t - box[pc][0]) * TEXEL_MM, (w - box[pc][2]) * TEXEL_MM
            px, py = (x0 + 2 + dw, y0 + 2 + du) if turned else (x0 + 2 + du, y0 + 2 + dw)
            l[uvl].uv = (px / 4096.0, 1.0 - py / 4096.0)
    # flat / holding strips: join the CDT triangle pairs into quads so every station sees the same fan
    rowv = set(allv[len(loop):])
    for sg in (1, -1):
        rowv.add(ring_corner[sg])
    strip = [f for f in new_faces if all(v in rowv for v in f.verts)]
    bm.normal_update()
    res_j = bmesh.ops.join_triangles(bm, faces=strip, cmp_seam=False, cmp_sharp=False, cmp_uvs=True,
                                     cmp_vcols=False, cmp_materials=False,
                                     angle_face_threshold=math.radians(5.0), angle_shape_threshold=math.radians(180.0))
    print('strip triangles %d joined into %d quads' % (len(strip), len(res_j['faces'])))
    new_faces = [f for f in bm.faces if f[tag]]
    fix_winding(new_faces)
    mark_seams(new_faces)
    write_mesh(new_faces, extra_band=list(best_P[1]) + list(best_N[1]))


def make_cap():
    """Replace the blade past the cut at t_c = L - CAP_LEN by a lofted point cap."""
    C = C_EDGE
    L = C['L']
    t_c = L - CAP_LEN
    (cy, cz), o = curve_at(C, t_c)
    tg = (o[1], -o[0])
    near = set()
    for v in bm.verts:
        if math.hypot(v.co.y * 1000.0 - TIP[1], v.co.z * 1000.0 - TIP[2]) < 25.0:
            near.add(v)
    geom = list(near) + list(set(e for v in near for e in v.link_edges)) + list(set(f for v in near for f in v.link_faces))
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-7, plane_co=(0.0, cy / 1000.0, cz / 1000.0),
                           plane_no=(0.0, tg[0], tg[1]), clear_outer=True, clear_inner=False)
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    cut = [e for e in bm.edges if e.is_boundary]
    adj = {}
    for e in cut:
        a, b = e.verts
        adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    if any(len(q) != 2 for q in adj.values()):
        print('WARNING cap cut is not a simple loop', [len(q) for q in adj.values()])
    start = next(iter(adj))
    ring0 = [start]
    prev, cur = None, start
    while True:
        nxt = [w for w in adj[cur] if w is not prev][0]
        if nxt is start:
            break
        ring0.append(nxt)
        prev, cur = cur, nxt
    print('cap cut at t %.2f: section verts %d (boundary verts %d)' % (t_c, len(ring0), len(adj)))
    # lateral position across the cut (0 = edge, 1 = back) and thickness of each section vertex
    lam, xs = [], []
    for v in ring0:
        y, z = v.co.y * 1000.0, v.co.z * 1000.0
        lam.append((y - cy) * -o[0] + (z - cz) * -o[1])
        xs.append(v.co.x * 1000.0)
    Wc = max(lam)
    lam = [max(0.0, q) / Wc for q in lam]
    # back (mune) outline from the cut to the point: silhouette of the source blade past the cut, sampled by
    # angle around a centre inside the cap (farthest source vertex per 2 deg), from M_c round the back to the point
    Mc = (cy - o[0] * Wc, cz - o[1] * Wc)
    qy, qz = (cy + Mc[0] + 2.0 * TIP[1]) / 4.0, (cz + Mc[1] + 2.0 * TIP[2]) / 4.0

    def ang(y, z):
        return math.degrees(math.atan2(z - qz, y - qy))
    a_m, a_t, a_c = ang(*Mc), ang(TIP[1], TIP[2]), ang(cy, cz)

    def ccw(a0, a1):
        return (a1 - a0) % 360.0
    # walk from M_c towards the point the way that does not pass the edge end of the cut
    sgn = 1.0 if ccw(a_m, a_t) < ccw(a_m, a_c) else -1.0
    span = ccw(a_m, a_t) if sgn > 0 else ccw(a_t, a_m)
    bins = {}
    for x, y, z in P:
        if (y - cy) * tg[0] + (z - cz) * tg[1] <= 0.0:
            continue            # not past the cut
        da = ((ang(y, z) - a_m) * sgn) % 360.0
        if da > span:
            continue
        r = math.hypot(y - qy, z - qz)
        k = int(da / 2.0)
        if k not in bins or r > bins[k][0]:
            bins[k] = (r, y, z)
    back = [Mc] + [(bins[k][1], bins[k][2]) for k in sorted(bins)] + [(TIP[1], TIP[2])]
    back = resample(_smooth_poly(back, 12), 0.25)
    bl = [0.0]
    for m in range(1, len(back)):
        bl.append(bl[-1] + math.dist(back[m - 1], back[m]))

    def back_at(f):
        s_ = f * bl[-1]
        m = 1
        while m < len(bl) - 1 and bl[m] < s_:
            m += 1
        u = (s_ - bl[m - 1]) / max(1e-9, bl[m] - bl[m - 1])
        return (back[m - 1][0] + u * (back[m][0] - back[m - 1][0]), back[m - 1][1] + u * (back[m][1] - back[m - 1][1]))
    print('cap back outline: %d samples, length %.2f mm, M_c (%.2f, %.2f)' % (len(bins), bl[-1], Mc[0], Mc[1]))
    ptip = Vector((0.0, TIP[1] / 1000.0, TIP[2] / 1000.0))
    (ey, ez), _ = curve_at(C, L)
    rings = [ring0]
    for k in range(1, CAP_RINGS):
        f = k / CAP_RINGS
        sf = f * f * (3.0 - 2.0 * f)
        tf = t_c + (L - t_c) * f
        (py, pz), of = curve_at(C, tf)
        # pull the edge line onto the VARCO point position (curve end and VARCO tip differ by < 0.4 mm)
        py += (TIP[1] - ey) * sf; pz += (TIP[2] - ez) * sf
        by, bz = back_at(f)
        W = math.hypot(by - py, bz - pz)
        # the edge zone (flat, holding line, first CAP_KEEP mm of bevel) keeps its depth and bevel plane until
        # the cap gets too narrow; the rest of the section is squeezed between it and the back outline
        Dk = min(CAP_KEEP, 0.4 * W)
        ring = []
        for lv, xv in zip(lam, xs):
            di = lv * Wc
            if di <= Dk:
                dn = di
            else:
                dn = Dk + (di - Dk) * (W - Dk) / max(1e-6, Wc - Dk)
            wb = min(1.0, max(0.0, (di - CAP_KEEP) / CAP_KEEP))
            wb = wb * wb * (3.0 - 2.0 * wb)
            if abs(xv) > A_EDGE and di > 1e-6:
                h = (1.0 - wb) * (dn / di) + wb * (1.0 - sf)
                xn = math.copysign(A_EDGE + (abs(xv) - A_EDGE) * h, xv)
            else:
                xn = xv
            # edge zone: depth measured along the edge normal (as in the strip); body: along the ruling to the back
            u = dn / W if W > 1e-6 else 0.0
            qy = (1.0 - wb) * (py - of[0] * dn) + wb * (py + u * (by - py))
            qz = (1.0 - wb) * (pz - of[1] * dn) + wb * (pz + u * (bz - pz))
            nv = bm.verts.new(Vector((xn / 1000.0, qy / 1000.0, qz / 1000.0)))
            nv[dl][G_HARD] = 1.0
            ring.append(nv)
        rings.append(ring)
    vt = bm.verts.new(ptip)
    vt[dl][G_HARD] = 1.0
    # UV: the cap is unrolled as one island in a free atlas cell (CAP_UV_PX, 4K px top-left, CAP_CELL px incl.
    # a 16 px margin): U = length along each loft ring from a seam on the edge flat, V = distance along the
    # cap; the texture of the cell is filled by katana_edge_fix_tex.py with the steel sampled where the cap
    # meets the blade (CAP_SEAM_UV lines below).
    kis_ = {1: seg_isl[1][-1], -1: seg_isl[-1][-1]}
    nloop = len(ring0)
    cand = [i for i in range(nloop) if lam[i] < 0.05]
    best = None
    for i in cand:
        if best is None or abs(xs[i]) < best[0]:
            best = (abs(xs[i]), i)
    i_seam = best[1]
    order = [(i_seam + m) % nloop for m in range(nloop)]
    Ucum = []
    for rg in rings:
        cum = {order[0]: 0.0}
        acc = 0.0
        for m in range(1, nloop):
            acc += (rg[order[m]].co - rg[order[m - 1]].co).length * 1000.0
            cum[order[m]] = acc
        acc += (rg[order[0]].co - rg[order[-1]].co).length * 1000.0
        Ucum.append((cum, acc))
    Vk = [0.0]
    for k in range(1, len(rings)):
        c0 = sum((v.co for v in rings[k - 1]), Vector()) / nloop
        c1 = sum((v.co for v in rings[k]), Vector()) / nloop
        Vk.append(Vk[-1] + (c1 - c0).length * 1000.0)
    c0 = sum((v.co for v in rings[-1]), Vector()) / nloop
    Vtip = Vk[-1] + (vt.co - c0).length * 1000.0
    Umax = max(q[1] for q in Ucum)
    scale = min(TEXEL_MM, (CAP_CELL - 32) / Umax, (CAP_CELL - 32) / Vtip)
    print('cap UV island: ring length %.1f mm, cap length %.1f mm, %.2f px/mm (blade %.2f)' % (Umax, Vtip, scale, TEXEL_MM))
    x0, y0 = CAP_UV_PX

    def to_uv(U, V):
        px = x0 + CAP_CELL / 2.0 + U * scale
        py = y0 + CAP_CELL - 16 - V * scale
        return Vector((px / 4096.0, 1.0 - py / 4096.0))

    def ring_uv(k, i, closing):
        cum, tot = Ucum[k]
        U = (tot if (closing and i == i_seam) else cum[i]) - 0.5 * tot
        return to_uv(U, Vk[k])

    # where the cap meets the blade: existing UVs of the section verts (texture step samples these)
    for v in ring0:
        sgv = 1 if v.co.x >= 0 else -1
        for f in v.link_faces:
            if f[isl_l] == kis_[sgv]:
                for l in f.loops:
                    if l.vert is v:
                        print('CAP_SEAM_UV %+d %.6f %.6f' % (sgv, l[uvl].uv.x, l[uvl].uv.y))
                break

    ncap = 0
    for k in range(1, CAP_RINGS + 1):
        for i in range(nloop):
            j = (i + 1) % nloop
            closing = (j == i_seam)
            if k < CAP_RINGS:
                vs = [rings[k - 1][i], rings[k - 1][j], rings[k][j], rings[k][i]]
                uvs = [ring_uv(k - 1, i, False), ring_uv(k - 1, j, closing), ring_uv(k, j, closing), ring_uv(k, i, False)]
            else:
                vs = [rings[k - 1][i], rings[k - 1][j], vt]
                uvs = [ring_uv(k - 1, i, False), ring_uv(k - 1, j, closing), to_uv(0.0, Vtip)]
            try:
                f = bm.faces.new(vs)
            except ValueError:
                continue
            f[pl] = 0; f.smooth = True; f.material_index = 0; f[tag] = 1
            for l, uv in zip(f.loops, uvs):
                l[uvl].uv = uv
            ncap += 1
    print('cap faces', ncap, 'rings', CAP_RINGS, 'point vertex', [round(c * 1000, 3) for c in ptip])


def edge_len(e):
    return e.calc_length()


def repair_folds():
    """VARCO blade faces whose normal points against their neighbours (2 in the kissaki at z 680 / 712):
    relax the thickness of their verts towards the same-side neighbours until no fold is left."""
    def folded():
        out = []
        for f in bm.faces:
            if f[pl] != 0 or f[tag] or f[newl]:
                continue
            nb = Vector()
            for e in f.edges:
                for g in e.link_faces:
                    if g is not f:
                        nb += g.normal * g.calc_area()
            if nb.length > 0 and f.normal.dot(nb.normalized()) < -0.05:
                out.append(f)
        return out
    bm.normal_update()
    bad = folded()
    print('folded VARCO blade faces', len(bad), [[round(c * 1000, 1) for c in f.calc_center_median()] for f in bad])
    for rnd in range(10):
        if not bad:
            break
        vs = set(v for f in bad for v in f.verts)
        for it in range(10):
            for v in vs:
                sg = 1 if v.co.x >= 0 else -1
                acc = [abs(e.other_vert(v).co.x) for e in v.link_edges if e.other_vert(v).co.x * sg > 0]
                if acc:
                    v.co.x = sg * sum(acc) / len(acc)
        bm.normal_update()
        bad = folded()
    print('folded VARCO blade faces after relax', len(bad))
    for rnd in range(5):      # what is left is an in-plane sliver: collapse its shortest edge
        if not bad:
            break
        for f in bad:
            if f.is_valid:
                e = sorted(f.edges, key=edge_len)[0]
                print('  collapse sliver edge %.3f mm at' % (e.calc_length() * 1000.0), [round(c * 1000, 2) for c in e.verts[0].co])
                bmesh.ops.collapse(bm, edges=[e], uvs=True)
        bm.normal_update()
        bad = folded()
    print('folded VARCO blade faces left', len(bad))




def cap_pass():
    global seg_isl
    big, nx_, seg_isl = island_ids()
    if make_cap() is False:
        print('ABORT: mesh not written')
        bm.free()
        return
    # winding first: folded() compares each VARCO face with its neighbours, cap faces included, so a cap face still
    # wound the wrong way made the VARCO face at z 745 look folded (and its 1.3 mm edge was collapsed)
    fix_winding([f for f in bm.faces if f[tag]])
    repair_folds()
    faces = [f for f in bm.faces if f[tag]]
    mark_seams(faces)
    # Blade ridge bevel weights (Bevel_EdgeRidges): the edge and back corners that carried them are rebuilt as
    # strips with holding lines; the 3 edges left on the shinogi at the z 66 root ring gave bevel faces whose UVs
    # fold across the ring seam (2 overlapping pairs). Clear them: no bevel weight is left on the mesh.
    bw = bm.edges.layers.float.get('bevel_weight_edge')
    nbw = 0
    if bw is not None:
        for e in bm.edges:
            if e[bw] > 0.0 and all(f[pl] == 0 for f in e.link_faces):
                e[bw] = 0.0
                nbw += 1
        left = sum(1 for e in bm.edges if e[bw] > 0.0)
        print('blade bevel weights cleared %d, left on the mesh %d' % (nbw, left))
        if left == 0:      # the weight-limited Bevel modifier has nothing left to do
            for o in (ob, bpy.data.objects['Katana_Cyber_v01_LOD0']):
                md = o.modifiers.get('Bevel_EdgeRidges')
                if md is not None:
                    o.modifiers.remove(md)
                    print('removed Bevel_EdgeRidges from', o.name)
    write_mesh(faces)


if PASS in PASSES:
    band_pass()
elif PASS == 'cap':
    cap_pass()
