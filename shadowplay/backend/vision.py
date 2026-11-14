"""Camera preprocessing is independent from transport and game state."""
import cv2
import numpy as np

DEFAULT_CORNERS = [[0., 0.], [1., 0.], [1., 1.], [0., 1.]]

def validate_corners(value):
    try: a = np.asarray(value, dtype=np.float64)
    except (ValueError, TypeError): raise ValueError("corners must be 4 normalized pairs") from None
    if a.shape != (4, 2) or not np.isfinite(a).all() or (a < 0).any() or (a > 1).any():
        raise ValueError("corners must be 4 normalized pairs")
    edges = np.roll(a, -1, axis=0) - a
    cross = edges[:, 0]*np.roll(edges[:, 1], -1) - edges[:, 1]*np.roll(edges[:, 0], -1)
    area = .5 * abs(np.sum(a[:, 0]*np.roll(a[:, 1], -1) - a[:, 1]*np.roll(a[:, 0], -1)))
    if not (cross > 1e-5).all() or area < .02:
        raise ValueError("corners must be convex, ordered TL/TR/BR/BL, area >= .02")
    return a.tolist()

class Vision:
    def __init__(self, config, corners):
        self.config = config
        self.corners = corners
        self.width, self.height = config["grid"]
        self.cells = np.zeros((self.height, self.width), dtype=np.uint8)
        self.counter = np.zeros_like(self.cells)
        self.background = None
        self.last_gray = None
        self.transform = None
        self.input_size = None

    def sample_background(self):
        if self.last_gray is None: raise ValueError("no camera frame available")
        self.background = self.last_gray.copy()
        self.cells.fill(0)
        self.counter.fill(0)

    def process(self, bgr):
        h, w = bgr.shape[:2]
        if self.input_size != (w, h):
            src = np.float32(self.corners) * np.float32([w-1, h-1])
            dst = np.float32([[0,0], [self.width-1,0], [self.width-1,self.height-1], [0,self.height-1]])
            self.transform = cv2.getPerspectiveTransform(src, dst)
            self.input_size = (w,h)
            self.background = None
        rect = cv2.warpPerspective(bgr, self.transform, (self.width,self.height), flags=cv2.INTER_AREA)
        gray = cv2.cvtColor(rect, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
        self.last_gray = gray
        normalized = gray if self.background is None else np.clip(gray / np.maximum(self.background, .08), 0, 1)
        candidate = np.where(self.cells, normalized < self.config["threshold_off"], normalized < self.config["threshold_on"])
        b, g, r = np.moveaxis(rect.astype(np.int16), -1, 0)
        fluorescent = (g > r + 23) & (g > b + 23) & (g > 80)
        candidate[fluorescent] = self.cells[fluorescent] != 0
        changed = candidate != self.cells
        self.counter = np.where(changed, np.minimum(self.counter.astype(np.uint16) + 1, 255), 0).astype(np.uint8)
        stable = self.counter >= self.config["stable_frames"]
        self.cells[stable] = candidate[stable]
        # Filter output components without repeatedly re-arming temporal hysteresis.
        result = self.cells.copy()
        count, labels, stats, _ = cv2.connectedComponentsWithStats(result, 8)
        for i in range(1, count):
            if stats[i, cv2.CC_STAT_AREA] < self.config["min_area"]: result[labels == i] = 0
        return result
