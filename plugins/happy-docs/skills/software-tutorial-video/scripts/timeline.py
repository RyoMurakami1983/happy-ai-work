"""Prepare reusable tracks from one local project. No video dependencies."""

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
# Candidates only. Proper names and local terminology need the project glossary.
LATIN = r"A-Za-zＡ-Ｚａ-ｚ"
AUTO = (
    rf"\d+(?:[.．]\d+)?[ 　]?(?:[{LATIN}]+|[％%℃°㎜㎏])"
    rf"|[{LATIN}][{LATIN}\d]*(?:[-_/・][{LATIN}\d]+)*"
    r"|[一-龯々]{1,8}(?:工場|製作所|株式会社|支店|事業所|駅|町|市|さん)"
)


def candidates(text: str, glossary: dict[str, str]) -> dict[str, str]:
    """Match literal project words first, then likely names, codes and units in remaining text."""
    words = sorted(glossary, key=len, reverse=True)
    if any(not key or not isinstance(glossary[key], str) for key in words):
        raise ValueError("確認語と読みは文字列で指定してください")
    known = "|".join(map(re.escape, words))
    result = {}
    for match in re.finditer(known + "|" + AUTO if known else AUTO, text):
        word = match.group()
        result[word] = glossary.get(word, "")
    return result


def pronunciation(scene: dict, terms: dict[str, str], apply: bool) -> str:
    """An explicit sentence overrides optional glossary substitutions. Never change display text."""
    text = scene["voice"]
    if "reading" in scene:
        return scene["reading"]
    if not apply or not terms:
        return text
    pattern = "|".join(map(re.escape, sorted(terms, key=len, reverse=True)))
    return re.sub(pattern, lambda m: terms[m.group()] or m.group(), text)


def snapshot(project: dict, glossary: dict, root: Path, out: Path, clips: list[dict]) -> None:
    """Make a replayable timeline referring to the actual takes, with no TTS needed."""
    data: dict = {**project, "readings": glossary, "segments": [s.copy() for s in project["segments"]]}
    for key in ("dictionaries", "tts", "applyReadings"):
        data.pop(key, None)
    for key in ("screen", "music", "font"):
        if data.get(key):
            source = root / data[key]
            data[key] = os.path.relpath(source, out) if source.drive == out.resolve().drive else str(source)
    for clip in clips:
        scene = data["segments"][clip["number"] - 1]
        scene.update(voiceFile=clip["file"], voiceDuration=clip["duration"])
    save(out / "timeline.json", data)


