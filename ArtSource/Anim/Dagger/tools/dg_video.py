"""Videos of Dagger_Throw_L (system Python + Pillow + imageio-ffmpeg).   python tools/dg_video.py RENDER_DIR METRICS.json KEYS.json
16:9, H.264 yuv420p, 30 fps.  Whole frames = normal speed; 0.25-frame steps at 30 fps = 4x slower.  Each 1x clip is shown 3 times with a
6-frame hold of the first frame between repeats (the clip itself is 19 frames = 0.63 s).
  throw_FP_idle_1x.mp4        game camera, right arm on the katana idle (Combo3_Attack3 f0)
  throw_FP_idle_quarter.mp4   the same, 0.25-frame steps (4x slower)
  throw_FP_guard_1x.mp4       game camera, right arm playing Katana_GuardHold
  throw_side_guard_1x.mp4     left side view, right arm playing Katana_GuardHold
Labels: frame, time, phase (from the key table), release marker."""
import os, sys, json, shutil, subprocess
from PIL import Image, ImageDraw, ImageFont
RD, MJ, KJ = [os.path.abspath(x) for x in sys.argv[1:4]]
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "video", os.environ["DG_VER"]) if os.environ.get("DG_VER", "v01") != "v01" else os.path.join(ROOT, "video"); TMP = os.path.join(ROOT, "work", "video_tmp"); os.makedirs(OUT, exist_ok=True)
FF = "C:/Users/kym86/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe"
KB = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s); KF = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", s)
KEYS = json.load(open(KJ, encoding="utf-8")); REL = KEYS["release_frame"]; END = KEYS["end_frame"]
NAMES = [(k["f"], k["name"]) for k in KEYS["keys"]]


def phase(f):
    cur = NAMES[0][1]
    for kf, nm in NAMES:
        if f + 1e-6 >= kf:
            cur = nm
    return cur


def fresh(s):
    p = os.path.join(TMP, s); shutil.rmtree(p, ignore_errors=True); os.makedirs(p); return p


def encode(d, name):
    subprocess.run([FF, "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(d, "c%05d.png"), "-c:v", "libx264", "-preset", "medium",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(OUT, name)], check=True)
    shutil.rmtree(d, ignore_errors=True); print("DGVID", name, flush=True)


def label(im, title, f, speed):
    d = ImageDraw.Draw(im); t = "%s · f%.2f · %.3f s · %s" % (title, f, f / 30.0, speed)
    w = d.textlength(t, font=KB(22)) + 20; d.rectangle([0, 0, w, 34], fill=(18, 18, 18)); d.text((8, 4), t, fill=(255, 255, 255), font=KB(22))
    p = phase(f); w2 = d.textlength(p, font=KF(22)) + 20
    d.rectangle([0, im.height - 38, w2, im.height], fill=(18, 18, 18)); d.text((8, im.height - 34), p, fill=(150, 190, 255), font=KF(22))
    if abs(f - REL) < 0.13 or (REL <= f < REL + 1.0):
        s = "이탈 f%.1f (%.3f s)" % (REL, REL / 30.0); w3 = d.textlength(s, font=KB(26)) + 24
        d.rectangle([im.width - w3, 0, im.width, 40], fill=(47, 123, 255)); d.text((im.width - w3 + 12, 3), s, fill=(255, 255, 255), font=KB(26))


def seq(view, frames, title, speed, name, loops=1, hold=0):
    d = fresh(name); i = 0
    for lp in range(loops):
        for f in frames:
            im = Image.open(os.path.join(RD, view, "s%05d.png" % int(round(f * 100)))).convert("RGB")
            label(im, title, f, speed); im.save(os.path.join(d, "c%05d.png" % i)); i += 1
        if lp < loops - 1:
            for _ in range(hold):
                im = Image.open(os.path.join(RD, view, "s%05d.png" % 0)).convert("RGB"); label(im, title, 0.0, speed)
                im.save(os.path.join(d, "c%05d.png" % i)); i += 1
    encode(d, name + ".mp4"); return i


whole = [float(x) for x in range(int(END) + 1)]  # END from the key table
quarter = [x * 0.25 for x in range(int(END * 4) + 1)]
n = {}
n["throw_FP_idle_1x"] = seq("fp_idle", whole, "왼손 단검 투척 · 1인칭 · 오른팔 기본 자세", "정상 속도", "throw_FP_idle_1x", 3, 6)
n["throw_FP_idle_quarter"] = seq("fp_idle", quarter, "왼손 단검 투척 · 1인칭 · 오른팔 기본 자세", "1/4 속도 (0.25프레임)", "throw_FP_idle_quarter")
n["throw_FP_guard_1x"] = seq("fp_guard", whole, "왼손 단검 투척 · 1인칭 · 오른팔 가드 유지", "정상 속도", "throw_FP_guard_1x", 3, 6)
n["throw_side_guard_1x"] = seq("side_guard", whole, "왼손 단검 투척 · 왼쪽 측면 · 오른팔 가드 유지", "정상 속도", "throw_side_guard_1x", 3, 6)
json.dump(n, open(os.path.join(OUT, "frame_counts_expected.json"), "w"), indent=1)
shutil.rmtree(TMP, ignore_errors=True)
