#!/usr/bin/env python3
"""Preview and apply Codex home instructions and skill catalog settings."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

START = "<!-- happy-ai-work:start -->"
END = "<!-- happy-ai-work:end -->"


def managed_body(text: str, *, required: bool = False) -> str | None:
    if START not in text and END not in text and not required:
        return None
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError("incomplete or duplicate managed-section markers")
    start, end = text.index(START), text.index(END)
    if start >= end:
        raise ValueError("managed-section markers are reversed")
    return text[start + len(START):end]


def codex_home() -> Path:
    configured = os.environ.get("CODEX_HOME")
    return Path(configured).expanduser() if configured else Path.home() / ".codex"


def merge(existing: str, managed: str) -> str:
    managed = managed.strip() + "\n"
    managed_body(managed, required=True)
    if not managed.startswith(START) or not managed.endswith(END + "\n"):
        raise ValueError("template contains text outside the managed-section markers")
    if managed_body(existing) is not None:
        before, remainder = existing.split(START, 1)
        _, after = remainder.split(END, 1)
        return before + managed.rstrip("\n") + after
    if not existing:
        return managed
    if existing.endswith(("\n\n", "\r\n\r\n")):
        separator = ""
    else:
        separator = "\n" if existing.endswith("\n") else "\n\n"
    return existing + separator + managed


def write_new(path: Path, data: bytes) -> None:
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(data)


def check_target(target: Path, before: bytes) -> None:
    # Renaming only requires write access to the directory on POSIX.
    if not target.stat().st_mode & 0o222:
        raise PermissionError("target is read-only")
    with target.open("r+b") as current:
        if target.resolve() != target or current.read() != before:
            raise ValueError("target changed during apply, review a new dry-run")


def install(target: Path, original: str | None, updated: str) -> None:
    data = updated.encode("utf-8")
    if original is None:
        target.parent.mkdir(parents=True, exist_ok=True)
        write_new(target, data)
    else:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        backup = target.with_name(f"{target.name}.{stamp}.bak")
        before = original.encode("utf-8")
        check_target(target, before)
        with tempfile.TemporaryDirectory(dir=target.parent) as staging:
            pending = Path(staging) / target.name
            pending.write_bytes(data)
            shutil.copymode(target, pending)
            write_new(backup, before)
            print(f"backup: {backup}")
            check_target(target, before)
            pending.replace(target)
    if target.read_bytes() != data:
        raise ValueError("contents after apply differ from the reviewed version")


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="show the diff without writing (default)")
    mode.add_argument("--apply", metavar="PLAN_HASH", help="apply the explicitly approved dry-run version")
    parser.add_argument("--show-full", action="store_true", help="preview the full file, including private text")
    parser.add_argument("--target", type=Path, help="override the AGENTS.md path for testing")
    parser.add_argument("--template", type=Path, help="override the managed template path")
    parser.add_argument("--agents-only", action="store_true", help="Do not read or change config.toml")
    parser.add_argument("--usage-profile", type=Path, help="Optional project profile for local usage")
    parser.add_argument("--usage-only", action="store_true", help="Keep AGENTS and catalog unchanged")
    parser.add_argument("--dev-root", type=Path)
    parser.add_argument("--te-bundle", type=Path)
    parser.add_argument("--existing-runtime", type=Path, help="Verify a previous installation only")
    args = parser.parse_args()
    if args.usage_profile and (args.target or args.template or args.agents_only):
        parser.error("Usage configuration requires a dedicated CODEX_HOME")
    if not args.usage_profile and (args.usage_only or args.dev_root or args.te_bundle or args.existing_runtime):
        parser.error("--usage-profile is required")
    if args.existing_runtime and not args.usage_only:
        parser.error("--existing-runtime requires --usage-only")
    if args.show_full and not args.dry_run:
        parser.error("--show-full requires --dry-run")

    skill_root = Path(__file__).resolve().parent.parent
    template_path = args.template or skill_root / "assets" / "AGENTS.md"
    try:
        if args.usage_profile and not args.usage_only and (codex_home() / "AGENTS.md").is_symlink():
            raise ValueError("Review linked AGENTS.md before installing")
        target = (args.target or codex_home() / "AGENTS.md").resolve()
        config = codex_home().resolve() / "config.toml"
        # Never render configuration as private instructions, even in AGENTS-only previews.
        if target == config or (target.exists() and config.exists() and target.samefile(config)):
            raise ValueError("AGENTS.md and config.toml must be different files")
        original = target.read_bytes().decode("utf-8") if target.exists() and not args.usage_only else None
        existing = original or ""
        managed = template_path.read_text(encoding="utf-8")
        updated = existing if args.usage_only else merge(existing, managed)
        plan = [] if args.usage_only else [(str(target), original, updated)]
        if args.target is None and not args.agents_only and not args.usage_only:
            from catalog_config import read_config, with_catalog

            raw = read_config(config)
            previous = raw.decode("utf-8") if config.exists() else None
            proposed = with_catalog(raw).decode("utf-8")
            plan.append((str(config), previous, proposed))
            print(f"config: {config}")
            if proposed != previous:
                print('skills.catalog_layout: unset -> "legacy"')
            else:
                print("skills.catalog_layout: keep explicit setting")
        if args.usage_profile:
            from usage_bootstrap import usage_plan

            extra = usage_plan(config.parent, args.usage_profile, args.dev_root,
                               args.te_bundle, args.existing_runtime)
            plan.extend(row for row in extra if args.usage_only or row[0] != str(config))
            if len({Path(p) for p, _, _ in plan}) != len(plan):
                raise ValueError("Overlapping home targets")
        changed = [(Path(path), old, new) for path, old, new in plan if old != new]
        plan_hash = hashlib.sha256(json.dumps(plan).encode()).hexdigest()
        if not args.usage_only:
            print(f"target: {target}")
        if args.apply is None:
            diff = "\n".join(difflib.unified_diff(
                (managed_body(existing) or "").splitlines(),
                (managed_body(updated, required=not args.usage_only) or "").splitlines(),
                fromfile="managed section (current)",
                tofile="managed section (proposed)",
                lineterm="",
                n=0,
            ))
            if existing != updated:
                print(diff or "Managed line endings will change")
            print("unchanged" if not changed else "dry-run: no files changed")
            if args.show_full:
                if not args.usage_only:
                    print("Full proposed contents:")
                    print(updated)
                for path, old, new in changed:
                    if path.name not in ("hooks.json", "learning.json") or not args.usage_profile:
                        continue
                    print("\n".join(difflib.unified_diff(
                        (old or "").splitlines(), new.splitlines(),
                        fromfile=f"{path} (current)", tofile=f"{path} (proposed)", lineterm="",
                    )))
                    print(f"Full proposed {path.name}:")
                    print(new)
                print(f"plan_hash: {plan_hash}")
            elif changed:
                print("Review the complete file locally with --dry-run --show-full before applying.")
            return 0
        if args.apply != plan_hash:
            raise ValueError("unapproved or stale plan, review a new dry-run")
        if not changed:
            print("unchanged")
            return 0
        # Validate existing destinations before writing. Each write also
        # rechecks its own input and creates a private backup if it exists.
        for path, old, _ in changed:
            if old is not None:
                check_target(path, old.encode("utf-8"))
        installed = []
        try:
            for path, old, new in changed:
                install(path, old, new)
                installed.append((path, old, new))
                print(f"applied: {path}")
        except (OSError, ValueError):
            for path, old, new in reversed(installed):
                if path.is_symlink() or path.read_bytes() != new.encode():
                    print(f"Changed externally, check: {path}", file=sys.stderr)
                elif old is None:
                    path.unlink()
                else:
                    install(path, new, old)
            raise
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print("applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
