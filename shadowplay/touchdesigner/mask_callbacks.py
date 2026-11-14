"""Script TOP callbacks. bootstrap.py prepends SHADOWPLAY_DIR to this DAT."""
import json
import sys
import time
from pathlib import Path
import numpy as np

_folder=Path(SHADOWPLAY_DIR)  # provided by the generated DAT, not a TD magic variable
if str(_folder) not in sys.path:sys.path.insert(0,str(_folder))
from shadowplay_td_core import Pipeline

_pipeline=None
_config_mtime=None
_last_config_check=0
_last_error=''


def onCook(scriptOp):
    global _pipeline,_config_mtime,_last_config_check,_last_error
    try:
        path=_folder/'config.json'
        now=time.monotonic()
        if _pipeline is None or now-_last_config_check>1:
            _last_config_check=now
            stamp=path.stat().st_mtime_ns
            if stamp!=_config_mtime:
                candidate=Pipeline(json.loads(path.read_text(encoding='utf-8')))
                _pipeline=candidate; _config_mtime=stamp
        if not scriptOp.inputs:raise RuntimeError('connect the camera TOP to this Script TOP')
        raw=scriptOp.inputs[0].numpyArray(delayed=True)
        if raw is None:return
        if _pipeline.config.get('input_bottom_up',True):raw=np.flipud(raw)
        mask=_pipeline.process(raw)
        rgba=np.ones((72,128,4),np.float32)
        rgba[:,:,:3]=mask[:,:,None]
        # TOP upload/download uses bottom-up rows in this setup; wire is top-left.
        scriptOp.copyNumpyArray(np.ascontiguousarray(np.flipud(rgba)))
        scriptOp.store('frame_ok_at',now)
        scriptOp.store('last_error','')
        _last_error=''
    except Exception as exc:
        scriptOp.store('last_error',str(exc))
        if str(exc)!=_last_error:print('ShadowPlay mask:',exc)
        _last_error=str(exc)


def capture_background():
    if _pipeline is None:raise RuntimeError('start camera first')
    _pipeline.capture_background()
    print('ShadowPlay: empty-wall background captured in memory')


def onSetupParameters(scriptOp): pass
def onPulse(par): pass
