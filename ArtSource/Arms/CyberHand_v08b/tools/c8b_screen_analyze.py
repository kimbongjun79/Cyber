"""Screen occupancy and flat-surface ratio of the forearm / wrist in the first-person frame (system Python + numpy + Pillow).
  python tools/c8b_screen_analyze.py PREFIX [PREFIX ...]      (PREFIX = output of tools/c8b_screenmap.py)
-> PREFIX_analysis.json, PREFIX_map.png (occupancy map: wrist zone teal, forearm zone orange, flat pixels red), PREFIX_zoom.png (crop)

Zones (by the bone of the part under the pixel; build_log part_names / bones):
  wrist   = parts on Mech_SleeveC (wrist cuff, collars C0 / C1, wrist gimbal ring, cage C, core C, wrist-side detail)
  forearm = parts on Mech_SleeveA / Mech_SleeveB (shells A / B, cage A / B, collars A0 / B0, core A, forearm detail)
Flat pixel (measured on the 1280x720 frame): a zone pixel whose whole (2R+1)^2 window (R = 3 px) is
  - the same object and part,  - free of depth breaks: |d(p+s) + d(p-s) - 2 d(p)| < 1.5 mm for every offset s in the window (a plane,
    however slanted, has zero second difference; a step / groove / edge does not),
  - within 12 deg in shading normal of the centre pixel.
  i.e. no geometric detail (edge, groove, step, part boundary, normal break) within 3 px. flat ratio = flat pixels / zone pixels.
Local contrast: mean over zone pixels of the luminance standard deviation in the same 7x7 window of the beauty frame (8-bit)."""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw

R = 3
NDEG = 12.0
DMM = 1.5


def shifts(a, r):
    H, W = a.shape[:2]; pad = [(r, r), (r, r)] + [(0, 0)] * (a.ndim - 2); P = np.pad(a, pad, mode="edge")
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            yield P[r + dy:r + dy + H, r + dx:r + dx + W]


def analyze(pre):
    Z = np.load(pre + "_maps.npz"); M = json.load(open(pre + "_meta.json"))
    obj, part, dep, nrm, alpha = Z["obj"], Z["part"], Z["depth_mm"], Z["nrm"], Z["alpha"]
    names = M["part_names"]; bones = M["part_bones"]
    arm_slots = {v for k, v in M["slots"].items() if k.startswith("CA")}
    pb = np.full(part.max() + 2, "", dtype=object)
    for i, n in enumerate(names):
        if i + 1 < len(pb):
            pb[i + 1] = bones.get(n, "")
    isarm = np.isin(obj, list(arm_slots)) & (part > 0)
    bone = np.where(isarm, pb[np.clip(part, 0, len(pb) - 1)], "")
    zone_w = isarm & (bone == "Mech_SleeveC"); zone_f = isarm & np.isin(bone, ["Mech_SleeveA", "Mech_SleeveB"])
    PZ = M.get("part_zones") or {}
    if any(PZ.values()):                         # v07: helper-bone parts carry their zone in the build log (wrist = segment C side, forearm = A / B
        zl = np.full(part.max() + 2, "", dtype=object)    # side incl. the muscles / tendons / radius rod); parts without a zone fall back to the bone rule
        for i, n_ in enumerate(names):
            if i + 1 < len(zl):
                zl[i + 1] = PZ.get(n_) or ""
        z = np.where(isarm, zl[np.clip(part, 0, len(zl) - 1)], "")
        zone_w = (zone_w & (z == "")) | (isarm & (z == "wrist")); zone_f = (zone_f & (z == "")) | (isarm & (z == "forearm"))
    n = nrm / np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-6)
    beauty = np.asarray(Image.open(pre + "_beauty.png").convert("RGB")).astype(np.float32)
    lum = 0.2126 * beauty[..., 0] + 0.7152 * beauty[..., 1] + 0.0722 * beauty[..., 2]
    s1 = np.zeros_like(lum); s2 = np.zeros_like(lum); k = 0
    for sl in shifts(lum, R):
        s1 += sl; s2 += sl * sl; k += 1
    flat = np.ones(part.shape, bool); cosl = np.cos(np.radians(NDEG))
    for so, sp, sn in zip(shifts(obj, R), shifts(part, R), shifts(n, R)):
        flat &= (so == obj) & (sp == part) & ((sn * n).sum(2) > cosl)
    H, W = dep.shape; P = np.pad(dep, R, mode="edge")
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            a_ = P[R + dy:R + dy + H, R + dx:R + dx + W]; b_ = P[R - dy:R - dy + H, R - dx:R - dx + W]
            flat &= np.abs(a_ + b_ - 2 * dep) < DMM
    lstd = np.sqrt(np.maximum(s2 / k - (s1 / k) ** 2, 0))
    tot = part.size; res = {"prefix": os.path.basename(pre), "action": M["action"], "frame": M["frame"], "window_px": 2 * R + 1, "normal_deg": NDEG,
                            "depth_mm": DMM}
    for zn, zm in (("wrist", zone_w), ("forearm", zone_f), ("wrist+forearm", zone_w | zone_f)):
        c = int(zm.sum())
        res[zn] = {"screen_pct": round(100.0 * c / tot, 2), "pixels": c, "flat_pct": round(100.0 * (flat & zm).sum() / max(c, 1), 1),
                   "lum_mean": round(float(lum[zm].mean()), 1) if c else None, "local_contrast": round(float(lstd[zm].mean()), 2) if c else None}
    ys, xs = np.nonzero(zone_w | zone_f)
    res["zone_bbox_px"] = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else None
    pp = {}
    for i in np.unique(part[zone_w | zone_f]):
        nm = names[i - 1] if 0 < i <= len(names) else str(i); m = (part == i) & (zone_w | zone_f)
        pp[nm] = {"pixels": int(m.sum()), "flat_pct": round(100.0 * (flat & m).sum() / m.sum(), 1), "bone": bones.get(nm, "")}
    res["parts"] = dict(sorted(pp.items(), key=lambda kv: -kv[1]["pixels"]))
    res["camera_in_forearm_frame"] = M["camera_in_forearm_frame"]
    json.dump(res, open(pre + "_analysis.json", "w"), indent=1)
    # map image: beauty dimmed, zones tinted, flat pixels red
    im = beauty * 0.45
    im[zone_w] = 0.45 * im[zone_w] + 0.55 * np.array([40, 220, 200]); im[zone_f] = 0.45 * im[zone_f] + 0.55 * np.array([250, 150, 40])
    fm = flat & (zone_w | zone_f); im[fm] = 0.35 * im[fm] + 0.65 * np.array([235, 30, 30])
    out = Image.fromarray(im.clip(0, 255).astype(np.uint8)); out.save(pre + "_map.png")
    if res["zone_bbox_px"]:
        x0, y0, x1, y1 = res["zone_bbox_px"]; pad = 20
        box = (max(0, x0 - pad), max(0, y0 - pad), min(1280, x1 + pad), min(720, y1 + pad))
        Image.fromarray(beauty.astype(np.uint8)).crop(box).save(pre + "_zoom_beauty.png"); out.crop(box).save(pre + "_zoom_map.png")
    print("C6ANA", os.path.basename(pre), json.dumps({k: res[k] for k in ("wrist", "forearm", "wrist+forearm")}))
    return res


for pre in sys.argv[1:]:
    analyze(os.path.abspath(pre))
