"""QA Unity-import risk probe (read-only, nothing exported). blender -b --factory-startup --disable-autoexec FILE --python q_unity.py -- OUT.json
1) per integer frame f->f+1, local (parent-relative) rotation change of each exported bone (deform + Katana_Socket.R);
   >180 deg would be interpolated the other way by any shortest-path (slerp) resampler.
2) half-frame error: slerp(local q(f), q(f+1), 0.5) vs Blender's own q(f+0.5)  (what an engine shows between baked 30 fps keys),
   plus the katana tip position error when the whole arm is rebuilt from those slerped locals is NOT simulated; we report the
   per-bone error and the world hand/tip difference between f+0.5 and the midpoint of f and f+1 (linear) as a proxy.
3) shear: parent-relative matrix of each bone vs its TRS re-composition (non-uniform parent scale + inherit_scale NONE child)."""
import bpy, sys, json, math
from mathutils import Matrix, Vector
out = sys.argv[sys.argv.index('--') + 1]
scn = bpy.context.scene
rig = bpy.data.objects['RArm_Rig']
kat = bpy.data.objects['Katana_Cyber_v01']
P = rig.pose.bones
BONES = [pb.name for pb in P if pb.bone.use_deform] + ['Katana_Socket.R']
TIP_L = max((v.co for v in kat.data.vertices), key=lambda c: c.z).copy()


def setf(f):
    fi = int(math.floor(f))
    scn.frame_set(fi, subframe=f - fi)


def locals_():
    d = {}
    for n in BONES:
        pb = P[n]
        M = pb.matrix if pb.parent is None else pb.parent.matrix.inverted() @ pb.matrix
        loc, rot, sca = M.decompose()
        rec = Matrix.LocRotScale(loc, rot, sca)
        shear = max(abs(M[i][j] - rec[i][j]) for i in range(3) for j in range(3))
        d[n] = dict(q=rot, s=sca, shear=shear)
    return d


R = dict(bones=BONES, actions={})
for name in ('Combo3_Attack3', 'Combo3_Recover_After1', 'Combo3_Recover_After2'):
    a = bpy.data.actions[name]
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]
    F0, F1 = int(a.frame_range[0]), int(a.frame_range[1])
    snap = {}
    tips = {}
    for k in range(2 * F0, 2 * F1 + 1):
        f = k / 2.0
        setf(f)
        snap[f] = locals_()
        tips[f] = kat.matrix_world @ TIP_L
    rows = []
    for f in range(F0, F1):
        A, B, H = snap[float(f)], snap[f + 1.0], snap[f + 0.5]
        per = {}
        for n in BONES:
            qa, qb, qh = A[n]['q'], B[n]['q'], H[n]['q']
            step = math.degrees(qa.rotation_difference(qb).angle)
            mid = qa.slerp(qb, 0.5)
            err = math.degrees(mid.rotation_difference(qh).angle)
            err = min(err, 360 - err)
            per[n] = dict(step=step, mid_err=err, shear=max(A[n]['shear'], B[n]['shear']), scale=list(A[n]['s']))
        worst_step = max(per, key=lambda n: per[n]['step'])
        worst_err = max(per, key=lambda n: per[n]['mid_err'])
        worst_shear = max(per, key=lambda n: per[n]['shear'])
        tip_lin = (tips[float(f)] + tips[f + 1.0]) / 2
        rows.append(dict(f=f, worst_step=(worst_step, per[worst_step]['step']), worst_mid_err=(worst_err, per[worst_err]['mid_err']),
                         worst_shear=(worst_shear, per[worst_shear]['shear']), tip_mid_vs_linear_mm=(tips[f + 0.5] - tip_lin).length * 1000,
                         steps_over_180=[n for n in BONES if per[n]['step'] > 180.0],
                         scales={n: per[n]['scale'] for n in ('UpperArm.R', 'Forearm.R', 'ForearmTwist_Wrist.R', 'Hand.R')}))
    R['actions'][name] = rows
json.dump(R, open(out, 'w', encoding='utf-8'), indent=0)
print('QUNITY_DONE dirty=%s' % bpy.data.is_dirty)
