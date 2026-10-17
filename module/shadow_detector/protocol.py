from __future__ import annotations

import json
import socket
import time

import cv2

from .core import ShadowObservation


class UdpPublisher:
    """Publishes compact contour packets for Godot/Unity/Pygame consumers."""

    def __init__(self, host: str, port: int) -> None:
        self.address = (host, port)
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sequence = 0

    def close(self) -> None:
        self.socket.close()

    def publish(self, observation: ShadowObservation) -> None:
        height, width = observation.mask.shape[:2]
        objects = []
        normalized = observation.normalized_polygons()
        normalized_holes = observation.normalized_holes()
        if not normalized_holes:
            normalized_holes = [[] for _ in normalized]
        for index, (contour, polygon, holes) in enumerate(zip(observation.contours, normalized, normalized_holes)):
            x, y, box_width, box_height = cv2.boundingRect(contour)
            moments = cv2.moments(contour)
            raw_holes = observation.holes[index] if index < len(observation.holes) else []
            for hole in raw_holes:
                hole_moments = cv2.moments(hole)
                for key in ("m00", "m10", "m01"):
                    moments[key] -= hole_moments[key]
            if moments["m00"] > 0:
                center = [moments["m10"] / moments["m00"] / width, moments["m01"] / moments["m00"] / height]
            else:
                center = [(x + box_width / 2) / width, (y + box_height / 2) / height]
            object_data = {
                    "polygon": polygon,
                    "center": [round(center[0], 5), round(center[1], 5)],
                    "area": round(max(0.0, float(moments["m00"])) / (width * height), 6),
                    "bbox": [
                        round(x / width, 5),
                        round(y / height, 5),
                        round(box_width / width, 5),
                        round(box_height / height, 5),
                    ],
                }
            if holes:
                object_data["holes"] = holes
            objects.append(object_data)
        packet = {
            "type": "shadow_contours",
            "version": 1,
            "sequence": self.sequence,
            "timestamp": time.time(),
            "frame_size": [width, height],
            "objects": objects,
        }
        self.sequence += 1
        payload = json.dumps(packet, separators=(",", ":")).encode("utf-8")
        # Keep one UDP datagram below the practical 64 KiB limit.
        if len(payload) <= 60_000:
            self.socket.sendto(payload, self.address)

