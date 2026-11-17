"""영상 19개 디코딩: 프레임 수·해상도·fps·코덱·16:9, 오류, 빈/튀는 프레임 지표, 1인칭 영상 전 프레임 추출.
사용: python qa_video.py
"""
import json, os, subprocess, re
import cv2
import numpy as np
import imageio_ffmpeg

HERE = os.path.dirname(os.path.abspath(__file__))
QA = os.path.dirname(HERE)
VID = os.path.join(QA, "..", "video_v04")
FR = os.path.join(QA, "frames")
FF = imageio_ffmpeg.get_ffmpeg_exe()


def probe(p):
    # ffmpeg -i 로 스트림 정보, 전체 디코딩으로 오류 확인
    r = subprocess.run([FF, "-v", "error", "-i", p, "-f", "null", "-"], capture_output=True, text=True)
    info = subprocess.run([FF, "-hide_banner", "-i", p], capture_output=True, text=True).stderr
    streams = [l.strip() for l in info.splitlines() if "Stream #" in l]
    dur = re.search(r"Duration: ([0-9:.]+)", info)
    return r.stderr.strip(), streams, dur.group(1) if dur else None


out = {}
for name in sorted(os.listdir(VID)):
    if not name.endswith(".mp4"):
        continue
    p = os.path.join(VID, name)
    err, streams, dur = probe(p)
    cap = cv2.VideoCapture(p)
    meta_n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    h, w = frames[0].shape[:2]
    small = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (160, 90), interpolation=cv2.INTER_AREA).astype(np.float32) for f in frames]
    means = [float(s.mean()) for s in small]
    stds = [float(s.std()) for s in small]
    diffs = [0.0] + [float(np.abs(small[i] - small[i - 1]).mean()) for i in range(1, len(small))]
    # 튀는 프레임: i가 i-1, i+1 둘 다와 크게 다르고 i-1,i+1끼리는 비슷한 경우
    spikes = []
    for i in range(1, len(small) - 1):
        a = np.abs(small[i] - small[i - 1]).mean()
        b = np.abs(small[i] - small[i + 1]).mean()
        c = np.abs(small[i - 1] - small[i + 1]).mean()
        if min(a, b) > 3.0 and min(a, b) > 2.5 * max(c, 0.5):
            spikes.append({"i": i, "d_prev": round(float(a), 2), "d_next": round(float(b), 2), "d_skip": round(float(c), 2)})
    blank = [i for i, s in enumerate(stds) if s < 2.0]
    dup = [i for i in range(1, len(diffs)) if diffs[i] < 0.01]
    out[name] = {
        "decode_errors": err, "streams": streams, "duration": dur,
        "frames_decoded": len(frames), "frames_meta": meta_n, "fps": fps,
        "w": w, "h": h, "aspect_16_9": abs(w / h - 16 / 9) < 1e-3,
        "blank_frames(std<2)": blank, "spike_frames": spikes,
        "identical_to_prev_count": len(dup), "max_diff": round(max(diffs), 2),
        "max_diff_at": int(np.argmax(diffs)),
        "diffs": [round(d, 2) for d in diffs],
    }
    print(f"{name}: {len(frames)}f {w}x{h} fps={fps:.2f} err={'Y' if err else 'N'} blank={len(blank)} spikes={len(spikes)} dup={len(dup)} maxdiff={max(diffs):.1f}@{int(np.argmax(diffs))}")
    if "_FP_" in name or "_side_" in name or name.startswith("sequence"):
        d = os.path.join(FR, name[:-4])
        os.makedirs(d, exist_ok=True)
        for i, f in enumerate(frames):
            cv2.imwrite(os.path.join(d, f"{i:04d}.png"), f)

with open(os.path.join(QA, "video_check.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
