"""Optional ONNX binary-shadow model adapter.

The checkpoint must already be a compatible ONNX model producing one shadow
score per pixel. A PyTorch .pth checkpoint cannot be loaded by this adapter.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


class OnnxShadowModel:
    def __init__(
        self,
        path: str,
        input_width: int = 256,
        input_height: int = 256,
        output_kind: str = "probability",
        shadow_threshold: float = 0.5,
    ) -> None:
        model_path = Path(path)
        if not model_path.is_file():
            raise FileNotFoundError(f"shadow ONNX model not found: {model_path}")
        if model_path.suffix.lower() != ".onnx":
            raise ValueError("model mode requires a compatible .onnx file, not a PyTorch checkpoint")
        if input_width < 1 or input_height < 1:
            raise ValueError("model input dimensions must be positive")
        if output_kind not in ("probability", "logit"):
            raise ValueError("model_output_kind must be 'probability' or 'logit'")
        if not 0.0 <= shadow_threshold <= 1.0:
            raise ValueError("model_shadow_threshold must be between 0 and 1")
        try:
            self.net = cv2.dnn.readNetFromONNX(str(model_path))
        except cv2.error as exc:
            raise ValueError(f"could not load shadow ONNX model: {model_path}") from exc
        self.input_size = (input_width, input_height)
        self.output_kind = output_kind
        self.shadow_threshold = shadow_threshold

    def predict(self, frame_bgr: np.ndarray) -> np.ndarray:
        """Return a uint8 mask at camera/rectified-frame resolution."""
        height, width = frame_bgr.shape[:2]
        resized = cv2.resize(frame_bgr, self.input_size, interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        blob = cv2.dnn.blobFromImage(rgb, scalefactor=1.0 / 255.0)
        self.net.setInput(blob)
        output = np.asarray(self.net.forward(), dtype=np.float32)
        # Accepted layouts: HxW, 1xHxW, 1x1xHxW.
        if output.ndim == 4 and output.shape[:2] == (1, 1):
            scores = output[0, 0]
        elif output.ndim == 3 and output.shape[0] == 1:
            scores = output[0]
        elif output.ndim == 2:
            scores = output
        else:
            raise ValueError(f"expected a single-channel shadow mask, got model output {output.shape}")
        if not np.isfinite(scores).all():
            raise ValueError("shadow model returned non-finite scores")
        if self.output_kind == "logit":
            scores = 1.0 / (1.0 + np.exp(-np.clip(scores, -80.0, 80.0)))
        scores = cv2.resize(scores, (width, height), interpolation=cv2.INTER_LINEAR)
        return (scores >= self.shadow_threshold).astype(np.uint8) * 255
