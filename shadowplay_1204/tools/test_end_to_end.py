"""Launch real headless Godot and exercise the same sender used inside TD."""
import argparse
from pathlib import Path
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touchdesigner'))
from shadowplay_td_core import Sender
from mock_sender import make_mask


def main():
    p=argparse.ArgumentParser();p.add_argument('--godot',default='godot');p.add_argument('--port',type=int,default=7011)
    a=p.parse_args();project=Path(__file__).resolve().parents[1]/'godot'
    proc=subprocess.Popen([a.godot,'--headless','--path',str(project),'--','--live',f'--port={a.port}','--quit-after=7'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    sender=Sender(port=a.port)
    def feed(kind,seconds):
        start=time.monotonic()
        while time.monotonic()-start<seconds:
            sender.send(make_mask(0,kind));time.sleep(.035)
    try:
        feed('floor',1.8)
        assert sender.status.get('applied_sequence',-1)>0,sender.status
        assert sender.status['rectangles']==1 and sender.status['mesh_updates']==1,sender.status
        print('PASS real UDP receive/apply; repeated maps reuse geometry')
        feed('full',.3)
        assert sender.status['blocked'] and sender.status['frozen'],sender.status
        print('PASS full-map overlap blocks player')
        feed('floor',.3)
        assert not sender.status['blocked'] and not sender.status['frozen'],sender.status
        print('PASS free-space recovery')
        time.sleep(1.4);sender.poll_status()
        assert sender.status['stale'] and sender.status['frozen'],sender.status
        print('PASS source timeout freezes physics')
        feed('floor',.3)
        assert not sender.status['frozen'],sender.status
        print('PASS resumed stream unfreezes physics')
        output,_=proc.communicate(timeout=8)
        if proc.returncode or 'SCRIPT ERROR' in output or 'ERROR:' in output:raise RuntimeError(output)
        print('END_TO_END: 5 checks passed')
    finally:
        sender.close()
        if proc.poll() is None:proc.terminate();proc.wait()


if __name__=='__main__':main()
