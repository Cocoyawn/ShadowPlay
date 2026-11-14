from __future__ import annotations

import cv2
import numpy as np


DEFAULT_OUTPUT_SIZE = (960, 540)


class PerspectiveMapper:
    """Rectifies the camera's quadrilateral view into projector coordinates."""

    def __init__(
        self,
        corners: list[list[float]] | None,
        output_size: tuple[int, int],
    ) -> None:
        if len(output_size) != 2 or min(output_size) < 2:
            raise ValueError("screen output size must be at least 2x2")
        self.output_size = output_size
        self._matrix: np.ndarray | None = None
        self._input_shape: tuple[int, int] | None = None
        self.corners: list[list[float]] | None = None
        self.set_corners(corners)

    def set_corners(self, corners: list[list[float]] | None) -> None:
        """Update the selected screen region, invalidating the cached transform."""
        if corners is not None:
            points = np.asarray(corners, dtype=np.float32)
            if points.shape != (4, 2) or not np.isfinite(points).all():
                raise ValueError("screen.corners must contain four finite [x, y] points")
            if not cv2.isContourConvex(points.reshape(-1, 1, 2)) or cv2.contourArea(points) <= 0:
                raise ValueError("screen.corners must form a non-crossing convex quadrilateral")
            self.corners = points.tolist()
        else:
            self.corners = None
        self._input_shape = None
        self._matrix = None

    def _build(self, frame: np.ndarray) -> None:
        height, width = frame.shape[:2]
        self._input_shape = (height, width)
        if not self.corners:
            self._matrix = None
            return
        source = np.asarray(self.corners, dtype=np.float32)
        # Values in [0, 1] are treated as resolution-independent coordinates.
        if float(np.min(source)) >= 0.0 and float(np.max(source)) <= 1.0:
            source[:, 0] *= width - 1
            source[:, 1] *= height - 1
        if (
            np.min(source[:, 0]) < 0
            or np.min(source[:, 1]) < 0
            or np.max(source[:, 0]) > width - 1
            or np.max(source[:, 1]) > height - 1
        ):
            raise ValueError("screen.corners must lie inside the camera image")
        out_width, out_height = self.output_size
        destination = np.asarray(
            [[0, 0], [out_width - 1, 0], [out_width - 1, out_height - 1], [0, out_height - 1]],
            dtype=np.float32,
        )
        self._matrix = cv2.getPerspectiveTransform(source, destination)

    def apply(self, frame: np.ndarray) -> np.ndarray:
        if self._input_shape != frame.shape[:2]:
            self._build(frame)
        if self._matrix is None:
            out_width, out_height = self.output_size
            if (frame.shape[1], frame.shape[0]) == self.output_size:
                return frame.copy()
            return cv2.resize(frame, (out_width, out_height), interpolation=cv2.INTER_LINEAR)
        return cv2.warpPerspective(frame, self._matrix, self.output_size)

