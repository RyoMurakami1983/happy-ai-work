"""Build an offline comparison of local app icons without modifying the originals."""

from __future__ import annotations

import argparse
import base64
import html
from pathlib import Path

MIME = {".svg": "image/svg+xml", ".png": "image/png"}
PAGE = """<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>アイコン比較</title>
<style>
body{background:#eef2f5;color:#183444;font:16px system-ui;margin:4vw}
h1{font-size:22px}main{display:grid;gap:18px;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr))}
article{background:white;border-radius:16px;overflow:hidden}
h2{font-size:16px;margin:18px;overflow-wrap:anywhere}
img{object-fit:contain;display:block;margin:auto}
div{display:flex;align-items:center;padding:16px 8px;margin-top:20px}
div+div{background:#202a36;margin:0}
</style><h1>アイコン比較</h1><p>128 px ／ 白・濃紺の背景で左から 16・24・32・48 px</p><main>"""


def card(index: int, path: Path) -> str:
    mime = MIME[path.suffix.lower()]
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")

    def image(size: int) -> str:
        return f'<img alt="" width="{size}" height="{size}" src="data:{mime};base64,{encoded}">'

    row = "<div>" + "".join(image(size) for size in (16, 24, 32, 48)) + "</div>"
    return f"<article><h2>{index:02d} · {html.escape(path.name)}</h2>{image(128)}{row}{row}</article>"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("icons", nargs="+", type=Path)
    args = parser.parse_args()
    if args.out.suffix.lower() != ".html":
        parser.error("出力先には .html を指定してください。")
    for path in args.icons:
        if path.suffix.lower() not in MIME or not path.is_file():
            parser.error(f"SVG または PNG のファイルを指定してください。{path}")
    try:
        cards = "".join(card(i, path) for i, path in enumerate(args.icons, start=1))
        with args.out.open("x", encoding="utf-8") as output:
            output.write(PAGE + cards + "</main></html>")
    except FileExistsError:
        parser.error("既存ファイルを保護しました。別の出力名を指定してください。")
    except OSError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
