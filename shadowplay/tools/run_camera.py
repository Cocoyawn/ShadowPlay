"""Launch the brightness detector and Godot; D switches live/demo in the game."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def find_godot() -> str | None:
    executable = shutil.which("godot") or shutil.which("godot4")
    if executable:
        return executable
    for directory in (Path("/Applications"), Path.home() / "Applications", Path.home() / "Downloads"):
        candidate = directory / "Godot.app/Contents/MacOS/Godot"
        if candidate.is_file():
            return str(candidate)
    return None


def stop(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def monitor(game: subprocess.Popen, detector: subprocess.Popen) -> int:
    while game.poll() is None:
        result = detector.poll()
        if result is not None:
            if result == 0:
                return 0  # User quit the detector or a video reached EOF.
            print(
                f"识别进程已退出（代码 {result}），游戏保持打开。\n"
                "可在游戏窗口按 D 进入 Demo；正式模式需要相机数据。\n"
                "修复上方错误后，关闭游戏或按 Ctrl+C，再重新运行启动命令。",
                file=sys.stderr, flush=True,
            )
            while game.poll() is None:
                time.sleep(0.2)
            return result
        time.sleep(0.2)
    return game.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", default=find_godot(), help="Godot executable path")
    parser.add_argument("--source", help="camera index/name or video; default from detector config")
    parser.add_argument("--config", default=str(ROOT / "module/config.json"))
    parser.add_argument("--calibration-method", choices=("four-corner", "checkerboard"),
                        default="four-corner", help="screen geometry method")
    parser.add_argument("--background", default=str(ROOT / "module/background.png"))
    parser.add_argument("--grid", type=int, choices=(128, 256, 512), default=256)
    parser.add_argument("--port", type=int, default=7001)
    parser.add_argument("--calibration-id", type=int, default=1)
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--projection", action="store_true", help="hide reconstructed terrain for projector output")
    parser.add_argument("--recalibrate", action="store_true")
    args = parser.parse_args()
    if not args.godot:
        parser.error("Pass --godot /path/to/Godot")
    if not 1 <= args.port <= 65535 or not 1 <= args.calibration_id <= 0xffffffff:
        parser.error("invalid UDP port or calibration ID")
    try:
        import cv2  # noqa: F401: validate environment before opening the game
        import numpy  # noqa: F401
    except ImportError:
        parser.error("Run with: uv run --project module python tools/run_camera.py")
    game_command = [args.godot, "--path", str(ROOT / "godot"), "--",
                    f"--port={args.port}", f"--calibration={args.calibration_id}"]
    if args.fullscreen:
        game_command.append("--fullscreen")
    if args.projection:
        game_command.append("--profile=optical")
    detector_command = [sys.executable, "-u", str(ROOT / "module/run_shadow_detector.py"), "--godot",
                        "--config", args.config, "--background", args.background,
                        "--calibration-method", args.calibration_method,
                        "--grid", str(args.grid), "--godot-port", str(args.port),
                        "--calibration-id", str(args.calibration_id)]
    if args.source is not None:
        detector_command.extend(["--source", args.source])
    if args.recalibrate:
        detector_command.append("--recalibrate")
    game = detector = None
    try:
        game = subprocess.Popen(game_command, cwd=ROOT)
        time.sleep(0.8)
        if game.poll() is not None:
            return game.returncode
        detector = subprocess.Popen(detector_command, cwd=ROOT)
        print("Game: D live/demo; arrows move. Detector: R select region; C background; Q quit.", flush=True)
        return monitor(game, detector)
    except KeyboardInterrupt:
        return 0
    except OSError as exc:
        print(f"Cannot launch ShadowPlay: {exc}", file=sys.stderr)
        return 1
    finally:
        stop(detector)
        stop(game)


if __name__ == "__main__":
    raise SystemExit(main())
