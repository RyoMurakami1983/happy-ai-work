"""Local-only FFmpeg operations. Original media and the previous output remain untouched."""

import json
import math
import subprocess
from collections.abc import Iterable
from pathlib import Path

from graphics import Graphics
from timeline import create_track, save

FF = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]
H264 = ["-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p"]
AAC = ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]


def probe(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(path)
    cmd = ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]
    return json.loads(subprocess.check_output(cmd))


def verify(path: Path, frames: int, fps: int, sound: bool) -> None:
    streams = probe(path)["streams"]
    video = [s for s in streams if s["codec_type"] == "video"]
    audio = [s for s in streams if s["codec_type"] == "audio"]
    if len(video) != 1 or int(video[0]["nb_frames"]) != frames or len(audio) != int(sound):
        raise ValueError(f"映像・音声トラックが不足または不一致です {path}")
    if any(abs(float(s["duration"]) - frames / fps) > 0.04 for s in video + audio):
        raise ValueError(f"再生時間が一致しません {path}")
    subprocess.run([*FF, "-i", str(path), "-map", "0", "-f", "null", "-"], check=True)


def encode(pixels: Iterable[bytes], size: str, fps: int, target: Path, audio: Path | None = None) -> None:
    cmd = [*FF, "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", size, "-r", str(fps), "-i", "pipe:0"]
    if audio:
        cmd.extend(["-i", str(audio), *AAC])
    with subprocess.Popen([*cmd, *H264, str(target)], stdin=subprocess.PIPE) as process:
        assert process.stdin is not None
        with process.stdin:
            for frame in pixels:
                process.stdin.write(frame)
        if process.wait():
            raise ValueError(f"動画を書き出せません {target.name}")


def mix(
    out: Path,
    name: str,
    clips: list[dict],
    seconds: float,
    music: Path | None = None,
    gain: float = -20,
    fade: float = 1,
) -> Path:
    """Keep gain processing downstream of sample-for-sample validation."""
    target = out / f"{name}-mix.wav"
    inputs, graph = [], []
    if clips:
        inputs += ["-i", str(out / f"{name}.wav")]
        effects = ["aresample=48000"]
        for clip in clips:
            start = clip["voiceStart"]
            end = start + clip["duration"]
            effects.append(f"volume={float(clip['gainDb'])}dB:enable='gte(t,{start})*lt(t,{end})'")
        effects.append("pan=stereo|FL=0.7071*c0|FR=0.7071*c0")
        graph.append("[0:a]" + ",".join(effects) + "[voice]")
    if music:
        if not -90 <= gain <= 0 or not 0 <= fade <= seconds / 2:
            raise ValueError("BGM のゲインまたはフェード時間が不正です")
        source = probe(music)
        if not any(s["codec_type"] == "audio" for s in source["streams"]):
            raise ValueError("BGMの音声がありません")
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        graph.append(
            f"[{int(bool(clips))}:a:0]aresample=48000,atrim=duration={seconds},"
            f"aformat=channel_layouts=stereo,volume={gain}dB"
            + (f",afade=t=in:d={fade},afade=t=out:st={seconds - fade}:d={fade}" if fade else "")
            + "[music]"
        )
    stream = (
        "[voice][music]amix=inputs=2:normalize=0:duration=first,"
        if music and clips
        else ("[music]" if music else "[voice]")
    )
    graph.append(stream + "alimiter=limit=0.79:attack=5:release=90:level=0:latency=1[a]")
    subprocess.run(
        [
            *FF,
            *inputs,
            "-filter_complex",
            ";".join(graph),
            "-map",
            "[a]",
            "-ar",
            "48000",
            "-c:a",
            "pcm_s24le",
            str(target),
        ],
        check=True,
    )
    return target


def review(graphics: Graphics, run: dict, out: Path) -> None:
    fps = 10
    clips = {clip["number"]: clip for clip in run["clips"]}
    pending = run["pending"]
    if not pending:
        return
    samples, lengths = [], []
    frames = 0
    for check in pending:
        original = clips[check["scenes"][0]]
        length = math.ceil((original["duration"] + 1.0) * fps)
        samples.append({**original, "voiceStart": frames / fps + 0.4})
        lengths.append(length)
        frames += length
    save(out / "review-tracks.json", samples)
    create_track(out / "review.wav", samples, frames / fps)
    audio = mix(out, "review", samples, frames / fps)

    def cards():
        for index, (check, count) in enumerate(zip(pending, lengths, strict=True), 1):
            at = clips[check["scenes"][0]]["voiceStart"]
            pixels = graphics.card(check, index, len(pending), at)
            for _ in range(count):
                yield pixels

    encode(cards(), "1280x720", fps, out / "review.mp4", audio)
    verify(out / "review.mp4", frames, fps, True)


def render(graphics: Graphics, run: dict, root: Path, out: Path, target: Path) -> None:
    project = run["project"]
    source = root / project["screen"]
    metadata = probe(source)
    streams = metadata["streams"]
    screen = next((s for s in streams if s["codec_type"] == "video"), None)
    if not screen:
        raise ValueError("画面映像がありません")
    width, height = screen["width"], screen["height"]
    fps, seconds = project.get("fps", 30), project["seconds"]
    if type(fps) is not int or not 1 <= fps <= 120:
        raise ValueError("fps は1〜120の整数で指定してください")
    frames = round(seconds * fps)
    duration = screen.get("duration")
    if duration in (None, "", "N/A"):
        duration = metadata.get("format", {}).get("duration")
    if duration in (None, "", "N/A"):
        raise ValueError("画面映像の再生時間を取得できません")
    if not frames or not math.isfinite(float(duration)) or float(duration) + 0.5 / fps < seconds:
        raise ValueError("画面映像の時間が足りません")
    band = project.get("bandHeight", round(width * 0.075 / 2) * 2)
    reserved = project.get("reservedBand", False)
    if not isinstance(reserved, bool) or width % 2 or height % 2 or band % 2 or not 0 < band < height:
        raise ValueError("画面と字幕帯のサイズを偶数で指定してください")
    header = out / "header.mp4"
    encode(graphics.bands(width, band, fps, frames), f"{width}x{band}", fps, header)
    music = root / project["music"] if project.get("music") else None
    inputs = ["-i", str(source), "-i", str(header)]
    if music or run["clips"]:
        audio = mix(
            out,
            "narration",
            run["clips"],
            seconds,
            music,
            project.get("musicDb", -20),
            project.get("fade", min(1, seconds / 2)),
        )
        inputs += ["-i", str(audio)]
    graph = f"[0:v:0]setpts=PTS-STARTPTS,fps={fps},setsar=1[screen];"
    graph += "[screen][1:v]overlay=shortest=1[v]" if reserved else "[1:v][screen]vstack=shortest=1[v]"
    mapping = ["-map", "[v]"]
    if music or run["clips"]:
        mapping += ["-map", "2:a", *AAC]
    subprocess.run(
        [*FF, *inputs, "-filter_complex", graph, *mapping, *H264, "-t", str(seconds), str(target)], check=True
    )
    verify(target, frames, fps, bool(music or run["clips"]))
