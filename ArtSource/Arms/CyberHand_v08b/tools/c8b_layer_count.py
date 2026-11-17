"""Triangles per material (layer) and per part of the game meshes (read-only) -> evidence/layer_tris_v08b.json
  blender -b --factory-startup --disable-autoexec CyberArm_v06.blend --python tools/c8b_layer_count.py"""
import bpy, os, json
import numpy as np
ROOT = os.path.dirname(bpy.data.filepath)
L = json.load(open(os.path.join(ROOT, "evidence", "build_log_v08b.json"))); names = L["part_names"]
out = {"by_material": {}, "by_part_material": {}}
for o in bpy.data.collections["CA_CyberArm"].objects:
    if o.type != "MESH":
        continue
    me = o.data; mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", mi)
    pa = np.empty(len(me.polygons), np.int32); me.attributes["ca_part"].data.foreach_get("value", pa)
    for k, s in enumerate(me.materials):
        n = int((mi == k).sum())
        if n:
            out["by_material"][s.name] = out["by_material"].get(s.name, 0) + n
    for p in np.unique(pa):
        m = pa == p; out["by_part_material"][names[p]] = {me.materials[k].name: int((mi[m] == k).sum()) for k in np.unique(mi[m])}
json.dump(out, open(os.path.join(ROOT, "evidence", "layer_tris_v08b.json"), "w"), indent=1)
print("C6LAYERS", json.dumps(out["by_material"]))
