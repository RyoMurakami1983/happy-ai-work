#!/usr/bin/env python3
"""Safely add or update the Happy AI Work section in Codex home AGENTS.md."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import io
import json
import os
import shutil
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
    args = parser.parse_args()
    if args.show_full and not args.dry_run:
        parser.error("--show-full requires --dry-run")

    skill_root = Path(__file__).resolve().parent.parent
    template_path = args.template or skill_root / "assets" / "AGENTS.md"
    try:
        target = (args.target or codex_home() / "AGENTS.md").resolve()
        original = target.read_bytes().decode("utf-8") if target.exists() else None
        existing = original or ""
        managed = template_path.read_text(encoding="utf-8")
        updated = merge(existing, managed)
        plan_hash = hashlib.sha256(json.dumps([str(target), original, updated]).encode()).hexdigest()
        print(f"target: {target}")
        if args.apply is None:
            diff = "\n".join(difflib.unified_diff(
                (managed_body(existing) or "").splitlines(),
                (managed_body(updated, required=True) or "").splitlines(),
                fromfile="managed section (current)",
                tofile="managed section (proposed)",
                lineterm="",
                n=0,
            ))
            if existing != updated:
                print(diff or "Managed line endings will change")
            print("unchanged" if updated == existing else "dry-run: no files changed")
            if args.show_full:
                print("Full proposed contents:")
                print(updated)
                print(f"plan_hash: {plan_hash}")
            elif existing != updated:
                print("Review the complete file locally with --dry-run --show-full before applying.")
            return 0
        if args.apply != plan_hash:
            raise ValueError("unapproved or stale plan, review a new dry-run")
        if updated == existing:
            print("unchanged")
            return 0
        install(target, original, updated)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print("applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
