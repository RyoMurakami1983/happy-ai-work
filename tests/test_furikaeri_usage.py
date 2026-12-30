import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/happy-improvement/skills/furikaeri"
SCRIPT = SKILL / "scripts/usage_summary.py"


class RetrospectiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def summary(self, code=0):
        r = subprocess.run([sys.executable, "-B", str(SCRIPT), "--codex-home", str(self.home),
                            "--from", "2026-12-25T00:00:00+09:00", "--until", "2026-12-26T00:00:00+09:00"],
                           capture_output=True, encoding="utf8", timeout=20)
        self.assertEqual(r.returncode, code, r.stderr)
        self.assertNotIn("private", r.stdout)
        return r.stdout

    def test_package(self):
        self.assertIn("usage_summary.py", (SKILL/"SKILL.md").read_text(encoding="utf8"))
        self.assertEqual((ROOT/"scripts/codex_usage.py").read_text(encoding="utf8"),
                         (SCRIPT.parent/"codex_usage.py").read_text(encoding="utf8"))

    def test_missing_and_empty(self):
        self.assertIn("不完全", self.summary(1))
        (self.home/"sessions").mkdir()
        self.assertIn("確認できません", self.summary())
        (self.home/"sessions/rollout-private.jsonl").write_bytes(b"private")
        self.assertIn("不完全", self.summary(1))

    def test_window_and_sources(self):
        for name, source, num in [("sessions", "vscode", 1), ("archived_sessions", "vscode", 1),
                                  ("archived_sessions", {"subagent": {}}, 2)]:
            folder = self.home/name
            folder.mkdir(exist_ok=True)
            sid = f"00000000-0000-0000-0000-{num:012d}"
            rows = [dict(type="session_meta", payload=dict(id=sid, source=source, cwd="private",
                         timestamp="2026-12-24T00:00:00Z"))]
            for stamp, count in [("24T14:59", 50), ("24T15:00", 1050), ("24T16:00", 1050),
                                 ("25T15:00", 5000)]:
                rows.append(dict(type="event_msg", timestamp=f"2026-12-{stamp}:00Z", payload=dict(
                    type="token_count", info=dict(total_token_usage=dict(
                        input_tokens=count, output_tokens=count//10, cached_input_tokens=count//2)))))
            (folder/f"rollout-{sid}.jsonl").write_text("\n".join(map(json.dumps, rows)))
        text = self.summary()
        for group in ("Desktop", "サブエージェント"):
            self.assertIn(f"| {group} | 1 | 0 | 1 | 1,000 | 500 | 100 | 1,100 |", text)
        self.assertNotIn("2,200", text)

    def test_response_records_override_snapshots(self):
        sid = "00000000-0000-0000-0000-000000000011"
        folder = self.home/"sessions"
        folder.mkdir()
        stamp = "2026-12-25T01:00:00Z"
        usage = dict(input_tokens=20, cached_input_tokens=12, output_tokens=3)
        record = dict(timestamp=stamp, type="token_usage_record",
                      payload=dict(thread_id=sid, response_id="private", usage=usage))
        rows = [dict(type="session_meta", payload=dict(id=sid, source="vscode", timestamp=stamp)),
                dict(type="event_msg", timestamp=stamp, payload=dict(type="token_count", info=dict(
                    total_token_usage=dict(input_tokens=999, output_tokens=5)))),
                record, record, dict(record, payload=dict(thread_id=sid, usage=usage, response_id="next")),
                dict(record, payload=dict(thread_id="parent", usage=usage, response_id="other"))]
        (folder/f"rollout-{sid}.jsonl").write_text("\n".join(map(json.dumps, rows)))
        self.assertIn("| Desktop | 1 | 0 | 2 | 40 | 24 | 6 | 46 |", self.summary())
