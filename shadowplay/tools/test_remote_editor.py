"""Verify the actual front-end edit, not only an external REST client."""
import argparse
from pathlib import Path
import subprocess
import sys
import threading
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.service import Engine,Server,Handler
p=argparse.ArgumentParser();p.add_argument('--godot',default='godot');a=p.parse_args()
e=Engine(udp_port=7025)
s=Server(('127.0.0.1',8795),Handler);s.engine=e
t=threading.Thread(target=s.serve_forever,daemon=True);t.start();e.thread.start()
try:
    result=subprocess.run([a.godot,'--headless','--path',str(Path(__file__).resolve().parents[1]/'godot'),'--script','res://tests/test_remote_editor.gd','--','--live','--debug-tools','--port=7025','--api-port=8795'],capture_output=True,text=True,timeout=15)
    output=result.stdout+result.stderr
    assert result.returncode==0 and 'REMOTE_EDITOR_PASS' in output and 'ERROR:' not in output,output
    with e.lock:assert e.objects[0]['x']==400 and e.objects[0]['y']==500
    print(output.strip())
    print('REMOTE_EDITOR: front-end edit and backend state verified')
finally:
    s.shutdown();s.server_close();e.close();t.join(2)
