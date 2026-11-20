from __future__ import annotations

import argparse
import json
import time
import tempfile
from collections import deque
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from shadow_detector import DetectorConfig, PerspectiveMapper, ShadowDetector
from shadow_detector.checkerboard import project_and_calibrate
from shadow_detector.camera import (
    DEFAULT_CAMERA_HEIGHT,
    DEFAULT_CAMERA_WIDTH,
    open_source,
    print_camera_devices,
)
from shadow_detector.geometry import DEFAULT_OUTPUT_SIZE
from shadow_detector.protocol import UdpPublisher
from shadow_detector.godot import GodotPublisher


REGION_WINDOW = "Select recognition region"
CONTROLS_WINDOW = "Shadow controls"


def load_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"config file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def select_region(
    capture: cv2.VideoCapture,
    mirror: bool,
    previous_corners: list[list[float]] | None,
) -> list[list[float]] | None:
    """Choose camera-image corners while detection and UDP output are paused."""
    selected: list[tuple[int, int]] = []
    dimensions: tuple[int, int] | None = None
    scale = 1.0
    message = "Click four corners in order: TL, TR, BR, BL"

    def on_mouse(event: int, x: int, y: int, _flags: int, _param: object) -> None:
        if event != cv2.EVENT_LBUTTONDOWN or len(selected) >= 4 or dimensions is None:
            return
        width, height = dimensions
        px = min(width - 1, max(0, round(x / scale)))
        py = min(height - 1, max(0, round(y / scale)))
        selected.append((px, py))

    cv2.namedWindow(REGION_WINDOW, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(REGION_WINDOW, on_mouse)
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                return None
            if mirror:
                frame = cv2.flip(frame, 1)
            height, width = frame.shape[:2]
            dimensions = (width, height)
            scale = min(1.0, 960.0 / width, 720.0 / height)
            preview = cv2.resize(frame, (round(width * scale), round(height * scale)))

            if previous_corners:
                old = np.asarray(previous_corners, dtype=np.float32)
                if float(np.min(old)) >= 0 and float(np.max(old)) <= 1:
                    old[:, 0] *= width - 1
                    old[:, 1] *= height - 1
                old = np.rint(old * scale).astype(np.int32)
                cv2.polylines(preview, [old], True, (0, 180, 0), 2, cv2.LINE_AA)

            for index, point in enumerate(selected):
                display_point = (round(point[0] * scale), round(point[1] * scale))
                cv2.circle(preview, display_point, 5, (0, 255, 255), -1)
                cv2.putText(
                    preview, str(index + 1), (display_point[0] + 8, display_point[1] - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2,
                )
            if len(selected) > 1:
                points = np.rint(np.asarray(selected, dtype=np.float32) * scale).astype(np.int32)
                cv2.polylines(preview, [points], len(selected) == 4, (0, 255, 255), 2, cv2.LINE_AA)

            cv2.putText(preview, message, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3)
            cv2.putText(preview, message, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
            controls = "S save | R restart | F full frame | Backspace undo | Esc cancel"
            cv2.putText(preview, controls, (12, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3)
            cv2.putText(preview, controls, (12, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
            cv2.imshow(REGION_WINDOW, preview)

            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                return None
            if key == ord("r"):
                selected.clear()
                message = "Click four corners in order: TL, TR, BR, BL"
            if key == ord("f"):
                selected[:] = [(0, 0), (width - 1, 0), (width - 1, height - 1), (0, height - 1)]
                message = "Full frame selected; press S to save"
            if key in (8, 127) and selected:
                selected.pop()
            if key == ord("s") and len(selected) == 4:
                normalized = [
                    [round(x / (width - 1), 6), round(y / (height - 1), 6)]
                    for x, y in selected
                ]
                try:
                    # Only validates the selected corners; output size is irrelevant here.
                    PerspectiveMapper(normalized, DEFAULT_OUTPUT_SIZE)
                except ValueError:
                    message = "Invalid quadrilateral; press R and select again"
                    continue
                if cv2.contourArea(np.asarray(selected, dtype=np.float32)) < width * height * 0.01:
                    message = "Region too small; press R and select again"
                    continue
                return normalized
    finally:
        cv2.destroyWindow(REGION_WINDOW)


def calibration_key(method: str) -> str:
    return "checkerboard_corners" if method == "checkerboard" else "corners"


def calibrate_region(method, capture, mirror, config, config_path):
    key = calibration_key(method)
    if method == "checkerboard":
        corners = project_and_calibrate(capture, mirror)
    else:
        corners = select_region(capture, mirror, config.get("screen", {}).get(key))
    if corners is None:
        return None
    updated = {**config, "screen": {**config.get("screen", {}), key: corners}}
    temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=config_path.parent, delete=False)
    temp_path = Path(temp.name)
    try:
        with temp:
            json.dump(updated, temp, ensure_ascii=False, indent=2)
            temp.write("\n")
        temp_path.replace(config_path)
    finally:
        temp_path.unlink(missing_ok=True)
    config.update(updated)
    print(f"Saved {method} calibration to {config_path}.")
    return corners


def collect_background(
    capture: cv2.VideoCapture,
    mapper: PerspectiveMapper,
    count: int,
    mirror: bool,
) -> list[np.ndarray]:
    frames: list[np.ndarray] = []
    while len(frames) < count:
        ok, frame = capture.read()
        if not ok:
            break
        if mirror:
            frame = cv2.flip(frame, 1)
        frames.append(mapper.apply(frame))
        preview = frames[-1].copy()
        cv2.putText(
            preview,
            f"CALIBRATING {len(frames)}/{count} - keep screen clear",
            (24, 42),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 0, 255),
            2,
            cv2.LINE_AA,
        )
        cv2.imshow("Shadow detector", preview)
        cv2.waitKey(1)
    return frames


def draw_overlay(frame: np.ndarray, observation: Any, fps: float, config: DetectorConfig) -> np.ndarray:
    overlay = frame.copy()
    shade = np.zeros_like(frame)
    shade[:, :, 1] = observation.mask
    overlay = cv2.addWeighted(overlay, 1.0, shade, 0.28, 0.0)
    cv2.drawContours(overlay, observation.polygons, -1, (0, 255, 255), 2, cv2.LINE_AA)
    for object_holes in observation.holes:
        if object_holes:
            cv2.drawContours(overlay, object_holes, -1, (255, 180, 0), 2, cv2.LINE_AA)
    for index, contour in enumerate(observation.contours):
        moments = cv2.moments(contour)
        if moments["m00"]:
            cx = int(moments["m10"] / moments["m00"])
            cy = int(moments["m01"] / moments["m00"])
            cv2.circle(overlay, (cx, cy), 5, (255, 80, 40), -1)
            cv2.putText(overlay, str(index), (cx + 8, cy - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 80, 40), 2)
    cv2.putText(
        overlay,
        f"{fps:5.1f} FPS | {config.algorithm} | shadows: {len(observation.contours)}",
        (16, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        overlay,
        f"Brightness < {config.brightness_threshold} | min width {config.minimum_width_px}px | R region | C background | Q quit",
        (16, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2, cv2.LINE_AA,
    )
    return overlay


def main() -> None:
    parser = argparse.ArgumentParser(description="Real-time projected-shadow contour detector")
    parser.add_argument("--calibration-method", choices=("four-corner", "checkerboard"),
                        default="four-corner", help="screen geometry method (R to repeat)")
    parser.add_argument("--config", default="config.json", help="JSON configuration path")
    parser.add_argument("--source", help="auto, camera index/name, or video path; overrides config")
    parser.add_argument("--list-cameras", action="store_true", help="show camera names and indices, then exit")
    parser.add_argument("--background", default="background.png", help="saved clean background")
    parser.add_argument("--recalibrate", action="store_true", help="ignore saved background")
    parser.add_argument("--no-udp", action="store_true", help="disable UDP contour output")
    parser.add_argument("--godot", action="store_true", help="publish SPB3 occupancy to the Godot game")
    parser.add_argument("--grid", type=int, choices=(128, 256, 512), default=256, help="Godot occupancy grid width")
    parser.add_argument("--godot-port", type=int, default=7001, help="Godot UDP receiver port")
    parser.add_argument("--calibration-id", type=int, default=1, help="Godot calibration ID")
    parser.add_argument(
        "--algorithm", choices=("brightness", "relative", "edge", "model"),
        help="shadow segmentation algorithm; overrides detector.algorithm",
    )
    parser.add_argument("--model-path", help="compatible single-channel shadow ONNX model path")
    parser.add_argument("--brightness-threshold", type=int, help="initial absolute brightness cutoff, 0..255")
    parser.add_argument("--min-width", type=int, help="initial minimum shadow width in rectified pixels")
    args = parser.parse_args()

    config_path = Path(args.config)
    read_path = config_path
    if not read_path.exists() and read_path.name == "config.json":
        read_path = Path("config.example.json")
    config = load_config(read_path)
    camera_cfg = config.get("camera", {})
    screen_cfg = config.get("screen", {})
    output_cfg = config.get("output", {})
    detector_config = DetectorConfig.from_dict(config.get("detector"))
    if args.algorithm is not None:
        detector_config.algorithm = args.algorithm
    if args.model_path is not None:
        detector_config.model_path = args.model_path
    if args.brightness_threshold is not None:
        detector_config.brightness_threshold = args.brightness_threshold
    if args.min_width is not None:
        detector_config.minimum_width_px = args.min_width

    internal_keywords = tuple(camera_cfg.get("internal_name_keywords", ("integrated", "built-in", "builtin", "internal", "内置", "集成")))
    if args.list_cameras:
        print_camera_devices(internal_keywords, str(camera_cfg.get("preferred_name", "")))
        return
    try:
        detector = ShadowDetector(detector_config)
    except (ValueError, FileNotFoundError) as exc:
        parser.error(str(exc))
    source = args.source if args.source is not None else str(camera_cfg.get("source", "auto"))
    capture = open_source(
        source,
        preferred_name=str(camera_cfg.get("preferred_name", "")),
        internal_keywords=internal_keywords,
    )
    requested_width = int(camera_cfg.get("width", DEFAULT_CAMERA_WIDTH))
    requested_height = int(camera_cfg.get("height", DEFAULT_CAMERA_HEIGHT))
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, requested_width)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, requested_height)
    capture.set(cv2.CAP_PROP_FPS, int(camera_cfg.get("fps", 60)))
    # A one-frame camera buffer reduces interaction latency when supported.
    capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    ok, sample_frame = capture.read()
    if not ok:
        capture.release()
        raise RuntimeError("Camera/source stopped delivering frames after resolution setup")
    actual_height, actual_width = sample_frame.shape[:2]
    print(f"Capture resolution: {actual_width}x{actual_height} (requested {requested_width}x{requested_height})")
    if actual_width < requested_width or actual_height < requested_height:
        print("Warning: source resolution is below the requested size; rectification may upscale the image without adding detail.")

    mirror = bool(output_cfg.get("mirror", False))
    method = args.calibration_method
    corners = screen_cfg.get(calibration_key(method))
    if method == "checkerboard" and corners is None:
        try:
            corners = calibrate_region(method, capture, mirror, config, config_path)
        except Exception:
            capture.release()
            raise
        if corners is None:
            capture.release()
            print("No checkerboard mapping available. Calibration ended.")
            return
    mapper = PerspectiveMapper(
        corners,
        (
            int(screen_cfg.get("output_width", DEFAULT_OUTPUT_SIZE[0])),
            int(screen_cfg.get("output_height", DEFAULT_OUTPUT_SIZE[1])),
        ),
    )
    background_path = Path(args.background)
    if method == "checkerboard":
        background_path = background_path.with_stem(background_path.stem + ".checkerboard")

    needs_background = method == "checkerboard" or args.recalibrate or not background_path.exists()
    if not needs_background:
        detector.load_background(str(background_path))
        if detector.background.shape[:2] != (mapper.output_size[1], mapper.output_size[0]):
            print("Saved background size differs from the recognition resolution; capturing a new background.")
            needs_background = True
    if needs_background:
        print("Clear the projection surface. Capturing background in 2 seconds...")
        time.sleep(2.0)
        frames = collect_background(capture, mapper, 25, mirror)
        detector.calibrate(frames)
        detector.save_background(str(background_path))

    use_udp = bool(output_cfg.get("send_udp", True)) and not args.no_udp
    if args.godot:
        publisher = GodotPublisher(
            args.godot_port, args.grid, args.calibration_id,
            temporal_alpha=float(output_cfg.get("godot_grid_temporal_alpha", 0.45)),
            temporal_threshold=float(output_cfg.get("godot_grid_temporal_threshold", 0.5)),
        )
    else:
        publisher = UdpPublisher(
            str(output_cfg.get("udp_host", "127.0.0.1")), int(output_cfg.get("udp_port", 8765))
        ) if use_udp else None

    cv2.namedWindow(CONTROLS_WINDOW, cv2.WINDOW_AUTOSIZE)
    width_limit = max(80, min(mapper.output_size) // 2, detector_config.minimum_width_px)
    cv2.createTrackbar(
        "Brightness below", CONTROLS_WINDOW, detector_config.brightness_threshold, 255, lambda _value: None,
    )
    cv2.createTrackbar(
        "Min width px", CONTROLS_WINDOW, detector_config.minimum_width_px, width_limit, lambda _value: None,
    )

    durations: deque[float] = deque(maxlen=30)
    previous = time.perf_counter()
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if mirror:
                frame = cv2.flip(frame, 1)
            rectified = mapper.apply(frame)
            detector.set_runtime_thresholds(
                cv2.getTrackbarPos("Brightness below", CONTROLS_WINDOW),
                cv2.getTrackbarPos("Min width px", CONTROLS_WINDOW),
            )
            observation = detector.detect(rectified)
            if publisher:
                publisher.publish(observation)

            now = time.perf_counter()
            durations.append(max(now - previous, 1e-6))
            previous = now
            fps = len(durations) / sum(durations)

            cv2.imshow("Shadow detector", draw_overlay(rectified, observation, fps, detector_config))
            cv2.imshow("Shadow mask", observation.mask)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("c"):
                frames = collect_background(capture, mapper, 25, mirror)
                detector.calibrate(frames)
                detector.save_background(str(background_path))
            if key == ord("r"):
                corners = calibrate_region(method, capture, mirror, config, config_path)
                if corners is not None:
                    mapper.set_corners(corners)
                    print("Clear the projection surface. Capturing a new background in 2 seconds...")
                    time.sleep(2.0)
                    frames = collect_background(capture, mapper, 25, mirror)
                    detector.calibrate(frames)
                    detector.save_background(str(background_path))
                    durations.clear()
                    previous = time.perf_counter()
    finally:
        if publisher:
            publisher.close()
        capture.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

