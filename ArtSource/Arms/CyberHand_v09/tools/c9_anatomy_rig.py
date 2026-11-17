# v09 ideas helper bones + constraints (exec'd inside c9_build.py after the part placement, before the poses are sampled).
# Uses: rig, RB, TFA, TUA, TH, MM, PARTS, cur_U, assign, scn, LOG, np, math, Vector, say, IDEA.
# Every helper bone is a child of an existing bone (existing bones, names, hierarchy and approved keys untouched) and is driven only by
# constraints (Stretch To, Damped Track, Copy Location, Transformation) - no drivers, no Python.
# Kept from v07 / v08b (hand / elbow): hand extensor tendons (Mech_Ana_HT_*), biceps sheath, triceps rod + sheath, 3-stage elbow piston middle.
# Idea-specific helpers come from tools/c9_i<IDEA>_rig.py, which fills these lists (forearm frame "F" = Forearm.R rest, hand frame "H" = Hand.R
# rest, mm):
#   CYLS   forearm 3-stage cylinders between a carriage on Mech_SleeveA and one on Mech_SleeveC (v08b pattern): dict(az, r, ya, yc, se) -
#          carriage slides: A with the elbow flexion (+-SLIDE_ELBOW * se), C with wrist flexion / deviation / twist
#   HOSES  stretched bundles Mech_SleeveA -> target on Mech_SleeveC: dict(az, r, ya, yc)
#   PIST   generic 3-stage pistons: dict(name, a=(bone, frame, point), b=(bone, frame, point)) -> bones <name>_A / _B (anchors, no deform),
#          <name>_PB barrel (child of a's bone, Damped Track _B), <name>_PR rod (child of b's bone, Damped Track _A), <name>_PM middle
#          (Copy Location _A 1.0 + _B 0.5, Damped Track _B)
#   STR    stretched members (cables, tendons, rods): dict(name, a=(bone, frame, point), b=(bone, frame, point)) -> <name> (child of a's bone,
#          Stretch To <name>_T, no volume change) + target <name>_T (child of b's bone)
#   SPIN   spinning parts: dict(name, bone, frame, p, d, src, ax, ratio) -> <name> (child of bone, head p, axis d) whose own Y rotation =
#          ratio x the source rotation (Transformation, rotation -> rotation)
ANA = {"bones": {}, "drives": {}, "ranges_deg": {}, "points_mm": {}}
#   SLDR   slider-crank (v09 final): dict(name, bone, p, target=(bone, frame, point), L, iters) -> <name> (child of bone at p, axis = forearm
#          +y = the piston line: rod end, slides only along its own Y), <name>_T (child of the target bone at the hinge, no deform), <name>_L
#          (link, child of <name>, Damped Track <name>_T).  <name>: [Limit Distance <name>_T = L (on surface), Limit Location LOCAL x = z = 0]
#          x iters - the rod end is pulled onto the sphere of radius L round the hinge and projected back onto the piston line (fixed-point
#          iteration; residual over every pose logged by the parts file)
CYLS, HOSES, PIST, STR, SPIN, SLDR = [], [], [], [], [], []
SLIDE_ELBOW, SLIDE_WRIST, SLIDE_TWIST = 3.0, 4.5, 1.5   # half amplitudes (mm) of the forearm cylinder carriages
exec(open(os.path.join(ROOT, "tools", "c9_i%d_rig.py" % IDEA)).read())
HAND_T = [("I", "Index_1_MCP.R"), ("M", "Middle_1_MCP.R"), ("R", "Ring_1_MCP.R"), ("P", "Pinky_1_MCP.R")]
HT_SLIDE = 7.0                                    # mm, hand extensor tendon slide over the MCP range
TRI_U = (-53.0, 236.0, 0.0); TRI_F = (-50.0, -18.0, 0.0)   # triceps ends: upper-arm frame / forearm frame (mm), medial side, F behind the pivot


def azv(a, r):
    a = math.radians(a); return np.array([-math.sin(a) * r, 0.0, -math.cos(a) * r])


def armp(M, p):
    return M @ Vector((p[0] * MM, p[1] * MM, p[2] * MM))


def local_rot(b):
    pb = rig.pose.bones[b]; par = pb.parent
    rel = RB[par.name].matrix_local.inverted() @ RB[b].matrix_local
    return (par.matrix @ rel).inverted() @ pb.matrix


