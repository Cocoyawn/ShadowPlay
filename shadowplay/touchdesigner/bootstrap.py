"""Run INSIDE TouchDesigner. Builds nodes; cannot be executed by ordinary Python.

Textport:
    p = r'C:/.../touchdesigner/bootstrap.py'
    exec(compile(open(p, encoding='utf-8').read(), p, 'exec'), dict(globals(), __file__=p))
"""
from pathlib import Path
import td

folder=Path(__file__).resolve().parent
host=td.op('/project1')
if host is None:raise RuntimeError('create a /project1 Base COMP first')
if host.op('shadowplay') is not None:
    raise RuntimeError('/project1/shadowplay exists; rename it first to preserve your edits')
root=host.create('baseCOMP','shadowplay')

def create(kind,name,x,y):
    node=root.create(kind,name)
    node.nodeX=x; node.nodeY=y
    return node

camera=create('videodeviceinTOP','camera',0,0)
callbacks=create('textDAT','mask_callbacks',220,-170)
callbacks.text='SHADOWPLAY_DIR = '+repr(str(folder))+'\n'+(folder/'mask_callbacks.py').read_text(encoding='utf-8')
mask=create('scriptTOP','shadow_mask',220,0)
mask.inputConnectors[0].connect(camera)
mask.par.callbacks=callbacks.path
output=create('nullTOP','collision_out',440,0)
output.inputConnectors[0].connect(mask)
execute=create('executeDAT','send_maps',660,0)
execute.text='SHADOWPLAY_DIR = '+repr(str(folder))+'\n'+(folder/'send_execute.py').read_text(encoding='utf-8')
execute.par.frameend=True
execute.par.exit=True
execute.par.active=True
note=create('textDAT','README',0,-350)
note.text='''ShadowPlay: camera -> shadow_mask -> collision_out -> send_maps -> Godot
1. Select the actual camera in camera TOP.
2. Fill camera_corners in the adjacent config.json (normalized top-left camera coordinates).
3. Check asymmetric marker orientation. collision_out: white=solid, black=empty.
4. Start Godot. No need for Touch Out/Touch In nodes.
5. F1 toggles Godot collision debug; turn it OFF during real camera operation.
6. Save this network as your own .toe after hardware setup.
See ../docs/TOUCHDESIGNER.md for calibration and limitations.
'''
print('Created /project1/shadowplay. Select the camera; set config.json; save a .toe.')
