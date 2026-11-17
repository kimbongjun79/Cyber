"""Graphs of evidence/motion_v08b.json (system Python + matplotlib):  python tools/c8b_motion_plots.py
-> sheets/CA8B_sheet_6_coupling_combo3.png and CA8B_sheet_7_coupling_moves6.png: hydraulic cylinder length against each driving motion (wrist
flexion, deviation, forearm twist, elbow, stretch) and the time lines; 'saturated' = samples whose source lies outside the mapped range of
a Transformation constraint (the slider would sit at its end value) - printed per action (0 expected)."""
import os, json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
plt.rcParams["font.family"] = "Malgun Gothic"; plt.rcParams["axes.unicode_minus"] = False
D = json.load(open(os.path.join(ROOT, "evidence", "motion_v08b.json")))
A = D["actions"]; SAT = D.get("saturated", {})
CC = ["#1f77b4", "#ff7f0e", "#2ca02c"]


def sheet(names, title, fn):
    rows = [r for an in names for r in A[an]]
    fig, axs = plt.subplots(2, 3, figsize=(24, 13)); fig.patch.set_facecolor("white")
    for ax, (xk, xl) in zip(axs.flat[:5], (("wrist_flex", "손목 굽힘 Hand X (deg)"), ("wrist_dev", "손목 편위 Hand Z (deg)"),
                                         ("twist", "아래팔 비틀림 (deg)"), ("elbow_angle", "팔꿈치 각 (deg)"), ("stretch", "늘이기 ARM_STRETCH"))):
        rr = rows if xk == "stretch" else [r for r in rows if r["stretch"] <= 1.0001]      # joint panels: unstretched samples only
        for k in range(D["cylinders"]):
            ax.scatter([r[xk] for r in rr], [r["cyl_%d" % k] for r in rr], s=6, c=CC[k], alpha=0.7, label="실린더 %d" % k)
        ys = [r["cyl_%d" % k] for r in rr for k in range(D["cylinders"])]
        ax.set_title("%s (%d샘플%s)  길이 %.1f-%.1f mm" % (xl.split(" (")[0], len(rr), "" if xk == "stretch" else ", 늘이기 1.0만", min(ys), max(ys)), fontsize=11)
        ax.set_xlabel(xl); ax.set_ylabel("실린더 길이 (mm)"); ax.grid(alpha=0.3); ax.legend(fontsize=9)
    ax = axs[1][2]; off = 0.0; ticks = []
    for an in names:
        rr = A[an]; t = [off + r["f"] - rr[0]["f"] for r in rr]
        for k in range(D["cylinders"]):
            ax.plot(t, [r["cyl_%d" % k] for r in rr], c=CC[k], lw=1.2)
        ax.plot(t, [r["ram"] + 100 for r in rr], "k--", lw=1.0)
        ticks.append((off + 0.5 * (t[-1] - t[0]), an.replace("Combo3_", "").replace("Katana_", ""))); off = t[-1] + 4
    ax.set_xticks([x for x, _ in ticks]); ax.set_xticklabels([n for _, n in ticks], rotation=40, fontsize=8)
    ax.set_ylabel("실린더 길이 (mm), 점선 = 중앙 램 연장 + 100"); ax.grid(alpha=0.3); ax.set_title("시간축 (0.25프레임, 동작별 이어 붙임)")
    sat_txt = "끝값 고정(범위 밖) 샘플: " + (", ".join("%s %s" % (k, v) for k, v in SAT.items() if any(a in names for a in v)) or "0")
    fig.suptitle("%s — 유압 실린더 길이 연동 (헬퍼 본 제약만, autoexec 끔, %d샘플)\n%s" % (title, len(rows), sat_txt), fontsize=15)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(os.path.join(ROOT, "sheets", fn), dpi=100); print("PLOT", fn)


os.makedirs(os.path.join(ROOT, "sheets"), exist_ok=True)
sheet([a for a in A if a.startswith("Combo3_")], "Combo3 3동작", "CA8B_sheet_6_coupling_combo3.png")
sheet([a for a in A if a.startswith("Katana_")], "moves6 v05 13동작", "CA8B_sheet_7_coupling_moves6.png")
