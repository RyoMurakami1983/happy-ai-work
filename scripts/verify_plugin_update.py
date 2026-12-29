"""Compare an installation with a pinned release (--commit) or legacy samples."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path

SAMPLES = {
    "happy-core": (
        ".codex-plugin/plugin.json",
        "skills/choose-path-to-goal/SKILL.md",
        "skills/choose-path-to-goal/agents/openai.yaml",
        "skills/configure-codex-home-agents-and-hooks/SKILL.md",
        "skills/configure-codex-home-agents-and-hooks/agents/openai.yaml",
        "skills/configure-codex-home-agents-and-hooks/assets/AGENTS.md",
        "skills/identify-decision-critical-unknowns/SKILL.md",
        "skills/identify-decision-critical-unknowns/agents/openai.yaml",
        "skills/preserve-room-to-think-and-change/SKILL.md",
        "skills/preserve-room-to-think-and-change/agents/openai.yaml",
        "skills/refine-without-losing-meaning/SKILL.md",
        "skills/refine-without-losing-meaning/agents/openai.yaml",
        "skills/sequence-handoffs-and-dependencies/SKILL.md",
        "skills/sequence-handoffs-and-dependencies/agents/openai.yaml",
        "skills/understand-intent-behind-concerns/SKILL.md",
        "skills/understand-intent-behind-concerns/agents/openai.yaml",
        "skills/verify-completion-and-recover-from-failure/SKILL.md",
        "skills/verify-completion-and-recover-from-failure/agents/openai.yaml",
    ),
    "happy-improvement": (
        ".codex-plugin/plugin.json",
        "skills/improvement-loop/SKILL.md",
        "skills/furikaeri/SKILL.md",
        "skills/skill-eval/SKILL.md",
        "skills/happy-add-issue/SKILL.md",
        "skills/happy-add-issue/agents/openai.yaml",
        "skills/happy-add-issue/references/rework-feedback-preview.md",
    ),
    "happy-coding": (
        "skills/github-issue/SKILL.md",
        "skills/github-issue/agents/openai.yaml",
        "skills/html-questionnaire/SKILL.md",
        "skills/interview-with-docs/SKILL.md",
        "skills/to-prd/SKILL.md",
        "skills/to-prd/assets/NNN_PRD_TEMPLATE.md",
        "skills/technical-design/SKILL.md",
        "skills/technical-design/assets/technical-design.md",
        "skills/technical-design/references/finalization-contract.md",
        "skills/technical-design/references/balanced-coupling.md",
        "skills/technical-design/references/review-ready-design.md",
        "skills/technical-design/references/IMPLEMENTATION_HEURISTICS.md",
        "skills/technical-design/references/TECH_SELECTION_HARNESS.md",
        "skills/technical-design-review/SKILL.md",
        "skills/technical-design-review/references/purpose-driven-design-review.md",
        "skills/workspace-bootstrap/SKILL.md",
        ".codex-plugin/plugin.json",
        "skills/pr-delivery/SKILL.md",
        "skills/pr-delivery/agents/openai.yaml",
        "skills/pr-delivery/references/conditional-delete.md",
        "skills/project-protection/SKILL.md",
        "skills/project-protection/agents/openai.yaml",
        "skills/project-protection/assets/guard.py",
        "skills/project-protection/assets/hooks/pre-commit",
        "skills/project-protection/assets/hooks/pre-push",
        "skills/project-protection/references/arm-validation.md",
        "skills/project-protection/references/protection.md",
        "skills/project-protection/scripts/project_protection.py",
        "skills/implement/SKILL.md",
        "skills/implement/checkpoints/contract_verify.py",
        "skills/implement/references/WORK_ARTIFACTS.md",
        "skills/implement/references/comment-intent.md",
        "skills/implement/references/eval-checklist.md",
        "skills/implement/references/independent-review.md",
        "skills/implement/references/interactive-app-bootstrap-checklist.md",
        "skills/implement/references/runtime-evidence/flaui.md",
        "skills/implement/references/runtime-evidence/playwright.md",
        "skills/implement/references/runtime-evidence/python-gui.md",
        "skills/implement/references/planning.md",
        "skills/implement/references/html-plan.md",
        "skills/implement/assets/NNN_PLAN_TEMPLATE.md",
        "skills/implement/assets/plan.html",
        "skills/implement/scripts/render_plan.py",
        "skills/implement/references/verification-communication.md",
        "skills/debug-and-fix/SKILL.md",
        "skills/non-disruptive-gui-testing/SKILL.md",
        "skills/non-disruptive-gui-testing/agents/openai.yaml",
        "skills/non-disruptive-gui-testing/references/platforms.md",
        "skills/dotnet/SKILL.md",
        "skills/dotnet/references/csharp-practices.md",
        "skills/dotnet/references/concurrency-and-performance.md",
        "skills/dotnet/references/project-contract.md",
        "skills/dotnet-framework-bridge/SKILL.md",
        "skills/dotnet-framework-bridge/references/compatibility-options.md",
        "skills/ci-debug/SKILL.md",
        "skills/deep-review/SKILL.md",
        "skills/deep-review/references/preflight.md",
        "skills/domain-modeling/SKILL.md",
        "skills/domain-modeling/references/CONTEXT-FORMAT.md",
        "skills/domain-modeling/references/DOMAIN-MODEL-FORMAT.md",
        "skills/nuget-local/SKILL.md",
        "skills/nuget-local/references/pack.md",
        "skills/nuget-local/references/consume.md",
        "skills/python/SKILL.md",
        "skills/python/references/coding-practices.md",
        "skills/python/references/project-setup.md",
        "skills/python/references/windows-sandbox-and-uv.md",
        "skills/repo-onboarding/SKILL.md",
        "skills/repo-onboarding/agents/openai.yaml",
        "skills/rust/SKILL.md",
        "skills/rust/references/project-setup.md",
        "skills/tauri/SKILL.md",
        "skills/tauri/references/sidecars-and-distribution.md",
        "skills/typescript/SKILL.md",
        "skills/typescript/references/project-setup.md",
        "skills/linux-deploy/SKILL.md",
        "skills/linux-deploy/references/compose.md",
        "skills/linux-deploy/references/raspberry-pi.md",
        "skills/linux-deploy/references/rollback.md",
        "skills/linux-deploy/references/shared-storage.md",
        "skills/linux-deploy/references/systemd-service-user-migration.md",
        "skills/technical-feasibility-research/SKILL.md",
        "skills/technical-feasibility-research/assets/research-report.md",
        "skills/technical-feasibility-research/references/decision-support.md",
        "skills/technical-feasibility-research/scripts/init_research.py",
        "skills/to-prototype/SKILL.md",
        "skills/to-prototype/assets/starter.html",
        "skills/to-prototype/scripts/init_prototype.py",
        "skills/to-prototype/scripts/validate_prototype.py",
        "skills/app-naming/SKILL.md",
        "skills/app-naming/agents/openai.yaml",
        "skills/app-naming/references/search.md",
        "skills/app-icon-design/SKILL.md",
        "skills/app-icon-design/agents/openai.yaml",
        "skills/app-icon-design/references/delivery.md",
        "skills/app-icon-design/scripts/compare.py",
        "skills/microsoft-store-readiness/SKILL.md",
        "skills/microsoft-store-readiness/agents/openai.yaml",
        "skills/microsoft-store-readiness/references/checklist.md",
        "skills/microsoft-store-readiness/references/validation.md",
        "skills/microsoft-store-readiness/scripts/validate_store_readiness.py",
        "skills/ui-design/SKILL.md",
        "skills/wpf/SKILL.md",
    ),
    "happy-docs": (
        ".codex-plugin/plugin.json",
        "skills/home-video/SKILL.md",
        "skills/home-video/agents/openai.yaml",
        "skills/home-video/references/edit.md",
        "skills/home-video/references/select.md",
        "skills/home-video/references/render.md",
        "skills/home-video/scripts/assemble.py",
        "skills/home-video/scripts/finish.py",
        "skills/home-video/scripts/vegas.ps1",
        "skills/home-video/scripts/Apply.cs.template",
        "skills/home-video/assets/presets.csv",
        *(f"skills/home-video/assets/{number:03}.jpg" for number in range(1, 978, 20)),
        "skills/software-tutorial-video/SKILL.md",
        "skills/software-tutorial-video/agents/openai.yaml",
        "skills/software-tutorial-video/references/ffmpeg-subtitles.md",
        "skills/software-tutorial-video/references/visual-cues.md",
        "skills/software-tutorial-video/references/visual-direction.md",
        "skills/software-tutorial-video/scripts/check_narration.py",
        "skills/software-tutorial-video/references/project.md",
        "skills/software-tutorial-video/scripts/graphics.py",
        "skills/software-tutorial-video/scripts/inspection.py",
        "skills/software-tutorial-video/scripts/make_video.py",
        "skills/software-tutorial-video/scripts/media.py",
        "skills/software-tutorial-video/scripts/timeline.py",
        "skills/software-tutorial-video/scripts/evidence.py",
        "skills/software-tutorial-video/scripts/gentle_piano.py",
        "skills/software-tutorial-video/scripts/narrate.py",
    ),
    "happy-preview": (
        ".codex-plugin/plugin.json",
        "skills/game-development/SKILL.md",
        "skills/game-development/agents/openai.yaml",
        "skills/game-development/references/assets.md",
        "skills/game-development/references/audio.md",
        "skills/game-development/references/game-feel.md",
        "skills/game-development/references/playtest.md",
        "skills/game-development/references/production.md",
        "skills/reference-driven-design/SKILL.md",
        "skills/reference-driven-design/agents/openai.yaml",
        "skills/agent-team/SKILL.md",
        "skills/no-prose/SKILL.md",
        "skills/no-prose/agents/openai.yaml",
        "skills/formal-verification/SKILL.md",
        "skills/formal-verification/agents/openai.yaml",
        "skills/formal-verification/references/save-order.md",
        "skills/formal-verification/scripts/SaveOrder.cs",
        "skills/wpf-webview-typescript/SKILL.md",
        "skills/wpf-webview-typescript/references/boundary.md",
        "skills/wpf-webview-typescript/references/workload.md",
    ),
}

# Checking the directory also catches an obsolete SKILL.md entrypoint, without
# enumerating or reading any retired content in the selected installation.
ABSENT_PATHS = {
    "happy-core": (
        "skills/interview-me",
        "skills/furikaeri",
        "skills/sen-no-sen-to-go-no-sen",
        "skills/workspace-bootstrap",
        "skills/improvement-loop",
        "skills/happy-add-issue",
        "skills/github-issue",
        "skills/skill-eval",
        "skills/home-bootstrap",
        "skills/iwakan-to-omoi",
        "skills/kime-zanshin",
        "skills/mokuteki-to-michi",
        "skills/sennosen-to-gonosen",
        "skills/tanka-to-haiku",
        "skills/toi-to-mikiwame",
        "skills/yohaku",
    ),
    "happy-coding": ("skills/implementation-plan",),
    "happy-preview": (
        "skills/tanka-to-haiku", "skills/pr-delivery", "skills/yohaku", "skills/kime-zanshin",
        "skills/project-protection",
        "skills/software-tutorial-video",
        "skills/linux-deploy",
        "skills/technical-feasibility-research",
        "skills/to-prototype",
    ),
}


class InvalidSource(ValueError):
    """Only use public, path-free reasons in the report."""


def tracked_source(plugin: str, source: Path, commit: str) -> dict[str, dict[str, str]]:
    """Derive the allowed relative paths from Git, never from the installation."""
    repo = source.parent.parent.resolve(strict=True)
    prefix = f"plugins/{plugin}"
    if plugin not in SAMPLES or source.resolve(strict=True) != repo / prefix:
        raise InvalidSource("Expected the selected plugins/<name> directory at the checkout root.")

    # A parent Git command may point Git at a different repository or index.
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_NO_LAZY_FETCH="1", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

    def git(*args: str) -> bytes:
        return subprocess.run(
            ["git", "--no-optional-locks", "--no-replace-objects", *args],
            cwd=repo, env=environment, check=True, capture_output=True,
        ).stdout

    if git("rev-parse", "--show-prefix").strip() or git("rev-parse", "--verify", "HEAD").strip().decode() != commit:
        raise InvalidSource("The checkout must be at the requested full commit SHA.")
    if git("status", "--porcelain", "--untracked-files=all", "--", prefix):
        raise InvalidSource("The selected source plugin has local changes.")

    files = {}
    for entry in git("ls-tree", "-r", "-z", f"{commit}:{prefix}").split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.decode("utf-8").split("\t", 1)
        mode, kind, oid = metadata.split()
        if mode not in ("100644", "100755") or kind != "blob":
            raise InvalidSource("The release includes a link or other unsupported entry.")
        if "\\" in name or ":" in name or any(part in ("", ".", "..") for part in name.split("/")):
            raise InvalidSource("The release includes a non-portable path.")
        path = repo / prefix / name
        if path.resolve(strict=True) != path or not path.is_file():
            raise InvalidSource("Expected regular source files inside the plugin.")
        content = path.read_bytes()
        # Even a clean Git status can conceal edited bytes (e.g. assume-unchanged).
        blob = hashlib.new("sha1" if len(oid) == 40 else "sha256", usedforsecurity=False)
        blob.update(f"blob {len(content)}\0".encode())
        blob.update(content)
        if blob.hexdigest() != oid:
            raise InvalidSource("Source bytes differ from the release.")
        if name == ".codex-plugin/plugin.json":
            manifest = json.loads(content)
            if not isinstance(manifest, dict) or manifest.get("name") != plugin:
                raise InvalidSource("The release manifest does not identify the selected plugin.")
        files[name] = {"state": "present", "sha256": hashlib.sha256(content).hexdigest()}
    if ".codex-plugin/plugin.json" not in files or not any(name.endswith("/SKILL.md") for name in files):
        raise InvalidSource("The release must include a plugin manifest and a skill.")
    return files


def fingerprint(root: Path, relative: str) -> dict[str, str]:
    """Do not traverse symlinks outside the explicitly selected plugin root."""
    try:
        root = root.resolve()
        path = root / relative
        resolved = path.resolve()
        if not resolved.is_relative_to(root):
            return {"state": "outside_root"}
        if resolved != path or not stat.S_ISREG(path.stat().st_mode):
            return {"state": "unreadable"}
        content = path.read_bytes()
    except FileNotFoundError:
        return {"state": "missing"}
    except (OSError, RuntimeError):
        return {"state": "unreadable"}
    return {"state": "present", "sha256": hashlib.sha256(content).hexdigest()}


def absence_state(root: Path, relative: str) -> dict[str, str]:
    """Require retired paths to be absent, including dangling symlink entries."""
    try:
        path = root / relative
        if not path.resolve().is_relative_to(root.resolve()):
            return {"state": "outside_root"}
        path.lstat()
    except FileNotFoundError:
        return {"state": "absent"}
    except (OSError, RuntimeError):
        return {"state": "unreadable"}
    return {"state": "present"}


def compare(plugin: str, source: Path, installed: Path | None, *, commit: str | None = None) -> dict[str, object]:
    if commit is None:
        expected_files = {name: fingerprint(source, name) for name in SAMPLES[plugin]}
        success = "samples_match"
    else:
        try:
            expected_files = tracked_source(plugin, source, commit)
            if installed is not None and installed.resolve() == source.resolve():
                raise InvalidSource("The source checkout cannot serve as the installed copy.")
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
            return {
                "plugin": plugin, "status": "invalid_source", "session_load": "not_checked",
                "files": [], "absent_paths": [],
                "reason": str(exc) if isinstance(exc, InvalidSource) else "Could not verify the release checkout.",
            }
        success = "tracked_files_match"
    files = []
    matched = installed is not None
    for relative, expected in expected_files.items():
        actual = fingerprint(installed, relative) if installed is not None else {"state": "not_checked"}
        matches = expected["state"] == "present" and expected == actual
        matched &= matches
        files.append({"file": relative, "source": expected, "installed": actual, "matches": matches})
    absent_paths = []
    for relative in ABSENT_PATHS.get(plugin, ()):
        expected = absence_state(source, relative)
        actual = absence_state(installed, relative) if installed is not None else {"state": "not_checked"}
        matches = expected["state"] == "absent" and expected == actual
        matched &= matches
        absent_paths.append({"path": relative, "source": expected, "installed": actual, "matches": matches})
    status = success if matched else "mismatch"
    if installed is None:
        status = "not_checked"
    return {
        "plugin": plugin,
        **({"commit": commit} if commit is not None else {}),
        "status": status,
        "files": files,
        "absent_paths": absent_paths,
        "session_load": "not_checked",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin", choices=SAMPLES, required=True)
    parser.add_argument("--source", type=Path, required=True, help="Plugin root in the verified source checkout")
    parser.add_argument("--commit", help="Recommended: full release SHA to check all tracked files (omit for samples)")
    parser.add_argument("--installed", type=Path, help="Actual installedPath confirmed by Codex; never guess it")
    args = parser.parse_args()
    report = compare(args.plugin, args.source, args.installed, commit=args.commit)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] in ("samples_match", "tracked_files_match") else 1


if __name__ == "__main__":
    raise SystemExit(main())
