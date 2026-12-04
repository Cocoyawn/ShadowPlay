from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np

from .model import OnnxShadowModel


def _read_image(path: str) -> np.ndarray | None:
    """Read a colour image, including from paths cv2.imread cannot open.

    cv2.imread takes an ANSI path on Windows, so a non-ASCII directory makes it
    return None even when the file is readable. Decoding from a byte buffer
    avoids that limitation.
    """
    try:
        buffer = np.fromfile(path, dtype=np.uint8)
    except OSError:
        return None
    if buffer.size == 0:
        return None
    return cv2.imdecode(buffer, cv2.IMREAD_COLOR)


def _write_image(path: str, image: np.ndarray) -> bool:
    """Write an image next to a non-ASCII path; mirrors _read_image."""
    extension = Path(path).suffix.lower() or ".png"
    try:
        encoded, buffer = cv2.imencode(extension, image)
    except cv2.error:
        return False
    if not encoded:
        return False
    try:
        buffer.tofile(path)
    except OSError:
        return False
    return True


@dataclass(slots=True)
class DetectorConfig:
    """Segmentation and shared mask-cleanup parameters."""

    algorithm: str = "brightness"
    brightness_threshold: int = 120
    minimum_width_px: int = 0
    relative_drop: float = 0.20
    minimum_drop: int = 24
    maximum_chroma_distance: float = 0.16
    absolute_dark_threshold: int = 62
    use_adaptive_threshold: bool = False
    adaptive_block_size: int = 71
    adaptive_c: int = 13
    minimum_area: float = 250.0
    open_kernel: int = 3
    close_kernel: int = 11
    gray_blur_kernel: int = 3
    boundary_blur_kernel: int = 5
    fill_holes: bool = True
    temporal_alpha: float = 0.55
    temporal_threshold: float = 0.48
    polygon_epsilon: float = 0.005
    edge_low: int = 30
    edge_high: int = 100
    edge_close_kernel: int = 7
    edge_min_dark_fraction: float = 0.35
    model_path: str = ""
    model_input_width: int = 256
    model_input_height: int = 256
    model_output_kind: str = "probability"
    model_shadow_threshold: float = 0.5

    @classmethod
    def from_dict(cls, values: dict[str, Any] | None) -> "DetectorConfig":
        if not values:
            return cls()
        allowed = cls.__dataclass_fields__.keys()
        return cls(**{key: value for key, value in values.items() if key in allowed})


@dataclass(slots=True)
class ShadowObservation:
    mask: np.ndarray
    edges: np.ndarray
    contours: list[np.ndarray]
    polygons: list[np.ndarray]
    holes: list[list[np.ndarray]] = field(default_factory=list)

    def normalized_polygons(self) -> list[list[list[float]]]:
        height, width = self.mask.shape[:2]
        if width <= 1 or height <= 1:
            return []
        return [
            [
                [round(float(point[0]) / (width - 1), 5), round(float(point[1]) / (height - 1), 5)]
                for point in polygon.reshape(-1, 2)
            ]
            for polygon in self.polygons
        ]

    def normalized_holes(self) -> list[list[list[list[float]]]]:
        height, width = self.mask.shape[:2]
        if width <= 1 or height <= 1:
            return []
        return [
            [
                [
                    [round(float(point[0]) / (width - 1), 5), round(float(point[1]) / (height - 1), 5)]
                    for point in hole.reshape(-1, 2)
                ]
                for hole in object_holes
            ]
            for object_holes in self.holes
        ]


