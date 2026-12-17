"""Make review assets from the encoded deliverables, without touching the masters."""

import math
import subprocess
import wave
from pathlib import Path

from media import FF, probe
from timeline import load, save


def audio_parts(movie: Path, out: Path, seconds: float) -> list[str]:
    """Decode once, preserving the last partial chunk and every sample between chunks."""
    command = [*FF, "-i", str(movie), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    samples = subprocess.check_output(command)
    if abs(len(samples) / 32000 - seconds) > 0.08 or not any(samples):
        raise ValueError(f"音声の長さまたは無音を確認してください {movie.name}")
    names = []
    size = 12 * 32000
    for number, start in enumerate(range(0, len(samples), size), 1):
        path = out / f"{movie.stem}-{number:03}.wav"
        with path.open("xb") as f, wave.open(f, "wb") as dst:
            dst.setparams((1, 2, 16000, 0, "NONE", ""))
            dst.writeframes(samples[start : start + size])
        names.append(path.name)
    return names


def sheets(movie: Path, out: Path, frames: list[int]) -> list[str]:
    names = []
    for pos in range(0, len(frames), 8):
        page = frames[pos : pos + 8]
        cols = min(2, len(page))
        selected = "+".join(f"eq(n\\,{i})" for i in page)
        filters = f"select={selected},scale=512:-2,tile={cols}x{math.ceil(len(page) / cols)}"
        path = out / f"{movie.stem}-{pos // 8 + 1:03}.jpg"
        subprocess.run([*FF, "-i", str(movie), "-vf", filters, "-frames:v", "1", "-q:v", "2", str(path)], check=True)
        if not path.stat().st_size:
            raise ValueError("一覧画像が空です")
        names.append(path.name)
    return names


def inspection(out: Path, run: dict, mode: str, rendered: Path | None = None) -> None:
    """Collect evidence after PCM comparison, stream validation and full decode succeed."""
    qc = out / "qc"
    qc.mkdir()
    report = {"pcmClips": len(run["clips"]), "pending": len(run["pending"]), "movies": {}}
    for name in ("review", mode):
        target = rendered if name == mode and rendered else out / f"{name}.mp4"
        if not target.is_file() or name in report["movies"]:
            continue
        streams = probe(target)["streams"]
        video = next(s for s in streams if s["codec_type"] == "video")
        seconds = float(video["duration"])
        count = int(video["nb_frames"])
        if name == "review":
            times = [s["voiceStart"] for s in load(out / "review-tracks.json")]
        else:
            times = [(s["start"] + s["end"]) / 2 for s in run["project"]["segments"]]
            times.extend(s["click"] for s in run["project"]["segments"] if s.get("click") is not None)
        frames = sorted({min(count - 1, max(0, round(t * count / seconds))) for t in times})
        audio = any(s["codec_type"] == "audio" for s in streams)
        report["movies"][name] = dict(
            seconds=seconds,
            frames=count,
            width=video["width"],
            height=video["height"],
            decoded=True,
            selectedFrames=frames,
            images=sheets(target, qc, frames),
            listen=audio_parts(target, qc, seconds) if audio else [],
        )
    save(qc / "report.json", report)
    print(f"照合・デコード済み　原音 {len(run['clips'])}件　読み未承認 {len(run['pending'])}件　{qc / 'report.json'}")
