# Generated from scripts/install.py by python -m scripts.sync_catalog_config
import re
import tomllib
from pathlib import Path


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
