"""One process namespace: real REST service + real Godot + actual UDP snapshots."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
from urllib.request import Request,urlopen
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.service import Engine,Server,Handler

p=argparse.ArgumentParser();p.add_argument('--godot',default='godot');args=p.parse_args()
project=Path(__file__).resolve().parents[1]/'godot'
engine=Engine(udp_port=7021)
server=Server(('127.0.0.1',8791),Handler);server.engine=engine
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
engine.thread.start()
proc=subprocess.Popen([args.godot,'--headless','--path',str(project),'--','--live','--debug-tools','--port=7021','--api-port=8791','--quit-after=12'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)

def request(path,body=None):
    req=Request('http://127.0.0.1:8791/api/v1'+path,data=None if body is None else json.dumps(body).encode(),method='GET' if body is None else 'PUT',headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=2) as response:return json.load(response)
def wait_for(predicate,seconds=3):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        state=request('/status')
        if predicate(state):return state
        time.sleep(.04)
    raise AssertionError(state)
try:
    state=wait_for(lambda s:s['game'].get('grid')==[256,144] and s['game'].get('applied_sequence',-1)>3 and s['game'].get('source')=='BACKEND MOCK')
    assert state['game_connected'] and not state['game']['frozen'] and state['game']['editable'] and not state['game']['night']
    print('PASS SPB3 service->Godot and telemetry roundtrip')
    initial=state['game']['mesh_updates']
    time.sleep(.25)
    assert request('/status')['game']['mesh_updates']==initial
    print('PASS unchanged real snapshots reuse geometry')
    objects=request('/scene')['objects'];objects[0]['x']+=50
    request('/objects',{'objects':objects})
    state=wait_for(lambda s:s['game'].get('mesh_updates',0)>initial)
    assert not state['game']['blocked']
    print('PASS REST object mutation updates Godot collision map')
    request('/config',{'grid':[512,288]})
    state=wait_for(lambda s:s['game'].get('grid')==[512,288])
    assert state['game']['rectangles']<1800
    print('PASS SPB3 resolution changes rebuild correctly')
    # Stop data production but keep REST status available; sender socket still receives status.
    engine.stop.set();engine.thread.join(3)
    time.sleep(1.35)
    reports=[]
    engine.sock.settimeout(.2)
    until=time.monotonic()+.5
    while time.monotonic()<until:
        try:reports.append(json.loads(engine.sock.recv(16384)))
        except TimeoutError:break
    assert reports[-1]['frozen'] and reports[-1]['stale'],reports[-1]
    print('PASS a stopped backend freezes the actual game')
    engine.stop.clear();engine.sock.setblocking(False)
    engine.thread=threading.Thread(target=engine.run,daemon=True);engine.thread.start()
    wait_for(lambda s:not s['game'].get('frozen',True) and not s['game'].get('stale',True))
    print('PASS restored source resumes actual physics')
    output,_=proc.communicate(timeout=15)
    if proc.returncode or 'ERROR:' in output:raise AssertionError(output)
    print('SERVICE_GAME: 6 checks passed')
finally:
    if proc.poll() is None:proc.terminate();proc.wait(3)
    server.shutdown();server.server_close();engine.close();thread.join(2)
