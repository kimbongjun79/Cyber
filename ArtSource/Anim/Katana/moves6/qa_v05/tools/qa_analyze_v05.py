"""v05 QA 요약: measure_v05/v04.json + keys_*.json + blend_inspect.json → qa_v05/qa_summary.json (시스템 Python).
python qa_analyze_v05.py"""
import json, math, os
import numpy as np

QA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = lambda n: json.load(open(os.path.join(QA, n), encoding="utf-8"))
M5, M4 = L("measure_v05.json"), L("measure_v04.json")
K5, K4, KP = L("keys_Moves6_anim_v05.json"), L("keys_Moves6_anim_v04.json"), L("keys_Moves6_keyposes_v01.json")
BI = L("blend_inspect.json")
EL = M5["limits"]["elbow_x"]; WL = M5["limits"]["wrist"][0]
OLD = ["Katana_Dash", "Katana_GuardEnter", "Katana_GuardHold", "Katana_GuardHit", "Katana_GuardExit", "Katana_GuardSlam",
       "Katana_JumpStart", "Katana_JumpAir", "Katana_JumpLand", "Katana_Draw", "Katana_Sheathe"]
HITS = {"A": "Katana_GuardHit", "B": "Katana_GuardHitHeavy", "C": "Katana_GuardHitLeft"}
TANY = math.tan(math.radians(30)); TANX = TANY * 16 / 9


def at(M, an, t):
    return next(s for s in M["actions"][an]["samples"] if abs(s["t"] - t) < 1e-6)


def margins(s):
    ex = s["elbow_x_deg"]; wx, _, wz = s["wrist_xyz_deg"]
    return dict(elbow=min(ex - EL[0], EL[1] - ex), wrist_x=min(wx - WL[0], WL[1] - wx), wrist_z=min(wz - WL[2], WL[3] - wz), twist=80 - abs(s["twist_y_deg"]))


def speeds(S, key="tip"):
    t = np.array([(a["t"] + b["t"]) / 2 for a, b in zip(S, S[1:])])
    v = np.array([np.linalg.norm(np.subtract(b[key], a[key])) * 1000 / (b["t"] - a["t"]) for a, b in zip(S, S[1:])])
    return t, v


def qdeg(a, b):
    return math.degrees(2 * math.acos(min(1, abs(float(np.dot(a, b))))))


def scr(pc):
    """카메라 공간 점 → 화면 % (x 오른쪽, y 아래)"""
    d = -pc[2]
    return [round(50 + pc[0] / (d * TANX) * 50, 1), round(50 - pc[1] / (d * TANY) * 50, 1)]


def reversals(S, key="elbow_rig"):
    P = np.array([s[key] for s in S]); T = [s["t"] for s in S]; D = np.diff(P, axis=0) * 1000; o = []
    for i in range(len(D) - 1):
        a, b = D[i], D[i + 1]; na, nb = np.linalg.norm(a), np.linalg.norm(b)
        if na > 5 and nb > 5:
            ang = math.degrees(math.acos(np.clip(a @ b / (na * nb), -1, 1)))
            if ang > 150:
                o.append([T[i + 1], round(ang, 1), round(na, 1), round(nb, 1)])
    return o


def pose_diff(a, b):
    d = {k: round(float(np.linalg.norm(np.subtract(a[k], b[k]))) * 1000, 3) for k in ("tip", "guard", "wrist", "elbow")}
    d["hand_rot_deg"] = round(qdeg(a["hand_q"], b["hand_q"]), 3)
    d["cam_deg"] = np.round(np.subtract(a["camfx_rot_deg"], b["camfx_rot_deg"]), 3).tolist()
    return d


out = {}
# 0) 액션 목록
names = sorted(BI["actions"])
out["actions"] = dict(count=len(names), guard_high_side=[n for n in names if "GuardHigh" in n or "GuardSide" in n],
                      new_vs_v04=sorted(set(K5["actions"]) - set(K4["actions"])), removed_vs_v04=sorted(set(K4["actions"]) - set(K5["actions"])))

