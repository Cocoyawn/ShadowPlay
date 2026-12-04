"""Run backend and Godot together; stop both when the game closes."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--godot',default=shutil.which('godot') or shutil.which('godot4'))
p.add_argument('--source',choices=('mock','camera'),default='mock')
p.add_argument('--camera',type=int,default=0)
p.add_argument('--grid',choices=(128,256,512),type=int,default=256)
a=p.parse_args()
if not a.godot:p.error('Pass --godot /path/to/Godot (Godot 4.5.1 tested)')
root=Path(__file__).resolve().parents[1]
backend=subprocess.Popen([sys.executable,'-m','backend.service','--source',a.source,'--camera',str(a.camera),'--grid',str(a.grid)],cwd=root)
game=None
try:
    game=subprocess.Popen([a.godot,'--path',str(root/'godot'),'--','--live'])
    game.wait()
except KeyboardInterrupt:pass
finally:
    if game and game.poll() is None:game.terminate();game.wait(timeout=5)
    backend.terminate()
    try:backend.wait(timeout=5)
    except subprocess.TimeoutExpired:backend.kill();backend.wait()
