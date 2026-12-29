"""Regression tests for the distributed MSIX preflight script."""

import contextlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "plugins/happy-coding/skills/microsoft-store-readiness/scripts/validate_store_readiness.py"
)
module = runpy.run_path(str(SCRIPT))
check = module["check"]
main = module["main"]
WEB, DEP, V3, BASE, RES, UAP = (module[k] for k in ("WEB", "DEP", "V3", "BASE", "RES", "UAP"))

ASSOC = """<uap3:FileTypeAssociation Name="note" Parameters="&quot;%1&quot;">
<uap:SupportedFileTypes><uap:FileType>.note</uap:FileType></uap:SupportedFileTypes>
</uap3:FileTypeAssociation>"""
MANIFEST = f"""<Package xmlns="{BASE}" xmlns:uap="{UAP}" xmlns:uap2="{UAP}/2"
 xmlns:uap3="{V3}" xmlns:r="{RES}" xmlns:d="{DEP}">
<Identity Name="Lab.Test" Publisher="CN=Test" Version="1.1.0.0" ProcessorArchitecture="x64"/>
<Properties><DisplayName>Lab</DisplayName><PublisherDisplayName>Demo</PublisherDisplayName>
<Logo>a.png</Logo></Properties>
<Dependencies><d:ExternalDependency Name="Microsoft.WebView2" Publisher="{WEB}"
 Optional="true" MinVersion="1.1.1.1"/></Dependencies>
<Applications><Application Executable="Lab.exe" EntryPoint="Windows.FullTrustApplication">
<uap:VisualElements Square44x44Logo="x.png" Square150x150Logo="y.png"/>
<Extensions><uap:Extension Category="windows.fileTypeAssociation">{ASSOC}</uap:Extension></Extensions>
</Application></Applications><Capabilities><r:Capability Name="runFullTrust"/></Capabilities></Package>"""


