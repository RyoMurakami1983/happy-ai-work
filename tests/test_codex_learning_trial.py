"""Replay synthetic Codex events with the actual TE distribution. No model or shell calls."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.codex_common_hook import declarations
from scripts.codex_usage import read_log

BRIDGE = Path(__file__).resolve().parents[1] / "scripts/codex_common_hook.py"


def rollout(sid, number):
    def event(kind, **fields):
        return {"timestamp": "2026-12-25T02:00:00Z", "type": "event_msg",
                "payload": {"type": kind, **fields}}

    def item(kind, uid, **fields):
        return event("item_completed", item=dict(type=kind, id=uid, **fields))

    rows = [dict(type="session_meta", payload=dict(id=sid, timestamp="2026-12-25T01:00:00Z",
                                                   source="vscode", cwd="/example")),
            item("FileChange", "edit", changes={f"src/a{number}.py": {"type": "update"}})]
    for n, (cmd, code, result) in enumerate([
        ("pytest -q", 127, "bash: pytest: command not found"),
        ("python -m pytest -q", 0, "4 passed in 0.01s"),
    ], 1):
        usage = dict(input_tokens=100*n, cached_input_tokens=10*n, output_tokens=20*n,
                     reasoning_output_tokens=0, total_tokens=120*n)
        rows.extend([item("CommandExecution", str(n), command=cmd, exit_code=code,
                          aggregated_output=result, status="failed" if code else "completed"),
                     event("token_count", info=dict(total_token_usage=usage))])
    rows.append(event("task_complete", turn_id=sid))
    return rows


def replay(home, mode, boot):
    root = home / "repo"
    root.mkdir(parents=True)
    state = home / "state"
    state.mkdir()
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("TE_", "CODEX_", "TOKENECONOMIZER_", "GIT_"))}
    env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(home / ".codex"),
               TOKENECONOMIZER_HOME=str(state), TE_FOLD_SYNC="1")
    policy = home / "policy.json"
    policy.write_text(json.dumps(dict(include=[str(root)], exclude=[], bootstrap=str(boot))))
    (state / "config.json").write_text(json.dumps(dict(microskills="envfacts", loopguard="off",
                                                       toolprune="propose", repomap="off", feedback="off")))
    hooks = declarations(policy, mode=mode)["hooks"]
    results = []
    for i in range(5):
        sid = str(uuid4())
        tx = home / f"rollout-{sid}.jsonl"
        rows = rollout(sid, i)
        tx.write_text("".join(json.dumps(row)+"\n" for row in rows))
        responses = []
        for event in ["SessionStart", "UserPromptSubmit", "PostToolUse", "PostToolUse",
                      "PostToolUse", "Stop", "SessionEnd"]:
            if event not in hooks:
                continue
            payload = dict(hook_event_name=event, session_id=sid, cwd=str(root), source="startup",
                           transcript_path=str(tx), reason="exit", prompt="test", tool_name="Bash",
                           tool_input=dict(command="echo test"), tool_response=dict(exit_code=0))
            before = time.perf_counter()
            output = subprocess.check_output(
                [sys.executable, "-I", "-B", "-X", "utf8", str(BRIDGE), str(policy)],
                input=json.dumps(payload).encode(), cwd=root, env=env, timeout=15)
            responses.append((event, time.perf_counter()-before, output.decode("utf-8")))
        results.append((tx, responses))
    return results


@unittest.skipUnless(os.getenv("HAIW_TRIAL_BOOTSTRAP"), "requires local TE trial")
class LearningTrial(unittest.TestCase):
    def test_learning_and_accounting(self):
        boot = Path(os.environ["HAIW_TRIAL_BOOTSTRAP"]).resolve(strict=True)
        blocks = []
        with tempfile.TemporaryDirectory() as tmp:
            for mode in ("full", "learning", "history"):
                home = Path(tmp).resolve() / mode
                results = replay(home, mode, boot)
                rows = [json.loads(line) for path in home.glob("state/repos/*/codex/ledger.jsonl")
                        for line in path.read_text(encoding="utf8").splitlines()]
                self.assertFalse((home / "state/errors.log").exists())
                expected = [] if mode == "history" else [tx.stem[8:] for tx, _ in results]
                self.assertCountEqual([r["session_id"] for r in rows], expected)
                self.assertTrue(all(r["requests"] == 2 for r in rows))
                for tx, _ in results:
                    record = read_log(tx, 0, 2000000000, None)
                    self.assertIsNotNone(record)
                    if record:
                        self.assertEqual((record[2]["requests"], record[2]["tokens"]), (2, 240))
                print(mode, "ms", [round(sum(t for _, t, _ in calls)*1000)
                                   for _, calls in results])
                if mode != "history":
                    self.assertNotIn("pytest", results[0][1][0][2])
                    blocks.append(results[-1][1][0][2])
        self.assertEqual(blocks[0], blocks[1])
        self.assertIn("pytest", blocks[0])
        self.assertIn("command not found", blocks[0])
