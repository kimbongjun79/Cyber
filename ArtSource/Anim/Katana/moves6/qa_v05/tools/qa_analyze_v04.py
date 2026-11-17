"""v04 QA 요약: measure_v04/v02.json + keys_*.json → qa_v04/qa_summary.json (시스템 Python).  python qa_analyze_v04.py"""
import json, math, os
import numpy as np

QA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = lambda n: json.load(open(os.path.join(QA, n), encoding="utf-8"))
M4, M2 = L("measure_v04.json"), L("measure_v02.json")
K4, K3, K2, KP = L("keys_Moves6_anim_v04.json"), L("keys_Moves6_anim_v03.json"), L("keys_Moves6_anim_v02.json"), L("keys_Moves6_keyposes_v01.json")
EL = M4["limits"]["elbow_x"]; WL = M4["limits"]["wrist"][0]
OLD = ["Katana_Dash", "Katana_GuardEnter", "Katana_GuardHold", "Katana_GuardHit", "Katana_GuardExit", "Katana_GuardSlam",
       "Katana_JumpStart", "Katana_JumpAir", "Katana_JumpLand", "Katana_Draw", "Katana_Sheathe"]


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


def runs(ts):
    o = []
    for t in ts:
        if o and abs(t - o[-1][1] - 0.25) < 1e-6:
            o[-1][1] = t
        else:
            o.append([t, t])
    return o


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


out = {"scan": {}}
for an, A in M4["actions"].items():
    S = A["samples"]; mg = [(margins(s), s["t"]) for s in S]
    mins = {k: min((m[k], t) for m, t in mg) for k in ("elbow", "wrist_x", "wrist_z", "twist")}
    d = {round(s["t"], 3): s for s in S}; ts = sorted(t for t in d if abs(t - round(t)) < 1e-6)
    t, v = speeds(S)
    out["scan"][an] = dict(
        n=len(S), over_limit=sum(1 for m, _ in mg if min(m.values()) < -0.01),
        min_margin={k: [round(x[0], 2), x[1]] for k, x in mins.items()},
        at_limit=[[tt, k] for m, tt in mg for k, x in m.items() if x < 0.05],
        ik_gap_max_mm=max(s["ik_gap_mm"] for s in S), rot_gap_max_deg=max(s["aim_full_gap_deg"] for s in S),
        sword_hit=[[s["t"], s["hit_sword_parts"]] for s in S if s["hit_sword_pairs"]],
        self_hit=[[s["t"], s["self_parts"]] for s in S if s["self_pairs"]],
        sword_socket_dev_max_mm=max(np.linalg.norm(s["sock_rel_t"]) * 1000 for s in S if s["infl"]["M6_ChildOf_Hand"] == 1.0),
        twist_step_max_deg=round(max(abs(b["twist_y_deg"] - a["twist_y_deg"]) for a, b in zip(S, S[1:])), 2),
        wrist_step_max_deg=round(float(np.abs(np.diff([s["wrist_xyz_deg"] for s in S], axis=0)).max()), 2),
        elbow_reversal=reversals(S), tip_peak=[round(float(v.max())), float(t[np.argmax(v)])],
        tip_per_frame_max_mm=round(max(np.linalg.norm(np.subtract(d[b]["tip"], d[a]["tip"])) * 1000 for a, b in zip(ts, ts[1:]))),
        hand_rot_per_frame_max_deg=round(max(qdeg(d[a]["hand_q"], d[b]["hand_q"]) for a, b in zip(ts, ts[1:])), 1),
        empty_screen=runs([s["t"] for s in S if s["vis_sword"]["n_in"] == 0 and s["vis_hand"]["n_in"] == 0 and s["vis_arm"]["n_in"] == 0]),
        blade_without_hand=runs([s["t"] for s in S if s["vis_blade"]["n_in"] > 0 and s["vis_hand"]["n_in"] == 0]),
        pop_in_screen=[[b["t"], k] for a, b in zip(S, S[1:]) for k in ("vis_sword", "vis_hand", "vis_arm")
                       if (a[k]["n_in"] == 0 and b[k]["n_in"] > 0 and not b[k].get("straddle"))
                       or (a[k]["n_in"] > 0 and b[k]["n_in"] == 0 and not a[k].get("straddle"))],
    )

# Dash 칼날 수평각(코등이 중심 → 칼끝 정점, 월드 기준)과 운반 구간 관절 여유
def elev(s):
    v = np.subtract(s["tip"], s["guard"]); return math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))
dash = {}
for name, M in (("v02", M2), ("v04", M4)):
    S = M["actions"]["Katana_Dash"]["samples"]
    car = [s for s in S if 10 <= s["t"] <= 22]
    dash[name] = dict(elev_f8=round(elev(at(M, "Katana_Dash", 8)), 2), elev_f10_22=[round(min(map(elev, car)), 2), round(max(map(elev, car)), 2)],
                      elev_f8_24=[round(min(elev(s) for s in S if 8 <= s["t"] <= 24), 2), round(max(elev(s) for s in S if 8 <= s["t"] <= 24), 2)],
                      margin_min_f8_22=min([round(min(margins(s).values()), 2), s["t"]] for s in S if 8 <= s["t"] <= 22))
out["dash_blade"] = dash

