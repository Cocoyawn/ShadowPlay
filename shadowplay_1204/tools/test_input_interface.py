"""Verify the production default with the independent teammate-facing sender."""
import argparse
from pathlib import Path
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integrations'))
from shadowplay_sender import ShadowMapSender
p=argparse.ArgumentParser();p.add_argument('--godot',default='godot');a=p.parse_args()
proc=subprocess.Popen([a.godot,'--headless','--path',str(Path(__file__).resolve().parents[1]/'godot'),'--','--port=7031','--quit-after=4'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
cells=bytearray(256*144);cells[120*256:124*256]=bytes([1])*(4*256)
try:
    with ShadowMapSender(7031) as sender:
        start=time.monotonic()
        while time.monotonic()-start<2:
            sender.send(cells);time.sleep(.04)
        s=sender.status
        assert s['applied_sequence']>0 and s['grid']==[256,144],s
        assert s['source']=='EXTERNAL' and not s['editable'] and not s['building'],s
        assert s['rectangles']==1 and not s['frozen'],s
        print('PASS production default receives only external geometry; manual editing disabled')
        before=s['mesh_updates']
        cells[:]=bytes(len(cells))
        start=time.monotonic()
        while time.monotonic()-start<.4:sender.send(cells);time.sleep(.04)
        assert sender.status['rectangles']==0 and sender.status['mesh_updates']>before,sender.status
        print('PASS removing all external shadows leaves no built-in support')
    output,_=proc.communicate(timeout=6)
    assert proc.returncode==0 and 'ERROR:' not in output,output
finally:
    if proc.poll() is None:proc.terminate();proc.wait(3)
