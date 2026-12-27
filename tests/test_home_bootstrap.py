from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (
    ROOT / "plugins/happy-core/skills/configure-codex-home-agents-and-hooks/scripts/home_bootstrap.py"
)
SPEC = importlib.util.spec_from_file_location("home_bootstrap", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load home bootstrap module")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class HomeBootstrapTests(unittest.TestCase):
    def run_cli(self, target: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--target", str(target), *arguments],
            capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )

    def plan_hash(self, output: str) -> str:
        label, _, value = output.strip().splitlines()[-1].partition(": ")
        self.assertEqual(label, "plan_hash")
        self.assertRegex(value, r"^[a-f0-9]{64}$")
        return value

    def preview_hash(self, target: Path, *options: str) -> str:
        full = self.run_cli(target, "--dry-run", "--show-full", *options)
        self.assertEqual(full.returncode, 0, full.stderr)
        return self.plan_hash(full.stdout)

    def test_preview_contains_whole_result_only_when_requested(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "AGENTS.md"
            personal = "# 個人設定\nkeep this\n"
            target.write_text(personal, encoding="utf-8", newline="\n")
            dry = self.run_cli(target)
            self.assertNotIn("keep this", dry.stdout)
            full = self.run_cli(target, "--dry-run", "--show-full")
            self.assertEqual(full.returncode, 0, full.stderr)
            template = (SCRIPT.parent.parent / "assets/AGENTS.md").read_text(encoding="utf-8")
            self.assertIn(personal + "\n" + template, full.stdout)
            self.assertNotIn("plan_hash:", dry.stdout)
            self.assertIn("--dry-run --show-full", dry.stdout)
            self.plan_hash(full.stdout)
            self.assertEqual(target.read_bytes(), personal.encode())
            self.assertEqual(list(Path(d).iterdir()), [target])

    def test_diff_keeps_unmanaged_text_on_marker_lines_private(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "AGENTS.md"
            original = f"private-a{MODULE.START}old value{MODULE.END}private-b"
            target.write_bytes(original.encode())
            dry = self.run_cli(target, "--dry-run")
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn("old value", dry.stdout)
            self.assertNotIn("private-", dry.stdout)
            self.assertNotIn("plan_hash:", dry.stdout)
            self.assertNotEqual(self.run_cli(target, "--show-full").returncode, 0)
            full = self.run_cli(target, "--dry-run", "--show-full")
            self.assertIn("private-a", full.stdout)
            self.assertIn("private-b", full.stdout)
            self.assertEqual(target.read_bytes(), original.encode())

    def test_apply_never_replaces_a_readonly_target(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "AGENTS.md"
            target.write_bytes(b"personal")
            approved = self.preview_hash(target)
            target.chmod(0o444)
            try:
                result = self.run_cli(target, "--apply", approved)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(target.read_bytes(), b"personal")
                self.assertEqual(list(Path(d).iterdir()), [target])
            finally:
                target.chmod(0o600)

    def test_apply_requires_exact_preview_target_source_and_result(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "AGENTS.md"
            other = Path(d) / "other" / "AGENTS.md"
            template = Path(d) / "template.md"
            approved = self.preview_hash(target)
            for args in (["--apply"], ["--apply", "invalid"], ["--apply", approved, "--show-full"]):
                with self.subTest(args=args):
                    self.assertNotEqual(self.run_cli(target, *args).returncode, 0)
                    self.assertFalse(target.exists())
            self.assertNotEqual(self.run_cli(other, "--apply", approved).returncode, 0)
            self.assertFalse(other.parent.exists())
            template.write_text(f"{MODULE.START}\ncustom\n{MODULE.END}", encoding="utf-8")
            result = self.run_cli(target, "--apply", approved, "--template", str(template))
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(target.exists())
            # A concurrent edit inside the managed section changes the loss, even if the result is identical.
            target.write_bytes(f"{MODULE.START}\nold\n{MODULE.END}\n".encode())
            approved = self.preview_hash(target)
            edited = f"{MODULE.START}\nuser edit\n{MODULE.END}\n".encode()
            target.write_bytes(edited)
            result = self.run_cli(target, "--apply", approved)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(target.read_bytes(), edited)
            self.assertEqual(list(Path(d).glob("*.bak")), [])

    def test_unchanged_file_is_not_rewritten(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "AGENTS.md"
            target.write_bytes((SCRIPT.parent.parent / "assets/AGENTS.md").read_bytes())
            os.utime(target, (1_600_000_000, 1_600_000_000))
            before = target.stat()
            result = self.run_cli(target, "--apply", self.preview_hash(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("unchanged", result.stdout)
            self.assertEqual(target.stat().st_mtime_ns, before.st_mtime_ns)
            self.assertEqual(list(Path(d).iterdir()), [target])

    def test_apply_preserves_late_edits_and_aborts_if_backup_fails(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            # Match the CLI, including when Windows gives us a short path for TEMP.
            target = (Path(d) / "AGENTS.md").resolve()
            target.write_bytes(b"created late")
            with self.assertRaises(FileExistsError):
                MODULE.install(target, None, "new")
            self.assertEqual(target.read_bytes(), b"created late")
            with patch.object(MODULE, "write_new", side_effect=PermissionError), self.assertRaises(PermissionError):
                MODULE.install(target, "created late", "new")
            self.assertEqual(target.read_bytes(), b"created late")
            self.assertEqual(list(target.parent.iterdir()), [target])
            with patch.object(MODULE, "write_new", side_effect=lambda *_: target.write_bytes(b"edited late")):
                with self.assertRaisesRegex(ValueError, "target changed"):
                    MODULE.install(target, "created late", "new")
            self.assertEqual(target.read_bytes(), b"edited late")

    def test_codex_home_uses_configured_path_or_user_default(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            for configured in (None, "", str(home / "custom"), "~/profile"):
                with self.subTest(configured=configured):
                    with patch.dict(os.environ, {}, clear=False), patch.object(Path, "home", return_value=home):
                        if configured is None:
                            os.environ.pop("CODEX_HOME", None)
                        else:
                            os.environ["CODEX_HOME"] = configured
                        expected = Path(configured).expanduser() if configured else home / ".codex"
                        self.assertEqual(MODULE.codex_home(), expected)

    def test_cli_installs_template_in_configured_home_without_touching_override(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / "profile"
            home.mkdir()
            override = home / "AGENTS.override.md"
            override_content = b"# Personal override\r\nkeep this\r\n"
            override.write_bytes(override_content)
            target = home / "AGENTS.md"
            command = [sys.executable, str(SCRIPT)]
            env = {**os.environ, "CODEX_HOME": str(home), "PYTHONIOENCODING": "utf-8"}
            dry_run = subprocess.run(
                [*command, "--dry-run", "--show-full"], capture_output=True, text=True, encoding="utf-8", env=env,
            )
            self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
            self.assertIn(str(target.resolve()), dry_run.stdout)
            self.assertFalse(target.exists())
            self.assertEqual(override.read_bytes(), override_content)
            applied = subprocess.run(
                [*command, "--apply", self.plan_hash(dry_run.stdout)],
                capture_output=True, text=True, encoding="utf-8", env=env,
            )
            self.assertEqual(applied.returncode, 0, applied.stderr)
            template = SCRIPT.parent.parent / "assets" / "AGENTS.md"
            self.assertEqual(target.read_bytes(), template.read_bytes())
            self.assertEqual(override.read_bytes(), override_content)
            self.assertEqual(sorted(p.name for p in home.iterdir()), ["AGENTS.md", "AGENTS.override.md", "config.toml"])
            self.assertIn('catalog_layout = "legacy"', (home / "config.toml").read_text())

    def test_agents_only_cannot_preview_config_through_an_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            config = home / "config.toml"
            config.write_bytes(b'# private-value\n')
            agents = home / "AGENTS.md"
            agents.hardlink_to(config)
            for flags in ([], ["--agents-only"], ["--target", str(agents)]):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), "--dry-run", "--show-full", *flags],
                    capture_output=True, encoding="utf-8", env={**os.environ, "CODEX_HOME": tmp},
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("private-value", result.stdout + result.stderr)
                self.assertNotIn("plan_hash", result.stdout)

    def test_catalog_plan_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            agents = home / "AGENTS.md"
            config = home / "config.toml"

            def run(*args):
                return subprocess.run(
                    [sys.executable, str(SCRIPT), *args], capture_output=True, encoding="utf-8",
                    env={**os.environ, "CODEX_HOME": tmp},
                )

            private = b'# private-value\r\n[skills]\r\nmax_context_tokens = 5000\r\n'
            config.write_bytes(private)
            plan = run("--dry-run", "--show-full")
            self.assertNotIn("private-value", plan.stdout + plan.stderr)
            self.assertIn("legacy", plan.stdout)
            self.assertEqual(list(home.iterdir()), [config])
            config.write_bytes(private + b"# concurrent edit")
            self.assertNotEqual(run("--apply", self.plan_hash(plan.stdout)).returncode, 0)
            self.assertFalse(agents.exists())
            agents.write_bytes((SCRIPT.parent.parent / "assets/AGENTS.md").read_bytes())
            original = config.read_bytes()
            result = run("--apply", self.plan_hash(run("--dry-run", "--show-full").stdout))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(next(home.glob("config.toml.*.bak")).read_bytes(), original)
            self.assertFalse(list(home.glob("AGENTS.md.*.bak")))
            self.assertIn('catalog_layout = "legacy"', config.read_text())
            self.assertIn("unchanged", run("--dry-run").stdout)
            explicit = b'skills.catalog_layout = "descriptions"\n'
            config.write_bytes(explicit)
            self.assertIn("unchanged", run("--dry-run").stdout)
            self.assertEqual(config.read_bytes(), explicit)
            config.write_bytes(b"[invalid")
            self.assertNotEqual(run("--dry-run").returncode, 0)
            self.assertEqual(run("--dry-run", "--agents-only").returncode, 0)
            self.assertEqual(self.run_cli(agents, "--dry-run").returncode, 0)

    def test_cli_update_removes_enabled_yohaku(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "AGENTS.md"
            target.write_text(
                f"{MODULE.START}\nold\n<!-- happy-ai-work:yohaku=enabled -->\n"
                f"- old startup instruction\n{MODULE.END}\n", encoding="utf-8",
            )
            result = self.run_cli(target, "--apply", self.preview_hash(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            updated = target.read_text(encoding="utf-8")
            self.assertNotIn("happy-ai-work:yohaku", updated)
            self.assertNotIn("startup instruction", updated)
            self.assertNotIn("新しい会話の開始時", updated)

    def test_cli_migrates_old_preferences_without_revival(self) -> None:
        before = b"# Personal\r\n<!-- happy-ai-work:yohaku=outside -->\r\n\r\n"
        after = b"\r\n# Local\r\nkeep  \r\n"
        for state in ("enabled", "disabled", "unknown", "enabled --><!-- happy-ai-work:yohaku=disabled"):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as d:
                target = Path(d) / "AGENTS.md"
                original = before + (
                    f"{MODULE.START}\n<!-- happy-ai-work:yohaku={state} -->\n"
                    f"- old startup instruction\n{MODULE.END}"
                ).encode() + after
                target.write_bytes(original)
                dry = self.run_cli(target, "--dry-run", "--show-full")
                self.assertEqual(dry.returncode, 0, dry.stderr)
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(list(Path(d).glob("*.bak")), [])
                result = self.run_cli(target, "--apply", self.plan_hash(dry.stdout))
                self.assertEqual(result.returncode, 0, result.stderr)
                content = target.read_bytes()
                self.assertTrue(content.startswith(before))
                self.assertTrue(content.endswith(after))
                body = MODULE.managed_body(content.decode())
                self.assertNotIn("yohaku", body)
                self.assertNotIn("startup instruction", body)
                backups = list(Path(d).glob("*.bak"))
                self.assertEqual(len(backups), 1)
                self.assertEqual(backups[0].read_bytes(), original)
                result = self.run_cli(target, "--apply", self.preview_hash(target))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(target.read_bytes(), content)
                self.assertEqual(list(Path(d).glob("*.bak")), backups)

    def test_cli_first_dry_run_does_not_create_directory(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "new" / "AGENTS.md"
            result = self.run_cli(target)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("yohaku=", result.stdout)
            self.assertFalse(target.parent.exists())

    def test_removed_option_cannot_restore_startup(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "AGENTS.md"
            result = self.run_cli(target, "--apply", self.preview_hash(target), "--yohaku", "enable")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(target.exists())

    def test_cli_rejects_invalid_markers_in_existing_or_template(self) -> None:
        invalid = (MODULE.START, f"{MODULE.END}\n{MODULE.START}",
                   f"{MODULE.START}\n{MODULE.START}\n{MODULE.END}")
        valid = f"{MODULE.START}\nbase\n{MODULE.END}\n"
        for content in invalid:
            for location in ("existing", "template"):
                with self.subTest(content=content, location=location), tempfile.TemporaryDirectory() as d:
                    target = Path(d) / "AGENTS.md"
                    template = Path(d) / "template.md"
                    original = (content if location == "existing" else valid).encode()
                    target.write_bytes(original)
                    template.write_text(content if location == "template" else valid, encoding="utf-8")
                    result = self.run_cli(target, "--dry-run", "--template", str(template))
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("marker", result.stderr)
                    result = self.run_cli(target, "--apply", "0" * 64, "--template", str(template))
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("marker", result.stderr)
                    self.assertEqual(target.read_bytes(), original)
                    self.assertEqual(list(Path(d).glob("*.bak")), [])

    def test_cli_rejects_unmanaged_template_content(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "AGENTS.md"
            target.write_bytes(b"personal")
            template = Path(d) / "template.md"
            managed = f"{MODULE.START}\ncustom\n{MODULE.END}"
            for content in (f"# Header\n{managed}", f"{managed}\nfooter"):
                with self.subTest(content=content):
                    template.write_text(content, encoding="utf-8")
                    result = self.run_cli(target, "--dry-run", "--show-full", "--template", str(template))
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("template", result.stderr)
                    self.assertNotIn("plan_hash:", result.stdout)
                    self.assertEqual(target.read_bytes(), b"personal")
                    self.assertEqual(list(Path(d).glob("*.bak")), [])

    def test_cli_custom_template_remains_updatable(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "AGENTS.md"
            template = Path(d) / "template.md"
            template.write_text(f"  \n{MODULE.START}\n- custom{MODULE.END}\t\n", encoding="utf-8")
            options = ["--template", str(template)]
            result = self.run_cli(target, "--apply", self.preview_hash(target, *options), *options)
            self.assertEqual(result.returncode, 0, result.stderr)
            original = target.read_bytes()
            result = self.run_cli(target, "--apply", self.preview_hash(target, *options), *options)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(list(Path(d).glob("*.bak")), [])

    def test_first_insertion_preserves_trailing_whitespace(self) -> None:
        managed = f"{MODULE.START}\nnew\n{MODULE.END}\n"
        cases = [
            ("", ""),
            ("# Personal\nkeep  ", "\n\n"),
            ("# Personal\r\nkeep\r\n", "\n"),
            ("# Personal\r\nkeep\r\n\r\n\r\n", ""),
            ("  \r\n\t\r\n", "\n"),
        ]
        for existing, separator in cases:
            with self.subTest(existing=existing):
                updated = MODULE.merge(existing, managed)
                self.assertEqual(updated, existing + separator + managed)
                self.assertEqual(MODULE.merge(updated, managed), updated)

    def test_adds_managed_section_without_replacing_existing_content(self) -> None:
        existing = "# Personal\n\n- keep this\n"
        managed = "<!-- happy-ai-work:start -->\n- managed\n<!-- happy-ai-work:end -->\n"
        result = MODULE.merge(existing, managed)
        self.assertIn("- keep this", result)
        self.assertIn("- managed", result)

    def test_updates_only_managed_section(self) -> None:
        existing = "before\n<!-- happy-ai-work:start -->\nold\n<!-- happy-ai-work:end -->\nafter\n"
        managed = "<!-- happy-ai-work:start -->\nnew\n<!-- happy-ai-work:end -->\n"
        result = MODULE.merge(existing, managed)
        self.assertIn("before", result)
        self.assertIn("new", result)
        self.assertIn("after", result)
        self.assertNotIn("old", result)

    def test_rejects_partial_markers(self) -> None:
        with self.assertRaises(ValueError):
            MODULE.merge(
                "<!-- happy-ai-work:start -->\n",
                "<!-- happy-ai-work:start -->\nx\n<!-- happy-ai-work:end -->",
            )

    def test_managed_section_at_start_is_unchanged_on_repeated_updates(self) -> None:
        managed = (SCRIPT.parent.parent / "assets" / "AGENTS.md").read_text(encoding="utf-8")
        existing = f"{MODULE.START}\nold\n{MODULE.END}\n"
        updated = MODULE.merge(existing, managed)
        self.assertEqual(updated, managed)
        self.assertEqual(MODULE.merge(updated, managed), updated)

    def test_preserves_whitespace_outside_managed_markers(self) -> None:
        before = "# Personal\r\n\r\n- keep this  \r\n\r\n"
        after = "\r\n\r\n# Local rules\r\n\r\n- keep this too\r\n"
        existing = f"{before}{MODULE.START}\nold\n{MODULE.END}{after}"
        managed = f"{MODULE.START}\nnew\n{MODULE.END}\n"
        expected = before + managed.rstrip("\n") + after
        self.assertEqual(MODULE.merge(existing, managed), expected)

    def test_cli_dry_run_and_apply_preserve_personal_content_and_backup_bytes(self) -> None:
        before = "# 個人設定\r\n\r\n- keep this  \r\n\r\n"
        after = "\r\n\r\n# Local rules\r\n- keep this too\r\n"
        original = f"{before}{MODULE.START}\r\nold\r\n{MODULE.END}{after}".encode()
        managed = (SCRIPT.parent.parent / "assets" / "AGENTS.md").read_text(encoding="utf-8")
        expected = (before + managed.strip() + after).encode("utf-8")
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "AGENTS.md"
            target.write_bytes(original)
            command = [sys.executable, str(SCRIPT), "--target", str(target)]
            dry_run = subprocess.run(
                [*command, "--dry-run", "--show-full"], check=True, capture_output=True,
                env={**os.environ, "PYTHONIOENCODING": "cp1252"},
            )
            self.assertIn("共通の作業方針", dry_run.stdout.decode("utf-8"))
            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(list(target.parent.glob("*.bak")), [])

            approved = self.plan_hash(dry_run.stdout.decode("utf-8"))
            subprocess.run([*command, "--apply", approved], check=True, capture_output=True)
            self.assertEqual(target.read_bytes(), expected)
            backups = list(target.parent.glob("*.bak"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), original)

            approved = self.preview_hash(target)
            subprocess.run([*command, "--apply", approved], check=True, capture_output=True)
            self.assertEqual(target.read_bytes(), expected)
            self.assertEqual(list(target.parent.glob("*.bak")), backups)


if __name__ == "__main__":
    unittest.main()
