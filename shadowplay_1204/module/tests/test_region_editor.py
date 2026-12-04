import numpy as np

import run_shadow_detector


class FakeCapture:
    def __init__(self, shape: tuple[int, int, int] = (80, 100, 3)) -> None:
        self.frame = np.zeros(shape, dtype=np.uint8)
        self.reads = 0

    def read(self):
        self.reads += 1
        return True, self.frame


def patch_windows(monkeypatch) -> dict:
    callbacks: dict = {}
    monkeypatch.setattr(run_shadow_detector.cv2, "namedWindow", lambda *_args: None)
    monkeypatch.setattr(run_shadow_detector.cv2, "destroyWindow", lambda *_args: None)
    monkeypatch.setattr(run_shadow_detector.cv2, "imshow", lambda *_args: None)
    monkeypatch.setattr(
        run_shadow_detector.cv2,
        "setMouseCallback",
        lambda _window, callback: callbacks.setdefault("mouse", callback),
    )
    return callbacks


def test_region_editor_uses_display_to_camera_coordinate_mapping(monkeypatch) -> None:
    callbacks = patch_windows(monkeypatch)
    keys = [0, ord("s")]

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
    patch_windows(monkeypatch)
    monkeypatch.setattr(run_shadow_detector.cv2, "waitKey", lambda _delay: 27)

    assert run_shadow_detector.select_region(FakeCapture(), False, None) is None


def test_region_editor_reads_only_one_frame_until_refresh(monkeypatch) -> None:
    patch_windows(monkeypatch)
    capture = FakeCapture()
    keys = [0, 0, 0, 0, ord("s")]

    def next_key(_delay):
        return keys.pop(0) if keys else 27

    monkeypatch.setattr(run_shadow_detector.cv2, "waitKey", next_key)
    run_shadow_detector.select_region(capture, False, None)

    # A frozen preview must keep redrawing the same frame instead of grabbing new ones.
    assert capture.reads == 1


def test_magnifier_click_resolves_to_one_camera_pixel() -> None:
    rect = (12, 12, 200)
    origin = (948, 528)

    assert run_shadow_detector._inside_loupe(rect, (12, 12))
    assert run_shadow_detector._inside_loupe(rect, (211, 211))
    assert not run_shadow_detector._inside_loupe(rect, (212, 12))

    # One magnifier cell addresses one camera pixel.
    assert run_shadow_detector._loupe_pixel(rect, origin, 8, (53, 69)) == (953, 535)
    assert run_shadow_detector._loupe_pixel(rect, origin, 8, (59, 69)) == (953, 535)
    assert run_shadow_detector._loupe_pixel(rect, origin, 8, (60, 69)) == (954, 535)
    # 953 is odd, so a 0.5x preview (which can only reach even pixels) cannot express it.
    assert run_shadow_detector._loupe_pixel(rect, origin, 8, (53, 69))[0] % 2 == 1


def test_click_inside_magnifier_places_an_exact_camera_pixel(monkeypatch) -> None:
    callbacks = patch_windows(monkeypatch)

    def move(x: int, y: int) -> None:
        callbacks["mouse"](run_shadow_detector.cv2.EVENT_MOUSEMOVE, x, y, 0, None)

    def click(x: int, y: int) -> None:
        callbacks["mouse"](run_shadow_detector.cv2.EVENT_LBUTTONDOWN, x, y, 0, None)

    script = [
        lambda: move(480, 270),                       # magnifier appears; 960x540 preview
        lambda: [click(53, 69), click(149, 69)],      # two clicks inside the magnifier
        lambda: move(900, 480),                       # pointer leaves the magnifier
        lambda: [click(900, 480), click(60, 480)],    # two clicks on the preview
        lambda: ord("s"),
    ]
    step = {"index": 0}

    def next_key(_delay):
        action = script[min(step["index"], len(script) - 1)]
        step["index"] += 1
        result = action()
        return -1 if result is None or isinstance(result, list) else result

    monkeypatch.setattr(run_shadow_detector.cv2, "waitKey", next_key)
    corners = run_shadow_detector.select_region(FakeCapture((1080, 1920, 3)), False, None)

    assert corners is not None
    width, height = 1920 - 1, 1080 - 1
    assert corners[0] == [round(953 / width, 6), round(535 / height, 6)]
    assert corners[1] == [round(965 / width, 6), round(535 / height, 6)]
    assert corners[2] == [round(1800 / width, 6), round(960 / height, 6)]
    assert corners[3] == [round(120 / width, 6), round(960 / height, 6)]
