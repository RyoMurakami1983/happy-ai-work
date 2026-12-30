"""Opt-in integration with a local TokenEconomizer distribution, no real home writes."""
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.codex_common_hook import EVENTS

BRIDGE = Path(__file__).resolve().parents[1] / "scripts/codex_common_hook.py"


@unittest.skipUnless(os.getenv("HAIW_TRIAL_BOOTSTRAP"), "requires local TE trial")
class TokenEconomizerTrial(unittest.TestCase):
    def test_real_dispatch(self):
        boot = Path(os.environ["HAIW_TRIAL_BOOTSTRAP"]).resolve(strict=True)
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            state = home / "state"
            state.mkdir()
            (state / "config.json").write_text(json.dumps(dict(
                microskills="envfacts", loopguard="off", toolprune="propose",
                repomap="off", feedback="off")))
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith(("TE_", "TOKENECONOMIZER_", "CODEX_", "GIT_"))}
            env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(home/".codex"),
                       TOKENECONOMIZER_HOME=str(state), TE_FOLD_SYNC="1")
            policy = home / "policy.json"
            policy.write_text(json.dumps(dict(include=[str(home)], exclude=[str(home/"excluded")],
                                              bootstrap=str(boot))))
            common = [str(BRIDGE), str(policy)]
            local = [str(boot), "hook", "--host", "codex"]
            expected = set()
            timing = {}
            for mode in ("common", "local", "both", "excluded"):
                root = home / mode
                root.mkdir()
                if mode in ("local", "both"):
                    (root / ".codex").mkdir()
                    (root / ".codex/hooks.json").write_text(json.dumps({"command": str(boot)}))
                commands = {"local": [local], "both": [common, local]}.get(mode, [common])
                sid = str(uuid4())
                tx = home / (sid + ".jsonl")
                usage = dict(input_tokens=100, cached_input_tokens=0, output_tokens=20,
                             reasoning_output_tokens=0, total_tokens=120)
                tx.write_text(json.dumps(dict(type="event_msg", payload=dict(
                    type="token_count", info=dict(total_token_usage=usage)))) + "\n")
                for event, timeout in EVENTS.items():
                    data = dict(hook_event_name=event, session_id=sid, cwd=str(root),
                                transcript_path=str(tx), source="startup", prompt="test",
                                tool_name="Bash", tool_input=dict(command="echo test"),
                                tool_response=dict(stdout="test", exit_code=0), reason="exit")
                    for cmd in commands:
                        begin = time.perf_counter()
                        run = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", *cmd],
                                             input=json.dumps(data), cwd=root, env=env,
                                             capture_output=True, text=True, timeout=timeout, check=True)
                        timing.setdefault(mode, []).append(round(1000*(time.perf_counter()-begin)))
                        self.assertIsInstance(json.loads(run.stdout or "{}"), dict)
                        if cmd == common and mode in ("both", "excluded"):
                            self.assertFalse(list(state.glob(f"repos/*/codex/sessions/{sid}.json"))
                                             and event == "SessionStart")
                if mode != "excluded":
                    expected.add(sid)
                rows = [json.loads(line) for path in state.glob("repos/*/codex/ledger.jsonl")
                        for line in path.read_text(encoding="utf8").splitlines()]
                self.assertCountEqual([row["session_id"] for row in rows], expected)
                self.assertTrue(all(row["requests"] == 1 and row["ended"] for row in rows))
                self.assertFalse((state / "errors.log").exists())
            for mode, samples in timing.items():
                print(mode, "ms", samples, "median", statistics.median(samples))
