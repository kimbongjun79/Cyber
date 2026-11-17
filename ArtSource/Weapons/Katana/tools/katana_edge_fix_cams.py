# Katana_Cyber_v01 edge / spine fix, step 3: QA cameras (added to the Katana_QA collection of the
# Katana_Cyber_Post scene). CAMS: camera data copied from QA_Cam_BladeEdge (60 mm lens, clip 5 mm), placed by
# location + look-at. ZOOMS: copies of QA_Cam_3Q (same viewpoint), lens x Z and shifted onto a pixel (px, py) of
# the 1920x1080 3Q frame, so the close-up shows exactly what the 3Q shot shows there.
sc = bpy.data.scenes['Katana_Cyber_Post']
ref = bpy.data.objects['QA_Cam_BladeEdge']
q3 = bpy.data.objects['QA_Cam_3Q']
coll = ref.users_collection[0]


def look_from(tgt, dist, frm):
    t = Vector(tgt)
    return tuple(t + (Vector(frm) - t).normalized() * dist), tgt


CAMS = {
    # name: (location m, look-at m)
    'QA_Cam_EdgeOtherSide': ((0.165, -0.125, 0.62), (0.0, 0.020, 0.585)),     # +x flank, seam junction z 589
    'QA_Cam_EdgeJunction239': ((0.085, -0.075, 0.262), (0.0, -0.0112, 0.2385)),  # +x, 1-face islands z ~238
    'QA_Cam_Kissaki': ((-0.150, 0.000, 0.800), (0.0, 0.056, 0.738)),
    'QA_Cam_KissakiTip': ((-0.055, 0.030, 0.795), (0.0, 0.066, 0.754)),        # -x, last 15 mm + point
    # back (mune) seen from above: both corner highlights + the top flat
    'QA_Cam_SpineTopTip': look_from((0.0, 0.058, 0.690), 0.18, (-0.05, 0.5, 0.9)),
    'QA_Cam_SpineTopMid': look_from((0.0, 0.029, 0.420), 0.18, (-0.05, 0.5, 0.6)),
}
ZOOMS = {
    # name: (zoom, px, py) on the QA_Cam_3Q frame
    'QA_Cam_Spine3QTip': (6.0, 1500, 122),     # the dashed back highlight of the 3Q shot
}
for name, (loc, tgt) in CAMS.items():
    ob = bpy.data.objects.get(name)
    if ob is None:
        cd = ref.data.copy()
        cd.name = name
        ob = bpy.data.objects.new(name, cd)
        coll.objects.link(ob)
    ob.location = Vector(loc)
    d = Vector(tgt) - Vector(loc)
    ob.rotation_mode = 'XYZ'
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    print(name, [round(c, 3) for c in ob.location], [round(c, 3) for c in ob.rotation_euler], ob.data.lens)
for name, (z, px, py) in ZOOMS.items():
    ob = bpy.data.objects.get(name)
    if ob is None:
        cd = q3.data.copy()
        cd.name = name
        ob = bpy.data.objects.new(name, cd)
        coll.objects.link(ob)
    ob.data.lens = q3.data.lens * z
    ob.data.shift_x = (px - 960) / 1920.0 * z
    ob.data.shift_y = (540 - py) / 1920.0 * z
    ob.matrix_basis = q3.matrix_basis.copy()     # matrix_world is not evaluated yet in background mode
    print(name, 'lens', ob.data.lens, 'shift', round(ob.data.shift_x, 3), round(ob.data.shift_y, 3))
