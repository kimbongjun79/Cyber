"""moves6 폴더 기존 파일 해시 (이 스크립트가 들어 있는 QA 폴더 = qa_v04 제외). 사용: python qa_hashes.py out.json [compare_with.json]
compare_with에 QA 폴더 파일이 들어 있으면 비교에서 뺀다(v04 작업 전 해시는 qa_v04/tools 복사 직후에 떴다)."""
import hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXCL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
QADIR = os.path.relpath(EXCL, ROOT).replace("\\", "/") + "/"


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
    old = {k: v for k, v in json.load(open(sys.argv[2], encoding="utf-8"))["files"].items() if not k.startswith(QADIR)}
    changed = [k for k in old if k in res and old[k] != res[k]]
    missing = [k for k in old if k not in res]
    new = [k for k in res if k not in old]
    print("compared", len(old))
    print("changed", len(changed), changed[:20])
    print("missing", len(missing), missing[:20])
    tops = {}
    for k in new:
        tops[k.split("/")[0]] = tops.get(k.split("/")[0], 0) + 1
    print("new", len(new), tops)
