"""Experimental TokenEconomizer bridge. No installer or implicit activation."""
import hashlib
import io
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

EVENTS = dict(SessionStart=15, UserPromptSubmit=10, PostToolUse=60, Stop=10, SessionEnd=3)


def declarations(policy, *, mode="full"):
    """Generate only the bridge's declarations, never a replacement for the user's file."""
    if mode == "history":
        return {"hooks": {}}
    if mode == "learning":
        # envfacts reads tool evidence from the rollout at fold time.
        # Requires loopguard, repomap and feedback to be disabled.
        events = {name: EVENTS[name] for name in ("SessionStart", "SessionEnd")}
    elif mode == "full":
        events = EVENTS
    else:
        raise ValueError("Expected full, learning or history")
    cmd = subprocess.list2cmdline([sys.executable, "-I", "-B", "-X", "utf8",
                                  str(Path(__file__).resolve()), str(policy.resolve())])
    return {"hooks": {event: [{"hooks": [{"type": "command", "command": cmd,
                                          "commandWindows": cmd, "timeout": timeout}]}]
                      for event, timeout in events.items()}}


def absolute(value):
    p = Path(value)
    if not p.is_absolute():
        raise ValueError
    return p.resolve()


def route(policy, payload):
    """Skip the entire session scope if a local TE installation might own it."""
    cwd = absolute(payload["cwd"])
    if payload.get("hook_event_name") not in EVENTS or not payload.get("session_id"):
        return False
    if not any(cwd.is_relative_to(absolute(p)) for p in policy["include"]):
        return False
    if any(cwd.is_relative_to(absolute(p)) for p in policy["exclude"]):
        return False
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
    boundary = next((absolute(p) for p in policy["include"]
                     if cwd.is_relative_to(absolute(p))), None)
    for root in (cwd, *cwd.parents):
        if policy.get("learning_roots") and boundary and not root.is_relative_to(boundary):
            break
        if (root / ".codex").resolve() == home:
            break
        for name in ("hooks.json", "config.toml"):
            file = root / ".codex" / name
            try:
                with file.open("rb") as source:
                    content = source.read(1024 * 1024 + 1).lower()
            except FileNotFoundError:
                continue
            if len(content) > 1024 * 1024 or any(
                word in content for word in (b"te_bootstrap.py", b"tokeneconomizer",
                                             b"codex_common_hook.py")):
                return False
    return True


def dispatch():
    data = sys.stdin.buffer.read()
    policy = json.loads(absolute(sys.argv[1]).read_bytes())
    payload = json.loads(data)
    if not route(policy, payload):
        return False
    boot = absolute(policy["bootstrap"])
    if boot.name != "te_bootstrap.py" or not boot.is_file():
        return False
    if "learning_roots" in policy:
        if payload["hook_event_name"] not in ("SessionStart", "SessionEnd"):
            return False
        if hashlib.sha256(boot.read_bytes()).hexdigest() != policy["bootstrap_sha256"]:
            return False
        cwd = absolute(payload["cwd"])
        entry = next((v for v in policy["learning_roots"]
                      if cwd.is_relative_to(absolute(v["path"]))), None)
        if entry is None:
            return False
        # An umbrella folder can contain a Git checkout and linked worktrees.
        # Never share learned facts with a nested, unrelated repository.
        os.environ.pop("TOKENECONOMIZER_REPO", None)
        sys.path.insert(0, str(boot.parents[1] / "lib"))
        from tokeneconomizer.plugin.paths import repo_identity  # ty: ignore[unresolved-import]
        repo = repo_identity(str(cwd))
        if repo.key != entry["key"]:
            if not entry.get("umbrella") or cwd != absolute(entry["path"]) or repo.remote:
                return False
        # A newly seen worktree also resolves the older umbrella transcripts.
        # Give that lookup the same fallback as a direct umbrella launch.
        if entry.get("umbrella"):
            os.environ["TOKENECONOMIZER_REPO"] = entry["umbrella"]
            if repo_identity(str(cwd)).key != entry["key"]:
                return False
        os.environ.update(TE_LOOPGUARD="off", TE_REPOMAP="off", TE_FEEDBACK="off",
                          TE_MICROSKILLS="envfacts", TE_TOOLPRUNE="propose")
    os.environ.pop("TE_CORE_PATH", None)
    sys.stdin = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8")
    sys.argv = [str(boot), "hook", "--host", "codex"]
    runpy.run_path(str(boot), run_name="__main__")
    return True


if __name__ == "__main__":
    if sys.argv[1:2] == ["--preview"]:
        import argparse

        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--preview", choices=("full", "learning", "history"), required=True)
        parser.add_argument("policy", type=Path)
        args = parser.parse_args()
        print(json.dumps(declarations(args.policy, mode=args.preview), indent=2))
        sys.exit(0)
    try:
        if not dispatch():
            print("{}")
    except Exception:
        print("{}")