class ShadowDetector:
    """Produces a binary shadow map and collision contours in rectified coordinates."""

    def __init__(
        self,
        config: DetectorConfig | None = None,
        model_predictor: Callable[[np.ndarray], np.ndarray] | None = None,
    ) -> None:
        self.config = config or DetectorConfig()
        if self.config.algorithm not in ("brightness", "relative", "edge", "model"):
            raise ValueError("algorithm must be brightness, relative, edge, or model")
        if not 0 <= self.config.brightness_threshold <= 255:
            raise ValueError("brightness_threshold must be in 0..255")
        if self.config.minimum_width_px < 0:
            raise ValueError("minimum_width_px must be non-negative")
        self._model_predictor = model_predictor
        if self.config.algorithm == "model" and self._model_predictor is None:
            if not self.config.model_path:
                raise ValueError("model mode needs a shadow ONNX file: set --model-path")
            self._model_predictor = OnnxShadowModel(
                self.config.model_path,
                self.config.model_input_width,
                self.config.model_input_height,
                self.config.model_output_kind,
                self.config.model_shadow_threshold,
            ).predict
        self._background_bgr: np.ndarray | None = None
        self._background_gray: np.ndarray | None = None
        self._background_chroma: np.ndarray | None = None
        self._confidence: np.ndarray | None = None

    @property
    def calibrated(self) -> bool:
        return self._background_bgr is not None

    @property
    def background(self) -> np.ndarray | None:
        return None if self._background_bgr is None else self._background_bgr.copy()

    @staticmethod
    def _chromaticity(frame: np.ndarray) -> np.ndarray:
        values = frame.astype(np.float32)
        total = np.sum(values, axis=2, keepdims=True) + 12.0
        return values / total

    def set_background(self, frame: np.ndarray) -> None:
        if frame is None or frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError("background must be a BGR image")
        self._background_bgr = frame.copy()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self.config.gray_blur_kernel > 1:
            gray = cv2.GaussianBlur(gray, (self._odd(self.config.gray_blur_kernel),) * 2, 0)
        self._background_gray = gray.astype(np.float32)
        self._background_chroma = self._chromaticity(frame)
        self._confidence = np.zeros(frame.shape[:2], dtype=np.float32)

    def calibrate(self, frames: list[np.ndarray]) -> None:
        if not frames:
            raise ValueError("at least one frame is required for calibration")
        first_shape = frames[0].shape
        if any(frame.shape != first_shape for frame in frames):
            raise ValueError("all calibration frames must have the same shape")
        # Median rejects a hand that briefly enters the view during calibration.
        stack = np.stack(frames, axis=0)
        self.set_background(np.median(stack, axis=0).astype(np.uint8))

    def save_background(self, path: str) -> None:
        if not self.calibrated:
            raise RuntimeError("detector is not calibrated")
        if not _write_image(path, self._background_bgr):
            raise OSError(f"could not write background image: {path}")

    def load_background(self, path: str) -> None:
        image = _read_image(path)
        if image is None:
            raise FileNotFoundError(f"could not read background image: {path}")
        self.set_background(image)

    @staticmethod
    def _odd(value: int, minimum: int = 3) -> int:
        value = max(minimum, int(value))
        return value if value % 2 else value + 1

    def set_runtime_thresholds(self, brightness: int, minimum_width: int) -> None:
        """Change trackbar-controlled thresholds without recalibrating the camera."""
        brightness = int(np.clip(brightness, 0, 255))
        minimum_width = max(0, int(minimum_width))
        if (brightness, minimum_width) != (self.config.brightness_threshold, self.config.minimum_width_px):
            self.config.brightness_threshold = brightness
            self.config.minimum_width_px = minimum_width
            # Do not retain silhouettes created with previous thresholds.
            self._confidence = None

    @staticmethod
    def _fill_enclosed_holes(mask: np.ndarray) -> np.ndarray:
        """Fill background regions that cannot reach the image border."""
        height, width = mask.shape
        padded = cv2.copyMakeBorder(mask, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
        exterior = padded.copy()
        cv2.floodFill(
            exterior,
            np.zeros((height + 4, width + 4), dtype=np.uint8),
            (0, 0),
            255,
        )
        holes = cv2.bitwise_not(exterior)[1:-1, 1:-1]
        return cv2.bitwise_or(mask, holes)

    @staticmethod
    def _smooth_binary_boundary(mask: np.ndarray, kernel_size: int) -> np.ndarray:
        """Smooth small mask-edge steps using a signed distance field.

        Blurring the binary values themselves tends to shrink thin dark shapes.
        A signed distance field moves the boundary toward its locally smooth
        position while leaving the broad foreground and background unchanged.
        """
        if kernel_size <= 1 or not np.any(mask) or np.all(mask):
            return mask
        foreground = cv2.distanceTransform(mask, cv2.DIST_L2, 3)
        background = cv2.distanceTransform(cv2.bitwise_not(mask), cv2.DIST_L2, 3)
        signed_distance = foreground - background
        smoothed = cv2.GaussianBlur(
            signed_distance, (kernel_size, kernel_size), 0, borderType=cv2.BORDER_REPLICATE,
        )
        return (smoothed > 0).astype(np.uint8) * 255

    def _relative_candidate(self, frame: np.ndarray, gray_u8: np.ndarray) -> np.ndarray:
        cfg = self.config
        gray = gray_u8.astype(np.float32)
        background = self._background_gray
        drop = background - gray
        relative_drop = drop / np.maximum(background, 24.0)
        chroma_distance = np.linalg.norm(self._chromaticity(frame) - self._background_chroma, axis=2)
        illumination_shadow = (
            (drop >= cfg.minimum_drop)
            & (relative_drop >= cfg.relative_drop)
            & (
                (chroma_distance <= cfg.maximum_chroma_distance)
                | (gray <= cfg.absolute_dark_threshold)
            )
        )
        candidate = illumination_shadow.astype(np.uint8) * 255
        if cfg.use_adaptive_threshold:
            adaptive = cv2.adaptiveThreshold(
                gray_u8, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY_INV, self._odd(cfg.adaptive_block_size), cfg.adaptive_c,
            )
            candidate = cv2.bitwise_or(candidate, adaptive)
        return candidate

    def _edge_candidate(self, gray_u8: np.ndarray) -> np.ndarray:
        """Close boundaries in the background-difference image, then fill dark interiors."""
        cfg = self.config
        drop = np.clip(self._background_gray - gray_u8.astype(np.float32), 0, 255)
        difference = drop.astype(np.uint8)
        edges = cv2.Canny(difference, cfg.edge_low, cfg.edge_high)
        if cfg.edge_close_kernel > 1:
            size = self._odd(cfg.edge_close_kernel)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
            edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
        outlines, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        candidate = np.zeros(gray_u8.shape, dtype=np.uint8)
        dark = drop >= cfg.minimum_drop
        for contour in outlines:
            if cv2.contourArea(contour) < cfg.minimum_area:
                continue
            interior = np.zeros_like(candidate)
            cv2.drawContours(interior, [contour], -1, 255, cv2.FILLED)
            inside = interior > 0
            if float(np.mean(dark[inside])) >= cfg.edge_min_dark_fraction:
                cv2.drawContours(candidate, [contour], -1, 255, cv2.FILLED)
        return candidate

    def detect(self, frame: np.ndarray, exclude_mask: np.ndarray | None = None) -> ShadowObservation:
        """Segment a rectified BGR frame; nonzero exclusion pixels are never shadows."""
        if not self.calibrated:
            raise RuntimeError("capture an unobstructed background before detection")
        if frame.shape != self._background_bgr.shape:
            raise ValueError(
                f"frame shape {frame.shape} does not match background {self._background_bgr.shape}"
            )
        excluded: np.ndarray | None = None
        if exclude_mask is not None:
            supplied = np.asarray(exclude_mask)
            if supplied.ndim != 2 or supplied.shape != frame.shape[:2]:
                raise ValueError("exclude_mask must be a 2-D mask matching the rectified frame")
            excluded = supplied != 0

        cfg = self.config
        gray_u8 = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if cfg.gray_blur_kernel > 1:
            gray_u8 = cv2.GaussianBlur(gray_u8, (self._odd(cfg.gray_blur_kernel),) * 2, 0)
        if cfg.algorithm == "brightness":
            candidate = (gray_u8 < cfg.brightness_threshold).astype(np.uint8) * 255
        elif cfg.algorithm == "relative":
            candidate = self._relative_candidate(frame, gray_u8)
        elif cfg.algorithm == "edge":
            candidate = self._edge_candidate(gray_u8)
        else:
            candidate = self._model_predictor(frame)
            if candidate.shape != gray_u8.shape:
                raise ValueError("shadow model mask size must match the rectified frame")
            candidate = (candidate > 0).astype(np.uint8) * 255

        if cfg.close_kernel > 1:
            kernel = cv2.getStructuringElement(
                cv2.MORPH_ELLIPSE, (self._odd(cfg.close_kernel), self._odd(cfg.close_kernel))
            )
            candidate = cv2.morphologyEx(candidate, cv2.MORPH_CLOSE, kernel)
        if cfg.fill_holes:
            candidate = self._fill_enclosed_holes(candidate)
        if cfg.open_kernel > 1:
            kernel = cv2.getStructuringElement(
                cv2.MORPH_ELLIPSE, (self._odd(cfg.open_kernel), self._odd(cfg.open_kernel))
            )
            candidate = cv2.morphologyEx(candidate, cv2.MORPH_OPEN, kernel)
        if cfg.boundary_blur_kernel > 1:
            kernel_size = self._odd(cfg.boundary_blur_kernel)
            if cfg.algorithm == "brightness":
                candidate = self._smooth_binary_boundary(candidate, kernel_size)
            else:
                smoothed = cv2.GaussianBlur(candidate, (kernel_size, kernel_size), 0)
                _, candidate = cv2.threshold(smoothed, 127, 255, cv2.THRESH_BINARY)
        if cfg.minimum_width_px > 1:
            # An elliptical opening removes structures thinner than the kernel,
            # while retaining a sufficiently wide pendulum ball attached to a rope.
            size = self._odd(cfg.minimum_width_px)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
            candidate = cv2.morphologyEx(candidate, cv2.MORPH_OPEN, kernel)
        if excluded is not None:
            candidate[excluded] = 0

        if cfg.algorithm == "model":
            # Model masks use the current frame without accumulating confidence.
            mask = candidate
            self._confidence = None
        else:
            alpha = float(np.clip(cfg.temporal_alpha, 0.0, 1.0))
            current = candidate.astype(np.float32) / 255.0
            if self._confidence is None or self._confidence.shape != current.shape:
                self._confidence = current
            else:
                self._confidence = alpha * current + (1.0 - alpha) * self._confidence
            if excluded is not None:
                self._confidence[excluded] = 0.0
            mask = (self._confidence >= cfg.temporal_threshold).astype(np.uint8) * 255

        raw_contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        kept = sorted(
            (contour for contour in raw_contours if cv2.contourArea(contour) >= cfg.minimum_area),
            key=cv2.contourArea,
            reverse=True,
        )
        cleaned = mask.copy()
        for contour in raw_contours:
            if cv2.contourArea(contour) < cfg.minimum_area:
                cv2.drawContours(cleaned, [contour], -1, 0, thickness=cv2.FILLED)
        if not kept:
            cleaned.fill(0)
        if excluded is not None:
            cleaned[excluded] = 0

        # CCOMP keeps holes made by the game-layer exclusion mask. Consumers
        # that build collision geometry must subtract these optional holes.
        all_contours, hierarchy = cv2.findContours(cleaned, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        objects: list[tuple[np.ndarray, list[np.ndarray]]] = []
        if hierarchy is not None:
            relations = hierarchy[0]
            for index, contour in enumerate(all_contours):
                if relations[index][3] != -1:
                    continue
                object_holes = [
                    other for child, other in enumerate(all_contours)
                    if relations[child][3] == index
                ]
                objects.append((contour, object_holes))
        objects.sort(key=lambda item: cv2.contourArea(item[0]), reverse=True)
        contours = [item[0] for item in objects]

        polygons: list[np.ndarray] = []
        holes: list[list[np.ndarray]] = []
        for contour, object_holes in objects:
            perimeter = cv2.arcLength(contour, True)
            epsilon = max(1.0, cfg.polygon_epsilon * perimeter)
            polygons.append(cv2.approxPolyDP(contour, epsilon, True))
            holes.append([
                cv2.approxPolyDP(hole, max(1.0, cfg.polygon_epsilon * cv2.arcLength(hole, True)), True)
                for hole in object_holes
            ])

        edges = cv2.Canny(cleaned, 50, 150)
        return ShadowObservation(cleaned, edges, contours, polygons, holes)

