"""Assemble explicitly selected, local SDR clips using FFmpeg. Never replace an existing cut."""

import json
import math
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

FF = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]


def probe(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(path)
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
    ]))


def streams(info: dict, kind: str) -> list[dict]:
    return [s for s in info["streams"] if s["codec_type"] == kind and not s["disposition"]["attached_pic"]]


def check_video(info: dict) -> dict:
    video = streams(info, "video")[0]
    if video.get("color_transfer") in ("arib-std-b67", "smpte2084") or video.get("color_primaries") == "bt2020":
        raise ValueError("Handle HDR / wide gamut separately")
    if video.get("sample_aspect_ratio", "1:1") not in ("1:1", "0:1", "N/A"):
        raise ValueError("Normalize non-square pixels first")
    return video


def verify(output: Path, expected: int, fps: Fraction, size: tuple[int, int]) -> None:
    info = probe(output)
    v = check_video(info)
    a = streams(info, "audio")[0]
    if (v["width"], v["height"]) != size or int(v["nb_frames"]) != expected or Fraction(v["avg_frame_rate"]) != fps:
        raise ValueError("Unexpected video geometry or frame count")
    for s in (v, a):
        if abs(float(s["duration"]) - float(expected / fps)) > max(0.05, 1 / fps):
            raise ValueError("Unexpected stream duration")
    subprocess.run([*FF, "-i", str(output), "-map", "0", "-f", "null", "-"], check=True)


def assemble(plan: Path, output: Path) -> None:
    recipe = json.loads(plan.read_text(encoding="utf-8-sig"))
    fps = Fraction(str(recipe["fps"]))
    width, height = recipe["size"]
    if not 1 <= fps <= 120 or not all(type(d) is int and d > 0 and d % 2 == 0 for d in (width, height)):
        raise ValueError("Expected 1–120 fps and positive even dimensions")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if output.suffix.lower() != ".mp4" or not recipe["clips"]:
        raise ValueError("Provide clips and a new MP4 path")

    inputs: list[str] = []
    filters: list[str] = []
    pairs: list[str] = []
    total = 0
    index = 0
    photo_ranges: list[tuple[int, int]] = []
    for i, clip in enumerate(recipe["clips"]):
        photo = "photo" in clip
        if photo and any(k in clip for k in ("file", "visual", "start")):
            raise ValueError("Use just photo and frames for a still")
        start = float(clip.get("start", 0))
        count = clip["frames"]
        if not math.isfinite(start) or start < 0 or type(count) is not int or count < 1:
            raise ValueError(f"Invalid range in clip {i + 1}")
        duration = float(count / fps)
        source = (plan.parent / clip["photo" if photo else "file"]).resolve(strict=True)
        info = probe(source)
        original = check_video(info)
        if photo:
            if source.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                raise ValueError("Provide a JPEG or PNG still")
            # Keep the same music playing across adjacent stills.
            if photo_ranges and photo_ranges[-1][1] == total:
                photo_ranges[-1] = (photo_ranges[-1][0], total + count)
            else:
                photo_ranges.append((total, total + count))
            inputs.extend(["-loop", "1", "-framerate", str(fps), "-t", str(duration), "-i", str(source)])
        else:
            if start + duration > float(original.get("duration", info["format"].get("duration", 0))) + 1 / fps:
                raise ValueError(f"Short source in clip {i + 1}")
            inputs.extend(["-ss", str(start), "-t", str(duration), "-i", str(source)])
        audio_input = index
        video_input = f"{index}:{original['index']}"
        index += 1
        if "visual" in clip:
            replacement = (plan.parent / clip["visual"]).resolve(strict=True)
            video = check_video(probe(replacement))
            if (video["width"], video["height"]) != (width, height) or Fraction(video["avg_frame_rate"]) != fps:
                raise ValueError("Replacement format mismatch")
            if int(video["nb_frames"]) != count:
                raise ValueError("Replacement length mismatch")
            inputs.extend(["-i", str(replacement)])
            video_input = f"{index}:{video['index']}"
            index += 1

        filters.append(
            f"[{video_input}]setpts=PTS-STARTPTS,fps={fps},"
            f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p,trim=end_frame={count},"
            f"setpts=PTS-STARTPTS[v{i}]"
        )
        audio = streams(info, "audio")
        sound = f"[{audio_input}:{audio[0]['index']}]aresample=48000:async=1:first_pts=0" if audio else (
            "anullsrc=r=48000:cl=stereo"
        )
        samples = round((total + count) * 48000 / fps) - round(total * 48000 / fps)
        filters.append(
            f"{sound},aformat=sample_fmts=fltp:channel_layouts=stereo,apad,"
            f"atrim=end_sample={samples},asetpts=PTS-STARTPTS[a{i}]"
        )
        pairs.append(f"[v{i}][a{i}]")
        total += count

    filters.append("".join(pairs) + f"concat=n={len(pairs)}:v=1:a=1[v][live]")
    sound_map = "[live]"
    if "photo_bgm" in recipe:
        if not photo_ranges:
            raise ValueError("Photo music needs at least one photo")
        music = (plan.parent / recipe["photo_bgm"]).resolve(strict=True)
        if not streams(probe(music), "audio"):
            raise ValueError("Missing music stream")
        tracks = ["[live]"]
        for begin, end in photo_ranges:
            delay = round(begin * 48000 / fps)
            length = round(end * 48000 / fps) - delay
            fade = min(48000, length // 3)
            inputs.extend(["-stream_loop", "-1", "-t", str(length / 48000), "-i", str(music)])
            track = f"[music{index}]"
            filters.append(
                f"[{index}:a:0]aresample=48000,aformat=channel_layouts=stereo,atrim=end_sample={length},"
                f"asetpts=N/SR/TB,volume=0.25,afade=t=in:ns={fade},"
                f"afade=t=out:ss={length - fade}:ns={fade},adelay={delay}S:all=1{track}"
            )
            tracks.append(track)
            index += 1
        filters.append("".join(tracks) + f"amix=inputs={len(tracks)}:duration=first:normalize=0[a]")
        sound_map = "[a]"
    subprocess.run([
        *FF, *inputs, "-filter_complex", ";".join(filters), "-map", "[v]", "-map", sound_map,
        "-c:v", "libx264", "-crf", "17", "-preset", "fast", "-r", str(fps),
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output.absolute())
    ], check=True)
    verify(output.absolute(), total, fps, (width, height))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("assemble.py PLAN.json NEW.mp4")
    assemble(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
