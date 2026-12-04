"""Project a known 16:9 target and recover the camera coordinates of the game canvas."""
from __future__ import annotations

from functools import lru_cache
import time

import cv2
import numpy as np


WIDTH, HEIGHT = 1280, 720
COLS, ROWS, CELL = 9, 5, 128
LEFT = (WIDTH - COLS * CELL) // 2
TOP = (HEIGHT - ROWS * CELL) // 2
HIGHLIGHT_THRESHOLD = 220
WINDOW = "Checkerboard calibration - move to projector, then press Space"


@lru_cache(maxsize=1)
def board():
    aruco = cv2.aruco
    return aruco.CharucoBoard((COLS, ROWS), CELL, CELL * 0.73,
                              aruco.getPredefinedDictionary(aruco.DICT_4X4_50))


def make_pattern() -> np.ndarray:
    image = np.full((HEIGHT, WIDTH), 255, np.uint8)
    width, height = COLS * CELL, ROWS * CELL
    image[TOP:TOP+height, LEFT:LEFT+width] = board().generateImage((width, height))
    return image


def detect_screen(frame: np.ndarray) -> tuple[np.ndarray, float] | None:
    """Return normalized TL/TR/BR/BL in camera coordinates and RMS in game pixels."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    _, highlights = cv2.threshold(gray, HIGHLIGHT_THRESHOLD, 255, cv2.THRESH_BINARY)
    model = board()
    detector = cv2.aruco.CharucoDetector(model)
    marker_parameters = cv2.aruco.DetectorParameters()
    marker_parameters.perspectiveRemovePixelPerCell = 8
    marker_detector = cv2.aruco.ArucoDetector(model.getDictionary(), marker_parameters)
    extent = np.float32([gray.shape[1] - 1, gray.shape[0] - 1])

    for flipped in (False, True):
        image = cv2.flip(gray, 1) if flipped else gray
        mask = cv2.flip(highlights, 1) if flipped else highlights
        for marker_image in (mask, None):
            if marker_image is None:
                # Darker projections may not reach the highlight threshold.
                corners, ids, _, _ = detector.detectBoard(image)
            else:
                marker_corners, marker_ids, _ = marker_detector.detectMarkers(marker_image)
                if marker_ids is None:
                    continue
                # Decode the markers on the mask, then locate subpixel corners in grayscale.
                corners, ids, _, _ = detector.detectBoard(
                    image, markerCorners=marker_corners, markerIds=marker_ids,
                )
            if ids is None or len(ids) < 12:
                continue
            points = corners.reshape(-1, 2).copy()
            if flipped:
                points[:, 0] = extent[0] - points[:, 0]
            target = model.getChessboardCorners()[ids.ravel(), :2] + np.float32([LEFT-0.5, TOP-0.5])
            result = _fit_screen(points, target, extent)
            if result is not None:
                return result
    return None


def _fit_screen(points: np.ndarray, target: np.ndarray, extent: np.ndarray) -> tuple[np.ndarray, float] | None:
    # Require distributed support, since the fit extrapolates to all four screen corners.
    left, right = target[:, 0] < WIDTH * .30, target[:, 0] > WIDTH * .70
    top, bottom = target[:, 1] < HEIGHT * .35, target[:, 1] > HEIGHT * .65
    if not all(np.any(horizontal & vertical)
               for horizontal in (left, right) for vertical in (top, bottom)):
        return None
    transform, _ = cv2.findHomography(points, target)
    if transform is None:
        return None
    mapped = cv2.perspectiveTransform(points[:, None], transform)[:, 0]
    errors = np.linalg.norm(mapped - target, axis=1)
    rms = float(np.sqrt(np.mean(errors**2)))
    if not np.isfinite(rms) or rms > 2.5 or errors.max() > 5:
        return None

    canvas = np.float32([[0, 0], [WIDTH-1, 0], [WIDTH-1, HEIGHT-1], [0, HEIGHT-1]])
    invertible, inverse = cv2.invert(transform)
    if not invertible:
        return None
    boundary = cv2.perspectiveTransform(canvas[:, None], inverse)[:, 0]
    if (not np.isfinite(boundary).all() or not cv2.isContourConvex(boundary)
            or np.any(boundary < -1) or np.any(boundary > extent + 1)):
        return None
    return np.clip(boundary / extent, 0, 1), rms


def project_and_calibrate(capture, mirror: bool) -> list[list[float]] | None:
    pattern = make_pattern()
    instructions = np.full_like(pattern, 255)
    cv2.putText(instructions, "Move this window to the game projector.", (95, 320),
                cv2.FONT_HERSHEY_SIMPLEX, 1.3, 0, 2, cv2.LINE_AA)
    cv2.putText(instructions, "Space: fullscreen and scan    Esc: cancel", (95, 408),
                cv2.FONT_HERSHEY_SIMPLEX, 1.15, 0, 2, cv2.LINE_AA)
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
    try:
        cv2.resizeWindow(WINDOW, 800, 450)
        cv2.imshow(WINDOW, instructions)
        while cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) != 0:
            key = cv2.waitKey(30) & 0xff
            if key in (27, ord("q")):
                return None
            if key == ord(" "):
                break
        else:
            return None
        cv2.setWindowProperty(WINDOW, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        cv2.imshow(WINDOW, pattern)
        cv2.waitKey(300)
        deadline = time.monotonic() + 30
        history = []
        while time.monotonic() < deadline:
            if cv2.waitKey(10) & 0xff in (27, ord("q")):
                return None
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) == 0:
                return None
            ok, frame = capture.read()
            if not ok:
                return None
            if mirror:
                frame = cv2.flip(frame, 1)
            result = detect_screen(frame)
            if result is None:
                history.clear()
                continue
            corners, rms = result
            extent = np.array([frame.shape[1]-1, frame.shape[0]-1])
            if history and np.max(np.linalg.norm((corners-history[0])*extent, axis=1)) > 2:
                history.clear()
            history.append(corners)
            if len(history) == 3:
                print(f"ChArUco: RMS {rms:.2f} game pixels (last frame).")
                return np.mean(history, axis=0).tolist()
        print("Checkerboard timed out. Check projection, focus, board visibility and all four canvas edges.")
        return None
    finally:
        cv2.destroyWindow(WINDOW)
        cv2.waitKey(1)
