"""Check the inline links used for guidance shared by multiple skills."""
import re
from pathlib import Path


def read_markdown(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def link_targets(text: str) -> set[str]:
    # A link shown as a code example cannot take the reader to the guidance.
    text = re.sub(r"^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$", " ", text, flags=re.M | re.S)
    text = re.sub(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)", " ", text, flags=re.S)
    # Check destinations, leaving the link label and optional title up to the author.
    title = r'''(?:\s+(?:"[^"]*"|'[^']*'|\([^)]*\)))?'''
    return set(re.findall(rf"(?<![!\\])\[[^\]\n]+\]\(\s*([^\s)]+){title}\s*\)", text))
