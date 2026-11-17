# Print FBX GlobalSettings / takes (read-only):  blender -b --python robot_fbx_header.py -- <fbx>
import sys
from io_scene_fbx import parse_fbx
path = sys.argv[sys.argv.index('--') + 1]
root, ver = parse_fbx.parse(path)
print('FBX version', ver)
def find(elem, name):
    for e in elem.elems:
        if e.id == name.encode():
            return e
for e in root.elems:
    if e.id == b'GlobalSettings':
        props = find(e, 'Properties70')
        for p in props.elems:
            k = p.props[0].decode()
            if any(s in k for s in ('Axis', 'Sign', 'UnitScale', 'TimeMode', 'CustomFrameRate')):
                print(' ', k, p.props[4:] if len(p.props) > 4 else p.props)
    if e.id == b'Takes':
        for t in e.elems:
            if t.id == b'Take':
                span = find(t, 'LocalTime')
                print('  take', t.props[0].decode(), [v / 46186158000 for v in span.props] if span else None)
