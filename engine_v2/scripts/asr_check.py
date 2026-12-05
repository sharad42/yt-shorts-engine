#!/usr/bin/env python3
"""Whisper pronunciation & homograph check for Balsa 3D v2 audio spine."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")
if (Path.home() / ".cache" / "huggingface" / "hub" / "models--Systran--faster-whisper-base.en").exists():
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

_ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
).split()
_TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()

HOMOGRAPH_WATCHLIST = {
    "record",
    "lead",
    "tear",
    "wind",
    "live",
    "bow",
    "close",
    "present",
    "project",
    "export",
    "import",
    "contract",
    "produce",
    "read",
    "refuse",
    "object",
}

CONTRACTIONS = {
    "cant": ["cannot", "can", "not"],
    "wont": ["will", "not"],
    "dont": ["do", "not"],
    "didnt": ["did", "not"],
    "doesnt": ["does", "not"],
    "isnt": ["is", "not"],
    "arent": ["are", "not"],
    "wasnt": ["was", "not"],
    "werent": ["were", "not"],
    "hes": ["he", "is"],
    "shes": ["she", "is"],
    "its": ["it", "is"],
    "thats": ["that", "is"],
    "theyre": ["they", "are"],
    "youre": ["you", "are"],
    "were": ["we", "are"],
    "ill": ["i", "will"],
    "hell": ["he", "will"],
    "theyll": ["they", "will"],
}


def num_words(n: int) -> list[str]:
    out: list[str] = []
    if n >= 1000 and n < 10000:
        out += num_words(n // 1000) + ["thousand"]
        n %= 1000
        if n == 0:
            return out
    if n >= 100:
        out += [_ONES[n // 100], "hundred"]
        n %= 100
    if n >= 20:
        out.append(_TENS[n // 10])
        n %= 10
    if n or not out:
        out.append(_ONES[n])
    return out


def _expand_number_token(tok: str) -> list[str]:
    if re.fullmatch(r"\d+\.\d+", tok):
        left, right = tok.split(".", 1)
        words = num_words(int(left)) if int(left) < 10000 else [left]
        words.append("point")
        for ch in right:
            words.append(_ONES[int(ch)])
        return words
    if re.fullmatch(r"0|[1-9]\d{0,3}", tok):
        return num_words(int(tok))
    return [tok]


def normalize_en(text: str) -> list[str]:
    cleaned = (
        text.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2014", " ")
        .replace("\u2013", " ")
        .replace("-", " ")
    )
    # Strip optional inline director cue tags such as [voice:rival_gruff]
    cleaned = re.sub(r"\[[a-z_]+:[^\]]+\]", " ", cleaned, flags=re.IGNORECASE)
    # Expand currency / percent patterns before punctuation stripping
    cleaned = re.sub(r"\$(\d+(?:\.\d+)?)", r"\1 dollars", cleaned)
    cleaned = re.sub(r"(\d+(?:\.\d+)?)[¢c]\b", r"\1 cents", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(\d+(?:\.\d+)?)%", r"\1 percent", cleaned)

    out: list[str] = []
    for raw in cleaned.lower().replace("'", "").split():
        w = re.sub(r"[^a-z0-9.]", "", raw).strip(".")
        if not w:
            continue
        if w in CONTRACTIONS and w != "were":
            out.extend(CONTRACTIONS[w])
            continue
        if re.fullmatch(r"\d+(?:\.\d+)?", w):
            out.extend(_expand_number_token(w))
        elif w == "and" and out and out[-1] == "hundred":
            continue
        else:
            out.append(re.sub(r"[^a-z0-9]", "", w))
    return [t for t in out if t]


def analyze_mismatches(exp_words: list[str], heard_words: list[str]) -> tuple[float, list[str]]:
    ratio = difflib.SequenceMatcher(None, exp_words, heard_words).ratio()
    warnings: list[str] = []
    sm = difflib.SequenceMatcher(None, exp_words, heard_words)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        exp_seg = exp_words[i1:i2]
        heard_seg = heard_words[j1:j2]
        homographs = [w for w in exp_seg if w in HOMOGRAPH_WATCHLIST]
        if homographs:
            warnings.append(
                f"HOMOGRAPH/PRONUNCIATION WARNING on {homographs}: "
                f"expected='{' '.join(exp_seg)}' vs heard='{' '.join(heard_seg)}'"
            )
        elif tag == "replace" and (exp_seg or heard_seg):
            warnings.append(f"TOKEN MISMATCH: expected='{' '.join(exp_seg)}' vs heard='{' '.join(heard_seg)}'")
    return ratio, warnings


def _transcribe_slice(model, arr_mono: np.ndarray, sr: int) -> str:
    pad = np.zeros(int(sr * 0.45), dtype=np.float32)
    padded = np.concatenate([pad, arr_mono, pad])
    if sr != 16000:
        n_target = int(len(padded) * 16000 / sr)
        padded = np.interp(np.linspace(0, len(padded) - 1, n_target), np.arange(len(padded)), padded).astype(np.float32)
    res = model.transcribe(padded, batch_size=4)
    return " ".join(seg.get("text", "").strip() for seg in res.get("segments", []))


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify voice.wav matches script.txt via Whisper.")
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--meta", type=Path, default=None, help="Optional voice_lines_meta.json for per-character line ASR.")
    parser.add_argument("--model", default="base.en")
    parser.add_argument("--min-ratio", type=float, default=0.90)
    args = parser.parse_args()

    import whisperx

    exp_words = normalize_en(args.script.read_text(encoding="utf-8"))
    audio, sr = sf.read(str(args.audio), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)

    model = whisperx.load_model(
        args.model,
        "cpu",
        compute_type="int8",
        language="en",
        vad_options={"vad_onset": 0.25, "vad_offset": 0.20},
    )

    if args.meta and args.meta.exists():
        meta = json.loads(args.meta.read_text(encoding="utf-8"))
        heard_words_all: list[str] = []
        for row in meta.get("lines", []):
            s0 = max(0, int(float(row["start_s"]) * sr))
            s1 = min(len(audio), int(float(row["end_s"]) * sr))
            seg_text = _transcribe_slice(model, audio[s0:s1], sr)
            seg_heard = normalize_en(seg_text)
            seg_exp = normalize_en(str(row["text"]))
            seg_ratio, seg_warn = analyze_mismatches(seg_exp, seg_heard)
            print(f"  [ASR L{row['line']:02d} {row.get('preset','?')}] ratio={seg_ratio:.3f} heard={seg_text!r}")
            for w in seg_warn:
                print(f"    ! {w}")
            heard_words_all.extend(seg_heard)
        heard_words = heard_words_all
    else:
        heard_text = _transcribe_slice(model, audio, sr)
        heard_words = normalize_en(heard_text)

    ratio, warnings = analyze_mismatches(exp_words, heard_words)
    print(f"[ASR_CHECK] match_ratio={ratio:.3f} (min={args.min_ratio:.2f}) expected={len(exp_words)}w heard={len(heard_words)}w")
    for w in warnings[:12]:
        print(f"  ! {w}")
    if ratio < args.min_ratio:
        print(f"[ASR_CHECK FAIL] Expected: {' '.join(exp_words)}", file=sys.stderr)
        print(f"[ASR_CHECK FAIL] Heard   : {' '.join(heard_words)}", file=sys.stderr)
        return 1
    print("[ASR_CHECK PASS] Narration matches script cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
