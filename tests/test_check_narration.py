"""Regression coverage for misaligned PCM narration."""

import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "plugins/happy-docs/skills/software-tutorial-video/scripts/check_narration.py"


class NarrationTest(unittest.TestCase):
    def test_fractional_start_and_one_byte_shift(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "scene.wav"
            track = Path(tmp) / "track.wav"
            data = b"\x12\x34" * 120
            with wave.open(str(source), "wb") as wav:
                wav.setparams((1, 2, 24000, 0, "NONE", "NONE"))
                wav.writeframes(data)
            cmd = [sys.executable, str(CHECK), str(track), "--seconds", "18", "--clip", "17.4", str(source)]
            subprocess.run([*cmd, "--create"], check=True, capture_output=True)
            with wave.open(str(track), "rb") as wav:
                self.assertEqual(wav.readframes(417600), bytes(835200))
                self.assertEqual(wav.readframes(120), data)
            with wave.open(str(track), "wb") as wav:
                wav.setparams((1, 2, 24000, 0, "NONE", "NONE"))
                wav.writeframes(bytes(835199) + data + bytes(28801 - len(data)))
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("PCM mismatch at 17.400s", result.stderr)

    def test_reject_partial_pcm_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "scene.wav"
            track = Path(tmp) / "track.wav"
            with wave.open(str(source), "wb") as wav:
                wav.setparams((1, 2, 24000, 0, "NONE", "NONE"))
                wav.writeframes(b"\x12\x34\x56")
            cmd = [sys.executable, str(CHECK), str(track), "--seconds", "1", "--clip", "0", str(source)]
            result = subprocess.run([*cmd, "--create"], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(track.exists())
