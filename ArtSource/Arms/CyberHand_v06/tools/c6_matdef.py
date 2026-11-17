# v06 material table (layer -> name, linear base colour, roughness, emission).  Executed by c6_build.py and c6_apply_materials.py.
# 1-4 = the v05 dark set (candidate C, unchanged): outer satin 0.13 / 0.35, gunmetal frame 0.05 / 0.28, black core 0.018 / 0.52, teal.
# 5-7 = v06 detail value steps for first-person readability (forearm / wrist detail faces, c6_greeble.py):
#   5 cavity (groove floors, side walls, engraving, dark under-layer seen through panel gaps / slots / windows) - darker than the core,
#   6 edge light (chamfers of the plates, clamps, teeth) - a lighter satin so the plate outlines read,
#   7 bright metal (bolt heads, hose fittings, piston rods) - small accents only.
MATDEF = {1: ("M_CA6_SatinLight", (0.13, 0.13, 0.1351), 0.35, None), 2: ("M_CA6_Gunmetal", (0.05, 0.0517, 0.0558), 0.28, None),
          3: ("M_CA6_CoreBlack", (0.018, 0.018, 0.0196), 0.52, None), 4: ("M_CA6_Teal", (0.02, 0.35, 0.33), 0.25, (0.05, 0.95, 0.85)),
          5: ("M_CA6_Cavity", (0.008, 0.0082, 0.009), 0.62, None), 6: ("M_CA6_EdgeLight", (0.30, 0.30, 0.31), 0.30, None),
          7: ("M_CA6_BrightMetal", (0.55, 0.55, 0.56), 0.22, None)}
