# Katana_Cyber_v01 surface fix, step 3: bake/preview material M_Katana_SurfaceFix_Bake.
# * Handle (part 2 fuchi, 3 wrap, 4 kashira): procedural surface in object space (mm).
#   - wrap: two families of flat braided cords (tsuka-ito) crossing on the +/-X faces with diamond windows
#     over a dark ray-skin underlayer, alternating over/under at each crossing, herringbone braid ribs,
#     cords fold flat around the spine/edge; one steel mekugi pin head in the 2nd window from the fuchi.
#   - fuchi / kashira: clean satin steel, lathe-brushed roughness, one fine groove ring each (+ one on the
#     kashira end dome).
# * Guard (1): clean dark gunmetal (the VARCO guard texels carried baked-in light streaks near the blade).
# * Blade (0): the pre-fix 4K maps re-sampled through UV_PreFix. Faces whose pre-fix texels belonged to
#   another part (attribute old_tex_ok = 0) and the blade root band 64-74 mm (VARCO toothed stain at the
#   guard) use the clean blade constant measured from the pre-fix maps.
# BSDF output = preview; bake passes relink BAKE_EMIT (BaseColor / ORM) or the BSDF (tangent normal).
import bpy, math

MAT = 'M_Katana_SurfaceFix_Bake'
PRE = {'bc': 'Katana_Cyber_v01_BaseColor_4K_PreFix', 'orm': 'Katana_Cyber_v01_ORM_4K_PreFix',
       'nrm': 'Katana_Cyber_v01_Normal_4K_PreFix'}
PRE_DIR = 'C:/dev/Cyber/ArtSource/Weapons/Katana/work/before_surfacefix/'
Z_CW, Z_WF, STEP = -156.3, 45.3, 0.5
PITCH = (Z_WF - Z_CW) / 9.0            # 9 diamonds per face
PHASE = 0.5                             # crossings sit at both wrap ends, windows in between
BETA = 0.8                              # cords run steeper over the faces, flat around spine / edge
PIN_Z = Z_WF - 1.5 * PITCH              # 2nd window from the fuchi
CONST = {}                              # filled by measure_constants()


def load_prefix_images():
    for key, name in PRE.items():
        img = bpy.data.images.get(name)
        if img is None:
            fn = name.replace('_PreFix', '') + '.png'
            img = bpy.data.images.load(PRE_DIR + fn, check_existing=False)
            img.name = name
        img.colorspace_settings.name = 'sRGB' if key == 'bc' else 'Non-Color'


