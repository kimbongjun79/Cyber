# v06 first-person detail of the forearm and wrist (exec'd inside c6_build.py in place of the v05 shell / cuff block; uses its helpers:
# PARTS, add_panel, add_proc, wrap, slab, boolean_cut, slice_x, submesh, merge, cyl, band, radial_max, SEG, TFA, cur_U, near_sets, min_d,
# nest_log, roll_log, roll_best, mesh_arrays, _from_pydata, _eval_arrays, _drop).
#
# Readable size: the forearm / wrist are 1.4-1.6 px per mm from CAM_FP_Anim at 1280x720 in the guard pose (Combo3 f0; c6_screenmap.py),
# so every feature is >= 2.2 mm wide (>= 3 px) - panel gaps 2.6, grooves / slots / ticks 2.2-2.4, bolt heads 3.0, hoses 4.4 - and the
# armour steps are 1.6-2.0 mm (L0 under-layer 1.0, L1 plate to 2.6, L2 plate to 4.6 above the clearance radius).
# Value contrast by face (flat panel frame, before the wrap): L2 tops = satin plate (1), L1 tops / clamps = gunmetal (2), chamfers = edge
# light (6), side walls / groove floors / engraving / under-layer = cavity (5), bolt heads / fittings / piston rods = bright metal (7),
# hoses = black (3), a few teal strips (4).
GREEBLE_LOG = {}; GREEBLE_PARTS = []
L_PLATE, L_FRAME, L_CORE, L_TEAL, L_CAV, L_EDGE, L_BRIGHT = 1, 2, 3, 4, 5, 6, 7
GAP = 2.6


def solid(V, F):
    """closed mesh from polygons -> (V, T) with outward normals (recomputed) and triangles."""
    me = _from_pydata("tmp_sd", V, F); bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free()
    V2, T2 = mesh_arrays(me); bpy.data.meshes.remove(me); return V2, T2


def prism(poly, z0, z1):
    n = len(poly); V = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    F = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return solid(V, F)


def prism_y(poly_xz, y0, y1):
    n = len(poly_xz); V = [(x, y0, z) for x, z in poly_xz] + [(x, y1, z) for x, z in poly_xz]
    F = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return solid(V, F)


def hexa(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(rot + k * math.pi / 3), cy + r * math.sin(rot + k * math.pi / 3)) for k in range(6)]


def bolt(x, y, z, r=1.5, h=0.95):
    return prism(hexa(x, y, r, 0.3), z - 0.05, z + h)


def classify(V, T, levels, side=L_CAV, edge=L_EDGE, floor=L_CAV):
    """face layers in the flat panel frame: upward faces at a level -> its layer, lower upward faces -> floor, chamfers -> edge, walls -> side."""
    tri = V[T]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-12)
    zc = tri[:, :, 2].mean(1); FL = np.full(len(T), side); up = n[:, 2] > 0.9; FL[up] = floor
    for z, lay in levels:
        FL[up & (np.abs(zc - z) < 0.12)] = lay
    FL[(n[:, 2] > 0.3) & (n[:, 2] <= 0.9)] = edge
    return FL


def clip_rect(poly, x0, x1, y0, y1):
    """Sutherland-Hodgman clip of a convex polygon to a rectangle."""
    def cut(P, inside, inter):
        out = []
        for i in range(len(P)):
            a, b = P[i - 1], P[i]
            if inside(b):
                if not inside(a):
                    out.append(inter(a, b))
                out.append(b)
            elif inside(a):
                out.append(inter(a, b))
        return out
    for k, v, s in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        def inside(p, k=k, v=v, s=s):
            return s * (p[k] - v) >= 0
        def inter(a, b, k=k, v=v):
            t = (v - a[k]) / (b[k] - a[k]); return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        poly = cut(poly, inside, inter)
        if not poly:
            return []
    return poly


