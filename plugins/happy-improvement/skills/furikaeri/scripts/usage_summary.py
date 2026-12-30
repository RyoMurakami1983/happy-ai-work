"""Render local history as a scoped Markdown section for retrospectives."""
import argparse
import io
import os
import sys
from datetime import datetime
from pathlib import Path

from codex_usage import report


def aware(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Include UTC offset")
    return stamp


def render(data):
    print("## Codexの利用実績")
    if data["warnings"]:
        print("集計は不完全です。読取異常・競合のある履歴を確認してください。")
    if not data["groups"]:
        print("期間内の利用を確認できません。")
        return
    print()
    print("| 区分 | セッション | 完了ターン | 応答数 | 入力 | うちキャッシュ読取 | 出力 | 合計トークン |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    notes = []
    for source, label in (("desktop", "Desktop"), ("cli", "CLI"),
                          ("other", "その他"), ("subagent", "サブエージェント")):
        if source not in data["groups"]:
            continue
        c = data["groups"][source]["history"]
        fields = ("sessions", "turns", "requests", "input", "cached", "output", "tokens")
        print("| " + label + " | " + " | ".join(f"{c[k]:,}" for k in fields) + " |")
        for k, msg in (("estimated_sessions", "累積値からの推計を含むセッション"),
                       ("no_usage", "利用量不明のセッション"), ("failed", "エラー付き終了イベント")):
            if c[k]:
                notes.append(f"- {label} の{msg}は {c[k]:,} 件です。")
    print("\n合計は入力と出力の和です。キャッシュ読取は入力の内数です。"
          "自動処理や検証も含み、応答数は人の発言数とは異なります。")
    for note in notes:
        print(note)


def main():
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="start", type=aware, required=True)
    parser.add_argument("--until", type=aware, default=datetime.now().astimezone())
    parser.add_argument("--codex-home", type=Path,
                        default=Path(os.getenv("CODEX_HOME") or Path.home()/".codex"))
    args = parser.parse_args()
    if args.start >= args.until:
        parser.error("Expected --from before --until")
    print(f"集計期間は {args.start.isoformat()} 以上、{args.until.isoformat()} 未満です。\n")
    args.start, args.until = args.start.timestamp(), args.until.timestamp()
    args.history_only, args.project = True, None
    try:
        data = report(args)
    except OSError:
        print("集計は不完全です。履歴を読み取れません。")
        return 1
    render(data)
    return int(bool(data["warnings"]))


if __name__ == "__main__":
    sys.exit(main())
