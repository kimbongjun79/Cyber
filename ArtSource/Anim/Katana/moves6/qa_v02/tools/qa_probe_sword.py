"""검 메시 Z 단면 프로파일 (읽기 전용)."""
import sys, bpy
sys.dont_write_bytecode = True
import numpy as np
sw = bpy.data.objects["Katana_Cyber_v01"]
SV = np.array([v.co[:] for v in sw.data.vertices])
z = SV[:, 2]
for lo in np.arange(-0.19, 0.78, 0.01):
    m = (z >= lo) & (z < lo + 0.01)
    if m.any():
        print("Z %.2f n=%5d x[%.4f,%.4f] y[%.4f,%.4f]" % (lo, m.sum(), SV[m, 0].min(), SV[m, 0].max(), SV[m, 1].min(), SV[m, 1].max()))
