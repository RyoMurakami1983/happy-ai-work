import os
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import install, sync_catalog_config


class InstallTests(unittest.TestCase):
    def test_offline_catalog_helper_matches_installer(self):
        self.assertEqual(
            sync_catalog_config.DEST.read_text(encoding="utf-8"),
            sync_catalog_config.bundled_source(),
            "Run python -m scripts.sync_catalog_config after changing the shared installer functions.",
        )

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.config = self.home / "config.toml"
        env = patch.dict(os.environ, CODEX_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)

    def test_standard_install(self):
        with patch("scripts.install.subprocess.run") as run:
            install.main([])
        self.assertEqual([c.args[0][1:] for c in run.call_args_list], [
            ["plugin", "marketplace", "add", install.URL],
            ["plugin", "add", "happy-core@happy-ai-work-marketplace"],
            ["plugin", "add", "happy-coding@happy-ai-work-marketplace"],
        ])
        self.assertTrue(all(c.kwargs["check"] for c in run.call_args_list))
        self.assertEqual(tomllib.loads(self.config.read_text())["skills"]["catalog_layout"], "legacy")

    def test_existing_config_is_read_again_after_plugin_add(self):
        self.config.write_bytes(b'model = "custom"\n')

        def simulate_cli(args, *, check):
            if "happy-coding@happy-ai-work-marketplace" in args:
                with self.config.open("ab") as f:
                    f.write(b'[plugins.example]\nenabled = true\n')

        with patch("scripts.install.subprocess.run", side_effect=simulate_cli):
            install.main(["--local"])
        self.assertTrue(tomllib.loads(self.config.read_text())["plugins"]["example"]["enabled"])
        self.assertEqual(next(self.home.glob("*.bak")).read_bytes(), b'model = "custom"\n')

    def test_preserve_and_repeat(self):
        for original in (
            '# my settings\n[features]\nplugins=true\n',
            '[skills] # 設定\r\nmax_context_tokens = 5000\r\n[[skills.config]]\r\nname="other"\r\nenabled=false',
            'skills.include_instructions=true\n',
            '[skills.bundled]\nenabled = true\n',
        ):
            with self.subTest(original=original), patch("scripts.install.subprocess.run") as run:
                self.config.write_bytes(original.encode())
                install.main(["--catalog-only"])
                result = self.config.read_bytes()
                parsed = tomllib.loads(result.decode())
                self.assertEqual(parsed["skills"].pop("catalog_layout"), "legacy")
                if not parsed["skills"]:
                    del parsed["skills"]
                self.assertEqual(parsed, tomllib.loads(original))
                self.assertIn(original.splitlines()[0], result.decode())
                install.main(["--catalog-only"])
                self.assertEqual(self.config.read_bytes(), result)
                run.assert_not_called()

    def test_inline_table(self):
        for body in ("", "include_instructions = true", "config = []"):
            source = f"skills = {{ {body} }} # keep\n"
            result = install.with_catalog(source.encode()).decode()
            self.assertIn("# keep", result)
            expected = tomllib.loads(source)
            expected["skills"]["catalog_layout"] = "legacy"
            self.assertEqual(tomllib.loads(result), expected)

    def test_explicit_choice(self):
        original = b'skills.catalog_layout = "descriptions_and_names"\n'
        self.config.write_bytes(original)
        install.main(["--catalog-only"])
        self.assertEqual(self.config.read_bytes(), original)
        self.assertEqual(list(self.home.iterdir()), [self.config])

    def test_dry_run_and_plugin_failure(self):
        with patch("scripts.install.subprocess.run") as run:
            install.main(["--dry-run"])
            run.assert_not_called()
            run.side_effect = subprocess.CalledProcessError(1, "codex")
            with self.assertRaises(subprocess.CalledProcessError):
                install.main([])
        self.assertFalse(self.config.exists())

    def test_bad_config_prevents_install(self):
        self.config.write_bytes(b"[skills")
        with patch("scripts.install.subprocess.run") as run, self.assertRaises(ValueError):
            install.main([])
        run.assert_not_called()
        self.assertEqual(self.config.read_bytes(), b"[skills")
