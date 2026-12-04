"""Prepare mellow piano assets from the attributed Salamander MP3 recordings.

macOS: python3 tools/prepare_piano.py (uses the system afconvert decoder).
Other platforms can pass --decoded-dir with C3.wav, Fs3.wav, C4.wav,
Fs4.wav, C5.wav decoded to 24 kHz, 16-bit PCM; no Python dependencies.
Original recordings and licenses live in godot/audio/piano and CREDITS.md.
"""
import argparse
from array import array
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

ROOT = Path(__file__).resolve().parents[1] / "godot/audio/piano"
RATE = 24000
NOTES = ["C3", "Fs3", "C4", "Fs4", "C5"]


def prepare(note, decoded):
    with wave.open(str(decoded)) as source:
        assert source.getframerate() == RATE and source.getsampwidth() == 2
        channels = source.getnchannels()
        raw = array("h", source.readframes(source.getnframes()))
    if sys.byteorder != "little":
        raw.byteswap()
    # Preserve one microphone rather than cancelling phase-shifted stereo mics.
    mono = [sample / 32768 for sample in raw[::channels]]
    onset = next((i for i, x in enumerate(mono) if abs(x) > 0.0015), 0)
    mono = mono[max(0, onset - 72):]
    count = RATE * 3
    mono = (mono + [0.0] * count)[:count]
    for name, cutoff, attack in [("warm", 2300, 0.006), ("felt", 1450, 0.012)]:
        coefficient = 1 - math.exp(-math.tau * cutoff / RATE)
        first = second = 0.0
        samples = []
        for i, value in enumerate(mono):
            first += coefficient * (value - first)
            second += coefficient * (first - second)
            t = i / RATE
            fade_in = math.sin(min(1, t / attack) * math.pi / 2) ** 2
            fade_out = math.sin(min(1, (3 - t) / 1.2) * math.pi / 2) ** 2
            samples.append(second * fade_in * fade_out)
        gain = 0.58 / max(abs(x) for x in samples)
        pcm = array("h", (round(x * gain * 32767) for x in samples))
        if sys.byteorder != "little":
            pcm.byteswap()
        target = ROOT / f"{note}_{name}.wav"
        with wave.open(str(target), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(RATE)
            output.writeframes(pcm.tobytes())
        print(target.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decoded-dir", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="shadowplay-piano-") as temporary:
        for note in NOTES:
            decoded = (args.decoded_dir or Path(temporary)) / f"{note}.wav"
            if not args.decoded_dir:
                subprocess.run(["afconvert", str(ROOT / f"{note}.mp3"), str(decoded),
                                "-f", "WAVE", "-d", "LEI16@24000"], check=True)
            prepare(note, decoded)
