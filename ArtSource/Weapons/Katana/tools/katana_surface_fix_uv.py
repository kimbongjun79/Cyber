# Katana_Cyber_v01 surface fix, step 2: pack the analytic handle UV islands (uv_fix_island 1..6, in mm)
# into free space of the existing UV_Post atlas at the atlas' own texel density. Untouched islands keep
# their position. Runs inside Blender through the MCP (safe mode). Log -> scene['katana_fix_log'].
import bpy, math

OBJ = 'Katana_Cyber_v01'
GRID = 512                 # 8 px cells at 4K
MARGIN = 2                 # cells (16 px at 4K, 8 px at 2K)


def tri_cells(a, b, c, occ):
    xs = (a[0], b[0], c[0])
    ys = (a[1], b[1], c[1])
    x0, x1 = max(0, int(min(xs) * GRID)), min(GRID - 1, int(max(xs) * GRID))
    y0, y1 = max(0, int(min(ys) * GRID)), min(GRID - 1, int(max(ys) * GRID))
    den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    for gy in range(y0, y1 + 1):
        for gx in range(x0, x1 + 1):
            if abs(den) < 1e-14:
                occ[gy][gx] = 1
                continue
            px, py = (gx + 0.5) / GRID, (gy + 0.5) / GRID
            l1 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / den
            l2 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / den
            if l1 >= -0.02 and l2 >= -0.02 and 1.0 - l1 - l2 >= -0.02:
                occ[gy][gx] = 1
    for p in (a, b, c):
        occ[min(GRID - 1, max(0, int(p[1] * GRID)))][min(GRID - 1, max(0, int(p[0] * GRID)))] = 1


def tri_overlap(A, B, eps=1e-9):
    """Separating-axis test for two UV triangles; touching edges/points do not count as overlap."""
    for T in (A, B):
        for i in range(3):
            p, q = T[i], T[(i + 1) % 3]
            ax, ay = -(q[1] - p[1]), q[0] - p[0]
            pa = [x * ax + y * ay for x, y in A]
            pb = [x * ax + y * ay for x, y in B]
            if max(pa) <= min(pb) + eps or max(pb) <= min(pa) + eps:
                return False
    return True


