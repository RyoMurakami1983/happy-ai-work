"""Repository-only retirement checks, using disposable paths and a local Git index."""

import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tests.retired_skill import assert_retired_skill


class RetiredSkillTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.old = self.root / "plugins/example/skills/old"
        self.cache = self.old / "scripts/__pycache__"
        self.pyc = self.cache / "old.cpython-314.pyc"

    def init_repo(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        subprocess.run(["git", "init", "-q", "--template="], cwd=self.root, check=True)
        (self.root / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")

    def test_only_untracked_bytecode_is_allowed(self):
        assert_retired_skill(self.root, self.old)
        self.init_repo()
        self.cache.mkdir(parents=True)
        for tag in ("312", "313", "314", "314.opt-1"):
            (self.cache / f"old.cpython-{tag}.pyc").touch()
        assert_retired_skill(self.root, self.old)
        subprocess.run(["git", "add", "-f", "--", str(self.pyc)], cwd=self.root, check=True)
        with self.assertRaisesRegex(AssertionError, "tracked.*old.cpython-314.pyc"):
            assert_retired_skill(self.root, self.old)
        if os.name == "nt" and self.old.with_name("OLD").is_dir():
            with self.assertRaisesRegex(AssertionError, "tracked"):
                assert_retired_skill(self.root, self.old.with_name("OLD"))

    def test_reparse_point_on_parent_is_not_traversed(self):
        info = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
        with patch.object(Path, "lstat", return_value=info):
            with self.assertRaisesRegex(AssertionError, "link at plugins"):
                assert_retired_skill(self.root, self.old / "nested")

    def test_generated_files_do_not_hide_retired_content(self):
        self.init_repo()
        self.cache.mkdir(parents=True)
        self.pyc.touch()
        for name in ("SKILL.md", "references/old.md", "scripts/old.py", "scripts/old.pyc",
                     "scripts/__pycache__/extra.md", "scripts/__pycache__/other.pyc"):
            with self.subTest(name=name):
                item = self.old / name
                item.parent.mkdir(exist_ok=True)
                item.touch()
                with self.assertRaisesRegex(AssertionError, item.name):
                    assert_retired_skill(self.root, self.old)
                item.unlink()
                if item.parent.name == "references":
                    item.parent.rmdir()
        (self.old / "empty").mkdir()
        with self.assertRaisesRegex(AssertionError, "empty"):
            assert_retired_skill(self.root, self.old)

    def test_empty_directory_and_missing_git_proof_fail(self):
        self.old.mkdir(parents=True)
        with self.assertRaisesRegex(AssertionError, "empty"):
            assert_retired_skill(self.root, self.old)
        self.cache.mkdir(parents=True)
        self.pyc.touch()
        with self.assertRaisesRegex(AssertionError, "Git"):
            assert_retired_skill(self.root, self.old)

    def test_unreadable_directory_fails(self):
        self.old.mkdir(parents=True)
        with patch.object(Path, "iterdir", side_effect=PermissionError):
            with self.assertRaisesRegex(AssertionError, "unreadable"):
                assert_retired_skill(self.root, self.old)

    def test_dangling_link_is_not_absent(self):
        self.old.parent.mkdir(parents=True)
        try:
            self.old.symlink_to(self.root / "missing", target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable on this platform")
        with self.assertRaisesRegex(AssertionError, "link"):
            assert_retired_skill(self.root, self.old)
