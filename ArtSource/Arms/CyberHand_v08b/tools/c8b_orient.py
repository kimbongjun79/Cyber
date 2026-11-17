# GLB orientation of the v04 plate sources, read from work/glbviews (front -Y / top +Z / side +X / 3q workbench views):
# (long axis, up = outer face) in GLB/Blender coordinates.  Executed by c8b_build.py into ORI4.
ORI4.update({
    "G_A1_a": ((0, 1, 0), (0, 0, 1)),    # finger lame: long Y, arched up +Z
    "G_A1_b": ((0, 1, 0), (0, 0, 1)),
    "G_A2_a": ((0, -1, 0), (0, 0, 1)),   # fingertip cap: rounded tip at -Y -> bone +Y, dome +Z
    "G_A2_b": ((-1, 0, 0), (0, 0, 1)),   # (candidate) tip at -X
    "G_A3_a": ((0, 1, 0), (0, 0, 1)),    # back-of-hand stack: long Y, stacked upward +Z
    "G_A3_b": ((0, 1, 0), (0, 0, 1)),
    "G_A4_a": ((1, 0, 0), (0, 0, 1)),    # edge plate: long X, face +Z
    "G_A5_a": ((1, 0, 0), (0, 0, 1)),    # wrist cuff: ring axis X
    "G_A6_a": ((0, 1, 0), (0, 0, 1)),    # forearm shell: cylinder axis Y, arch top +Z, open underneath
    "G_A6_b": ((0, 1, 0), (0, 0, 1)),
    "G_A7_b": ((0, 0, 1), (0, -1, 0)),   # elbow cop: dome faces -Y
    "G_A8_b": ((1, 0, 0), (0, 0, 1)),    # upper-arm lames: cylinder axis X
})
