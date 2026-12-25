"""Chapter a local CFR edit, check decoded timestamps and publish an offline storyboard."""

import base64
import html
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def inspect(path: Path) -> dict:
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_chapters", "-show_streams", "-of", "json", str(path)
    ]))


def entries(rows: list, count: int) -> list[tuple[int, str]]:
    result = []
    last = -1
    for row in rows:
        frame, title = row["frame"], row["title"].strip()
        if type(frame) is not int or not last < frame < count or not title or len(title.splitlines()) != 1:
            raise ValueError("Expected increasing frame numbers and one-line titles")
        if title.endswith(chr(92)):
            raise ValueError("A trailing backslash continues the metadata line")
        result.append((frame, title))
        last = frame
    return result


def finish(source: Path, notes: Path, directory: Path) -> None:
    video = next(s for s in inspect(source)["streams"] if s["codec_type"] == "video")
    fps, count = Fraction(video["avg_frame_rate"]), int(video["nb_frames"])
    plan = json.loads(notes.read_text(encoding="utf-8-sig"))
    chapters = entries(plan["chapters"], count)
    highlights = entries(plan.get("highlights", []), count)
    if not chapters or chapters[0][0] != 0:
        raise ValueError("Begin the first chapter at frame zero")

    def ms(frame: int) -> int:
        return round(frame * 1000 / fps)

    metadata = [";FFMETADATA1"]
    for i, (frame, title) in enumerate(chapters):
        end = chapters[i + 1][0] if i + 1 < len(chapters) else count
        escaped = "".join(("\\" if c in "\\;#=" else "") + c for c in title)
        metadata.extend(["[CHAPTER]", "TIMEBASE=1/1000", f"START={ms(frame)}", f"END={ms(end)}", f"title={escaped}"])

    directory.mkdir()
    movie = directory / "family.mp4"
    ff = ["ffmpeg", "-v", "error", "-xerror", "-n"]
    subprocess.run([
        *ff, "-i", str(source), "-f", "ffmetadata", "-i", "pipe:0",
        "-map", "0:v:0", "-map", "0:a:0", "-map_chapters", "1", "-c", "copy", "-movflags", "+faststart", str(movie)
    ], input=("\n".join(metadata) + "\n").encode(), check=True)
    info = inspect(movie)
    for (frame, title), saved in zip(chapters, info["chapters"], strict=True):
        if saved["tags"]["title"] != title or abs(float(saved["start_time"]) - ms(frame) / 1000) > 0.002:
            raise ValueError("Chapter mismatch")
    for stream in info["streams"]:
        if stream["codec_type"] in ("video", "audio") and abs(float(stream["duration"]) - count / fps) > 0.05:
            raise ValueError("Stream duration mismatch")
    subprocess.run([*ff, "-i", str(movie), "-map", "0:a:0", "-f", "null", "-"], check=True)
    times = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=best_effort_timestamp_time",
        "-of", "csv=p=0", str(movie)
    ]).splitlines()
    pts = [line.split(b",")[0] for line in times if line[:1].isdigit()]
    if len(pts) != count or any(abs(float(t) - i / fps) > 0.25 / fps for i, t in enumerate(pts)):
        raise ValueError("Check frame count and presentation timestamps")
    page = [
        '<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
        "<title>見どころと絵コンテ</title><style>body{font:16px/1.7 sans-serif;max-width:960px;",
        "margin:auto;padding:1em;background:#fffaf1;color:#24333c}a{color:#165163}",
        "section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:1em}",
        "img{width:100%;display:block;border-radius:8px}</style><h1>見どころと絵コンテ</h1>",
        '<a href="family.mp4">本編を再生</a>',
    ]
    for heading, points in [("章", chapters), ("見どころ", highlights)]:
        if not points:
            continue
        page.append(f"<h2>{heading}</h2><section>")
        for frame, title in points:
            seconds = float(frame / fps)
            image = subprocess.check_output([
                *ff, "-ss", f"{seconds:.9f}", "-i", str(movie), "-frames:v", "1", "-vf", "scale=480:-2",
                "-c:v", "mjpeg", "-threads", "1", "-f", "image2pipe", "-"
            ])
            if not image.startswith(b"\xff\xd8"):
                raise ValueError("Missing thumbnail")
            stamp = f"{int(seconds) // 60:02}:{int(seconds) % 60:02}"
            page.append(
                f'<a href="family.mp4#t={seconds:.6f}"><img alt="" src="data:image/jpeg;base64,'
                f'{base64.b64encode(image).decode()}">{stamp}　{html.escape(title)}</a>'
            )
        page.append("</section>")
    (directory / "index.html").write_text("\n".join(page) + "</html>", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("finish.py EDIT.mp4 NOTES.json NEW_DIRECTORY")
    finish(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]), Path(sys.argv[3]).absolute())
