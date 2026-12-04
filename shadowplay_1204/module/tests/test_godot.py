import json
import socket
from types import SimpleNamespace

import numpy as np
import pytest

from shadow_detector import camera
from shadow_detector.godot import HEADER, GodotPublisher, occupancy_grid
import shadow_detector.godot as transport
import run_shadow_detector


@pytest.mark.parametrize("width", [128, 256, 512])
def test_wire_roundtrip_orientation_holes_and_status(width):
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("127.0.0.1", 0))
    server.settimeout(1)
    publisher = GodotPublisher(server.getsockname()[1], width)
    try:
        height = width * 9 // 16
        mask = np.zeros((height, width), np.uint8)
        mask[0, 0] = mask[1, 7] = mask[-1, -1] = 255
        mask[20:40, 30:60] = 255
        mask[25:35, 40:50] = 0
        assert publisher.publish(SimpleNamespace(mask=mask), capture_ms=2**32 + 123) == 1
        packet, address = server.recvfrom(65535)
        header = HEADER.unpack(packet[:32])
        assert header == (b"SPB3", 3, 0, 32, publisher.session, 1, 123, width, height, 1, width * height // 8)
        decoded = np.unpackbits(np.frombuffer(packet[32:], np.uint8), bitorder="big").reshape(height, width)
        np.testing.assert_array_equal(decoded, mask != 0)
        server.sendto(json.dumps({"session": publisher.session, "applied_sequence": 1}).encode(), address)
        # Wait until the response arrives without making the production socket blocking.
        import select
        assert select.select([publisher.socket], [], [], 1)[0]
        assert publisher.poll_status()["applied_sequence"] == 1
    finally:
        publisher.close()
        server.close()


def test_rate_limit_never_replays_cached_map(monkeypatch):
    now = [10.0]
    monkeypatch.setattr(transport.time, "monotonic", lambda: now[0])
    publisher = GodotPublisher()
    try:
        observation = SimpleNamespace(mask=np.zeros((72, 128), np.uint8))
        assert publisher.publish(observation) == 1
        now[0] += 0.01
        assert publisher.publish(observation) is None
        now[0] += 0.06
        assert publisher.publish(observation) == 2
        now[0] += 5
        publisher.poll_status()
        assert publisher.sequence == 2
    finally:
        publisher.close()


def test_resize_preserves_a_large_hole_and_binary_input():
    mask = np.zeros((360, 640), np.uint8)
    mask[50:300, 100:550] = 1
    mask[100:250, 200:450] = 0
    result = occupancy_grid(mask, 256, 144)
    assert result[30, 50] == 1
    assert result[70, 130] == 0
    assert result[0, 0] == 0
    with pytest.raises(ValueError):
        occupancy_grid(np.full((72, 128), 99), 128, 72)


@pytest.mark.parametrize("platform,backend", [("darwin", camera.cv2.CAP_AVFOUNDATION), ("linux", camera.cv2.CAP_ANY)])
def test_camera_index_on_non_windows(monkeypatch, platform, backend):
    monkeypatch.setattr(camera.sys, "platform", platform)
    monkeypatch.setattr(camera.macos_camera, "authorization_status", lambda: 3)
    capture = SimpleNamespace(isOpened=lambda: True, read=lambda: (True, np.zeros((2, 2, 3))), release=lambda: None)
    calls = []
    monkeypatch.setattr(camera.cv2, "VideoCapture", lambda *args: calls.append(args) or capture)
    assert camera.open_source("2") is capture
    assert calls == [(2, backend)]


def test_camera_released_when_initial_calibration_fails(monkeypatch, tmp_path):
    released = []
    capture = SimpleNamespace(set=lambda *_: True, release=lambda: released.append(True))
    monkeypatch.setattr(run_shadow_detector, "open_source", lambda *a, **kw: capture)
    def fail(*_):
        raise ValueError("no calibration frames")
    monkeypatch.setattr(run_shadow_detector, "collect_background", fail)
    monkeypatch.setattr("sys.argv", ["detector", "--godot", "--headless", "--background", str(tmp_path / "bg.png")])
    with pytest.raises(ValueError, match="no calibration frames"):
        run_shadow_detector.main()
    assert released == [True]
