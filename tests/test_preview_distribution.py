import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import validate_repo  # noqa: E402


class PreviewDistributionTests(unittest.TestCase):
    def test_unreadable_marketplace_is_reported_without_crashing(self) -> None:
        for contents in (None, "{invalid json"):
            with self.subTest(contents=contents), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                if contents is not None:
                    marketplace = root / ".agents/plugins/marketplace.json"
                    marketplace.parent.mkdir(parents=True)
                    marketplace.write_text(contents, encoding="utf-8")
                with patch.object(validate_repo, "ROOT", root):
                    failures: list[str] = []
                    validate_repo.validate_json(failures)
                self.assertEqual(len(failures), 1)
                self.assertTrue(failures[0].startswith("cannot read marketplace: "))

    def test_preview_requires_opt_in(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            entries = []
            for name in (
                "happy-core", "happy-coding", "happy-preview", "happy-improvement", "happy-docs"
            ):
                manifest = root / "plugins" / name / ".codex-plugin" / "plugin.json"
                manifest.parent.mkdir(parents=True)
                manifest.write_text(
                    json.dumps({"name": name, "skills": "./skills/"}), encoding="utf-8"
                )
                entries.append({
                    "name": name,
                    "source": {"path": f"./plugins/{name}"},
                    "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                })
            marketplace = root / ".agents" / "plugins" / "marketplace.json"
            marketplace.parent.mkdir(parents=True)
            for installation in ("AVAILABLE", "INSTALLED_BY_DEFAULT"):
                entries[2]["policy"] = {
                    "installation": installation, "authentication": "ON_INSTALL"
                }
                marketplace.write_text(json.dumps({
                    "name": "happy-ai-work-marketplace", "plugins": entries
                }), encoding="utf-8")
                with patch.object(validate_repo, "ROOT", root):
                    failures: list[str] = []
                    validate_repo.validate_json(failures)
                if installation == "AVAILABLE":
                    self.assertEqual(failures, [])
                else:
                    self.assertEqual(failures, [
                        "happy-preview: installation must be opt-in (AVAILABLE)"
                    ])

            entries[2]["policy"]["installation"] = "AVAILABLE"
            del entries[-1]["name"]
            marketplace.write_text(json.dumps({
                "name": "happy-ai-work-marketplace", "plugins": entries
            }), encoding="utf-8")
            with patch.object(validate_repo, "ROOT", root):
                failures = []
                validate_repo.validate_json(failures)
            self.assertEqual(failures, [
                "marketplace plugin order or names are incorrect",
                "marketplace entry: name must be a valid plugin name",
            ])

    def test_invalid_policy_is_reported_without_crashing(self) -> None:
        original = json.loads(
            (validate_repo.ROOT / ".agents/plugins/marketplace.json").read_text(encoding="utf-8")
        )
        for invalid_policy in (None, [], "AVAILABLE", 42):
            with self.subTest(policy=invalid_policy), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                for entry in original["plugins"]:
                    manifest = root / "plugins" / entry["name"] / ".codex-plugin/plugin.json"
                    manifest.parent.mkdir(parents=True)
                    manifest.write_text(json.dumps({
                        "name": entry["name"], "skills": "./skills/"
                    }), encoding="utf-8")
                original["plugins"][2]["policy"] = invalid_policy
                marketplace = root / ".agents/plugins/marketplace.json"
                marketplace.parent.mkdir(parents=True)
                marketplace.write_text(json.dumps(original), encoding="utf-8")
                with patch.object(validate_repo, "ROOT", root):
                    failures: list[str] = []
                    validate_repo.validate_json(failures)
                self.assertEqual(failures, [
                    "happy-preview: marketplace policy must be an object",
                    "happy-preview: installation must be opt-in (AVAILABLE)",
                    "happy-preview: marketplace policy is incomplete",
                ])

    def test_skill_links_survive_installing_only_their_plugin(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            skills = root / "plugins/happy-preview/skills"
            entry = skills / "sample/SKILL.md"
            entry.parent.mkdir(parents=True)
            local = skills / "helper/SKILL.md"
            outside = root / "plugins/happy-coding/skills/helper/SKILL.md"
            for target in (local, outside):
                target.parent.mkdir(parents=True)
                target.write_text("Helper", encoding="utf-8")
            with patch.object(validate_repo, "ROOT", root), patch.object(
                validate_repo, "iter_owned_files", return_value=[entry]
            ):
                failures: list[str] = []
                entry.write_text("[helper](../helper/SKILL.md#usage)", encoding="utf-8")
                validate_repo.validate_links_and_secrets(failures)
                self.assertEqual([], failures)
                link = "../../../happy-coding/skills/helper/SKILL.md"
                entry.write_text(f"[helper]({link})", encoding="utf-8")
                validate_repo.validate_links_and_secrets(failures)
                self.assertEqual(len(failures), 1)
                self.assertIn(link, failures[0])

    def test_preview_cannot_duplicate_regular_skill(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for plugin in ("happy-coding", "happy-preview"):
                skill = root / "plugins" / plugin / "skills" / "sample" / "SKILL.md"
                skill.parent.mkdir(parents=True)
                skill.write_text(
                    "---\nname: sample\ndescription: Sample workflow.\n---\nBody.\n",
                    encoding="utf-8",
                )
            with patch.object(validate_repo, "ROOT", root):
                failures: list[str] = []
                validate_repo.validate_skills(failures)
            self.assertTrue(any("duplicate skills" in failure for failure in failures))


class SkillFrontmatterTests(unittest.TestCase):
    def check_frontmatter(self, text: str) -> list[str]:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            skill = root / "plugins" / "happy-preview" / "skills" / "sample" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(text, encoding="utf-8")
            with patch.object(validate_repo, "ROOT", root):
                failures: list[str] = []
                validate_repo.validate_skills(failures)
            prefix = f"{skill}: "
            return [failure.removeprefix(prefix) for failure in failures if failure.startswith(prefix)]

    def test_accepts_scalar_descriptions_and_ignores_body(self) -> None:
        for fields in (
            "name: sample\ndescription: A useful workflow.",
            "name: 'sample'\ndescription: >\n  A useful workflow.\n  Includes spaces.",
            'name: "sample"\ndescription: |\n  A line containing ---\n  ---',
        ):
            with self.subTest(fields=fields):
                self.assertEqual(
                    self.check_frontmatter(f"---\n{fields}\n---\n\nname: different\n---\n"),
                    [],
                )

    def test_requires_exact_top_level_string_fields(self) -> None:
        for fields, expected in (
            ("name: sample-extra\ndescription: Use it.", "name does not match folder"),
            ("# name: sample\nname: wrong\ndescription: Use it.", "name does not match folder"),
            ("options:\n  name: sample\ndescription: Use it.", "name does not match folder"),
            ("name: sample\n# description: Use it.", "description must be a nonempty string"),
            ("name: sample\noptions:\n  description: Use it.", "description must be a nonempty string"),
            ("name: sample\ndescription: false", "description must be a nonempty string"),
            ("name: sample\ndescription: '  '", "description must be a nonempty string"),
        ):
            with self.subTest(fields=fields):
                self.assertIn(expected, self.check_frontmatter(f"---\n{fields}\n---\n"))

    def test_rejects_invalid_frontmatter(self) -> None:
        for text, expected in (
            ("name: sample\ndescription: Use it.\n", "missing YAML frontmatter"),
            ("---\nname: sample\ndescription: Use it.\n", "YAML frontmatter has no closing delimiter"),
            ("---\n[unterminated\n---\n", "invalid YAML frontmatter"),
            ("---\n- name: sample\n- description: Use it.\n---\n", "YAML frontmatter must be a mapping"),
            (
                "---\nname: sample\n'name': sample\ndescription: Use it.\n---\n",
                "duplicate keys in YAML frontmatter",
            ),
        ):
            with self.subTest(text=text):
                self.assertIn(expected, self.check_frontmatter(text))
