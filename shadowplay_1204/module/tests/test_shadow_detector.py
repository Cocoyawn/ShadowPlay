import json

import cv2
import numpy as np
import pytest

from shadow_detector import DetectorConfig, ShadowDetector
from shadow_detector.protocol import UdpPublisher


def test_detects_dark_shape_and_normalizes_polygon() -> None:
    background = np.full((240, 320, 3), (210, 210, 210), dtype=np.uint8)
    frame = background.copy()
    cv2.rectangle(frame, (70, 80), (230, 180), (90, 90, 90), thickness=-1)

    detector = ShadowDetector(
        DetectorConfig(minimum_area=500, temporal_alpha=1.0, temporal_threshold=0.5)
    )
    detector.set_background(background)
    observation = detector.detect(frame)

    assert len(observation.contours) == 1
    assert cv2.contourArea(observation.contours[0]) > 14_000
    polygon = observation.normalized_polygons()[0]
    assert all(0.0 <= coordinate <= 1.0 for point in polygon for coordinate in point)


def test_rejects_small_noise() -> None:
    background = np.full((120, 160, 3), 200, dtype=np.uint8)
    frame = background.copy()
    frame[10:15, 10:15] = 30
    detector = ShadowDetector(
        DetectorConfig(minimum_area=100, temporal_alpha=1.0, temporal_threshold=0.5)
    )
    detector.set_background(background)
    assert detector.detect(frame).contours == []


def test_fills_shadow_hole_and_small_opening() -> None:
    background = np.full((180, 240, 3), 210, dtype=np.uint8)
    frame = background.copy()
    cv2.rectangle(frame, (35, 35), (200, 145), (75, 75, 75), thickness=-1)
    # A bright island, connected to the outside by a narrow misclassified slit.
    cv2.circle(frame, (110, 90), 12, (210, 210, 210), thickness=-1)
    cv2.line(frame, (110, 78), (110, 34), (210, 210, 210), thickness=3)

    detector = ShadowDetector(
        DetectorConfig(minimum_area=250, temporal_alpha=1.0, close_kernel=11)
    )
    detector.set_background(background)
    observation = detector.detect(frame)

    assert len(observation.contours) == 1
    assert observation.mask[90, 110] == 255
    assert observation.mask[20, 110] == 0


def test_hole_filling_preserves_border_connected_background() -> None:
    mask = np.zeros((80, 100), dtype=np.uint8)
    cv2.rectangle(mask, (0, 10), (75, 65), 255, thickness=-1)
    cv2.circle(mask, (35, 35), 8, 0, thickness=-1)
    filled = ShadowDetector._fill_enclosed_holes(mask)

    assert filled[35, 35] == 255
    assert filled[35, 90] == 0


def test_signed_distance_boundary_smoothing_reduces_small_stair_steps() -> None:
    mask = np.zeros((110, 190), dtype=np.uint8)
    for row in range(20, 90):
        left = 30 + (2 if row % 4 < 2 else -2)
        mask[row, left:155] = 255

    smoothed = ShadowDetector._smooth_binary_boundary(mask, 5)
    raw_left = np.argmax(mask[25:85] > 0, axis=1)
    smooth_left = np.argmax(smoothed[25:85] > 0, axis=1)

    assert np.mean(np.abs(np.diff(smooth_left))) < np.mean(np.abs(np.diff(raw_left)))
    assert smoothed[55, 90] == 255
    assert smoothed[55, 10] == 0
    assert smoothed[55, 175] == 0


def test_brightness_boundary_smoothing_preserves_excluded_hole() -> None:
    background = np.full((120, 160, 3), 220, dtype=np.uint8)
    frame = background.copy()
    cv2.rectangle(frame, (20, 20), (140, 100), (70, 70, 70), -1)
    exclusion = np.zeros(frame.shape[:2], dtype=np.uint8)
    cv2.rectangle(exclusion, (65, 45), (95, 75), 255, -1)
    detector = ShadowDetector(DetectorConfig(minimum_area=50, temporal_alpha=1.0))
    detector.set_background(background)

    result = detector.detect(frame, exclude_mask=exclusion)

    assert result.mask[60, 30] == 255
    assert result.mask[60, 80] == 0
    assert len(result.holes[0]) == 1


