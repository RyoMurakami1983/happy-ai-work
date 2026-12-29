"""Read-only MSIX preflight for expanded Windows desktop packages. Python 3.10+."""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PureWindowsPath

UAP = "http://schemas.microsoft.com/appx/manifest/uap/windows10"
V3 = UAP + "/3"
DEP = "http://schemas.microsoft.com/appx/manifest/externaldependencies"
WEB = "CN=Microsoft Windows, O=Microsoft Corporation, L=Redmond, S=Washington, C=US"
BASE = "http://schemas.microsoft.com/appx/manifest/foundation/windows10"
RES = "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"


def version(value):
    if not re.fullmatch(r"[0-9]{1,5}(\.[0-9]{1,5}){3}", value):
        raise ValueError("four-part numeric version required")
    parts = tuple(map(int, value.split(".")))
    if max(parts) > 65535 or not parts[0] or parts[-1]:
        raise ValueError("Store desktop version: major > 0, parts <= 65535, revision = 0")
    return parts


def check(
    manifest, *, identity=None, arch=None, extension=None, previous=None, display=None, payload=False, quoted=False
):
    """Return issues; no file in the package is run or modified."""
    for key, value in (("arch", arch), ("extension", extension), ("previous", previous), ("display", display)):
        if value is not None and not value.strip():
            raise ValueError(f"--{key} cannot be empty")
    if quoted and extension is None:
        raise ValueError("--quoted requires --extension")
    baseline = version(previous) if previous is not None else None
    path = Path(manifest)
    root = path.parent.resolve()
    issues = []

    def add(code, message, level="error"):
        issues.append({"level": level, "code": code, "message": message})

    def local(node):
        return node.tag.split("}")[-1]

    def inspect_file(name, size=None):
        if not name or not name.strip():
            if size:
                add("FILE", "Missing logo reference")
            else:
                add("RESOURCE", "Check application without an explicit executable", "review")
            return
        if name.startswith("ms-resource:"):
            add("RESOURCE", "Check resolved resource or localized asset", "review")
            return
        relative = PureWindowsPath(name)
        if (
            relative.anchor
            or not relative.parts
            or any(
                part.endswith((" ", "."))
                or re.search(r'[<>:"|?*\x00-\x1f]', part)
                or re.match(r"^(?:con|prn|aux|nul|com[1-9]|lpt[1-9]) *(?:\.|$)", part, re.I)
                for part in relative.parts
            )
        ):
            add("PATH", "Expected a relative Windows package path")
            return
        candidate = root.joinpath(*relative.parts).resolve()
        if not candidate.is_relative_to(root):
            add("PATH", "Package path outside root")
            return
        if not candidate.is_file():
            if (
                size
                and candidate.suffix.lower() == ".png"
                and candidate.parent.is_dir()
                and any(
                    item.name.lower().startswith(candidate.stem.lower() + ".")
                    and item.suffix.lower() == ".png"
                    and item.is_file()
                    for item in candidate.parent.iterdir()
                )
            ):
                add("QUALIFIER", f"Check qualified variants of {name}", "review")
            else:
                add("FILE", f"Missing in payload: {name}")
            return
        if size and candidate.suffix.lower() == ".png":
            with candidate.open("rb") as stream:
                head = stream.read(24)
            if (
                len(head) != 24
                or not head.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                or min(int.from_bytes(head[i : i + 4], "big") for i in (16, 20)) == 0
            ):
                add("PNG", f"Invalid PNG signature or header: {name}")
            elif any(int.from_bytes(head[i : i + 4], "big") != size for i in (16, 20)):
                add("SIZE", f"Check scaling for {name}, base size {size}px", "review")

    if path.stat().st_size > 4_000_000:
        raise ValueError("manifest too large")
    raw = path.read_bytes()
    if b"<!DOCTYPE" in raw.replace(b"\0", b"").upper():
        raise ValueError("DTD unsupported")
    doc = ET.fromstring(raw)
    if doc.tag != f"{{{BASE}}}Package":
        raise ValueError("expected Windows 10 Package manifest")
    ident = doc.find(f"{{{BASE}}}Identity")
    props = doc.find(f"{{{BASE}}}Properties")
    if ident is None or props is None:
        raise ValueError("Identity and Properties required")
    for key in ("Name", "Publisher", "PublisherDisplayName"):
        actual = props.findtext(f"{{{BASE}}}{key}") if key == "PublisherDisplayName" else ident.get(key)
        if not actual or not actual.strip() or re.fullmatch("@[A-Z]+@", actual):
            add("IDENTITY", f"Missing or unresolved: {key}")
        elif key == "PublisherDisplayName" and actual.lower().startswith("ms-resource:"):
            add("PUBLISHER_RESOURCE", "Compare localized PublisherDisplayName with Product identity", "review")
        elif identity is not None and actual != identity.get(key):
            add("IDENTITY", f"Mismatch with Product identity: {key}")
    if identity is None:
        add("IDENTITY_UNCHECKED", "Supply Partner Center identity for comparison", "review")
    if display and props.findtext(f"{{{BASE}}}DisplayName") != display:
        add("DISPLAY", "Check reserved name and localized display name", "review")
    if arch and ident.get("ProcessorArchitecture") != arch:
        add("ARCH", f"Expected {arch}")
    try:
        current = version(ident.get("Version", ""))
        if baseline and current <= baseline:
            add("UPDATE", "Expected an increased version for the same target")
    except ValueError as exc:
        add("VERSION", str(exc))
    if payload:
        inspect_file(props.findtext(f"{{{BASE}}}Logo"), 50)
    apps = doc.findall(f"{{{BASE}}}Applications/{{{BASE}}}Application")
    if not apps:
        add("APP", "Missing application")
    caps = doc.findall("{*}Capabilities/{*}Capability")
    for app in apps:
        if payload:
            inspect_file(app.get("Executable"))
        if app.get("EntryPoint") == "Windows.FullTrustApplication" and not any(
            c.tag == f"{{{RES}}}Capability" and c.get("Name") == "runFullTrust" for c in caps
        ):
            add("FULL_TRUST", "Full-trust desktop entry needs rescap:Capability runFullTrust")
        visual = app.find("{*}VisualElements")
        if visual is None:
            add("VISUAL", "Check missing VisualElements", "review")
        elif payload:
            for n in (44, 150):
                inspect_file(visual.get(f"Square{n}x{n}Logo"), n)
    found = False
    for node in doc.iter():
        kind = local(node)
        if kind == "ExternalDependency":
            if not node.get("Name", "").strip():
                add("DEPENDENCY_NAME", "ExternalDependency requires a product name")
                continue
            if node.get("Name") != "Microsoft.WebView2":
                add("DEPENDENCY_UNKNOWN", "Verify this dependency against the supported products list", "review")
                continue
            if node.tag != f"{{{DEP}}}ExternalDependency":
                add("WEBVIEW_NS", "WebView2 dependency namespace must be " + DEP)
            if node.get("Publisher") != WEB:
                add("WEBVIEW_PUBLISHER", "Microsoft.WebView2 Publisher must be " + WEB)
            minimum = node.get("MinVersion", "")
            if (
                not re.fullmatch(r"[1-9][0-9]{0,4}(\.[0-9]{1,5}){3}", minimum)
                or max(map(int, minimum.split("."))) > 65535
            ):
                add("WEBVIEW_VERSION", "MinVersion required. Check four parts with nonzero major")
            if node.get("Optional") not in {"true", "false", "1", "0"}:
                add("WEBVIEW_OPTIONAL", "Specify Optional as true or false for offline installation")
            add("RUNTIME", "Verify runtime availability on a clean target", "review")
        if kind == "DefaultTile" and node.get("Square310x310Logo") and not node.get("Wide310x150Logo"):
            add("TILE", "Remove optional large square tile or supply Wide310x150Logo")
        if kind != "FileTypeAssociation":
            continue
        values = [(e.text or "").strip().lower() for e in node.findall("{*}SupportedFileTypes/{*}FileType")]
        targeted = extension and extension.lower() in values
        if targeted:
            found = True
            if not any(
                node in list(e) and e.get("Category") == "windows.fileTypeAssociation"
                for app in apps
                for e in app.findall("{*}Extensions/{*}Extension")
            ):
                add("CATEGORY", "Check windows.fileTypeAssociation extension registration")
        explicit = False
        verbs = node.findall(f"{{{UAP}/2}}SupportedVerbs/{{{V3}}}Verb")
        for e in node.iter():
            if local(e) not in ("FileTypeAssociation", "Verb"):
                continue
            for attr, val in e.attrib.items():
                if attr.split("}")[-1] != "Parameters":
                    continue
                if attr != "Parameters" or (e.tag != f"{{{V3}}}FileTypeAssociation" and e not in verbs):
                    add(
                        "PARAM_SCHEMA",
                        "Use plain Parameters on uap3:FileTypeAssociation or uap2:SupportedVerbs/uap3:Verb. "
                        "uap3 = " + V3,
                    )
                elif local(e) == "FileTypeAssociation" or e.get("Id", "").lower() == "open":
                    explicit |= val.strip() == '"%1"'
        if targeted and quoted and not explicit:
            add("ARG_POLICY", 'Project requires a single quoted "%1" argument on the association or open verb.')
    if extension and not found:
        add("ASSOCIATION", f"No matching association for {extension}")
    return issues


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("--identity", type=Path)
    for key in ("arch", "extension", "previous", "display"):
        cli.add_argument("--" + key)
    cli.add_argument("--payload", action="store_true")
    cli.add_argument("--quoted", action="store_true")
    args = vars(cli.parse_args())
    try:
        if args["identity"]:
            args["identity"] = json.loads(args["identity"].read_text(encoding="utf-8-sig"))
            if not isinstance(args["identity"], dict):
                raise ValueError("identity must be a JSON object")
            for field in ("Name", "Publisher", "PublisherDisplayName"):
                value = args["identity"].get(field)
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"identity requires a non-empty {field}")
        issues = check(**args)
    except (OSError, ValueError, ET.ParseError, RuntimeError, LookupError) as exc:
        print(json.dumps({"input_error": str(exc)}))
        return 2
    errors = sum(i["level"] == "error" for i in issues)
    print(json.dumps({"scope": "static-only", "errors": errors, "issues": issues}, indent=2))
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
