"""Retired paths in a checkout. Installed plugins must still pass strict absence checks."""

import os
import re
import stat
import subprocess
from pathlib import Path

_BYTECODE = re.compile(r".+\.cpython-[0-9]+t?(?:\.opt-[12])?\.pyc")


def _mode(root: Path, path: Path) -> int:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise AssertionError(f"link at {path.relative_to(root)}")
    return info.st_mode


def _check_contents(root: Path, path: Path, mode: int) -> None:
    if stat.S_ISDIR(mode):
        children = list(path.iterdir())
        if not children:
            raise AssertionError(f"empty retired directory: {path.relative_to(root)}")
        for child in children:
            _check_contents(root, child, _mode(root, child))
    elif not (stat.S_ISREG(mode) and path.parent.name == "__pycache__" and _BYTECODE.fullmatch(path.name)):
        raise AssertionError(f"unexpected retired file: {path.relative_to(root)}")


def assert_retired_skill(root: Path, path: Path) -> None:
    """Allow only untracked CPython caches left behind by a rename."""
    relative = path.relative_to(root)
    current = root
    try:
        for part in relative.parts:
            current /= part
            try:
                mode = _mode(root, current)
            except FileNotFoundError:
                return
        _check_contents(root, path, mode)
    except OSError as exc:
        raise AssertionError(f"unreadable retired path: {relative}") from exc

    # Query Git only for a cache-only tree. Never rely on ignore rules or a parent's index.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
    try:
        # A Windows checkout may use different casing from the index.
        pathspec = f":(icase,literal){relative.as_posix()}"
        tracked = subprocess.run(
            ["git", "--no-optional-locks", "ls-files", "-z", "--", pathspec],
            cwd=root, env=env, check=True, capture_output=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise AssertionError(f"cannot verify Git tracking for {relative}") from exc
    if tracked:
        raise AssertionError(f"tracked retired file: {os.fsdecode(tracked.split(b'\0', 1)[0])}")
