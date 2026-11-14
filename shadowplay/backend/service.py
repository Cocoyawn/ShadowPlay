"""Local-only REST control plane + latest-snapshot UDP data plane."""
from __future__ import annotations
import argparse
import copy
import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2
from .geometry import DEFAULT_OBJECTS, GRIDS, rasterize, validate_objects
from .vision import DEFAULT_CORNERS, Vision, validate_corners
from .protocol import encode

DEFAULT_CONFIG = dict(source="mock", camera=0, grid=[256,144], threshold_on=.34,
                      threshold_off=.43, stable_frames=2, min_area=3, calibration_id=1, fps=20)

def validate_config(old, patch):
    if not isinstance(patch, dict) or set(patch) - set(DEFAULT_CONFIG): raise ValueError("unknown config fields")
    c = dict(old, **patch)
    if c["source"] not in ("mock", "camera"): raise ValueError("source must be mock or camera")
    if not isinstance(c["grid"], list) or tuple(c["grid"]) not in GRIDS: raise ValueError("unsupported grid")
    for key, lo, hi in [("camera",0,32),("stable_frames",1,12),("min_area",1,500),("calibration_id",1,4294967295),("fps",5,30)]:
        if type(c[key]) is not int or not lo <= c[key] <= hi: raise ValueError(f"invalid {key}")
    for key in ("threshold_on", "threshold_off"):
        if type(c[key]) not in (int, float) or not 0.02 <= c[key] <= .98: raise ValueError(f"invalid {key}")
    if c["threshold_on"] >= c["threshold_off"]: raise ValueError("threshold_on must be below threshold_off")
    return c

class Engine:
    def __init__(self, config=None, udp_port=7001):
        self.lock = threading.RLock()
        self.config = validate_config(DEFAULT_CONFIG, config or {})
        self.objects = validate_objects(DEFAULT_OBJECTS)
        self.corners = copy.deepcopy(DEFAULT_CORNERS)
        self.revision = 1
        self.vision_revision = 1
        self.stop = threading.Event()
        self.vision = None
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 256 * 1024)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.setblocking(False)
        self.target = ("127.0.0.1",udp_port)
        self.session, self.sequence = secrets.randbits(32), 0
        self.metrics = dict(error="", frames=0, processing_ms=0., camera_ready=False, game={}, game_at=0.)
        self.thread = threading.Thread(target=self.run, daemon=True, name="vision")

    def status(self):
        with self.lock:
            result = copy.deepcopy(self.metrics)
            result.update(source=self.config["source"], grid=self.config["grid"], session=self.session,
                          sequence=self.sequence, revision=self.revision, calibration_id=self.config["calibration_id"])
            result["game_connected"] = time.monotonic()-result.pop("game_at") < 1.5
            return result

    def run(self):
        camera = None
        active_revision = -1
        cached_revision = -1
        mask = None
        retry_at = 0.
        while not self.stop.is_set():
            start = time.monotonic()
            with self.lock:
                cfg, objects, corners = copy.deepcopy((self.config, self.objects, self.corners))
                revision, vision_revision = self.revision, self.vision_revision
            try:
                if active_revision != vision_revision:
                    if camera is not None: camera.release(); camera = None
                    with self.lock: self.vision = Vision(cfg, corners)
                    active_revision = vision_revision
                    cached_revision = -1
                    retry_at = 0
                if cfg["source"] == "mock":
                    if cached_revision != revision:
                        mask = rasterize(objects, *cfg["grid"])
                        cached_revision = revision
                else:
                    if camera is None:
                        if time.monotonic() < retry_at: raise RuntimeError("camera unavailable; retrying")
                        camera = cv2.VideoCapture(cfg["camera"])
                        camera.set(cv2.CAP_PROP_FRAME_WIDTH,1280)
                        camera.set(cv2.CAP_PROP_FRAME_HEIGHT,720)
                    ok, frame = camera.read()
                    if not ok:
                        camera.release(); camera = None
                        retry_at = time.monotonic() + 2
                        raise RuntimeError("camera unavailable; no map is being sent")
                    with self.lock: mask = self.vision.process(frame)
                self.sequence += 1
                packet = encode(mask, self.session, self.sequence, int(time.monotonic()*1000), cfg["calibration_id"])
                self.sock.sendto(packet, self.target)
                with self.lock:
                    self.metrics.update(error="", frames=self.sequence, processing_ms=round((time.monotonic()-start)*1000,2), camera_ready=cfg["source"]=="camera")
            except (RuntimeError, cv2.error, OSError, ValueError) as exc:
                with self.lock: self.metrics.update(error=str(exc), camera_ready=False)
            for _ in range(32):
                try: data, address = self.sock.recvfrom(16384)
                except BlockingIOError: break
                try:
                    game = json.loads(data)
                    if address == self.target and game.get("session") == self.session:
                        with self.lock: self.metrics.update(game=game, game_at=time.monotonic())
                except (ValueError, AttributeError): pass
            self.stop.wait(max(0, 1/cfg["fps"]-(time.monotonic()-start)))
        if camera is not None: camera.release()

    def close(self):
        self.stop.set()
        self.thread.join(timeout=3)
        self.sock.close()