def src_value(b, ax):
    M = local_rot(b).to_3x3().normalized()
    if ax == "Y":                                  # twist about the bone's Y axis (swing-twist decomposition, as SWING_TWIST_Y)
        q = M.to_quaternion(); return 2.0 * math.atan2(q.y, q.w)
    e = M.to_euler("XYZ"); return {"X": e.x, "Z": e.z}[ax]


# ranges of the driving rotations over every arm action in the file (Combo3 + the appended moves6 v05 actions), 0.25-frame steps
SRC = [("Hand.R", "X"), ("Hand.R", "Z"), ("ForearmTwist_Wrist.R", "Y"), ("Forearm.R", "X")] + [(b, "X") for _, b in HAND_T]
ARM_ACTIONS = [a.name for a in bpy.data.actions if a.name in ("Combo3_Attack3", "Combo3_Recover_After1", "Combo3_Recover_After2")
               or (a.name.startswith("Katana_") and not a.name.endswith(("_CamFX", "_BodyFX", "_ScabbardProxy", "_SwordParent")))]
vals = {k: [] for k in SRC}
for an in ARM_ACTIONS:
    assign(an); f0, f1 = bpy.data.actions[an].frame_range
    for i in range(int(round((f1 - f0) * 4)) + 1):
        f = f0 + i / 4.0; scn.frame_set(int(math.floor(f + 1e-9)), subframe=max(0.0, f - math.floor(f + 1e-9)))
        for (b, ax) in SRC:
            vals[(b, ax)].append(src_value(b, ax))
RANGE = {}
for k, v in vals.items():
    lo, hi = min(v), max(v)
    if hi - lo < math.radians(2.0):
        m = 0.5 * (lo + hi); lo, hi = m - math.radians(1.0), m + math.radians(1.0)
    RANGE[k] = (lo, hi); ANA["ranges_deg"]["%s.%s" % k] = [round(math.degrees(lo), 1), round(math.degrees(hi), 1)]
ANA["range_actions"] = ARM_ACTIONS
scn.frame_set(0)

# ---- bones (edit mode)
rig.hide_set(False); rig.hide_viewport = False
for o in list(bpy.context.selected_objects):
    o.select_set(False)
rig.select_set(True); bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
EB = rig.data.edit_bones
YDIR = (TFA.to_3x3() @ Vector((0, 1, 0))).normalized()


def mk(name, parent, head, tail, deform=True):
    e = EB.new(name); e.head = head; e.tail = tail; e.parent = EB[parent]; e.use_connect = False; e.use_deform = deform; e.inherit_scale = "NONE"
    ANA["bones"][name] = {"parent": parent, "deform": deform, "length_mm": round((tail - head).length / MM, 2)}
    return e


PT = {}


def fp(frame, p):
    return armp(TFA if frame == "F" else TH, p)


for k, c_ in enumerate(CYLS):
    pa = np.array([0, c_["ya"], 0]) + azv(c_["az"], c_["r"]); pc = np.array([0, c_["yc"], 0]) + azv(c_["az"], c_["r"]); PT["P%d" % k] = (pa, pc)
    mk("Mech_Ana_PA_%d" % k, "Mech_SleeveA", armp(TFA, pa), armp(TFA, pa) + YDIR * 0.004)
    mk("Mech_Ana_PC_%d" % k, "Mech_SleeveC", armp(TFA, pc), armp(TFA, pc) + YDIR * 0.004)
    mk("Mech_Ana_PM_%d" % k, "Mech_SleeveA", armp(TFA, 0.5 * (pa + pc)), armp(TFA, pc))
    mk("Mech_Ana_PB_%d" % k, "Mech_Ana_PA_%d" % k, armp(TFA, pa), armp(TFA, pc))
    mk("Mech_Ana_PR_%d" % k, "Mech_Ana_PC_%d" % k, armp(TFA, pc), armp(TFA, pa))
    ANA["points_mm"]["cylinder_%d" % k] = {"a_end": pa.round(2).tolist(), "c_end": pc.round(2).tolist(), "az_deg": c_["az"]}
for k, h_ in enumerate(HOSES):
    ha = np.array([0, h_["ya"], 0]) + azv(h_["az"], h_["r"]); hc = np.array([0, h_["yc"], 0]) + azv(h_["az"], h_["r"]); PT["H%d" % k] = (ha, hc)
    mk("Mech_Ana_H_%d" % k, "Mech_SleeveA", armp(TFA, ha), armp(TFA, hc))
    mk("Mech_Ana_HT%d" % k, "Mech_SleeveC", armp(TFA, hc), armp(TFA, hc) + YDIR * 0.004, deform=False)
    ANA["points_mm"]["hose_%d" % k] = {"a_end": ha.round(2).tolist(), "c_end": hc.round(2).tolist(), "az_deg": h_["az"]}
