"""Check HTML structure and static offline assets. Verify behavior in a browser."""

from __future__ import annotations

import argparse
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

RESOURCE_ATTRIBUTES = {
    "script": ("src",),
    "img": ("src", "srcset"),
    "source": ("src", "srcset"),
    "iframe": ("src",),
    "audio": ("src",),
    "video": ("src", "poster"),
    "object": ("data",),
    "embed": ("src",),
    "track": ("src",),
    "image": ("href", "xlink:href"),
    "use": ("href", "xlink:href"),
}
RESOURCE_LINK_RELS = {
    "stylesheet",
    "icon",
    "preload",
    "modulepreload",
    "prefetch",
    "preconnect",
    "dns-prefetch",
    "manifest",
    "mask-icon",
}
CSS_STRING = r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'"""
CSS_ESCAPE = re.compile(r"\\(?:([0-9a-fA-F]{1,6})(?:\r\n|[ \t\r\n\f])?|\r\n|[\r\n\f]|(.))", re.DOTALL)
CSS_TOKEN = re.compile(
    rf"""(?P<comment>/\*.*?\*/)
    | (?P<url>\burl\((?P<path>\s*{CSS_STRING}\s*|(?:\\.|[^"'()\\])*)\))
    | (?P<string>{CSS_STRING})
    | (?P<import_rule>@import\b)
    | (?P<function>[\w-]*\()
    | [\w-]+
    | (?P<end>\))
    | \S""",
    re.IGNORECASE | re.DOTALL | re.VERBOSE,
)


def decode_css_escape(match: re.Match[str]) -> str:
    """Decode one CSS escape, removing line continuations in strings."""
    if not match[1]:
        return match[2] or ""
    codepoint = int(match[1], 16)
    if codepoint == 0 or 0xD800 <= codepoint <= 0xDFFF or codepoint > 0x10FFFF:
        return "\ufffd"
    return chr(codepoint)


def css_references(css: str) -> list[tuple[str, bool]]:
    """Return (reference, is_stylesheet) for ordinary CSS URLs and imports."""
    references = []
    functions: list[str] = []
    importing = False
    for token in CSS_TOKEN.finditer(css):
        if token["comment"]:
            continue
        if token["function"]:
            functions.append(token["function"][:-1].lower())
        elif token["end"] and functions:
            functions.pop()
        elif token["url"] or token["string"]:
            image_set = bool(functions) and functions[-1] in {"image-set", "-webkit-image-set"}
            if token["url"] or importing or image_set:
                value = token["path"].strip() if token["url"] else token["string"]
                if value.startswith(("'", '"')):
                    value = value[1:-1]
                references.append((CSS_ESCAPE.sub(decode_css_escape, value), importing))
        importing = bool(token["import_rule"])
    return references


def srcset_references(srcset: str) -> list[str]:
    # Commas inside a data URL are part of the URL, not candidate separators.
    srcset = re.sub(r"[\t\r\n\f]", " ", srcset)
    urls = []
    while srcset := srcset.lstrip(" ,"):
        url, _, srcset = srcset.partition(" ")
        urls.append(url.rstrip(","))
        if not url.endswith(","):
            srcset = srcset.partition(",")[2]
    return urls


def relative_path(url: str) -> str:
    parts = urlsplit(url)
    path = unquote(parts.path, errors="strict")
    if parts.scheme or parts.netloc or path.startswith("/") or "\\" in path or Path(path).drive:
        raise ValueError("オフラインで使えない外部資産")
    return path


def check_resources(
    resources: list[tuple[str, bool]], directory: Path | None, root: Path | None
) -> list[str]:
    """With a directory, also verify bundled files and follow local CSS imports."""
    pending = [(directory, url, sheet) for url, sheet in resources]
    checked_css: set[Path] = set()
    errors = []
    while pending:
        base, url, sheet = pending.pop()
        url = url.strip()
        if not url or url.startswith("#") or url.lower().startswith("data:"):
            continue
        try:
            path = relative_path(url)
            if base is None or root is None:
                continue
            target = (base / path).resolve()
            if not target.is_relative_to(root):
                errors.append(f"配布範囲外の参照: {url} ({base})")
            elif not target.is_file():
                errors.append(f"同梱ファイルがありません: {url} ({base})")
            elif sheet and target not in checked_css:
                checked_css.add(target)
                css = target.read_text(encoding="utf-8-sig")
                pending.extend((target.parent, ref, imported) for ref, imported in css_references(css))
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append(f"資産を確認できません: {url} ({exc})")
    return errors


class PrototypeParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: set[str] = set()
        self.language = ""
        self.has_viewport = False
        self.in_title = False
        self.in_style = False
        self.title_parts: list[str] = []
        self.resources: list[tuple[str, bool]] = []
        self.has_main = False
        self.base_href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.add(tag)
        values = dict(attrs)
        if tag == "main" or (values.get("role") or "").strip().lower() == "main":
            self.has_main = True
        if tag == "base" and "href" in values and self.base_href is None:
            self.base_href = values.get("href") or ""
        if tag == "html":
            self.language = values.get("lang") or ""
        elif tag == "title":
            self.in_title = True
        elif tag == "style":
            self.in_style = True
        elif tag == "meta" and (values.get("name") or "").lower() == "viewport":
            self.has_viewport = True

        for attr in RESOURCE_ATTRIBUTES.get(tag, ()):
            value = values.get(attr) or ""
            refs = srcset_references(value) if attr == "srcset" else [value]
            self.resources.extend((ref, False) for ref in refs)
        if tag == "link":
            rel = (values.get("rel") or "").lower().split()
            if RESOURCE_LINK_RELS.intersection(rel):
                self.resources.append((values.get("href") or "", "stylesheet" in rel))
        if tag == "form":
            self.resources.append((values.get("action") or "", False))
        if tag == "input" and (values.get("type") or "").lower() == "image":
            self.resources.append((values.get("src") or "", False))
        if style := values.get("style"):
            self.resources.extend(css_references(style))

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        elif tag == "style":
            self.in_style = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_style:
            self.resources.extend(css_references(data))


def validate_html(
    html: str, *, directory: Path | None = None, asset_root: Path | None = None
) -> list[str]:
    """Without a source directory, only check markup and external references."""
    parser = PrototypeParser()
    parser.feed(html)
    parser.close()
    errors: list[str] = []
    if "__TITLE__" in html:
        errors.append("未置換のtitleプレースホルダーがあります")
    if not parser.language:
        errors.append("html要素にlangを指定してください")
    if not parser.has_viewport:
        errors.append("viewportメタ情報がありません")
    for tag in ("html", "head", "body"):
        if tag not in parser.tags:
            errors.append(f"{tag}要素がありません")
    if not parser.has_main:
        errors.append('主領域を示すmain要素またはrole="main"がありません')
    if not "".join(parser.title_parts).strip():
        errors.append("title要素が空です")
    root = (asset_root or directory).resolve() if directory is not None else None
    if directory is not None and root is not None and not directory.resolve().is_relative_to(root):
        errors.append("HTMLの場所が配布範囲外です")
        return errors
    if parser.base_href:
        try:
            path = relative_path(parser.base_href.strip())
            if directory is not None and root is not None:
                # A base ending in a filename contributes only its parent to relative URLs.
                if path.rsplit("/", 1)[-1] not in ("", ".", ".."):
                    path = path.rpartition("/")[0]
                directory = (directory / path).resolve()
                if not directory.is_relative_to(root):
                    raise ValueError("配布範囲外の参照")
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append(f"base hrefを確認できません: {parser.base_href} ({exc})")
            return errors
    errors.extend(check_resources(parser.resources, directory, root))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument("--asset-root", type=Path, help="Bundle directory (default: HTML directory)")
    args = parser.parse_args()
    try:
        errors = validate_html(
            args.html.read_text(encoding="utf-8"), directory=args.html.parent, asset_root=args.asset_root
        )
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"prototype not checked: {exc}\n")
    if errors:
        for error in errors:
            print(error)
        return 1
    print("基本構造と静的な資産参照を確認しました。動的な読み込み・操作・表示はブラウザで確認してください。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
