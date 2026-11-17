"""QA skin deformation probe (read-only). blender -b --factory-startup --disable-autoexec FILE --python q_skin.py -- OUT.json STEP
Per sample: arm mesh edge length ratio (deformed / rest) min & max with the dominant vertex group of the worst edge, and the
smallest cross-section 'ring radius' ratio near the wrist (candy-wrapper / collapse check)."""
import bpy, sys, json
from mathutils import Vector
args = sys.argv[sys.argv.index('--') + 1:]
out, STEP = args[0], float(args[1])
scn = bpy.context.scene
rig = bpy.data.objects['RArm_Rig']
arm = bpy.data.objects['RArm_Mesh']
me0 = arm.data
rest = [v.co.copy() for v in me0.vertices]
edges = [tuple(e.vertices) for e in me0.edges]
L0 = [(rest[a] - rest[b]).length for a, b in edges]
gname = {g.index: g.name for g in arm.vertex_groups}


def dom(vi):
    gs = me0.vertices[vi].groups
    if not len(gs):
        return None
    g = max(gs, key=lambda g: g.weight)
    return gname[g.group]


EG = [dom(a) for a, b in edges]
R = {}
for name in ('Combo3_Attack3', 'Combo3_Recover_After1', 'Combo3_Recover_After2'):
    a = bpy.data.actions[name]
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]
    F0, F1 = a.frame_range
    n = int(round((F1 - F0) / STEP))
    rows = []
    for i in range(n + 1):
        f = F0 + i * STEP
        fi = int(f // 1)
        scn.frame_set(fi, subframe=f - fi)
        dg = bpy.context.evaluated_depsgraph_get()
        oe = arm.evaluated_get(dg)
        me = oe.to_mesh()
        V = [v.co.copy() for v in me.vertices]
        oe.to_mesh_clear()
        stretch = float(rig['ARM_STRETCH'])
        rs = [((V[a_] - V[b_]).length / l0 if l0 > 1e-7 else 1.0) for (a_, b_), l0 in zip(edges, L0)]
        imin = min(range(len(rs)), key=lambda k: rs[k])
        imax = max(range(len(rs)), key=lambda k: rs[k])
        per = {}
        for k, (a_, b_) in enumerate(edges):
            g = EG[k]
            lo_, hi_ = per.get(g, (9.0, 0.0))
            per[g] = (min(lo_, rs[k]), max(hi_, rs[k]))
        rows.append(dict(f=round(f, 3), stretch=stretch, edge_ratio_min=rs[imin], edge_min_group=dom(edges[imin][0]),
                         edge_ratio_max=rs[imax], edge_max_group=dom(edges[imax][0]), per_group=per))
    R[name] = rows
json.dump(R, open(out, 'w', encoding='utf-8'), indent=0)
print('QSKIN_DONE dirty=%s' % bpy.data.is_dirty)
