# Katana_Cyber_v01 surface fix, step 4: Cycles bake of M_Katana_SurfaceFix_Bake into the 4K maps.
# Prepend PASS = 'bc' | 'orm' | 'nrm' before running (MCP safe mode: no argv). Writes
# Textures/Katana_Cyber_v01_{BaseColor,ORM,Normal}_4K.png (pre-fix copies: work/before_surfacefix/).
# The window is switched to Katana_Cyber_Post only for the bake and switched back afterwards.
import bpy

ROOT = 'C:/dev/Cyber/ArtSource/Weapons/Katana/'
RES = 4096
SAMPLES = 8
OUT = {'bc': ('Katana_Cyber_v01_BaseColor_4K', 'sRGB'),
       'orm': ('Katana_Cyber_v01_ORM_4K', 'Non-Color'),
       'nrm': ('Katana_Cyber_v01_Normal_4K', 'Non-Color')}


def bake(pass_name):
    sc = bpy.data.scenes['Katana_Cyber_Post']
    win = bpy.context.window
    prev_scene = win.scene
    win.scene = sc
    vl = sc.view_layers[0]
    ob = bpy.data.objects['Katana_Cyber_v01']
    for o in sc.objects:
        o.select_set(False, view_layer=vl)
    ob.select_set(True, view_layer=vl)
    vl.objects.active = ob
    mat = bpy.data.materials['M_Katana_SurfaceFix_Bake']
    ob.data.materials[0] = mat
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    base, cs = OUT[pass_name]
    img = bpy.data.images.get(base + '_bake')
    if img is None:
        img = bpy.data.images.new(base + '_bake', RES, RES, alpha=False, float_buffer=False)
    img.colorspace_settings.name = cs
    tgt = nodes['BAKE_TARGET']
    tgt.image = img
    for n in nodes:
        n.select = False
    tgt.select = True
    nodes.active = tgt
    out, emit = nodes['OUT'], nodes['BAKE_EMIT']
    for l in list(links):
        if l.to_node in (out, emit):
            links.remove(l)
    if pass_name == 'nrm':
        links.new(nodes['BSDF'].outputs[0], out.inputs['Surface'])
        kind = 'NORMAL'
    else:
        src = nodes['BASECOLOR_OUT'].outputs[2] if pass_name == 'bc' else nodes['ORM_OUT'].outputs[0]
        links.new(src, emit.inputs['Color'])
        links.new(emit.outputs[0], out.inputs['Surface'])
        kind = 'EMIT'
    old_samples = sc.cycles.samples
    sc.cycles.samples = SAMPLES
    b = sc.render.bake
    b.margin, b.margin_type, b.use_clear, b.target = 16, 'EXTEND', True, 'IMAGE_TEXTURES'
    b.normal_space, b.normal_r, b.normal_g, b.normal_b = 'TANGENT', 'POS_X', 'POS_Y', 'POS_Z'
    b.use_selected_to_active = False
    try:
        bpy.ops.object.bake(type=kind, margin=16, use_clear=True, normal_space='TANGENT',
                            normal_r='POS_X', normal_g='POS_Y', normal_b='POS_Z', target='IMAGE_TEXTURES')
        img.save(filepath=ROOT + 'Textures/' + base + '.png')
    finally:
        sc.cycles.samples = old_samples
        for l in list(links):
            if l.to_node == out:
                links.remove(l)
        links.new(nodes['BSDF'].outputs[0], out.inputs['Surface'])
        win.scene = prev_scene
    print('baked', pass_name, kind, base, img.size[:])


bake(PASS)
