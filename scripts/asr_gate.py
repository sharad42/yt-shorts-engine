#!/usr/bin/env python3
"""Pre-render Whisper pronunciation gate adapted from Lemo-Opuscar core/tts/asr_check.py."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")

_ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
).split()
_TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()


def num_words(n: int) -> list[str]:
    out: list[str] = []
    if n >= 100:
        out += [_ONES[n // 100], "hundred"]
        n %= 100
    if n >= 20:
        out.append(_TENS[n // 10])
        n %= 10
    if n or not out:
        out.append(_ONES[n])
    return out


def normalize_en(text: str) -> list[str]:
    out: list[str] = []
    for raw in text.lower().replace("'", "").replace("-", " ").split():
        w = re.sub(r"[^a-z0-9]", "", raw)
        if not w:
            continue
        if re.fullmatch(r"0|[1-9]\d{0,2}", w):
            out += num_words(int(w))
        elif w == "and" and out and out[-1] == "hundred":
            continue
        else:
            out.append(w)
    return out


def check_audio_against_script(
    audio_path: Path,
    script_path: Path,
    model_name: str = "base.en",
    min_ratio: float = 0.90,
) -> tuple[bool, float, list[str], list[str]]:
    import difflib
    import whisperx

    expected_text = script_path.read_text(encoding="utf-8")
    expected_words = normalize_en(expected_text)

    audio, sr = sf.read(str(audio_path), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    # Pad 0.5s silence so Whisper reliably catches opening & closing words
    pad = np.zeros(int(sr * 0.5), dtype=np.float32)
    padded = np.concatenate([pad, audio, pad])

    if sr != 16000:
        # Linear resample to 16kHz for WhisperX
        n_target = int(len(padded) * 16000 / sr)
        padded = np.interp(
            np.linspace(0, len(padded) - 1, n_target),
            np.arange(len(padded)),
            padded,
        ).astype(np.float32)

    model = whisperx.load_model(model_name, "cpu", compute_type="int8", language="en")
    res = model.transcribe(padded, batch_size=4)
    heard_text = " ".join(seg.get("text", "").strip() for seg in res.get("segments", []))
    heard_words = normalize_en(heard_text)

    ratio = difflib.SequenceMatcher(None, expected_words, heard_words).ratio()
    return ratio >= min_ratio, ratio, expected_words, heard_words


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify synthesized TTS audio matches script text via Whisper.")
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--model", default="base.en")
    parser.add_argument("--min-ratio", type=float, default=0.90)
    args = parser.parse_args()

    ok, ratio, exp, heard = check_audio_against_script(args.audio, args.script, args.model, args.min_ratio)
    print(f"[ASR_GATE] match_ratio={ratio:.3f} (threshold={args.min_ratio:.2f}) expected={len(exp)}w heard={len(heard)}w")
    if not ok:
        print(f"[ASR_GATE FAIL] Expected: {' '.join(exp)}", file=sys.stderr)
        print(f"[ASR_GATE FAIL] Heard   : {' '.join(heard)}", file=sys.stderr)
        return 1
    print("[ASR_GATE PASS] Pronunciation & word sequence verified cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
