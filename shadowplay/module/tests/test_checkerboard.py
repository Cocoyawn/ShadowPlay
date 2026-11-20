import json

import cv2
import numpy as np
import pytest

import run_shadow_detector as runner
from shadow_detector.checkerboard import detect_screen, make_pattern
from shadow_detector.geometry import PerspectiveMapper


@pytest.mark.parametrize("order", [[0, 1, 2, 3], [1, 0, 3, 2], [2, 3, 0, 1], [1, 2, 3, 0]])
def test_recover_projector_coordinates(order):
    pattern = make_pattern()
    projector = np.float32([[0, 0], [1279, 0], [1279, 719], [0, 719]])
    # Roughly the same screen footprint as the installation's saved configuration.
    actual = np.float32([[535, 172], [892, 160], [900, 392], [528, 396]])[order]
    transform = cv2.getPerspectiveTransform(projector, actual)
    frame = cv2.warpPerspective(pattern, transform, (1280, 720), borderValue=72)
    frame = cv2.GaussianBlur(frame, (3, 3), 0.6)
    result = detect_screen(frame)
    assert result is not None
    corners, rms = result
    estimated = np.float32(corners * [1279, 719])
    boundary_error = np.linalg.norm(estimated - actual, axis=1).max()
    assert boundary_error < 1.0
    # Project independent targets and take them through the actual runtime mapper.
    reference = np.zeros_like(pattern)
    landmarks = [(170, 170), (640, 360), (1100, 600)]
    for point in landmarks:
        cv2.circle(reference, point, 10, 255, -1)
    camera = cv2.warpPerspective(reference, transform, (1280, 720))
    restored = PerspectiveMapper(corners.tolist(), (1280, 720)).apply(camera)
    errors = []
    for x, y in landmarks:
        ys, xs = np.where(restored[y-20:y+21, x-20:x+21] > 127)
        errors.append(np.hypot(xs.mean()-20, ys.mean()-20))
    assert max(errors) < 2.5  # half a default collision cell
    print(f"order={order}: fit RMS {rms:.2f} game px, max landmark error {max(errors):.2f} game px")


def test_blank_and_unmarked_boards_are_rejected():
    y, x = np.indices((720, 1280))
    pattern = (((x//90 + y//90) % 2)*255).astype(np.uint8)
    assert detect_screen(pattern) is None
    assert detect_screen(np.full((360, 640), 255, np.uint8)) is None


def test_saved_methods_are_independent_and_cancel_preserves_config(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    original = [[0, 0], [1, 0], [1, 1], [0, 1]]
    config = {"screen": {"corners": original}}
    detected = [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]
    monkeypatch.setattr(runner, "project_and_calibrate", lambda *_: detected)
    assert runner.calibrate_region("checkerboard", None, False, config, path) == detected
    saved = path.read_bytes()
    assert json.loads(saved)["screen"] == {"corners": original, "checkerboard_corners": detected}
    monkeypatch.setattr(runner, "select_region", lambda *_: None)
    assert runner.calibrate_region("four-corner", None, False, config, path) is None
    assert path.read_bytes() == saved


def test_partial_occlusion_and_insufficient_coverage():
    pattern = make_pattern()
    pattern[270:435, 510:760] = 128
    assert detect_screen(pattern) is not None
    pattern[:, :640] = 128
    assert detect_screen(pattern) is None


def test_standalone_calibration_with_video(tmp_path, monkeypatch):
    """Run the standalone entry with a real video file; replace only desktop UI events."""
    import calibrate_screen
    from shadow_detector import checkerboard

    pattern = make_pattern()
    video = tmp_path / "capture.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 10, (800, 480))
    assert writer.isOpened()
    projection = cv2.getPerspectiveTransform(
        np.float32([[0, 0], [1279, 0], [1279, 719], [0, 719]]),
        np.float32([[85, 42], [734, 56], [716, 433], [73, 446]]))
    frame = cv2.cvtColor(cv2.warpPerspective(pattern, projection, (800, 480)), cv2.COLOR_GRAY2BGR)
    for _ in range(8):
        writer.write(frame)
    writer.release()
    cfg = tmp_path / "config.json"
    cfg.write_text('{"camera":{"width":800,"height":480},"screen":{}}')
    displayed = []
    for name in ("namedWindow", "resizeWindow", "setWindowProperty", "destroyWindow"):
        monkeypatch.setattr(cv2, name, lambda *_: None)
    monkeypatch.setattr(cv2, "imshow", lambda name, image: displayed.append(image))
    monkeypatch.setattr(cv2, "getWindowProperty", lambda *_: 1)
    monkeypatch.setattr(cv2, "waitKey", lambda delay: ord(" ") if delay == 30 else -1)
    monkeypatch.setattr("sys.argv", ["calibrate_screen.py", "--source", str(video), "--config",
                                     str(cfg), "--calibration-method", "checkerboard"])
    calibrate_screen.main()
    assert np.array_equal(displayed[-1], checkerboard.make_pattern())
    assert len(json.loads(cfg.read_text())["screen"]["checkerboard_corners"]) == 4
