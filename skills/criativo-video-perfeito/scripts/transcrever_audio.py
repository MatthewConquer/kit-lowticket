import argparse
import json
import os
import sys
from pathlib import Path


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ferramentas import whisper_pronto, opcoes_whisper
whisper_pronto()
from faster_whisper import WhisperModel


parser = argparse.ArgumentParser()
parser.add_argument("audio")
parser.add_argument("output")
parser.add_argument("--prompt", default="")
parser.add_argument("--model", default="small")
parser.add_argument("--language", default="pt")
args = parser.parse_args()

model = WhisperModel(**opcoes_whisper(args.model))

segments, info = model.transcribe(
    args.audio,
    language=args.language,
    beam_size=5,
    vad_filter=True,
    word_timestamps=True,
    initial_prompt=args.prompt,
)

result = {"language": info.language, "duration": info.duration, "segments": []}
for segment in segments:
    result["segments"].append(
        {
            "start": segment.start,
            "end": segment.end,
            "text": segment.text.strip(),
            "words": [
                {
                    "start": word.start,
                    "end": word.end,
                    "word": word.word.strip(),
                    "probability": word.probability,
                }
                for word in (segment.words or [])
            ],
        }
    )

Path(args.output).write_text(
    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("palavras: %d | duracao: %.2f s" % (sum(len(s["words"]) for s in result["segments"]), result["duration"] or 0))
