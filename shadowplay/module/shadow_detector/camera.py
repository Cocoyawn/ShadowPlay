"""Consistent camera selection for calibration and live detection on Windows."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import cv2

from . import macos_camera


DEFAULT_INTERNAL_KEYWORDS = ("integrated", "built-in", "builtin", "internal", "内置", "集成")
EXTERNAL_KEYWORDS = ("external", "usb", "uvc", "logitech", "razer", "elgato")
VIRTUAL_KEYWORDS = ("virtual", "obs camera", "manycam", "snap camera")
DEFAULT_CAMERA_WIDTH = 1280
DEFAULT_CAMERA_HEIGHT = 720


@dataclass(frozen=True, slots=True)
class CameraDevice:
    index: int
    name: str
    kind: str


def classify_camera(name: str, internal_keywords: tuple[str, ...] = DEFAULT_INTERNAL_KEYWORDS) -> str:
    label = name.casefold()
    if any(word.casefold() in label for word in VIRTUAL_KEYWORDS):
        return "virtual"
    if any(word.casefold() in label for word in internal_keywords):
        return "internal"
    if any(word.casefold() in label for word in EXTERNAL_KEYWORDS):
        return "external"
    return "unknown"


def list_camera_devices(internal_keywords: tuple[str, ...] = DEFAULT_INTERNAL_KEYWORDS) -> list[CameraDevice]:
    """DirectShow names and indices use the same Windows backend as VideoCapture."""
    if sys.platform != "win32":
        raise RuntimeError("Automatic camera discovery currently requires Windows; use --source")
    try:
        from pygrabber.dshow_graph import FilterGraph

        names = FilterGraph().get_input_devices()
    except Exception as exc:
        raise RuntimeError(
            "Could not enumerate cameras. Install requirements or specify --source manually."
        ) from exc
    return [
        CameraDevice(index, name, classify_camera(name, internal_keywords))
        for index, name in enumerate(names)
    ]


def _display_kind(device: CameraDevice, preferred_name: str) -> str:
    if preferred_name and preferred_name.casefold() in device.name.casefold():
        return "preferred"
    return device.kind


def print_camera_devices(
    internal_keywords: tuple[str, ...] = DEFAULT_INTERNAL_KEYWORDS,
    preferred_name: str = "",
) -> None:
    devices = list_camera_devices(internal_keywords)
    if not devices:
        print("No DirectShow camera devices found.")
        return
    for device in devices:
        print(f"{device.index}: {device.name} [{_display_kind(device, preferred_name)}]")


def _open_camera(device: CameraDevice, preferred_name: str = "") -> cv2.VideoCapture | None:
    capture = cv2.VideoCapture(device.index, cv2.CAP_DSHOW)
    if capture.isOpened():
        ok, _ = capture.read()
        if ok:
            print(f"Selected camera {device.index}: {device.name} [{_display_kind(device, preferred_name)}]")
            return capture
    capture.release()
    return None


def _open_named_camera(
    name: str,
    internal_keywords: tuple[str, ...],
) -> cv2.VideoCapture:
    devices = list_camera_devices(internal_keywords)
    matches = [device for device in devices if device.name.casefold() == name.casefold()]
    if not matches:
        matches = [device for device in devices if name.casefold() in device.name.casefold()]
    if len(matches) != 1:
        available = ", ".join(f"{device.index}: {device.name}" for device in devices)
        raise RuntimeError(
            f"Camera name {name!r} matched {len(matches)} devices; use an index. Available: {available}"
        )
    capture = _open_camera(matches[0], name)
    if capture is None:
        raise RuntimeError(f"Camera {matches[0].name!r} was found but could not deliver a frame")
    return capture


def open_source(
    value: str,
    *,
    preferred_name: str = "",
    internal_keywords: tuple[str, ...] = DEFAULT_INTERNAL_KEYWORDS,
) -> cv2.VideoCapture:
    """Open an external camera first, or a specific device/video source."""
    value = str(value).strip()
    if value.casefold() == "auto":
        devices = list_camera_devices(internal_keywords)
        physical = [device for device in devices if device.kind != "virtual"]
        if not physical:
            raise RuntimeError("No physical camera found; check the connection or use --source")

        preferred = [
            device for device in physical
            if preferred_name and preferred_name.casefold() in device.name.casefold()
        ]
        if len(preferred) > 1:
            raise RuntimeError("Preferred camera name matches multiple devices; use --source INDEX")
        external = [device for device in physical if device.kind == "external"]
        unknown = sorted(
            (device for device in physical if device.kind == "unknown"),
            key=lambda device: device.index,
            reverse=True,
        )
        candidates = preferred + [
            device for device in external + unknown if device not in preferred
        ]
        if not candidates:
            candidates = [device for device in physical if device.kind == "internal"]
        # Once an external candidate is present, do not silently switch to the
        # built-in camera if it is busy or cannot supply frames.
        for device in candidates:
            capture = _open_camera(device, preferred_name)
            if capture is not None:
                return capture
        listed = ", ".join(f"{device.index}: {device.name}" for device in candidates)
        raise RuntimeError(f"Found camera(s) {listed}, but none could deliver a frame")

    if value.isdecimal():
        index = int(value)
        if sys.platform != "win32":
            backend = cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY
            if sys.platform == "darwin":
                status = macos_camera.authorization_status()
                if status in (macos_camera.DENIED, macos_camera.RESTRICTED):
                    raise macos_camera.permission_error(status)
            capture = cv2.VideoCapture(index, backend)
            if sys.platform == "darwin" and status == macos_camera.NOT_DETERMINED and not capture.isOpened():
                capture.release()
                status = macos_camera.wait_for_authorization()
                if status != macos_camera.AUTHORIZED:
                    raise macos_camera.permission_error(status)
                capture = cv2.VideoCapture(index, backend)
            if capture.isOpened():
                return capture
            capture.release()
            raise RuntimeError(f"Cannot open camera index {index}")
        devices = list_camera_devices(internal_keywords)
        device = next((device for device in devices if device.index == index), None)
        if device is None:
            raise RuntimeError(f"Camera index {index} not found; use --list-cameras")
        capture = _open_camera(device, preferred_name)
        if capture is None:
            raise RuntimeError(f"Camera {index}: {device.name} could not deliver a frame")
        return capture

    if Path(value).is_file() or value.lower().startswith(("rtsp://", "http://", "https://")):
        capture = cv2.VideoCapture(value)
        if not capture.isOpened():
            raise RuntimeError(f"Cannot open video source: {value}")
        print(f"Selected video source: {value}")
        return capture

    return _open_named_camera(value, internal_keywords)