def test_edge_mode_fills_dark_boundary_but_not_bright_shape() -> None:
    background = np.full((180, 240, 3), 210, dtype=np.uint8)
    frame = background.copy()
    cv2.rectangle(frame, (30, 30), (105, 135), (75, 75, 75), -1)
    cv2.rectangle(frame, (135, 30), (210, 135), (255, 255, 255), -1)
    detector = ShadowDetector(DetectorConfig(
        algorithm="edge", minimum_area=150, temporal_alpha=1.0,
        temporal_threshold=0.5,
    ))
    detector.set_background(background)
    result = detector.detect(frame)
    assert result.mask[80, 65] == 255
    assert result.mask[80, 170] == 0
    assert len(result.contours) == 1


def test_model_mode_uses_binary_mask_predictor_and_shared_contours() -> None:
    background = np.full((100, 120, 3), 200, dtype=np.uint8)

    def predictor(frame: np.ndarray) -> np.ndarray:
        mask = np.zeros(frame.shape[:2], dtype=np.uint8)
        cv2.rectangle(mask, (20, 20), (80, 75), 255, -1)
        return mask

    detector = ShadowDetector(
        DetectorConfig(algorithm="model", minimum_area=100, temporal_alpha=1.0),
        model_predictor=predictor,
    )
    detector.set_background(background)
    result = detector.detect(background)
    assert result.mask[50, 50] == 255
    assert len(result.polygons) == 1


def test_model_mode_requires_model_file() -> None:
    with pytest.raises(ValueError, match="--model-path"):
        ShadowDetector(DetectorConfig(algorithm="model"))


def test_unknown_algorithm_is_rejected() -> None:
    with pytest.raises(ValueError, match="algorithm"):
        ShadowDetector(DetectorConfig(algorithm="unknown"))


def test_legacy_relative_mode_still_rejects_colored_sprite() -> None:
    background = np.full((100, 140, 3), 210, dtype=np.uint8)
    frame = background.copy()
    cv2.rectangle(frame, (10, 20), (60, 80), (90, 90, 90), -1)
    cv2.rectangle(frame, (80, 20), (130, 80), (0, 0, 255), -1)
    detector = ShadowDetector(DetectorConfig(
        algorithm="relative", minimum_area=50, temporal_alpha=1.0,
    ))
    detector.set_background(background)
    result = detector.detect(frame)
    assert result.mask[50, 35] == 255
    assert result.mask[50, 105] == 0


def test_absolute_brightness_threshold_can_change_during_detection() -> None:
    background = np.full((90, 150, 3), 210, dtype=np.uint8)
    frame = background.copy()
    cv2.rectangle(frame, (10, 20), (55, 70), (90, 90, 90), -1)
    cv2.rectangle(frame, (90, 20), (135, 70), (145, 145, 145), -1)
    detector = ShadowDetector(DetectorConfig(
        brightness_threshold=120, minimum_area=30, temporal_alpha=1.0,
        close_kernel=1, open_kernel=1, boundary_blur_kernel=1,
    ))
    detector.set_background(background)
    first = detector.detect(frame)
    assert first.mask[45, 30] == 255
    assert first.mask[45, 110] == 0

    detector.config.temporal_alpha = 0.2
    detector.set_runtime_thresholds(160, 0)
    second = detector.detect(frame)
    assert second.mask[45, 30] == 255
    assert second.mask[45, 110] == 255