def build():
    mat = bpy.data.materials.get(MAT) or bpy.data.materials.new(MAT)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links
    pos = [0]

    def node(t):
        n = N.new(t)
        n.location = (pos[0] % 4000, -(pos[0] // 4000) * 200)
        pos[0] += 220
        return n

    def inp(n, i, v):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            L.new(v, n.inputs[i])

    def m(op, a, b=0.0, c=0.0, clamp=False):
        n = node('ShaderNodeMath')
        n.operation = op
        n.use_clamp = clamp
        inp(n, 0, a)
        inp(n, 1, b)
        inp(n, 2, c)
        return n.outputs[0]

    def mix(fac, a, b, kind='FLOAT'):
        n = node('ShaderNodeMix')
        n.data_type = kind
        if kind == 'FLOAT':
            inp(n, 0, fac); inp(n, 2, a); inp(n, 3, b)
            return n.outputs[0]
        if kind == 'RGBA':
            inp(n, 0, fac); inp(n, 6, a); inp(n, 7, b)
            return n.outputs[2]
        inp(n, 0, fac); inp(n, 4, a); inp(n, 5, b)
        return n.outputs[1]

    def smooth(x, e0, e1):                      # smoothstep 0..1 over [e0, e1] (e0 > e1 flips)
        n = node('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        inp(n, 0, x); inp(n, 1, e0); inp(n, 2, e1); inp(n, 3, 0.0); inp(n, 4, 1.0)
        return n.outputs[0]

    def clamp01(x):
        return m('MULTIPLY', x, 1.0, clamp=True)

    def attr(name):
        n = node('ShaderNodeAttribute')
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs['Fac']

    def img(name, uvname):
        u = node('ShaderNodeUVMap')
        u.uv_map = uvname
        t = node('ShaderNodeTexImage')
        t.image = bpy.data.images[name]
        t.interpolation = 'Cubic'
        L.new(u.outputs[0], t.inputs[0])
        return t

    def rgb(c):
        n = node('ShaderNodeRGB')
        n.outputs[0].default_value = (c[0], c[1], c[2], 1.0)
        return n.outputs[0]

    # ---------------- coordinates (mm) and part masks ----------------
    tc = node('ShaderNodeTexCoord')
    sc = node('ShaderNodeVectorMath')
    sc.operation = 'SCALE'
    L.new(tc.outputs['Object'], sc.inputs[0]); sc.inputs['Scale'].default_value = 1000.0
    P = sc.outputs[0]
    sx = node('ShaderNodeSeparateXYZ'); L.new(P, sx.inputs[0])
    X, Y, Z = sx.outputs[0], sx.outputs[1], sx.outputs[2]
    part = attr('part_id')
    ok = attr('old_tex_ok')
    m_blade = m('COMPARE', part, 0.0, 0.1)
    m_guard = m('COMPARE', part, 1.0, 0.1)
    m_wrap = m('COMPARE', part, 3.0, 0.1)
    m_fit = m('ADD', m('COMPARE', part, 2.0, 0.1), m('COMPARE', part, 4.0, 0.1))

    # ---------------- wrap pattern ----------------
    phi = m('ARCTAN2', m('DIVIDE', X, 12.5), m('DIVIDE', Y, 16.0))
    t = m('SUBTRACT', m('DIVIDE', phi, math.pi), m('MULTIPLY', m('SINE', m('MULTIPLY', phi, 2.0)), BETA / (2.0 * math.pi)))
    zz = m('ADD', m('DIVIDE', m('SUBTRACT', Z, Z_WF), PITCH), PHASE)
    u1 = m('ADD', zz, t)
    u2 = m('SUBTRACT', zz, t)
    n1 = m('FLOOR', m('ADD', u1, 0.5))
    n2 = m('FLOOR', m('ADD', u2, 0.5))
    e1 = m('SUBTRACT', u1, n1)
    e2 = m('SUBTRACT', u2, n2)
    par = m('FLOORED_MODULO', m('ADD', n1, n2), 2.0)
    abs_s = m('ABSOLUTE', m('SINE', phi))
    w = m('MINIMUM', m('ADD', 0.62, m('MULTIPLY', m('POWER', m('SUBTRACT', 1.0, abs_s), 1.5), 0.40)), 1.02)
    half_w = m('MULTIPLY', w, 0.5)

    def cord(e):
        k = clamp01(m('DIVIDE', m('SUBTRACT', half_w, m('ABSOLUTE', e)), 0.10))
        return m('MULTIPLY', k, m('SUBTRACT', 2.0, k))      # rounded shoulder 0..1
    c1, c2 = cord(e1), cord(e2)
    a1 = m('SUBTRACT', 1.0, m('MULTIPLY', par, 0.25))        # over/under alternates every crossing
    a2 = m('ADD', 0.75, m('MULTIPLY', par, 0.25))
    h1, h2 = m('MULTIPLY', c1, a1), m('MULTIPLY', c2, a2)
    vis1 = m('GREATER_THAN', h1, m('SUBTRACT', h2, 1e-4))

    face_w = smooth(abs_s, 0.55, 0.9)                        # 0 around spine / edge, 1 on the flat faces

    def ribs(along, e):                                       # herringbone braid, ~0.8 mm pitch
        x = m('ADD', m('MULTIPLY', along, 28.0), m('MULTIPLY', m('ABSOLUTE', e), 1.6))
        x_edge = m('ADD', m('DIVIDE', X, 0.85), m('MULTIPLY', m('ABSOLUTE', e), 1.6))
        return mix(face_w, m('SINE', m('MULTIPLY', x_edge, 2.0 * math.pi)), m('SINE', m('MULTIPLY', x, 2.0 * math.pi)))
    rib = mix(vis1, ribs(u1, e2), ribs(u2, e1))
    c_vis = m('MAXIMUM', h1, h2)
    h_cord = m('ADD', m('ADD', c_vis, m('MULTIPLY', m('MULTIPLY', c1, c2), 0.18)),
               m('MULTIPLY', m('MULTIPLY', rib, 0.06), m('MAXIMUM', c1, c2)))
    vor = node('ShaderNodeTexVoronoi')
    vor.feature = 'F1'
    vor.distance = 'EUCLIDEAN'
    vor.voronoi_dimensions = '3D'
    L.new(P, vor.inputs['Vector']); vor.inputs['Scale'].default_value = 1.15
    nod = m('SUBTRACT', 1.0, clamp01(m('MULTIPLY', vor.outputs['Distance'], 2.4)))
    h_win = m('ADD', -0.35, m('MULTIPLY', nod, 0.05))
    cov = clamp01(m('MULTIPLY', m('MAXIMUM', c1, c2), 5.0))
    win_face = smooth(abs_s, 0.80, 0.95)                    # open ray-skin windows only on the flat faces
    h_gap = mix(win_face, -0.12, h_win)                     # near spine / edge the gaps are shallow cord creases
    cov_c = m('MAXIMUM', cov, m('SUBTRACT', 1.0, win_face))
    h_wrap0 = mix(cov, h_gap, h_cord)
    pin_r = m('SQRT', m('ADD', m('POWER', Y, 2.0), m('POWER', m('SUBTRACT', Z, PIN_Z), 2.0)))
    pin = m('MULTIPLY', smooth(pin_r, 2.15, 1.95), m('GREATER_THAN', m('ABSOLUTE', X), 8.0))
    h_pin = m('ADD', -0.25, m('MULTIPLY', m('SUBTRACT', 1.0, m('POWER', m('DIVIDE', m('MINIMUM', pin_r, 2.1), 2.1), 2.0)), 0.15))
    h_wrap = mix(pin, h_wrap0, h_pin)
    end_ao = m('MULTIPLY', smooth(m('SUBTRACT', Z, Z_CW), 0.0, 1.5), smooth(m('SUBTRACT', Z_WF, Z), 0.0, 1.5))
    ao_wrap = m('MULTIPLY', m('ADD', 0.40, m('MULTIPLY', clamp01(m('DIVIDE', m('ADD', h_wrap0, 0.35), 1.35)), 0.60)),
                m('ADD', 0.78, m('MULTIPLY', end_ao, 0.22)))
    ao_wrap = mix(pin, ao_wrap, 0.85)
    cord_shade = m('MULTIPLY', m('ADD', 0.86, m('MULTIPLY', rib, 0.07)), m('ADD', 0.80, m('MULTIPLY', c_vis, 0.20)))
    fib = node('ShaderNodeTexNoise'); L.new(P, fib.inputs['Vector']); fib.inputs['Scale'].default_value = 0.35
    cord_shade = m('MULTIPLY', cord_shade, m('ADD', 0.92, m('MULTIPLY', fib.outputs['Fac'], 0.16)))
    col_cord = node('ShaderNodeVectorMath')
    col_cord.operation = 'SCALE'
    L.new(rgb((0.034, 0.035, 0.037)), col_cord.inputs[0]); L.new(cord_shade, col_cord.inputs['Scale'])
    col_win = mix(nod, rgb((0.011, 0.012, 0.014)), rgb((0.014, 0.015, 0.017)), 'RGBA')
    bc_wrap = mix(cov_c, col_win, col_cord.outputs[0], 'RGBA')
    bc_wrap = mix(pin, bc_wrap, rgb((0.56, 0.56, 0.57)), 'RGBA')
    r_wrap = mix(cov_c, m('SUBTRACT', 0.60, m('MULTIPLY', nod, 0.06)), m('ADD', 0.84, m('MULTIPLY', rib, 0.04)))
    r_wrap = mix(pin, r_wrap, 0.30)
    met_wrap = pin

    # ---------------- fuchi / kashira satin steel ----------------
    bv = node('ShaderNodeVectorMath')
    bv.operation = 'MULTIPLY'
    L.new(P, bv.inputs[0]); bv.inputs[1].default_value = (0.35, 0.35, 14.0)
    brush = node('ShaderNodeTexNoise'); L.new(bv.outputs[0], brush.inputs['Vector'])
    brush.inputs['Scale'].default_value = 1.0; brush.inputs['Detail'].default_value = 3.0
    bn = brush.outputs['Fac']

    def groove(zc):
        return clamp01(m('SUBTRACT', 1.0, m('DIVIDE', m('ABSOLUTE', m('SUBTRACT', Z, zc)), 0.32)))
    g = m('ADD', groove(Z_WF + STEP + 2.7), groove(Z_CW - STEP - 2.7))
    rho_cap = m('SQRT', m('ADD', m('POWER', m('DIVIDE', X, 13.0), 2.0), m('POWER', m('DIVIDE', Y, 16.5), 2.0)))
    dome_ring = m('MULTIPLY', clamp01(m('SUBTRACT', 1.0, m('DIVIDE', m('ABSOLUTE', m('SUBTRACT', rho_cap, 0.62)), 0.022))),
                  m('LESS_THAN', Z, -183.0))
    g = m('ADD', g, dome_ring)                               # one fine ring on the kashira end dome
    h_fit = m('ADD', m('MULTIPLY', bn, 0.004), m('MULTIPLY', g, -0.09))
    step_ao = m('ADD', smooth(m('SUBTRACT', Z, Z_WF + STEP), 1.2, 0.0), smooth(m('SUBTRACT', Z_CW - STEP, Z), 1.2, 0.0))
    ao_fit = m('MULTIPLY', m('SUBTRACT', 1.0, m('MULTIPLY', step_ao, 0.22)), m('SUBTRACT', 1.0, m('MULTIPLY', g, 0.35)))
    bc_fit = mix(bn, rgb((0.47, 0.48, 0.495)), rgb((0.53, 0.54, 0.55)), 'RGBA')
    r_fit = m('ADD', m('ADD', 0.24, m('MULTIPLY', bn, 0.10)), m('MULTIPLY', g, 0.10))

    # ---------------- pre-fix maps for blade / guard ----------------
    t_bc, t_orm, t_n = img(PRE['bc'], 'UV_PreFix'), img(PRE['orm'], 'UV_PreFix'), img(PRE['nrm'], 'UV_PreFix')
    so = node('ShaderNodeSeparateColor'); L.new(t_orm.outputs['Color'], so.inputs[0])
    nm = node('ShaderNodeNormalMap')
    nm.space = 'TANGENT'
    nm.uv_map = 'UV_PreFix'
    L.new(t_n.outputs['Color'], nm.inputs['Color'])
    root = m('MULTIPLY', m_blade, smooth(Z, 74.0, 66.0))
    w_old = m('MULTIPLY', m('MULTIPLY', m_blade, m('SUBTRACT', 1.0, root)), ok)
    bc_c = rgb(CONST['blade_bc'])
    ao_c, r_c, mt_c = CONST['blade_orm']
    bc_bg = mix(w_old, bc_c, t_bc.outputs['Color'], 'RGBA')
    ao_bg = mix(w_old, ao_c, so.outputs[0])
    r_bg = mix(w_old, r_c, so.outputs[1])
    mt_bg = mix(w_old, mt_c, so.outputs[2])
    geo = node('ShaderNodeNewGeometry')
    n_bg = mix(w_old, geo.outputs['Normal'], nm.outputs[0], 'VECTOR')

    # ---------------- guard: clean dark gunmetal (replaces the VARCO guard texels and their streaks) ------
    gq_n = node('ShaderNodeTexNoise'); L.new(P, gq_n.inputs['Vector'])
    gq_n.inputs['Scale'].default_value = 0.22; gq_n.inputs['Detail'].default_value = 4.0
    gq = gq_n.outputs['Fac']
    gs_n = node('ShaderNodeTexNoise'); L.new(P, gs_n.inputs['Vector'])
    gs_n.inputs['Scale'].default_value = 2.2; gs_n.inputs['Detail'].default_value = 2.0
    bc_guard = mix(gq, rgb((0.046, 0.048, 0.051)), rgb((0.054, 0.056, 0.060)), 'RGBA')
    r_guard = m('ADD', 0.35, m('MULTIPLY', gq, 0.07))
    h_guard = m('MULTIPLY', gs_n.outputs['Fac'], 0.005)

    # ---------------- combine ----------------
    bc = mix(m_wrap, mix(m_fit, mix(m_guard, bc_bg, bc_guard, 'RGBA'), bc_fit, 'RGBA'), bc_wrap, 'RGBA')
    ao = mix(m_wrap, mix(m_fit, mix(m_guard, ao_bg, 1.0), ao_fit), ao_wrap)
    rough = mix(m_wrap, mix(m_fit, mix(m_guard, r_bg, r_guard), r_fit), r_wrap)
    metal = mix(m_wrap, mix(m_fit, mix(m_guard, mt_bg, 1.0), 1.0), met_wrap)
    height = m('ADD', m('ADD', m('MULTIPLY', m_wrap, h_wrap), m('MULTIPLY', m_fit, h_fit)), m('MULTIPLY', m_guard, h_guard))
    bump = node('ShaderNodeBump'); bump.inputs['Strength'].default_value = 1.0
    bump.inputs['Distance'].default_value = 0.001
    L.new(height, bump.inputs['Height'])
    handle = m('ADD', m('ADD', m_wrap, m_fit), m_guard)
    nrm = mix(handle, n_bg, bump.outputs['Normal'], 'VECTOR')

    bsdf = node('ShaderNodeBsdfPrincipled'); bsdf.name = 'BSDF'
    L.new(bc, bsdf.inputs['Base Color']); L.new(rough, bsdf.inputs['Roughness'])
    L.new(metal, bsdf.inputs['Metallic']); L.new(nrm, bsdf.inputs['Normal'])
    orm = node('ShaderNodeCombineColor'); orm.name = 'ORM_OUT'
    L.new(ao, orm.inputs[0]); L.new(rough, orm.inputs[1]); L.new(metal, orm.inputs[2])
    bcn = node('ShaderNodeMix'); bcn.data_type = 'RGBA'; bcn.name = 'BASECOLOR_OUT'
    bcn.inputs[0].default_value = 1.0; L.new(bc, bcn.inputs[6]); L.new(bc, bcn.inputs[7])
    emit = node('ShaderNodeEmission'); emit.name = 'BAKE_EMIT'
    out = node('ShaderNodeOutputMaterial'); out.name = 'OUT'
    L.new(bsdf.outputs[0], out.inputs['Surface'])
    tgt = node('ShaderNodeTexImage'); tgt.name = 'BAKE_TARGET'
    nt.nodes.active = tgt
    return mat


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def measure_constants():
    """Median pre-fix texel values of clean blade faces (z 78-110 mm), sampled via UV_PreFix."""
    from array import array
    me = bpy.data.objects['Katana_Cyber_v01'].data
    uv = me.uv_layers['UV_PreFix'].data
    part = me.attributes['part_id'].data
    ok = me.attributes['old_tex_ok'].data
    samples = {'blade': []}
    for p in me.polygons:
        if not ok[p.index].value:
            continue
        k = part[p.index].value
        z = p.center.z * 1000.0
        if k == 0 and 78.0 < z < 110.0:
            key = 'blade'
        else:
            continue
        u = v = 0.0
        for i in p.loop_indices:
            u += uv[i].uv.x
            v += uv[i].uv.y
        samples[key].append((u / p.loop_total, v / p.loop_total))
    for tag, name in (('bc', PRE['bc']), ('orm', PRE['orm'])):
        im = bpy.data.images[name]
        w, h = im.size
        buf = array('f', [0.0]) * (w * h * 4)
        im.pixels.foreach_get(buf)
        for key, pts in samples.items():
            ch = [[], [], []]
            for u, v in pts:
                x = min(w - 1, max(0, int(u * w)))
                y = min(h - 1, max(0, int(v * h)))
                o = (y * w + x) * 4
                for c in range(3):
                    ch[c].append(buf[o + c])
            med = []
            for c in range(3):
                ch[c].sort()
                med.append(ch[c][len(ch[c]) // 2])
            if tag == 'bc':
                med = [_lin(c) for c in med]
            CONST[key + '_' + tag] = tuple(med)
        del buf
    print('constants', {k: tuple(round(c, 4) for c in v) for k, v in CONST.items()},
          'samples', {k: len(v) for k, v in samples.items()})


load_prefix_images()
measure_constants()
build()
print('material built', MAT, len(bpy.data.materials[MAT].node_tree.nodes), 'nodes')
