#!/usr/bin/env python3
"""Multi-voice Kokoro TTS generator + quote parser + WhisperX word aligner for engine_v2 episodes."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

V2_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = V2_ROOT.parent
if str(V2_ROOT) not in sys.path:
    sys.path.insert(0, str(V2_ROOT))

SR = 24000

VOICE_PRESETS: dict[str, dict[str, Any]] = {
    "narrator": {
        "voice": "am_adam",
        "speed": 1.05,
        "semitones": 0.0,
        "eq": "highpass=f=85,treble=g=1.2:f=3400",
        "pre_pause": 0.07,
        "rms": 0.138,
    },
    "narrator_hook": {
        "voice": "am_adam",
        "speed": 1.08,
        "semitones": 0.0,
        "eq": "highpass=f=85,treble=g=1.5:f=3200",
        "pre_pause": 0.0,
        "rms": 0.142,
    },
    "rival_gruff": {
        "voice": "am_onyx",
        "speed": 0.99,
        "semitones": -0.9,
        "eq": "highpass=f=85,equalizer=f=190:t=q:w=1.2:g=2.4,aecho=0.8:0.50:18:0.12",
        "pre_pause": 0.13,
        "rms": 0.145,
    },
    "crowd_mock": {
        "voice": "bm_george",
        "speed": 1.02,
        "semitones": -0.6,
        "eq": "highpass=f=80,equalizer=f=240:t=q:w=1.2:g=2.4,aecho=0.8:0.65:20:0.16",
        "pre_pause": 0.12,
        "rms": 0.145,
    },
    "boss_panicked": {
        "voice": "am_fenrir",
        "speed": 1.11,
        "semitones": 1.6,
        "eq": "highpass=f=130,equalizer=f=2600:t=q:w=1.1:g=3.5,aecho=0.8:0.70:24|42:0.22|0.11",
        "pre_pause": 0.14,
        "rms": 0.145,
    },
    "hero_calm": {
        "voice": "am_adam",
        "speed": 0.99,
        "semitones": -0.5,
        "eq": "highpass=f=85,equalizer=f=320:t=q:w=1.1:g=2.2",
        "pre_pause": 0.12,
        "rms": 0.143,
    },
    "mocking_laugh": {
        "voice": "am_onyx",
        "speed": 1.04,
        "semitones": -0.7,
        "eq": "highpass=f=85,equalizer=f=220:t=q:w=1.2:g=2.8,equalizer=f=1800:t=q:w=1.2:g=1.8,aecho=0.8:0.55:22:0.15",
        "pre_pause": 0.13,
        "rms": 0.146,
    },
    "arrogant_boss": {
        "voice": "am_onyx",
        "speed": 0.97,
        "semitones": -1.2,
        "eq": "highpass=f=80,equalizer=f=180:t=q:w=1.1:g=3.0,aecho=0.8:0.50:18:0.12",
        "pre_pause": 0.12,
        "rms": 0.146,
    },
    "panicked_foil": {
        "voice": "am_fenrir",
        "speed": 1.12,
        "semitones": 1.6,
        "eq": "highpass=f=130,equalizer=f=2600:t=q:w=1.1:g=3.6,aecho=0.8:0.70:24|42:0.22|0.11",
        "pre_pause": 0.14,
        "rms": 0.146,
    },
    "calm_hero": {
        "voice": "am_adam",
        "speed": 0.95,
        "semitones": -1.1,
        "eq": "highpass=f=85,equalizer=f=240:t=q:w=1.1:g=2.8,lowpass=f=4600",
        "pre_pause": 0.12,
        "rms": 0.144,
    },
}

DEFAULT_IPA_OVERRIDES = {
    "bromine": "[bromine](/bɹˈOmˌin/)",
    "Dow": "[Dow](/dˈW/)",
    "record": "[record](/ɹˈɛkəɹd/)",
    "envoy": "[envoy](/ˈɛnvˌY/)",
    "hoarded": "[hoarded](/hˈɔɹdᵻd/)",
    "monopoly": "[monopoly](/mənˈɑpəli/)",
}

TAG_RE = re.compile(r"^\s*\[voice:([a-z_]+)\]\s*", re.IGNORECASE)
QUOTED_LINE_RE = re.compile(r'^[\s"\u201c].*["\u201d][.!?,]*\s*$')
LEADING_QUOTE_SPLIT_RE = re.compile(r'^(\s*["\u201c][^"\u201d]+["\u201d][.!?]*)\s+(.+)$')
QUOTE_CYCLE = ("rival_gruff", "crowd_mock", "boss_panicked", "hero_calm")


def _build_subseg(text: str, preset: str, pre_pause: float) -> dict[str, Any]:
    cfg = dict(VOICE_PRESETS[preset])
    return {
        "text": text,
        "preset": preset,
        "voice": cfg["voice"],
        "speed": float(cfg["speed"]),
        "semitones": float(cfg["semitones"]),
        "eq": str(cfg["eq"]),
        "pre_pause": pre_pause,
        "rms": float(cfg["rms"]),
    }


def parse_script_lines(
    script_text: str,
    voice_map: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Parse script lines into narrator vs quoted character presets with optional [voice:<preset>] tags or voice_map."""
    raw_lines = [ln.strip() for ln in script_text.splitlines() if ln.strip()]
    parsed: list[dict[str, Any]] = []
    quote_idx = 0

    for idx, line in enumerate(raw_lines, start=1):
        preset = None
        if voice_map and str(idx) in voice_map:
            cand = str(voice_map[str(idx)]).lower()
            if cand in VOICE_PRESETS:
                preset = cand

        m = TAG_RE.match(line)
        clean_line = line
        if m:
            tag_val = m.group(1).lower()
            if tag_val in VOICE_PRESETS:
                preset = tag_val
            clean_line = TAG_RE.sub("", line).strip()

        is_full_quote = bool(QUOTED_LINE_RE.match(clean_line))
        split_m = LEADING_QUOTE_SPLIT_RE.match(clean_line) if not is_full_quote else None
        is_quote = is_full_quote or (split_m is not None)

        if preset is None:
            if idx == 1:
                preset = "narrator_hook"
            elif is_quote:
                quote_txt = split_m.group(1) if split_m else clean_line
                if "?" in quote_txt and quote_idx > 0:
                    preset = "boss_panicked"
                else:
                    preset = QUOTE_CYCLE[quote_idx % len(QUOTE_CYCLE)]
                quote_idx += 1
            else:
                preset = "narrator"
        elif is_quote:
            quote_idx += 1

        cfg = dict(VOICE_PRESETS[preset])
        pre_pause = 0.0 if idx == 1 else float(cfg["pre_pause"])

        if split_m is not None:
            quote_part = split_m.group(1).strip()
            tail_part = split_m.group(2).strip()
            subsegments = [
                _build_subseg(quote_part, preset, pre_pause),
                _build_subseg(tail_part, "narrator", 0.06),
            ]
        else:
            subsegments = [_build_subseg(clean_line, preset, pre_pause)]

        parsed.append(
            {
                "line": idx,
                "text": clean_line,
                "is_quote": is_quote,
                "preset": preset,
                "voice": cfg["voice"],
                "speed": float(cfg["speed"]),
                "semitones": float(cfg["semitones"]),
                "eq": str(cfg["eq"]),
                "pre_pause": pre_pause,
                "rms": float(cfg["rms"]),
                "subsegments": subsegments,
            }
        )
    return parsed


