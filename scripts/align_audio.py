#!/usr/bin/env python3
"""Run WhisperX forced-alignment on voice.wav and write frame-accurate captions.json."""

from __future__ import annotations

import argparse
import difflib
import json
import math
import os
import re
import sys
import wave
from pathlib import Path
from typing import Any

# Ensure compatibility with PyTorch 2.6+ weights_only default for whisperx/pyannote checkpoints
os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")


def get_wav_duration(wav_path: Path) -> float:
    """Return exact duration in seconds of a WAV file."""
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate)


def _is_valid_num(val: Any) -> bool:
    return isinstance(val, (int, float)) and not math.isnan(float(val)) and not math.isinf(float(val))


def normalize_word_segments(
    raw_words: list[dict[str, Any]],
    duration_seconds: float,
    fps: int = 30,
) -> list[dict[str, Any]]:
    """Interpolate any missing timestamps and compute valid startFrame < endFrame."""
    cleaned = [w for w in raw_words if str(w.get("word", "")).strip()]
    n = len(cleaned)
    if n == 0:
        raise ValueError("WhisperX returned zero word segments.")

    starts: list[float | None] = [
        float(w["start"]) if _is_valid_num(w.get("start")) else None for w in cleaned
    ]
    ends: list[float | None] = [
        float(w["end"]) if _is_valid_num(w.get("end")) else None for w in cleaned
    ]

    # Fill missing start/end timestamps smoothly from nearest valid neighbors
    i = 0
    while i < n:
        if starts[i] is not None and ends[i] is not None:
            i += 1
            continue

        gap_start = i
        while i < n and (starts[i] is None or ends[i] is None):
            i += 1
        gap_end = i  # exclusive

        prev_end = 0.0
        if gap_start > 0:
            prev_end = ends[gap_start - 1] if ends[gap_start - 1] is not None else (starts[gap_start - 1] or 0.0)

        next_start = duration_seconds
        if gap_end < n:
            next_start = starts[gap_end] if starts[gap_end] is not None else (ends[gap_end] or duration_seconds)

        if next_start <= prev_end:
            next_start = min(duration_seconds, prev_end + 0.15 * (gap_end - gap_start))

        count = gap_end - gap_start
        step = (next_start - prev_end) / max(1, count)
        for k in range(count):
            idx = gap_start + k
            s = prev_end + k * step
            e = prev_end + (k + 0.9) * step
            starts[idx] = s if starts[idx] is None else starts[idx]
            ends[idx] = e if ends[idx] is None else ends[idx]

    normalized: list[dict[str, Any]] = []
    max_frame = max(1, math.ceil(duration_seconds * fps))

    for idx, w in enumerate(cleaned):
        word_text = str(w["word"]).strip()
        s = max(0.0, min(duration_seconds, float(starts[idx])))  # type: ignore[arg-type]
        e = max(s + 0.04, min(duration_seconds, float(ends[idx])))  # type: ignore[arg-type]

        start_frame = max(0, min(max_frame - 1, round(s * fps)))
        end_frame = max(start_frame + 1, min(max_frame, round(e * fps)))

        # Avoid frame inversion if previous word ended after this word's start
        if normalized and start_frame < normalized[-1]["startFrame"]:
            start_frame = normalized[-1]["startFrame"]
            end_frame = max(start_frame + 1, end_frame)

        normalized.append(
            {
                "word": word_text,
                "start": round(s, 3),
                "end": round(e, 3),
                "startFrame": int(start_frame),
                "endFrame": int(end_frame),
            }
        )

    return normalized


def _norm_token(tok: str) -> str:
    return re.sub(r"[^a-z0-9]", "", tok.lower())