# 1) 검사
scan = {}
for an, A in M5["actions"].items():
    S = A["samples"]; mg = [(margins(s), s["t"]) for s in S]
    mins = {k: min((m[k], t) for m, t in mg) for k in ("elbow", "wrist_x", "wrist_z", "twist")}
    d = {round(s["t"], 3): s for s in S}; ts = sorted(t for t in d if abs(t - round(t)) < 1e-6)
    t, v = speeds(S)
    scan[an] = dict(
        n=len(S), over_limit=sum(1 for m, _ in mg if min(m.values()) < -0.01),
        min_margin=min([round(x[0], 2), k, x[1]] for k, x in mins.items()),
        at_limit=[[tt, k] for m, tt in mg for k, x in m.items() if x < 0.05],
        ik_gap_max_mm=max(s["ik_gap_mm"] for s in S), rot_gap_max_deg=max(s["aim_full_gap_deg"] for s in S),
        sword_hit=[[s["t"], s["hit_sword_parts"]] for s in S if s["hit_sword_pairs"]],
        self_hit=[s["t"] for s in S if s["self_pairs"]],
        sword_socket_dev_max_mm=max(np.linalg.norm(s["sock_rel_t"]) * 1000 for s in S if s["infl"]["M6_ChildOf_Hand"] == 1.0),
        twist_step_max_deg=round(max(abs(b["twist_y_deg"] - a["twist_y_deg"]) for a, b in zip(S, S[1:])), 2),
        wrist_step_max_deg=round(float(np.abs(np.diff([s["wrist_xyz_deg"] for s in S], axis=0)).max()), 2),
        elbow_reversal=reversals(S), tip_peak=[round(float(v.max())), float(t[np.argmax(v)])],
        tip_per_frame_max_mm=round(max(np.linalg.norm(np.subtract(d[b]["tip"], d[a]["tip"])) * 1000 for a, b in zip(ts, ts[1:]))),
        hand_rot_per_frame_max_deg=round(max(qdeg(d[a]["hand_q"], d[b]["hand_q"]) for a, b in zip(ts, ts[1:])), 1),
        near_min_depth=min([s["near"]["min_depth"], s["t"], s["near"]["min_part"]] for s in S if s["near"].get("n_in")),
        samples_depth_lt={str(th): sum(1 for s in S if s["near"].get("n_in") and s["near"]["min_depth"] < th) for th in (0.01, 0.05, 0.1, 0.2, 0.3)},
        pop_in_screen=[[b["t"], k] for a, b in zip(S, S[1:]) for k in ("vis_sword", "vis_hand", "vis_arm")
                       if (a[k]["n_in"] == 0 and b[k]["n_in"] > 0 and not b[k].get("straddle"))
                       or (a[k]["n_in"] > 0 and b[k]["n_in"] == 0 and not a[k].get("straddle"))],
    )
out["scan"] = scan

# 2) v04 대비 표본 차이 (기존 11동작)
sd = {}
for an in OLD:
    S4, S5 = M4["actions"][an]["samples"], M5["actions"][an]["samples"]
    sd[an] = round(max(max(np.linalg.norm(np.subtract(a[k], b[k])) * 1000 for k in ("tip", "guard", "elbow", "wrist"))
                       + 0 * abs(a["t"] - b["t"]) for a, b in zip(S4, S5)), 4) if len(S4) == len(S5) else "len differs"
out["sample_diff_v04_v05_mm"] = sd

