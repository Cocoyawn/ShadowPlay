import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from shadow_detector import PerspectiveMapper
from shadow_detector.camera import DEFAULT_CAMERA_HEIGHT, DEFAULT_CAMERA_WIDTH
from shadow_detector.geometry import DEFAULT_OUTPUT_SIZE


def test_default_config_requests_higher_capture_and_rectification_resolution() -> None:
    config_path = Path(__file__).resolve().parents[1] / "config.example.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))

    assert (config["camera"]["width"], config["camera"]["height"]) == (
        DEFAULT_CAMERA_WIDTH, DEFAULT_CAMERA_HEIGHT,
    ) == (1920, 1080)
    assert (config["screen"]["output_width"], config["screen"]["output_height"]) == (
        DEFAULT_OUTPUT_SIZE
    ) == (960, 540)
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    assert PerspectiveMapper(None, DEFAULT_OUTPUT_SIZE).apply(frame).shape == (540, 960, 3)


def test_trapezoid_is_rectified_into_game_coordinates() -> None:
    frame = np.zeros((100, 140, 3), dtype=np.uint8)
    corners = [[0.20, 0.10], [0.80, 0.18], [0.92, 0.88], [0.08, 0.90]]
    camera_points = np.asarray(corners, dtype=np.float32)
    camera_points[:, 0] *= frame.shape[1] - 1
    camera_points[:, 1] *= frame.shape[0] - 1
    cv2.fillConvexPoly(frame, np.rint(camera_points).astype(np.int32), (255, 255, 255))

    rectified = PerspectiveMapper(corners, (80, 60)).apply(frame)

    assert rectified.shape == (60, 80, 3)
    assert np.min(rectified[5:-5, 5:-5]) > 240


def test_changing_corners_rebuilds_transform_at_same_camera_resolution() -> None:
    frame = np.zeros((80, 100, 3), dtype=np.uint8)
    frame[:, :40] = 255
    mapper = PerspectiveMapper(None, (50, 40))
    full_frame = mapper.apply(frame)
    mapper.set_corners([[0.0, 0.0], [0.35, 0.0], [0.35, 1.0], [0.0, 1.0]])
    selected_region = mapper.apply(frame)

    assert full_frame[20, 40, 0] == 0
    assert selected_region[20, 40, 0] == 255


def test_rejects_crossed_region() -> None:
    with pytest.raises(ValueError, match="convex quadrilateral"):
        PerspectiveMapper([[0.1, 0.1], [0.9, 0.9], [0.9, 0.1], [0.1, 0.9]], (80, 60))