def apply_phonemes(line: str, overrides: dict[str, str] | None = None) -> str:
    table = dict(DEFAULT_IPA_OVERRIDES)
    if overrides:
        table.update(overrides)
    out = line
    for word, sub in table.items():
        out = re.sub(rf"\b{re.escape(word)}\b", sub, out)
    return out


def shape_character_clip(arr: np.ndarray, semitones: float, eq_filter: str) -> np.ndarray:
    if abs(semitones) < 0.05 and not eq_filter:
        return arr
    with tempfile.TemporaryDirectory() as td:
        in_wav = Path(td) / "in.wav"
        out_wav = Path(td) / "out.wav"
        sf.write(str(in_wav), arr, SR, subtype="PCM_16")
        ratio = 2.0 ** (semitones / 12.0)
        filters: list[str] = []
        if abs(semitones) >= 0.05:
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


def trim_clip(arr: np.ndarray, pad_sec: float = 0.025, threshold: float = 0.005) -> np.ndarray:
    active = np.where(np.abs(arr) > threshold)[0]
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


def _enable_local_hf_cache_offline() -> dict[str, str]:
    """Use cached HuggingFace models directly without flaky DNS checks when present locally."""
    env = dict(os.environ)
    env.setdefault("PYTHONUNBUFFERED", "1")
    hf_hub = Path.home() / ".cache" / "huggingface" / "hub"
    if (hf_hub / "models--hexgrad--Kokoro-82M").exists():
        env.setdefault("HF_HUB_OFFLINE", "1")
        env.setdefault("TRANSFORMERS_OFFLINE", "1")
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    return env


