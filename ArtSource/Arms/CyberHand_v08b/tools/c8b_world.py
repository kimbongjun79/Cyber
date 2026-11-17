"""Studio environment used for every v03 comparison render (also applied to the v02 file when it is rendered for comparison, so both
versions see the same reflections): background by view direction Z, dark floor side, bright horizon band, soft upper sky."""
import bpy


def studio_world(scn):
    w = bpy.data.worlds.get("C3_StudioEnv")
    if w is None:
        w = bpy.data.worlds.new("C3_StudioEnv"); w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
        o_ = nt.nodes.new("ShaderNodeOutputWorld"); bg = nt.nodes.new("ShaderNodeBackground"); tc = nt.nodes.new("ShaderNodeTexCoord")
        sx_ = nt.nodes.new("ShaderNodeSeparateXYZ"); cr = nt.nodes.new("ShaderNodeValToRGB")
        nt.links.new(tc.outputs["Generated"], sx_.inputs[0]); nt.links.new(sx_.outputs["Z"], cr.inputs[0]); nt.links.new(cr.outputs[0], bg.inputs[0])
        nt.links.new(bg.outputs[0], o_.inputs[0])
        el = cr.color_ramp.elements; el[0].position = 0.0; el[0].color = (0.015, 0.016, 0.02, 1); el[1].position = 1.0; el[1].color = (0.30, 0.31, 0.33, 1)
        for pos, col in ((0.47, (0.06, 0.065, 0.07, 1)), (0.52, (0.85, 0.87, 0.9, 1)), (0.58, (0.20, 0.21, 0.23, 1)), (0.80, (0.55, 0.56, 0.6, 1))):
            e = el.new(pos); e.color = col
        bg.inputs[1].default_value = 1.0
    scn.world = w
    return w


def arm_objects():
    """game meshes of v01 / v02 / v03 arms (render), excluding bake sources."""
    return [o for o in bpy.data.objects if o.type == "MESH" and (o.name.startswith("CA_") or o.name.startswith("CA2_") or o.name.startswith("CA3_") or o.name.startswith("CA4_") or o.name.startswith("CA5_") or o.name.startswith("CA6_") or o.name.startswith("CA7_") or o.name.startswith("CA8_"))
            and "High" not in o.name]
