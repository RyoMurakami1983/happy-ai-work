"""Exercise the distributed reader against a temporary checkout and synthetic local state."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

READER = (Path(__file__).resolve().parents[1] /
          "plugins/happy-improvement/skills/furikaeri/scripts/read-observations.ps1")


@unittest.skipUnless(shutil.which("pwsh"), "PowerShell 7 required for optional reader")
class Observations(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.repo = self.home / "test repo"
        self.repo.mkdir()
        self.env = dict(os.environ, USERPROFILE=str(self.home), HOME=str(self.home),
                        GIT_CONFIG_COUNT="0", GIT_CONFIG_NOSYSTEM="1")
        for key in ("GIT_DIR", "GIT_WORK_TREE", "TOKENECONOMIZER_HOME", "TE_DISABLE"):
            self.env.pop(key, None)
        self.git("init", "-q")
        self.git("config", "remote.origin.url", "git@github.com:Example/My.Repo.git")
        self.git("config", "happy-improvement.tokenEconomizer", "true")
        self.root = self.home / ".tokeneconomizer"
        digest = hashlib.sha1(b"github.com/example/my.repo", usedforsecurity=False).hexdigest()[:10]
        self.key = f"my-repo-{digest}"
        self.ledger = self.root / "repos" / self.key / "codex" / "ledger.jsonl"
        self.ledger.parent.mkdir(parents=True)
        self.index = self.root / "index.json"
        self.index.write_text(json.dumps({"layout": 2, "checkouts": {
            str(self.repo): {"key": self.key}}}), encoding="utf-8")
        self.row = dict(kind="session", host="codex", repo="example/my.repo",
                        session_id="secret-id", ended=100.5, requests=2)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True)

    def read(self, *rows, args=()):
        self.ledger.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        run = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", str(READER), *args],
                             cwd=self.repo, env=self.env, text=True, capture_output=True,
                             timeout=30, check=True)
        self.assertEqual(run.stderr, "")
        for private in ("secret-id", "example/", str(self.home), "raw-error"):
            self.assertNotIn(private, run.stdout)
        return json.loads(run.stdout)

    def test_period_and_missing(self):
        missing = self.row | {"session_id": "b", "error": "raw-error"}
        del missing["requests"]
        zero = self.row | {"session_id": "c", "requests": 0}
        outside = self.row | {"session_id": "d", "ended": 101}
        before = self.row | {"session_id": "e", "ended": 99.9}
        self.assertEqual(self.read(self.row, missing, zero, outside, before,
                                   args=("-FromEpoch", "100", "-UntilEpoch", "101")),
                         dict(status="ok", undated=0, sessions=3, measured=2, missing=1, requests=2))
        self.assertIsNone(self.read(missing)["requests"])
        self.assertEqual(self.read(zero)["requests"], 0)

    def test_desktop_fold_without_end(self):
        late = self.row | {"session_id": "desktop", "ended": None, "folded_at": 100.8, "requests": 8}
        self.assertEqual(self.read(self.row, late),
                         dict(status="ok", sessions=2, measured=2, missing=0, requests=10, undated=1))
        bounds = ("-FromEpoch", "100", "-UntilEpoch", "101")
        self.assertEqual(self.read(self.row, late, args=bounds),
                         dict(status="ok", sessions=1, measured=1, missing=0, requests=2, undated=1))
        self.assertEqual(self.read(late, args=bounds),
                         dict(status="ok", sessions=0, measured=0, missing=0, requests=None, undated=1))

    def test_invalid_or_unrelated(self):
        for change in (dict(repo="example/other"), dict(host="other"), dict(requests=-1),
                       dict(requests="1"), dict(ended=None), dict(session_id=""), dict(kind="unknown")):
            with self.subTest(change=change):
                self.assertEqual(self.read(self.row | change), {"status": "unavailable"})
        self.assertEqual(self.read(self.row, self.row), {"status": "unavailable"})
        self.assertEqual(self.read(self.row, args=("-FromEpoch", "100")), {"status": "unavailable"})
        self.assertEqual(self.read(), {"status": "unavailable"})

    def test_scope_and_untrusted_metadata(self):
        marker = self.home / "executed"
        (self.root / "bin").mkdir()
        (self.root / "bin/te.json").write_text(
            json.dumps({"python": "invalid", "bootstrap": str(marker)}), encoding="utf-8")
        self.assertEqual(self.read(self.row)["requests"], 2)
        self.assertFalse(marker.exists())
        self.env["TOKENECONOMIZER_HOME"] = str(self.repo)
        self.assertEqual(self.read(self.row), {"status": "unavailable"})
        self.env.pop("TOKENECONOMIZER_HOME")
        for data in ({"layout": 2, "checkouts": {str(self.repo): {"key": "../secret-id"}}},
                     {"layout": 3, "checkouts": {str(self.repo): {"key": self.key}}},
                     {"layout": 2, "checkouts": {"elsewhere": {"key": self.key}}}):
            self.index.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(self.read(self.row), {"status": "unavailable"})

    def test_optional_and_mixed_records(self):
        self.git("config", "--unset", "happy-improvement.tokenEconomizer")
        self.assertEqual(self.read(self.row), {"status": "unavailable"})
        overhead = dict(host="codex", session_id="secret-id", kind="overhead", overhead={})
        result = self.read(overhead, self.row, args=("-Explicit",))
        self.assertEqual(result["sessions"], 1)
        self.assertEqual(result["requests"], 2)
        self.assertEqual(self.read([self.row], args=("-Explicit",)), {"status": "unavailable"})
        self.index.write_text("[" + self.index.read_text(encoding="utf-8") + "]", encoding="utf-8")
        self.assertEqual(self.read(self.row, args=("-Explicit",)), {"status": "unavailable"})

    def test_checkout_origin_and_opt_out(self):
        self.assertEqual(self.read(self.row)["requests"], 2)
        self.git("config", "remote.origin.url", "https://another.example/example/my.repo.git")
        self.assertEqual(self.read(self.row), {"status": "unavailable"})
        self.git("config", "remote.origin.url", "https://github.com/Example/My.Repo.git")
        self.env["TE_DISABLE"] = "1"
        self.assertEqual(self.read(self.row), {"status": "unavailable"})
        self.env.pop("TE_DISABLE")
        self.index.write_text("{}", encoding="utf-8")
        self.assertEqual(self.read(self.row), {"status": "unavailable"})
        self.index.unlink()
        self.assertEqual(self.read(self.row), {"status": "unavailable"})
