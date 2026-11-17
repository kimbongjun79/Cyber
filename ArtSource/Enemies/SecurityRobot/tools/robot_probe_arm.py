# Probe right-arm cross sections of SR_Body (background). blender -b SecurityRobot_v01.blend --python robot_probe_arm.py
import bpy, numpy as np
o = bpy.data.objects['SR_Body']
co = np.array([v.co[:] for v in o.data.vertices])
gi = {g.name: g.index for g in o.vertex_groups}
dom = np.full(len(co), -1)
for v in o.data.vertices:
    if v.groups:
        dom[v.index] = max(v.groups, key=lambda g: g.weight).group
names = {i: n for n, i in gi.items()}
arm = co[:, 2] > 1.25
for x0 in np.arange(-0.20, -1.03, -0.025):
    m = arm & (co[:, 0] <= x0) & (co[:, 0] > x0 - 0.025)
    if m.sum() == 0:
        continue
    c = co[m]
    ds = np.bincount(dom[m][dom[m] >= 0], minlength=len(names))
    top = [(names[i], int(ds[i])) for i in np.argsort(-ds)[:2] if ds[i]]
    print('X %.3f n=%4d y[%.3f %.3f] z[%.3f %.3f] cy %.3f cz %.3f  %s' % (x0, m.sum(), c[:, 1].min(), c[:, 1].max(), c[:, 2].min(), c[:, 2].max(),
          (c[:, 1].min() + c[:, 1].max()) / 2, (c[:, 2].min() + c[:, 2].max()) / 2, top))
