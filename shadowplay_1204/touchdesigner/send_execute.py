"""Execute DAT: Frame End enabled; sends raw binary maps, not Touch Out protocol."""
import json
import sys
import time
from pathlib import Path
import numpy as np

_folder=Path(SHADOWPLAY_DIR)
if str(_folder) not in sys.path:sys.path.insert(0,str(_folder))
from shadowplay_td_core import Sender

_sender=None
_last_send=0.0
_hz=30.0
_last_error=''


def onFrameEnd(frame):
    global _sender,_last_send,_hz,_last_error
    now=time.monotonic()
    if now-_last_send<1/_hz:return
    _last_send=now
    try:
        if _sender is None:
            config=json.loads((_folder/'config.json').read_text(encoding='utf-8'))
            _hz=float(config.get('send_hz',30))
            if not 1<=_hz<=60:raise ValueError('send_hz must be 1..60')
            _sender=Sender(config.get('host','127.0.0.1'),int(config.get('port',7001)),int(config.get('calibration_id',1)))
        mask_top=parent().op('shadow_mask')
        mask_top.cook(force=True)
        # On processing errors stop sending; Godot's 1 s watchdog will freeze.
        if mask_top.fetch('last_error','') or now-mask_top.fetch('frame_ok_at',-100)>0.5:
            return
        values=parent().op('collision_out').numpyArray(delayed=True)
        if values is None:return
        bits=(np.flipud(values[:,:,0])>.5).astype(np.uint8)
        _sender.send(bits)
        parent().store('shadowplay_status',_sender.status)
        parent().store('shadowplay_last_ack',_sender.last_ack_time)
        _last_error=''
    except Exception as exc:
        if str(exc)!=_last_error:print('ShadowPlay sender:',exc)
        _last_error=str(exc)


def onExit():
    if _sender is not None:_sender.close()


def restart():
    global _sender
    if _sender is not None:_sender.close()
    _sender=None


def onStart(): pass
