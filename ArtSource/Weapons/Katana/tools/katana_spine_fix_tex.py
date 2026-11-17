"""Katana_Cyber_v01 spine (back) fix, texture step B (system Python: Pillow, NumPy, SciPy; not Blender).

Starts from the edge-fixed 4K maps (work/before_spinefix/Textures, = katana_edge_fix_tex.py output) and fills the
back-strip islands that katana_edge_fix_geo.py PASS 'back' packed into free atlas space:
  * BaseColor / ORM: bilinear samples of the old maps at the old UV of the same 3D point
    (work/spinefix/back_texel_map.npz from katana_spine_fix_texmap.py);
  * Normal: flat (128, 128, 255), as everywhere on the blade;
  * a MARGIN px bleed around the islands (nearest island texel), the same role as the bake margin.
Writes Textures/*_4K.png and the Lanczos 2K copies in Export/Textures (same method as the surface/edge fix).
"""
import pathlib
import numpy as np
import scipy.ndimage as ndi
from PIL import Image

K = pathlib.Path(__file__).resolve().parents[1]
N = 4096
MARGIN = 8


def bilinear(img, u, v):
    x = u * N - 0.5
    y = (1.0 - v) * N - 0.5
    x0 = np.clip(np.floor(x).astype(int), 0, N - 2)
    y0 = np.clip(np.floor(y).astype(int), 0, N - 2)
    fx = np.clip(x - x0, 0, 1)[:, None]
    fy = np.clip(y - y0, 0, 1)[:, None]
    a = img[y0, x0].astype(float); b = img[y0, x0 + 1].astype(float)
    c = img[y0 + 1, x0].astype(float); d = img[y0 + 1, x0 + 1].astype(float)
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def main():
    m = np.load(K / 'work/spinefix/back_texel_map.npz')
    x, y, u, v = m['x'], m['y'], m['u'], m['v']
    src = {n: np.asarray(Image.open(K / f'work/before_spinefix/Textures/Katana_Cyber_v01_{n}_4K.png')).copy()
           for n in ('BaseColor', 'ORM', 'Normal')}
    out = {n: a.copy() for n, a in src.items()}
    ok = (x >= 0) & (x < N) & (y >= 0) & (y < N)
    x, y, u, v = x[ok], y[ok], u[ok], v[ok]
    strip = np.zeros((N, N), bool)
    strip[y, x] = True
    for n in ('BaseColor', 'ORM'):
        out[n][y, x] = np.clip(np.round(bilinear(src[n], u, v)), 0, 255).astype(np.uint8)
    out['Normal'][y, x] = (128, 128, 255)
    # bleed: texels within MARGIN px of the islands that no island covers take the nearest island texel
    ring = ndi.binary_dilation(strip, iterations=MARGIN) & ~strip
    dist, (iy, ix) = ndi.distance_transform_edt(~strip, return_indices=True)
    for n in out:
        out[n][ring] = out[n][iy[ring], ix[ring]]
    src_empty = (src['BaseColor'].sum(-1) == 0)
    print('strip texels %d, bleed texels %d (of which on previously empty texels %d)'
          % (strip.sum(), ring.sum(), (ring & src_empty).sum()))
    bc = out['BaseColor'][strip].astype(float)
    print('strip BaseColor min %s max %s mean %s; ORM mean %s'
          % (bc.min(0), bc.max(0), bc.mean(0).round(1), out['ORM'][strip].mean(0).round(1)))
    for n, a in out.items():
        im = Image.fromarray(a)
        im.save(K / f'Textures/Katana_Cyber_v01_{n}_4K.png')
        im.resize((2048, 2048), Image.LANCZOS).save(K / f'Export/Textures/Katana_Cyber_v01_{n}_2K.png')
        print(n, '4K texels changed vs before_spinefix:', int((src[n] != a).any(-1).sum()))


if __name__ == '__main__':
    main()