for q in PIST:
    A_ = fp(q["a"][1], q["a"][2]); B_ = fp(q["b"][1], q["b"][2]); d_ = (B_ - A_).normalized(); n = q["name"]
    mk(n + "_A", q["a"][0], A_, A_ + d_ * 0.004, deform=False); mk(n + "_B", q["b"][0], B_, B_ - d_ * 0.004, deform=False)
    mk(n + "_PB", q["a"][0], A_, B_); mk(n + "_PR", q["b"][0], B_, A_); mk(n + "_PM", q["a"][0], 0.5 * (A_ + B_), B_)
    q["A_arm"] = np.array(A_[:]) / MM; q["B_arm"] = np.array(B_[:]) / MM
    ANA["points_mm"]["piston_" + n] = {"a": [q["a"][0], q["a"][1], list(q["a"][2])], "b": [q["b"][0], q["b"][1], list(q["b"][2])]}
for q in STR:
    A_ = fp(q["a"][1], q["a"][2]); B_ = fp(q["b"][1], q["b"][2]); n = q["name"]
    mk(n, q["a"][0], A_, B_); mk(n + "_T", q["b"][0], B_, B_ + (B_ - A_).normalized() * 0.004, deform=False)
    q["A_arm"] = np.array(A_[:]) / MM; q["B_arm"] = np.array(B_[:]) / MM
for q in SPIN:
    H_ = fp(q["frame"], q["p"]); D_ = ((TFA if q["frame"] == "F" else TH).to_3x3() @ Vector(q["d"])).normalized()
    mk(q["name"], q["bone"], H_, H_ + D_ * 0.006); q["H_arm"] = np.array(H_[:]) / MM
for q in SLDR:
    H_ = fp("F", q["p"]); T_ = fp(q["target"][1], q["target"][2]); n = q["name"]
    mk(n, q["bone"], H_, H_ + (TFA.to_3x3() @ Vector((0, 1, 0))).normalized() * 0.006)
    mk(n + "_T", q["target"][0], T_, T_ + (T_ - H_).normalized() * 0.004, deform=False)
    mk(n + "_L", n, H_, T_)
    q["H_arm"] = np.array(H_[:]) / MM; q["T_arm"] = np.array(T_[:]) / MM
    ANA["points_mm"]["slider_" + n] = {"rod_end_F": list(q["p"]), "hinge": [q["target"][0], q["target"][1], list(q["target"][2])], "L": q["L"]}
# biceps sheath around the elbow piston, triceps rod + sheath (v07)
aU = RB["Mech_PistonAnchorU"].head_local.copy(); aF = RB["Mech_PistonAnchorF"].head_local.copy()
mk("Mech_Ana_Bic", "Mech_ElbowHubU", aU, aF)
mk("Mech_Ana_PistonMid", "Mech_ElbowHubU", 0.5 * (aU + aF), aF)          # v08: middle stage of the elbow piston (moves6 bends the elbow deeper)
tU = armp(TUA, TRI_U); tF = armp(TFA, TRI_F)
mk("Mech_Ana_TriUT", "Mech_ElbowHubU", tU, tU + (tU - tF).normalized() * 0.004, deform=False)
mk("Mech_Ana_TriFT", "Mech_ElbowHubF", tF, tF + (tF - tU).normalized() * 0.004, deform=False)
mk("Mech_Ana_TriP", "Mech_ElbowHubU", tU, tF)
mk("Mech_Ana_TriD", "Mech_ElbowHubF", tF, tU)
mk("Mech_Ana_TriS", "Mech_ElbowHubU", tU, tF)
# hand extensor tendons (v07): along the v01 tendon lines (Mech_Tendon_*), lifted 2.2 mm above the dorsal surface of the hand parts
HSRC = np.vstack([cur_U(p, True) for n, p in PARTS.items() if p["bone"] == "Hand.R"])
THi = TH.inverted(); HT = {}
for k, src in HAND_T:
    h = np.array((THi @ RB["Mech_Tendon_" + k].head_local)[:]) / MM; t = np.array((THi @ RB["Mech_Tendon_" + k].tail_local)[:]) / MM
    d = (t - h) / np.linalg.norm(t - h); p0 = h + d * (22.0 - h[1]) / d[1]; p1 = p0 + d * 40.0
    zmin = 0.0
    for s in np.linspace(-4.0, 44.0, 25):
        q = p0 + d * s; m = (np.abs(HSRC[:, 0] - q[0]) < 3.6) & (np.abs(HSRC[:, 1] - q[1]) < 3.6)
        if m.any():
            zmin = min(zmin, float(HSRC[m, 2].min()) - (q[2] - p0[2]))
    off = zmin - 2.2 - p0[2]; p0 = p0 + np.array([0, 0, off]); p1 = p1 + np.array([0, 0, off])
    HT[k] = (p0, p1)
    mk("Mech_Ana_HT_" + k, "Hand.R", armp(TH, p0), armp(TH, p1))
    ANA["points_mm"]["hand_tendon_" + k] = {"start": p0.round(2).tolist(), "end": p1.round(2).tolist(), "lift_mm": round(-off, 2)}
