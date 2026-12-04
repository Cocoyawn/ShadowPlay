"""Public map-input adapter. Standard library only; no camera/vision implementation.
Upstream owns capture, calibration and segmentation. Pass row-major binary occupancy.
"""
import json
import secrets
import socket
import struct
import time

GRIDS={(128,72),(256,144),(512,288)}
HEADER=struct.Struct('<4sBBHIIIHHII')

class ShadowMapSender:
    def __init__(self,port=7001,calibration_id=1):
        if type(port) is not int or not 1<=port<=65535: raise ValueError('invalid port')
        if type(calibration_id) is not int or not 1<=calibration_id<=0xffffffff: raise ValueError('invalid calibration_id')
        self.target=('127.0.0.1',port)
        self.calibration_id=calibration_id
        self.session=secrets.randbits(32)
        self.sequence=0
        self.status={}
        self.sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET,socket.SO_SNDBUF,256*1024)
        self.sock.bind(('127.0.0.1',0))
        self.sock.setblocking(False)

    def send(self,cells,width=256,height=144,capture_ms=None):
        """cells: bytes/list/flat ndarray; exactly width*height values, each 0 or 1.
        Returns sequence. Not a promise Godot has applied it; inspect status.
        """
        if (width,height) not in GRIDS: raise ValueError('unsupported grid')
        if len(cells)!=width*height: raise ValueError('cells must be flat row-major width*height')
        bits=bytearray(width*height//8)
        for i,value in enumerate(cells):
            if value not in (0,1): raise ValueError('occupancy values must be 0 or 1')
            if value: bits[i>>3] |= 1 << (7-(i&7))
        if self.sequence>=0xffffffff: raise OverflowError('restart sender with a new session')
        self.sequence+=1
        stamp=int(time.monotonic()*1000) if capture_ms is None else int(capture_ms)
        packet=HEADER.pack(b'SPB3',3,0,32,self.session,self.sequence,stamp&0xffffffff,width,height,self.calibration_id,len(bits))+bits
        self.sock.sendto(packet,self.target)
        self.poll_status()
        return self.sequence

    def poll_status(self):
        for _ in range(64):
            try:data,address=self.sock.recvfrom(32768)
            except BlockingIOError:break
            try:
                report=json.loads(data)
                if address==self.target and isinstance(report,dict) and report.get('session')==self.session:self.status=report
            except (ValueError,UnicodeError):pass
        return self.status

    def close(self):self.sock.close()
    def __enter__(self):return self
    def __exit__(self,*_):self.close()

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description='Synthetic floor for wiring tests; NOT camera recognition.')
    p.add_argument('--port',type=int,default=7001)
    p.add_argument('--seconds',type=float,default=30)
    a=p.parse_args()
    w,h=256,144
    cells=bytearray(w*h)
    cells[120*w:124*w]=bytes([1])*(4*w)
    with ShadowMapSender(a.port) as sender:
        end=time.monotonic()+a.seconds
        while time.monotonic()<end:
            sender.send(cells,w,h)
            time.sleep(1/20)
        print(json.dumps(sender.poll_status(),ensure_ascii=False,indent=2))
