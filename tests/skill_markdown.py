"""Check the inline links used for guidance shared by multiple skills."""
import re
from pathlib import Path


def read_markdown(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def link_targets(text: str) -> set[str]:
    # Check destinations, leaving the link label and optional title up to the author.
    title = r'''(?:\s+(?:"[^"]*"|'[^']*'|\([^)]*\)))?'''
    return set(re.findall(rf"(?<!!)\[[^\]\n]+\]\(\s*([^\s)]+){title}\s*\)", text))
