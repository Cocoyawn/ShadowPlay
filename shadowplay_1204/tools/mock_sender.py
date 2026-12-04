"""Synthetic bitmap source to verify Godot without TouchDesigner or a webcam."""
import argparse
import math
from pathlib import Path
import sys
import time
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touchdesigner'))
from shadowplay_td_core import Sender


def make_mask(t=0.0,scenario='shadows'):
    mask=np.zeros((72,128),np.uint8)
    if scenario=='empty':return mask
    if scenario=='full':mask[:]=1;return mask
    if scenario=='floor':mask[56:58,5:123]=1;return mask
    shift=int(math.sin(t*.6)*4)
    rectangles=[(5,56,49,2),(30,57,8,13),(32,42,51,2),(50,43,8,27),
                (53+shift,29,38,2),(70+shift,30,7,12),
                (99,42,3,24),(118,42,3,24),(99,42,22,3),(99,63,22,3),(3,70,122,2)]
    for x,y,w,h in rectangles:mask[y:y+h,x:x+w]=1
    return mask


def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=7001)
    p.add_argument('--hz',type=float,default=30);p.add_argument('--seconds',type=float,default=0)
    p.add_argument('--calibration',type=int,default=1)
    p.add_argument('--scenario',choices=['shadows','floor','empty','full'],default='shadows')
    a=p.parse_args()
    if not 1<=a.hz<=60:p.error('--hz must be 1..60')
    sender=Sender(port=a.port,calibration_id=a.calibration)
    start=time.monotonic();last_print=0
    print('SIMULATED INPUT. Stop this producer before enabling TouchDesigner.')
    try:
        while a.seconds<=0 or time.monotonic()-start<a.seconds:
            now=time.monotonic();sender.send(make_mask(now-start,a.scenario))
            if now-last_print>=1:
                last_print=now;print('Godot:',sender.status or 'waiting for acknowledgement',flush=True)
            time.sleep(max(0,1/a.hz-(time.monotonic()-now)))
    except KeyboardInterrupt:pass
    finally:sender.close()


if __name__=='__main__':main()
