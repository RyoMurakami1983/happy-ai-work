# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26"]
# ///
"""Gentle Piano v1. Render an original stereo accompaniment without external samples."""

import argparse
import math
import wave
from importlib import import_module
from pathlib import Path


def render(seconds):
    np = import_module("numpy")
    sr = 44100
    frames = round(seconds * sr)
    bars = max(1, round((seconds - 4) * 44 / 139))
    beat = (seconds - 4) / (4 * bars) if seconds >= 8 else 139 / 176
    music = np.zeros((frames, 2), np.float32)
    rng = np.random.default_rng(812)

    def note(t0, m, vol, length=2.8):
        pos = round(t0 * sr)
        if pos >= frames:
            return
        t = np.arange(min(frames - pos, int(length * sr))) / sr
        hz = 440 * 2 ** ((m - 69) / 12)
        signal = np.zeros_like(t)
        for j, v in enumerate([1, 0.32, 0.13, 0.055, 0.021, 0.012], 1):
            ph = 2 * np.pi * t * hz * j * (1 + 0.00011 * j * j)
            signal += v * (np.sin(ph) + 0.43 * np.sin(ph * 1.0016)) * np.exp(-t * (1.2 + 0.31 * j) * (hz / 330) ** 0.18)
        signal *= vol * (1 - np.exp(-t * 115)) * np.minimum(1, (length - t) * 7)
        pan = 0.5 + (m - 60) / 130
        music[pos : pos + len(signal)] += signal[:, None] * np.array([np.sqrt(1 - pan), np.sqrt(pan)])

    chords = [
        [38, 50, 57, 61, 66, 69],
        [37, 49, 57, 64, 68, 71],
        [35, 47, 54, 62, 66, 69],
        [33, 45, 52, 59, 64, 69],
        [31, 43, 50, 59, 62, 66],
        [30, 42, 49, 57, 62, 66],
        [28, 40, 47, 55, 62, 66],
        [33, 45, 52, 59, 62, 64],
    ]
    motifs = [
        [73, 74, 76, 78],
        [76, 73, 71, 69],
        [71, 73, 74, 78],
        [76, 73, 69, 0],
        [71, 74, 78, 76],
        [74, 73, 69, 0],
        [67, 71, 74, 76],
        [73, 71, 69, 0],
    ]
    for bar in range(bars + 1):
        idx = bar % 8 if bar < bars else 0
        t = bar * beat * 4
        ch = chords[7] if bar == bars - 1 and bars > 1 else chords[idx]
        for k, off in enumerate([0, 0.48, 1, 1.5, 2.45, 3, 3.5]):
            if bar == bars and k > 3:
                break
            pitch = ch[[0, 2, 3, 4, 2, 5, 4][k]]
            note(t + off * beat + rng.uniform(0.005, 0.026), pitch, [0.54, 0.24, 0.28, 0.24, 0.18, 0.21, 0.16][k], 3.6)
        if bar % 8 in (0, 2, 4, 6) or bar % 44 in (7, 23, 31) or bar == bars:
            for j, off in enumerate([0.04, 1.52, 2, 3.05]):
                if bar == bars and j > 1:
                    break
                pitch = motifs[idx][j]
                if pitch:
                    note(t + off * beat, pitch, 0.31 if j == 0 else 0.24)
    for delay, g in [(0.051, 0.15), (0.093, 0.13), (0.17, 0.10), (0.274, 0.065)]:
        m = int(sr * delay)
        music[m:] += music[:-m, ::-1] * g
    fade = min(sr * 4, frames // 2)
    music[:sr] *= np.linspace(0.15, 1, sr)[:, None]
    music[-fade:] *= np.linspace(1, 0, fade)[:, None]
    music *= 0.62 / np.max(np.abs(music))
    return sr, (music * 32767).astype("<i2").tobytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New WAV file")
    parser.add_argument("--seconds", type=float, default=143)
    args = parser.parse_args()
    if args.output.exists() or args.output.suffix.lower() != ".wav":
        parser.error("Specify a new .wav file")
    if not math.isfinite(args.seconds) or args.seconds < 1:
        parser.error("Duration must be at least one second")
    sr, data = render(args.seconds)
    with args.output.open("xb") as stream, wave.open(stream, "wb") as audio:
        audio.setparams((2, 2, sr, 0, "NONE", ""))
        audio.writeframes(data)


if __name__ == "__main__":
    main()
