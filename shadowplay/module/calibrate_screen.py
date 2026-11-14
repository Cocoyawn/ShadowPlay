"""Standalone camera-region calibration; the same editor is available with R at runtime."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2

from run_shadow_detector import load_config, select_region
from shadow_detector.camera import (
    DEFAULT_CAMERA_HEIGHT,
    DEFAULT_CAMERA_WIDTH,
    open_source,
    print_camera_devices,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Select the four corners of the projected game area")
    parser.add_argument("--config", default="config.json", help="JSON configuration to update")
    parser.add_argument("--source", help="auto, camera index/name, or video path; overrides config")
    parser.add_argument("--list-cameras", action="store_true", help="show camera names and indices, then exit")
    args = parser.parse_args()

    config_path = Path(args.config)
    read_path = config_path if config_path.exists() else Path("config.example.json")
    config = load_config(read_path)
    camera_cfg = config.get("camera", {})
    internal_keywords = tuple(camera_cfg.get("internal_name_keywords", ("integrated", "built-in", "builtin", "internal", "内置", "集成")))
    if args.list_cameras:
        print_camera_devices(internal_keywords, str(camera_cfg.get("preferred_name", "")))
        return
    source = args.source if args.source is not None else str(camera_cfg.get("source", "auto"))
    capture = open_source(
        source,
        preferred_name=str(camera_cfg.get("preferred_name", "")),
        internal_keywords=internal_keywords,
    )
    requested_width = int(camera_cfg.get("width", DEFAULT_CAMERA_WIDTH))
    requested_height = int(camera_cfg.get("height", DEFAULT_CAMERA_HEIGHT))
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, requested_width)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, requested_height)
    try:
        ok, sample_frame = capture.read()
        if not ok:
            raise RuntimeError("Camera/source stopped delivering frames after resolution setup")
        actual_height, actual_width = sample_frame.shape[:2]
        print(f"Capture resolution: {actual_width}x{actual_height} (requested {requested_width}x{requested_height})")
        if actual_width < requested_width or actual_height < requested_height:
            print("Warning: source resolution is below the requested size; rectification may upscale the image without adding detail.")
        corners = select_region(
            capture,
            bool(config.get("output", {}).get("mirror", False)),
            config.get("screen", {}).get("corners"),
        )
    finally:
        capture.release()

    if corners is None:
        print("Region selection cancelled; configuration was not changed.")
        return
    config.setdefault("screen", {})["corners"] = corners
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Recognition region saved to {config_path}.")
    print("Run the detector with --recalibrate because the camera geometry has changed.")


if __name__ == "__main__":
    main()

