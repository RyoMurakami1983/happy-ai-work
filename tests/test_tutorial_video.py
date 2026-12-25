"""Tests use synthetic speech substitutes. No external accounts or speech models."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from contextlib import chdir
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/happy-docs/skills/software-tutorial-video/scripts"
sys.path.insert(0, str(SCRIPTS))
timeline = import_module("timeline")
candidates, prepare, stamp = timeline.candidates, timeline.prepare, timeline.stamp


def integration_font() -> str:
    if explicit := os.getenv("TUTORIAL_FONT"):
        return explicit
    for name in ("ffmpeg", "ffprobe"):
        tool = shutil.which(name)
        if not tool or Path(tool).resolve().is_relative_to(ROOT):
            raise unittest.SkipTest(f"requires {name} outside the checkout")
    if not find_spec("PIL"):
        raise unittest.SkipTest("requires Pillow")
    fonts = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts"
    candidates = [
        fonts / "NotoSansJP-Regular.otf",
        fonts / "NotoSansJP-VF.ttf",
        fonts / "meiryo.ttc",
        fonts / "YuGothM.ttc",
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"),
    ]
    font = next((path for path in candidates if path.is_absolute() and path.is_file()), None)
    if font is None:
        raise unittest.SkipTest("no Japanese system font found, set TUTORIAL_FONT")
    encoders = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-encoders"])
    if b"libx264 " not in encoders or b" aac " not in encoders:
        raise unittest.SkipTest("requires libx264 and AAC encoders")
    return str(font)


class TimelineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "scene.wav"
        self.source.with_suffix(".txt").write_text("受付IDを確認。", encoding="utf-8")
        self.write_wav(500)
        self.project: dict = {
            "seconds": 2,
            "credit": "音声提供",
            "readings": {"受付": "うけつけ"},
            "segments": [
                {
                    "start": 0,
                    "end": 0.8,
                    "caption": "受付",
                    "voiceFile": "scene.wav",
                    "voice": "受付IDを確認。",
                    "voiceStart": 0.2,
                },
                {"start": 0.8, "end": 2, "caption": "完了"},
            ],
        }

    def write_wav(self, level):
        with wave.open(str(self.source), "wb") as f:
            f.setparams((1, 2, 24000, 0, "NONE", ""))
            f.writeframes(level.to_bytes(2, "little") * 18000)

    def run_project(self, name="run", previous=None):
        src = self.root / "input.json"
        src.write_text(json.dumps(self.project), encoding="utf-8")
        return prepare(src, self.root / name, previous=previous)

    def test_failed_inspection_never_publishes_a_final_movie(self):
        app = import_module("make_video")
        out = self.root / "run"
        src = self.root / "input.json"
        src.write_text(
            json.dumps({"seconds": 2, "segments": [{"start": 0, "end": 2, "caption": "手順"}]}), encoding="utf-8"
        )

        def render(graphics, run, root, folder, target):
            target.write_bytes(b"unverified")

        with (
            patch.object(sys, "argv", ["make_video", str(src), str(out), "--mode", "final"]),
            patch.object(app, "Graphics"),
            patch.object(app, "render", side_effect=render),
            patch.object(app, "inspection", side_effect=ValueError("failed inspection")),
        ):
            self.assertEqual(app.main(), 1)
        self.assertFalse((out / "final.mp4").exists())

    def test_click_boundary(self):
        self.project["segments"][0]["click"] = 0.8
        with self.assertRaisesRegex(ValueError, "クリック"):
            self.run_project()

    def test_evidence_paging_and_paths(self):
        evidence = import_module("evidence").evidence
        qc = self.root / "qc"
        qc.mkdir()
        parts = [f"part-{n}.wav" for n in range(9)]
        for name in parts:
            (qc / name).write_bytes(self.source.read_bytes())
        movie = dict(seconds=90, frames=2700, width=1280, height=720, decoded=True, images=[], listen=parts)
        report = dict(pcmClips=5, pending=0, movies=dict(preview=movie))
        path = qc / "report.json"
        path.write_text(json.dumps(report), encoding="utf8")
        self.assertEqual(evidence(self.root, 1)["report"]["files"], parts[:8])
        self.assertEqual(len(evidence(self.root, 2)["audio"]), 1)
        with self.assertRaises(ValueError):
            evidence(self.root, 3)
        for name in parts[:2]:
            (qc / name).write_bytes(bytes(384044))
        self.assertEqual(evidence(self.root, 1)["report"]["files"], parts[:1])
        parts[0] = "../scene.wav"
        path.write_text(json.dumps(report), encoding="utf8")
        with self.assertRaises(ValueError):
            evidence(self.root, 1)

    def test_candidates_preserve_units_longest_match_and_context(self):
        terms = candidates("受付番号はＡＢ-12、0.1 kg。受付番号", {"受付番号": "うけつけばんごう", "受付": "うけつけ"})
        self.assertEqual(terms, {"受付番号": "うけつけばんごう", "ＡＢ-12": "", "0.1 kg": ""})
        self.assertEqual(candidates("確認します。", {}), {})

    def test_narration_may_cross_caption_but_not_overlap_other_audio(self):
        run = self.run_project()
        self.assertEqual(len(run["pending"]), 1)
        self.assertEqual(run["pending"][0]["terms"], {"受付": "うけつけ", "ID": ""})
        with wave.open(str(self.root / "run/narration.wav")) as f:
            self.assertEqual(f.readframes(4800), bytes(9600))
            self.assertEqual(f.readframes(18000), b"\xf4\x01" * 18000)
            self.assertEqual(f.readframes(48000), bytes(50400))
        self.project["segments"][1].update(voiceFile="scene.wav", voice="受付IDを確認。")
        with self.assertRaisesRegex(ValueError, "重複"):
            self.run_project("bad")

    def test_approval_is_bound_to_actual_sound_and_expected_reading(self):
        self.run_project()
        previous = self.root / "run"
        path = previous / "review.json"
        records = json.loads(path.read_text(encoding="utf-8"))
        self.assertIs(records[0]["approved"], False)
        records[0]["approved"] = True
        path.write_text(json.dumps(records), encoding="utf-8")
        self.project["segments"][0]["caption"] = "別の字幕"
        self.assertFalse(self.run_project("same", previous)["pending"])
        self.project["readings"]["受付"] = "うけつけまどぐち"
        self.assertTrue(self.run_project("changed", previous)["pending"])
        self.project["readings"]["受付"] = "うけつけ"
        self.write_wav(501)
        self.assertTrue(self.run_project("other", previous)["pending"])

    def test_refuse_overwrite_stale_source_and_silent_audio(self):
        self.run_project()
        with self.assertRaises(FileExistsError):
            self.run_project()
        self.project["segments"][0]["reading"] = "変更"
        with self.assertRaisesRegex(ValueError, "原稿"):
            self.run_project("stale")
        self.project["segments"][0].pop("reading")
        self.write_wav(0)
        with self.assertRaisesRegex(ValueError, "無音"):
            self.run_project("silent")

    def test_invalid_timings_and_fallback_no_audio(self):
        self.project["segments"] = [{"start": 0, "end": 3, "caption": "手順"}]
        with self.assertRaises(ValueError):
            self.run_project()
        self.project["segments"][0]["end"] = 2
        self.assertFalse(self.run_project("nosound")["pending"])
        self.assertEqual(stamp(59.9999), "00:01:00,000")
        self.assertEqual(stamp(3600.456), "01:00:00,456")

    def test_glossary_override_and_snapshot_can_replay_without_original(self):
        (self.root / "words.json").write_text(json.dumps({"受付": "別", "ID": "あいでぃー"}), encoding="utf-8")
        self.project.update(dictionaries=["words.json"], applyReadings=True)
        self.project["segments"][0]["readings"] = {"ID": "アイディー"}
        self.source.with_suffix(".txt").write_text("うけつけアイディーを確認。", encoding="utf-8")
        run = self.run_project()
        self.assertEqual(run["pending"][0]["spoken"], "うけつけアイディーを確認。")
        self.assertEqual(run["pending"][0]["voice"], "受付IDを確認。")
        self.write_wav(0)
        replay = prepare(self.root / "run/timeline.json", self.root / "replay")
        self.assertEqual(run["pending"], replay["pending"])

    def test_tts_cache_reuses_only_unchanged_intact_audio(self):
        scene = self.project["segments"][0]
        scene.pop("voiceFile")
        self.project["segments"][1].update(voice="製品の登録。", voiceStart=1.1, review=True)

        def synth(text, target, config, python):
            target.write_bytes(self.source.read_bytes())

        src = self.root / "input.json"
        src.write_text(json.dumps(self.project), encoding="utf-8")
        with patch("timeline.generate", side_effect=synth) as generate:
            first = prepare(src, self.root / "one", python=Path("mock"))
            self.assertEqual(generate.call_count, 2)
            scene["reading"] = "うけつけアイディーを確認。"
            src.write_text(json.dumps(self.project), encoding="utf-8")
            second = prepare(src, self.root / "two", self.root / "one", Path("mock"))
            self.assertEqual(generate.call_count, 3)
            self.assertNotEqual(first["pending"][0]["id"], second["pending"][0]["id"])
            (self.root / "two/voice/002.wav").write_bytes(b"invalid")
            prepare(src, self.root / "three", self.root / "two", Path("mock"))
            self.assertEqual(generate.call_count, 4)

    def test_identical_takes_group_and_modified_review_does_not_approve(self):
        self.project["segments"][1].update(voice="受付IDを確認。", voiceFile="scene.wav", voiceStart=1.0)
        run = self.run_project()
        self.assertEqual(len(run["pending"]), 1)
        self.assertEqual(run["pending"][0]["scenes"], [1, 2])
        item = run["pending"][0]
        item.update(approved=True, voice="書き換え")
        (self.root / "run/review.json").write_text(json.dumps([item]), encoding="utf-8")
        self.assertTrue(self.run_project("second", self.root / "run")["pending"])

    def test_real_media_review_then_final_and_muted_output(self):
        # Windows can search the current directory before PATH for child processes.
        self.enterContext(chdir(self.root))
        paths = [p for p in os.get_exec_path() if Path(p).is_absolute() and not Path(p).resolve().is_relative_to(ROOT)]
        self.enterContext(patch.dict(os.environ, PATH=os.pathsep.join(paths)))
        probe = import_module("media").probe

        font = integration_font()
        screen = self.root / "screen.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-f",
                "lavfi",
                "-i",
                "color=white:s=640x360:d=2:r=25",
                "-f",
                "lavfi",
                "-i",
                "sine=d=2",
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                str(screen),
            ],
            check=True,
        )
        Graphics = import_module("graphics").Graphics

        self.project.update(screen=screen.name, fps=25, font=font)
        steps = dict(self.project, endLabel="完了")
        intro = dict(steps, introLabel="目的", segments=[{"caption": "タイトル"}, *steps["segments"]])
        before, after = Graphics(self.root, steps), Graphics(self.root, intro)
        for index in (0, 1):
            self.assertEqual(before.band(640, 48, index, 1), after.band(640, 48, index + 1, 1))
        self.assertNotEqual(before.band(640, 48, 0, 1), after.band(640, 48, 0, 1))

        def cli(name, *options):
            src = self.root / "input.json"
            src.write_text(json.dumps(self.project), encoding="utf-8")
            return subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(SCRIPTS / "make_video.py"),
                    str(src),
                    str(self.root / name),
                    *options,
                ],
                capture_output=True,
            )

        (self.root / "first").mkdir()
        check = cli("first", "--mode", "final")
        self.assertEqual(check.returncode, 2, check.stderr)
        self.assertFalse((self.root / "first/final.mp4").exists())
        self.assertTrue((self.root / "first/review.mp4").is_file())
        with wave.open(str(self.root / "first/review.wav")) as review:
            review.setpos(9600)
            self.assertEqual(review.readframes(18000), b"\xf4\x01" * 18000)
        path = self.root / "first/review.json"
        records = json.loads(path.read_text(encoding="utf-8"))
        records[0]["approved"] = True
        path.write_text(json.dumps(records), encoding="utf-8")
        final = cli("second", "--mode", "final", "--previous", str(self.root / "first"))
        self.assertEqual(final.returncode, 0, final.stderr)
        self.assertFalse((self.root / "second/review.mp4").exists())
        streams = probe(self.root / "second/final.mp4")["streams"]
        self.assertEqual(len(streams), 2)
        qc = self.root / "second/qc"
        info = json.loads((qc / "report.json").read_text(encoding="utf-8"))["movies"]["final"]
        self.assertEqual(info["frames"], 50)
        self.assertTrue((qc / info["images"][0]).is_file())
        self.assertTrue((qc / info["listen"][0]).is_file())
        self.assertNotEqual(cli("second").returncode, 0)
        self.assertEqual(streams[0]["height"], 408)
        self.project["segments"] = [dict(start=0, end=2, caption="手順")]
        muted = cli("silent")
        self.assertEqual(muted.returncode, 0, muted.stderr)
        self.assertEqual(len(probe(self.root / "silent/preview.mp4")["streams"]), 1)
        self.assertFalse(list((self.root / "silent/qc").glob("*.wav")))

        # Matroska often exposes duration only on the container.
        mkv = self.root / "screen.mkv"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-i", str(screen), "-an", "-c:v", "copy", str(mkv)], check=True
        )
        self.project["screen"] = mkv.name
        converted = cli("container")
        self.assertEqual(converted.returncode, 0, converted.stderr)
        self.assertEqual(probe(self.root / "container/preview.mp4")["streams"][0]["nb_frames"], "50")
        self.project["seconds"] = 4
        self.assertNotEqual(cli("short").returncode, 0)