bpy.ops.object.mode_set(mode="OBJECT")

# ---- constraints
PBn = rig.pose.bones


def stretch(owner, target, volume, bulge):
    c = PBn[owner].constraints.new("STRETCH_TO"); c.name = "ANA stretch"; c.target = rig; c.subtarget = target
    c.rest_length = RB[owner].length; c.volume = volume; c.bulge = bulge
    if volume != "NO_VOLUME":
        c.use_bulge_min = True; c.bulge_min = 0.55; c.use_bulge_max = True; c.bulge_max = 1.6
    ANA["drives"][owner] = ANA["drives"].get(owner, []) + ["STRETCH_TO -> %s (%s, bulge %.1f)" % (target, volume, bulge)]


def track(owner, target):
    c = PBn[owner].constraints.new("DAMPED_TRACK"); c.name = "ANA aim"; c.target = rig; c.subtarget = target; c.track_axis = "TRACK_Y"
    ANA["drives"][owner] = ANA["drives"].get(owner, []) + ["DAMPED_TRACK -> %s" % target]


def slide(owner, src, ax, amp_mm, base_mm=0.0):
    """local Y offset of `owner` = linear map of the source bone's local rotation (its Combo3 + moves6 range) to [base - amp, base + amp]."""
    lo, hi = RANGE[(src, ax)]
    c = PBn[owner].constraints.new("TRANSFORM"); c.name = "ANA slide %s.%s" % (src, ax); c.target = rig; c.subtarget = src
    c.owner_space = "LOCAL"; c.target_space = "LOCAL"; c.map_from = "ROTATION"; c.map_to = "LOCATION"; c.use_motion_extrapolate = False
    c.from_rotation_mode = "SWING_TWIST_Y" if ax == "Y" else "XYZ"
    setattr(c, "from_min_%s_rot" % ax.lower(), lo); setattr(c, "from_max_%s_rot" % ax.lower(), hi)
    c.map_to_x_from = "X"; c.map_to_y_from = ax; c.map_to_z_from = "Z"
    c.to_min_x = c.to_max_x = 0.0; c.to_min_z = c.to_max_z = 0.0
    c.to_min_y = (base_mm - amp_mm) * MM; c.to_max_y = (base_mm + amp_mm) * MM; c.mix_mode = "ADD"
    ANA["drives"][owner] = ANA["drives"].get(owner, []) + ["TRANSFORM %s rot%s [%.1f, %.1f] deg -> loc Y [%+.1f, %+.1f] mm" % (
        src, ax, math.degrees(lo), math.degrees(hi), base_mm - amp_mm, base_mm + amp_mm)]


def midpoint(owner, a, b):
    for tgt, infl in ((a, 1.0), (b, 0.5)):
        c = PBn[owner].constraints.new("COPY_LOCATION"); c.name = "ANA mid"; c.target = rig; c.subtarget = tgt; c.influence = infl
    ANA["drives"][owner] = ["COPY_LOCATION -> %s (1.0), COPY_LOCATION -> %s (0.5) = mid point" % (a, b)]
    track(owner, b)


for k, c_ in enumerate(CYLS):
    a = math.radians(c_["az"]); se = c_.get("se", 1.0)
    slide("Mech_Ana_PA_%d" % k, "Forearm.R", "X", SLIDE_ELBOW * se)
    slide("Mech_Ana_PC_%d" % k, "Hand.R", "X", SLIDE_WRIST * math.cos(a))
    slide("Mech_Ana_PC_%d" % k, "Hand.R", "Z", SLIDE_WRIST * math.sin(a))
    slide("Mech_Ana_PC_%d" % k, "ForearmTwist_Wrist.R", "Y", SLIDE_TWIST * se)
    track("Mech_Ana_PB_%d" % k, "Mech_Ana_PC_%d" % k); track("Mech_Ana_PR_%d" % k, "Mech_Ana_PA_%d" % k)
    midpoint("Mech_Ana_PM_%d" % k, "Mech_Ana_PA_%d" % k, "Mech_Ana_PC_%d" % k)
