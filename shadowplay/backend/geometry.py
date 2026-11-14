"""Shared 1280x720 scene units; rasterize silhouette primitives, never convex-hull holes."""
from __future__ import annotations
import math
import numpy as np

KINDS = {"block", "cone", "sphere", "hyperboloid", "ring"}
GRIDS = ((128, 72), (256, 144), (512, 288))
DEFAULT_OBJECTS = [
    dict(id="bridge", kind="block", x=340, y=538, w=190, h=28, rotation=0),
    dict(id="block", kind="block", x=567, y=500, w=136, h=144, rotation=0),
    dict(id="cone", kind="cone", x=765, y=517, w=158, h=260, rotation=0),
    dict(id="hyper", kind="hyperboloid", x=964, y=456, w=142, h=228, rotation=0),
    dict(id="ring", kind="ring", x=1095, y=574, w=110, h=110, rotation=0),
    dict(id="orb", kind="sphere", x=423, y=634, w=74, h=74, rotation=0),
]

def validate_objects(objects):
    if not isinstance(objects, list) or len(objects) > 24:
        raise ValueError("objects must be an array of at most 24 items")
    result, ids = [], set()
    for obj in objects:
        if not isinstance(obj, dict) or set(obj) != {"id", "kind", "x", "y", "w", "h", "rotation"}:
            raise ValueError("each object requires id, kind, x, y, w, h, rotation")
        if not isinstance(obj["id"], str) or not 1 <= len(obj["id"]) <= 64 or obj["id"] in ids:
            raise ValueError("object ids must be unique strings (1..64 characters)")
        if obj["kind"] not in KINDS:
            raise ValueError("unsupported kind")
        copy = dict(obj)
        for key, low, high in [("x", -128, 1408), ("y", -72, 792), ("w", 12, 480), ("h", 12, 480), ("rotation", -3600, 3600)]:
            v = obj[key]
            if isinstance(v, bool) or not isinstance(v, (float, int)) or not math.isfinite(v) or not low <= v <= high:
                raise ValueError(f"{key} must be finite in [{low}, {high}]")
            copy[key] = float(v)
        ids.add(obj["id"])
        result.append(copy)
    return result

def rasterize(objects, width=256, height=144):
    if (width, height) not in GRIDS:
        raise ValueError("unsupported grid")
    yy, xx = np.mgrid[:height, :width]
    x, y = (xx + .5) * 1280 / width, (yy + .5) * 720 / height
    mask = ((x >= 72) & (x < 214) & (y >= 584) & (y < 602)) | ((x >= 1124) & (x < 1214) & (y >= 290) & (y < 308))
    for o in objects:
        r = math.radians(o["rotation"])
        dx, dy = x - o["x"], y - o["y"]
        u = (dx * math.cos(r) + dy * math.sin(r)) / (o["w"] * .5)
        v = (-dx * math.sin(r) + dy * math.cos(r)) / (o["h"] * .5)
        box = (np.abs(u) <= 1) & (np.abs(v) <= 1)
        if o["kind"] == "cone": inside = box & (np.abs(u) <= (v + 1) * .5)
        elif o["kind"] == "sphere": inside = u*u + v*v <= 1
        elif o["kind"] == "ring": inside = (u*u + v*v <= 1) & (u*u + v*v >= .46)
        elif o["kind"] == "hyperboloid": inside = box & (np.abs(u) <= np.sqrt(.18 + .82*v*v))
        else: inside = box
        mask |= inside
    return mask.astype(np.uint8)
