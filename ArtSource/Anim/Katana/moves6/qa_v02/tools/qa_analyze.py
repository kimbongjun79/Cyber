"""qa_measure/qa_keys/qa_sheath 결과를 요약해 qa_v02/qa_summary.json 생성 (시스템 Python).  python qa_analyze.py"""
import json, math, os
import numpy as np

QA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = lambda n: json.load(open(os.path.join(QA, n), encoding="utf-8"))
M2, M1 = L("measure_v02.json"), L("measure_v01.json")
F2 = L("measure_v02_slam005.json")["actions"]["Katana_GuardSlam"]["samples"]
F1 = L("measure_v01_slam005.json")["actions"]["Katana_GuardSlam"]["samples"]
K2, KP = L("keys_Moves6_anim_v02.json"), L("keys_Moves6_keyposes_v01.json")
K1 = L("keys_Moves6_anim_v01.json")
SH = L("sheath_v02.json")
ARM = ["Katana_Dash", "Katana_GuardEnter", "Katana_GuardHold", "Katana_GuardHit", "Katana_GuardExit", "Katana_GuardSlam",
       "Katana_JumpStart", "Katana_JumpAir", "Katana_JumpLand", "Katana_Draw", "Katana_Sheathe"]
EL = M2["limits"]["elbow_x"]; WL = M2["limits"]["wrist"][0]
out = {}


def speeds(S, key="tip"):
    t = [(a["t"] + b["t"]) / 2 for a, b in zip(S, S[1:])]
    v = [np.linalg.norm(np.subtract(b[key], a[key])) * 1000 / (b["t"] - a["t"]) for a, b in zip(S, S[1:])]
    return np.array(t), np.array(v)


def margins(s):
    ex = s["elbow_x_deg"]; wx, _, wz = s["wrist_xyz_deg"]
    return dict(elbow=min(ex - EL[0], EL[1] - ex), wrist_x=min(wx - WL[0], WL[1] - wx), wrist_z=min(wz - WL[2], WL[3] - wz), twist=80 - abs(s["twist_y_deg"]))


def runs(ts):
    o = []
    for t in ts:
        if o and abs(t - o[-1][1] - 0.25) < 1e-6:
            o[-1][1] = t
        else:
            o.append([t, t])
    return o


# 1) 검사 표
scan = {}
for an in ARM:
    S = M2["actions"][an]["samples"]
    mg = [(margins(s), s["t"]) for s in S]
    mins = {k: min((m[k], t) for m, t in mg) for k in ("elbow", "wrist_x", "wrist_z", "twist")}
    scan[an] = dict(
        n=len(S), over_limit=sum(1 for m, _ in mg if min(m.values()) < -0.01),
        min_margin={k: [round(v[0], 2), v[1]] for k, v in mins.items()},
        at_limit_samples=[[t, k] for m, t in mg for k, v in m.items() if v < 0.05],
        ik_gap_max_mm=max(s["ik_gap_mm"] for s in S), rot_gap_max_deg=max(s["aim_full_gap_deg"] for s in S),
        sword_hit=[[s["t"], s["hit_sword_parts"]] for s in S if s["hit_sword_pairs"]],
        self_hit=[[s["t"], s["self_parts"]] for s in S if s["self_pairs"]],
        sword_socket_dev_max_mm=max(np.linalg.norm(s["sock_rel_t"]) * 1000 for s in S if s["infl"]["M6_ChildOf_Hand"] == 1.0),
        blade_without_hand=runs([s["t"] for s in S if s["vis_blade"]["n_in"] > 0 and s["vis_hand"]["n_in"] == 0]),
        empty_screen=runs([s["t"] for s in S if s["vis_sword"]["n_in"] == 0 and s["vis_hand"]["n_in"] == 0 and s["vis_arm"]["n_in"] == 0]),
        pop_in_screen=[[s["t"], k] for a, s in zip(S, S[1:]) for k in ("vis_sword", "vis_hand", "vis_arm")
                       if a[k]["n_in"] == 0 and s[k]["n_in"] > 0 and not s[k].get("straddle")] +
                      [[a["t"], k] for a, s in zip(S, S[1:]) for k in ("vis_sword", "vis_hand", "vis_arm")
                       if a[k]["n_in"] > 0 and s[k]["n_in"] == 0 and not a[k].get("straddle")],
    )
