"""Bundle the standalone installer's catalog functions for offline use by happy-core."""

import inspect
from pathlib import Path

from scripts import install

DEST = (
    Path(__file__).resolve().parents[1]
    / "plugins/happy-core/skills/configure-codex-home-agents-and-hooks/scripts/catalog_config.py"
)


def bundled_source() -> str:
    return (
        "# Generated from scripts/install.py by python -m scripts.sync_catalog_config\n"
        "import re\nimport tomllib\nfrom pathlib import Path\n\n\n"
        + inspect.getsource(install.with_catalog)
        + "\n\n"
        + inspect.getsource(install.read_config)
    )


if __name__ == "__main__":
    DEST.write_text(bundled_source(), encoding="utf-8", newline="\n")
