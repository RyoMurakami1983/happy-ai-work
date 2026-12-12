from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "plugins" / "happy-preview" / "skills" / "to-prototype"
INIT_SCRIPT = SKILL / "scripts" / "init_prototype.py"
VALIDATE_SCRIPT = SKILL / "scripts" / "validate_prototype.py"
TEMPLATE = SKILL / "assets" / "starter.html"


def load_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


INIT = load_script("init_prototype", INIT_SCRIPT)
VALIDATE = load_script("validate_prototype", VALIDATE_SCRIPT)


class ToPrototypeTests(unittest.TestCase):
    def check_page(self, root: Path, fragment: str, *options: str) -> subprocess.CompletedProcess[str]:
        page = root / "index.html"
        body = INIT.render("試作", TEMPLATE.read_text(encoding="utf-8"))
        page.write_text(body.replace("</main>", fragment + "</main>"), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(VALIDATE_SCRIPT), str(page), *options],
            capture_output=True, encoding="utf-8", check=False,
        )

    def test_reused_main_landmark_still_requires_a_main_region(self) -> None:
        page = INIT.render("試作", TEMPLATE.read_text(encoding="utf-8"))
        page = page.replace("<main ", '<div role="main" ').replace("</main>", "</div>")
        self.assertEqual(VALIDATE.validate_html(page), [])
        for role in ('role="navigation"', 'data-role="main"', 'role="not-main"'):
            with self.subTest(role=role):
                self.assertTrue(VALIDATE.validate_html(page.replace('role="main"', role)))

    def test_cli_reports_missing_local_assets_together_and_allows_repair(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fragment = ('<script src="script.js?v=3"></script>'
                        '<img src="first%20image.svg#icon" srcset="small.png 1x, big.png 2x">'
                        '<img src="data:image/png;base64,AAAA"><svg><use href="#icon"/></svg>')
            missing = self.check_page(root, fragment)
            self.assertEqual(missing.returncode, 1)
            for ref in ("script.js", "first%20image.svg", "small.png", "big.png"):
                self.assertIn(ref, missing.stdout)
            for name in ("script.js", "first image.svg", "small.png", "big.png"):
                (root / name).touch()
            repaired = self.check_page(root, fragment)
            self.assertEqual(repaired.returncode, 0, repaired.stdout)

    def test_cli_checks_css_relative_to_stylesheet_and_survives_import_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "css").mkdir()
            (root / "css/a.css").write_text('@import "b.css";', encoding="utf-8")
            (root / "css/b.css").write_text(
                '@import url("a.css"); p {background:url(../missing.png)}', encoding="utf-8"
            )
            link = '<link rel="stylesheet" href="css/a.css">'
            missing = self.check_page(root, link)
            self.assertEqual(missing.returncode, 1)
            self.assertIn("missing.png", missing.stdout)
            (root / "missing.png").touch()
            self.assertEqual(self.check_page(root, link).returncode, 0)
            (root / "css/b.css").write_text('p {background:url(https://example.org/image)}', encoding="utf-8")
            self.assertEqual(self.check_page(root, link).returncode, 1)

    def test_css_escapes_resolve_before_checking_imports_and_images(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "more styles.css").write_text(
                r'p {background: url(first\ image.png), image-set("first\20 image.png" 2x)}',
                encoding="utf-8",
            )
            fragment = r'''<style>
                @import "more\ styles.css";
                a {background: url("first\ image.png"), url(last\).png)}
            </style>'''
            (root / "first image.png").touch()
            missing = self.check_page(root, fragment)
            self.assertIn("last).png", missing.stdout)
            (root / "last).png").touch()
            result = self.check_page(root, fragment)
            self.assertEqual(result.returncode, 0, result.stdout)
            (root / "more styles.css").write_text(r'@import url(missing\20 file.css);', encoding="utf-8")
            self.assertIn("missing file.css", self.check_page(root, fragment).stdout)

    def test_decoded_css_paths_still_respect_url_and_bundle_boundaries(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fragment = r'''<style>
                @import "\68 ttps://example.org/a.css";
                a {background: url(\2e \2e /outside.png), url("a\\b.png")}
            </style>'''
            result = self.check_page(root, fragment)
            self.assertEqual(result.returncode, 1)
            self.assertIn("https://example.org/a.css", result.stdout)
            self.assertIn("配布範囲外の参照: ../outside.png", result.stdout)
            self.assertIn(r"a\b.png", result.stdout)

    def test_css_hex_escapes_and_line_continuations(self) -> None:
        css = '@import "theme\\\r\n.css";' + r'p {background: url("\000061b\0\d800\110000.png")}'
        self.assertEqual(VALIDATE.css_references(css), [("theme.css", True), ("ab\ufffd\ufffd\ufffd.png", False)])

    def test_shared_assets_require_the_selected_bundle_and_regular_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            folder = root / "nested"
            folder.mkdir()
            (root / "app.js").touch()
            shared = '<script src="../app.js"></script>'
            self.assertEqual(self.check_page(folder, shared).returncode, 1)
            self.assertEqual(self.check_page(folder, shared, "--asset-root", str(root)).returncode, 0)
            self.assertEqual(self.check_page(folder, '<img src="./">').returncode, 1)
            self.assertEqual(self.check_page(folder, '<img src="file:///local.png">').returncode, 1)

    def test_base_href_resolves_within_bundle_only(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "assets").mkdir()
            (root / "assets/app.js").touch()
            page = INIT.render("test", TEMPLATE.read_text(encoding="utf-8"))
            for href in ("assets/", "./assets/index.html", "./", "../", "https://example.org/"):
                html = page.replace("</head>", f'<base href="{href}"><script src="app.js"></script></head>')
                with self.subTest(href=href):
                    self.assertEqual(bool(VALIDATE.validate_html(html, directory=root)), "assets/" not in href)

    def test_css_images_are_not_confused_with_labels_or_comments(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fragment = """<style>
                /* url(ignored.png) */ a::after { content: "url(label.png)" }
                a { background: image-set('first.png' 1x, url("second.png") 2x) }
            </style>"""
            result = self.check_page(root, fragment)
            self.assertEqual(result.returncode, 1)
            for name in ("first.png", "second.png"):
                self.assertIn(name, result.stdout)
                (root / name).touch()
            self.assertEqual(self.check_page(root, fragment).returncode, 0)

    def test_srcset_preserves_data_urls_and_collects_other_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fragment = ('<img srcset="&nbsp;">'
                        '<img srcset="data:image/png;base64,AAAA 1x, missing.png 2x">')
            result = self.check_page(Path(temporary), fragment)
            self.assertIn("missing.png", result.stdout)
            self.assertNotIn("AAAA", result.stdout)
            self.assertNotIn("Traceback", result.stderr)

    def test_starter_is_offline_and_marks_simulated_behavior(self) -> None:
        html = INIT.render("試作 <画面>", TEMPLATE.read_text(encoding="utf-8"))
        self.assertEqual([], VALIDATE.validate_html(html))
        self.assertIn("試作 &lt;画面&gt;", html)
        self.assertIn("入力は送信・保存しません", html)
        self.assertIn("固定の表示例", html)

    def test_initializer_refuses_to_overwrite_existing_prototype(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "nested" / "prototype.html"
            command = [
                sys.executable,
                str(INIT_SCRIPT),
                "--title",
                "試作",
                "--output",
                str(output),
            ]
            created = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(0, created.returncode, created.stderr)
            first = output.read_bytes()
            again = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertNotEqual(0, again.returncode)
            self.assertEqual(first, output.read_bytes())

    def test_validator_rejects_external_assets_and_unfinished_title(self) -> None:
        html = TEMPLATE.read_text(encoding="utf-8").replace(
            "</head>", '<script src="https://example.com/app.js"></script></head>'
        )
        errors = VALIDATE.validate_html(html)
        self.assertTrue(any("プレースホルダー" in error for error in errors))
        self.assertTrue(any("外部資産" in error for error in errors))


    def test_validator_detects_common_external_resource_forms(self) -> None:
        base = INIT.render("試作", TEMPLATE.read_text(encoding="utf-8"))
        cases = {
            "css_import": ('<style>@import "https://cdn.example/a.css";</style>',
                           "https://cdn.example/a.css"),
            "css_url": ('<style>.icon { background: url(//cdn.example/a.svg) }</style>',
                        "//cdn.example/a.svg"),
            "inline_style": ('<div style="background: url(https://cdn.example/a.png)"></div>',
                             "https://cdn.example/a.png"),
            "srcset": ('<img srcset="local.png 1x, https://cdn.example/large.png 2x">',
                       "https://cdn.example/large.png"),
            "poster": ('<video poster="https://cdn.example/poster.png"></video>',
                       "https://cdn.example/poster.png"),
            "object_data": ('<object data="https://cdn.example/diagram.svg"></object>',
                            "https://cdn.example/diagram.svg"),
            "multi_token_rel": ('<link rel="alternate stylesheet" href="https://cdn.example/a.css">',
                                "https://cdn.example/a.css"),
            "form_action": ('<form action="https://cdn.example/save"></form>',
                            "https://cdn.example/save"),
        }
        for name, (fragment, url) in cases.items():
            with self.subTest(name=name):
                errors = VALIDATE.validate_html(base.replace("</body>", fragment + "</body>"))
                self.assertTrue(any(url in error for error in errors), errors)

    def test_validator_allows_local_assets(self) -> None:
        base = INIT.render("試作", TEMPLATE.read_text(encoding="utf-8"))
        fragment = (
            '<style>.icon { background: url("./icon.svg") }</style>'
            '<img srcset="./small.png 1x, ./large.png 2x">'
            '<link rel="alternate stylesheet" href="./style.css">'
        )
        self.assertEqual([], VALIDATE.validate_html(base.replace("</body>", fragment + "</body>")))

if __name__ == "__main__":
    unittest.main()
