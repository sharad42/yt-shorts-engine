#!/usr/bin/env python3
"""Synthesize narration audio from input script using Kokoro TTS (free, local) or ElevenLabs."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import requests
import soundfile as sf
from dotenv import load_dotenv


def generate_kokoro(text: str, out_path: Path, voice: str, speed: float) -> None:
    """Synthesize speech locally using Kokoro-82M."""
    from kokoro import KPipeline

    print(f"[TTS] Initializing Kokoro pipeline (voice={voice}, speed={speed})...")
    pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")

    chunks: list[np.ndarray] = []
    sample_rate = 24000
    silence_gap = np.zeros(int(sample_rate * 0.08), dtype=np.float32)

    for _gs, _ps, audio in pipeline(text, voice=voice, speed=speed, split_pattern=r"\n+"):
        if audio is None:
            continue
        arr = np.asarray(audio, dtype=np.float32).squeeze()
        if arr.size > 0:
            # Trim excess leading/trailing silence so Shorts pacing stays snappy
            active = np.where(np.abs(arr) > 0.005)[0]
            if active.size > 0:
                pad = int(sample_rate * 0.04)
                lo = max(0, int(active[0]) - pad)
                hi = min(arr.size, int(active[-1]) + pad)
                arr = arr[lo:hi]
            if chunks:
                chunks.append(silence_gap)
            chunks.append(arr)

    if not chunks:
        raise RuntimeError("Kokoro produced zero audio samples from the input script.")

    full_audio = np.concatenate(chunks)
    # Tighten trailing silence (<0.03s) for crisp YouTube Shorts loop
    active_all = np.where(np.abs(full_audio) > 0.005)[0]
    if active_all.size > 0:
        end_trim = min(len(full_audio), int(active_all[-1]) + int(sample_rate * 0.025))
        full_audio = full_audio[:end_trim]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), full_audio, sample_rate, subtype="PCM_16")
    duration = len(full_audio) / sample_rate
    print(f"[TTS] Wrote {out_path} ({duration:.2f}s, {sample_rate} Hz)")


def generate_elevenlabs(text: str, out_path: Path, speed: float) -> None:
    """Synthesize speech via ElevenLabs REST API and convert to 24kHz WAV."""
    load_dotenv()
    api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    voice_id = os.getenv("ELEVENLABS_VOICE_ID", "").strip()

    if not api_key or not voice_id:
        raise RuntimeError(
            "ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID must be set in .env to use --engine elevenlabs."
        )

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.45,
            "similarity_boost": 0.78,
            "style": 0.35,
            "use_speaker_boost": True,
        },
    }

    print(f"[TTS] Requesting narration from ElevenLabs (voice_id={voice_id})...")
    resp = requests.post(url, json=payload, headers=headers, timeout=120)
    if resp.status_code != 200:
        raise RuntimeError(f"ElevenLabs API error {resp.status_code}: {resp.text[:300]}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp.write(resp.content)
        tmp_mp3 = Path(tmp.name)

    try:
        cmd = ["ffmpeg", "-y", "-i", str(tmp_mp3)]
        if abs(speed - 1.0) > 0.01:
            clamped = max(0.5, min(2.0, speed))
            cmd.extend(["-filter:a", f"atempo={clamped:.3f}"])
        cmd.extend(["-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(out_path)])
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    finally:
        tmp_mp3.unlink(missing_ok=True)

    print(f"[TTS] Wrote {out_path} via ElevenLabs")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate narration WAV from script text.")
    parser.add_argument("--script", type=Path, default=Path("input/script.txt"), help="Input script text file.")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("video-engine/public/audio/voice.wav"),
        help="Output WAV path.",
    )
    parser.add_argument(
        "--engine",
        choices=["kokoro", "elevenlabs"],
        default="kokoro",
        help="TTS engine (default: kokoro).",
    )
    parser.add_argument("--voice", default="am_adam", help="Kokoro voice ID (default: am_adam).")
    parser.add_argument("--speed", type=float, default=1.07, help="Narration speed multiplier (default: 1.07).")
    args = parser.parse_args()

    if not args.script.exists():
        print(f"[ERROR] Script file not found: {args.script}", file=sys.stderr)
        return 1

    text = args.script.read_text(encoding="utf-8").strip()
    if not text:
        print(f"[ERROR] Script file is empty: {args.script}", file=sys.stderr)
        return 1

    if args.engine == "kokoro":
        generate_kokoro(text, args.out, voice=args.voice, speed=args.speed)
    else:
        generate_elevenlabs(text, args.out, speed=args.speed)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
