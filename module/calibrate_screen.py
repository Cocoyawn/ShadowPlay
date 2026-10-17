"""Standalone camera-region calibration; the same editor is available with R at runtime."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2

from run_shadow_detector import load_config, select_region
from shadow_detector.camera import open_source, print_camera_devices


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
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, int(camera_cfg.get("width", 1280)))
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, int(camera_cfg.get("height", 720)))
    try:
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

