# Background runner for the Katana_Cyber_v01 Blender steps (the MCP route sends lib + step text instead):
#   blender -b --factory-startup --disable-autoexec Katana_Cyber_v01.blend --python tools/katana_bg_run.py -- STEP ...
# STEP: geo:edge | geo:back | geo:cap   katana_edge_fix_geo.py with PASS (lib prepended)
#       texmap                          katana_spine_fix_texmap.py
#       finalize:materials | finalize:lod | finalize:export   katana_surface_fix_finalize.py with STEP
#       cams                            katana_edge_fix_cams.py (lib prepended)
#       slim                            katana_handle_slim.py (grip 29 x 22.5, idempotent)
#       save | save:<path>              compressed save in place / to <path>
import bpy, os, sys
T = os.path.dirname(os.path.abspath(__file__)) + os.sep
# background: only the window scene has an evaluated depsgraph (LOD0 triangle counts, UV checks, export)
_scene0 = bpy.context.window.scene
bpy.context.window.scene = bpy.data.scenes['Katana_Cyber_Post']
lib = open(T + 'katana_edge_fix_lib.py').read()
for step in sys.argv[sys.argv.index('--') + 1:]:
    name, _, arg = step.partition(':')
    print('=' * 20, step)
    g = {'__name__': '__main__', '__file__': T + 'katana_bg_run.py'}
    if name == 'geo':
        exec(compile(lib + '\nPASS = %r\n' % arg + open(T + 'katana_edge_fix_geo.py').read(), 'katana_edge_fix_geo.py', 'exec'), g)
    elif name == 'texmap':
        g['__file__'] = T + 'katana_spine_fix_texmap.py'
        exec(compile(open(T + 'katana_spine_fix_texmap.py').read(), 'katana_spine_fix_texmap.py', 'exec'), g)
    elif name == 'finalize':
        exec(compile('STEP = %r\n' % arg + open(T + 'katana_surface_fix_finalize.py').read(), 'katana_surface_fix_finalize.py', 'exec'), g)
    elif name == 'cams':
        exec(compile(lib + '\n' + open(T + 'katana_edge_fix_cams.py').read(), 'katana_edge_fix_cams.py', 'exec'), g)
    elif name == 'slim':
        exec(compile(open(T + 'katana_handle_slim.py').read(), 'katana_handle_slim.py', 'exec'), g)
    elif name == 'save':
        path = arg or bpy.data.filepath
        bpy.context.window.scene = _scene0          # keep the file's own active scene
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, copy=(path != bpy.data.filepath))
        bpy.context.window.scene = bpy.data.scenes['Katana_Cyber_Post']
        print('saved', path)
    else:
        raise SystemExit('unknown step ' + step)
