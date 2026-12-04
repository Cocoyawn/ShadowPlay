"""Pure NumPy camera-to-bitmap pipeline plus the wire codec, usable inside TD.

No Godot geometry is generated here: the output is exactly 128x72 occupancy.
All arrays in this module have top-left origin; the TD callbacks own row flips.
"""
import json
import socket
import struct
import time
import secrets
from collections import deque
import numpy as np

WIDTH, HEIGHT = 128, 72
HEADER = struct.Struct('<4sBBHIIIHHII')


def pack_map(mask, session, sequence, calibration_id=1, capture_ms=None):
    mask = np.asarray(mask)
    if mask.shape != (HEIGHT, WIDTH):
        raise ValueError('map must be 72 rows x 128 columns')
    if not np.isfinite(mask).all() or not np.isin(mask, [0, 1]).all():
        raise ValueError('map must contain only 0/1 occupancy')
    for name,value in [('session',session),('sequence',sequence),('calibration',calibration_id)]:
        if type(value) is not int or not 0 <= value <= 0xffffffff:
            raise ValueError(name+' must be uint32')
    when = int(time.monotonic()*1000) & 0xffffffff if capture_ms is None else capture_ms
    data = np.packbits(mask.astype(np.uint8).ravel(),bitorder='big').tobytes()
    return HEADER.pack(b'SPB2',2,0,32,session,sequence,when,WIDTH,HEIGHT,calibration_id,len(data))+data


def unpack_map(packet, calibration_id=1):
    if len(packet)!=1184: raise ValueError('packet size')
    magic,version,flags,header,session,seq,stamp,w,h,cal,length=HEADER.unpack_from(packet)
    if (magic,version,flags,header,w,h,cal,length)!=(b'SPB2',2,0,32,128,72,calibration_id,1152):
        raise ValueError('invalid header')
    cells=np.unpackbits(np.frombuffer(packet[32:],np.uint8),bitorder='big').reshape(72,128)
    return {'session':session,'sequence':seq,'capture_ms':stamp,'cells':cells}


class Sender:
    def __init__(self, host='127.0.0.1', port=7001, calibration_id=1):
        if host!='127.0.0.1': raise ValueError('this prototype uses same-host loopback only')
        self.address=(host,port); self.calibration_id=calibration_id
        self.session=secrets.randbits(32); self.sequence=0
        self.socket=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        self.socket.bind(('127.0.0.1',0)); self.socket.setblocking(False)
        self.status={}; self.last_ack_time=None
    def send(self, mask, capture_ms=None):
        if self.sequence>0xffffffff:
            raise RuntimeError('sequence exhausted: restart sender and wait for lease timeout')
        data=pack_map(mask,self.session,self.sequence,self.calibration_id,capture_ms)
        self.socket.sendto(data,self.address)
        sent=self.sequence; self.sequence+=1
        self.poll_status()
        return sent
    def poll_status(self):
        for _ in range(32):
            try:
                data,address=self.socket.recvfrom(8192)
            except BlockingIOError: break
            if address!=self.address: continue
            try: status=json.loads(data)
            except (ValueError,UnicodeError): continue
            if isinstance(status,dict) and status.get('session')==self.session:
                self.status=status; self.last_ack_time=time.monotonic()
        return self.status
    def close(self): self.socket.close()


def homography(corners):
    """Map normalized output coordinates into normalized camera coordinates."""
    dst=np.asarray(corners,dtype=np.float64)
    if dst.shape!=(4,2) or not np.isfinite(dst).all() or (dst<0).any() or (dst>1).any():
        raise ValueError('camera_corners must be four finite normalized points in [0,1]')
    edges=np.roll(dst,-1,axis=0)-dst
    turns=edges[:,0]*np.roll(edges,-1,axis=0)[:,1]-edges[:,1]*np.roll(edges,-1,axis=0)[:,0]
    if not ((turns>1e-5).all() or (turns< -1e-5).all()):
        raise ValueError('corners must form a convex quad, TL TR BR BL; no crossing')
    rows=[]; target=[]
    for (u,v),(x,y) in zip([[0,0],[1,0],[1,1],[0,1]],dst):
        rows.extend([[u,v,1,0,0,0,-x*u,-x*v],[0,0,0,u,v,1,-y*u,-y*v]])
        target.extend([x,y])
    a=np.asarray(rows); b=np.asarray(target)
    if np.linalg.cond(a)>1e8: raise ValueError('degenerate calibration')
    return np.append(np.linalg.solve(a,b),1).reshape(3,3)


