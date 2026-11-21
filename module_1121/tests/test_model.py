import cv2
import numpy as np
import pytest

from shadow_detector.model import OnnxShadowModel


def test_onnx_adapter_converts_single_channel_probabilities(monkeypatch, tmp_path) -> None:
    model_path = tmp_path / "shadow.onnx"
    model_path.write_bytes(b"test double")

    class FakeNet:
        def setInput(self, blob):
            assert blob.shape == (1, 3, 2, 2)

        def forward(self):
            return np.array([[[[0.1, 0.9], [0.1, 0.9]]]], dtype=np.float32)

    monkeypatch.setattr(cv2.dnn, "readNetFromONNX", lambda _path: FakeNet())
    adapter = OnnxShadowModel(str(model_path), 2, 2)
    mask = adapter.predict(np.full((2, 2, 3), 128, dtype=np.uint8))
    assert mask.dtype == np.uint8
    assert mask.tolist() == [[0, 255], [0, 255]]


def test_onnx_adapter_rejects_pytorch_checkpoint(tmp_path) -> None:
    model_path = tmp_path / "shadow.pth"
    model_path.write_bytes(b"test")
    with pytest.raises(ValueError, match=".onnx"):
        OnnxShadowModel(str(model_path))
