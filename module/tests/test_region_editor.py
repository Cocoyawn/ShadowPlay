import numpy as np

import run_shadow_detector


class FakeCapture:
    def read(self):
        return True, np.zeros((80, 100, 3), dtype=np.uint8)


def test_region_editor_uses_display_to_camera_coordinate_mapping(monkeypatch) -> None:
    callbacks = {}
    keys = [0, ord("s")]

    monkeypatch.setattr(run_shadow_detector.cv2, "namedWindow", lambda *_args: None)
    monkeypatch.setattr(run_shadow_detector.cv2, "destroyWindow", lambda *_args: None)
    monkeypatch.setattr(run_shadow_detector.cv2, "imshow", lambda *_args: None)
    monkeypatch.setattr(
        run_shadow_detector.cv2,
        "setMouseCallback",
        lambda _window, callback: callbacks.setdefault("mouse", callback),
    )

    def next_key(_delay):
        if len(keys) == 2:
            for x, y in [(10, 10), (90, 12), (88, 70), (12, 68)]:
                callbacks["mouse"](run_shadow_detector.cv2.EVENT_LBUTTONDOWN, x, y, 0, None)
        return keys.pop(0)

    monkeypatch.setattr(run_shadow_detector.cv2, "waitKey", next_key)
    corners = run_shadow_detector.select_region(FakeCapture(), False, None)

    assert corners is not None
    assert corners[0] == [round(10 / 99, 6), round(10 / 79, 6)]
    assert corners[2] == [round(88 / 99, 6), round(70 / 79, 6)]


def test_region_editor_cancel_keeps_old_region(monkeypatch) -> None:
    monkeypatch.setattr(run_shadow_detector.cv2, "namedWindow", lambda *_args: None)
    monkeypatch.setattr(run_shadow_detector.cv2, "destroyWindow", lambda *_args: None)
    monkeypatch.setattr(run_shadow_detector.cv2, "setMouseCallback", lambda *_args: None)
    monkeypatch.setattr(run_shadow_detector.cv2, "imshow", lambda *_args: None)
    monkeypatch.setattr(run_shadow_detector.cv2, "waitKey", lambda _delay: 27)

    assert run_shadow_detector.select_region(FakeCapture(), False, None) is None
