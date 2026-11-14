import struct
import numpy as np
from .geometry import GRIDS
HEADER = struct.Struct("<4sBBHIIIHHII")

def encode(mask, session, sequence, capture_ms, calibration_id):
    height, width = mask.shape
    if (width,height) not in GRIDS: raise ValueError("unsupported grid")
    payload = np.packbits(mask.reshape(-1) != 0, bitorder="big").tobytes()
    return HEADER.pack(b"SPB3", 3, 0, 32, session, sequence & 0xffffffff,
                       capture_ms & 0xffffffff, width, height, calibration_id, len(payload)) + payload
