"""Read-only SHA-256 verification and explicit first-time baseline candidates for fleet plan.md."""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class CheckpointResult:
    status: str
    reason: str


class _PlanLoader(yaml.SafeLoader):
    """Do not let a repeated contract key silently hide an earlier requirement."""

    def construct_mapping(self, node, deep=False):
        if not isinstance(node, yaml.MappingNode):
            raise ValueError("Expected a YAML mapping")
        keys = [(key.tag, key.value) for key, _ in node.value if isinstance(key, yaml.ScalarNode)]
        if len(keys) != len(set(keys)):
            raise ValueError("Duplicate YAML mapping key")
        return super().construct_mapping(node, deep=deep)


def _requirements(plan: dict[str, Any]) -> list[Any]:
    data: Any = plan
    for key in ("dependencies", "contracts", "requires"):
        if not isinstance(data, dict):
            raise ValueError(f"Expected a mapping containing {key}")
        if key not in data:
            return []
        data = data[key]
    if not isinstance(data, list):
        raise ValueError("dependencies.contracts.requires must be a list of mappings")
    return data


def _inspect(
    plan: dict[str, Any], root: Path, allowed_roots: tuple[Path, ...]
) -> tuple[CheckpointResult, dict[int, str]]:
    """Collect missing baselines separately. Any failed check prevents all registration."""
    requires = _requirements(plan)
    if not requires:
        return CheckpointResult("UNVERIFIED", "No required contracts to verify"), {}

    roots = [directory.resolve(strict=True) for directory in (root, *allowed_roots)]
    for directory in roots:
        if not directory.is_dir():
            raise ValueError(f"Expected a directory for artifact root: {directory}")
    missing: dict[int, str] = {}
    failures: list[str] = []
    for index, item in enumerate(requires):
        if not isinstance(item, dict):
            failures.append(f"requires[{index}] must be a mapping")
            continue
        name = item.get("path")
        if not isinstance(name, str) or not name:
            failures.append(f"requires[{index}] needs a file path")
            continue
        try:
            artifact = (root / name).resolve(strict=True)
            if not any(artifact.is_relative_to(directory) for directory in roots):
                failures.append(f"Artifact outside allowed directories: {name}")
                continue
            if not artifact.is_file():
                failures.append(f"Not a file: {name}")
                continue
            with artifact.open("rb") as handle:
                digest = hashlib.file_digest(handle, "sha256").hexdigest()
        except OSError as error:
            failures.append(f"Cannot read artifact {name}: {error.strerror}")
            continue
        except (ValueError, RuntimeError) as error:
            failures.append(f"Invalid path at requires[{index}]: {error}")
            continue
        expected = item.get("checksum")
        if expected is None:
            missing[index] = digest
        elif expected != digest:
            failures.append(f"Checksum mismatch: {name} (expected {expected}, got {digest})")

    if missing:
        names = ", ".join(requires[index]["path"] for index in missing)
        reason = f"Missing baseline: {names}"
        if not failures:
            return CheckpointResult("UNVERIFIED", reason), missing
        failures.append(f"UNVERIFIED: {reason}")
    if failures:
        return CheckpointResult("FAIL", "\n".join(failures)), {}
    return CheckpointResult("PASS", f"Matched {len(requires)} SHA-256 checksums"), {}


def verify_contracts(
    plan_dict: dict[str, Any], repo_root: Path, *, allowed_roots: tuple[Path, ...] = ()
) -> CheckpointResult:
    """Compare pinned checksums without modifying either the caller's plan or any file."""
    try:
        return _inspect(plan_dict, repo_root, allowed_roots)[0]
    except (ValueError, OSError, RuntimeError) as error:
        return CheckpointResult("FAIL", str(error))


def _front_matter(plan_path: Path) -> tuple[str, str, str]:
    lines = plan_path.read_bytes().decode("utf-8").splitlines(keepends=True)
    if lines and lines[0].lstrip("\ufeff").rstrip() == "---":
        for index, line in enumerate(lines[1:], start=1):
            if line.rstrip() == "---":
                return lines[0], "".join(lines[1:index]), "".join(lines[index:])
    raise ValueError("Expected plan.md with YAML front matter between --- delimiters")