for k, h_ in enumerate(HOSES):
    stretch("Mech_Ana_H_%d" % k, "Mech_Ana_HT%d" % k, "NO_VOLUME", 0.0)
for q in PIST:
    n = q["name"]; track(n + "_PB", n + "_B"); track(n + "_PR", n + "_A"); midpoint(n + "_PM", n + "_A", n + "_B")
for q in STR:
    stretch(q["name"], q["name"] + "_T", "NO_VOLUME", 0.0)
for q in SPIN:
    lo, hi = RANGE[(q["src"], q["ax"])]
    c = PBn[q["name"]].constraints.new("TRANSFORM"); c.name = "ANA spin"; c.target = rig; c.subtarget = q["src"]
    c.owner_space = "LOCAL"; c.target_space = "LOCAL"; c.map_from = "ROTATION"; c.map_to = "ROTATION"; c.use_motion_extrapolate = False
    c.from_rotation_mode = "SWING_TWIST_Y" if q["ax"] == "Y" else "XYZ"; c.to_euler_order = "XYZ"
    setattr(c, "from_min_%s_rot" % q["ax"].lower(), lo); setattr(c, "from_max_%s_rot" % q["ax"].lower(), hi)
    c.map_to_x_from = "X"; c.map_to_y_from = q["ax"]; c.map_to_z_from = "Z"
    c.to_min_x_rot = c.to_max_x_rot = 0.0; c.to_min_z_rot = c.to_max_z_rot = 0.0
    c.to_min_y_rot = lo * q["ratio"]; c.to_max_y_rot = hi * q["ratio"]; c.mix_mode_rot = "ADD"
    ANA["drives"][q["name"]] = ["TRANSFORM %s rot%s [%.1f, %.1f] deg -> own rotY x %.2f" % (q["src"], q["ax"], math.degrees(lo), math.degrees(hi), q["ratio"])]
for q in SLDR:
    n = q["name"]; pb = PBn[n]
    for k in range(q["iters"]):
        c = pb.constraints.new("LIMIT_DISTANCE"); c.name = "ANA link %d" % k; c.target = rig; c.subtarget = n + "_T"
        c.limit_mode = "LIMITDIST_ONSURFACE"; c.distance = q["L"] * MM
        c = pb.constraints.new("LIMIT_LOCATION"); c.name = "ANA line %d" % k; c.owner_space = "LOCAL"
        c.use_min_x = c.use_max_x = c.use_min_z = c.use_max_z = True; c.min_x = c.max_x = c.min_z = c.max_z = 0.0
    track(n + "_L", n + "_T")
    ANA["drives"][n] = ["(LIMIT_DISTANCE -> %s_T = %.1f mm on surface, LIMIT_LOCATION local x = z = 0) x %d" % (n, q["L"], q["iters"])]
stretch("Mech_Ana_Bic", "Mech_PistonAnchorF", "VOLUME_XZX", 0.6)
for tgt, infl in (("Mech_PistonAnchorU", 1.0), ("Mech_PistonAnchorF", 0.5)):
    c = PBn["Mech_Ana_PistonMid"].constraints.new("COPY_LOCATION"); c.name = "ANA mid"; c.target = rig; c.subtarget = tgt; c.influence = infl
ANA["drives"]["Mech_Ana_PistonMid"] = ["COPY_LOCATION -> PistonAnchorU (1.0), COPY_LOCATION -> PistonAnchorF (0.5) = mid point"]
track("Mech_Ana_PistonMid", "Mech_PistonAnchorF")
track("Mech_Ana_TriP", "Mech_Ana_TriFT"); track("Mech_Ana_TriD", "Mech_Ana_TriUT"); stretch("Mech_Ana_TriS", "Mech_Ana_TriFT", "VOLUME_XZX", 0.8)
for k, src in HAND_T:
    slide("Mech_Ana_HT_" + k, src, "X", 0.5 * HT_SLIDE, 0.5 * HT_SLIDE)
bpy.context.view_layer.update()
LOG["anatomy"] = ANA
say("anatomy rig", len(ANA["bones"]), "helper bones", "ranges over", len(ARM_ACTIONS), "actions")
