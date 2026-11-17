"""Hand / katana contact measurements on the evaluated mesh (two-sided signed distances, triangle intersections, contact area).
Same definitions as the approved-grip tools (ArtSource/Hands/RHand_SwordGrips/tools/fg_lib.py, fg_solve.py), re-implemented for the arm rig.
"""
import sys
sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import sl_lib as S

sw = S.SW
_hz = [t for t in S.SW_TRIS if all(-0.19 < sw[i][2] < 0.066 for i in t)]
NEAR = np.vstack([sw[(sw[:, 2] > -0.19) & (sw[:, 2] < 0.066)], np.array([(sw[a] + sw[b] + sw[c]) / 3 for a, b, c in _hz]),
                  np.array([(sw[a] + sw[b]) / 2 for a, b, c in _hz]), np.array([(sw[c] + sw[a]) / 2 for a, b, c in _hz])])
HAND_TRI_IDX = [i for i, t in enumerate(S.TRIS) if all(S.HAND_V[j] for j in t)]
HTRIS = [S.TRIS[i] for i in HAND_TRI_IDX]
HTRI_GROUP = [S.TRI_GROUP[i] for i in HAND_TRI_IDX]
ARM_TRIS = [t for t in S.TRIS if not all(S.HAND_V[j] for j in t)]
PURE = {b: S.pure(b) for b in S.FINGER_BONES}
FIN_GROUPS = [b for f in ('Index', 'Middle', 'Ring', 'Pinky') for b in S.FINGERS[f]]
HAND_IDX = np.nonzero(S.HAND_V)[0]
ARM_IDX = np.nonzero(~S.HAND_V)[0]
BARY = [(a / 6, b / 6, 1 - (a + b) / 6) for a in range(7) for b in range(7 - a)]


_DIRS = [Vector(d).normalized() for d in ((1.0, 0.123, 0.37), (-0.4, 1.0, 0.2), (0.3, -0.2, 1.0))]


