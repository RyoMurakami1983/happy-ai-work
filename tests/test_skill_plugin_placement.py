"""Placement and optional developer tooling contracts, without semantic evaluation claims."""
import json
import unittest
from pathlib import Path

from tests.retired_skill import assert_retired_skill
from tests.skill_markdown import link_targets, read_markdown

ROOT = Path(__file__).resolve().parents[1]
CORE_RENAMES = (
    ('mokuteki-to-michi', 'choose-path-to-goal', '目的と道'),
    ('toi-to-mikiwame', 'identify-decision-critical-unknowns', '問いと見極め'),
    ('iwakan-to-omoi', 'understand-intent-behind-concerns', '違和感と想い'),
    ('sennosen-to-gonosen', 'sequence-handoffs-and-dependencies', '先の先と後の先'),
    ('kime-zanshin', 'verify-completion-and-recover-from-failure', '極めと残心'),
    ('yohaku', 'preserve-room-to-think-and-change', '余白'),
    ('tanka-to-haiku', 'refine-without-losing-meaning', '短歌と俳句'),
    ('home-bootstrap', 'configure-codex-home-agents-and-hooks', 'Home Bootstrap'),
)


class SkillPlacementTests(unittest.TestCase):
    def test_inventory_has_one_owner(self):
        owners = {}
        for p in ROOT.glob('plugins/*/skills/*/SKILL.md'):
            self.assertNotIn(p.parent.name, owners)
            owners[p.parent.name] = p.parts[-4]
        for name in ('happy-add-issue', 'improvement-loop', 'skill-eval', 'furikaeri'):
            self.assertEqual(owners[name], 'happy-improvement')
        self.assertEqual(owners['workspace-bootstrap'], 'happy-coding')
        self.assertEqual(owners['github-issue'], 'happy-coding')
        for _, name, _ in CORE_RENAMES:
            self.assertEqual(owners.get(name), 'happy-core', name)

    def test_developer_plugin_is_opt_in_not_normal_install(self):
        entries = json.loads((ROOT / '.agents/plugins/marketplace.json').read_text(encoding="utf-8"))['plugins']
        entry = next(e for e in entries if e['name'] == 'happy-improvement')
        self.assertEqual(entry['policy']['installation'], 'AVAILABLE')
        readme = (ROOT / 'README.md').read_text(encoding="utf-8")
        normal = readme.split('### happy-core')[0]
        self.assertNotIn('codex plugin add happy-improvement', normal)

    def test_feedback_route_identifies_optional_plugin_and_unavailable_case(self):
        skills = ROOT / 'plugins/happy-coding/skills'
        path = 'references/rework-feedback.md'
        route = read_markdown(skills / 'implement' / path)
        self.assertIn('`happy-improvement`', route)
        self.assertIn('`happy-add-issue`', route)
        self.assertRegex(route, r'未導入|導入されていない|利用できない|使えない')
        for name, target in (('implement', path), ('technical-design', '../implement/' + path)):
            with self.subTest(skill=name):
                body = read_markdown(skills / name / 'SKILL.md')
                self.assertIn(target, link_targets(body))

    def test_core_identifier_migration(self):
        for old, new, display_name in CORE_RENAMES:
            with self.subTest(skill=new):
                for plugin in (ROOT / 'plugins').iterdir():
                    assert_retired_skill(ROOT, plugin / 'skills' / old)
                skill = ROOT / 'plugins/happy-core/skills' / new
                self.assertTrue((skill / 'SKILL.md').is_file())
                header = (skill / 'SKILL.md').read_text(encoding="utf-8").split('---', 2)[1]
                self.assertIn(f'name: {new}', header.splitlines())
                metadata = (skill / 'agents/openai.yaml').read_text(encoding="utf-8")
                self.assertIn(f'  display_name: "{display_name}"', metadata.splitlines())
                if old != 'yohaku':
                    self.assertIn(f'${new} ', metadata)

    def test_legacy_sennosen_identifier_remains_retired(self):
        old = 'sen-no-sen-to-go-no-sen'
        for plugin in (ROOT / 'plugins').iterdir():
            assert_retired_skill(ROOT, plugin / 'skills' / old)
        for path in (ROOT / 'plugins').rglob('*'):
            if path.suffix in ('.md', '.yaml', '.json'):
                self.assertNotIn(old, path.read_text(encoding="utf-8"), str(path))
        self.assertNotIn(old, (ROOT / 'README.md').read_text(encoding="utf-8"))