def remove_speckles(mask, minimum):
    if minimum<=1: return mask
    out=mask.copy(); visited=np.zeros_like(mask,dtype=bool)
    for yy,xx in zip(*np.nonzero(mask)):
        if visited[yy,xx]: continue
        visited[yy,xx]=True; queue=deque([(yy,xx)]); region=[]
        while queue:
            y,x=queue.popleft(); region.append((y,x))
            for dy,dx in ((-1,0),(1,0),(0,-1),(0,1)):
                ny,nx=y+dy,x+dx
                if 0<=ny<HEIGHT and 0<=nx<WIDTH and mask[ny,nx] and not visited[ny,nx]:
                    visited[ny,nx]=True; queue.append((ny,nx))
        if len(region)<minimum:
            for y,x in region:out[y,x]=False
    return out


class Pipeline:
    def __init__(self, config):
        self.config=dict(config)
        self.matrix=homography(config['camera_corners'])
        self.dark_on=float(config.get('dark_on',.34)); self.dark_off=float(config.get('dark_off',.43))
        if not 0<=self.dark_on<self.dark_off<=1: raise ValueError('need 0 <= dark_on < dark_off <= 1')
        self.stable_frames=int(config.get('stable_frames',2))
        if not 1<=self.stable_frames<=10:raise ValueError('stable_frames must be 1..10')
        self.minimum=int(config.get('min_component_cells',3))
        if not 1<=self.minimum<=100:raise ValueError('min_component_cells must be 1..100')
        self.map=np.zeros((HEIGHT,WIDTH),dtype=bool)
        self.candidate=self.map.copy(); self.count=np.zeros((HEIGHT,WIDTH),np.uint8)
        self.background=None; self.last_rgb=None; self._sampling=None

    def rectify(self, frame):
        frame=np.asarray(frame)
        if frame.ndim!=3 or frame.shape[2]<3 or min(frame.shape[:2])<2:
            raise ValueError('camera frame must have H,W,RGB(A) channels')
        h,w=frame.shape[:2]
        expected=self.config.get('camera_size')
        if expected is not None and list(expected)!=[w,h]:
            raise ValueError('camera resolution changed; recalibrate or update camera_size')
        if self._sampling is None or self._sampling[0]!=(h,w):
            u,v=np.meshgrid((np.arange(WIDTH)+.5)/WIDTH,(np.arange(HEIGHT)+.5)/HEIGHT)
            output=np.stack([u.ravel(),v.ravel(),np.ones(u.size)])
            source=self.matrix@output
            if (np.abs(source[2])<1e-8).any(): raise ValueError('invalid projective denominator')
            sx=np.clip(source[0]/source[2]*(w-1),0,w-1)
            sy=np.clip(source[1]/source[2]*(h-1),0,h-1)
            x0=sx.astype(int); y0=sy.astype(int)
            self._sampling=((h,w),x0,y0,np.minimum(x0+1,w-1),np.minimum(y0+1,h-1),(sx-x0)[:,None],(sy-y0)[:,None])
        _,x0,y0,x1,y1,fx,fy=self._sampling
        rgb=frame[:,:,:3].astype(np.float32,copy=False)
        values=rgb[y0,x0]*(1-fx)*(1-fy)+rgb[y0,x1]*fx*(1-fy)+rgb[y1,x0]*(1-fx)*fy+rgb[y1,x1]*fx*fy
        if not np.isfinite(values).all(): raise ValueError('invalid camera pixels')
        self.last_rgb=np.clip(values.reshape(HEIGHT,WIDTH,3),0,1)
        return self.last_rgb

    def capture_background(self):
        if self.last_rgb is None:raise RuntimeError('no camera frame has been processed')
        self.background=self.last_rgb.mean(axis=2).copy()
        self.map.fill(False); self.candidate.fill(False); self.count.fill(0)

    def process(self, frame):
        rgb=self.rectify(frame)
        gray=rgb@np.array([.2126,.7152,.0722])
        if self.config.get('use_background',False):
            if self.background is None:raise RuntimeError('capture empty-wall background before sending')
            # Background-relative darkness as a brightness-like quantity.
            gray=1-np.clip((self.background-gray)/np.maximum(self.background,.05),0,1)
        proposal=np.where(self.map,gray<self.dark_off,gray<self.dark_on)
        if self.config.get('exclude_green',True):
            r,g,b=rgb[:,:,0],rgb[:,:,1],rgb[:,:,2]
            green=(g>np.maximum(r,b)+.10)&(g>.25)
            proposal[green]=self.map[green]
        same=proposal==self.candidate
        self.count=np.where(same,np.minimum(self.count.astype(np.int16)+1,255),1).astype(np.uint8)
        self.candidate=proposal
        change=self.count>=self.stable_frames
        self.map[change]=proposal[change]
        return remove_speckles(self.map,self.minimum).astype(np.uint8)
