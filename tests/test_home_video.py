"""Portable assembly, optional VEGAS integration and shared catalog checks."""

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