class Frame:
    def eval(self):
        S.update()
        self.co = S.eval_world()
        self.ck = S.to_katana(self.co)
        self.hbvh = BVHTree.FromPolygons([Vector(c) for c in self.ck], HTRIS, all_triangles=True)
        self._fb = {}
        self._full = None
        return self

    def hand_to_sword(self, group):
        return S.sd_many(self.ck[S.IDX[group]], 0.03)

    def inside_mesh(self, p):
        """is a katana-space point inside the (closed) arm mesh?  Ray parity in three directions, majority vote.  Used to confirm the
        sign of a katana sample that the nearest-face test puts inside the hand (that test is unreliable next to creases)."""
        if self._full is None:
            self._full = BVHTree.FromPolygons([Vector(c) for c in self.ck], S.TRIS, all_triangles=True)
        votes = 0
        for d in _DIRS:
            n, o = 0, Vector(p)
            for _ in range(60):
                hit = self._full.ray_cast(o, d)
                if hit[0] is None:
                    break
                n += 1
                o = hit[0] + d * 2e-6
            votes += n % 2
        return votes >= 2

    def sword_to_hand(self, group, pad=0.006, robust=False):
        pts = self.ck[S.IDX[group]]
        lo, hi = pts.min(0) - pad, pts.max(0) + pad
        m = np.all((NEAR > lo) & (NEAR < hi), axis=1)
        own = [0.03]
        for p in NEAR[m]:
            hit = self.hbvh.find_nearest(Vector(p), 0.03)
            if hit[0] is None:
                continue
            if HTRI_GROUP[hit[2]] == group:
                d = hit[3] if (Vector(p) - hit[0]).dot(hit[1]) >= 0 else -hit[3]
                if robust and d < -0.0002 and not self.inside_mesh(p):
                    d = hit[3]
                own.append(d)
        return np.array(own)

    def deepest(self, group, robust=False):
        """two-sided contact depth of one bone group against the katana (m, negative = overlap)."""
        return float(min(self.hand_to_sword(group).min(), self.sword_to_hand(group, robust=robust).min()))

    def guard(self, group):
        return S.guard_dist(self.ck[S.IDX[group]])

    def finger_bvh(self, groups):
        key = tuple(sorted(groups))
        if key not in self._fb:
            self._fb[key] = BVHTree.FromPolygons([Vector(c) for c in self.ck], [t for t, g in zip(HTRIS, HTRI_GROUP) if g in groups], all_triangles=True)
        return self._fb[key]

    def surface_sd(self, verts, groups):
        bvh = self.finger_bvh(groups)
        out = []
        for i in verts:
            p = Vector(self.ck[i])
            hit = bvh.find_nearest(p, 0.03)
            out.append(0.03 if hit[0] is None else (hit[3] if (p - hit[0]).dot(hit[1]) >= 0 else -hit[3]))
        return np.array(out) if len(out) else np.array([0.03])

    def selfx(self, regions=None):
        pairs = S.self_overlaps(self.co)
        if regions is None:
            return len(pairs)
        return sum(1 for i, j in pairs if S.TRI_GROUP[i] in regions or S.TRI_GROUP[j] in regions)

    def tri_hits(self, regions):
        """katana / hand triangle pairs that intersect and involve the given bone groups."""
        return sum(1 for ti, _ in self.hbvh.overlap(S._SBVH) if HTRI_GROUP[ti] in regions)

    # ------------------------------------------------------------ whole-state report
    def report(self, area=True):
        hand_hits = self.hbvh.overlap(S._SBVH)
        arm_hits = BVHTree.FromPolygons([Vector(c) for c in self.ck], ARM_TRIS, all_triangles=True).overlap(S._SBVH)
        selfp = S.self_overlaps(self.co)
        self_hand = [p for p in selfp if all(S.HAND_V[j] for j in S.TRIS[p[0]]) and all(S.HAND_V[j] for j in S.TRIS[p[1]])]
        sdv = S.sd_many(self.ck[HAND_IDX], 0.03)
        s2h = []
        lo, hi = self.ck[HAND_IDX].min(0) - 0.006, self.ck[HAND_IDX].max(0) + 0.006
        for p in NEAR[np.all((NEAR > lo) & (NEAR < hi), axis=1)]:
            hit = self.hbvh.find_nearest(Vector(p), 0.03)
            if hit[0] is not None:
                d_ = hit[3] if (Vector(p) - hit[0]).dot(hit[1]) >= 0 else -hit[3]
                if d_ < -0.0002 and not self.inside_mesh(p):
                    d_ = hit[3]
                s2h.append(d_)
        hit_groups = {}
        for ti, _ in hand_hits:
            hit_groups[HTRI_GROUP[ti]] = hit_groups.get(HTRI_GROUP[ti], 0) + 1
        self_groups = {}
        for i, j in selfp:
            k = '|'.join(sorted((S.region_of(S.TRI_GROUP[i]), S.region_of(S.TRI_GROUP[j]))))
            self_groups[k] = self_groups.get(k, 0) + 1
        r = dict(hand_vs_katana_tri_pairs=len(hand_hits), arm_vs_katana_tri_pairs=len(arm_hits), hit_groups=hit_groups,
                 self_tri_pairs=len(selfp), self_tri_pairs_hand_only=len(self_hand), self_by_region=self_groups,
                 min_sd_hand_to_katana_mm=float(sdv.min()) * 1000, min_sd_katana_to_hand_mm=(min(s2h) * 1000 if s2h else 30.0),
                 min_arm_to_katana_mm=float(S.sd_many(self.ck[ARM_IDX], 0.05).min()) * 1000,
                 guard_min_mm=float(S.guard_dist(self.ck[HAND_IDX]).min()) * 1000,
                 phalanx_mm={b: round(self.deepest(b, robust=True) * 1000, 3) for b in S.FINGER_BONES}, palm_mm=round(self.deepest('Hand.R', robust=True) * 1000, 3))
        sp = {}
        for a, b in (('Index', 'Middle'), ('Middle', 'Ring'), ('Ring', 'Pinky'), ('Thumb', 'Index'), ('Thumb', 'Middle')):
            row = []
            for lvl in range(3):
                x = self.surface_sd(PURE[S.FINGERS[a][lvl]], set(S.FINGERS[b]))
                y = self.surface_sd(PURE[S.FINGERS[b][lvl]], set(S.FINGERS[a]))
                row.append(round(float(min(x.min(), y.min())) * 1000, 2))
            sp['%s-%s' % (a, b)] = row
        r['finger_spacing_mm_prox_mid_dist'] = sp
        if area:
            full = np.full(S.N_V, 0.05)
            full[HAND_IDX] = sdv
            ar = {}
            for t, g in zip(HTRIS, HTRI_GROUP):
                if min(full[t[0]], full[t[1]], full[t[2]]) > 0.004:
                    continue
                a, b, c = (self.ck[i] for i in t)
                hits = sum(1 for w in BARY if S.sd_katana(a * w[0] + b * w[1] + c * w[2]) <= 0.0005)
                if hits:
                    ar[S.region_of(g)] = ar.get(S.region_of(g), 0.0) + 0.5 * float(np.linalg.norm(np.cross(b - a, c - a))) * hits / len(BARY) * 1e6
            r['contact_area_mm2_band0.5'] = {k: round(v, 1) for k, v in sorted(ar.items())}
            r['contact_area_total_mm2'] = round(sum(ar.values()), 1)
        return r
