# v09 material table (layer -> name, linear base colour, roughness, emission).  Executed by c9_build.py.
# All metals grey.  Layers 1 - 7 = v08b (light satin plates 0.30, gunmetal frame 0.11, dark core 0.03, edge light 0.50, bright rods 0.80,
# linear); the hand / elbow / upper arm keep them.  v09 adds layer 8: the forearm / wrist armour plates in the v05 C family dark satin (0.13,
# = M_CA5_SatinLight) as asked for the concept GPT_I3_* look.  Blue glow #2F7BFF (linear (0.028, 0.198, 1.0)) on
# structure only.  Emission strength (driver, no Python needed): CF_GlowBase * 2.5 + CF_Glow * 6.
MATDEF = {1: ("M_CA8_SatinLight", (0.30, 0.30, 0.31), 0.36, None), 2: ("M_CA8_Gunmetal", (0.11, 0.113, 0.12), 0.30, None),
          3: ("M_CA8_CoreBlack", (0.03, 0.03, 0.033), 0.50, None), 4: ("M_CA8_GlowBlue", (0.012, 0.045, 0.22), 0.25, (0.028, 0.198, 1.0)),
          5: ("M_CA8_Cavity", (0.012, 0.012, 0.013), 0.62, None), 6: ("M_CA8_EdgeLight", (0.50, 0.50, 0.51), 0.28, None),
          7: ("M_CA8_BrightMetal", (0.80, 0.80, 0.81), 0.18, None), 8: ("M_CA9_PlateSatin", (0.13, 0.13, 0.1351), 0.35, None)}
GLOW_EXPR = "b*2.5 + g*6.0"