def text_cutter(txt, cx, cy, w_max, h_max, z_floor, z_top):
    """engraving cutter: text along x, centred at (cx, cy), scaled to fit w_max x h_max, from z_floor up through z_top."""
    cu = bpy.data.curves.new("tmp_txt", "FONT"); cu.body = txt; cu.size = 1.0; cu.extrude = 0.5; cu.resolution_u = 2
    cu.align_x = "CENTER"; cu.align_y = "CENTER"
    ob = bpy.data.objects.new("tmp_txt", cu); scn.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get(); oe = ob.evaluated_get(dg); m = oe.to_mesh(); V, T = mesh_arrays(m); oe.to_mesh_clear()
    bpy.data.objects.remove(ob, do_unlink=True); bpy.data.curves.remove(cu)
    w = np.ptp(V[:, 0]); h = np.ptp(V[:, 1]); k = min(w_max / w, h_max / h)
    c = 0.5 * (V.min(0) + V.max(0)); V = (V - c) * np.array([k, k, 1.0])
    V[:, 2] = z_floor + (V[:, 2] + 0.5) / 1.0 * (z_top - z_floor)
    V[:, 0] += cx; V[:, 1] += cy
    return V, T, round(float(k * h), 2)


def slice_layers(V, T, FL, step):
    out, fl = [], []
    for k in np.unique(FL):
        Vs, Ts = submesh(V, T, FL == k); Vs, Ts = planar(Vs, Ts, 1.0); Vs, Ts = slice_x(Vs, Ts, step); out.append((Vs, Ts)); fl.append(np.full(len(Ts), int(k)))
    V2, T2 = merge(*out); return V2, T2, np.concatenate(fl)