def stamp(seconds: float) -> str:
    seconds_int, ms = divmod(round(seconds * 1000), 1000)
    minutes, sec = divmod(seconds_int, 60)
    hours, minute = divmod(minutes, 60)
    return f"{hours:02}:{minute:02}:{sec:02},{ms:03}"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path: Path, data) -> None:
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def digest(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create_track(path: Path, clips: list[dict], seconds: float) -> None:
    """The existing assembler reopens the PCM file and checks every byte, including gaps."""
    cmd = [sys.executable, "-B", str(SCRIPTS / "check_narration.py"), str(path), "--create", "--seconds", str(seconds)]
    for clip in clips:
        cmd.extend(["--clip", str(clip["voiceStart"]), str(path.parent / clip["file"])])
    subprocess.run(cmd, check=True)


def generate(text: Path, target: Path, config: dict, python: Path) -> None:
    cmd = [str(python), "-B", str(SCRIPTS / "narrate.py"), str(text), str(target)]
    for option in ("speed", "speaker", "style", "model"):
        if option in config:
            cmd.append(f"--{option}={config[option]}")
    subprocess.run(cmd, check=True)


def speech(scene: dict, config: dict, root: Path, wav: Path, python: Path | None, cache: dict) -> str:
    """Carry only verified WAVs forward. A changed script must not silently reuse an old take."""
    spoken = scene.get("reading", scene["voice"]).strip()
    if not spoken:
        raise ValueError("読み上げ原稿が空です")
    script = wav.with_suffix(".txt")
    script.write_text(spoken, encoding="utf-8")
    if "voiceFile" in scene:
        source = root / scene["voiceFile"]
        if source.with_suffix(".txt").read_text(encoding="utf-8-sig").strip() != spoken:
            raise ValueError(f"原稿が異なります。録り直すか voiceFile を外してください {source.name}")
        shutil.copyfile(source, wav)
        return ""
    key = digest([spoken, config, checksum(SCRIPTS / "narrate.py")])
    if key in cache:
        source, expected = cache[key]
        if source.is_file() and checksum(source) == expected:
            shutil.copyfile(source, wav)
            return key
    if not python:
        raise ValueError("未収録の文があります。--tts-python または voiceFile を指定してください")
    generate(script, wav, config, python)
    cache[key] = wav, checksum(wav)
    return key


def history(previous: Path | None) -> tuple[set[str], dict]:
    if not previous:
        return set(), {}
    approved = {
        item["id"]
        for item in load(previous / "review.json")
        if item.get("approved") is True
        and digest([item["voice"], item["spoken"], item["terms"], item["sha256"]]) == item["id"]
    }
    cache = {}
    for clip in load(previous / "tracks.json"):
        if clip["synthesis"]:
            cache[clip["synthesis"]] = (previous / "voice" / f"{clip['number']:03}.wav", clip["sha256"])
    return approved, cache


def validate(project: dict) -> None:
    seconds = project["seconds"]
    if not math.isfinite(seconds) or seconds <= 0 or not project["segments"]:
        raise ValueError("動画の長さと場面を指定してください")
    end = 0
    for i, scene in enumerate(project["segments"], 1):
        start = scene["start"]
        if not end <= start < scene["end"] <= seconds or not scene["caption"].strip():
            raise ValueError(f"場面 {i} の字幕または時刻が不正です")
        end = scene["end"]
        click = scene.get("click")
        if click is not None and not start <= click < end:
            raise ValueError(f"場面 {i} のクリックが表示区間外です")
        if not scene.get("voice", "").strip():
            if any(k in scene for k in ("voiceFile", "reading", "voiceStart")):
                raise ValueError(f"場面 {i} の voice がありません")
            continue
        if not 0 <= scene.get("voiceStart", start) < seconds or not -60 <= scene.get("gainDb", 0) <= 24:
            raise ValueError(f"場面 {i} の音声の時刻またはゲインが不正です")
        if "voiceFile" not in scene and not project.get("credit", "").strip():
            raise ValueError("音声合成のクレジットを指定してください")


def prepare(src: Path, out: Path, previous: Path | None = None, python: Path | None = None) -> dict:
    """Make a fresh project run. Keep human decisions separate from technical checks."""
    project = load(src)
    validate(project)
    root = src.resolve().parent
    approved, cache = history(previous)
    glossary = {}
    for name in project.get("dictionaries", []):
        glossary.update(load(root / name))
    glossary.update(project.get("readings", {}))
    config = project.get("tts", {}).copy()
    if "model" in config:
        config["model"] = str((root / config["model"]).resolve())
        config["modelHash"] = checksum(Path(config["model"]))
    out.mkdir(parents=True, exist_ok=True)
    if out.is_symlink() or any(out.iterdir()):
        raise FileExistsError(f"出力先は新規または空のフォルダーを指定してください {out}")
    (out / "voice").mkdir()
    subtitles, clips, checks = [], [], {}
    rate = None
    end_frame = 0
    for i, scene in enumerate(project["segments"], 1):
        subtitles.append(f"{i}\n{stamp(scene['start'])} --> {stamp(scene['end'])}\n{scene['caption']}\n")
        if not scene.get("voice", "").strip():
            continue
        wav = out / "voice" / f"{i:03}.wav"
        text = scene["voice"]
        terms = candidates(text, {**glossary, **scene.get("readings", {})})
        spoken = pronunciation(scene, terms, project.get("applyReadings", False))
        if spoken != text:
            scene["reading"] = spoken
        key = speech(scene, config, root, wav, python, cache)
        at = scene.get("voiceStart", scene["start"])
        with wave.open(str(wav), "rb") as audio:
            rate = rate or audio.getframerate()
            if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, rate):
                raise ValueError("音声は同一サンプルレートのモノラル16bit PCMで統一してください")
            frames = audio.getnframes()
            if not frames or not any(audio.readframes(frames)):
                raise ValueError(f"場面 {i} の音声が無音です")
            if round(at * rate) < end_frame:
                raise ValueError(f"場面 {i} の音声が重複しています")
            end_frame = round(at * rate) + frames
            if end_frame > round(project["seconds"] * rate):
                raise ValueError(f"場面 {i} の音声が動画の末尾を越えます")
        sha = checksum(wav)
        clip = dict(
            number=i,
            voiceStart=at,
            duration=frames / rate,
            gainDb=scene.get("gainDb", 0),
            file=f"voice/{i:03}.wav",
            sha256=sha,
            synthesis=key,
        )
        clips.append(clip)
        if terms or scene.get("review") or "reading" in scene:
            token = digest([text, scene.get("reading", text), terms, sha])
            if token not in checks:
                checks[token] = dict(
                    id=token, approved=token in approved, voice=text, spoken=spoken, sha256=sha, terms=terms, scenes=[]
                )
            checks[token]["scenes"].append(i)
    (out / "titles.srt").write_text("\n".join(subtitles), encoding="utf-8")
    if clips:
        create_track(out / "narration.wav", clips, project["seconds"])
    snapshot(project, glossary, root, out, clips)
    save(out / "tracks.json", clips)
    save(out / "review.json", list(checks.values()))
    pending = [check for check in checks.values() if not check["approved"]]
    return dict(project=project, clips=clips, pending=pending)
