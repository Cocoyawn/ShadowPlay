"""Direct, loopback SPB3 occupancy output for the ShadowPlay Godot receiver."""
from __future__ import annotations

import json
import secrets
import socket
import struct
import time

import cv2
import numpy as np

from .core import ShadowObservation

HEADER = struct.Struct("<4sBBHIIIHHII")
GRIDS = {(128, 72), (256, 144), (512, 288)}


def occupancy_grid(mask: np.ndarray, width: int, height: int) -> np.ndarray:
    """Resample the binary mask itself: contour simplification never fills holes."""
    if (width, height) not in GRIDS:
        raise ValueError("unsupported Godot grid")
    mask = np.asarray(mask)
    if mask.ndim != 2 or not mask.size or min(mask.shape) < 2:
        raise ValueError("shadow mask must be a nonempty 2-D image")
    if not np.isin(mask, (0, 1, 255)).all():
        raise ValueError("shadow mask must contain only 0/1 or 0/255")
    binary = (mask != 0).astype(np.uint8) * 255
    if binary.shape != (height, width):
        binary = cv2.resize(binary, (width, height), interpolation=cv2.INTER_AREA)
    return (binary >= 128).astype(np.uint8)


class GodotPublisher:
    def __init__(self, port: int = 7001, grid: int = 256,
                 calibration_id: int = 1, fps: float = 20,
                 temporal_alpha: float = 0.45, temporal_threshold: float = 0.5) -> None:
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Godot port must be in 1..65535")
        self.width, self.height = grid, grid * 9 // 16
        if (self.width, self.height) not in GRIDS:
            raise ValueError("Godot grid width must be 128, 256 or 512")
        if type(calibration_id) is not int or not 1 <= calibration_id <= 0xffffffff:
            raise ValueError("calibration ID must be in 1..4294967295")
        if not 1 <= fps <= 30:
            raise ValueError("Godot output fps must be in 1..30")
        if not 0.0 < temporal_alpha <= 1.0:
            raise ValueError("grid temporal alpha must be in (0, 1]")
        if not 0.0 < temporal_threshold < 1.0:
            raise ValueError("grid temporal threshold must be in (0, 1)")
        self.address = ("127.0.0.1", port)
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # macOS defaults can be smaller than the 18,464-byte 512x288 packet.
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 256 * 1024)
        self.socket.bind(("127.0.0.1", 0))
        self.socket.setblocking(False)
        self.session = secrets.randbits(32)
        self.sequence = 0
        self.calibration_id = calibration_id
        self.period = 1.0 / fps
        self.temporal_alpha = temporal_alpha
        self.temporal_threshold = temporal_threshold
        self.grid_confidence: np.ndarray | None = None
        self.last_sent = -float("inf")
        self.last_status = -float("inf")
        self.status: dict = {}
        self.last_cells: np.ndarray | None = None
        self.solid_cells = 0

    def publish(self, observation: ShadowObservation, capture_ms: int | None = None) -> int | None:
        now = time.monotonic()
        self.poll_status()
        if now - self.last_sent < self.period:
            return None
        cells = occupancy_grid(observation.mask, self.width, self.height)
        current = cells.astype(np.float32)
        if self.grid_confidence is None or self.grid_confidence.shape != current.shape:
            self.grid_confidence = current
        else:
            alpha = self.temporal_alpha
            self.grid_confidence = alpha * current + (1.0 - alpha) * self.grid_confidence
        cells = (self.grid_confidence >= self.temporal_threshold).astype(np.uint8)
        payload = np.packbits(cells.reshape(-1), bitorder="big").tobytes()
        if self.sequence >= 0xffffffff:
            raise OverflowError("restart detector to create a new session")
        sequence = self.sequence + 1
        timestamp = int(now * 1000) if capture_ms is None else int(capture_ms)
        header = HEADER.pack(b"SPB3", 3, 0, HEADER.size, self.session, sequence,
                             timestamp & 0xffffffff, self.width, self.height,
                             self.calibration_id, len(payload))
        self.socket.sendto(header + payload, self.address)
        self.last_cells = cells
        self.solid_cells = int(np.count_nonzero(cells))
        self.sequence = sequence
        self.last_sent = now
        return sequence

    def poll_status(self) -> dict:
        for _ in range(64):
            try:
                data, address = self.socket.recvfrom(32768)
            except BlockingIOError:
                break
            except ConnectionResetError:
                # Windows reports ICMP port-unreachable replies for UDP as WSAECONNRESET.
                # Godot may not yet be listening (or may have just restarted); keep detecting.
                continue
            try:
                report = json.loads(data)
            except (ValueError, UnicodeError):
                continue
            if address == self.address and isinstance(report, dict) and report.get("session") == self.session:
                self.status = report
                self.last_status = time.monotonic()
        return self.status

    def close(self) -> None:
        self.socket.close()
