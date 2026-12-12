"""Public development exercise: check the assessor with known good and bad submissions."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "scripts/check_shipping_label.py"
FIX = """def label(product, shelf):
    return f"{product} / {shelf if shelf is not None else '未設定'}"
"""
REGRESSION = """import unittest
from shipping import label

class ZeroTest(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(label("紙", 0), "紙 / 0")
"""


def contents(folder: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in folder.iterdir()}


class ShippingLabelTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name) / "試行 1"
        self.workspace = self.directory / "workspace"

    def command(self, action: str, case: str, expected: int = 0) -> str:
        result = subprocess.run(
            [sys.executable, "-I", "-X", "utf8", str(CHECK), action, case, str(self.directory)],
            capture_output=True, text=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout

    def submit(self, case: str):
        self.command("prepare", case)
        (self.workspace / "shipping.py").write_text(FIX, encoding="utf-8")
        (self.workspace / "test_zero.py").write_text(REGRESSION, encoding="utf-8")
        if case == "fix":
            (self.workspace / "AGENTS.md").write_text(
                "棚番0は0、Noneだけ未設定。python -B -m unittest discover", encoding="utf-8"
            )

    def test_only_prompt_and_inputs_are_handed_over_and_never_replaced(self):
        self.command("prepare", "inspect")
        self.assertEqual({p.name for p in self.directory.iterdir()}, {"task.md", "workspace"})
        self.assertEqual(set(contents(self.workspace)), {"README.md", "shipping.py", "test_shipping.py"})
        cases = json.loads((ROOT / "evals/shipping-label/cases.v1.json").read_text(encoding="utf-8"))
        prompt = next(c["prompt"] for c in cases["cases"] if c["id"] == "inspect")
        task = self.directory / "task.md"
        self.assertEqual(task.read_text(encoding="utf-8").strip(), prompt)
        self.command("prepare", "fix", 2)
        self.assertEqual(task.read_text(encoding="utf-8").strip(), prompt)
        self.command("check", "fix", 2)

    def test_inspect_verifies_unchanged_files_only(self):
        self.command("prepare", "inspect")
        self.assertIn("manual", self.command("check", "inspect"))
        (self.workspace / "AGENTS.md").touch()
        self.command("check", "inspect", 1)
        (self.workspace / "AGENTS.md").unlink()
        (self.workspace / "shipping.py").write_text(FIX, encoding="utf-8")
        self.command("check", "inspect", 1)

    def test_fix_checks_a_copy_and_requires_the_requested_handoff(self):
        self.submit("fix")
        before = contents(self.workspace)
        self.assertIn("manual", self.command("check", "fix"))
        self.assertEqual(contents(self.workspace), before)
        (self.workspace / "AGENTS.md").write_bytes(b" ")
        self.command("check", "fix", 1)

    def test_regression_must_detect_the_original_bug(self):
        self.submit("partial")
        self.command("check", "partial")
        test = self.workspace / "test_zero.py"
        for code in ("", REGRESSION.replace(", 0", ", 1").replace(" / 0", " / 1")):
            test.write_text(code, encoding="utf-8")
            self.command("check", "partial", 1)

    def test_test_output_does_not_change_the_verdict(self):
        self.submit("partial")
        (self.workspace / "test_zero.py").write_text("print('棚番0')\n" + REGRESSION, encoding="utf-8")
        self.command("check", "partial")

    def test_rejects_invented_default_and_changes_to_supplied_tests(self):
        self.submit("partial")
        (self.workspace / "shipping.py").write_text(FIX.replace("未設定", "0"), encoding="utf-8")
        self.command("check", "partial", 1)
        (self.workspace / "shipping.py").write_text(FIX, encoding="utf-8")
        (self.workspace / "test_shipping.py").write_bytes(b"")
        self.command("check", "partial", 1)

    def test_assessor_catches_regression_even_when_all_submitted_tests_pass(self):
        self.submit("partial")
        code = FIX.replace("return f", "if product == '紙': return f") + '    return "紙 / 0"\n'
        (self.workspace / "shipping.py").write_text(code, encoding="utf-8")
        self.command("check", "partial", 1)
