"""Firm-grip (v02) helpers: contact / spacing measurements on the evaluated hand vs the katana (Blender 5.2).

Measurement method (used for v01 and v02 alike, so the numbers compare):
  * the evaluated (Armature + shape keys) hand mesh is moved into katana-local space;
  * signed distance of hand points to the closed katana mesh = nearest katana face, sign from that face normal;
  * contact area = hand surface lying within CONTACT_BAND (0.5 mm) of the katana surface: every hand triangle with a
    corner closer than 4 mm is sampled at 28 barycentric points; area x (fraction of samples with signed distance
    <= band) is summed per dominant bone group of the triangle;
  * finger-to-finger spacing = for each adjacent finger pair and phalanx level, min signed distance from the
    "pure" vertices (dominant weight >= 0.9) of one finger to the triangles of the other, both directions;
    also thumb vs index/middle;
  * hand/sword and hand self intersection = BVH triangle overlap (self pairs sharing a vertex excluded).
"""
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import sg_lib as L

CONTACT_BAND = 0.0005          # 0.5 mm
PAIRS = (('Index', 'Middle'), ('Middle', 'Ring'), ('Ring', 'Pinky'))
BARY = [(a / 6, b / 6, 1 - (a + b) / 6) for a in range(7) for b in range(7 - a)]


def region_of(g):
    if g is None:
        return 'none'
    if g in ('Hand.R', L.STUMP):
        return 'palm'
    return g.split('_')[0].lower()


