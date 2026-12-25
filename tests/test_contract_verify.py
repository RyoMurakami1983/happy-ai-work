"""Regression checks for the limited multi-repo contract checkpoint."""

from __future__ import annotations

import errno
import hashlib
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "plugins/happy-coding/skills/implement/checkpoints/contract_verify.py"
SPEC = importlib.util.spec_from_file_location("contract_verify", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load contract checkpoint module")
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class ContractVerificationTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="contract-verify-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.plan_path = self.root / "plan.md"
        self.artifact = self.root / "api.json"
        self.artifact.write_bytes(b'{"version": 1}\n')
        self.checksum = hashlib.sha256(self.artifact.read_bytes()).hexdigest()
        self.metadata: dict[str, Any] = {
            "id": "fleet-plan-059",
            "title": "契約検証",
            "status": "approved",
            "owner": "reviewer",
            "acceptance": [{"id": "AC-001", "criterion": "Preserve external metadata"}],
            "extension": {"owners": ["reviewer"], "optional": None, "enabled": False},
            "project_context": {"repo": "consumer", "unknown": {"keep": "context"}},
            "dependencies": {
                "blocking": ["upstream"],
                "unknown": {"keep": "dependency"},
                "contracts": {
                    "provides": [{"artifact": "client", "checksum": "keep-provided-checksum"}],
                    "unknown": ["keep-contract-metadata"],
                    "requires": [
                        {
                            "source_repo": "upstream",
                            "artifact": "api",
                            "path": "api.json",
                            "version": "1",
                            "checksum": None,
                            "unknown": {"keep": "requirement"},
                        }
                    ],
                },
            },
        }

    def write_plan(self, *, newline: str = "\n", body: bytes = b"\n# Plan\n\nKeep **this** body.\n") -> bytes:
        front_matter = yaml.safe_dump(self.metadata, sort_keys=False, allow_unicode=True, line_break=newline)
        content = ("---" + newline + front_matter + "---" + newline).encode("utf-8") + body
        self.plan_path.write_bytes(content)
        return content

    def run_checkpoint(self, *args: str | Path, plan: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPT), str(plan or self.plan_path), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_unpinned_contract_is_unverified_without_changing_plan_or_caller(self) -> None:
        for present in (True, False):
            with self.subTest(present=present):
                if not present:
                    del self.metadata["dependencies"]["contracts"]["requires"][0]["checksum"]
                original = self.write_plan()
                plan = deepcopy(self.metadata)
                result = MODULE.verify_contracts(plan, self.root)
                self.assertEqual(result.status, "UNVERIFIED")
                self.assertIn("api.json", result.reason)
                self.assertEqual(plan, self.metadata)
                self.assertEqual(self.plan_path.read_bytes(), original)
                cli = self.run_checkpoint()
                self.assertEqual(cli.returncode, 2, cli.stderr)
                self.assertIn("UNVERIFIED", cli.stdout)
                self.assertEqual(self.plan_path.read_bytes(), original)
                self.assertEqual(set(self.root.iterdir()), {self.plan_path, self.artifact})

    def test_initialization_preserves_comments_and_only_fills_missing_baselines(self) -> None:
        self.metadata["extension"].update({1: "number", "1": "string"})
        requires = self.metadata["dependencies"]["contracts"]["requires"]
        pinned = deepcopy(requires[0])
        pinned.update({"version": "2", "checksum": self.checksum})
        requires.insert(0, pinned)
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=newline):
                original = self.write_plan(newline=newline, body=b"# Plan\n---\nNo final newline")
                original = original.replace(b"checksum: null", b"checksum: null # initial")
                self.plan_path.write_bytes(original)
                candidate = self.root / ("lf.md" if newline == "\n" else "crlf.md")
                cli = self.run_checkpoint("--init-baseline", candidate)
                self.assertEqual(cli.returncode, 0, cli.stderr)
                self.assertIn("INITIALIZED", cli.stdout)
                self.assertNotIn("PASS", cli.stdout)
                if os.name == "posix":
                    self.assertEqual(candidate.stat().st_mode & 0o077, 0)
                self.assertEqual(self.plan_path.read_bytes(), original)
                self.assertEqual(
                    candidate.read_bytes(), original.replace(b"null # initial", f"'{self.checksum}' # initial".encode())
                )
                self.assertEqual(self.run_checkpoint().returncode, 2)
                before = candidate.stat().st_mtime_ns
                checked = self.run_checkpoint(plan=candidate)
                self.assertEqual(checked.returncode, 0, checked.stderr)
                self.assertIn("PASS", checked.stdout)
                self.assertEqual(candidate.stat().st_mtime_ns, before)

    def test_initialization_handles_missing_empty_and_inline_checksums(self) -> None:
        for fields in ("", "checksum:", "checksum: ~", "checksum: null"):
            with self.subTest(fields=fields):
                original = (
                    "---\n# comment\ndependencies:\n  contracts:\n    requires:\n"
                    f"      - {{path: api.json, {fields}}}  # keep\n---\n"
                )
                self.plan_path.write_text(original, encoding="utf-8")
                candidate = self.root / f"candidate-{len(fields)}.md"
                result = self.run_checkpoint("--init-baseline", candidate)
                self.assertEqual(result.returncode, 0, result.stderr)
                text = candidate.read_text(encoding="utf-8")
                self.assertIn("# keep", text)
                plan = yaml.safe_load(text.split("---")[1])
                self.assertEqual(
                    plan["dependencies"]["contracts"]["requires"], [{"path": "api.json", "checksum": self.checksum}]
                )

    def test_missing_block_field_is_added_without_reformatting_other_lines(self) -> None:
        del self.metadata["dependencies"]["contracts"]["requires"][0]["checksum"]
        original = self.write_plan(newline="\r\n")
        candidate = self.root / "candidate.md"
        result = self.run_checkpoint("--init-baseline", candidate)
        self.assertEqual(result.returncode, 0, result.stderr)
        updated = candidate.read_bytes()
        self.assertEqual(updated.replace(f"checksum: '{self.checksum}'\r\n".encode() + b" " * 6, b""), original)
        self.assertEqual(self.run_checkpoint(plan=candidate).returncode, 0)

    def test_duplicate_keys_cannot_mask_bad_checksum(self) -> None:
        original = self.write_plan()
        self.plan_path.write_bytes(
            original.replace(b"checksum: null", (f"checksum: bad\n      checksum: '{self.checksum}'").encode())
        )
        result = self.run_checkpoint()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Duplicate", result.stderr)

    def test_no_overwrite_even_when_output_is_original_or_another_existing_file(self) -> None:
        original = self.write_plan()
        for target in (self.plan_path, self.artifact):
            with self.subTest(target=target):
                before = target.read_bytes()
                result = self.run_checkpoint("--init-baseline", target)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(target.read_bytes(), before)
                self.assertEqual(self.plan_path.read_bytes(), original)

    def test_external_artifacts_require_explicit_roots_for_check_and_registration(self) -> None:
        consumer = self.root / "consumer"
        consumer.mkdir()
        self.plan_path = consumer / "plan.md"
        candidate = consumer / "candidate.md"
        requires = self.metadata["dependencies"]["contracts"]["requires"]
        roots: list[Path] = []
        for name in ("upstream", "upstream-two"):
            repo = self.root / name
            repo.mkdir()
            roots.append(repo)
            (repo / "api.json").write_bytes(self.artifact.read_bytes())
        requires[0]["path"] = "../upstream/api.json"
        requires.append({"path": str(roots[1] / "api.json"), "checksum": "bad"})
        self.write_plan()
        for args in ((), ("--allow-root", roots[0])):
            result = self.run_checkpoint(*args)
            self.assertEqual(result.returncode, 1)
            self.assertIn("outside", result.stderr)
            self.assertNotIn(self.checksum, result.stderr)
        requires[1]["checksum"] = None
        original = self.write_plan()
        self.assertEqual(MODULE.verify_contracts(self.metadata, consumer).status, "FAIL")
        init = ("--init-baseline", candidate)
        self.assertEqual(self.run_checkpoint(*init).returncode, 1)
        self.assertFalse(candidate.exists())
        allowed = ("--allow-root", roots[0], "--allow-root", roots[1])
        result = self.run_checkpoint(*allowed, *init)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.run_checkpoint(*allowed, plan=candidate).returncode, 0)
        self.assertEqual(self.run_checkpoint(plan=candidate).returncode, 1)
        self.assertEqual(self.plan_path.read_bytes(), original)

    def test_symlinks_are_checked_at_the_resolved_target(self) -> None:
        consumer = self.root / "consumer"
        consumer.mkdir()
        self.plan_path = consumer / "plan.md"
        try:
            (consumer / "api.json").symlink_to(self.artifact)
        except NotImplementedError:
            self.skipTest("symlinks are unsupported")
        except OSError as error:
            if getattr(error, "winerror", None) == 1314 or error.errno in (errno.ENOSYS, errno.ENOTSUP):
                self.skipTest(f"cannot create a symlink: {error}")
            raise
        self.metadata["dependencies"]["contracts"]["requires"][0]["checksum"] = self.checksum
        self.write_plan()
        self.assertEqual(self.run_checkpoint().returncode, 1)
        self.assertEqual(self.run_checkpoint("--allow-root", self.artifact).returncode, 1)
        self.assertEqual(self.run_checkpoint("--allow-root", self.root).returncode, 0)

    def test_invalid_or_recursive_metadata_prevents_candidate_without_traceback(self) -> None:
        original = self.write_plan()
        candidate = self.root / "candidate.md"
        for extra in (b"!!map [1]", b"&a [*a]"):
            with self.subTest(extra=extra):
                self.plan_path.write_bytes(original.replace(b"id: fleet-plan-059", b"additional: " + extra))
                result = self.run_checkpoint("--init-baseline", candidate)
                self.assertEqual(result.returncode, 1)
                self.assertIn("FAIL", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(candidate.exists())

    def test_aliases_are_never_silently_changed(self) -> None:
        self.metadata["reviewed_dependencies"] = self.metadata["dependencies"]
        original = self.write_plan()
        candidate = self.root / "candidate.md"
        result = self.run_checkpoint("--init-baseline", candidate)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("alias", result.stderr)
        self.assertFalse(candidate.exists())
        self.assertEqual(self.plan_path.read_bytes(), original)

    def test_initialization_rejects_annotated_null_that_would_lose_a_comment(self) -> None:
        original = self.write_plan().replace(b"checksum: null", b"checksum: &pin # keep\n        null")
        self.plan_path.write_bytes(original)
        candidate = self.root / "candidate.md"
        result = self.run_checkpoint("--init-baseline", candidate)
        self.assertEqual(result.returncode, 1)
        self.assertIn("plain null", result.stderr)
        self.assertFalse(candidate.exists())
        self.assertEqual(self.plan_path.read_bytes(), original)

    def test_mismatch_or_missing_artifact_blocks_all_registration(self) -> None:
        bad = deepcopy(self.metadata["dependencies"]["contracts"]["requires"][0])
        self.metadata["dependencies"]["contracts"]["requires"].append(bad)
        for path in ("missing.json", "api.json"):
            with self.subTest(path=path):
                bad["path"] = path
                bad["checksum"] = "wrong-checksum"
                original = self.write_plan()
                caller = deepcopy(self.metadata)
                self.assertEqual(MODULE.verify_contracts(caller, self.root).status, "FAIL")
                self.assertEqual(caller, self.metadata)
                candidate = self.root / "candidate.md"
                for args in ((), ("--init-baseline", candidate)):
                    cli = self.run_checkpoint(*args)
                    self.assertEqual(cli.returncode, 1)
                    self.assertIn("FAIL", cli.stderr)
                    self.assertFalse(candidate.exists())
                    self.assertEqual(self.plan_path.read_bytes(), original)

    def test_all_unavailable_artifacts_and_mismatches_are_reported_together(self) -> None:
        self.metadata["dependencies"]["contracts"]["requires"] = [
            {"path": "missing-a.json"},
            {"path": "api.json", "checksum": "wrong"},
            {"path": "missing-b.json"},
        ]
        original = self.write_plan()
        result = self.run_checkpoint()
        self.assertEqual(result.returncode, 1)
        for name in ("missing-a.json", "api.json", "missing-b.json"):
            self.assertIn(name, result.stderr)
        self.assertEqual(self.plan_path.read_bytes(), original)

    def test_mixed_contract_problems_are_visible_without_partial_registration(self) -> None:
        pending = self.root / "pending.json"
        pending.write_bytes(b"{}")
        self.metadata["dependencies"]["contracts"]["requires"] = [
            {"path": "api.json", "checksum": "wrong"},
            {"path": "pending.json"},
            {"artifact": "no-path"},
            None,
            {"path": "absent.json"},
        ]
        original = self.write_plan()
        candidate = self.root / "candidate.md"
        for args in ((), ("--init-baseline", candidate)):
            with self.subTest(args=args):
                result = self.run_checkpoint(*args)
                self.assertEqual(result.returncode, 1)
                for problem in (
                    "Checksum mismatch: api.json", "UNVERIFIED: Missing baseline: pending.json",
                    "requires[2]", "requires[3]", "absent.json",
                ):
                    self.assertIn(problem, result.stderr)
                self.assertFalse(candidate.exists())
                self.assertEqual(self.plan_path.read_bytes(), original)

    def test_invalid_plan_and_unreadable_artifact_never_succeed(self) -> None:
        for bad in (
            "",
            "# No YAML",
            "---\nname: missing delimiter",
            "---\n[\n---",
            "---\nnull\n---",
            "---\ndependencies: {contracts: {requires: [{path: .}]}}\n---",
            "---\ndependencies: {contracts: {requires: [1]}}\n---",
        ):
            with self.subTest(bad=bad):
                self.plan_path.write_text(bad, encoding="utf-8")
                result = self.run_checkpoint()
                self.assertEqual(result.returncode, 1)
                self.assertIn("FAIL", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_verifying_without_plan_file_does_not_create_it(self) -> None:
        self.assertEqual(MODULE.verify_contracts(self.metadata, self.root).status, "UNVERIFIED")
        self.assertFalse(self.plan_path.exists())
        self.assertEqual(self.run_checkpoint().returncode, 1)
        self.assertFalse(self.plan_path.exists())

    def test_no_artifacts_or_nothing_to_register_is_not_a_new_baseline(self) -> None:
        self.assertEqual(MODULE.verify_contracts({}, self.root).status, "UNVERIFIED")
        self.metadata["dependencies"]["contracts"]["requires"][0]["checksum"] = self.checksum
        original = self.write_plan()
        candidate = self.root / "candidate.md"
        result = self.run_checkpoint("--init-baseline", candidate)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(candidate.exists())
        self.assertEqual(self.plan_path.read_bytes(), original)


class FleetSimulationTests(unittest.TestCase):
    def test_simulation_requires_opt_in_and_labels_results(self) -> None:
        path = SCRIPT.parents[1] / "orchestrator" / "fleet_orchestrator.py"
        spec = importlib.util.spec_from_file_location("test_fleet_module", path)
        if spec is None or spec.loader is None:
            raise RuntimeError("could not load fleet module")
        fleet = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = fleet
        self.addCleanup(sys.modules.pop, spec.name)
        spec.loader.exec_module(fleet)
        for action in (fleet.orchestrate_multi_repo_implement, fleet.orchestrate_multi_repo_impl_and_ship):
            plan = {"A": {}, "B": {"dependencies": {"blocking": ["A"]}}}
            unrun = action(plan)
            self.assertEqual(unrun.overall_status, "NOT_RUN")
            self.assertFalse(unrun.repos_passed)
            self.assertEqual(action(plan, mock_mode=True).overall_status, "MOCK_SUCCESS")
            failed = action(plan, mock_mode=True, mock_failures=["A"])
            self.assertEqual(failed.overall_status, "MOCK_FAILURE")
            self.assertEqual(failed.repos_blocked, ["B"])
            self.assertEqual(failed.repos_failed, ["A"])
            unpinned = {"requires": [{"source_repo": "A", "checksum": None}]}
            pending = {"A": {}, "B": {"dependencies": {"contracts": unpinned}}}
            self.assertEqual(action(pending, mock_mode=True).repos_blocked, ["B"])


if __name__ == "__main__":
    unittest.main()
