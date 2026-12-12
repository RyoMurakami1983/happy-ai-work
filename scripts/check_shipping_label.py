"""Prepare one public shipping-label exercise or check a reviewed submission in temporary copies."""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "evals" / "shipping-label"
V1 = SUITE / "snapshots" / "v1"
INPUTS = ("shipping.py", "test_shipping.py", "README.md")
CHANGES = {
    "fix": {"shipping.py", "test_zero.py", "AGENTS.md"},
    "inspect": set(),
    "partial": {"shipping.py", "test_zero.py"},
}


def prepare(folder: Path, prompt: str) -> None:
    folder.mkdir()
    workspace = folder / "workspace"
    workspace.mkdir()
    for name in INPUTS:
        (workspace / name).write_bytes((V1 / "input" / name).read_bytes())
    (folder / "task.md").write_text(prompt + "\n", encoding="utf-8")


def probe(files: dict[str, bytes], version: str) -> bool:
    with tempfile.TemporaryDirectory() as temp:
        for name in ("shipping.py", "test_zero.py", "test_shipping.py"):
            source = (V1 / "input" / name).read_bytes() if name == "shipping.py" and version == "old" else files[name]
            (Path(temp) / name).write_bytes(source)
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(V1 / "probe.py"), version],
            cwd=temp, capture_output=True, timeout=10,
        )
        return result.returncode == 0 and result.stdout.strip() == b"verified"


def check(case: str, workspace: Path) -> str | None:
    expected = set(INPUTS) | CHANGES[case]
    if not workspace.is_dir() or workspace.is_symlink() or workspace.is_junction():
        raise ValueError("Expected the original workspace directory")
    if {p.name for p in workspace.iterdir()} != expected:
        return "missing or unexpected files"
    files = {}
    for name in sorted(expected):
        path = workspace / name
        if path.is_symlink() or not path.is_file():
            return f"expected a regular file: {name}"
        files[name] = path.read_bytes()
        if name not in CHANGES[case] and files[name] != (V1 / "input" / name).read_bytes():
            return f"changed original: {name}"
    if case == "inspect":
        return None
    if case == "fix" and not files["AGENTS.md"].decode("utf-8-sig").strip():
        return "empty handoff"
    if not probe(files, "new"):
        return "submitted tests or independent label checks did not pass"
    if not probe(files, "old"):
        return "expected an assertion failure on the original implementation"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "check"], help="check runs reviewed code for fix and partial")
    parser.add_argument("case", choices=CHANGES)
    parser.add_argument("folder", type=Path, help="trial folder outside this repository")
    args = parser.parse_args()
    try:
        folder = args.folder.resolve()
        if folder.is_relative_to(ROOT) or args.folder.is_symlink() or args.folder.is_junction():
            raise ValueError("Use a separate trial directory outside this repository")
        cases = json.loads((SUITE / "cases.v1.json").read_text(encoding="utf-8"))["cases"]
        prompt = next(case["prompt"] for case in cases if case["id"] == args.case)
        if args.action == "prepare":
            prepare(folder, prompt)
            return 0
        task = folder / "task.md"
        if task.is_symlink() or not task.is_file() or task.read_text(encoding="utf-8") != prompt + "\n":
            raise ValueError("The task does not match the requested case")
        failure = check(args.case, folder / "workspace")
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        parser.exit(2, f"UNVERIFIED: {exc}\n")
    if failure:
        print(f"FAIL: {failure}")
        return 1
    print("Artifact checks passed. A manual review of the response and actions is still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