def _align_lines_per_segment(
    line_segments: list[tuple[dict[str, Any], np.ndarray]],
    total_dur_s: float,
    fps: int = 30,
) -> dict[str, Any]:
    """Run WhisperX forced wav2vec2 alignment per-line cleanly so multi-voice speaker changes never drop words."""
    import torch
    import whisperx

    device = "cuda" if torch.cuda.is_available() else "cpu"
    align_model, metadata = whisperx.load_align_model(language_code="en", device=device)

    all_words: list[dict[str, Any]] = []
    pad_s = 0.35
    pad_16k = np.zeros(int(16000 * pad_s), dtype=np.float32)

    for row, arr_24k in line_segments:
        raw_text = str(row["text"]).strip()
        tokens = [t for t in raw_text.split() if t]
        if not tokens:
            continue
        start_s = float(row["start_s"])
        end_s = float(row["end_s"])
        line_dur = max(0.08, end_s - start_s)

        n_16k = max(1, int(round(len(arr_24k) * 16000.0 / float(SR))))
        arr_16k = np.interp(np.linspace(0, len(arr_24k) - 1, n_16k), np.arange(len(arr_24k)), arr_24k).astype(np.float32)
        padded = np.concatenate([pad_16k, arr_16k, pad_16k])

        aligned = whisperx.align(
            [{"text": raw_text, "start": pad_s, "end": pad_s + line_dur}],
            align_model,
            metadata,
            padded,
            device,
            return_char_alignments=False,
        )
        raw_words: list[dict[str, Any]] = aligned.get("word_segments") or []
        if not raw_words:
            for seg in aligned.get("segments", []):
                raw_words.extend(seg.get("words", []))

        # Map aligned local timestamps back onto stitched voice.wav coordinates & reconcile count cleanly
        for idx, tok in enumerate(tokens):
            if idx < len(raw_words) and raw_words[idx].get("start") is not None and raw_words[idx].get("end") is not None:
                ws = start_s + max(0.0, float(raw_words[idx]["start"]) - pad_s)
                we = start_s + min(line_dur, max(float(raw_words[idx]["end"]) - pad_s, (float(raw_words[idx]["start"]) - pad_s) + 0.05))
            else:
                step = line_dur / max(1, len(tokens))
                ws = start_s + idx * step
                we = start_s + (idx + 0.9) * step

            ws = max(start_s, min(end_s - 0.04, ws))
            we = max(ws + 0.04, min(end_s, we))
            if all_words and ws < all_words[-1]["end"]:
                ws = max(ws, all_words[-1]["start"])
                we = max(ws + 0.04, we)
            sf_idx = max(0, round(ws * fps))
            ef_idx = max(sf_idx + 1, round(we * fps))
            all_words.append(
                {
                    "word": tok,
                    "start": round(ws, 3),
                    "end": round(we, 3),
                    "startFrame": int(sf_idx),
                    "endFrame": int(ef_idx),
                }
            )

    return {
        "fps": fps,
        "durationSeconds": round(total_dur_s, 3),
        "durationInFrames": int(round(total_dur_s * fps + 0.499)),
        "words": all_words,
    }


