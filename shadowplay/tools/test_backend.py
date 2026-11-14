"""Public contracts, synthetic vision and real HTTP/UDP integration."""
import copy
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.geometry import DEFAULT_OBJECTS, rasterize, validate_objects
from backend.vision import Vision, validate_corners, DEFAULT_CORNERS
from backend.protocol import HEADER, encode
from backend.service import Engine, Server, Handler, DEFAULT_CONFIG, validate_config

@pytest.mark.parametrize("grid",[(128,72),(256,144),(512,288)])
def test_protocol_geometry(grid):
    mask=rasterize(DEFAULT_OBJECTS,*grid)
    packet=encode(mask,99,17,123,1)
    h=HEADER.unpack(packet[:32])
    assert h[:4]==(b'SPB3',3,0,32) and h[7:9]==grid
    assert np.array_equal(np.unpackbits(np.frombuffer(packet[32:],dtype=np.uint8)).reshape(mask.shape),mask)
    # Circular hole and hyperboloid waist are not filled by a convex hull.
    def at(x,y):return mask[int(y*grid[1]/720),int(x*grid[0]/1280)]
    assert not at(1095,574) and at(1095,524)
    assert at(964,456) and not at(1024,456)

def test_object_validation():
    objects=copy.deepcopy(DEFAULT_OBJECTS)
    objects[0]['x']=float('nan')
    with pytest.raises(ValueError):validate_objects(objects)
    with pytest.raises(ValueError):validate_objects(DEFAULT_OBJECTS*2)
    with pytest.raises(ValueError):validate_config(DEFAULT_CONFIG,{'threshold_on':.6,'threshold_off':.4})
    with pytest.raises(ValueError):validate_config(DEFAULT_CONFIG,{'grid':[100,50]})
    with pytest.raises(ValueError):validate_corners([[0,0],[1,1],[1,0],[0,1]])

def test_vision_hysteresis_background_and_green_exclusion():
    cfg=dict(DEFAULT_CONFIG,grid=[128,72],stable_frames=2,min_area=3)
    v=Vision(cfg,DEFAULT_CORNERS)
    frame=np.full((72,128,3),220,np.uint8)
    v.process(frame);v.sample_background()
    frame[30:55,40:60]=25
    assert not v.process(frame).any()
    assert v.process(frame)[35,45]
    frame[35:42,43:50]=[67,255,164] # BGR fluorescent actor covers an existing shadow
    assert v.process(frame)[38,46]
    frame[:]=220
    v.process(frame)
    assert not v.process(frame).any()

def test_http_atomic_validation_and_updates():
    e=Engine()
    server=Server(('127.0.0.1',0),Handler);server.engine=e
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base=f'http://127.0.0.1:{server.server_port}/api/v1'
    def req(path,body=None):
        request=Request(base+path,data=None if body is None else json.dumps(body).encode(),method='GET' if body is None else 'PUT',headers={'Content-Type':'application/json'})
        with urlopen(request,timeout=2) as response:return json.load(response)
    try:
        before=req('/scene')
        with pytest.raises(HTTPError) as err:req('/objects',{'objects':[dict(DEFAULT_OBJECTS[0],w=-1)]})
        assert err.value.code==400 and req('/scene')==before
        objects=copy.deepcopy(DEFAULT_OBJECTS);objects[0]['x']+=65
        after=req('/objects',{'objects':objects})
        assert after['revision']==before['revision']+1 and after['objects'][0]['x']==405
        with pytest.raises(HTTPError) as err:
            urlopen(Request(base+'/background',data=b'{}',method='POST'),timeout=2)
        assert err.value.code==409
        with pytest.raises(HTTPError) as err:
            urlopen(Request(base+'/config',data=b'{}',method='PUT',headers={'Origin':'https://example.com'}),timeout=2)
        assert err.value.code==403
    finally:
        server.shutdown();server.server_close();e.sock.close();thread.join(2)

def test_engine_udp_roundtrip():
    rx=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);rx.bind(('127.0.0.1',0));rx.settimeout(2)
    e=Engine(udp_port=rx.getsockname()[1]);e.thread.start()
    try:
        packet,addr=rx.recvfrom(65535)
        assert len(packet)==4640
        rx.sendto(json.dumps({'session':e.session,'applied_sequence':1}).encode(),addr)
        end=time.monotonic()+1
        while time.monotonic()<end and not e.status()['game_connected']:time.sleep(.02)
        assert e.status()['game_connected'] and e.status()['error']==''
    finally:e.close();rx.close()