# 3) 피격 A/B/C 비교 (카메라 공간 = 화면에서 보이는 그대로, 연출 층 포함)
hits = {}
for k, an in HITS.items():
    S = M5["actions"][an]["samples"]; s0 = S[0]
    g0 = np.array(s0["guard_c"]); tp0 = np.array(s0["tip_c"])
    rows = []
    for s in S:
        dg = (np.array(s["guard_c"]) - g0) * 1000
        rows.append(dict(t=s["t"], dg=dg, dmag=float(np.linalg.norm(dg)), tipscr=scr(s["tip_c"]), gscr=scr(s["guard_c"]),
                         cam=np.subtract(s["camfx_rot_deg"], s0["camfx_rot_deg"]), hand_px=s["vis_hand"]["n_in"],
                         dist=float(np.linalg.norm(s["guard_c"])), near=s["near"].get("min_depth"),
                         blade_dir=math.degrees(math.atan2(-(scr(s["tip_c"])[1] - scr(s["guard_c"])[1]), scr(s["tip_c"])[0] - scr(s["guard_c"])[0]))))
    pk = max(rows, key=lambda r: r["dmag"])
    rec = next((r["t"] for r in rows if r["t"] > pk["t"] and r["dmag"] < 0.1 * pk["dmag"]), None)
    tg, vg = speeds(S, "guard"); tt, vt = speeds(S, "tip")
    cams = np.array([r["cam"] for r in rows])
    hits[k] = dict(action=an, length=S[-1]["t"],
                   peak_guard_cam_mm=[round(pk["dmag"], 1), pk["t"]],
                   peak_guard_dir_cam_mm=dict(right=round(float(pk["dg"][0]), 1), up=round(float(pk["dg"][1]), 1), toward_eye=round(float(pk["dg"][2]), 1)),
                   recover_10pct_f=rec,
                   guard_speed_peak=[round(float(vg.max())), float(tg[np.argmax(vg)])], tip_speed_peak=[round(float(vt.max())), float(tt[np.argmax(vt)])],
                   tip_screen_f0=rows[0]["tipscr"], tip_screen_at_peak=pk["tipscr"],
                   tip_screen_move_max_pct=round(max(math.dist(r["tipscr"], rows[0]["tipscr"]) for r in rows), 1),
                   guard_screen_f0=rows[0]["gscr"], guard_screen_at_peak=pk["gscr"],
                   blade_screen_angle_f0=round(rows[0]["blade_dir"], 1), blade_screen_angle_change_max=round(max(abs(((r["blade_dir"] - rows[0]["blade_dir"] + 180) % 360) - 180) for r in rows), 1),
                   cam_pitch_max=round(float(np.abs(cams[:, 0]).max()), 2), cam_roll_max=round(float(np.abs(cams[:, 1]).max()), 2), cam_yaw_max=round(float(np.abs(cams[:, 2]).max()), 2),
                   cam_rot_signed_at_peak=np.round(pk["cam"], 2).tolist(),
                   cam_eye_to_guard_min_m=round(min(r["dist"] for r in rows), 3), cam_eye_to_guard_f0_m=round(rows[0]["dist"], 3),
                   hand_vertices_on_screen=[rows[0]["hand_px"], max(r["hand_px"] for r in rows), min(r["hand_px"] for r in rows)],
                   near_min_depth=min([r["near"], r["t"]] for r in rows if r["near"] is not None),
                   frames_depth_lt_0_1=[r["t"] for r in rows if r["near"] is not None and r["near"] < 0.1],
                   frames_depth_lt_0_3=len([1 for r in rows if r["near"] is not None and r["near"] < 0.3]),
                   timeline=[[r["t"], round(r["dmag"], 1), r["near"]] for r in rows if abs(r["t"] - round(r["t"])) < 1e-6])
out["hits_ABC"] = hits

# 4) GHOLD 이음매 (피격 시작·끝 vs GuardHold f0/f30)
seams = {}
gh0, gh30 = at(M5, "Katana_GuardHold", 0), at(M5, "Katana_GuardHold", 30)
gh_end_v = speeds(M5["actions"]["Katana_GuardHold"]["samples"][-2:], "tip")[1][0]
gh_start_v = speeds(M5["actions"]["Katana_GuardHold"]["samples"][:2], "tip")[1][0]
for k, an in HITS.items():
    S = M5["actions"][an]["samples"]
    v_start = speeds(S[:2], "tip")[1][0]; v_end = speeds(S[-2:], "tip")[1][0]
    vg_start = speeds(S[:2], "guard")[1][0]; vg_end = speeds(S[-2:], "guard")[1][0]
    seams[k] = dict(start_vs_hold_end=pose_diff(gh30, S[0]), end_vs_hold_start=pose_diff(S[-1], gh0),
                    tip_speed_first_step=round(float(v_start), 2), tip_speed_last_step=round(float(v_end), 2),
                    guard_speed_first_step=round(float(vg_start), 2), guard_speed_last_step=round(float(vg_end), 2),
                    hold_tip_speed_end=round(float(gh_end_v), 3), hold_tip_speed_start=round(float(gh_start_v), 3))