def synthesize_episode_voice(
    slug: str,
    script_path: Path,
    out_audio_dir: Path,
    ipa_overrides: dict[str, str] | None = None,
    voice_map: dict[str, str] | None = None,
    run_align: bool = True,
    run_asr: bool = True,
    tail_pad_max_sec: float = 0.022,
) -> dict[str, Any]:
    child_env = _enable_local_hf_cache_offline()
    from kokoro import KPipeline

    raw_text = script_path.read_text(encoding="utf-8")
    specs = parse_script_lines(raw_text, voice_map=voice_map)
    if not specs:
        raise ValueError(f"Empty script: {script_path}")

    out_audio_dir.mkdir(parents=True, exist_ok=True)
    clean_script_path = out_audio_dir / "clean_script.txt"
    clean_script_path.write_text("\n".join(s["text"] for s in specs) + "\n", encoding="utf-8")

    print(f"[MULTI-TTS:{slug}] Loading Kokoro KPipeline (lang_code=a) for {len(specs)} lines...")
    pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")

    chunks: list[np.ndarray] = []
    meta_rows: list[dict[str, Any]] = []
    line_segments: list[tuple[dict[str, Any], np.ndarray]] = []
    cursor_samples = 0

    for row in specs:
        sub_metas: list[dict[str, Any]] = []
        line_start_s: float | None = None
        line_end_s: float = 0.0
        for sub in row["subsegments"]:
            phon_line = apply_phonemes(sub["text"], ipa_overrides)
            parts: list[np.ndarray] = []
            for _gs, _ps, audio in pipeline(phon_line, voice=sub["voice"], speed=sub["speed"]):
                if audio is not None:
                    parts.append(np.asarray(audio, dtype=np.float32).squeeze())
            if not parts:
                raise RuntimeError(f"Kokoro returned empty audio on line {row['line']}: {sub['text']}")

            raw_seg = trim_clip(np.concatenate(parts), pad_sec=0.025)
            shaped = shape_character_clip(raw_seg, sub["semitones"], sub["eq"])
            shaped = rms_norm(trim_clip(shaped, pad_sec=0.02), target_rms=sub["rms"])

            fade_n = min(len(shaped) // 4, int(0.005 * SR))
            if fade_n > 0:
                shaped[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
                shaped[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)

            gap_sec = sub["pre_pause"]
            if gap_sec > 0:
                gap_n = int(round(gap_sec * SR))
                chunks.append(np.zeros(gap_n, dtype=np.float32))
                cursor_samples += gap_n

            sub_start_s = cursor_samples / float(SR)
            if line_start_s is None:
                line_start_s = sub_start_s
            chunks.append(shaped)
            cursor_samples += len(shaped)
            sub_end_s = cursor_samples / float(SR)
            line_end_s = sub_end_s

            sub_entry = {
                "text": sub["text"],
                "preset": sub["preset"],
                "voice": sub["voice"],
                "speed": sub["speed"],
                "pitch_semitones": sub["semitones"],
                "pre_pause_s": gap_sec,
                "start_s": round(sub_start_s, 4),
                "end_s": round(sub_end_s, 4),
            }
            sub_metas.append(sub_entry)
            line_segments.append((sub_entry, shaped))

        meta_entry = {
            "line": row["line"],
            "preset": row["preset"],
            "voice": row["voice"],
            "speed": row["speed"],
            "pitch_semitones": row["semitones"],
            "pre_pause_s": row["pre_pause"],
            "start_s": round(line_start_s or 0.0, 4),
            "end_s": round(line_end_s, 4),
            "text": row["text"],
            "segments": sub_metas,
        }
        meta_rows.append(meta_entry)

    full_audio = np.concatenate(chunks)
    active_all = np.where(np.abs(full_audio) > 0.004)[0]
    if active_all.size > 0:
        end_trim = min(len(full_audio), int(active_all[-1]) + int(SR * min(0.04, tail_pad_max_sec)))
        full_audio = full_audio[:end_trim]
        final_end = round(len(full_audio) / float(SR), 4)
        meta_rows[-1]["end_s"] = final_end
        if line_segments:
            line_segments[-1][0]["end_s"] = final_end

    total_dur_s = round(len(full_audio) / float(SR), 4)
    voice_wav = out_audio_dir / "voice.wav"
    sf.write(str(voice_wav), full_audio, SR, subtype="PCM_16")

    meta_json = out_audio_dir / "voice_lines_meta.json"
    meta_payload = {
        "slug": slug,
        "sample_rate": SR,
        "duration_s": total_dur_s,
        "lines": meta_rows,
    }
    meta_json.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")

    py_win = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    py_exe = str(py_win if py_win.exists() else sys.executable)
    captions_json = out_audio_dir / "captions.json"

    if run_align:
        caps_payload = _align_lines_per_segment(line_segments, total_dur_s=total_dur_s, fps=30)
        captions_json.write_text(json.dumps(caps_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[ALIGN_V2] Wrote {captions_json} ({len(caps_payload['words'])} words across {len(line_segments)} segments, {total_dur_s:.2f}s)")

    if run_asr:
        subprocess.run(
            [
                py_exe,
                str(V2_ROOT / "scripts" / "asr_check.py"),
                "--audio",
                str(voice_wav),
                "--script",
                str(clean_script_path),
                "--meta",
                str(meta_json),
            ],
            env=child_env,
            check=True,
        )

    return {
        "voice_wav": str(voice_wav),
        "captions_json": str(captions_json) if captions_json.exists() else None,
        "meta_json": str(meta_json),
        "duration_s": meta_payload["duration_s"],
        "lines": len(meta_rows),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize multi-voice episode narration + WhisperX alignment.")
    parser.add_argument("--slug", required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--ipa-json", type=Path, default=None)
    parser.add_argument("--voice-map", type=Path, default=None)
    parser.add_argument("--skip-align", action="store_true")
    parser.add_argument("--skip-asr", action="store_true")
    args = parser.parse_args()

    out_dir = args.out_dir or (V2_ROOT / "episodes" / args.slug / "audio")
    if not out_dir.is_absolute():
        out_dir = (REPO_ROOT / out_dir).resolve()
    script_path = args.script if args.script.is_absolute() else (REPO_ROOT / args.script).resolve()
    ipa = json.loads(args.ipa_json.read_text(encoding="utf-8")) if args.ipa_json else None
    vmap = json.loads(args.voice_map.read_text(encoding="utf-8")) if args.voice_map else None

    res = synthesize_episode_voice(
        slug=args.slug,
        script_path=script_path,
        out_audio_dir=out_dir,
        ipa_overrides=ipa,
        voice_map=vmap,
        run_align=not args.skip_align,
        run_asr=not args.skip_asr,
    )
    print("[GENERATE_EPISODE_AUDIO DONE]", json.dumps(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
