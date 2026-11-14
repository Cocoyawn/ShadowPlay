import cv2
import pytest

from shadow_detector import camera


class FakeCapture:
    def __init__(self, index: int, backend: int, opened: bool = True) -> None:
        self.index = index
        self.backend = backend
        self.opened = opened
        self.released = False

    def isOpened(self) -> bool:
        return self.opened

    def read(self):
        return self.opened, object() if self.opened else None

    def release(self) -> None:
        self.released = True


def test_auto_prefers_external_even_when_built_in_is_index_zero(monkeypatch) -> None:
    devices = [
        camera.CameraDevice(0, "Integrated Camera", "internal"),
        camera.CameraDevice(1, "USB Camera", "external"),
    ]
    opened = []
    monkeypatch.setattr(camera, "list_camera_devices", lambda _keywords: devices)

    def make_capture(index, backend):
        opened.append(index)
        return FakeCapture(index, backend)

    monkeypatch.setattr(camera.cv2, "VideoCapture", make_capture)
    capture = camera.open_source("auto")

    assert opened == [1]
    assert capture.backend == cv2.CAP_DSHOW


def test_auto_falls_back_to_integrated_only_when_no_external(monkeypatch) -> None:
    devices = [camera.CameraDevice(0, "Integrated Camera", "internal")]
    monkeypatch.setattr(camera, "list_camera_devices", lambda _keywords: devices)
    monkeypatch.setattr(camera.cv2, "VideoCapture", lambda index, backend: FakeCapture(index, backend))

    assert camera.open_source("auto").index == 0


def test_named_external_beats_an_unclassified_camera(monkeypatch) -> None:
    devices = [
        camera.CameraDevice(0, "Camera", "unknown"),
        camera.CameraDevice(1, "USB Camera", "external"),
    ]
    monkeypatch.setattr(camera, "list_camera_devices", lambda _keywords: devices)
    monkeypatch.setattr(camera.cv2, "VideoCapture", lambda index, backend: FakeCapture(index, backend))

    assert camera.open_source("auto").index == 1


def test_busy_external_does_not_silently_use_built_in(monkeypatch) -> None:
    devices = [
        camera.CameraDevice(0, "Integrated Camera", "internal"),
        camera.CameraDevice(1, "USB Camera", "external"),
    ]
    opened = []
    monkeypatch.setattr(camera, "list_camera_devices", lambda _keywords: devices)

    def make_capture(index, backend):
        opened.append(index)
        return FakeCapture(index, backend, opened=False)

    monkeypatch.setattr(camera.cv2, "VideoCapture", make_capture)
    with pytest.raises(RuntimeError, match="USB Camera"):
        camera.open_source("auto")
    assert opened == [1]


def test_internal_usb_name_is_not_classified_as_external() -> None:
    assert camera.classify_camera("USB Integrated Camera") == "internal"