def run():
    ob = bpy.data.objects[OBJ]
    me = ob.data
    uv = me.uv_layers['UV_Post'].data
    isl = me.attributes['uv_fix_island'].data
    log = []
    # texel density of the untouched atlas (UV units per mm), measured on the blade/guard faces
    a3 = a2 = 0.0
    occ = [[0] * GRID for _ in range(GRID)]
    groups = {}
    for p in me.polygons:
        k = isl[p.index].value
        if k:
            groups.setdefault(k, []).append(p)
            continue
        idx = list(p.loop_indices)
        pts = [tuple(uv[i].uv) for i in idx]
        for t in range(1, len(pts) - 1):
            tri_cells(pts[0], pts[t], pts[t + 1], occ)
            u0, u1, u2 = pts[0], pts[t], pts[t + 1]
            a2 += abs((u1[0] - u0[0]) * (u2[1] - u0[1]) - (u2[0] - u0[0]) * (u1[1] - u0[1])) * 0.5
        a3 += p.area * 1e6
    S = math.sqrt(a2 / a3)
    log.append('atlas density %.5f uv/mm = %.3f px/mm @4K' % (S, S * 4096))
    # dilate occupancy by the margin
    dil = [[0] * GRID for _ in range(GRID)]
    for y in range(GRID):
        row = occ[y]
        for x in range(GRID):
            if row[x]:
                for yy in range(max(0, y - MARGIN), min(GRID, y + MARGIN + 1)):
                    r2 = dil[yy]
                    for xx in range(max(0, x - MARGIN), min(GRID, x + MARGIN + 1)):
                        r2[xx] = 1
    occ = dil
    log.append('free cells before %.1f%%' % (100.0 * sum(GRID - sum(r) for r in occ) / GRID / GRID))

    def sat_build():
        s = [[0] * (GRID + 1) for _ in range(GRID + 1)]
        for y in range(GRID):
            acc = 0
            row, srow, prow = occ[y], s[y + 1], s[y]
            for x in range(GRID):
                acc += row[x]
                srow[x + 1] = prow[x + 1] + acc
        return s

    order = sorted(groups, key=None)
    sizes = {}
    for k in order:
        us = [uv[i].uv for p in groups[k] for i in p.loop_indices]
        sizes[k] = (min(u.x for u in us), max(u.x for u in us), min(u.y for u in us), max(u.y for u in us))
    order = [k for _, k in sorted(((-(sizes[k][1] - sizes[k][0]) * (sizes[k][3] - sizes[k][2]), k) for k in groups))]
    for k in order:
        x0, x1, y0, y1 = sizes[k]
        w_mm, h_mm = x1 - x0, y1 - y0
        sat = sat_build()
        placed = None
        for rot in (False, True):
            ww, hh = (h_mm, w_mm) if rot else (w_mm, h_mm)
            cw = int(math.ceil(ww * S * GRID)) + 2 * MARGIN
            ch = int(math.ceil(hh * S * GRID)) + 2 * MARGIN
            if cw > GRID or ch > GRID:
                continue
            for gy in range(0, GRID - ch + 1):
                sy0, sy1 = sat[gy], sat[gy + ch]
                for gx in range(0, GRID - cw + 1):
                    if sy1[gx + cw] - sy0[gx + cw] - sy1[gx] + sy0[gx] == 0:
                        placed = (gx, gy, cw, ch, rot)
                        break
                if placed:
                    break
            if placed:
                break
        if not placed:
            log.append('island %d (%.1fx%.1f mm) did not fit' % (k, w_mm, h_mm))
            continue
        gx, gy, cw, ch, rot = placed
        ox, oy = (gx + MARGIN) / GRID, (gy + MARGIN) / GRID
        for p in groups[k]:
            for i in p.loop_indices:
                u, v = uv[i].uv
                du, dv = (u - x0) * S, (v - y0) * S
                if rot:
                    uv[i].uv = (ox + (h_mm * S - dv), oy + du)
                else:
                    uv[i].uv = (ox + du, oy + dv)
        for yy in range(gy, gy + ch):
            for xx in range(gx, gx + cw):
                occ[yy][xx] = 1
        log.append('island %d %d faces %.1fx%.1f mm -> cell (%d,%d) rot %s' % (k, len(groups[k]), w_mm, h_mm, gx, gy, rot))

    # ---- inherited self-overlaps of the pre-fix atlas (blade islands at the z~237-240 mm segment cut) ----
    tris = []
    for p in me.polygons:
        pts = [tuple(uv[i].uv) for i in p.loop_indices]
        for t in range(1, len(pts) - 1):
            tris.append((p.index, (pts[0], pts[t], pts[t + 1])))
    NBK = 256
    buckets = {}
    for ti, (fi, T) in enumerate(tris):
        xs = [q[0] for q in T]
        ys = [q[1] for q in T]
        for bx in range(int(min(xs) * NBK), int(max(xs) * NBK) + 1):
            for by in range(int(min(ys) * NBK), int(max(ys) * NBK) + 1):
                buckets.setdefault((bx, by), []).append(ti)
    bad, tested = set(), set()
    for lst in buckets.values():
        for a in range(len(lst)):
            for b in range(a + 1, len(lst)):
                i, j = lst[a], lst[b]
                if tris[i][0] == tris[j][0] or (i, j) in tested:
                    continue
                tested.add((i, j))
                if tri_overlap(tris[i][1], tris[j][1]):
                    bad.add(tris[i][0])
                    bad.add(tris[j][0])
    for fi in sorted(bad):                 # give each offending face its own little island in free space
        p = me.polygons[fi]
        us = [uv[i].uv.copy() for i in p.loop_indices]
        x0, y0 = min(u.x for u in us), min(u.y for u in us)
        cw = int(math.ceil((max(u.x for u in us) - x0) * GRID)) + 2 * MARGIN
        ch = int(math.ceil((max(u.y for u in us) - y0) * GRID)) + 2 * MARGIN
        sat = sat_build()
        spot = None
        for gy in range(0, GRID - ch + 1):
            for gx in range(0, GRID - cw + 1):
                if sat[gy + ch][gx + cw] - sat[gy][gx + cw] - sat[gy + ch][gx] + sat[gy][gx] == 0:
                    spot = (gx, gy)
                    break
            if spot:
                break
        gx, gy = spot
        for i, u in zip(p.loop_indices, us):
            uv[i].uv = ((gx + MARGIN) / GRID + (u.x - x0), (gy + MARGIN) / GRID + (u.y - y0))
        for yy in range(gy, gy + ch):
            for xx in range(gx, gx + cw):
                occ[yy][xx] = 1
    log.append('UV self-overlap: %d triangle pairs tested, %d faces detached into own islands %s'
               % (len(tested), len(bad), sorted(bad)))
    me.update()
    bpy.data.scenes['Katana_Cyber_Post']['katana_fix_log'] = '\n'.join(log)
    print('\n'.join(log))


run()
