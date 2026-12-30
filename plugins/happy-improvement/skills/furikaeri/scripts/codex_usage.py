"""Read local Codex rollouts and reconcile usage with TokenEconomizer, without writes."""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from uuid import UUID

FIELDS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens",
          "output_tokens", "reasoning_output_tokens")
BAD = (ValueError, OSError, TypeError, KeyError, AttributeError, OverflowError)


def instant(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("UTC offset required")
    return dt.timestamp()


def inventory(root, notices):
    rows, raw = {}, set()
    repos = root / "repos"
    if not repos.is_dir():
        notices["ledger_unavailable"] += 1
        return rows, raw
    for repo in repos.iterdir():
        folder = repo / "codex"
        if not folder.is_dir():
            continue
        sessions = folder / "sessions"
        if sessions.is_dir():
            raw.update(p.stem for p in sessions.iterdir() if p.suffix == ".json")
        ledger = folder / "ledger.jsonl"
        if not ledger.exists():
            continue
        with ledger.open("rb") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                    if row.get("kind") == "overhead":
                        continue
                    if row["kind"] != "session":
                        raise ValueError
                    sid = str(UUID(row["session_id"]))
                    if sid in rows and rows[sid] != row:
                        notices["ledger_conflict"] += 1
                    rows[sid] = row
                except BAD:
                    notices["ledger_invalid"] += 1
    if not rows and not raw:
        notices["ledger_empty"] += 1
    return rows, raw


def category(meta):
    source = meta.get("source")
    if isinstance(source, dict) and "subagent" in source:
        return "subagent"
    if source == "vscode" and meta.get("originator", "Codex Desktop") == "Codex Desktop":
        return "desktop"
    return "cli" if source in ("cli", "exec") else "other"


def read_log(path, start, stop, project):
    counts = Counter(sessions=1, requests=0, turns=0, tokens=0)
    previous = (0,) * len(FIELDS)
    lifetime = 0
    responses = {}
    exact = Counter(requests=0, tokens=0)
    complete = set()
    with path.open("rb") as stream:
        header = json.loads(next(stream, b""))
        meta = header["payload"]
        sid = str(UUID(meta["id"]))
        if header["type"] != "session_meta" or not path.stem.endswith(sid):
            raise ValueError
        cwd = os.path.normcase(os.path.normpath(meta.get("cwd", ""))).removeprefix("\\\\?\\")
        if project and cwd != project:
            return None
        created = instant(meta["timestamp"])
        lower = max(start, created)
        if lower >= stop:
            return None
        for line in stream:
            # Avoid decoding tool output, images and message bodies.
            prefix = line[:256]
            if (b'"token_count"' not in prefix and b'"task_complete"' not in prefix
                    and b'"token_usage_record"' not in prefix):
                continue
            event = json.loads(line)
            if event.get("type") == "token_usage_record":
                payload = event["payload"]
                when = instant(event["timestamp"])
                if payload["thread_id"] != sid or not lower <= when < stop:
                    continue
                usage = payload["usage"]
                if "input_tokens" not in usage or "output_tokens" not in usage:
                    raise ValueError
                values = tuple(int(usage.get(k) or 0) for k in FIELDS)
                rid = payload["response_id"]
                if not rid or min(values) < 0:
                    raise ValueError
                if rid in responses:
                    if responses[rid] != values:
                        raise ValueError
                    continue
                responses[rid] = values
                exact.update(requests=1, input=values[0], cached=values[1],
                             cache_write=values[2], output=values[3],
                             reasoning=values[4], tokens=values[0]+values[3])
                continue
            if event.get("type") != "event_msg":
                continue
            payload = event["payload"]
            when = instant(event["timestamp"])
            if payload["type"] == "task_complete":
                began = payload.get("started_at") or when
                ended = payload.get("completed_at") or when
                if lower <= when < stop and start <= began and ended < stop:
                    if payload.get("error") is not None:
                        counts["failed"] += 1
                    else:
                        complete.add(payload["turn_id"])
                continue
            if payload["type"] != "token_count":
                continue
            usage = (payload.get("info") or {}).get("total_token_usage")
            if not usage:
                continue
            if "input_tokens" not in usage or "output_tokens" not in usage:
                raise ValueError
            current = tuple(int(usage.get(k) or 0) for k in FIELDS)
            if min(current) < 0:
                raise ValueError
            # A child can start with only a replay of the inherited context.
            if meta.get("subagent_history_start_ordinal") and not any(previous):
                previous = current
                continue
            # A counter reset starts a new series. Repeated snapshots are not requests.
            reset = any(a < b for a, b in zip(current, previous, strict=True))
            if current != previous and any(current):
                lifetime += 1
                if lower <= when < stop:
                    delta = tuple(a if reset else a-b for a, b in zip(current, previous, strict=True))
                    counts.update(requests=1, input=delta[0], cached=delta[1],
                                  cache_write=delta[2], output=delta[3],
                                  reasoning=delta[4], tokens=delta[0]+delta[3])
            previous = current
    # Keep the snapshot-based lifetime for comparison with legacy TE ledgers.
    if responses:
        exact.update(sessions=1, failed=counts["failed"])
        counts = exact
    elif counts["requests"]:
        counts["estimated_sessions"] = 1
    counts["turns"] = len(complete)
    if not complete and not counts["failed"] and not counts["requests"]:
        return None
    if not counts["requests"]:
        counts["no_usage"] = 1
    return sid, category(meta), counts, lifetime


def report(args):
    notices = Counter()
    rows, raw = ({}, set()) if args.history_only else inventory(args.te_home, notices)
    groups = defaultdict(lambda: defaultdict(Counter))
    project = os.path.normcase(os.path.abspath(args.project)).removeprefix("\\\\?\\") if args.project else None
    seen = {}
    if not any((args.codex_home / name).is_dir() for name in ("sessions", "archived_sessions")):
        notices["history_unavailable"] += 1
    for name in ("sessions", "archived_sessions"):
        folder = args.codex_home / name
        if not folder.is_dir():
            continue
        for path in folder.rglob("rollout-*.jsonl"):
            try:
                if path.stat().st_mtime < args.start:
                    continue
                result = read_log(path, args.start, args.until, project)
                if not result:
                    continue
                sid, source, counts, lifetime = result
                if sid in seen:
                    if result != seen[sid]:
                        notices["history_conflict"] += 1
                    continue
                seen[sid] = result
                counts = counts.copy()
                if args.history_only:
                    state = "history"
                elif sid in rows:
                    state = "recorded"
                    row = rows[sid]
                    if row.get("ended") is None:
                        counts["undated"] = 1
                    # Ledger request totals refer to the entire rollout, not this window.
                    if row.get("requests") is None:
                        counts["ledger_unknown"] = 1
                    elif row["requests"] != lifetime:
                        counts["lifetime_mismatch"] = 1
                    else:
                        counts["lifetime_match"] = 1
                elif sid in raw:
                    state = "pending"
                elif any(k.startswith("ledger_") for k in notices):
                    state = "unknown"
                else:
                    state = "unrecorded"
                groups[source][state].update(counts)
            except BAD:
                notices["history_unreadable"] += 1
    return dict(start=args.start, until=args.until, groups=groups, warnings=notices)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="start", type=instant, required=True)
    parser.add_argument("--until", type=instant, default=datetime.now().timestamp())
    parser.add_argument("--project", type=Path, help="Exact chat working directory")
    parser.add_argument("--codex-home", type=Path,
                        default=Path(os.getenv("CODEX_HOME") or Path.home()/".codex"))
    parser.add_argument("--te-home", type=Path, default=Path.home()/".tokeneconomizer")
    parser.add_argument("--history-only", action="store_true", help="Skip all TE ledger reads")
    args = parser.parse_args()
    if args.start >= args.until:
        parser.error("Expected --from before --until")
    try:
        data = report(args)
    except OSError:
        print("Local history or ledger unavailable", file=sys.stderr)
        return 1
    print(json.dumps(data, sort_keys=True, indent=2))
    return int(bool(data["warnings"]))


if __name__ == "__main__":
    sys.exit(main())
