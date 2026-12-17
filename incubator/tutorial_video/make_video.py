"""Compatibility entry point for the original trial command."""

import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    scripts = Path(__file__).resolve().parents[2] / "plugins/happy-docs/skills/software-tutorial-video/scripts"
    sys.path.insert(0, str(scripts))
    runpy.run_path(str(scripts / "make_video.py"), run_name="__main__")
