import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.codex_common_hook import declarations, route


class CommonHookTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.policy = {"include": [str(self.root)], "exclude": []}
        self.data = dict(session_id="test", hook_event_name="SessionStart", cwd=str(self.root))

    def test_all_events(self):
        hooks = declarations(self.root / "test.json")["hooks"]
        self.assertEqual(set(hooks), {"SessionStart", "UserPromptSubmit", "PostToolUse",
                                      "Stop", "SessionEnd"})
        for event in hooks:
            self.assertTrue(route(self.policy, dict(self.data, hook_event_name=event)))

    def test_optional_profiles(self):
        p = self.root / "policy.json"
        self.assertEqual(set(declarations(p, mode="learning")["hooks"]),
                         {"SessionStart", "SessionEnd"})
        self.assertEqual(declarations(p, mode="history"), {"hooks": {}})
        with self.assertRaises(ValueError):
            declarations(p, mode="typo")

    def test_exclusion_overrides_parent(self):
        child = self.root / "private"
        self.policy["exclude"] = [str(child)]
        self.assertFalse(route(self.policy, dict(self.data, cwd=str(child / "app"))))
        self.assertTrue(route(self.policy, dict(self.data, cwd=str(self.root / "private2"))))
        self.assertFalse(route(self.policy, dict(self.data, cwd=str(self.root.parent))))

    def test_local_config(self):
        folder = self.root / ".codex"
        folder.mkdir()
        file = folder / "hooks.json"
        file.write_text(json.dumps({"other": "notify"}))
        self.assertTrue(route(self.policy, self.data))
        file.write_text(json.dumps({"commandWindows": "python TE_BOOTSTRAP.py hook"}))
        for event in declarations(file)["hooks"]:
            self.assertFalse(route(self.policy, dict(self.data, cwd=str(self.root / "sub"),
                                                     hook_event_name=event)))

    def test_inline(self):
        (self.root / ".codex").mkdir()
        (self.root / ".codex/config.toml").write_text('command="tokeneconomizer"')
        self.assertFalse(route(self.policy, self.data))

    def test_home_is_not_a_project_hook(self):
        home = self.root / ".codex"
        home.mkdir()
        (home / "hooks.json").write_text(json.dumps(declarations(home / "policy.json")))
        with patch.dict("os.environ", CODEX_HOME=str(home)):
            self.assertTrue(route(self.policy, dict(self.data, cwd=str(self.root / "child"))))

    def test_settings_above_isolated_home_do_not_suppress_learning(self):
        folder = self.root / ".codex"
        folder.mkdir()
        (folder / "hooks.json").write_text('{"command": "codex_common_hook.py"}')
        child = self.root / "sandbox"
        with patch.dict("os.environ", CODEX_HOME=str(child / ".codex")):
            self.assertTrue(route(self.policy, dict(self.data, cwd=str(child / "repo"))))

    def test_learning_stops_at_registered_root(self):
        folder = self.root / ".codex"
        folder.mkdir()
        (folder / "hooks.json").write_text('{"command": "te_bootstrap.py"}')
        repo = self.root / "app"
        spec = dict(include=[str(repo)], exclude=[], learning_roots=[dict(path=str(repo))])
        self.assertTrue(route(spec, dict(self.data, cwd=str(repo))))
