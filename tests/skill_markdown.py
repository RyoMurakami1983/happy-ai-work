"""Check the inline links used for guidance shared by multiple skills."""
import re
from pathlib import Path


def read_markdown(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def link_targets(text: str) -> dict[str, list[str]]:
    """Map each destination to the paragraphs or list items that link to it."""
    # Strip examples before splitting: a code fence can itself contain a list.
    text = re.sub(r"^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$", "\n", text, flags=re.M | re.S)
    text = re.sub(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)", " ", text, flags=re.S)
    title = r'''(?:\s+(?:"[^"]*"|'[^']*'|\([^)]*\)))?'''
    link = re.compile(rf"(?<![!\\])\[[^\]\n]+\]\(\s*([^\s)]+){title}\s*\)")
    targets: dict[str, list[str]] = {}
    for block in re.split(r"\n(?=[ \t]*(?:\n|(?:[-+*]|\d+[.)])[ \t]+))", text):
        for match in link.finditer(block):
            targets.setdefault(match[1], []).append(block)
    return targets
