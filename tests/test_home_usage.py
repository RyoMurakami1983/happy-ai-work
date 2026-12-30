import importlib.util
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/happy-core/skills/configure-codex-home-agents-and-hooks/scripts"
SPEC = importlib.util.spec_from_file_location("usage_bootstrap", SCRIPTS/"usage_bootstrap.py")
assert SPEC and SPEC.loader
usage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(usage)


class HomeUsageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.home = self.base / "home with spaces"
        self.profile = self.base / "settings.json"
        self.profile.write_text('{"version":1,"projects":[]}')

    def run_cli(self, *args, fail=False):
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS/"home_bootstrap.py"),
                            "--usage-profile", str(self.profile), *args],
                           env=dict(os.environ, CODEX_HOME=str(self.home)),
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(bool(r.returncode), fail, r.stderr)
        return r.stdout

    def test_packaged_scripts_match(self):
        for name in ("codex_usage.py", "codex_common_hook.py"):
            self.assertEqual((ROOT/"scripts"/name).read_text(encoding="utf-8"),
                             (SCRIPTS/name).read_text(encoding="utf-8"))

    def test_history_only_has_no_hook_or_catalog_changes(self):
        preview = self.run_cli("--dry-run", "--show-full", "--usage-only")
        self.assertFalse(self.home.exists())
        code = preview.split("plan_hash: ")[1].strip()
        self.run_cli("--apply", code, "--usage-only")
        self.assertIn("unchanged", self.run_cli("--usage-only"))
        files = [p.name for p in self.home.rglob("*") if p.is_file()]
        self.assertEqual(files, ["codex_usage.py"])

    def test_merged_hooks(self):
        cmd = "python codex_common_hook.py settings"
        custom = {"hooks": [{"type": "command", "command": "echo existing"}]}
        old = {"hooks": {"SessionStart": [custom], "Stop": [custom]}}
        text = usage.merge_hooks(json.dumps(old), cmd)
        self.assertEqual(usage.merge_hooks(text, cmd), text)
        hooks = json.loads(text)["hooks"]
        self.assertEqual(hooks["SessionStart"][0], custom)
        self.assertEqual(hooks["Stop"], [custom])
        self.assertEqual(len(hooks["SessionStart"]), 2)
        self.assertEqual(len(hooks["SessionEnd"]), 1)
        hooks["SessionEnd"] *= 2
        with self.assertRaises(ValueError):
            usage.merge_hooks(json.dumps({"hooks": hooks}), cmd)

    def test_verify_only_never_installs_missing_history(self):
        self.home.mkdir()
        self.run_cli("--usage-only", "--existing-runtime", str(self.home), fail=True)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_duplicate_projects_and_individual_hooks(self):
        for name in ("app", "copy"):
            (self.base/name).mkdir()
        rows = [{"path": name, "key": "checked"} for name in ("app", "copy")]
        with patch.object(usage, "identity", return_value=("checked", "repo")):
            with self.assertRaisesRegex(ValueError, "Duplicate project"):
                usage.learning_roots(rows, self.base)
            folder = self.base/"app"/".codex"
            folder.mkdir()
            (folder/"hooks.json").write_text('{"command":"te_bootstrap.py"}')
            with self.assertRaisesRegex(ValueError, "existing project hook"):
                usage.learning_roots(rows, self.base)

    def test_ambiguous_or_legacy_hooks(self):
        for raw in ('{"hooks":{},"hooks":{}}', '{"hooks":null}',
                    '{"hooks":{"Stop":[{"hooks":[{"command":"te_bootstrap.py"}]}]}}'):
            with self.assertRaises(ValueError):
                usage.merge_hooks(raw, "new")

    def test_unverified_sources_and_paths(self):
        with self.assertRaises(ValueError):
            usage.bundle_files(self.base)
        with self.assertRaises(ValueError):
            usage.relative(self.base, "../other")
        with self.assertRaises(ValueError):
            usage.relative(self.base, str(self.base))

    def test_existing_runtime_protected(self):
        p = self.home/"happy-ai-work/usage/codex_usage.py"
        p.parent.mkdir(parents=True)
        p.write_bytes(b"custom")
        self.run_cli("--dry-run", fail=True)
        self.assertEqual(p.read_bytes(), b"custom")
        self.assertFalse((self.home/"AGENTS.md").exists())

    def test_changed_plan_and_conflicts_do_not_write(self):
        self.home.mkdir()
        cfg = self.home/"config.toml"
        cfg.write_text('# comment\nnotify = ["existing"]\n')
        code = self.run_cli("--dry-run", "--show-full").split("plan_hash: ")[1].strip()
        cfg.write_text("# newer\n")
        self.run_cli("--apply", code, fail=True)
        self.assertEqual(list(self.home.iterdir()), [cfg])
        self.assertEqual(cfg.read_text(), "# newer\n")

    def test_project_match_and_inline_conflict(self):
        (self.base/"app").mkdir()
        self.home.mkdir()
        self.profile.write_text('{"version":1,"projects":[{"path":"app","key":"checked"}]}')
        (self.home/"config.toml").write_text("[hooks.SessionStart]\n")
        with patch.object(usage, "identity", return_value=("checked", "repo")), \
             self.assertRaisesRegex(ValueError, "inline"):
            usage.usage_plan(self.home, self.profile, self.base, self.base, None)
        with patch.object(usage, "identity", return_value=("other", "repo")), \
             self.assertRaisesRegex(ValueError, "mismatch"):
            usage.usage_plan(self.home, self.profile, self.base, self.base, None)

    def test_learning_preview_before_approval(self):
        self.home.mkdir()
        (self.base/"app").mkdir()
        self.profile.write_text('{"version":1,"projects":[{"path":"app","key":"checked"}]}')
        hooks = self.home/"hooks.json"
        original = '{"hooks":{"Stop":[{"hooks":[{"command":"private"}]}]}}'
        hooks.write_text(original)
        (self.home/"config.toml").write_text('# unrelated-setting')
        args = [str(SCRIPTS/"home_bootstrap.py"), "--usage-only", "--dry-run",
                "--usage-profile", str(self.profile), "--dev-root", str(self.base),
                "--te-bundle", str(self.base)]
        with patch.dict(sys.modules, {"usage_bootstrap": usage}), \
             patch.dict(os.environ, CODEX_HOME=str(self.home)), \
             patch.object(usage, "identity", return_value=("checked", "repo")), \
             patch.object(usage, "bundle_files", return_value={"scripts/te_bootstrap.py": "sample"}):
            for full in (False, True):
                out = io.StringIO()
                with patch.object(sys, "argv", args + (["--show-full"] if full else [])), \
                     redirect_stdout(out), self.assertRaises(SystemExit) as stop:
                    runpy.run_path(args[0], run_name="__main__")
                self.assertEqual(stop.exception.code, 0)
                text = out.getvalue()
                self.assertNotIn("unrelated-setting", text)
                self.assertEqual(hooks.read_text(), original)
                if full:
                    before, marker, _ = text.partition("plan_hash: ")
                    self.assertTrue(marker)
                    self.assertIn("-" + original, before)
                    for name in ("hooks.json", "learning.json"):
                        self.assertIn("Full proposed " + name, before)
                    self.assertIn('"command": "private"', before)
                    self.assertIn('"key": "checked"', before)
                else:
                    self.assertNotIn("private", text)
                    self.assertNotIn("plan_hash:", text)