def test_minimum_width_filters_rope_but_keeps_attached_ball() -> None:
    background = np.full((120, 190, 3), 220, dtype=np.uint8)
    frame = background.copy()
    cv2.line(frame, (15, 60), (140, 60), (70, 70, 70), 2)
    cv2.circle(frame, (140, 60), 14, (70, 70, 70), -1)
    detector = ShadowDetector(DetectorConfig(
        brightness_threshold=120, minimum_width_px=9, minimum_area=10,
        temporal_alpha=1.0, close_kernel=1, open_kernel=1, boundary_blur_kernel=1,
    ))
    detector.set_background(background)
    filtered = detector.detect(frame)
    assert filtered.mask[60, 35] == 0
    assert filtered.mask[60, 140] == 255

    detector.set_runtime_thresholds(120, 0)
    unfiltered = detector.detect(frame)
    assert unfiltered.mask[60, 35] == 255


def test_game_exclusion_mask_removes_shadow_and_preserves_internal_hole() -> None:
    background = np.full((120, 160, 3), 220, dtype=np.uint8)
    frame = background.copy()
    cv2.rectangle(frame, (20, 20), (140, 100), (70, 70, 70), -1)
    exclusion = np.zeros(frame.shape[:2], dtype=np.uint8)
    cv2.rectangle(exclusion, (65, 45), (95, 75), 255, -1)
    detector = ShadowDetector(DetectorConfig(
        minimum_area=50, temporal_alpha=1.0,
    ))
    detector.set_background(background)
    assert detector.detect(frame).mask[60, 80] == 255
    detector.config.temporal_alpha = 0.1
    result = detector.detect(frame, exclude_mask=exclusion)
    assert result.mask[60, 80] == 0
    assert result.mask[35, 80] == 255
    assert len(result.contours) == 1
    assert len(result.holes[0]) == 1
    assert len(result.normalized_holes()[0][0]) >= 4

    full_exclusion = np.full(frame.shape[:2], 255, dtype=np.uint8)
    empty = detector.detect(frame, exclude_mask=full_exclusion)
    assert not np.any(empty.mask)
    assert empty.contours == []


def test_game_exclusion_requires_rectified_frame_size() -> None:
    background = np.full((60, 80, 3), 220, dtype=np.uint8)
    detector = ShadowDetector()
    detector.set_background(background)
    with pytest.raises(ValueError, match="exclude_mask"):
        detector.detect(background, exclude_mask=np.zeros((120, 160), dtype=np.uint8))


def test_background_round_trip_through_a_non_ascii_path(tmp_path) -> None:
    # cv2.imread/imwrite use an ANSI path on Windows and fail in such a directory.
    directory = tmp_path / "现场背景"
    directory.mkdir()
    path = directory / "background.png"
    background = np.full((40, 60, 3), 210, dtype=np.uint8)

    detector = ShadowDetector(DetectorConfig(minimum_area=10))
    detector.set_background(background)
    detector.save_background(str(path))
    assert path.is_file()

    reloaded = ShadowDetector(DetectorConfig(minimum_area=10))
    reloaded.load_background(str(path))
    assert np.array_equal(reloaded.background, background)


def test_excluded_hole_is_sent_in_udp_contour_packet() -> None:
    background = np.full((100, 140, 3), 220, dtype=np.uint8)
    frame = background.copy()
    cv2.rectangle(frame, (15, 15), (125, 85), (70, 70, 70), -1)
    exclusion = np.zeros(frame.shape[:2], dtype=np.uint8)
    cv2.rectangle(exclusion, (55, 40), (85, 60), 255, -1)
    detector = ShadowDetector(DetectorConfig(minimum_area=50, temporal_alpha=1.0))
    detector.set_background(background)
    result = detector.detect(frame, exclude_mask=exclusion)

    class FakeSocket:
        payload = b""

        def sendto(self, payload: bytes, _address: tuple[str, int]) -> None:
            self.payload = payload

    publisher = UdpPublisher.__new__(UdpPublisher)
    publisher.address = ("127.0.0.1", 8765)
    publisher.socket = FakeSocket()
    publisher.sequence = 0
    publisher.publish(result)
    packet = json.loads(publisher.socket.payload)
    assert len(packet["objects"]) == 1
    assert len(packet["objects"][0]["holes"]) == 1
    assert len(packet["objects"][0]["holes"][0]) >= 4

