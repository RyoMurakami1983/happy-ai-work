"""Structural migration checks; these do not claim model behavioral compliance."""

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class IntegratedPlanningDistributionTests(unittest.TestCase):
    def test_retired_skill_is_outside_plugin_discovery(self) -> None:
        active = list((ROOT / "plugins").glob("*/skills/implementation-plan/SKILL.md"))
        self.assertEqual(active, [])
        archive = ROOT / "archive/implementation-plan"
        self.assertFalse((archive / "SKILL.md").exists())
        manifest = json.loads((archive / "snapshot.json").read_text(encoding="utf-8"))
        for relative, expected in manifest["sha256"].items():
            with self.subTest(artifact=relative):
                self.assertEqual(hashlib.sha256((archive / relative).read_bytes()).hexdigest(), expected)

    def test_template_matches_relocated_asset(self) -> None:
        archive = ROOT / "archive/implementation-plan"
        current = ROOT / "plugins/happy-coding/skills/implement"
        self.assertEqual((current / "assets/plan.html").read_bytes(), (archive / "assets/plan.html").read_bytes())

    def test_distributed_examples_match_their_sources(self) -> None:
        for skill, kind, spec, output in (
            ("implement", "plan", "003_presentation.json", "003_plan/003_PLAN.html"),
            ("technical-design", "design", "presentation.json", "001_DESIGN.html"),
            ("to-prd", "prd", "005_presentation.json", "005_prd/005_PRD.html"),
        ):
            with self.subTest(skill=skill):
                current = ROOT / "plugins/happy-coding/skills" / skill
                example = current / "assets/example"
                script = current / f"scripts/render_{kind}.py"
                result = subprocess.run(
                    [sys.executable, script, example / spec, "--output", example / output, "--check"],
                    capture_output=True,
                    encoding="utf-8",
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
