"""Send one bounded page of verified local review media to the caller."""

import argparse
import base64
import json
from pathlib import Path

PAGE_SIZE = 8
MAX_BYTES = 730_000  # Base64 and JSON must fit the 1 MiB transfer limit.


def evidence(out: Path, page: int) -> dict:
    root = out / "qc"
    report = json.loads((root / "report.json").read_text(encoding="utf-8"))
    entries = [
        (kind, name) for movie in report["movies"].values() for kind in ("images", "listen") for name in movie[kind]
    ]
    groups: list[list[tuple[str, str, Path]]] = [[]]
    size = 0
    for kind, name in entries:
        path = (root / name).resolve()
        if path.parent != root.resolve() or path.suffix != (".jpg" if kind == "images" else ".wav"):
            raise ValueError("Unexpected review asset")
        length = path.stat().st_size
        if length > MAX_BYTES:
            raise ValueError("Open this large review asset directly: " + name)
        if size + length > MAX_BYTES or len(groups[-1]) >= PAGE_SIZE:
            groups.append([])
            size = 0
        groups[-1].append((kind, name, path))
        size += length
    pages = len(groups)
    if not 1 <= page <= pages:
        raise ValueError("Page out of range")
    result = {"images": [], "audio": []}
    summary = {
        "page": page,
        "pages": pages,
        "pcmClips": report["pcmClips"],
        "pending": report["pending"],
        "movies": {
            name: {k: m[k] for k in ("seconds", "frames", "width", "height", "decoded")}
            for name, m in report["movies"].items()
        },
    }
    names = []
    for kind, name, path in groups[page - 1]:
        is_image = kind == "images"
        names.append(name)
        prefix = "data:image/jpeg;base64," if is_image else "data:audio/wav;base64,"
        result["images" if is_image else "audio"].append(prefix + base64.b64encode(path.read_bytes()).decode("ascii"))
    return {"report": {**summary, "files": names}, **result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--page", type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(evidence(args.output, args.page)))
