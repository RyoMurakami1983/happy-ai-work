"""Produce review clips, a preview, or a checked tutorial from a local JSON timeline."""

import argparse
import subprocess
import sys
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from graphics import Graphics
from inspection import inspection
from media import render, review
from timeline import prepare


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("out", type=Path, help="New or empty directory")
    parser.add_argument("--mode", choices=["review", "preview", "final"], default="preview")
    parser.add_argument("--previous", type=Path, help="Previous run with review.json")
    parser.add_argument("--tts-python", type=Path, help="Local speech environment's Python executable")
    args = parser.parse_args()
    try:
        run = prepare(args.project, args.out, args.previous, args.tts_python)
        root = args.project.resolve().parent
        graphics = Graphics(root, run["project"])
        pending = len(run["pending"])
        if pending:
            review(graphics, run, args.out)
            print(f"読み方の確認 {pending}件  {args.out / 'review.mp4'}")
            if args.mode == "final":
                print("未確認の発話があるため final.mp4 は作成していません", file=sys.stderr)
                inspection(args.out, run, "review")
                return 2
        else:
            print("読み方の未確認候補は0件です")
        if args.mode == "review":
            inspection(args.out, run, args.mode)
        else:
            # Publish the main movie only after the decoded audio and review assets pass.
            with TemporaryDirectory(dir=args.out, prefix=".checking-") as tmp:
                movie = Path(tmp) / f"{args.mode}.mp4"
                render(graphics, run, root, args.out, movie)
                inspection(args.out, run, args.mode, movie)
                destination = args.out / movie.name
                if destination.exists():
                    raise FileExistsError(destination)
                movie.rename(destination)
            print(destination)
        return 0
    except (
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
        OSError,
        EOFError,
        wave.Error,
        subprocess.CalledProcessError,
    ) as e:
        print(f"生成失敗  {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