out["scan_v02"] = scan

# 2) 팔꿈치 급반전 (rig 공간, 0.25 간격, >150°, 양쪽 이동 >5 mm)
def reversals(S, key="elbow_rig"):
    P = np.array([s[key] for s in S]); T = [s["t"] for s in S]; D = np.diff(P, axis=0) * 1000; o = []
    for i in range(len(D) - 1):
        a, b = D[i], D[i + 1]; na, nb = np.linalg.norm(a), np.linalg.norm(b)
        if na > 1e-9 and nb > 1e-9:
            ang = math.degrees(math.acos(np.clip(a @ b / (na * nb), -1, 1)))
            if ang > 150 and na > 5 and nb > 5:
                o.append(dict(f=[T[i], T[i + 1], T[i + 2]], deg=round(ang, 1), mm=[round(na, 1), round(nb, 1)]))
    return o


out["elbow_reversal"] = {v: {an: reversals(M["actions"][an]["samples"]) for an in ARM if reversals(M["actions"][an]["samples"])} for v, M in (("v01", M1), ("v02", M2))}

# 3) 내려찍기 속도
slam = {}
for name, S, M in (("v01", F1, M1), ("v02", F2, M2)):
    t, v = speeds(S)
    sel = (t >= 6) & (t <= 7)
    i1 = int(np.argmax(np.where((t >= 5) & (t <= 6.2), v, 0)))
    i2 = int(np.argmax(np.where((t >= 6.5) & (t <= 10), v, 0)))
    k = next((j for j in range(i2, len(v)) if v[j] < 0.2 * v[i2]), None)
    seg = (t > t[i1]) & (t < t[i2]); jm = int(np.argmin(np.where(seg, v, 1e9)))
    t4, v4 = speeds(M["actions"]["Katana_GuardSlam"]["samples"])
    s4 = (t4 >= 6) & (t4 <= 7)
    slam[name] = dict(step005=dict(f6_7_min=round(v[sel].min()), f6_7_mean=round(v[sel].mean()), f6_7_max=round(v[sel].max()),
                                   cut_peak=[round(v[i1]), round(t[i1], 3)], impact_peak=[round(v[i2]), round(t[i2], 3)],
                                   brake_to_20pct=round(t[k] - t[i2], 2), dip=[round(v[jm]), round(t[jm], 3)], dip_over_impact=round(v[jm] / v[i2], 2)),
                      step025=dict(f6_7_min=round(v4[s4].min()), f6_7_mean=round(v4[s4].mean()), f6_7_max=round(v4[s4].max()),
                                   samples=[[round(a, 3), round(b)] for a, b in zip(t4, v4) if 5.5 <= a <= 8.0]))
out["guardslam_speed"] = slam

# 4) 루프 이음매 (위치·속도, 월드)
loops = {"Katana_Dash": (10, 22), "Katana_GuardHold": (0, 30), "Katana_JumpAir": (0, 20)}
seam = {}
for an, (a, b) in loops.items():
    S = {round(s["t"], 3): s for s in M2["actions"][an]["samples"]}
    sa, sb, sa2, sb2 = S[a], S[b], S[a + 0.25], S[b - 0.25]
    d = {}
    for k in ("tip", "guard", "elbow", "wrist"):
        vi = np.subtract(sb[k], sb2[k]) * 4000; vo = np.subtract(sa2[k], sa[k]) * 4000
        d[k] = dict(pos_gap_mm=round(float(np.linalg.norm(np.subtract(sa[k], sb[k])) * 1000), 4),
                    speed_end=round(float(np.linalg.norm(vi)), 2), speed_start=round(float(np.linalg.norm(vo)), 2), dv=round(float(np.linalg.norm(vo - vi)), 2))
    d["camfx_gap_deg"] = np.subtract(sa["camfx_rot_deg"], sb["camfx_rot_deg"]).round(5).tolist()
    fcs = {}
    for suf in ("", "_CamFX", "_BodyFX"):
        fc = K2["actions"][an + suf]["fcurves"]
        fcs[suf or "arm"] = dict(max_value_gap=max(abs(x["seam"]["v_end"] - x["seam"]["v_start"]) for x in fc.values()),
                                 max_slope_gap=max(abs(x["seam"]["slope_end"] - x["seam"]["slope_start"]) for x in fc.values()))
    d["fcurves"] = fcs
    seam[an] = d
