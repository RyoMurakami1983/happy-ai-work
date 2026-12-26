# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Install the standard Happy AI Work plugins and default the Codex skill catalog."""

import argparse
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

URL = "https://github.com/RyoMurakami1983/happy-ai-work"
MARKETPLACE = "happy-ai-work-marketplace"


def with_catalog(raw: bytes) -> bytes:
    """Insert one key without reserializing unrelated settings or comments."""
    source = raw.decode("utf-8")
    expected = tomllib.loads(source)
    skills = expected.setdefault("skills", {})
    if not isinstance(skills, dict):
        raise ValueError("Invalid skills table")
    if "catalog_layout" in skills:
        return raw
    skills["catalog_layout"] = "legacy"
    nl = "\r\n" if "\r\n" in source else "\n"
    key = 'catalog_layout = "legacy"' + nl
    # An existing table may have comments, quoted names, or nested arrays.
    # Only accept an insertion whose entire parsed document matches our intent.
    candidates = [source + (nl if source else "") + "[skills]" + nl + key, "skills." + key + source]
    name = r"""(?:skills|"skills"|'skills')"""
    for match in re.finditer(r"(?m)^[ \t]*\[[ \t]*" + name + r"[ \t]*\].*$", source):
        pos = match.end()
        if source[pos:pos + 1] == "\n":
            pos += 1
        prefix = source[:pos]
        candidates.append(prefix + ("" if prefix.endswith("\n") else nl) + key + source[pos:])
    for match in re.finditer(r"(?m)^[ \t]*" + name + r"[ \t]*=[ \t]*\{", source):
        pos = match.end()
        separator = "" if source[pos:].lstrip().startswith("}") else ", "
        candidates.append(source[:pos] + key.rstrip() + separator + source[pos:])
    for text in candidates:
        try:
            if tomllib.loads(text) == expected:
                return text.encode("utf-8")
        except tomllib.TOMLDecodeError:
            continue
    raise ValueError("Cannot safely insert skills.catalog_layout. Check the skills table in config.toml.")


def read_config(path: Path) -> bytes:
    if path.is_symlink():
        raise ValueError("Refusing to replace a symlinked config.toml")
    return path.read_bytes() if path.exists() else b""


def save_private(path: Path, data: bytes, *, backup: bool = False) -> Path:
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix="config.toml.", suffix=".bak" if backup else ".tmp", delete=False
    ) as f:
        f.write(data)
        return Path(f.name)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--local", action="store_true", help="Register the current checkout instead of GitHub")
    mode.add_argument("--catalog-only", action="store_true", help="Skip marketplace and plugin installation")
    parser.add_argument("--dry-run", action="store_true", help="Preview without running Codex or writing files")
    args = parser.parse_args(argv)
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
    path = home / "config.toml"
    before = read_config(path)
    change = with_catalog(before) != before
    print(path, 'add skills.catalog_layout = "legacy"' if change else "keep existing skills.catalog_layout")
    if not args.catalog_only:
        print("Install happy-core and happy-coding from", "." if args.local else URL)
    if args.dry_run:
        return
    if path.exists() and (change or not args.catalog_only):
        print("Backup:", save_private(path, before, backup=True))
    if not args.catalog_only:
        codex = shutil.which("codex") or "codex"
        subprocess.run([codex, "plugin", "marketplace", "add", "." if args.local else URL], check=True)
        for name in ("happy-core", "happy-coding"):
            subprocess.run([codex, "plugin", "add", f"{name}@{MARKETPLACE}"], check=True)

    # Codex writes marketplace and plugin registrations to the same file.
    current = read_config(path)
    result = with_catalog(current)
    if result == current:
        return
    home.mkdir(parents=True, exist_ok=True)
    temp = save_private(path, result)
    try:
        if read_config(path) != current:
            raise RuntimeError("config.toml changed during install. Retry with --catalog-only.")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    if path.read_bytes() != result:
        raise RuntimeError("Could not verify config.toml")


if __name__ == "__main__":
    main()
