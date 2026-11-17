"""moves6 폴더 기존 파일 해시 (qa_v02 제외). 사용: python qa_hashes.py out.json [compare_with.json]"""
import hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXCL = os.path.join(ROOT, "qa_v02")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


res = {}
for d, _, fs in os.walk(ROOT):
    if os.path.abspath(d).startswith(EXCL):
        continue
    for f in fs:
        p = os.path.join(d, f)
        res[os.path.relpath(p, ROOT).replace("\\", "/")] = sha(p)

out = sys.argv[1]
with open(out, "w", encoding="utf-8") as f:
    json.dump({"root": ROOT, "count": len(res), "files": res}, f, indent=1, ensure_ascii=False)
print("files", len(res))
if len(sys.argv) > 2:
    old = json.load(open(sys.argv[2], encoding="utf-8"))["files"]
    changed = [k for k in old if k in res and old[k] != res[k]]
    missing = [k for k in old if k not in res]
    new = [k for k in res if k not in old]
    print("changed", len(changed), changed[:20])
    print("missing", len(missing), missing[:20])
    print("new", len(new), new[:20])