out["loop_seam"] = seam

# 5) 승인 키
appr = []; miss = []
for an in ARM:
    kp = KP["actions"][an]["fcurves"]; v2 = K2["actions"][an]["fcurves"]
    for f in sorted({k[0] for fc in kp.values() for k in fc["keys"]}):
        f2 = 6.5 if (an == "Katana_GuardSlam" and f == 7.0) else f
        w = 0
        for p, fc in kp.items():
            kk = [k for k in fc["keys"] if k[0] == f]
            if not kk:
                continue
            m = [k for k in v2[p]["keys"] if abs(k[0] - f2) < 1e-4]
            if not m:
                miss.append([an, f, p]); continue
            w = max(w, abs(m[0][1] - kk[0][1]))
        appr.append([an, f, f2, w])
frames = lambda K, an: sorted({k[0] for fc in K["actions"][an]["fcurves"].values() for k in fc["keys"]})
out["approved_keys"] = dict(count=len(appr), max_value_diff=max(a[3] for a in appr), missing=miss, moved=[a for a in appr if a[1] != a[2]],
                            guardslam_key_at_f7_in_v02=any(abs(k[0] - 7) < 1e-4 for fc in K2["actions"]["Katana_GuardSlam"]["fcurves"].values() for k in fc["keys"]),
                            dash_v02_frames=frames(K2, "Katana_Dash"), dash_v01_frames=frames(K1, "Katana_Dash"))
# v01 대비 바뀐 액션 (키 값·핸들·보간 비교)
chg = []
for an in sorted(set(K1["actions"]) | set(K2["actions"])):
    a1, a2 = K1["actions"].get(an), K2["actions"].get(an)
    if a1 is None or a2 is None or set(a1["fcurves"]) != set(a2["fcurves"]):
        chg.append(an); continue
    for p in a1["fcurves"]:
        k1, k2 = a1["fcurves"][p]["keys"], a2["fcurves"][p]["keys"]
        if len(k1) != len(k2) or any(x[:3] != y[:3] or x[3:5] != y[3:5] for x, y in zip(k1, k2)):
            chg.append(an); break
out["actions_changed_vs_v01"] = chg

# 6) 발도·납도 칼집
out["sheath"] = dict(ref=SH["ref"], **{an: dict(
    blade_in_scabbard_onscreen_max=max(r["blade_in_sc_onscreen"] for r in rows),
    scabbard_axis_onscreen_max=max(r["scabbard_axis_onscreen"] for r in rows),
    mouth_onscreen_any=any(r["mouth_onscreen"] for r in rows),
    blade_in_scabbard_runs=runs([r["t"] for r in rows if r["blade_in_sc"] > 0])) for an, rows in SH["actions"].items()})
vis = {}
for an in ("Katana_Draw", "Katana_Sheathe"):
    vis[an] = [[s["t"], s["vis_blade"]["n_in"], s["vis_handle"]["n_in"], s["vis_guard"]["n_in"], s["vis_hand"]["n_in"], s["vis_hand"].get("bbox_px"), s["vis_sword"].get("bbox_px")]
               for s in M2["actions"][an]["samples"] if s["vis_sword"]["n_in"] or s["vis_hand"]["n_in"]]
out["visibility_draw_sheathe(t,blade,handle,guard,hand,hand_bbox,sword_bbox)"] = vis
json.dump(out, open(os.path.join(QA, "qa_summary.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=float)
print("QA_ANALYZE_DONE", list(out))
print(json.dumps(out["guardslam_speed"], default=float)[:900])
print(json.dumps(out["approved_keys"], default=float)[:600])
print(out["actions_changed_vs_v01"])
print(json.dumps(out["elbow_reversal"], default=float))
