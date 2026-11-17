"""SHA-256 of every existing file the v13 task must not change (system Python, read-only).  Copy of v12/tools/v12_hashes.py.

  python v13/tools/v13_hashes.py snap OUT.json             snapshot
  python v13/tools/v13_hashes.py compare BEFORE.json OUT.json   compare a new snapshot with BEFORE; the v13 deliverables are excluded
"""
import os, sys, json, hashlib

ROOT = 'C:/dev/Cyber'
ROOTS = ['ArtSource/Anim/Katana', 'ArtSource/Arms/RArm_SwordRig', 'ArtSource/Hands/RHand_SwordGrips', 'ArtSource/Hands/RHand_FistRig',
         'ArtSource/Weapons/Katana', 'attack_katana', 'docs/Hand_R_FistRig.md']
C3 = ROOT + '/ArtSource/Anim/Katana/combo3/'
OURS = [C3 + 'Combo3_keyposes_v13.blend', C3 + 'sheets_v13/', C3 + 'v13/', C3 + 'KEYPOSES_REPORT_v13.md']


def ours(p):
    return any(p == o or (o.endswith('/') and p.startswith(o)) for o in OURS)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def snap():
    out = {}
    for r in ROOTS:
        p = ROOT + '/' + r
        if os.path.isfile(p):
            out[p] = sha(p)
            continue
        for d, _, fs in os.walk(p):
            for f in fs:
                q = (d + '/' + f).replace('\\', '/')
                if not ours(q):
                    out[q] = sha(q)
    return out


if __name__ == '__main__':
    if sys.argv[1] == 'snap':
        s = snap()
        json.dump(s, open(sys.argv[2], 'w', encoding='utf-8'), indent=0)
        print('files', len(s))
    else:
        before = json.load(open(sys.argv[2], encoding='utf-8'))
        now = snap()
        res = dict(files_compared=len(before), changed=[k for k in before if k in now and now[k] != before[k]], missing=[k for k in before if k not in now],
                   new_outside_v13=[k for k in now if k not in before])
        json.dump(res, open(sys.argv[3], 'w', encoding='utf-8'), indent=1)
        print(json.dumps(res)[:2000])
