"""Katana_Cyber_v01 edge fix, step 2 (system Python: Pillow, NumPy, SciPy; not Blender).

Starts from the pre-edge-fix 4K maps (work/before_edgefix/Textures) and
  * fills the texels under the rebuilt edge strip that the old bake never covered (they were black: the strip's
    UVs reach up to ~0.5 mm past the old island outline) with the nearest blade texel - the same as a bake margin;
  * fills the free atlas cell of the point-cap island (CAP_UV_PX / CAP_CELL in katana_edge_fix_geo.py) with the
    blade steel sampled where the cap meets the blade (median), and a flat normal;
then writes Textures/*_4K.png and the Lanczos 2K copies in Export/Textures (same method as the surface fix).

Inputs written from the Blender session (MCP safe mode cannot write files):
  work/edgefix/band_uv_tris.txt  - one line per triangle of VG_EdgeBand faces: u0 v0 u1 v1 u2 v2
  work/edgefix/cap_seam_uv.txt   - one line per cap section vertex: side u v
"""
import pathlib
import numpy as np
import scipy.ndimage as ndi
from PIL import Image

K = pathlib.Path(__file__).resolve().parents[1]
CAP_UV_PX = (1840, 24)
CAP_CELL = 340
N = 4096


def raster(tris, W, H):
    m = np.zeros((H, W), bool)
    for t in tris:
        px = t[:, 0] * W - 0.5
        py = (1 - t[:, 1]) * H - 0.5
        x0, x1 = max(int(np.floor(px.min())) - 1, 0), min(int(np.ceil(px.max())) + 1, W - 1)
        y0, y1 = max(int(np.floor(py.min())) - 1, 0), min(int(np.ceil(py.max())) + 1, H - 1)
        X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))

        def e(a, b):
            return (px[b] - px[a]) * (Y - py[a]) - (py[b] - py[a]) * (X - px[a])
        e0, e1, e2 = e(0, 1), e(1, 2), e(2, 0)
        m[y0:y1 + 1, x0:x1 + 1] |= ((e0 >= 0) & (e1 >= 0) & (e2 >= 0)) | ((e0 <= 0) & (e1 <= 0) & (e2 <= 0))
    return m


def main():
    tris = np.loadtxt(K / 'work/edgefix/band_uv_tris.txt').reshape(-1, 3, 2)
    seam = np.loadtxt(K / 'work/edgefix/cap_seam_uv.txt')
    src = {n: np.asarray(Image.open(K / f'work/before_edgefix/Textures/Katana_Cyber_v01_{n}_4K.png')).copy()
           for n in ('BaseColor', 'ORM', 'Normal')}
    bc, orm, nrm = src['BaseColor'], src['ORM'], src['Normal']
    cell = np.zeros((N, N), bool)
    x0, y0 = CAP_UV_PX
    cell[y0:y0 + CAP_CELL, x0:x0 + CAP_CELL] = True
    assert bc[cell].sum() == 0, 'cap cell is not free in the source atlas'
    # 1) strip texels the old bake never wrote
    band = raster(tris, N, N) & ~cell
    empty = bc.sum(-1) == 0
    bad = ndi.binary_dilation(band, iterations=3) & empty & ~cell
    lum = bc.astype(float).mean(-1)
    blade = ~empty & (orm[..., 2] > 200) & (lum > 140) & (lum < 200)
    dist, (iy, ix) = ndi.distance_transform_edt(~blade, return_indices=True)
    bc[bad] = bc[iy[bad], ix[bad]]
    orm[bad] = orm[iy[bad], ix[bad]]
    print('strip texels filled: %d (max distance %.1f px)' % (bad.sum(), dist[bad].max() if bad.any() else 0))
    # 2) cap cell: blade steel where the cap meets the blade
    cols = []
    for side, u, v in seam:
        x, y = int(u * N), int((1 - v) * N)
        cols.append((bc[y - 1:y + 2, x - 1:x + 2].reshape(-1, 3), orm[y - 1:y + 2, x - 1:x + 2].reshape(-1, 3)))
    cb = np.concatenate([c[0] for c in cols]); co = np.concatenate([c[1] for c in cols])
    keep = cb.sum(-1) > 0
    bc_c = np.median(cb[keep], 0).round().astype(np.uint8)
    orm_c = np.median(co[keep], 0).round().astype(np.uint8)
    bc[cell] = bc_c
    orm[cell] = orm_c
    nrm[cell] = (128, 128, 255)
    print('cap cell %s %dpx: BaseColor %s ORM %s (median of %d seam texels)' % (CAP_UV_PX, CAP_CELL, bc_c, orm_c, keep.sum()))
    for n, a in (('BaseColor', bc), ('ORM', orm), ('Normal', nrm)):
        im = Image.fromarray(a)
        im.save(K / f'Textures/Katana_Cyber_v01_{n}_4K.png')
        im.resize((2048, 2048), Image.LANCZOS).save(K / f'Export/Textures/Katana_Cyber_v01_{n}_2K.png')
        old = np.asarray(Image.open(K / f'work/before_edgefix/Textures/Katana_Cyber_v01_{n}_4K.png'))
        print(n, '4K texels changed vs before_edgefix:', int((old != a).any(-1).sum()))


if __name__ == '__main__':
    main()
