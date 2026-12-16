"""Synthesize one UTF-8 scene locally using VOICEVOX CORE and a talk model."""

import argparse
import math
import os
import sys
from importlib import import_module
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", type=Path, help="UTF-8 script for one scene")
    parser.add_argument("output", type=Path, help="New WAV file")
    parser.add_argument(
        "--core-dir",
        type=Path,
        default=os.environ.get("VOICEVOX_CORE_DIR"),
        help="Directory with the runtime, dictionary and models (default: VOICEVOX_CORE_DIR or parent of venv)",
    )
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--speaker", default="ずんだもん")
    parser.add_argument("--style", default="ノーマル")
    parser.add_argument("--model", type=Path, help="Model file, defaults to 0.vvm")
    args = parser.parse_args()
    if args.output.exists() or args.output.suffix.lower() != ".wav":
        parser.error("Specify a new .wav file")
    text = args.text.read_text(encoding="utf-8-sig").strip()
    if not text or not math.isfinite(args.speed) or args.speed <= 0:
        parser.error("Provide non-empty text and a positive speed")
    if args.core_dir is None:
        if sys.prefix == sys.base_prefix:
            parser.error("Specify --core-dir or VOICEVOX_CORE_DIR outside a dedicated venv")
        args.core_dir = Path(sys.prefix).parent
    try:
        core = import_module("voicevox_core.blocking")
    except ModuleNotFoundError:
        parser.error("Run with the Python executable from your VOICEVOX CORE environment")
    base = args.core_dir.resolve()
    model = args.model or base / "0.vvm"

    def find(pattern):
        matches = [p for p in base.glob(pattern) if p.is_file() and p.resolve().is_relative_to(base)]
        if len(matches) != 1:
            parser.error(f"Expected one {pattern} under {base}, found {len(matches)}")
        return matches[0]

    lib = find(f"voicevox_onnxruntime-*/lib/{core.Onnxruntime.LIB_RECOMMENDED_VERSIONED_FILENAME}")
    runtime = core.Onnxruntime.load_once(filename=str(lib))
    dic = core.OpenJtalk(find("open_jtalk_dic*/sys.dic").parent)
    with core.Synthesizer(runtime, dic, acceleration_mode="CPU") as synth, core.VoiceModelFile.open(model) as voice:
        styles = {(m.name, s.name): s.id for m in voice.metas for s in m.styles}
        key = (args.speaker, args.style)
        if key not in styles:
            parser.error(f"Voice not in model: {key}. Available: {list(styles)}")
        synth.load_voice_model(voice)
        query = synth.create_audio_query(text, styles[key])
        query.speed_scale = args.speed
        data = synth.synthesis(query, styles[key])
    with args.output.open("xb") as stream:
        stream.write(data)
    print(f"VOICEVOX:{args.speaker} ({args.style})")


if __name__ == "__main__":
    main()
