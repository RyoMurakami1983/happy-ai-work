"""Check offline app icon comparisons and the two skill entry points."""

import base64
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "plugins/happy-coding/skills"
COMPARE = SKILLS / "app-icon-design/scripts/compare.py"


class AppSkillsTest(unittest.TestCase):
    def test_entry_points(self):
        for skill, ref in (("app-naming", "search"), ("app-icon-design", "delivery")):
            folder = SKILLS / skill
            content = (folder / "SKILL.md").read_text(encoding="utf-8")
            link = f"references/{ref}.md"
            self.assertIn(f"]({link})", content)
            self.assertTrue((folder / link).is_file())
            self.assertIn(f"name: {skill}\n", content)

    def test_same_filename_in_different_rounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            icons = [Path(tmp) / folder / "02.svg" for folder in ("before", "after")]
            for radius, path in enumerate(icons, start=1):
                path.parent.mkdir()
                path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg"><circle r="{radius}"/></svg>')
            output = Path(tmp) / "comparison.html"
            subprocess.run([sys.executable, COMPARE, "--out", output, *icons], check=True)
            page = output.read_text(encoding="utf-8")
            self.assertLess(page.index("01 · 02.svg"), page.index("02 · 02.svg"))
            self.assertNotIn(str(icons[0].parent), page)

    def test_offline_comparison_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "02 & 04.svg"
            svg = b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="8" height="8"/></svg>'
            source.write_bytes(svg)
            output = Path(tmp) / "comparison.html"
            command = [sys.executable, str(COMPARE), "--out", str(output), str(source)]
            subprocess.run(command, check=True)
            page = output.read_text(encoding="utf-8")
            self.assertIn("02 &amp; 04.svg", page)
            self.assertIn(base64.b64encode(svg).decode(), page)
            for size in (16, 24, 32, 48):
                self.assertEqual(page.count(f'width="{size}"'), 2)
            output.write_text("user content", encoding="utf-8")
            result = subprocess.run(command, capture_output=True, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(output.read_text(encoding="utf-8"), "user content")
            self.assertEqual(source.read_bytes(), svg)
