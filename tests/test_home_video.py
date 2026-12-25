"""Portable assembly, optional VEGAS integration and shared catalog checks."""

import array
import cmath
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "plugins/happy-docs/skills/home-video"
ASSEMBLE = SKILL / "scripts/assemble.py"
VEGAS = SKILL / "scripts/vegas.ps1"


class HomeVideoTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_photo_music_stops_and_restarts_between_video_clips(self):
        ff = ["ffmpeg", "-nostdin", "-v", "error"]
        if b"libx264 " not in subprocess.check_output([*ff, "-encoders"]):
            self.skipTest("requires libx264")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run([
                *ff, "-f", "lavfi", "-i", "color=blue:s=160x90:r=25:d=1",
                "-f", "lavfi", "-i", "sine=frequency=440:d=1", "-c:v", "libx264", str(root / "live.mp4")
            ], check=True)
            subprocess.run([
                *ff, "-f", "lavfi", "-i", "color=red:s=160x90", "-frames:v", "1",
                "-threads", "1", str(root / "still.png")
            ], check=True)
            subprocess.run([
                *ff, "-f", "lavfi", "-i", "sine=frequency=1000:d=0.4", str(root / "song.wav")
            ], check=True)
            photo = {"photo": "still.png", "frames": 25}
            live = {"file": "live.mp4", "frames": 25}
            recipe = {"size": [160, 90], "fps": 25, "clips": [photo, photo, live, photo, live]}
            plan, out = root / "plan.json", root / "trip.mp4"
            plan.write_text(json.dumps(dict(recipe, photo_bgm="song.wav")), encoding="utf-8")
            subprocess.run([sys.executable, str(ASSEMBLE), str(plan), str(out)], check=True)
            pcm = array.array("h")
            pcm.frombytes(subprocess.check_output([
                *ff, "-i", str(out), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"
            ]))
            # Measure both tones independently, including across the first two photos.
            for center, music in [(1, True), (2.5, False), (3.5, True), (4.5, False)]:
                start = int(center * 8000) - 800
                window = pcm[start:start + 1600]
                self.assertEqual(len(window), 1600)
                for hz, present in [(1000, music), (440, not music)]:
                    level = abs(sum(s * cmath.exp(-2j * cmath.pi * hz * i / 8000)
                                    for i, s in enumerate(window))) / len(window)
                    with self.subTest(center=center, hz=hz):
                        if present:
                            self.assertGreater(level, 100)
                        else:
                            self.assertLess(level, 10)

    def test_catalog_matches_contact_sheets(self):
        with (SKILL / "assets/presets.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        numbers = [int(r["Number"]) for r in rows]
        self.assertEqual(numbers, [i for i in range(1, 978) if i != 648])
        self.assertEqual(len({(r["Plugin"], r["Index"]) for r in rows}), len(rows))
        for n, row in zip(numbers, rows, strict=True):
            self.assertEqual(row["Sheet"], f"{(n - 1) // 20 * 20 + 1:03}.jpg")
            self.assertTrue((SKILL / "assets" / row["Sheet"]).is_file())

    @unittest.skipUnless(shutil.which("pwsh"), "requires PowerShell")
    def test_missing_vegas(self):
        with tempfile.TemporaryDirectory() as temp:
            check = subprocess.check_output(
                ["pwsh", "-NoProfile", "-File", str(VEGAS), "-Directory", temp, "-Action", "Render"]
            )
            self.assertIn(b"Fallback", check)
            self.assertFalse(list(Path(temp).iterdir()))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_assemble_without_vegas(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ff = ["ffmpeg", "-nostdin", "-v", "error"]
            if b"libx264 " not in subprocess.check_output([*ff, "-encoders"]):
                self.skipTest("requires libx264")
            first, second = root / "朝.mp4", root / "portrait.mp4"
            subprocess.run([
                *ff, "-f", "lavfi", "-i", "color=red:s=160x90:r=25:d=1",
                "-f", "lavfi", "-i", "sine=frequency=440:d=1", "-c:v", "libx264", str(first)
            ], check=True)
            subprocess.run([
                *ff, "-f", "lavfi", "-i", "color=blue:s=90x160:r=25:d=1", "-c:v", "libx264", str(second)
            ], check=True)
            sources = first.read_bytes(), second.read_bytes()
            plan = root / "plan.json"
            cuts = [{"file": first.name, "start": 0.2, "frames": 15}, {"file": second.name, "frames": 10}]
            plan.write_text(json.dumps({"size": [160, 90], "fps": 25, "clips": cuts}), encoding="utf-8")
            out = root / "family.mp4"
            cmd = [sys.executable, str(ASSEMBLE), str(plan), str(out)]
            subprocess.run(cmd, check=True)
            pixels = subprocess.check_output([
                *ff, "-i", str(out), "-pix_fmt", "rgb24", "-f", "rawvideo", "-"
            ])
            self.assertEqual(len(pixels), 160 * 90 * 3 * 25)
            self.assertGreater(pixels[0], 220)
            self.assertLess(max(pixels[-3:]), 12)
            self.assertGreater(pixels[-80 * 3 + 2], 220)
            audio = subprocess.check_output([*ff, "-i", str(out), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"])
            self.assertGreater(max(audio[2000:6000]), 50)
            self.assertFalse(any(audio[12000:15000]))
            before = out.read_bytes()
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(before, out.read_bytes())
            self.assertEqual(sources, (first.read_bytes(), second.read_bytes()))

            # A silent event must stay silent until the closing photos.
            photo = root / "記念写真.png"
            subprocess.run([*ff, "-i", str(first), "-frames:v", "1", "-threads", "1", str(photo)], check=True)
            cuts = [{"file": second.name, "frames": 25}, {"photo": photo.name, "frames": 40}]
            recipe = {"size": [160, 90], "fps": 25, "clips": cuts, "photo_bgm": first.name}
            plan.write_text(json.dumps(recipe), encoding="utf-8")
            edit = root / "edit.mp4"
            subprocess.run([*cmd[:-1], str(edit)], check=True)
            notes, dest = root / "notes.json", root / "finished"
            chapters = [{"frame": 0, "title": "式"}, {"frame": 25, "title": "写真 #1"}]
            marks = [{"frame": 30, "title": "<思い出>"}]
            notes.write_text(json.dumps({"chapters": chapters, "highlights": marks}), encoding="utf-8")
            finish = [sys.executable, str(SKILL / "scripts/finish.py"), str(edit), str(notes), str(dest)]
            subprocess.run(finish, check=True)
            page = (dest / "index.html").read_text(encoding="utf-8")
            self.assertEqual(page.count("data:image/jpeg;base64,"), 3)
            self.assertIn("&lt;思い出&gt;", page)
            self.assertIn("family.mp4#t=1.000000", page)
            self.assertNotEqual(subprocess.run(finish, capture_output=True).returncode, 0)
            chapters[0]["title"] = "開会" + chr(92)
            notes.write_text(json.dumps({"chapters": chapters}), encoding="utf-8")
            invalid = root / "invalid"
            self.assertNotEqual(subprocess.run([*finish[:-1], str(invalid)], capture_output=True).returncode, 0)
            self.assertFalse(invalid.exists())
            sound = subprocess.check_output([
                *ff, "-i", str(dest / "family.mp4"), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"
            ])
            self.assertFalse(any(sound[:14000]))
            self.assertGreater(max(sound[24000:30000]), 50)