# 루프 이음매
loops = {"Katana_Dash": (10, 22), "Katana_GuardHold": (0, 30), "Katana_GuardHighHold": (0, 30), "Katana_GuardSideHold": (0, 30), "Katana_JumpAir": (0, 20)}
seam = {}
for an, (a, b) in loops.items():
    sa, sb, sa2, sb2 = at(M4, an, a), at(M4, an, b), at(M4, an, a + 0.25), at(M4, an, b - 0.25)
    d = {}
    for k in ("tip", "guard", "elbow", "wrist"):
        vi = np.subtract(sb[k], sb2[k]) * 4000; vo = np.subtract(sa2[k], sa[k]) * 4000
        d[k] = dict(pos_gap_mm=round(float(np.linalg.norm(np.subtract(sa[k], sb[k]))) * 1000, 4), speed_end=round(float(np.linalg.norm(vi)), 2),
                    speed_start=round(float(np.linalg.norm(vo)), 2), dv=round(float(np.linalg.norm(vo - vi)), 2))
    d["cam_gap_deg"] = np.round(np.subtract(sa["camfx_rot_deg"], sb["camfx_rot_deg"]), 4).tolist()
    kg = 0
    for suf in ("", "_CamFX", "_BodyFX"):
        for fc in K4["actions"][an + suf]["fcurves"].values():
            ks = {k[0]: k[1] for k in fc["keys"]}
            if a in ks and b in ks:
                kg = max(kg, abs(ks[a] - ks[b]))
    d["key_value_gap"] = kg
    seam[an] = d
out["loop_seam"] = seam

# 이어 붙임(시퀀스 순서) 이음매
pairs = [("Katana_Draw", 20, "Katana_Dash", 0), ("Katana_Dash", 30, "Katana_GuardEnter", 0), ("Katana_GuardEnter", 11, "Katana_GuardHold", 0),
         ("Katana_GuardHold", 30, "Katana_GuardHit", 0), ("Katana_GuardHit", 12, "Katana_GuardHold", 0), ("Katana_GuardHold", 30, "Katana_GuardSlam", 0),
         ("Katana_GuardHit", 12, "Katana_GuardSlam", 0), ("Katana_GuardHold", 30, "Katana_GuardExit", 0),
         ("Katana_GuardSlam", 21, "Katana_GuardHighEnter", 0), ("Katana_GuardHighEnter", 11, "Katana_GuardHighHold", 0),
         ("Katana_GuardHighHold", 30, "Katana_GuardHighHit", 0), ("Katana_GuardHighHit", 12, "Katana_GuardHighHold", 0),
         ("Katana_GuardHighHold", 30, "Katana_GuardHighExit", 0), ("Katana_GuardHighExit", 13, "Katana_GuardSideEnter", 0),
         ("Katana_GuardSideEnter", 11, "Katana_GuardSideHold", 0), ("Katana_GuardSideHold", 30, "Katana_GuardSideHit", 0),
         ("Katana_GuardSideHit", 12, "Katana_GuardSideHold", 0), ("Katana_GuardSideHold", 30, "Katana_GuardSideExit", 0),
         ("Katana_GuardSideExit", 13, "Katana_JumpStart", 0), ("Katana_JumpStart", 9, "Katana_JumpAir", 0), ("Katana_JumpAir", 20, "Katana_JumpLand", 0),
         ("Katana_JumpLand", 9, "Katana_Sheathe", 0)]
out["junctions"] = [[a, ta, b, tb, pose_diff(at(M4, a, ta), at(M4, b, tb))] for a, ta, b, tb in pairs]

# GuardSlam 연결부: v02 → v04 f0 이동, f0–2 속도
gs = {}
for name, M in (("v02", M2), ("v04", M4)):
    S = M["actions"]["Katana_GuardSlam"]["samples"]
    gs[name] = {k: [round(float(x)) for x in speeds(S, k)[1][:8]] for k in ("tip", "wrist")}
gs["f0_shift_v02_v04"] = pose_diff(at(M2, "Katana_GuardSlam", 0), at(M4, "Katana_GuardSlam", 0))
gs["guard_shift_cam_mm"] = np.round(np.subtract(at(M4, "Katana_GuardHold", 0)["guard_c"], at(M2, "Katana_GuardHold", 0)["guard_c"]) * 1000, 1).tolist()
out["guardslam_link"] = gs

# 승인 키
changed, missing, same = [], [], 0
for an in OLD:
    kp = KP["actions"][an]["fcurves"]; v4 = K4["actions"][an]["fcurves"]
    for f in sorted({k[0] for fc in kp.values() for k in fc["keys"]}):
        f4 = 6.5 if (an == "Katana_GuardSlam" and f == 7.0) else f; w = 0
        for p, fc in kp.items():
            kk = [k for k in fc["keys"] if k[0] == f]
            if not kk:
                continue
            m = [k for k in v4[p]["keys"] if abs(k[0] - f4) < 1e-4]
            if not m:
                missing.append([an, f, p]); continue
            w = max(w, abs(m[0][1] - kk[0][1]))
        if w > 1e-7:
            changed.append([an, f, round(w, 5)])
        else:
            same += 1


def diff_actions(KA, KB, names):
    o = {}
    for an in names:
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


out["approved_keys"] = dict(unchanged=same, changed=changed, missing=missing, v03_to_v04=diff_actions(K3, K4, list(K3["actions"])))
json.dump(out, open(os.path.join(QA, "qa_summary.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=float)
print("QA_ANALYZE_V04_DONE", list(out))
print(json.dumps(out["dash_blade"]), json.dumps(out["approved_keys"])[:700])
