# v08b helper bones + constraints (exec'd inside c8b_build.py after the part placement, before the poses are sampled).
# Uses: rig, RB, TFA, TUA, TH, MM, PARTS, cur_U, assign, scn, LOG, np, math, Vector, say.
# Every helper bone is a child of an existing bone (existing bones, names, hierarchy and approved keys untouched) and is driven only by
# constraints (Stretch To, Damped Track, Transformation) - no drivers, no Python.
# Kept from v07 (hand / elbow): hand extensor tendons (Mech_Ana_HT_*), biceps sheath (Mech_Ana_Bic), triceps rod + sheath (Mech_Ana_Tri*).
# v08b forearm (structural frame around one exposed hydraulic press cylinder):
#   main cylinder (radius RS from the forearm axis, azimuth CYL_AZ = the open side seen by the game camera in the guard), three-stage telescope:
#                     barrel on Mech_Ana_PB_0 (child of the elbow-end carriage Mech_Ana_PA_0, Damped Track to the wrist-end carriage), rod on
#                     Mech_Ana_PR_0 (child of the wrist-end carriage Mech_Ana_PC_0, Damped Track back), middle sleeve on Mech_Ana_PM_0 (Copy Location
#                     PA 1.0 + PC 0.5 = mid point, Damped Track PC).  The carriages slide in rails: PA with the elbow flexion, PC with wrist flexion /
#                     deviation / forearm twist (Transformation constraints over the range those rotations take in Combo3 + moves6) -> the
#                     cylinder extends / retracts with wrist bend, wrist rotation, elbow bend and arm stretch.
#   2 braided hose bundles beside it: Mech_Ana_H_k (child of A) Stretch To (no volume) a target on C -> follow the stretch.
ANA = {"bones": {}, "drives": {}, "ranges_deg": {}, "points_mm": {}}
RS = 17.0                                         # radius of the cylinder axis (mm, forearm frame)
SAT_AZ = (225.0,)                                 # cylinder azimuth: the open side, turned 30 deg toward the lit top of the guard view (guard camera
                                                  # az A 174 / B 203 / C 233, top of the guard screen ~309; Combo3 f0 camera 205 / 167 / 130)
HOSE_AZ = (170.0, 280.0); RH = 13.0               # hose bundles: azimuths (55 deg either side of the cylinder), radius
YPA, YPC, YHA, YHC = 50.0, 186.0, 46.0, 188.0     # A / C anchor planes of the cylinder and hoses (forearm frame y, mm)
SLIDE_ELBOW, SLIDE_WRIST, SLIDE_TWIST = 3.0, 4.5, 1.5   # half amplitudes (mm): A carriage +-3, C carriage 4.5*sqrt2 + 1.5 = 7.9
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
for k, az in enumerate(SAT_AZ):
    pa = np.array([0, YPA, 0]) + azv(az, RS); pc = np.array([0, YPC, 0]) + azv(az, RS); PT["P%d" % k] = (pa, pc)
    mk("Mech_Ana_PA_%d" % k, "Mech_SleeveA", armp(TFA, pa), armp(TFA, pa) + YDIR * 0.004)
    mk("Mech_Ana_PC_%d" % k, "Mech_SleeveC", armp(TFA, pc), armp(TFA, pc) + YDIR * 0.004)
    mk("Mech_Ana_PM_%d" % k, "Mech_SleeveA", armp(TFA, 0.5 * (pa + pc)), armp(TFA, pc))
    mk("Mech_Ana_PB_%d" % k, "Mech_Ana_PA_%d" % k, armp(TFA, pa), armp(TFA, pc))
    mk("Mech_Ana_PR_%d" % k, "Mech_Ana_PC_%d" % k, armp(TFA, pc), armp(TFA, pa))
    ANA["points_mm"]["cylinder_%d" % k] = {"a_end": pa.round(2).tolist(), "c_end": pc.round(2).tolist(), "az_deg": az}
for k, az in enumerate(HOSE_AZ):
    ha = np.array([0, YHA, 0]) + azv(az, RH); hc = np.array([0, YHC, 0]) + azv(az, RH); PT["H%d" % k] = (ha, hc)
    mk("Mech_Ana_H_%d" % k, "Mech_SleeveA", armp(TFA, ha), armp(TFA, hc))
    mk("Mech_Ana_HT%d" % k, "Mech_SleeveC", armp(TFA, hc), armp(TFA, hc) + YDIR * 0.004, deform=False)
    ANA["points_mm"]["hose_%d" % k] = {"a_end": ha.round(2).tolist(), "c_end": hc.round(2).tolist(), "az_deg": az}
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


for k, az in enumerate(SAT_AZ):
    a = math.radians(az)
    slide("Mech_Ana_PA_%d" % k, "Forearm.R", "X", SLIDE_ELBOW * (1.0 if k != 1 else -1.0))
    slide("Mech_Ana_PC_%d" % k, "Hand.R", "X", SLIDE_WRIST * math.cos(a))
    slide("Mech_Ana_PC_%d" % k, "Hand.R", "Z", SLIDE_WRIST * math.sin(a))
    slide("Mech_Ana_PC_%d" % k, "ForearmTwist_Wrist.R", "Y", SLIDE_TWIST * (1.0 if k % 2 == 0 else -1.0))
    track("Mech_Ana_PB_%d" % k, "Mech_Ana_PC_%d" % k); track("Mech_Ana_PR_%d" % k, "Mech_Ana_PA_%d" % k)
    for tgt, infl in (("Mech_Ana_PA_%d" % k, 1.0), ("Mech_Ana_PC_%d" % k, 0.5)):
        c = PBn["Mech_Ana_PM_%d" % k].constraints.new("COPY_LOCATION"); c.name = "ANA mid"; c.target = rig; c.subtarget = tgt; c.influence = infl
    ANA["drives"]["Mech_Ana_PM_%d" % k] = ["COPY_LOCATION -> PA (1.0), COPY_LOCATION -> PC (0.5) = mid point"]
    track("Mech_Ana_PM_%d" % k, "Mech_Ana_PC_%d" % k)
for k, az in enumerate(HOSE_AZ):
    stretch("Mech_Ana_H_%d" % k, "Mech_Ana_HT%d" % k, "NO_VOLUME", 0.0)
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
