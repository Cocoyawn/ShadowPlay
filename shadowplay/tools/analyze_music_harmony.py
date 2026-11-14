"""Build the accompaniment pitch guide from Moonlight's recorded pitches.

Development-only dependency: numpy. Input: decoded 16-bit PCM WAV.
Usage: python analyze_music_harmony.py decoded.wav
The game loads only generated GDScript data and needs no analysis runtime.
This is a spectral pitch guide, not a claim of a complete chord transcription.
"""
import json
from pathlib import Path
import sys
import wave
import numpy as np

with wave.open(sys.argv[1]) as source:
    rate = source.getframerate()
    music = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2")
    music = music.reshape(-1, source.getnchannels()).mean(axis=1) / 32768

size = 32768
window = np.hanning(size)
frequencies = np.fft.rfftfreq(size, 1 / rate)
step = 2.0
guide = []
for at in np.arange(0, len(music) / rate, step):
    strength = np.zeros(12)
    for offset in [0.0, 0.5, 1.0]:
        begin = int((at + offset) * rate)
        frame = music[begin:begin + size]
        if len(frame) < size:
            frame = np.pad(frame, (0, size - len(frame)))
        spectrum = abs(np.fft.rfft(frame * window))
        peaks = np.where((spectrum[1:-1] > spectrum[:-2]) &
                         (spectrum[1:-1] > spectrum[2:]))[0] + 1
        peaks = peaks[(frequencies[peaks] > 65) & (frequencies[peaks] < 850)]
        for index in peaks:
            midi = 69 + 12 * np.log2(frequencies[index] / 440)
            # Exclude broad string/noise energy between tempered notes.
            if abs(midi - round(midi)) > 0.3:
                continue
            strength[round(midi) % 12] += spectrum[index] ** 1.5
    order = np.argsort(strength)[::-1]
    if strength.max() < 0.05:
        guide.append(guide[-1] if guide else [8, 0, 3])
    else:
        notes = [int(i) for i in order[:4] if strength[i] >= strength.max() * 0.2]
        # Always offer at least three distinct pitch classes for varied phrases.
        guide.append(notes if len(notes) >= 3 else [int(i) for i in order[:3]])

target = Path(__file__).resolve().parents[1] / "godot/audio/moonlight_harmony.gd"
target.write_text("extends RefCounted\n# Generated pitch guide; see tools/analyze_music_harmony.py.\n"
                  f"const STEP_SECONDS := {step}\nconst PITCH_CLASSES := "
                  + json.dumps(guide) + "\n")
print(f"Wrote {len(guide)} pitch palettes to {target}")