def _candidate(header: str, plan: dict[str, Any], missing: dict[int, str]) -> str:
    """Splice only unpinned values, retaining comments, spacing, unknown fields and line endings."""
    node = yaml.compose(header, Loader=yaml.SafeLoader)
    for key in ("dependencies", "contracts", "requires"):
        if not isinstance(node, yaml.MappingNode):
            raise ValueError("Expected direct mappings for contract registration")
        values = [val for field, val in node.value if field.value == key]
        if len(values) != 1:
            raise ValueError(f"Expected a single explicit {key} for contract registration")
        node = values[0]
    if not isinstance(node, yaml.SequenceNode):
        raise ValueError("Expected a sequence of required contracts")

    edits: list[tuple[int, int, str]] = []
    requires = list(_requirements(plan))
    for index, digest in missing.items():
        entry = node.value[index]
        if not isinstance(entry, yaml.MappingNode):
            raise ValueError(f"Expected a mapping at requires[{index}]")
        checksums = [val for field, val in entry.value if field.value == "checksum"]
        if checksums:
            value = checksums[0]
            start, end = value.start_mark.index, value.end_mark.index
            if header[start:end] not in ("", "~", "null", "Null", "NULL"):
                raise ValueError(f"Use a plain null checksum at requires[{index}] to preserve YAML annotations")
            edits.append((start, end, (" " if start == end else "") + f"'{digest}'"))
        else:
            first = entry.value[0][0].start_mark
            separator = ", " if entry.flow_style else ("\r\n" if "\r\n" in header else "\n") + " " * first.column
            edits.append((first.index, first.index, f"checksum: '{digest}'{separator}"))
        requires[index] = {**requires[index], "checksum": digest}
    # Copy the updated path so changes to aliased metadata fail the comparison below.
    dependencies = plan["dependencies"]
    contracts = {**dependencies["contracts"], "requires": requires}
    expected = {**plan, "dependencies": {**dependencies, "contracts": contracts}}
    for start, end, value in sorted(edits, reverse=True):
        header = header[:start] + value + header[end:]
    if yaml.load(header, Loader=_PlanLoader) != expected:
        raise ValueError("Registration would also change other metadata, check YAML aliases")
    return header


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("plan", type=Path, help="Fleet plan.md with paths relative to its directory")
    parser.add_argument(
        "--allow-root",
        type=Path,
        action="append",
        default=[],
        metavar="PATH",
        help="Allow reading contracts from this additional directory (repeatable)",
    )
    parser.add_argument("--init-baseline", type=Path, metavar="NEW_PLAN", help="Create a separate candidate plan")
    args = parser.parse_args()
    try:
        start, header, tail = _front_matter(args.plan)
        plan = yaml.load(header, Loader=_PlanLoader)
        result, missing = _inspect(plan, args.plan.parent, tuple(args.allow_root))
        if args.init_baseline is not None and result.status != "FAIL":
            if not missing:
                raise ValueError("No missing baselines to register")
            if args.init_baseline.parent.resolve() != args.plan.parent.resolve():
                raise ValueError("Use a new file in the plan directory so artifact paths stay valid")
            content = start + _candidate(header, plan, missing) + tail
            fd = os.open(args.init_baseline, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(content.encode("utf-8"))
            result = CheckpointResult("INITIALIZED", f"Review candidate against upstream: {args.init_baseline}")
    except (ValueError, OSError, RuntimeError, yaml.YAMLError) as error:
        result = CheckpointResult("FAIL", str(error))
    print(f"{result.status}: {result.reason}", file=sys.stderr if result.status == "FAIL" else sys.stdout)
    return {"PASS": 0, "INITIALIZED": 0, "FAIL": 1, "UNVERIFIED": 2}[result.status]


if __name__ == "__main__":
    raise SystemExit(main())