out["ghold_seams"] = seams

# 5) 시퀀스 연결 (v05 시퀀스 순서)
pairs = [("Katana_Draw", 20, "Katana_Dash", 0), ("Katana_Dash", 30, "Katana_GuardEnter", 0), ("Katana_GuardEnter", 11, "Katana_GuardHold", 0),
         ("Katana_GuardHold", 30, "Katana_GuardHit", 0), ("Katana_GuardHit", 12, "Katana_GuardHold", 0),
         ("Katana_GuardHold", 30, "Katana_GuardHitHeavy", 0), ("Katana_GuardHitHeavy", 20, "Katana_GuardHold", 0),
         ("Katana_GuardHold", 30, "Katana_GuardHitLeft", 0), ("Katana_GuardHitLeft", 14, "Katana_GuardHold", 0),
         ("Katana_GuardHold", 30, "Katana_GuardExit", 0), ("Katana_GuardExit", 13, "Katana_JumpStart", 0),
         ("Katana_JumpStart", 9, "Katana_JumpAir", 0), ("Katana_JumpAir", 20, "Katana_JumpLand", 0), ("Katana_JumpLand", 9, "Katana_Sheathe", 0),
         ("Katana_GuardHitHeavy", 20, "Katana_GuardSlam", 0), ("Katana_GuardHitLeft", 14, "Katana_GuardSlam", 0)]
out["junctions"] = [[a, ta, b, tb, pose_diff(at(M5, a, ta), at(M5, b, tb))] for a, ta, b, tb in pairs]

# 6) 키
changed, missing, same = [], [], 0
for an in OLD:
    kp = KP["actions"][an]["fcurves"]; v5 = K5["actions"][an]["fcurves"]
    for f in sorted({k[0] for fc in kp.values() for k in fc["keys"]}):
        f5 = 6.5 if (an == "Katana_GuardSlam" and f == 7.0) else f; w = 0
        for p, fc in kp.items():
            kk = [k for k in fc["keys"] if k[0] == f]
            if not kk:
                continue
            m = [k for k in v5[p]["keys"] if abs(k[0] - f5) < 1e-4]
            if not m:
                missing.append([an, f, p]); continue
            w = max(w, abs(m[0][1] - kk[0][1]))
        if w > 1e-7:
            changed.append([an, f])
        else:
            same += 1


def diff_actions(KA, KB, names_):
    o = {}
    for an in names_:
        a1, a2 = KA["actions"].get(an), KB["actions"].get(an)
        if a1 is None or a2 is None or set(a1["fcurves"]) != set(a2["fcurves"]):
            o[an] = "missing/fcurve set"; continue
        fr = set()
        for p in a1["fcurves"]:
            k1, k2 = a1["fcurves"][p]["keys"], a2["fcurves"][p]["keys"]
            if len(k1) != len(k2):
                fr.add("count"); continue
            fr |= {x[0] for x, y in zip(k1, k2) if x[:5] != y[:5]}
        if fr:
            o[an] = sorted(fr, key=str)
    return o


common = sorted(set(K4["actions"]) & set(K5["actions"]))
hit_keys = {an: sorted({k[0] for fc in K5["actions"][an]["fcurves"].values() for k in fc["keys"]}) for an in HITS.values()}
hit_markers = {an: K5["actions"][an]["markers"] for an in HITS.values()}
out["keys"] = dict(approved_unchanged_vs_v04_set=same, approved_changed_vs_keyposes=changed, approved_missing=missing,
                   v04_to_v05_common_actions_diff=diff_actions(K4, K5, common), common_count=len(common),
                   hit_key_frames=hit_keys, hit_markers=hit_markers)
json.dump(out, open(os.path.join(QA, "qa_summary.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=float)
print("QA_ANALYZE_V05_DONE")