class ReportingContractTests(unittest.TestCase):
    def test_submission_hold_does_not_replace_certification_status(self) -> None:
        body = (SCRIPT.parents[1] / "SKILL.md").read_text(encoding="utf-8")
        rule = next(line for line in body.splitlines() if "申請準備の完了判定" in line)
        for stage in ("静的検査", "ビルド", "実機試験", "WACK", "アップロード検証", "製品認定"):
            self.assertIn(stage, rule)
        self.assertIn("申請保留だけで認定状況の説明を省かない", rule)


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "manifest.xml"

    def errors(self, xml=MANIFEST, **options):
        self.file.write_text(xml, encoding="utf-8")
        return {i["code"] for i in check(self.file, extension=".note", **options) if i["level"] == "error"}

    def test_ok(self):
        self.assertEqual(self.errors(quoted=True), set())

    def test_open_verb(self):
        verb = (
            '<uap2:SupportedVerbs><uap3:Verb Id="open" Parameters="&quot;%1&quot;">'
            "Open</uap3:Verb></uap2:SupportedVerbs>"
        )
        alt = ASSOC.replace(' Parameters="&quot;%1&quot;"', "").replace("uap3:", "uap:")
        alt = alt.replace("</uap:FileTypeAssociation>", verb + "</uap:FileTypeAssociation>")
        self.assertEqual(self.errors(MANIFEST.replace(ASSOC, alt), quoted=True), set())
        misplaced = alt.replace("uap2:SupportedVerbs", "Other")
        self.assertIn("PARAM_SCHEMA", self.errors(MANIFEST.replace(ASSOC, misplaced), quoted=True))

    def test_optional(self):
        x = MANIFEST.replace(' Parameters="&quot;%1&quot;"', "")
        self.assertEqual(self.errors(x), set())
        self.assertEqual(self.errors(x, quoted=True), {"ARG_POLICY"})

    def test_comparison(self):
        self.assertEqual(self.errors(arch="arm64", identity={}, previous="1.1.0.0"), {"IDENTITY", "ARCH", "UPDATE"})

    def test_localized_publisher_needs_review_but_other_identity_checks_still_apply(self):
        product = {"Name": "Lab.Test", "Publisher": "CN=Test", "PublisherDisplayName": "Demo"}
        localized = MANIFEST.replace(">Demo<", ">ms-resource:PublisherName<")
        self.assertEqual(self.errors(localized, identity=product), set())
        issues = check(self.file, identity=product)
        self.assertIn(("PUBLISHER_RESOURCE", "review"), [(i["code"], i["level"]) for i in issues])
        self.assertEqual(self.errors(localized, identity={**product, "Publisher": "CN=Other"}), {"IDENTITY"})
        self.assertEqual(self.errors(MANIFEST.replace(">Demo<", ">Other<"), identity=product), {"IDENTITY"})

    def test_variants(self):
        for old, new, code in [
            (' Name="Microsoft.WebView2"', "", "DEPENDENCY_NAME"),
            (' Optional="true"', "", "WEBVIEW_OPTIONAL"),
            (' Optional="true"', ' Optional="yes"', "WEBVIEW_OPTIONAL"),
            (' MinVersion="1.1.1.1"', "", "WEBVIEW_VERSION"),
            ("1.1.1.1", "0.1.1.1", "WEBVIEW_VERSION"),
            (WEB, "CN=other", "WEBVIEW_PUBLISHER"),
            (DEP, "urn:bad", "WEBVIEW_NS"),
            ("1.1.0.0", "1.1.0.1", "VERSION"),
            ("1.1.0.0", "0.1.0.0", "VERSION"),
            ("1.1.0.0", "1.65536.0.0", "VERSION"),
            ("runFullTrust", "unused", "FULL_TRUST"),
            ("windows.fileTypeAssociation", "unknown", "CATEGORY"),
            ("Parameters=", "uap3:Parameters=", "PARAM_SCHEMA"),
            ("uap3:FileTypeAssociation", "uap:FileTypeAssociation", "PARAM_SCHEMA"),
            (".note", ".other", "ASSOCIATION"),
            ("</Application>", '<uap:DefaultTile Square310x310Logo="f.png"/></Application>', "TILE"),
        ]:
            with self.subTest(code=code, value=new):
                self.assertIn(code, self.errors(MANIFEST.replace(old, new)))

    def test_payload(self):
        self.file.with_name("x.png").write_bytes(b"not a PNG")
        self.assertEqual(self.errors(payload=True), {"FILE", "PNG"})

    def test_short_png(self):
        self.file.with_name("x.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00,,")
        self.assertIn("PNG", self.errors(payload=True))

    def test_review(self):
        self.file.with_name("x.scale-200.png").touch()
        self.file.write_text(MANIFEST.replace("Microsoft.WebView2", "Other"), encoding="utf-8")
        reviews = {i["code"] for i in check(self.file, display="Other", payload=True) if i["level"] == "review"}
        self.assertEqual(reviews, {"DEPENDENCY_UNKNOWN", "IDENTITY_UNCHECKED", "DISPLAY", "QUALIFIER"})

    def test_paths(self):
        for name in ("../outside.png", "a/../b.png", "C:logo.png", "/logo.png", "a*.png", "nul.png", "x:stream"):
            with self.subTest(name=name):
                self.assertIn("PATH", self.errors(MANIFEST.replace("x.png", name), payload=True))

    def test_inputs(self):
        self.file.write_text(MANIFEST, encoding="utf-8")
        identity = self.file.with_name("product.json")
        identity.write_text('{"Name":"App"}', encoding="utf-8")
        for args in (
            ["--identity", str(identity)],
            ["--quoted"],
            ["--previous", "bad"],
            ["--arch", ""],
            ["--previous", ""],
            ["--display", " "],
            ["--extension", ""],
        ):
            output = io.StringIO()
            with (
                self.subTest(args=args),
                patch("sys.argv", ["check", str(self.file), *args]),
                contextlib.redirect_stdout(output),
            ):
                self.assertEqual(main(), 2)
                self.assertIn("input_error", json.loads(output.getvalue()))

    def test_distributed_cli(self):
        self.file.write_text(MANIFEST, encoding="utf-8")
        identity = self.file.with_name("product.json")
        identity.write_text(
            '{"Name":"Lab.Test","Publisher":"CN=Test","PublisherDisplayName":"Demo"}', encoding="utf-8-sig"
        )
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPT),
                str(self.file),
                "--identity",
                str(identity),
                "--extension",
                ".note",
                "--quoted",
                "--display",
                "Lab",
                "--arch",
                "x64",
                "--previous",
                "1.0.0.0",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        report = json.loads(result.stdout)
        self.assertEqual(report["scope"], "static-only")
        self.assertEqual(report["errors"], 0)
        self.assertEqual([i["code"] for i in report["issues"]], ["RUNTIME"])

    def test_cli(self):
        for doc, result in [
            (MANIFEST, 0),
            (MANIFEST.replace(WEB, "-"), 1),
            ("<bad", 2),
            ("<!DOCTYPE a><a/>", 2),
            ('<?xml version="1.0" encoding="unknown-codec"?>' + MANIFEST, 2),
        ]:
            self.file.write_text(doc, encoding="utf-8")
            with patch("sys.argv", ["check", str(self.file)]), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(), result)