def reconcile_with_script(
    words: list[dict[str, Any]],
    script_text: str,
    fps: int,
) -> list[dict[str, Any]]:
    """Snap ASR-transcribed tokens back to exact ground-truth script spelling while keeping timestamps."""
    script_tokens = [t for t in script_text.split() if t.strip()]
    if not words or not script_tokens:
        return words

    # Expand numbers like "100,000" only if needed? No, WhisperX outputs "100,000" when spoken,
    # whereas script has "one hundred thousand". Only replace tokens when similarity is strong or 1:1/1:N match makes sense.
    # Better: use character-level or phonetic matching per sentence/chunk, or only fix obvious phonetic merges/typos
    asr_norms = [_norm_token(w["word"]) for w in words]
    scr_norms = [_norm_token(t) for t in script_tokens]

    sm = difflib.SequenceMatcher(None, asr_norms, scr_norms, autojunk=False)
    out: list[dict[str, Any]] = []

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for ai, sj in zip(range(i1, i2), range(j1, j2)):
                item = dict(words[ai])
                item["word"] = script_tokens[sj]
                out.append(item)
        elif tag == "replace":
            a_slice = words[i1:i2]
            s_slice = script_tokens[j1:j2]
            a_joined = "".join(asr_norms[i1:i2])
            s_joined = "".join(scr_norms[j1:j2])
            ratio = difflib.SequenceMatcher(None, a_joined, s_joined).ratio()

            # Preserve digits/formatted numbers like "100,000" if script spelled out words ("one hundred thousand")
            has_digits = any(any(c.isdigit() for c in w["word"]) for w in a_slice)
            if has_digits and ratio < 0.65:
                out.extend(a_slice)
                continue

            if len(a_slice) == len(s_slice):
                for w, st in zip(a_slice, s_slice):
                    item = dict(w)
                    item["word"] = st
                    out.append(item)
            elif ratio >= 0.55 or (len(a_slice) == 1 and len(s_slice) <= 3):
                # Distribute the exact time span across the ground-truth script tokens
                t_start = float(a_slice[0]["start"])
                t_end = float(a_slice[-1]["end"])
                span = max(0.08, t_end - t_start)
                weights = [max(1, len(_norm_token(st))) for st in s_slice]
                total_w = float(sum(weights))
                cursor = t_start
                for idx, (st, wt) in enumerate(zip(s_slice, weights)):
                    dur = span * (wt / total_w)
                    w_end = t_end if idx == len(s_slice) - 1 else cursor + dur
                    sf = round(cursor * fps)
                    ef = max(sf + 1, round(w_end * fps))
                    out.append(
                        {
                            "word": st,
                            "start": round(cursor, 3),
                            "end": round(w_end, 3),
                            "startFrame": int(sf),
                            "endFrame": int(ef),
                        }
                    )
                    cursor = w_end
            else:
                out.extend(a_slice)
        elif tag == "delete":
            out.extend(words[i1:i2])
        # "insert": skip extra unaligned words if WhisperX didn't hear them

    return out


def align_audio(
    audio_path: Path,
    out_path: Path,
    model_name: str = "base.en",
    fps: int = 30,
    script_path: Path | None = None,
) -> dict[str, Any]:
    """Transcribe and align audio using WhisperX, returning normalized captions dict."""
    import torch
    import whisperx

    device = "cuda" if torch.cuda.is_available() else "cpu"
    compute_type = "float16" if device == "cuda" else "int8"

    print(f"[ALIGN] Running WhisperX (model={model_name}, device={device}, compute_type={compute_type})...")
    audio = whisperx.load_audio(str(audio_path))
    model = whisperx.load_model(model_name, device, compute_type=compute_type, language="en")
    result = model.transcribe(audio, batch_size=8 if device == "cuda" else 4)

    align_model, metadata = whisperx.load_align_model(language_code="en", device=device)
    aligned = whisperx.align(
        result["segments"],
        align_model,
        metadata,
        audio,
        device,
        return_char_alignments=False,
    )

    raw_words: list[dict[str, Any]] = []
    if "word_segments" in aligned and aligned["word_segments"]:
        raw_words = aligned["word_segments"]
    else:
        for seg in aligned.get("segments", []):
            raw_words.extend(seg.get("words", []))

    duration_seconds = get_wav_duration(audio_path)
    duration_in_frames = math.ceil(duration_seconds * fps)
    words = normalize_word_segments(raw_words, duration_seconds=duration_seconds, fps=fps)

    if script_path and script_path.exists():
        script_text = script_path.read_text(encoding="utf-8").strip()
        if script_text:
            words = reconcile_with_script(words, script_text, fps=fps)

    payload = {
        "fps": fps,
        "durationSeconds": round(duration_seconds, 3),
        "durationInFrames": int(duration_in_frames),
        "words": words,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[ALIGN] Wrote {out_path} ({len(words)} words, {duration_seconds:.2f}s, {duration_in_frames} frames)")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Align voice.wav with WhisperX to produce captions.json.")
    parser.add_argument(
        "--audio",
        type=Path,
        default=Path("video-engine/public/audio/voice.wav"),
        help="Input WAV file path.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("video-engine/public/audio/captions.json"),
        help="Output captions.json path.",
    )
    parser.add_argument("--model", default="base.en", help="WhisperX model name (default: base.en).")
    parser.add_argument("--fps", type=int, default=30, help="Target video FPS (default: 30).")
    parser.add_argument("--script", type=Path, default=None, help="Optional script.txt for spelling reconciliation.")
    args = parser.parse_args()

    if not args.audio.exists():
        print(f"[ERROR] Audio file not found: {args.audio}", file=sys.stderr)
        return 1

    align_audio(args.audio, args.out, model_name=args.model, fps=args.fps, script_path=args.script)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