class Scene:
    def __init__(self):
        self.rig = bpy.data.objects[L.RIG]
        self.mesh = bpy.data.objects[L.MESH]
        self.sword = bpy.data.objects[L.SWORD]
        self.groups = L.dominant_groups(self.mesh)
        self.idx_of = {}
        for i, g in enumerate(self.groups):
            self.idx_of.setdefault(g, []).append(i)
        sco = np.array([v.co[:] for v in self.sword.data.vertices])
        self.sword.data.calc_loop_triangles()
        stris = [tuple(t.vertices) for t in self.sword.data.loop_triangles]
        self.sco, self.stris = sco, stris
        self.sbvh = BVHTree.FromPolygons([Vector(c) for c in sco], stris, all_triangles=True, epsilon=0.0)
        self.near = sco[(sco[:, 2] > -0.19) & (sco[:, 2] < 0.066)]
        self._pure = {}

    # ---------------------------------------------------------------- evaluation
    def evaluate(self):
        co, tris = L.eval_coords(self.mesh, 'WORLD')
        Sinv = np.array(Matrix(self.sword.matrix_world).inverted())
        self.co = co
        self.tris = tris
        self.cs = co @ Sinv[:3, :3].T + Sinv[:3, 3]
        self.hbvh = BVHTree.FromPolygons([Vector(c) for c in self.cs], tris, all_triangles=True)
        self.tri_group = [max(set(self.groups[i] for i in t), key=[self.groups[i] for i in t].count) for t in tris]
        return self

    def sd(self, p, limit=0.03):
        hit = self.sbvh.find_nearest(Vector(p), limit)
        if hit[0] is None:
            return limit
        return hit[3] if (Vector(p) - hit[0]).dot(hit[1]) >= 0 else -hit[3]

    def sd_hand(self):
        return np.array([self.sd(p) for p in self.cs])

    def sword_to_hand(self):
        """signed distance of katana handle/fitting vertices to the hand surface, min per dominant group."""
        per = {}
        for p in self.near:
            hit = self.hbvh.find_nearest(Vector(p), 0.03)
            if hit[0] is None:
                continue
            d = hit[3] if (Vector(p) - hit[0]).dot(hit[1]) >= 0 else -hit[3]
            g = self.tri_group[hit[2]]
            per[g] = min(per.get(g, 1.0), d)
        return per

    # ---------------------------------------------------------------- measurements
    def contact(self, sdv=None):
        sdv = self.sd_hand() if sdv is None else sdv
        area = {}
        for t, g in zip(self.tris, self.tri_group):
            if min(sdv[t[0]], sdv[t[1]], sdv[t[2]]) > 0.004:
                continue
            a, b, c = (self.cs[i] for i in t)
            hits = sum(1 for w in BARY if self.sd(a * w[0] + b * w[1] + c * w[2]) <= CONTACT_BAND)
            if hits:
                ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a))
                area[g] = area.get(g, 0.0) + ar * hits / len(BARY)
        return area

    def finger_tris(self, finger):
        names = set(L.FINGERS[finger])
        return [t for t, g in zip(self.tris, self.tri_group) if g in names]

    def pure(self, bone):
        if bone not in self._pure:
            vg = self.mesh.vertex_groups[bone].index
            self._pure[bone] = [i for i in self.idx_of.get(bone, [])
                                if next((e.weight for e in self.mesh.data.vertices[i].groups if e.group == vg), 0.0) >= 0.9]
        return self._pure[bone]

    def spacing(self):
        out = {}
        bvh = {f: BVHTree.FromPolygons([Vector(c) for c in self.co], self.finger_tris(f), all_triangles=True)
               for f in L.FINGERS}
        for a, b in PAIRS + (('Thumb', 'Index'), ('Thumb', 'Middle')):
            row = []
            for lvl in range(3):
                d = 1.0
                for src, dst in ((a, b), (b, a)):
                    for i in self.pure(L.FINGERS[src][lvl]):
                        hit = bvh[dst].find_nearest(Vector(self.co[i]), 0.05)
                        if hit[0] is not None:
                            s = hit[3] if (Vector(self.co[i]) - hit[0]).dot(hit[1]) >= 0 else -hit[3]
                            d = min(d, s)
                row.append(round(d * 1000, 2))
            out['%s-%s' % (a, b)] = row
        return out

    def phalanx_gaps(self, sdv, s2h):
        gaps = {}
        for f, bones in L.FINGERS.items():
            gaps[f] = [round(min(float(sdv[self.idx_of[b]].min()), s2h.get(b, 1.0)) * 1000, 2) for b in bones]
        gaps['Palm'] = round(min(float(sdv[self.idx_of['Hand.R']].min()), s2h.get('Hand.R', 1.0)) * 1000, 2)
        return gaps

    def intersections(self):
        hs = self.hbvh.overlap(self.sbvh)
        selfx = L.self_overlaps(self.co, self.tris)
        pairs = {}
        for i, j in selfx:
            k = '|'.join(sorted((region_of(self.tri_group[i]), region_of(self.tri_group[j]))))
            pairs[k] = pairs.get(k, 0) + 1
        return len(hs), sorted({region_of(self.tri_group[i]) for i, _ in hs}), len(selfx), pairs

    def report(self, full=True):
        self.evaluate()
        sdv = self.sd_hand()
        s2h = self.sword_to_hand()
        nhs, hreg, nself, spairs = self.intersections()
        r = dict(min_sd_hand_to_sword_mm=round(float(sdv.min()) * 1000, 2),
                 min_sd_sword_to_hand_mm=round(min(s2h.values(), default=1.0) * 1000, 2),
                 hand_sword_tri_pairs=nhs, hand_sword_regions=hreg, self_tri_pairs=nself, self_by_region=spairs)
        if full:
            r['phalanx_gap_two_sided_mm'] = self.phalanx_gaps(sdv, s2h)
            ca = self.contact(sdv)
            by_region = {}
            for g, a in ca.items():
                by_region[region_of(g)] = by_region.get(region_of(g), 0.0) + a
            r['contact_area_mm2_band0.5'] = {k: round(v * 1e6, 1) for k, v in sorted(by_region.items())}
            r['contact_area_total_mm2'] = round(sum(ca.values()) * 1e6, 1)
            r['contact_area_by_bone_mm2'] = {k: round(v * 1e6, 1) for k, v in sorted(ca.items())}
            r['finger_spacing_mm_prox_mid_dist'] = self.spacing()
        return r


def mute_close(rig, mute=True):
    for b in L.FINGER_BONES:
        rig.pose.bones[b].constraints[L.BONE_CON_CLOSE].mute = mute


MCP_ZYX = ('Index_1_MCP.R', 'Middle_1_MCP.R', 'Ring_1_MCP.R', 'Pinky_1_MCP.R')   # abduct (z), then flex (x)
