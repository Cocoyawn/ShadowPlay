"""Rebuild ShadowPlay's original, deterministic ambient loop and glass chimes.

Python standard library only. Assets are stereo/mono 24 kHz PCM WAV, with
sample-periodic ambience and soft envelopes; no downloaded recordings.
"""
from array import array
from pathlib import Path
import math
import sys
import wave

RATE = 24000
TAU = math.tau
OUTPUT = Path(__file__).resolve().parents[1] / "godot" / "audio"


def write(name, channels, samples):
    pcm = array("h", (round(max(-1.0, min(1.0, x)) * 32767) for x in samples))
    if sys.byteorder != "little":
        pcm.byteswap()
    with wave.open(str(OUTPUT / name), "wb") as output:
        output.setnchannels(channels)
        output.setsampwidth(2)
        output.setframerate(RATE)
        output.writeframes(pcm.tobytes())
    print(f"Created {name}: {len(pcm) / channels / RATE:.1f}s")


def bell(t, frequency):
    if t < 0 or t > 3.5:
        return 0.0
    envelope = (1 - math.exp(-t * 380)) * math.exp(-t * 2.7)
    end = min(1.0, (3.5 - t) / 0.15)
    tone = (math.sin(TAU * frequency * t)
            + 0.30 * math.sin(TAU * frequency * 2 * t) * math.exp(-t * 3)
            + 0.12 * math.sin(TAU * frequency * 3 * t) * math.exp(-t * 7))
    return envelope * end * tone * 0.42


def ambience():
    duration = 32
    count = RATE * duration
    left = array("f", [0.0]) * count
    right = array("f", [0.0]) * count
    # C / G / D / E / A: open, consonant voicing, without a driving beat.
    for voice, frequency in enumerate([130.8128, 195.9977, 293.6648, 329.6276, 440.0]):
        base = round(frequency * duration) / duration
        detune = (1 if voice % 2 else -1) / duration
        for i in range(count):
            t = i / RATE
            breath = 0.70 + 0.30 * math.sin(TAU * t / duration + voice * 1.3)
            level = 0.042 * breath
            left[i] += level * (math.sin(TAU * base * t + voice) + 0.17 * math.sin(TAU * base * 2 * t))
            right[i] += level * (math.sin(TAU * (base + detune) * t + voice + 0.22) + 0.17 * math.sin(TAU * base * 2 * t))
    # Sparse, distant notes with circular echoes, including tails across the seam.
    for when, frequency, pan in [(2, 659.255, -0.5), (8.5, 587.330, 0.4), (15, 783.991, -0.2), (23, 440, 0.6), (28, 523.251, -0.4)]:
        for delay, gain in [(0, 0.12), (0.37, 0.045), (0.81, 0.025), (1.43, 0.012)]:
            for i in range(int(RATE * 3.5)):
                sample = bell(i / RATE, frequency) * gain
                index = (round((when + delay) * RATE) + i) % count
                left[index] += sample * (1 - pan) * 0.5
                right[index] += sample * (1 + pan) * 0.5
    write("moonlit_ambience.wav", 2, (value for pair in zip(left, right) for value in pair))


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    ambience()
    for name, frequency in [("c", 523.251), ("d", 587.330), ("e", 659.255), ("g", 783.991), ("a", 880.0)]:
        write(f"glass_{name}.wav", 1, (bell(i / RATE, frequency) + 0.10 * bell(i / RATE - 0.19, frequency) for i in range(RATE * 4)))
