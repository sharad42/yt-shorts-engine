#!/usr/bin/env python3
"""Multi-voice Kokoro TTS generator for ep02_dow_bromine_cartel_v2.

Assigns distinct Kokoro voice presets + pitch/formant/EQ styling to quoted character
dialogue vs authoritative narration, inserts crisp 0.12-0.14s dramatic pre-pauses
before dialogue quotes, and trims trailing silence (<0.03s) for seamless Shorts looping.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro import KPipeline

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT_PATH = REPO_ROOT / "input" / "script.txt"
OUT_WAV = REPO_ROOT / "video-engine" / "public" / "audio" / "voice.wav"
META_JSON = REPO_ROOT / "engine_v2" / "assets" / "audio" / "ep02_dow_bromine_cartel" / "voice_lines_meta.json"

SR = 24000

IPA_OVERRIDES = {
    "bromine": "[bromine](/bɹˈOmˌin/)",
    "Dow": "[Dow](/dˈW/)",
    "record": "[record](/ɹˈɛkəɹd/)",
    "envoy": "[envoy](/ˈɛnvˌY/)",
    "hoarded": "[hoarded](/hˈɔɹdᵻd/)",
    "monopoly": "[monopoly](/mənˈɑpəli/)",
}


def apply_phonemes(line: str) -> str:
    out = line
    for word, sub in IPA_OVERRIDES.items():
        out = re.sub(rf"\b{re.escape(word)}\b", sub, out)
    return out


def shape_character_clip(
    arr: np.ndarray,
    semitones: float,
    eq_filter: str,
) -> np.ndarray:
    """Apply clean FFmpeg pitch/formant shift + character room EQ to 24kHz float32 clip."""
    if abs(semitones) < 0.05 and not eq_filter:
        return arr
    with tempfile.TemporaryDirectory() as td:
        in_wav = Path(td) / "in.wav"
        out_wav = Path(td) / "out.wav"
        sf.write(str(in_wav), arr, SR, subtype="PCM_16")
        ratio = 2.0 ** (semitones / 12.0)
        filters: list[str] = []
        if abs(semitones) >= 0.05:
            # asetrate + atempo changes pitch/formant weight cleanly without altering tempo
            tempo = max(0.5, min(2.0, 1.0 / ratio))
            filters.append(f"asetrate={int(round(SR * ratio))}")
            filters.append(f"aresample={SR}")
            filters.append(f"atempo={tempo:.5f}")
        if eq_filter:
            filters.append(eq_filter)
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(in_wav),
                "-af", ",".join(filters),
                "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )
        shaped, _ = sf.read(str(out_wav), dtype="float32")
        if shaped.ndim > 1:
            shaped = shaped.mean(axis=1)
        return shaped.astype(np.float32)


def trim_clip(arr: np.ndarray, pad_sec: float = 0.03) -> np.ndarray:
    active = np.where(np.abs(arr) > 0.005)[0]
    if active.size == 0:
        return arr
    pad = int(SR * pad_sec)
    lo = max(0, int(active[0]) - pad)
    hi = min(arr.size, int(active[-1]) + pad)
    return arr[lo:hi]


def rms_norm(arr: np.ndarray, target_rms: float = 0.14) -> np.ndarray:
    rms = float(np.sqrt(np.mean(arr ** 2))) if arr.size else 0.0
    if rms <= 1e-6:
        return arr
    scaled = arr * (target_rms / rms)
    peak = float(np.max(np.abs(scaled)))
    if peak > 0.92:
        scaled *= 0.92 / peak
    return scaled.astype(np.float32)


def main() -> int:
    lines = [ln.strip() for ln in SCRIPT_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if len(lines) != 18:
        raise RuntimeError(f"Expected 18 lines in {SCRIPT_PATH}, got {len(lines)}")

    # Character dialogue roles mapped cleanly by line number (1-indexed)
    # Line 4: "Stop exporting, or we bury you." -> am_onyx (deep harsh German envoy)
    # Line 6: "He will fold by winter." -> bm_george (condescending Berlin cartel boss)
    # Line 10: "How is he still standing?" -> am_fenrir (sharp panicked chairman)
    role_specs = {
        1: ("narrator_hook", "am_adam", 1.08, 0.0, "highpass=f=85,treble=g=1.5:f=3200", 0.0),
        4: ("german_envoy", "am_onyx", 0.98, -1.4, "highpass=f=75,equalizer=f=180:t=q:w=1.2:g=3.2,aecho=0.8:0.65:16|32:0.20|0.10", 0.13),
        6: ("cartel_boss", "bm_george", 1.02, -0.6, "highpass=f=80,equalizer=f=240:t=q:w=1.2:g=2.4,aecho=0.8:0.65:20:0.16", 0.12),
        10: ("panicked_chairman", "am_fenrir", 1.11, 1.6, "highpass=f=130,equalizer=f=2600:t=q:w=1.1:g=3.5,aecho=0.8:0.70:24|42:0.22|0.11", 0.14),
    }

    print("[MULTI-TTS] Loading Kokoro KPipeline (lang_code=a)...")
    pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")

    chunks: list[np.ndarray] = []
    meta_rows: list[dict] = []
    cursor_samples = 0

    for idx, line in enumerate(lines, start=1):
        role, voice, speed, pitch_st, eq_flt, pre_pause = role_specs.get(
            idx,
            ("narrator", "am_adam", 1.05, 0.0, "highpass=f=85,treble=g=1.2:f=3400", 0.07),
        )
        phon_line = apply_phonemes(line)
        parts: list[np.ndarray] = []
        for _gs, _ps, audio in pipeline(phon_line, voice=voice, speed=speed):
            if audio is not None:
                parts.append(np.asarray(audio, dtype=np.float32).squeeze())
        if not parts:
            raise RuntimeError(f"Kokoro returned empty audio on line {idx}: {line}")

        raw_line = np.concatenate(parts)
        raw_line = trim_clip(raw_line, pad_sec=0.025)
        shaped = shape_character_clip(raw_line, pitch_st, eq_flt)
        shaped = rms_norm(trim_clip(shaped, pad_sec=0.02), target_rms=0.145 if role != "narrator" else 0.138)

        # Apply tiny click-free ramp (5ms) on line boundaries
        fade_n = min(len(shaped) // 4, int(0.005 * SR))
        if fade_n > 0:
            shaped[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
            shaped[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)

        gap_sec = 0.0 if idx == 1 else pre_pause
        if gap_sec > 0:
            gap_n = int(round(gap_sec * SR))
            chunks.append(np.zeros(gap_n, dtype=np.float32))
            cursor_samples += gap_n

        start_s = cursor_samples / float(SR)
        chunks.append(shaped)
        cursor_samples += len(shaped)
        end_s = cursor_samples / float(SR)

        meta_rows.append(
            {
                "line": idx,
                "role": role,
                "voice": voice,
                "speed": speed,
                "pitch_semitones": pitch_st,
                "pre_pause_s": gap_sec,
                "start_s": round(start_s, 4),
                "end_s": round(end_s, 4),
                "text": line,
            }
        )
        print(
            f"  L{idx:02d} [{role:18s} | {voice:9s} | {pitch_st:+.1f}st] "
            f"{start_s:6.3f}s -> {end_s:6.3f}s  {line[:48]}"
        )

    full_audio = np.concatenate(chunks)
    # Strictly trim final word trailing dead silence (<0.025s) for seamless loop into Line 1
    active_all = np.where(np.abs(full_audio) > 0.004)[0]
    if active_all.size > 0:
        end_trim = min(len(full_audio), int(active_all[-1]) + int(SR * 0.022))
        full_audio = full_audio[:end_trim]
        meta_rows[-1]["end_s"] = round(len(full_audio) / float(SR), 4)

    OUT_WAV.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(OUT_WAV), full_audio, SR, subtype="PCM_16")
    META_JSON.parent.mkdir(parents=True, exist_ok=True)
    META_JSON.write_text(
        json.dumps(
            {
                "sample_rate": SR,
                "duration_s": round(len(full_audio) / float(SR), 4),
                "lines": meta_rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[MULTI-TTS DONE] Wrote {OUT_WAV} ({len(full_audio)/SR:.3f}s, {SR} Hz)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