class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

class Handler(BaseHTTPRequestHandler):
    server_version = "ShadowPlay/0.5"
    def log_message(self, *args): pass
    def answer(self, code, data):
        body = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try: self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError): pass
    def handle_request(self, method):
        e = self.server.engine
        try:
            if self.headers.get("Origin"):
                self.answer(403, {"error":"browser origins are not accepted"}); return
            data = None
            if method in ("PUT", "POST"):
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65536: raise ValueError("body size must be 1..65536")
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict): raise ValueError("JSON object required")
            path = self.path
            if method == "GET" and path == "/api/v1/status":
                self.answer(200,e.status()); return
            with e.lock:
                if path == "/api/v1/scene" and method == "GET": result = dict(objects=e.objects, revision=e.revision)
                elif path == "/api/v1/objects" and method == "PUT":
                    if set(data) != {"objects"}: raise ValueError("objects field required")
                    if e.config["source"] != "mock": self.answer(409,{"error":"objects are only editable in mock mode"}); return
                    e.objects = validate_objects(data["objects"]); e.revision += 1
                    result = dict(objects=e.objects, revision=e.revision)
                elif path == "/api/v1/config" and method in ("GET","PUT"):
                    if method == "PUT":
                        e.config = validate_config(e.config,data); e.revision += 1; e.vision_revision += 1
                    result = dict(e.config)
                elif path == "/api/v1/calibration" and method in ("GET","PUT"):
                    if method == "PUT":
                        if set(data) != {"corners"}: raise ValueError("corners field required")
                        e.corners = validate_corners(data["corners"]); e.revision += 1; e.vision_revision += 1
                    result = dict(corners=e.corners)
                elif path == "/api/v1/background" and method == "POST":
                    if data: raise ValueError("body must be {}")
                    if e.config["source"] != "camera" or not e.metrics["camera_ready"] or e.vision is None or e.vision.last_gray is None:
                        self.answer(409,{"error":"no camera frame available"}); return
                    e.vision.sample_background(); result = dict(captured=True)
                else: self.answer(404,{"error":"unknown route or method"}); return
                self.answer(200, result)
        except (ValueError, TypeError, KeyError) as exc: self.answer(400, {"error":str(exc)})
    def do_GET(self): self.handle_request("GET")
    def do_PUT(self): self.handle_request("PUT")
    def do_POST(self): self.handle_request("POST")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", choices=("mock","camera"), default="mock")
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--grid", type=int, choices=(128,256,512), default=256)
    p.add_argument("--http-port", type=int, default=8787)
    p.add_argument("--udp-port", type=int, default=7001)
    p.add_argument("--calibration", type=int, default=1)
    args = p.parse_args()
    engine = Engine(dict(source=args.source, camera=args.camera, grid=[args.grid,args.grid*9//16], calibration_id=args.calibration), args.udp_port)
    server = Server(("127.0.0.1",args.http_port),Handler)
    server.engine = engine
    engine.thread.start()
    print(f"SHADOWPLAY_BACKEND http://127.0.0.1:{args.http_port} source={args.source}", flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close(); engine.close()

if __name__ == "__main__": main()