def armor(name, R0, arc, L, fracs, chan, ntube, cam_x, window_band, feats, texts, rtube=2.2, teal=True):
    """layered armour sleeve in the flat frame (x arc length at R0, y 0..L, z outward): L0 dark under-layer, bands of L1 plates split by
    2.6 mm panel gaps, an L2 plate on each with a feature (vents / grooves / hazard label / engraved text / bolt cluster / framed window),
    bolts on every L1 corner, a hose channel (ntube hoses, clamps, hex fittings, optional teal strip)."""
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    W = R0 * math.radians(arc); xa0, xa1 = -0.5 * W + 0.6, 0.5 * W - 0.6
    pieces = []; log = {"W": round(W, 1), "L": L, "plates": [], "hoses": ntube, "channel_x": [round(c, 1) for c in chan]}
    tot = L - GAP * (len(fracs) - 1); bands = []; y = 0.0
    for f in fracs:
        bands.append((y, y + f * tot)); y += f * tot + GAP
    regions = [(xa0, chan[0]), (chan[1], xa1)]
    plates = []
    for bi, (y0, y1) in enumerate(bands):
        for (ra, rb) in regions:
            n = max(1, int(round((rb - ra) / 26.0))); w = (rb - ra - GAP * (n - 1)) / n
            for k in range(n):
                pa = ra + k * (w + GAP); plates.append([bi, pa, pa + w, y0, y1])
    plates.sort(key=lambda p: abs(0.5 * (p[1] + p[2]) - cam_x))
    win = None
    if window_band is not None:
        win = next(p for p in plates if p[0] == window_band and p[2] - p[1] > 18)
    fi = 0; cut_L0 = []
    for p in plates:
        bi, pa, pb, y0, y1 = p
        feat = "window" if p is win else feats[fi % len(feats)]
        if p is not win:
            fi += 1
        V1, T1 = slab(pa, pb, y0, y1, 0.6, 2.6, 1.2, 1.2, chamfer=0.8, cap=0.45)
        parts_ = [(V1, T1)]; cut = []; extra = []
        q0, q1, r0_, r1_ = pa + 2.6, pb - 2.6, y0 + 3.8, y1 - 3.8
        for (bx, by) in ((pa + 2.3, y0 + 2.2), (pb - 2.3, y0 + 2.2), (pa + 2.3, y1 - 2.2), (pb - 2.3, y1 - 2.2)):
            extra.append((*bolt(bx, by, 2.6), L_BRIGHT))
        rec = {"band": bi, "x": [round(pa, 1), round(pb, 1)], "y": [round(y0, 1), round(y1, 1)], "feature": feat, "bolts": 4}
        if feat == "window":
            o0, o1, s0, s1 = pa + 3.2, pb - 3.2, y0 + 3.2, y1 - 3.2
            for (a0, a1, b0, b1) in ((o0 - 2.4, o1 + 2.4, s0 - 2.4, s0), (o0 - 2.4, o1 + 2.4, s1, s1 + 2.4), (o0 - 2.4, o0, s0, s1), (o1, o1 + 2.4, s0, s1)):
                parts_.append(slab(a0, a1, b0, b1, 2.0, 4.6, 0.3, 0.3, chamfer=1.0, cap=0.45))
            wc = slab(o0, o1, s0, s1, -0.5, 7.0, 2.0, 2.0, chamfer=0.0); cut.append(wc); cut_L0.append(wc)
            rec.update(opening_mm=[round(o1 - o0, 1), round(s1 - s0, 1)])
        else:
            split_y = (r1_ - r0_ > 13.0) and rng.random() < 0.5; split_x = (q1 - q0 > 20.0) and rng.random() < 0.4 and feat not in ("text", "label")
            rects = [(q0, q1, r0_, r1_)]
            if split_y:
                m = 0.5 * (r0_ + r1_); rects = [(a, b, c, m - 0.5 * GAP) if i == 0 else (a, b, m + 0.5 * GAP, d) for i, (a, b, c, d) in enumerate(rects * 2)]
            if split_x:
                rects = [r for (a, b, c, d) in rects for r in ((a, 0.5 * (a + b) - 0.5 * GAP, c, d), (0.5 * (a + b) + 0.5 * GAP, b, c, d))]
            shape = str(rng.choice(["round", "chamfer", "notch"])); rr = {"round": 3.0, "chamfer": 0.6, "notch": 1.5}[shape]
            for (a, b, c, d) in rects:
                parts_.append(slab(a, b, c, d, 2.0, 4.6, rr if d - c > 6.5 else 0.6, 0.6 if shape == "notch" else rr, chamfer=1.2, cap=0.45))
            rec.update(L2=len(rects), shape=shape)
            a, b, c, d = rects[0]
            if feat == "vents":
                ns = 0
                for (a, b, c, d) in rects:
                    n = int((b - a - 2.0) // 4.6)
                    for k in range(n):
                        cx = a + (b - a) / (n + 1) * (k + 1)
                        cut.append(slab(cx - 1.2, cx + 1.2, c + 1.5, max(c + 6.5, d - 1.5), 0.98, 7.0, 1.19, 1.19, chamfer=0.0)); ns += 1
                rec.update(slots=ns, slot_w=2.4)
            elif feat == "grooves":
                ng = 0
                for (a, b, c, d) in rects:
                    for yy in ((c + d) / 2,) if d - c < 10 else (c + (d - c) / 3, c + 2 * (d - c) / 3):
                        cut.append(slab(a - 1.0, b + 1.0, yy - 1.2, yy + 1.2, 3.5, 7.0, 0.0, 0.0, chamfer=0.0)); ng += 1
                    if b - a > 14:
                        xx = a + (b - a) * (0.3 + 0.4 * rng.random())
                        cut.append(slab(xx - 1.2, xx + 1.2, c - 1.0, d + 1.0, 3.5, 7.0, 0.0, 0.0, chamfer=0.0)); ng += 1
                rec.update(grooves=ng, groove_w=2.4, groove_depth=1.1)
            elif feat == "label":
                lw, lh = b - a - 3.0, min(7.0, d - c - 2.6); cx, cy = 0.5 * (a + b), 0.5 * (c + d)
                cut.append(slab(cx - 0.5 * lw, cx + 0.5 * lw, cy - 0.5 * lh, cy + 0.5 * lh, 3.9, 7.0, 0.6, 0.6, chamfer=0.0))
                ns = 0
                for s in np.arange(cx - 0.5 * lw - lh, cx + 0.5 * lw + lh, 4.6):
                    poly = clip_rect([(s, cy - 0.5 * lh), (s + 2.2, cy - 0.5 * lh), (s + 2.2 + lh, cy + 0.5 * lh), (s + lh, cy + 0.5 * lh)],
                                     cx - 0.5 * lw, cx + 0.5 * lw, cy - 0.5 * lh, cy + 0.5 * lh)
                    if len(poly) >= 3 and abs(np.cross(np.subtract(poly[1], poly[0]), np.subtract(poly[2], poly[0]))) > 0.3:
                        extra.append((*prism(poly, 3.85, 4.5), L_EDGE)); ns += 1
                rec.update(hazard_stripes=ns, label_mm=[round(lw, 1), round(lh, 1)])
            elif feat == "text":
                txt = texts[int(rng.integers(0, len(texts)))]
                Vt, Tt, hh = text_cutter(txt, 0.5 * (a + b), 0.5 * (c + d), b - a - 2.5, min(5.0, d - c - 2.0), 4.0, 5.5)
                cut.append((Vt, Tt)); rec.update(text=txt, text_h_mm=hh, engrave_depth=0.6)
            elif feat == "bolts4":
                cx, cy = 0.5 * (a + b), 0.5 * (c + d); sx = min(3.2, 0.5 * (b - a) - 2.0); sy = min(2.6, 0.5 * (d - c) - 1.8)
                for dx_ in (-sx, sx):
                    for dy_ in (-sy, sy):
                        extra.append((*bolt(cx + dx_, cy + dy_, 4.6, 1.5, 1.0), L_BRIGHT))
                rec["bolts"] += 4
        V, T = merge(*parts_)
        if cut:
            V, T = boolean_cut([(V, T)], cut)
        FL = classify(V, T, [(4.6, L_PLATE), (2.6, L_FRAME)])
        pieces.append((V, T, FL, True))
        for (Ve, Te, lay) in extra:
            pieces.append((Ve, Te, np.full(len(Te), lay), False))
        log["plates"].append(rec)
    # L0 under-layer (dark), window openings cut through it
    V0, T0 = slab(xa0, xa1, 0.0, L, 0.0, 1.0, 1.5, 1.5, chamfer=0.3)
    if cut_L0:
        V0, T0 = boolean_cut([(V0, T0)], cut_L0)
    pieces.append((V0, T0, np.full(len(T0), L_CAV), True))
    # hose channel
    c0, c1 = chan; xs = [c0 + (c1 - c0) * (k + 1) / (ntube + 1) for k in range(ntube)]
    for xt in xs:
        Vh, Th = cyl((xt, 0.8, 1.0 + rtube), (xt, L - 0.8, 1.0 + rtube), rtube, 10, step=8.0); pieces.append((Vh, Th, np.full(len(Th), L_CORE), False))
        for (f0, f1) in ((0.6, 4.2), (L - 4.2, L - 0.6)):
            Vf, Tf = prism_y(hexa(xt, 1.0 + rtube, rtube + 0.9, 0.0), f0, f1); pieces.append((Vf, Tf, np.full(len(Tf), L_BRIGHT), False))
    ztop = 1.0 + 2 * rtube
    for (y0, y1) in bands:
        yc = 0.5 * (y0 + y1)
        Vs, Ts = merge(slab(c0 - 0.4, c1 + 0.4, yc - 1.5, yc + 1.5, ztop - 0.05, ztop + 1.2, 0.0, 0.0, chamfer=0.5, cap=0.45),
                       slab(c0 - 0.4, c0 + 1.4, yc - 1.5, yc + 1.5, 0.95, ztop, 0.0, 0.0, chamfer=0.0),
                       slab(c1 - 1.4, c1 + 0.4, yc - 1.5, yc + 1.5, 0.95, ztop, 0.0, 0.0, chamfer=0.0))
        pieces.append((Vs, Ts, classify(Vs, Ts, [(ztop + 1.2, L_FRAME)]), True))
        for bx in (c0 + 0.5, c1 - 0.5):
            Vb, Tb = bolt(bx, yc, ztop + 1.2, 1.1, 0.8); pieces.append((Vb, Tb, np.full(len(Tb), L_BRIGHT), False))
    if teal and ntube >= 2:
        xm = 0.5 * (xs[0] + xs[1]); Vt, Tt = slab(xm - 0.8, xm + 0.8, 5.0, L - 5.0, 0.95, 1.5, 0.0, 0.0, chamfer=0.0)
        pieces.append((Vt, Tt, np.full(len(Tt), L_TEAL), True)); log["teal_strip_mm"] = [1.6, round(L - 10.0, 1)]
    out, fls = [], []
    for (V, T, FL, sl) in pieces:
        if sl:
            V, T, FL = slice_layers(V, T, FL, 8.0)
        out.append((V, T)); fls.append(FL)
    V, T = merge(*out); FL = np.concatenate(fls)
    log["layer_tris_flat"] = {int(k): int((FL == k).sum()) for k in np.unique(FL)}
    return V, T, FL, log


def gear_ring(y0, y1, r_in, r_root, r_tip, n, seg=48):
    """spur ring around the TF Y axis: hub band (gunmetal) + n trapezoid teeth (edge light)."""
    Vb, Tb = band(y0, y1, r_root, r_in, seg); parts_ = [(Vb, Tb)]; fl = [np.full(len(Tb), L_FRAME)]
    hr = 0.5 * 0.55 * 2 * math.pi * r_root / n; ht = 0.6 * hr
    for k in range(n):
        a = 2 * math.pi * k / n; d = np.array([math.cos(a), math.sin(a)]); t = np.array([-math.sin(a), math.cos(a)])
        poly = [tuple(d * (r_root - 0.4) - t * hr), tuple(d * (r_root - 0.4) + t * hr), tuple(d * r_tip + t * ht), tuple(d * r_tip - t * ht)]
        Vt, Tt = prism_y(poly, y0 + 0.4, y1 - 0.4); parts_.append((Vt, Tt)); fl.append(np.full(len(Tt), L_EDGE))
    V, T = merge(*parts_); return V, T, np.concatenate(fl)


def az_dir(a_deg):
    a = math.radians(a_deg); return np.array([-math.sin(a), -math.cos(a)])      # (x, z) of azimuth a (same convention as wrap's roll)


# ---------------------------------------------------------------- shells B, A (forearm), facing the first-person camera
CAM_AZ = {"A": 170.0, "B": 167.0, "C": 130.0}       # camera azimuth about the forearm axis per segment (c6_screenmap.py meta): B / C at Combo3 f0;
#                                                     A is off screen at f0 - mean of f0 / f30 / f39 (205 / 138 / 161)
needB = max(radial_max(SEG["B"], 125.0, 181.0), radial_max(SEG["C"], 153.0, 181.0)) + 1.0
needA = max(radial_max(SEG["A"], 46.0, 121.0), radial_max(SEG["B"], 93.0, 121.0)) + 1.0
SPEC = {"B": dict(R0=needB, arc=200.0, y0=125.0, L=56.0, fracs=(0.42, 0.31, 0.27), ntube=2, window_band=0,
                  feats=["label", "vents", "text", "grooves", "bolts4", "vents", "grooves", "bolts4", "grooves"],
                  texts=["CA6-B 0417", "HYD 21 MPa", "SN 7741-B"], bone="Mech_SleeveB", rolls=(150, 160, 140, 170, 130, 180)),
        "A": dict(R0=needA, arc=240.0, y0=46.0, L=75.0, fracs=(0.36, 0.34, 0.30), ntube=3, window_band=1,
                  feats=["vents", "label", "text", "grooves", "bolts4", "vents", "grooves", "text", "bolts4", "grooves", "vents", "grooves"],
                  texts=["CA6-A 0388", "NO STEP", "SN 7741-A", "LOT 06"], bone="Mech_SleeveA", rolls=(180, 190, 170, 200, 160))}
for s in ("B", "A"):
    sp = SPEC[s]; nm = "PL_Shell" + s; R0 = sp["R0"]; best = None
    for roll in sp["rolls"]:
        cam_x = R0 * math.radians(CAM_AZ[s] - roll)
        chan = (cam_x + 18.0, cam_x + 18.0 + 6.0 * sp["ntube"]) if s == "B" else (cam_x + 26.0, cam_x + 26.0 + 6.0 * sp["ntube"])
        V, T, FL, glog = armor(nm, R0, sp["arc"], sp["L"], sp["fracs"], chan, sp["ntube"], cam_x, sp["window_band"], sp["feats"], sp["texts"])
        V = V.copy(); V[:, 1] += sp["y0"]; U = wrap(V, R0, math.radians(roll))
        tmp = add_panel("tmp_shell", sp["bone"], TFA, U, T, FL, "CA6_Forearm"); NS = near_sets(tmp, cur_U(tmp))
        dmin = min_d(tmp, cur_U(tmp), NS) if NS else 99.0; del PARTS["tmp_shell"]; roll_log.setdefault(nm, {})[roll] = round(dmin, 2)
        if best is None or dmin > best[1] + 0.5:
            best = (roll, dmin, U, T, FL, glog, cam_x, chan)
        if dmin >= 4.0:
            break
    roll, dmin, U, T, FL, glog, cam_x, chan = best
    add_panel(nm, sp["bone"], TFA, U, T, FL, "CA6_Forearm")
    nest_log[nm] = {"y_mm": [sp["y0"], sp["y0"] + sp["L"]], "inner_r": round(R0, 2), "arc_deg": sp["arc"], "roll_deg": roll, "cam_x_mm": round(cam_x, 1),
                    "thickness_mm": {"L0": 1.0, "L1_top": 2.6, "L2_top": 4.6, "clamp_top": round(1.0 + 4 * 1.1 + 1.2, 1)}, "katana_min_at_roll_mm": round(dmin, 2)}
    GREEBLE_LOG[nm] = glog
    # window gear: a spur ring on the segment's own bone, coaxial with the core (twist / telescoping invariant), under the window
    win = next(p for p in glog["plates"] if p["feature"] == "window")
    yw = sp["y0"] + 0.5 * (win["y"][0] + win["y"][1]); r_in = 12.2 if s == "A" else 13.4          # A: on its own core A (r 12); B: clears core A
    Vg, Tg, Fg = gear_ring(yw - 4.0, yw + 4.0, r_in, r_in + 4.0, r_in + 7.0, 16)
    add_panel("DT_Gear" + s, sp["bone"], TFA, Vg, Tg, Fg, "CA6_Forearm"); GREEBLE_PARTS.append("DT_Gear" + s)
    GREEBLE_LOG["DT_Gear" + s] = {"y_mm": [round(yw - 4, 1), round(yw + 4, 1)], "r_in": r_in, "r_tip": r_in + 7.0, "teeth": 16}

# ---------------------------------------------------------------- segment C: exposed actuators + hose bundle in the gap between shell B and the cuff
FC = cur_U(PARTS["FA_C"], True); rr_ = np.sqrt(FC[:, 0] ** 2 + FC[:, 2] ** 2)
mC = (FC[:, 1] > 158) & (FC[:, 1] < 198) & (rr_ > 22.0); azC = np.degrees(np.arctan2(-FC[mC, 0], -FC[mC, 2])) % 360
occ = {a: int((np.abs(((azC - a) + 180) % 360 - 180) < 8).sum()) for a in range(60, 205, 5)}
picks = []
for a in sorted(occ, key=lambda a: (occ[a], abs(a - 115))):
    if all(abs(a - b) >= 26 for b in picks):
        picks.append(a)
    if len(picks) == 3:
        break
r_ax = min(28.0, needB - 0.8 - 2.7)
act = []; fl = []
for a in picks[:2]:
    d = az_dir(a); P = lambda y, rad=r_ax: (d[0] * rad, y, d[1] * rad)
    for (V_, T_, lay) in ((*cyl(P(158.0), P(186.0), 2.7, 12), L_FRAME), (*cyl(P(184.0), P(186.6), 3.3, 12), L_EDGE), (*cyl(P(186.0), P(199.8), 1.4, 10), L_BRIGHT),
                          (*sphere(P(157.0), 2.6, 1), L_CORE), (*sphere(P(200.0), 2.2, 1), L_CORE)):
        act.append((V_, T_)); fl.append(np.full(len(T_), lay))
dC = az_dir(picks[2]); tC = np.array([dC[1], -dC[0]])
for o in (-2.2, 0.0, 2.2):
    c0 = dC * (r_ax + 0.4) + tC * o
    V_, T_ = cyl((c0[0], 157.0, c0[1]), (c0[0], 200.5, c0[1]), 1.1, 8); act.append((V_, T_)); fl.append(np.full(len(T_), L_CORE))
for yb in (166.0, 190.0):
    c0 = dC * (r_ax + 0.4); V_, T_ = cyl((c0[0], yb, c0[1]), (c0[0], yb + 2.4, c0[1]), 3.4, 12); act.append((V_, T_)); fl.append(np.full(len(T_), L_FRAME))
Va, Ta = merge(*act); add_panel("DT_ActuatorsC", "Mech_SleeveC", TFA, Va, Ta, np.concatenate(fl), "CA6_Forearm"); GREEBLE_PARTS.append("DT_ActuatorsC")
GREEBLE_LOG["DT_ActuatorsC"] = {"azimuths_deg": picks, "cage_occupancy": {a: occ[a] for a in picks}, "axis_r_mm": round(r_ax, 2),
                                "actuators": "2 x (barrel r2.7 y158-186, collar r3.3, rod r1.4 y186-199.8, ball ends)", "hoses": "3 x r1.1 y157-200.5, 2 clamps r3.4"}

# ---------------------------------------------------------------- wrist cuff on segment C: toothed ring + graduated (rotating) ring, end blocks with bolts
need1 = radial_max(SEG["C"], 200.0, 210.0) + 0.6; need2 = radial_max(SEG["C"], 210.0, 220.0) + 0.6


def cuff_pieces(roll_deg):
    W1 = need1 * math.radians(300.0); W2 = need2 * math.radians(300.0); out = []
    Vb, Tb = slab(-0.5 * W1, 0.5 * W1, 0.0, 8.0, 0.0, 1.0, 1.0, 1.0, chamfer=0.3); Va = [(Vb, Tb, classify(Vb, Tb, [(1.0, L_FRAME)]))]
    nt = int(W1 // 5.0)
    for k in range(nt):
        x = -0.5 * W1 + (k + 0.5) * W1 / nt; Vt, Tt = slab(x - 1.2, x + 1.2, 0.8, 7.2, 0.6, 2.2, 0.0, 0.0, chamfer=0.5, cap=0.45)
        Va.append((Vt, Tt, classify(Vt, Tt, [(2.2, L_PLATE)])))
    xe_ = []
    for xe in (-0.5 * W1, 0.5 * W1):
        a0, a1 = (xe, xe + 4.5) if xe < 0 else (xe - 4.5, xe)
        Ve, Te = slab(a0, a1, 0.3, 7.7, 0.6, 2.6, 0.6, 0.6, chamfer=0.6, cap=0.45); Va.append((Ve, Te, classify(Ve, Te, [(2.6, L_FRAME)])))
        Vb_, Tb_ = bolt(0.5 * (a0 + a1), 4.0, 2.6, 1.3, 0.9); Va.append((Vb_, Tb_, np.full(len(Tb_), L_BRIGHT)))
    V1, T1 = merge(*[(v, t) for v, t, _ in Va]); F1 = np.concatenate([f for _, _, f in Va]); V1, T1, F1 = slice_layers(V1, T1, F1, 6.0)
    V1 = V1.copy(); V1[:, 1] += 201.0
    # graduated ring: 1.8 mm band, engraved ticks every 8 mm (5.0 / 2.8 mm long, 2.2 wide, 0.9 deep), teal index toward the camera
    Vb, Tb = slab(-0.5 * W2, 0.5 * W2, 0.0, 8.0, 0.0, 1.8, 1.0, 1.0, chamfer=0.6, cap=0.45); cuts = []
    nk = int(W2 // 8.0)
    for k in range(nk):
        x = -0.5 * W2 + (k + 0.5) * W2 / nk; ln = 5.0 if k % 2 == 0 else 2.8
        cuts.append(slab(x - 1.1, x + 1.1, 8.0 - ln, 9.0, 0.9, 3.0, 0.0, 0.0, chamfer=0.0))
    Vb, Tb = boolean_cut([(Vb, Tb)], cuts); P2 = [(Vb, Tb, classify(Vb, Tb, [(1.8, L_PLATE)]))]
    xi = need2 * math.radians(((CAM_AZ["C"] - roll_deg + 180) % 360) - 180)
    xi = float(np.clip(xi, -0.5 * W2 + 6, 0.5 * W2 - 6))
    Vt, Tt = prism([(xi - 1.6, 0.6), (xi + 1.6, 0.6), (xi, 3.4)], 1.2, 1.95); P2.append((Vt, Tt, np.full(len(Tt), L_TEAL)))
    for xe in (-0.5 * W2, 0.5 * W2):
        a0, a1 = (xe, xe + 4.5) if xe < 0 else (xe - 4.5, xe)
        Ve, Te = slab(a0, a1, 0.3, 7.7, 1.2, 2.6, 0.6, 0.6, chamfer=0.6, cap=0.45); P2.append((Ve, Te, classify(Ve, Te, [(2.6, L_FRAME)])))
        Vb_, Tb_ = bolt(0.5 * (a0 + a1), 4.0, 2.6, 1.3, 0.9); P2.append((Vb_, Tb_, np.full(len(Tb_), L_BRIGHT)))
    V2, T2 = merge(*[(v, t) for v, t, _ in P2]); F2 = np.concatenate([f for _, _, f in P2]); V2, T2, F2 = slice_layers(V2, T2, F2, 6.0)
    V2 = V2.copy(); V2[:, 1] += 211.0
    U = merge((wrap(V1, need1, math.radians(roll_deg)), T1), (wrap(V2, need2, math.radians(roll_deg)), T2))
    return U[0], U[1], np.concatenate([F1, F2]), {"teeth": nt, "ticks": nk, "tick_w": 2.2, "teal_index_x_mm": round(xi, 1)}


best = None
for roll in range(0, 360, 30):
    U, T, FL, clog = cuff_pieces(roll)
    tmp = add_panel("tmp_cuff", "Mech_SleeveC", TFA, U, T, FL, "CA6_Wrist"); NS = near_sets(tmp, cur_U(tmp))
    dmin = min_d(tmp, cur_U(tmp), NS) if NS else 99.0; del PARTS["tmp_cuff"]; roll_log.setdefault("PL_WristCuff", {})[roll] = round(dmin, 2)
    if best is None or dmin > best[1]:
        best = (roll, dmin, U, T, FL, clog)
roll, dmin, U, T, FL, clog = best
add_panel("PL_WristCuff", "Mech_SleeveC", TFA, U, T, FL, "CA6_Wrist")
nest_log["PL_WristCuff"] = {"y_mm": [201, 219], "inner_r": [round(need1, 2), round(need2, 2)], "arc_deg": 300, "roll_deg": roll,
                            "outer_r_mm": [round(need1 + 2.2, 2), round(need2 + 1.95, 2)], "katana_min_at_roll_mm": round(dmin, 2)}
GREEBLE_LOG["PL_WristCuff"] = clog
LOG["greeble"] = GREEBLE_LOG
