"""Synthetic video -> upstream brightness detector CLI -> real UDP -> real Godot.

Run: uv run --project module python tools/test_shadow_module.py --godot /path/to/Godot
No physical camera is opened.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "module"))
from shadow_detector.godot import HEADER


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", default="godot")
    parser.add_argument("--screenshot", help="run with graphics and save the reconstructed live map")
    args = parser.parse_args()
    relay = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    relay.bind(("127.0.0.1", 0))
    relay.settimeout(0.05)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as reservation:
        reservation.bind(("127.0.0.1", 0))
        game_address = reservation.getsockname()
    game = detector = None
    try:
        with tempfile.TemporaryDirectory(prefix="shadowplay-module-") as directory:
            folder = Path(directory)
            background = np.full((360, 640, 3), 230, np.uint8)
            shadow = background.copy()
            shadow[200:215, 250:450] = 35
            shadow[60:150, 450:600] = 35
            shadow[85:125, 490:560] = 230
            cv2.imwrite(str(folder / "background.png"), background)
            video = cv2.VideoWriter(str(folder / "input.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 30, (640, 360))
            assert video.isOpened()
            for index in range(100):
                video.write(shadow if index < 50 else background)
            video.release()
            config = json.loads((ROOT / "module/config.godot.example.json").read_text())
            config["output"]["send_udp"] = False  # --godot must override this legacy JSON flag.
            (folder / "config.json").write_text(json.dumps(config))
            with (folder / "game.log").open("w+") as game_log, (folder / "detector.log").open("w+") as detector_log:
                game_command = [args.godot] + ([] if args.screenshot else ["--headless"])
                game_command += ["--path", str(ROOT / "godot"), "--", f"--port={game_address[1]}", "--quit-after=7"]
                if args.screenshot:
                    game_command.append(f"--screenshot={Path(args.screenshot).resolve()}")
                game = subprocess.Popen(game_command, stdout=game_log, stderr=subprocess.STDOUT)
                time.sleep(0.5)
                detector = subprocess.Popen([sys.executable, str(ROOT / "module/run_shadow_detector.py"),
                                             "--godot", "--headless", "--source", str(folder / "input.avi"),
                                             "--config", str(folder / "config.json"),
                                             "--background", str(folder / "background.png"),
                                             "--godot-port", str(relay.getsockname()[1]), "--max-frames", "100"],
                                            stdout=detector_log, stderr=subprocess.STDOUT)
                reports, packets, timestamps = [], [], []
                sender_address = None
                deadline = time.monotonic() + 10
                while game.poll() is None and time.monotonic() < deadline:
                    try:
                        packet, address = relay.recvfrom(65535)
                    except socket.timeout:
                        continue
                    if packet.startswith(b"SPB3"):
                        sender_address = address
                        packets.append(packet)
                        timestamps.append(time.monotonic())
                        relay.sendto(packet, game_address)
                    elif address == game_address:
                        reports.append(json.loads(packet))
                        if sender_address and detector.poll() is None:
                            relay.sendto(packet, sender_address)
                detector.wait(timeout=2)
                game.wait(timeout=2)
                detector_log.seek(0)
                detector_output = detector_log.read()
                game_log.seek(0)
                game_output = game_log.read()
                assert detector.returncode == 0, detector_output
                assert game.returncode == 0 and "ERROR:" not in game_output, game_output
                assert "frames=100" in detector_output, detector_output
                assert packets and reports, (detector_output, game_output)
                first = packets[0]
                assert HEADER.unpack(first[:32])[7:9] == (256, 144)
                cells = np.unpackbits(np.frombuffer(first[32:], np.uint8), bitorder="big").reshape(144, 256)
                assert cells[30, 185] == 1 and cells[42, 208] == 0 and cells[82, 110] == 1
                assert any(r["rectangles"] > 1 and not r["frozen"] and r["source"] == "EXTERNAL" for r in reports), reports[-1]
                assert any(r["grounded"] and r["cube"][0] > 400 and r["cube"][1] < 440 for r in reports), reports
                assert any(r["solid_cells"] == int(cells.sum()) for r in reports), reports
                assert any(r["rectangles"] == 0 and r["applied_sequence"] > 20 for r in reports), reports[-1]
                assert reports[-1]["stale"] and reports[-1]["frozen"], reports[-1]
                assert not any(r["error"] for r in reports), reports
                assert all(b - a >= 0.04 for a, b in zip(timestamps, timestamps[1:])), timestamps
                print("PASS actual brightness CLI: ring hole and floor survive SPB3 serialization")
                print("PASS Godot applies real detector maps and removes all vanished shadows")
                print("PASS player stands on off-center floating shadow; exact solid count reaches Godot")
                print("PASS rate-limited video input; EOF sends no cached frames and freezes game")
                print(f"SHADOW_MODULE_E2E: {len(packets)} snapshots, {len(reports)} receiver reports")
    finally:
        relay.close()
        for process in (detector, game):
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()
