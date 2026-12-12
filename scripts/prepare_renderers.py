"""Prepare standalone copies of the shared renderer in a new review directory."""

import argparse
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "plugins/happy-coding/skills"
SOURCE = SKILLS / "technical-design/scripts/render_design.py"
TARGETS = (SKILLS / "implement/scripts/render_plan.py", SKILLS / "to-prd/scripts/render_prd.py")
MARKER = "# Shared renderer body."


def split_renderer(script: Path) -> tuple[str, str]:
    header, body = script.read_text(encoding="utf-8").split(MARKER)
    return header, MARKER + body


def prepare(folder: Path) -> None:
    _, body = split_renderer(SOURCE)
    folder.mkdir()
    for script in TARGETS:
        header, _ = split_renderer(script)
        (folder / script.name).write_text(header + body, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="new folder for render_plan.py and render_prd.py")
    prepare(parser.parse_args().folder)
