"""Focused checks use synthetic plugin copies, never the user's installation."""

import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.verify_plugin_update import ABSENT_PATHS, SAMPLES, compare, main
from tests.retired_skill import assert_retired_skill

PLANNING_SAMPLES = (
    "skills/implement/references/planning.md",
    "skills/implement/references/html-plan.md",
    "skills/implement/assets/NNN_PLAN_TEMPLATE.md",
    "skills/implement/assets/plan.html",
    "skills/implement/scripts/render_plan.py",
)


class TrackedPluginTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # A parent's Git environment must never redirect init, config or commit.
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, HOME=temp.name, XDG_CONFIG_HOME=temp.name)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.repo = Path(temp.name) / "release"
        self.source = self.repo / "plugins/happy-core"
        self.installed = Path(temp.name) / "installed"
        self.extra = "skills/example/scripts/home_bootstrap.py"
        self.payload = {
            ".codex-plugin/plugin.json": b'{"name":"happy-core","version":"1.0.0"}',
            "skills/example/SKILL.md": b"skill",
            self.extra: b"release",
            "skills/example/assets/図 1.bin": b"\0\xff",
        }
        for name, data in self.payload.items():
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        shutil.copytree(self.source, self.installed)
        self.git("init", "-q", "--template=")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("add", ".")
        self.git("commit", "-qm", "release")
        self.commit = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def report(self):
        return compare("happy-core", self.source, self.installed, commit=self.commit)

    def test_unlisted_helper_and_binary_are_checked_but_unrelated_files_are_not(self):
        (self.installed / "private.txt").write_bytes(b"other")
        report = self.report()
        self.assertEqual(report["status"], "tracked_files_match")
        self.assertEqual(report["commit"], self.commit)
        self.assertEqual(report["session_load"], "not_checked")
        self.assertCountEqual((entry["file"] for entry in report["files"]), self.payload)
        self.assertNotIn("private.txt", json.dumps(report))
        for name in (self.extra, "skills/example/assets/図 1.bin"):
            with self.subTest(path=name):
                path = self.installed / name
                path.write_bytes(b"old")
                report = self.report()
                self.assertEqual(report["status"], "mismatch")
                self.assertEqual([item["file"] for item in report["files"] if not item["matches"]], [name])
                path.unlink()
                self.assertEqual(self.report()["status"], "mismatch")
                path.write_bytes(self.payload[name])

    def test_incomplete_or_unavailable_commit_never_falls_back_to_samples(self):
        for sha in ("", "HEAD", self.commit[:8], "0" * 40):
            with self.subTest(sha=sha):
                report = compare("happy-core", self.source, self.installed, commit=sha)
                self.assertEqual(report["status"], "invalid_source")
                self.assertEqual(report["files"], [])
        self.git("commit", "--allow-empty", "-qm", "next")
        self.assertEqual(self.report()["status"], "invalid_source")

    def test_missing_git_history_never_presents_samples_as_release_verification(self):
        source = self.repo.parent / "copy/plugins/happy-core"
        shutil.copytree(self.source, source)
        # Even a shell forwarding another checkout's Git environment cannot supply missing history.
        with patch.dict(os.environ, {"GIT_DIR": str(self.repo / ".git"), "GIT_WORK_TREE": str(self.repo)}):
            report = compare("happy-core", source, self.installed, commit=self.commit)
        self.assertEqual(report["status"], "invalid_source")
        self.assertNotIn(str(self.repo.parent), json.dumps(report))

    def test_changed_source_and_identical_installed_copy_cannot_match_the_commit(self):
        self.git("update-index", "--assume-unchanged", f"plugins/happy-core/{self.extra}")
        for root in (self.source, self.installed):
            (root / self.extra).write_bytes(b"local edit")
        self.assertEqual(self.report()["status"], "invalid_source")

    def test_staged_deletion_and_untracked_files_do_not_redefine_the_release(self):
        (self.source / "extra.py").write_bytes(b"extra")
        self.assertEqual(self.report()["status"], "invalid_source")
        (self.source / "extra.py").unlink()
        (self.source / self.extra).unlink()
        self.git("add", "-u")
        self.assertEqual(self.report()["status"], "invalid_source")

    def test_wrong_plugin_or_missing_manifest_is_not_a_distribution(self):
        report = compare("happy-docs", self.source, self.installed, commit=self.commit)
        self.assertEqual(report["status"], "invalid_source")
        (self.source / ".codex-plugin/plugin.json").unlink()
        self.git("commit", "-qam", "remove manifest")
        self.commit = self.git("rev-parse", "HEAD")
        self.assertEqual(self.report()["status"], "invalid_source")

    def test_retirement_and_installation_are_checked_separately(self):
        report = compare("happy-core", self.source, None, commit=self.commit)
        self.assertEqual(report["status"], "not_checked")
        files = report["files"]
        assert isinstance(files, list)
        self.assertTrue(all(entry["installed"]["state"] == "not_checked" for entry in files))
        same = compare("happy-core", self.source, self.source, commit=self.commit)
        self.assertEqual(same["status"], "invalid_source")
        retired = self.installed / "skills/home-bootstrap"
        retired.mkdir()
        self.assertEqual(self.report()["status"], "mismatch")
        cache = retired / "scripts/__pycache__"
        cache.mkdir(parents=True)
        (cache / "home_bootstrap.cpython-314.pyc").touch()
        self.assertEqual(self.report()["status"], "mismatch")

    def test_links_cannot_send_verification_outside_selected_plugin(self):
        path = self.installed / self.extra
        path.unlink()
        try:
            path.symlink_to(self.source / self.extra)
        except OSError:
            self.skipTest("Symlinks unavailable on this platform")
        self.assertEqual(self.report()["status"], "mismatch")
        self.assertIn("outside_root", json.dumps(self.report()))
        (self.source / "extra").symlink_to(self.installed / self.extra)
        self.git("add", ".")
        self.git("commit", "-qm", "unsupported linked file")
        self.commit = self.git("rev-parse", "HEAD")
        self.assertEqual(self.report()["status"], "invalid_source")

    def test_cli_exit_code_and_private_paths(self):
        args = ["verify", "--plugin", "happy-core", "--source", str(self.source), "--installed", str(self.installed)]
        for sha, code, status in ((self.commit, 0, "tracked_files_match"), ("HEAD", 1, "invalid_source")):
            with patch("sys.argv", [*args, "--commit", sha]), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(), code)
            self.assertEqual(json.loads(output.getvalue())["status"], status)
            self.assertNotIn(str(self.repo.parent), output.getvalue())


class PluginUpdateVerificationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.source = Path(self.directory.name) / "source"
        self.installed = Path(self.directory.name) / "installed"
        self.populate_samples("happy-core")
        self.skill = "skills/configure-codex-home-agents-and-hooks/assets/AGENTS.md"

    def populate_samples(self, plugin):
        for root in (self.source, self.installed):
            for relative in SAMPLES[plugin]:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('{"version":"0.2.0"}' if relative.endswith(".json") else "old", encoding="utf-8")

    def report(self, plugin="happy-core"):
        return compare(plugin, self.source, self.installed)

    def test_allowlisted_samples_exist_in_current_distribution(self):
        root = Path(__file__).resolve().parent.parent / "plugins"
        for plugin, samples in SAMPLES.items():
            for relative in samples:
                with self.subTest(plugin=plugin, file=relative):
                    self.assertTrue((root / plugin / relative).is_file())
        for plugin, paths in ABSENT_PATHS.items():
            for relative in paths:
                with self.subTest(plugin=plugin, absent_path=relative):
                    assert_retired_skill(root.parent, root / plugin / relative)

    def test_all_distributed_skill_entrypoints_are_sampled_once(self):
        root = Path(__file__).resolve().parent.parent / "plugins"
        sampled = [
            f"{plugin}/{path}"
            for plugin, paths in SAMPLES.items()
            for path in paths
            if path.endswith("/SKILL.md")
        ]
        distributed = [path.relative_to(root).as_posix() for path in root.glob("*/skills/*/SKILL.md")]
        self.assertCountEqual(sampled, distributed)

    def test_core_rename_checks_new_files_and_rejects_old_entrypoints(self):
        renames = {
            "home-bootstrap": "configure-codex-home-agents-and-hooks",
            "iwakan-to-omoi": "understand-intent-behind-concerns",
            "kime-zanshin": "verify-completion-and-recover-from-failure",
            "mokuteki-to-michi": "choose-path-to-goal",
            "sennosen-to-gonosen": "sequence-handoffs-and-dependencies",
            "tanka-to-haiku": "refine-without-losing-meaning",
            "toi-to-mikiwame": "identify-decision-critical-unknowns",
            "yohaku": "preserve-room-to-think-and-change",
        }
        for old, new in renames.items():
            with self.subTest(skill=new):
                self.assertIn(f"skills/{new}/SKILL.md", SAMPLES["happy-core"])
                self.assertIn(f"skills/{new}/agents/openai.yaml", SAMPLES["happy-core"])
                self.assertIn(f"skills/{old}", ABSENT_PATHS["happy-core"])
        self.assertIn("skills/interview-me", ABSENT_PATHS["happy-core"])

    def test_rearchitecture_samples_and_retired_paths_are_covered(self):
        expected = {
            "happy-coding": ("interview-with-docs", "to-prd", "technical-design"),
            "happy-improvement": ("furikaeri",),
        }
        for plugin, skills in expected.items():
            self.populate_samples(plugin)
            for skill in skills:
                relative = f"skills/{skill}/SKILL.md"
                self.assertIn(relative, SAMPLES[plugin])
                path = self.installed / relative
                path.write_text("stale", encoding="utf-8")
                self.assertEqual(self.report(plugin)["status"], "mismatch")
                path.unlink()
                self.assertEqual(self.report(plugin)["status"], "mismatch")
                path.write_bytes((self.source / relative).read_bytes())
                self.assertEqual(self.report(plugin)["status"], "samples_match")
        for old in ("furikaeri", "sen-no-sen-to-go-no-sen"):
            self.assertIn(f"skills/{old}", ABSENT_PATHS["happy-core"])

    def test_integrated_planning_samples_are_allowlisted(self):
        self.assertTrue(set(PLANNING_SAMPLES).issubset(SAMPLES["happy-coding"]))
        self.assertIn("skills/implementation-plan", ABSENT_PATHS["happy-coding"])

    def test_app_guidance_migration_checks_new_and_retired_paths(self):
        plugin = "happy-coding"
        for relative in (
            "skills/ui-design/references/app-icons.md",
            "skills/ui-design/scripts/compare.py",
            "skills/microsoft-store-readiness/references/checklist.md",
        ):
            self.assertIn(relative, SAMPLES[plugin])
        for old in ("app-naming", "app-icon-design"):
            self.assertIn(f"skills/{old}", ABSENT_PATHS[plugin])

    def test_stale_or_missing_core_sample_cannot_match(self):
        for relative in SAMPLES["happy-core"]:
            with self.subTest(file=relative):
                path = self.installed / relative
                path.write_text("stale core copy", encoding="utf-8")
                report = self.report()
                self.assertEqual(report["status"], "mismatch")
                self.assertEqual([entry["file"] for entry in report["files"] if not entry["matches"]], [relative])
                path.unlink()
                self.assertEqual(self.report()["status"], "mismatch")
                path.write_bytes((self.source / relative).read_bytes())
                self.assertEqual(self.report()["status"], "samples_match")

    def test_preview_update_must_remove_promoted_entrypoints_and_directories(self):
        self.source = Path(self.directory.name) / "preview-source"
        self.installed = Path(self.directory.name) / "preview-installed"
        self.populate_samples("happy-preview")
        self.assertEqual(self.report("happy-preview")["status"], "samples_match")
        for skill in ("linux-deploy", "technical-feasibility-research", "to-prototype"):
            self.assertIn(f"skills/{skill}", ABSENT_PATHS["happy-preview"])
            self.assertIn(f"skills/{skill}/SKILL.md", SAMPLES["happy-coding"])
            self.assertNotIn(f"skills/{skill}/SKILL.md", SAMPLES["happy-preview"])
        for relative in ABSENT_PATHS["happy-preview"]:
            retired = self.installed / relative
            retired.mkdir()
            for entrypoint in (False, True):
                with self.subTest(path=relative, entrypoint=entrypoint):
                    if entrypoint:
                        (retired / "SKILL.md").write_text("old preview skill", encoding="utf-8")
                    report = self.report("happy-preview")
                    self.assertTrue(all(entry["matches"] for entry in report["files"]))
                    self.assertEqual(report["status"], "mismatch")
                    entry = next(item for item in report["absent_paths"] if item["path"] == relative)
                    self.assertEqual(entry["installed"]["state"], "present")
                    self.assertEqual(report["session_load"], "not_checked")
            (retired / "SKILL.md").unlink()
            retired.rmdir()
        self.assertEqual(self.report("happy-preview")["status"], "samples_match")

    def test_core_update_rejects_each_moved_out_skill(self):
        for relative in ABSENT_PATHS["happy-core"]:
            with self.subTest(path=relative):
                retired = self.installed / relative
                retired.mkdir()
                self.assertEqual(self.report()["status"], "mismatch")
                (retired / "SKILL.md").write_text("stale core skill", encoding="utf-8")
                report = self.report()
                self.assertEqual(report["status"], "mismatch")
                self.assertTrue(all(entry["matches"] for entry in report["files"]))
                (retired / "SKILL.md").unlink()
                retired.rmdir()
                self.assertEqual(self.report()["status"], "samples_match")

    def test_improvement_update_checks_each_moved_skill(self):
        self.populate_samples("happy-improvement")
        for relative in SAMPLES["happy-improvement"]:
            with self.subTest(file=relative):
                path = self.installed / relative
                path.write_text("stale", encoding="utf-8")
                self.assertEqual(self.report("happy-improvement")["status"], "mismatch")
                path.unlink()
                self.assertEqual(self.report("happy-improvement")["status"], "mismatch")
                path.write_bytes((self.source / relative).read_bytes())
                self.assertEqual(self.report("happy-improvement")["status"], "samples_match")

    def test_stale_planning_reference_alone_does_not_match(self):
        self.populate_samples("happy-coding")
        self.assertEqual(self.report("happy-coding")["status"], "samples_match")
        relative = "skills/implement/references/planning.md"
        (self.installed / relative).write_text("stale planning instructions", encoding="utf-8")
        report = self.report("happy-coding")
        self.assertEqual(report["status"], "mismatch")
        self.assertEqual([entry["file"] for entry in report["files"] if not entry["matches"]], [relative])
        self.assertEqual(report["session_load"], "not_checked")

    def test_matching_entrypoint_cannot_hide_stale_implementation_or_feedback_rules(self):
        for plugin, relative in (
            ("happy-coding", "skills/implement/checkpoints/contract_verify.py"),
            ("happy-coding", "skills/implement/references/eval-checklist.md"),
            ("happy-coding", "skills/domain-modeling/references/CONTEXT-FORMAT.md"),
            ("happy-coding", "skills/technical-design/references/finalization-contract.md"),
            ("happy-coding", "skills/technical-design/references/balanced-coupling.md"),
            ("happy-coding", "skills/technical-design-review/SKILL.md"),
            ("happy-coding", "skills/nuget-local/references/consume.md"),
            ("happy-coding", "skills/typescript/SKILL.md"),
            ("happy-coding", "skills/typescript/references/project-setup.md"),
            ("happy-coding", "skills/dotnet/references/csharp-practices.md"),
            ("happy-coding", "skills/dotnet/references/concurrency-and-performance.md"),
            ("happy-coding", "skills/dotnet/references/project-contract.md"),
            ("happy-coding", "skills/dotnet-framework-bridge/SKILL.md"),
            ("happy-coding", "skills/dotnet-framework-bridge/references/compatibility-options.md"),
            ("happy-coding", "skills/python/references/coding-practices.md"),
            ("happy-coding", "skills/python/references/project-setup.md"),
            ("happy-coding", "skills/python/references/windows-sandbox-and-uv.md"),
            ("happy-coding", "skills/rust/references/project-setup.md"),
            ("happy-coding", "skills/tauri/references/sidecars-and-distribution.md"),
            ("happy-docs", "skills/software-tutorial-video/SKILL.md"),
            ("happy-docs", "skills/software-tutorial-video/agents/openai.yaml"),
            ("happy-preview", "skills/agent-team/SKILL.md"),
            ("happy-coding", "skills/linux-deploy/SKILL.md"),
            ("happy-coding", "skills/technical-feasibility-research/assets/research-report.md"),
            ("happy-coding", "skills/technical-feasibility-research/references/decision-support.md"),
            ("happy-coding", "skills/to-prototype/scripts/validate_prototype.py"),
            ("happy-preview", "skills/wpf-webview-typescript/references/boundary.md"),
            ("happy-preview", "skills/wpf-webview-typescript/references/workload.md"),
            ("happy-improvement", "skills/happy-add-issue/references/rework-feedback-preview.md"),
        ):
            with self.subTest(file=relative):
                self.source = Path(self.directory.name) / "source" / plugin
                self.installed = Path(self.directory.name) / "installed" / plugin
                self.populate_samples(plugin)
                self.assertEqual(self.report(plugin)["status"], "samples_match")
                path = self.installed / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("outdated", encoding="utf-8")
                report = self.report(plugin)
                self.assertEqual(report["status"], "mismatch")
                self.assertEqual([entry["file"] for entry in report["files"] if not entry["matches"]], [relative])

    def test_stale_or_missing_planning_assets_do_not_match(self):
        self.populate_samples("happy-coding")
        for relative in PLANNING_SAMPLES[1:]:
            with self.subTest(file=relative):
                path = self.installed / relative
                path.write_text("stale planning asset", encoding="utf-8")
                self.assertEqual(self.report("happy-coding")["status"], "mismatch")
                path.unlink()
                self.assertEqual(self.report("happy-coding")["status"], "mismatch")
                path.write_bytes((self.source / relative).read_bytes())
                self.assertEqual(self.report("happy-coding")["status"], "samples_match")

    def test_retired_directory_or_entrypoint_does_not_match(self):
        self.populate_samples("happy-coding")
        paths = ABSENT_PATHS["happy-coding"]
        for relative in paths:
            retired = self.installed / relative
            retired.mkdir()
            for entrypoint in (False, True):
                with self.subTest(path=relative, entrypoint=entrypoint):
                    if entrypoint:
                        (retired / "SKILL.md").write_text("obsolete entrypoint", encoding="utf-8")
                    report = self.report("happy-coding")
                    self.assertTrue(all(entry["matches"] for entry in report["files"]))
                    self.assertEqual(report["status"], "mismatch")
                    self.assertCountEqual(report["absent_paths"], [
                        {
                            "path": path,
                            "source": {"state": "absent"},
                            "installed": {"state": "present" if path == relative else "absent"},
                            "matches": path != relative,
                        }
                        for path in paths
                    ])
                    self.assertEqual(report["session_load"], "not_checked")
                    self.assertNotIn(self.directory.name, json.dumps(report))
            (retired / "SKILL.md").unlink()
            retired.rmdir()
        self.assertEqual(self.report("happy-coding")["status"], "samples_match")

    def test_matching_retired_paths_in_source_and_installed_still_fail(self):
        self.populate_samples("happy-coding")
        for root in (self.source, self.installed):
            (root / "skills/implementation-plan").mkdir()
        self.assertEqual(self.report("happy-coding")["status"], "mismatch")

    def test_retired_symlinks_are_not_treated_as_absent(self):
        self.populate_samples("happy-coding")
        retired = self.installed / "skills/implementation-plan"
        # Resolving a dangling directory symlink varies by platform. Any of
        # these fail-closed states is valid; the path must never pass as absent.
        targets = (
            (self.installed / "missing-target", ("present", "outside_root")),
            (self.source, ("outside_root",)),
        )
        for target, expected_states in targets:
            with self.subTest(states=expected_states):
                try:
                    retired.symlink_to(target, target_is_directory=True)
                except OSError:
                    self.skipTest("Symlinks unavailable on this platform")
                report = self.report("happy-coding")
                self.assertEqual(report["status"], "mismatch")
                entry = next(item for item in report["absent_paths"] if item["path"] == "skills/implementation-plan")
                self.assertIn(entry["installed"]["state"], expected_states)
                self.assertFalse(entry["matches"])
                self.assertNotIn(self.directory.name, json.dumps(report))
                retired.unlink()

    def test_retirement_check_without_installed_path_is_not_checked(self):
        self.populate_samples("happy-coding")
        report = compare("happy-coding", self.source, None)
        self.assertEqual(report["status"], "not_checked")
        absent_paths = report["absent_paths"]
        if not isinstance(absent_paths, list):
            self.fail("Expected retirement checks as a list")
        self.assertCountEqual(absent_paths, [
            {
                "path": path,
                "source": {"state": "absent"},
                "installed": {"state": "not_checked"},
                "matches": False,
            }
            for path in ABSENT_PATHS["happy-coding"]
        ])
        self.assertEqual(report["session_load"], "not_checked")

    def test_matching_samples_do_not_check_other_installation_files(self):
        self.populate_samples("happy-coding")
        (self.installed / "unselected-file.md").write_text("stale unsampled content", encoding="utf-8")
        report = self.report("happy-coding")
        self.assertEqual(report["status"], "samples_match")
        self.assertEqual(report["session_load"], "not_checked")
        self.assertNotIn("unselected-file.md", json.dumps(report))

    def test_matching_samples_do_not_claim_session_load(self):
        self.assertEqual(self.report()["status"], "samples_match")
        self.assertEqual(self.report()["session_load"], "not_checked")

    def test_same_version_does_not_hide_changed_content(self):
        for version in ("0.2.0", "0.2.1"):
            with self.subTest(version=version):
                for root in (self.source, self.installed):
                    (root / ".codex-plugin/plugin.json").write_text(
                        json.dumps({"version": version}), encoding="utf-8"
                    )
                (self.source / self.skill).write_text("new", encoding="utf-8")
                report = self.report()
                self.assertEqual(report["status"], "mismatch")
                self.assertEqual([f["file"] for f in report["files"] if not f["matches"]], [self.skill])

    def test_new_version_does_not_hide_stale_content(self):
        manifest = ".codex-plugin/plugin.json"
        (self.source / manifest).write_text('{"version":"0.2.1"}', encoding="utf-8")
        (self.source / self.skill).write_text("new", encoding="utf-8")
        report = self.report()
        self.assertEqual(report["status"], "mismatch")
        self.assertCountEqual([f["file"] for f in report["files"] if not f["matches"]], [manifest, self.skill])

    def test_missing_file_does_not_match(self):
        (self.installed / self.skill).unlink()
        self.assertEqual(self.report()["status"], "mismatch")
        (self.source / self.skill).unlink()
        self.assertEqual(self.report()["status"], "mismatch")

    def test_absent_installed_path_is_not_checked(self):
        self.assertEqual(compare("happy-core", self.source, None)["status"], "not_checked")
        missing = Path(self.directory.name) / "missing"
        self.assertEqual(compare("happy-core", self.source, missing)["status"], "mismatch")

    def test_unselected_preview_is_not_read(self):
        output = json.dumps(self.report())
        self.assertNotIn("pr-delivery", output)
        self.assertNotIn("happy-preview", output)
        self.assertNotIn(self.directory.name, output)

    def test_symlink_outside_root_is_not_read(self):
        path = self.installed / self.skill
        path.unlink()
        try:
            path.symlink_to(self.source / self.skill)
        except OSError:
            self.skipTest("Symlinks unavailable on this platform")
        self.assertIn("outside_root", json.dumps(self.report()))
        self.assertEqual(self.report()["status"], "mismatch")

    def test_cli_exit_code_and_path_free_json(self):
        args = ["verify", "--plugin", "happy-core", "--source", str(self.source), "--installed", str(self.installed)]
        with patch("sys.argv", args), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(), 0)
        self.assertEqual(json.loads(output.getvalue())["status"], "samples_match")
        self.assertNotIn(self.directory.name, output.getvalue())
        with patch("sys.argv", args[:-2]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(), 1)

    def test_cli_retired_entrypoint_reports_mismatch_without_private_paths(self):
        self.populate_samples("happy-coding")
        retired = self.installed / "skills/implementation-plan/SKILL.md"
        retired.parent.mkdir()
        retired.write_text("obsolete entrypoint", encoding="utf-8")
        args = ["verify", "--plugin", "happy-coding", "--source", str(self.source), "--installed", str(self.installed)]
        with patch("sys.argv", args), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(), 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "mismatch")
        self.assertEqual(report["session_load"], "not_checked")
        self.assertNotIn(self.directory.name, output.getvalue())


if __name__ == "__main__":
    unittest.main()
