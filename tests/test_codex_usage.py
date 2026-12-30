import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "codex_usage.py"


class UsageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.repo = self.home / "te/repos/private/codex"
        (self.repo / "sessions").mkdir(parents=True)
        self.ledger = self.repo / "ledger.jsonl"
        self.ledger.write_text(json.dumps(dict(session_id=str(uuid4()), kind="session")))

    def report(self, code=0, *extra):
        run = subprocess.run(
            [sys.executable, str(SCRIPT), "--codex-home", str(self.home),
             "--te-home", str(self.home / "te"), "--from", "2026-12-25T09:00:00+09:00",
             "--until", "2026-12-26T00:00:00Z", *extra],
            capture_output=True, text=True, check=False)
        self.assertEqual(run.returncode, code, run.stderr)
        self.assertNotIn("private", run.stdout + run.stderr)
        return json.loads(run.stdout)

    def log(self, sid, values, folder="sessions", created="2026-12-24T00:00:00Z"):
        path = self.home / folder / f"rollout-test-{sid}.jsonl"
        path.parent.mkdir(exist_ok=True)
        rows = [{"type": "session_meta", "payload": {
            "id": sid, "cwd": "/private", "source": "vscode", "timestamp": created}}]
        for day, n in values:
            rows.append({"timestamp": f"2026-12-{day}T00:00:00Z", "type": "event_msg",
                         "payload": {"type": "token_count", "info": {"total_token_usage": {
                             "input_tokens": n, "output_tokens": 1 if n else 0}}}})
        path.write_text("".join(json.dumps(r)+"\n" for r in rows), encoding="utf-8")
        return path

    def test_delta_reset_and_duplicate(self):
        sid = str(uuid4())
        values = [(24, 10), (25, 15), (25, 15), (25, 0), (25, 3), (26, 6)]
        self.log(sid, values)
        self.log(sid, values, "archived_sessions")
        data = self.report()["groups"]["desktop"]["unrecorded"]
        self.assertEqual((data["sessions"], data["requests"], data["tokens"]), (1, 2, 9))

    def test_missing_end_pending_and_fork(self):
        a, b = str(uuid4()), str(uuid4())
        self.log(a, [(25, 1)], "archived_sessions")
        self.log(b, [(25, 2), (25, 4)], created="2026-12-25T00:00:00Z")
        (self.repo / "sessions" / f"{b}.json").write_text("{}")
        row = json.dumps(dict(session_id=a, kind="session", ended=None, requests=1))
        self.ledger.write_text(row+"\n"+row+"\n")
        data = self.report()["groups"]["desktop"]
        self.assertEqual(data["recorded"]["undated"], 1)
        self.assertEqual(data["pending"]["sessions"], 1)
        self.assertEqual(self.ledger.read_text(), row+"\n"+row+"\n")

    def test_incomplete_ledger(self):
        self.log(str(uuid4()), [(25, 2)])
        self.ledger.write_text("private\n")
        self.assertIn("unknown", self.report(1)["groups"]["desktop"])

    def test_fork_baseline(self):
        self.log(str(uuid4()), [(25, 20), (25, 24)], created="2026-12-25T00:00:00Z")
        self.log(str(uuid4()), [(24, 20), (25, 24)], created="2026-12-25T00:00:00Z")
        self.assertEqual(self.report()["groups"]["desktop"]["unrecorded"]["tokens"], 29)

    def test_no_ledger(self):
        self.ledger.unlink()
        self.log(str(uuid4()), [(25, 2)])
        self.assertIn("unknown", self.report(1)["groups"]["desktop"])

    def test_lifetime_comparison(self):
        sid = str(uuid4())
        self.log(sid, [(24, 3), (25, 8)])
        self.ledger.write_text(json.dumps(dict(kind="session", session_id=sid, requests=2)))
        row = self.report()["groups"]["desktop"]["recorded"]
        self.assertEqual((row["requests"], row["lifetime_match"]), (1, 1))

    def test_bad_history(self):
        self.log(str(uuid4()), [(25, 2)]).write_text("private")
        self.assertEqual(self.report(1)["warnings"]["history_unreadable"], 1)

    def test_failed_completion_and_cached_input(self):
        path = self.log(str(uuid4()), [])
        usage = dict(input_tokens=10, cached_input_tokens=8, output_tokens=3,
                     reasoning_output_tokens=2)
        with path.open("a") as stream:
            for payload in [
                dict(type="task_complete", turn_id="one"),
                dict(type="task_complete", turn_id="two", error="private"),
                dict(type="token_count", info=dict(total_token_usage=usage)),
            ]:
                print(json.dumps(dict(timestamp="2026-12-25T03:00:00Z",
                                      type="event_msg", payload=payload)), file=stream)
        row = self.report()["groups"]["desktop"]["unrecorded"]
        self.assertEqual((row["turns"], row["failed"], row["cached"], row["tokens"]), (1, 1, 8, 13))

    def test_history_only_never_requires_or_reads_ledger(self):
        self.ledger.write_text("invalid")
        self.log(str(uuid4()), [(25, 2)])
        data = self.report(0, "--history-only")
        self.assertEqual(data["warnings"], {})
        self.assertEqual(data["groups"]["desktop"]["history"]["tokens"], 3)

    def test_outside_record_does_not_hide_legacy_usage(self):
        sid = str(uuid4())
        path = self.log(sid, [(25, 22)])
        record = dict(type="token_usage_record", timestamp="2026-12-27T00:00:00Z",
                      payload=dict(thread_id=sid, response_id="later",
                                   usage=dict(input_tokens=80, output_tokens=10)))
        with path.open("a") as stream:
            print(json.dumps(record), file=stream)
        counts = self.report(0, "--history-only")["groups"]["desktop"]["history"]
        self.assertEqual((counts["tokens"], counts["estimated_sessions"]), (23, 1))

    def test_identical_recorded_archive_is_not_conflicting(self):
        sid = str(uuid4())
        self.log(sid, [(25, 2)])
        self.log(sid, [(25, 2)], "archived_sessions")
        self.ledger.write_text(json.dumps(dict(session_id=sid, kind="session", requests=1)))
        counts = self.report()["groups"]["desktop"]["recorded"]
        self.assertEqual((counts["tokens"], counts["lifetime_match"]), (3, 1))
