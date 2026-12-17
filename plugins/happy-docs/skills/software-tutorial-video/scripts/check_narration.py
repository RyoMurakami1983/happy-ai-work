"""Assemble or verify a lossless PCM narration track against timed source clips."""

import argparse
import wave
from decimal import Decimal
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", type=Path)
    parser.add_argument("--seconds", type=Decimal, required=True)
    parser.add_argument("--clip", nargs=2, action="append", required=True, metavar=("START", "WAV"))
    parser.add_argument("--create", action="store_true", help="Create a new WAV before verifying")
    args = parser.parse_args()
    if not args.seconds.is_finite() or args.seconds <= 0:
        parser.error("Invalid duration")
    with wave.open(args.clip[0][1], "rb") as first:
        fmt = first.getnchannels(), first.getsampwidth(), first.getframerate()
    channels, width, rate = fmt
    size = channels * width
    frames = round(args.seconds * rate)
    silence = (b"\x80" if width == 1 else b"\x00") * size
    expected = bytearray(silence * frames)
    end = 0
    for seconds, path in args.clip:
        start = Decimal(seconds)
        if not start.is_finite() or start < 0:
            parser.error(f"Invalid start: {seconds}")
        offset = round(start * rate)
        with wave.open(path, "rb") as src:
            if (src.getnchannels(), src.getsampwidth(), src.getframerate()) != fmt:
                parser.error(f"PCM format mismatch: {path}")
            count = src.getnframes()
            if offset < end or not count or offset + count > frames:
                parser.error(f"Overlapping, empty or out-of-range clip: {path}")
            # wave rounds the frame count down. Read past it to catch a partial final frame.
            data = src.readframes(count + 1)
            if len(data) != count * size or data == silence * count:
                parser.error(f"Truncated or silent clip: {path}")
            end = offset + count
            expected[offset * size : end * size] = data
    if args.create:
        with args.track.open("xb") as output, wave.open(output, "wb") as dst:
            dst.setparams((*fmt, frames, "NONE", "NONE"))
            dst.writeframes(expected)
    with wave.open(str(args.track), "rb") as track:
        if (track.getnchannels(), track.getsampwidth(), track.getframerate(), track.getnframes()) != (*fmt, frames):
            parser.error("Track format or duration mismatch")
        actual = track.readframes(frames + 1)
    if len(actual) != len(expected):
        parser.error("Invalid PCM track length")
    if actual != expected:
        index = next(i for i, (a, b) in enumerate(zip(actual, expected, strict=True)) if a != b)
        parser.error(f"PCM mismatch at {index // size / rate:.3f}s (byte {index})")
    print(f"Verified {len(args.clip)} clips and gaps, {frames} PCM frames")


if __name__ == "__main__":
    main()
