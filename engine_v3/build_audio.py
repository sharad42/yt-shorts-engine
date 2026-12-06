#!/usr/bin/env python3
"""Build Engine v3 audio spine: ElevenLabs eleven_v4 (locked by character_id + SHA-256 cache), WhisperX, 4-act score, and SFX."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from scipy import signal

os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")
if (Path.home() / ".cache" / "huggingface" / "hub" / "models--Systran--faster-whisper-base.en").exists():
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from engine_v3.config import (  # noqa: E402
    ACT3_DROPOUT_MAX_S,
    ACT3_DROPOUT_MIN_S,
    ACT3_DROPOUT_S,
    ASR_BORDERLINE_MARGIN,
    ASR_CANDIDATE_FLOOR_LONG,
    ASR_CANDIDATE_FLOOR_MEDIUM,
    ASR_CANDIDATE_FLOOR_SHORT,
    DEFAULT_CAST_VOICES,
    ELEVENLABS_DEFAULT_MODEL,
    ELEVENLABS_FALLBACK_MODEL,
    FPS,
    MASTER_SR,
    MAX_POST_SPEECH_TAIL_S,
    MIN_ASR_MATCH_RATIO,
    REPO_ROOT,
    VOICE_PAD_HEAD_S,
    VOICE_PAD_TAIL_S,
    VOICE_SR,
    get_episode_paths,
    get_secret,
)

# --- Text Cleaning & Pronunciation Normalization ---
_BRACKET_TAG_RE = re.compile(r"\[[^\]]+\]")
_ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
).split()
_TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()

HOMOGRAPH_WATCHLIST = {
    "record", "lead", "tear", "wind", "live", "bow", "close", "present",
    "project", "export", "import", "contract", "produce", "read", "refuse", "object",
}

# Apostrophe-bearing contractions resolved BEFORE stripping apostrophes so words like
# "its", "were", "ill", and "hell" are never collided with "it's", "we're", "I'll", "he'll".
APOSTROPHE_CONTRACTIONS: dict[str, list[str]] = {
    "can't": ["cannot"],
    "won't": ["will", "not"],
    "don't": ["do", "not"],
    "didn't": ["did", "not"],
    "doesn't": ["does", "not"],
    "isn't": ["is", "not"],
    "aren't": ["are", "not"],
    "wasn't": ["was", "not"],
    "weren't": ["were", "not"],
    "haven't": ["have", "not"],
    "hasn't": ["has", "not"],
    "hadn't": ["had", "not"],
    "wouldn't": ["would", "not"],
    "couldn't": ["could", "not"],
    "shouldn't": ["should", "not"],
    "mustn't": ["must", "not"],
    "he's": ["he", "is"],
    "she's": ["she", "is"],
    "it's": ["it", "is"],
    "that's": ["that", "is"],
    "they're": ["they", "are"],
    "you're": ["you", "are"],
    "we're": ["we", "are"],
    "i'll": ["i", "will"],
    "he'll": ["he", "will"],
    "she'll": ["she", "will"],
    "they'll": ["they", "will"],
    "we'll": ["we", "will"],
    "you'll": ["you", "will"],
    "i'm": ["i", "am"],
    "i've": ["i", "have"],
    "we've": ["we", "have"],
    "they've": ["they", "have"],
    "you've": ["you", "have"],
}

# Fallback expansions ONLY for apostrophe-stripped tokens that do NOT collide with
# legitimate English words (excludes "its", "were", "ill", "hell", "hes", "shes", etc.).
UNAMBIGUOUS_CONTRACTIONS: dict[str, list[str]] = {
    "cant": ["cannot"],
    "wont": ["will", "not"],
    "dont": ["do", "not"],
    "didnt": ["did", "not"],
    "doesnt": ["does", "not"],
    "isnt": ["is", "not"],
    "arent": ["are", "not"],
    "wasnt": ["was", "not"],
    "werent": ["were", "not"],
    "havent": ["have", "not"],
    "hasnt": ["has", "not"],
    "hadnt": ["had", "not"],
    "wouldnt": ["would", "not"],
    "couldnt": ["could", "not"],
    "shouldnt": ["should", "not"],
    "mustnt": ["must", "not"],
    "thats": ["that", "is"],
    "theyre": ["they", "are"],
    "youre": ["you", "are"],
    "theyll": ["they", "will"],
}

# Backward-compatible export alias.
CONTRACTIONS = UNAMBIGUOUS_CONTRACTIONS

BOUNDARY_NONLEXICAL_VOCALS: set[str] = {
    "ha", "haha", "hahaha", "uh", "um", "oh", "ah", "heh", "hm", "hmm",
}

HOMOPHONE_PAIRS: set[frozenset[str]] = {
    frozenset(("hour", "our")),
    frozenset(("hours", "ours")),
    frozenset(("write", "right")),
    frozenset(("right", "rite")),
    frozenset(("there", "their")),
    frozenset(("there", "theyre")),
    frozenset(("their", "theyre")),
    frozenset(("your", "youre")),
    frozenset(("hear", "here")),
    frozenset(("wait", "weight")),
    frozenset(("sale", "sail")),
    frozenset(("steal", "steel")),
    frozenset(("one", "won")),
    frozenset(("two", "too")),
    frozenset(("to", "too")),
    frozenset(("no", "know")),
    frozenset(("new", "knew")),
    frozenset(("peace", "piece")),
    frozenset(("break", "brake")),
    frozenset(("buy", "by")),
    frozenset(("bye", "buy")),
    frozenset(("for", "four")),
    frozenset(("ate", "eight")),
    frozenset(("flower", "flour")),
    frozenset(("wear", "where")),
}

HARMLESS_UNIT_INFLECTIONS: set[frozenset[str]] = {
    frozenset(("dollar", "dollars")),
    frozenset(("cent", "cents")),
    frozenset(("percent", "percents")),
    frozenset(("buck", "bucks")),
    frozenset(("hundred", "hundreds")),
    frozenset(("thousand", "thousands")),
    frozenset(("million", "millions")),
}

_NUMBER_WORD_VALUES: dict[str, int] = {
    **{word: idx for idx, word in enumerate(_ONES)},
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
    "thousand": 1000,
    "million": 1_000_000,
}


class VoiceCastIntegrityError(AssertionError):
    """Raised immediately if any character_id resolves to more than one voice_id."""


def strip_emotion_tags(text: str) -> str:
    """Remove bracketed eleven_v4 emotion tags (e.g. [laughing loudly]) and outer quotes cleanly."""
    cleaned = _BRACKET_TAG_RE.sub(" ", str(text or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) >= 2 and cleaned[0] in ('"', "\u201c") and cleaned[-1] in ('"', "\u201d"):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def _prepare_tts_text(row: dict[str, Any], allow_tags: bool) -> str:
    raw = str(row.get("text", "")).strip()
    tag = str(row.get("emotion_tag", "")).strip()
    if tag and not tag.startswith("["):
        tag = f"[{tag}]"
    # Trim outer quotes so ElevenLabs doesn't pause oddly around quotation marks
    core = raw
    if len(core) >= 2 and core[0] in ('"', "\u201c") and core[-1] in ('"', "\u201d"):
        core = core[1:-1].strip()
    if allow_tags and tag and tag.lower() not in core.lower():
        combined = f"{tag} {core}".strip()
    else:
        combined = core
    if not allow_tags:
        return strip_emotion_tags(combined)
    return re.sub(r"\s+", " ", combined).strip()


def _num_words(n: int) -> list[str]:
    if n == 0:
        return ["zero"]
    out: list[str] = []
    if n >= 1_000_000:
        out += _num_words(n // 1_000_000) + ["million"]
        n %= 1_000_000
    if n >= 1000:
        out += _num_words(n // 1000) + ["thousand"]
        n %= 1000
    if n >= 100:
        out += [_ONES[n // 100], "hundred"]
        n %= 100
    if n >= 20:
        out.append(_TENS[n // 10])
        n %= 10
    if n > 0:
        out.append(_ONES[n])
    return out


def normalize_en(text: str) -> list[str]:
    """Normalize quotes, bracketed emotion tags, contractions, currency, clock times, and numbers for ASR checks."""
    cleaned = (
        str(text or "")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2014", " ")
        .replace("\u2013", " ")
        .replace("-", " ")
    )
    cleaned = _BRACKET_TAG_RE.sub(" ", cleaned)
    # Remove thousands commas inside numbers (e.g. 300,000 -> 300000)
    cleaned = re.sub(r"(?<=\d),(?=\d{3}\b)", "", cleaned)
    # Expand clock time like 8:10 -> "8 10"
    cleaned = re.sub(r"\b(\d{1,2}):(\d{2})\b", r"\1 \2", cleaned)
    cleaned = re.sub(r"\$(\d+(?:\.\d+)?)", r"\1 dollars", cleaned)
    cleaned = re.sub(r"(\d+(?:\.\d+)?)[¢c]\b", r"\1 cents", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(\d+(?:\.\d+)?)%", r"\1 percent", cleaned)

    out: list[str] = []
    for raw in cleaned.lower().split():
        # Preserve internal apostrophes for contraction matching before stripping punctuation.
        w_ap = re.sub(r"[^a-z0-9'.]", "", raw).strip("'.")
        if not w_ap:
            continue
        if w_ap in APOSTROPHE_CONTRACTIONS:
            out.extend(APOSTROPHE_CONTRACTIONS[w_ap])
            continue
        w = w_ap.replace("'", "").strip(".")
        if not w:
            continue
        if w in UNAMBIGUOUS_CONTRACTIONS:
            out.extend(UNAMBIGUOUS_CONTRACTIONS[w])
            continue
        if re.fullmatch(r"\d+\.\d+", w):
            left, right = w.split(".", 1)
            out.extend(_num_words(int(left)) if int(left) < 1_000_000_000 else [left])
            out.append("point")
            for ch in right:
                out.append(_ONES[int(ch)])
        elif re.fullmatch(r"0|[1-9]\d{0,8}", w):
            out.extend(_num_words(int(w)))
        elif w == "and" and out and out[-1] == "hundred":
            continue
        else:
            tok = re.sub(r"[^a-z0-9]", "", w)
            if tok:
                out.append(tok)
    return out


# --- Cast Lock & ElevenLabs eleven_v4 Synthesis with SHA-256 Caching ---
def resolve_cast_registry(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Build strict character_id -> single voice_id registry from episode_manifest.json."""
    cast = manifest.get("cast")
    if not isinstance(cast, dict) or not cast:
        raise VoiceCastIntegrityError("episode_manifest.json missing non-empty 'cast' map.")

    registry: dict[str, dict[str, Any]] = {}
    for cid, spec in cast.items():
        if not isinstance(spec, dict):
            raise VoiceCastIntegrityError(f"Cast entry for {cid!r} must be an object.")
        defaults = DEFAULT_CAST_VOICES.get(cid, DEFAULT_CAST_VOICES["narrator"])
        vid = str(spec.get("voice_id") or defaults["voice_id"]).strip()
        if not vid:
            raise VoiceCastIntegrityError(f"Cast entry for {cid!r} has empty voice_id.")
        registry[cid] = {
            "character_id": cid,
            "voice_id": vid,
            "model_id": str(spec.get("model_id") or ELEVENLABS_DEFAULT_MODEL).strip(),
            "stability": float(spec.get("stability", defaults["stability"])),
            "similarity_boost": float(spec.get("similarity_boost", defaults["similarity_boost"])),
        }
    return registry


def assert_voice_cast_lock(
    dialogue_lines: list[dict[str, Any]],
    registry: dict[str, dict[str, Any]],
) -> None:
    """HARD RUNTIME ASSERTION: Fail immediately if any character_id resolves to > 1 voice_id across the script."""
    resolved_by_char: dict[str, set[str]] = {}
    for idx, row in enumerate(dialogue_lines, start=1):
        cid = str(row.get("character_id", "")).strip()
        if not cid or cid not in registry:
            raise VoiceCastIntegrityError(
                f"Line {idx} references unknown character_id={cid!r}; defined cast={sorted(registry.keys())}."
            )
        expected_vid = registry[cid]["voice_id"]
        line_vid = str(row.get("voice_id") or expected_vid).strip()
        resolved_by_char.setdefault(cid, set()).add(line_vid)
        if line_vid != expected_vid:
            raise VoiceCastIntegrityError(
                f"VOICE SWAP BLOCKED on line {idx}: character_id={cid!r} resolved to {line_vid!r}, "
                f"expected locked voice_id={expected_vid!r}."
            )
    bad = {c: sorted(vids) for c, vids in resolved_by_char.items() if len(vids) != 1}
    if bad:
        raise VoiceCastIntegrityError(f"Multiple voice_ids resolved for character_id(s): {bad}")


def _cache_key(character_id: str, voice_id: str, model_id: str, text: str) -> str:
    payload = json.dumps([character_id, voice_id, model_id, text], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _is_model_id_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(tok in msg for tok in ("model_id", "model not found", "invalid_model", "eleven_v4", "does not exist"))


def _shape_highpass_24k(arr: np.ndarray, in_sr: int = VOICE_SR) -> np.ndarray:
    with tempfile.TemporaryDirectory(prefix="v3_hp_") as td:
        in_wav = Path(td) / "in.wav"
        out_wav = Path(td) / "out.wav"
        sf.write(str(in_wav), arr, in_sr, subtype="PCM_16")
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(in_wav),
                "-af", f"highpass=f=80,aresample={VOICE_SR}",
                "-ar", str(VOICE_SR), "-ac", "1", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )
        shaped, _ = sf.read(str(out_wav), dtype="float32")
        if shaped.ndim > 1:
            shaped = shaped.mean(axis=1)
        return shaped.astype(np.float32)


def _compress_internal_pauses_24k(
    arr: np.ndarray,
    sr: int = VOICE_SR,
    min_pause_s: float = 0.14,
    target_pause_s: float = 0.095,
    threshold: float = 0.0085,
) -> np.ndarray:
    """Shorten overly long internal pauses inside a single synthesized line cleanly with micro-crossfades."""
    if arr.size < int(sr * 0.4):
        return arr
    win = max(64, int(0.018 * sr))
    env = np.convolve(np.abs(arr), np.ones(win, dtype=np.float32) / win, mode="same")
    active = np.where(env > threshold)[0]
    if active.size == 0:
        return arr

    # Work only within spoken outer bounds; head/tail padding happens separately later
    lo, hi = int(active[0]), int(active[-1]) + 1
    core = arr[lo:hi]
    core_env = env[lo:hi]
    low = core_env < (threshold * 0.8)

    min_len = int(round(min_pause_s * sr))
    keep_len = int(round(target_pause_s * sr))
    fade_n = min(int(0.005 * sr), max(4, keep_len // 4))

    pieces: list[np.ndarray] = []
    pos = 0
    n = len(core)
    i = 0
    while i < n:
        if not low[i]:
            i += 1
            continue
        j = i
        while j < n and low[j]:
            j += 1
        run_len = j - i
        if run_len > min_len and i > 0 and j < n:
            pieces.append(core[pos:i])
            half_k = keep_len // 2
            gap_l = core[i : i + half_k].copy()
            gap_r = core[j - (keep_len - half_k) : j].copy()
            if fade_n > 0 and len(gap_l) >= fade_n and len(gap_r) >= fade_n:
                gap_l[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
                gap_r[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
            pieces.append(gap_l)
            pieces.append(gap_r)
            pos = j
        i = j
    pieces.append(core[pos:])
    return np.concatenate(pieces).astype(np.float32) if pieces else core.astype(np.float32)


def _apply_atempo_24k(arr: np.ndarray, tempo: float, in_sr: int = VOICE_SR) -> np.ndarray:
    """Apply pitch-preserved ffmpeg atempo speedup/slowdown without touching cached WAV files."""
    if abs(tempo - 1.0) <= 1e-3 or arr.size == 0:
        return arr.astype(np.float32)
    # Chain filters cleanly if tempo ever sits outside single-filter [0.5, 2.0] range
    filters: list[str] = []
    rem = float(tempo)
    while rem > 2.0:
        filters.append("atempo=2.0")
        rem /= 2.0
    while rem < 0.5:
        filters.append("atempo=0.5")
        rem /= 0.5
    filters.append(f"atempo={rem:.4f}")
    af = ",".join(filters) + f",aresample={VOICE_SR}"

    with tempfile.TemporaryDirectory(prefix="v3_tempo_") as td:
        in_wav = Path(td) / "in.wav"
        out_wav = Path(td) / "out.wav"
        sf.write(str(in_wav), arr, in_sr, subtype="PCM_16")
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(in_wav), "-af", af,
                "-ar", str(VOICE_SR), "-ac", "1", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )
        out_arr, _ = sf.read(str(out_wav), dtype="float32")
        if out_arr.ndim > 1:
            out_arr = out_arr.mean(axis=1)
        return out_arr.astype(np.float32)


def _trim_and_pad_safety(
    arr: np.ndarray,
    pad_head_s: float = VOICE_PAD_HEAD_S,
    pad_tail_s: float = VOICE_PAD_TAIL_S,
    threshold: float = 0.006,
) -> np.ndarray:
    """Pad every line onset/offset with >= 30ms buffer so first/last words never clip."""
    pad_head_s = max(0.030, float(pad_head_s))
    pad_tail_s = max(0.030, float(pad_tail_s))
    active = np.where(np.abs(arr) > threshold)[0]
    if active.size == 0:
        return arr

    core_lo = max(0, int(active[0]) - int(0.010 * VOICE_SR))
    core_hi = min(arr.size, int(active[-1]) + int(0.014 * VOICE_SR))
    core = arr[core_lo:core_hi].copy()

    fade_n = min(len(core) // 6, int(0.004 * VOICE_SR))
    if fade_n > 0:
        core[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
        core[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)

    head_pad = np.zeros(int(round(pad_head_s * VOICE_SR)), dtype=np.float32)
    tail_pad = np.zeros(int(round(pad_tail_s * VOICE_SR)), dtype=np.float32)
    return np.concatenate([head_pad, core, tail_pad]).astype(np.float32)


def _rms_norm(arr: np.ndarray, target_rms: float = 0.142) -> np.ndarray:
    active = arr[np.abs(arr) > 0.004]
    rms = float(np.sqrt(np.mean(active ** 2))) if active.size > 32 else (
        float(np.sqrt(np.mean(arr ** 2))) if arr.size else 0.0
    )
    if rms <= 1e-6:
        return arr
    scaled = arr * (target_rms / rms)
    peak = float(np.max(np.abs(scaled)))
    if peak > 0.90:
        scaled *= 0.90 / peak
    return scaled.astype(np.float32)


def _synthesize_line_cached(
    el_client: Any | None,
    cache_dir: Path,
    row: dict[str, Any],
    char_cfg: dict[str, Any],
) -> tuple[np.ndarray, dict[str, Any], Any | None]:
    from elevenlabs import VoiceSettings
    from elevenlabs.client import ElevenLabs

    cid = char_cfg["character_id"]
    vid = char_cfg["voice_id"]
    primary_model = char_cfg["model_id"]
    stability = float(row.get("stability", char_cfg["stability"]))
    similarity_boost = float(row.get("similarity_boost", char_cfg["similarity_boost"]))

    # Try primary model (eleven_v4) cache first, then fallback (eleven_multilingual_v2) cache
    primary_text = _prepare_tts_text(row, allow_tags=(primary_model != ELEVENLABS_FALLBACK_MODEL))
    fallback_text = _prepare_tts_text(row, allow_tags=False)

    candidates = [(primary_model, primary_text)]
    if primary_model != ELEVENLABS_FALLBACK_MODEL:
        candidates.append((ELEVENLABS_FALLBACK_MODEL, fallback_text))

    for mid, text_for_model in candidates:
        h = _cache_key(cid, vid, mid, text_for_model)
        wav_p = cache_dir / f"{h}.wav"
        if wav_p.exists() and wav_p.stat().st_size > 100:
            arr, sr = sf.read(str(wav_p), dtype="float32")
            if arr.ndim > 1:
                arr = arr.mean(axis=1)
            if sr != VOICE_SR:
                arr = _shape_highpass_24k(arr, sr)
            return arr.astype(np.float32), {
                "character_id": cid,
                "voice_id": vid,
                "model_id": mid,
                "tts_text": text_for_model,
                "clean_text": strip_emotion_tags(str(row["text"])),
                "cache_hit": True,
                "cache_sha256": h,
            }, el_client

    # Cache miss -> call ElevenLabs API strictly with VoiceSettings(stability=..., similarity_boost=...) ONLY
    if el_client is None:
        api_key = get_secret("ELEVENLABS_API_KEY", required=True)
        el_client = ElevenLabs(api_key=api_key)

    settings = VoiceSettings(stability=stability, similarity_boost=similarity_boost)
    last_err: Exception | None = None
    for idx, (mid, text_for_model) in enumerate(candidates):
        try:
            audio_iter = el_client.text_to_speech.convert(
                voice_id=vid,
                text=text_for_model,
                model_id=mid,
                output_format="pcm_24000",
                voice_settings=settings,
            )
            pcm_bytes = b"".join(audio_iter)
            if not pcm_bytes:
                raise RuntimeError(f"ElevenLabs returned empty PCM for line {row.get('line')}")
            raw_arr = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
            shaped = _shape_highpass_24k(raw_arr, VOICE_SR)

            h = _cache_key(cid, vid, mid, text_for_model)
            cache_dir.mkdir(parents=True, exist_ok=True)
            sf.write(str(cache_dir / f"{h}.wav"), shaped, VOICE_SR, subtype="PCM_16")
            (cache_dir / f"{h}.json").write_text(
                json.dumps(
                    {
                        "character_id": cid,
                        "voice_id": vid,
                        "model_id": mid,
                        "text": text_for_model,
                        "stability": stability,
                        "similarity_boost": similarity_boost,
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            return shaped, {
                "character_id": cid,
                "voice_id": vid,
                "model_id": mid,
                "tts_text": text_for_model,
                "clean_text": strip_emotion_tags(str(row["text"])),
                "cache_hit": False,
                "cache_sha256": h,
            }, el_client
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if idx == 0 and len(candidates) > 1 and _is_model_id_error(exc):
                print(
                    f"[TTS FALLBACK] {mid} rejected by SDK/account ({type(exc).__name__}); "
                    f"retrying with {ELEVENLABS_FALLBACK_MODEL} (emotion tags stripped)."
                )
                continue
            raise
    raise RuntimeError(f"ElevenLabs TTS failed for {cid} ({vid}): {last_err}") from last_err


# --- Whisper ASR Check & WhisperX Forced Alignment ---
def candidate_line_floor(expected_word_count: int) -> float:
    """Return candidate length-tiered per-line ASR ratio floor (calibrated guardrail, not pronunciation proof)."""
    if expected_word_count <= 3:
        return ASR_CANDIDATE_FLOOR_SHORT
    if expected_word_count <= 7:
        return ASR_CANDIDATE_FLOOR_MEDIUM
    return ASR_CANDIDATE_FLOOR_LONG


def _has_emotion_tag_metadata(row: dict[str, Any]) -> bool:
    """Return True if dialogue row carries explicit emotion_tag or bracketed tag in tts_text."""
    if str(row.get("emotion_tag") or "").strip():
        return True
    return bool(_BRACKET_TAG_RE.search(str(row.get("tts_text") or "")))


def _strip_boundary_nonlexical(
    seg_exp: list[str],
    seg_heard: list[str],
    has_emotion_tag: bool,
) -> tuple[list[str], list[str]]:
    """Strip non-lexical vocalizations ONLY from start/end boundaries when emotion_tag metadata supports it."""
    if not has_emotion_tag or not seg_heard:
        return list(seg_heard), []
    adj = list(seg_heard)
    stripped: list[str] = []
    while adj and adj[0] in BOUNDARY_NONLEXICAL_VOCALS:
        if seg_exp and seg_exp[0] == adj[0]:
            break
        stripped.append(adj.pop(0))
    while adj and adj[-1] in BOUNDARY_NONLEXICAL_VOCALS:
        if seg_exp and seg_exp[-1] == adj[-1]:
            break
        stripped.append(adj.pop())
    return adj, stripped


def _parse_number_words(tokens: list[str]) -> int | None:
    """Parse English cardinal number tokens (including '<teens> hundred') into an integer."""
    if not tokens:
        return None
    if tokens == ["zero"]:
        return 0
    total = 0
    current = 0
    expect_unit_only = False
    for tok in tokens:
        val = _NUMBER_WORD_VALUES.get(tok)
        if val is None or val == 0:
            return None
        if tok == "hundred":
            if current == 0 or current >= 100:
                return None
            current *= 100
            expect_unit_only = False
        elif tok in ("thousand", "million"):
            if current == 0:
                return None
            total += current * val
            current = 0
            expect_unit_only = False
        elif val >= 20:
            if (current % 100) != 0:
                return None
            current += val
            expect_unit_only = True
        else:
            if expect_unit_only:
                if val >= 10 or (current % 10) != 0:
                    return None
                current += val
                expect_unit_only = False
            else:
                if (current % 100) != 0:
                    return None
                current += val
                expect_unit_only = False
    return total + current


def _expand_number_span(tokens: list[str], start: int, end: int) -> list[str]:
    """Expand a token slice to the enclosing contiguous number-word span if present."""
    if start >= len(tokens):
        return []
    lo = start
    hi = end
    while lo > 0 and tokens[lo - 1] in _NUMBER_WORD_VALUES:
        lo -= 1
    while hi < len(tokens) and tokens[hi] in _NUMBER_WORD_VALUES:
        hi += 1
    span = tokens[lo:hi]
    if not span or not all(t in _NUMBER_WORD_VALUES for t in span):
        return []
    return span


def _is_harmless_token_diff(
    es: list[str],
    hs: list[str],
    seg_exp: list[str],
    seg_heard: list[str],
    i1: int,
    i2: int,
    j1: int,
    j2: int,
) -> tuple[bool, str]:
    """Return (is_harmless, reason) for harmless unit inflection, compound join/split, or numeric equivalence."""
    if len(es) == 1 and len(hs) == 1 and frozenset((es[0], hs[0])) in HARMLESS_UNIT_INFLECTIONS:
        return True, f"currency/unit inflection ({es[0]!r} -> {hs[0]!r})"
    if es and hs and "".join(es) == "".join(hs):
        return True, f"compound spacing ({' '.join(es)!r} -> {' '.join(hs)!r})"
    if es and hs and any(t in _NUMBER_WORD_VALUES for t in es) and any(t in _NUMBER_WORD_VALUES for t in hs):
        exp_span = _expand_number_span(seg_exp, i1, i2)
        heard_span = _expand_number_span(seg_heard, j1, j2)
        exp_val = _parse_number_words(exp_span)
        heard_val = _parse_number_words(heard_span)
        if exp_val is not None and heard_val is not None and exp_val == heard_val:
            return True, f"equivalent number wording ({' '.join(exp_span)!r} == {' '.join(heard_span)!r} == {exp_val})"
    return False, ""


def _resolve_line_ids(rows: list[dict[str, Any]]) -> list[str]:
    """Generate deterministic line IDs matching Episode 1 conventions (L01, L05_a, L05_b, ...)."""
    counts: dict[int, int] = {}
    for row in rows:
        num = int(row.get("line", 0))
        counts[num] = counts.get(num, 0) + 1
    seen: dict[int, int] = {}
    out: list[str] = []
    for row in rows:
        explicit = str(row.get("line_id") or "").strip()
        if explicit:
            out.append(explicit)
            continue
        num = int(row.get("line", 0))
        if counts.get(num, 0) > 1:
            sub = seen.get(num, 0)
            seen[num] = sub + 1
            out.append(f"L{num:02d}_{chr(ord('a') + sub)}")
        else:
            out.append(f"L{num:02d}")
    return out


def _classify_line_evaluation(
    line_id: str,
    seg_exp: list[str],
    seg_raw_heard: list[str],
    seg_adj_heard: list[str],
    stripped_boundary_tokens: list[str],
    raw_ratio: float,
    adjusted_ratio: float,
    candidate_floor: float,
    borderline_margin: float,
) -> tuple[list[str], list[str], list[str]]:
    """Classify per-line diffs and emit explicit human-review warnings."""
    categories: list[str] = []
    diff_notes: list[str] = []
    review_warnings: list[str] = []

    if stripped_boundary_tokens and abs(adjusted_ratio - raw_ratio) > 1e-9:
        categories.append("non_lexical_vocalization")
        note = (
            f"stripped emotion-tagged boundary tokens {stripped_boundary_tokens} "
            f"(raw_ratio={raw_ratio:.3f} -> adjusted_ratio={adjusted_ratio:.3f})"
        )
        diff_notes.append(note)
        review_warnings.append(f"[{line_id}] non_lexical_vocalization: {note}")

    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, seg_exp, seg_adj_heard).get_opcodes():
        if tag == "equal":
            continue
        es = seg_exp[i1:i2]
        hs = seg_adj_heard[j1:j2]

        homographs = [w for w in es + hs if w in HOMOGRAPH_WATCHLIST]
        homophone_hits = [
            (e, h) for e in es for h in hs if frozenset((e, h)) in HOMOPHONE_PAIRS
        ]
        if homographs or homophone_hits:
            if "asr_uncertainty_homophone" not in categories:
                categories.append("asr_uncertainty_homophone")
            detail = (
                f"homophone/homograph ambiguity ({' '.join(es)!r} -> {' '.join(hs)!r})"
            )
            diff_notes.append(detail)
            review_warnings.append(f"[{line_id}] asr_uncertainty_homophone: {detail}")
            continue

        harmless, reason = _is_harmless_token_diff(es, hs, seg_exp, seg_adj_heard, i1, i2, j1, j2)
        if harmless:
            if "harmless_normalization" not in categories:
                categories.append("harmless_normalization")
            diff_notes.append(f"harmless normalization: {reason}")
            continue

        if "possible_genuine_mismatch" not in categories:
            categories.append("possible_genuine_mismatch")
        detail = f"{tag}: expected={' '.join(es)!r} heard={' '.join(hs)!r}"
        diff_notes.append(detail)
        review_warnings.append(f"[{line_id}] possible_genuine_mismatch: {detail}")

    if not categories:
        categories.append("exact_match")

    if adjusted_ratio < candidate_floor:
        review_warnings.append(
            f"[{line_id}] below_candidate_floor: adjusted_ratio={adjusted_ratio:.3f} < floor={candidate_floor:.2f}"
        )
    elif adjusted_ratio < candidate_floor + borderline_margin and categories != ["exact_match"]:
        review_warnings.append(
            f"[{line_id}] borderline_score: adjusted_ratio={adjusted_ratio:.3f} < "
            f"{candidate_floor + borderline_margin:.2f} (floor={candidate_floor:.2f} + margin={borderline_margin:.2f}; "
            + "; ".join(diff_notes)
            + ")"
        )

    return categories, diff_notes, review_warnings


def evaluate_asr_lines(
    line_records: list[tuple[dict[str, Any], str]],
    min_aggregate_ratio: float = MIN_ASR_MATCH_RATIO,
    borderline_margin: float = ASR_BORDERLINE_MARGIN,
) -> dict[str, Any]:
    """Pure, offline-testable ASR evaluation with apostrophe-aware normalization and candidate length-tiered floors."""
    rows_only = [dict(row) for row, _ in line_records]
    line_ids = _resolve_line_ids(rows_only)

    exp_all: list[str] = []
    raw_heard_all: list[str] = []
    adj_heard_all: list[str] = []
    line_results: list[dict[str, Any]] = []
    warnings: list[str] = []
    failing_lines: list[dict[str, Any]] = []
    flagged_line_ids: list[str] = []

    for idx, (row, heard_text) in enumerate(line_records):
        line_id = line_ids[idx]
        clean_expected = strip_emotion_tags(str(row.get("text", "")))
        has_emotion_tag = _has_emotion_tag_metadata(row)
        seg_exp = normalize_en(clean_expected)
        seg_raw_heard = normalize_en(heard_text)
        seg_adj_heard, stripped_boundary = _strip_boundary_nonlexical(seg_exp, seg_raw_heard, has_emotion_tag)

        raw_ratio = (
            1.0
            if (not seg_exp and not seg_raw_heard)
            else difflib.SequenceMatcher(None, seg_exp, seg_raw_heard).ratio()
        )
        adjusted_ratio = (
            1.0
            if (not seg_exp and not seg_adj_heard)
            else (
                0.0
                if (seg_exp and not seg_adj_heard)
                else difflib.SequenceMatcher(None, seg_exp, seg_adj_heard).ratio()
            )
        )
        floor = candidate_line_floor(len(seg_exp))
        passed_line = adjusted_ratio >= floor

        categories, diff_notes, line_warnings = _classify_line_evaluation(
            line_id=line_id,
            seg_exp=seg_exp,
            seg_raw_heard=seg_raw_heard,
            seg_adj_heard=seg_adj_heard,
            stripped_boundary_tokens=stripped_boundary,
            raw_ratio=raw_ratio,
            adjusted_ratio=adjusted_ratio,
            candidate_floor=floor,
            borderline_margin=borderline_margin,
        )

        entry = {
            "line_id": line_id,
            "line": int(row.get("line", idx + 1)),
            "shot_id": row.get("shot_id"),
            "character_id": row.get("character_id"),
            "voice_id": row.get("voice_id"),
            "emotion_tag": row.get("emotion_tag") or "",
            "has_emotion_tag": has_emotion_tag,
            "expected_text": clean_expected,
            "heard_text": heard_text,
            "expected_tokens": seg_exp,
            "raw_heard_tokens": seg_raw_heard,
            "adjusted_heard_tokens": seg_adj_heard,
            "expected_word_count": len(seg_exp),
            "raw_heard_word_count": len(seg_raw_heard),
            "adjusted_heard_word_count": len(seg_adj_heard),
            "stripped_boundary_tokens": stripped_boundary,
            "raw_ratio": round(raw_ratio, 4),
            "adjusted_ratio": round(adjusted_ratio, 4),
            "candidate_floor": round(floor, 2),
            "passed_line": passed_line,
            "categories": categories,
            "classification": categories[0],
            "diff_notes": diff_notes,
            "review_warnings": line_warnings,
            "human_review_required": len(line_warnings) > 0,
        }
        line_results.append(entry)
        if not passed_line:
            failing_lines.append(entry)
        if line_warnings:
            flagged_line_ids.append(line_id)
            warnings.extend(line_warnings)

        exp_all.extend(seg_exp)
        raw_heard_all.extend(seg_raw_heard)
        adj_heard_all.extend(seg_adj_heard)

    raw_agg = difflib.SequenceMatcher(None, exp_all, raw_heard_all).ratio() if (exp_all or raw_heard_all) else 1.0
    adj_agg = difflib.SequenceMatcher(None, exp_all, adj_heard_all).ratio() if (exp_all or adj_heard_all) else 1.0
    aggregate_passed = adj_agg >= min_aggregate_ratio
    overall_passed = aggregate_passed and len(failing_lines) == 0

    return {
        "passed": overall_passed,
        "aggregate_passed": aggregate_passed,
        "raw_match_ratio": round(raw_agg, 4),
        "match_ratio": round(adj_agg, 4),
        "min_aggregate_ratio": min_aggregate_ratio,
        "expected_words": len(exp_all),
        "raw_heard_words": len(raw_heard_all),
        "heard_words": len(adj_heard_all),
        "warnings": warnings,
        "flagged_line_ids": flagged_line_ids,
        "failing_line_ids": [item["line_id"] for item in failing_lines],
        "failing_lines": failing_lines,
        "lines": line_results,
    }


score_asr_lines = evaluate_asr_lines


def verify_asr_pronunciation(
    voice_wav: Path,
    line_rows: list[dict[str, Any]],
    min_ratio: float = MIN_ASR_MATCH_RATIO,
    model_name: str = "base.en",
) -> dict[str, Any]:
    """Run Whisper ASR check against stitched voice.wav verifying aggregate and candidate length-tiered per-line floors."""
    import whisperx

    audio, sr = sf.read(str(voice_wav), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)

    model = whisperx.load_model(
        model_name,
        "cpu",
        compute_type="int8",
        language="en",
        vad_options={"vad_onset": 0.25, "vad_offset": 0.20},
    )

    pad = np.zeros(int(sr * 0.45), dtype=np.float32)
    line_records: list[tuple[dict[str, Any], str]] = []

    for row in line_rows:
        s0 = max(0, int(float(row["start_s"]) * sr))
        s1 = min(len(audio), int(float(row["end_s"]) * sr))
        seg = np.concatenate([pad, audio[s0:s1], pad])
        if sr != 16000:
            n_target = max(1, int(len(seg) * 16000 / sr))
            seg = np.interp(np.linspace(0, len(seg) - 1, n_target), np.arange(len(seg)), seg).astype(np.float32)
        res = model.transcribe(seg, batch_size=4)
        heard_text = " ".join(s.get("text", "").strip() for s in res.get("segments", []))
        line_records.append((row, heard_text))

    eval_res = evaluate_asr_lines(line_records, min_aggregate_ratio=min_ratio)

    for lr in eval_res["lines"]:
        status = "PASS" if lr["passed_line"] else "FAIL"
        warn_tag = f" WARN={lr['categories']}" if lr["human_review_required"] else ""
        print(
            f"  [ASR {lr['line_id']} {lr['character_id']}->{lr['voice_id']}] "
            f"raw={lr['raw_ratio']:.3f} adj={lr['adjusted_ratio']:.3f} "
            f"floor={lr['candidate_floor']:.2f} {status}{warn_tag} heard={lr['heard_text']!r}"
        )

    print(
        f"[V3 ASR_CHECK] raw_ratio={eval_res['raw_match_ratio']:.4f} "
        f"adjusted_ratio={eval_res['match_ratio']:.4f} (min_agg={min_ratio:.2f}) "
        f"expected={eval_res['expected_words']}w raw_heard={eval_res['raw_heard_words']}w "
        f"adj_heard={eval_res['heard_words']}w flagged={eval_res['flagged_line_ids']}"
    )
    for w in eval_res["warnings"]:
        print(f"  ! HUMAN_REVIEW: {w}")

    if not eval_res["passed"]:
        fail_summary = "; ".join(
            f"{f['line_id']}(adj={f['adjusted_ratio']:.3f}<{f['candidate_floor']:.2f})"
            for f in eval_res["failing_lines"]
        )
        raise RuntimeError(
            f"ASR pronunciation check failed: agg_adj={eval_res['match_ratio']:.4f} (min={min_ratio:.2f}), "
            f"failing_lines=[{fail_summary or 'none'}]"
        )
    return eval_res


def align_lines_whisperx(
    line_segments: list[tuple[dict[str, Any], np.ndarray]],
    total_dur_s: float,
    fps: int = FPS,
) -> dict[str, Any]:
    """Run WhisperX forced alignment per-line on tag-stripped text so zero words are ever dropped."""
    import torch
    import whisperx

    device = "cuda" if torch.cuda.is_available() else "cpu"
    align_model, metadata = whisperx.load_align_model(language_code="en", device=device)

    all_words: list[dict[str, Any]] = []
    pad_s = 0.35
    pad_16k = np.zeros(int(16000 * pad_s), dtype=np.float32)

    for row, arr_24k in line_segments:
        clean_text = strip_emotion_tags(str(row["text"]))
        tokens = [t for t in clean_text.split() if t]
        if not tokens:
            continue
        start_s = float(row["start_s"])
        end_s = float(row["end_s"])
        line_dur = max(0.08, end_s - start_s)

        n_16k = max(1, int(round(len(arr_24k) * 16000.0 / float(VOICE_SR))))
        arr_16k = np.interp(np.linspace(0, len(arr_24k) - 1, n_16k), np.arange(len(arr_24k)), arr_24k).astype(np.float32)
        padded = np.concatenate([pad_16k, arr_16k, pad_16k])

        aligned = whisperx.align(
            [{"text": clean_text, "start": pad_s, "end": pad_s + line_dur}],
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

        for idx, tok in enumerate(tokens):
            if idx < len(raw_words) and raw_words[idx].get("start") is not None and raw_words[idx].get("end") is not None:
                ws = start_s + max(0.0, float(raw_words[idx]["start"]) - pad_s)
                we = start_s + min(
                    line_dur,
                    max(float(raw_words[idx]["end"]) - pad_s, (float(raw_words[idx]["start"]) - pad_s) + 0.06),
                )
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
                    "shot_id": row.get("shot_id"),
                    "character_id": row["character_id"],
                    "start": round(ws, 4),
                    "end": round(we, 4),
                    "startFrame": int(sf_idx),
                    "endFrame": int(ef_idx),
                }
            )

    return {
        "fps": fps,
        "durationSeconds": round(total_dur_s, 4),
        "durationInFrames": int(round(total_dur_s * fps + 0.499)),
        "words": all_words,
    }


# --- 4-Act Dynamic Score & Anti-Repeat Foley/Whip SFX ---
def _butter(data: np.ndarray, cutoff: float | tuple[float, float], btype: str = "low", order: int = 4) -> np.ndarray:
    nyq = 0.5 * MASTER_SR
    wn = [max(0.0005, min(0.99, c / nyq)) for c in cutoff] if isinstance(cutoff, tuple) else max(0.0005, min(0.99, cutoff / nyq))
    sos = signal.butter(order, wn, btype=btype, output="sos")
    return signal.sosfilt(sos, data)


def _add_room_tail(sig: np.ndarray, wet: float = 0.20) -> np.ndarray:
    out = sig.copy()
    for d_ms, g in zip((17, 34, 57, 83, 121), (0.42, 0.30, 0.20, 0.13, 0.08)):
        shift = int(MASTER_SR * d_ms / 1000.0)
        if shift < len(sig):
            out[shift:] += sig[:-shift] * (g * wet)
    return out


def _write_stereo_wav(path: Path, mono: np.ndarray, peak_limit: float = 0.82) -> float:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.asarray(mono, dtype=np.float64)
    stereo = np.stack([arr, arr], axis=1) if arr.ndim == 1 else arr
    peak = float(np.max(np.abs(stereo))) if stereo.size else 1.0
    if peak > peak_limit:
        stereo *= peak_limit / peak
    pcm = (np.clip(stereo, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(MASTER_SR)
        wf.writeframes(pcm.tobytes())
    return stereo.shape[0] / float(MASTER_SR)


def _place(buf: np.ndarray, sig: np.ndarray, start_s: float, gain: float = 1.0) -> None:
    i0 = int(round(start_s * MASTER_SR))
    if i0 >= len(buf):
        return
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    n = min(len(sig), len(buf) - i0)
    if n > 0:
        buf[i0 : i0 + n] += sig[:n] * gain


def _synth_pluck(freq: float, dur: float, bright: float = 1.0) -> np.ndarray:
    n = max(1, int(MASTER_SR * dur))
    t = np.linspace(0, dur, n, endpoint=False)
    att = np.minimum(1.0, t / 0.005)
    dec = np.exp(-t * (5.2 if freq < 140 else 8.4))
    sig = (
        0.72 * np.sin(2 * np.pi * freq * t)
        + 0.28 * bright * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 14.0)
        + 0.12 * bright * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 22.0)
    )
    return _butter(sig * att * dec, min(3200.0, freq * 6.5), btype="low", order=3)


def _synth_tick(rng: np.random.Generator, accent: bool = False) -> np.ndarray:
    dur = 0.08
    n = int(MASTER_SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    click = np.sin(2 * np.pi * (2350.0 if accent else 1720.0) * t) * np.exp(-t * 65.0)
    wood = _butter(rng.normal(0, 0.8, n), (1200.0, 4500.0), btype="band") * np.exp(-t * 78.0)
    return (click * 0.52 + wood * 0.52) * (1.0 if accent else 0.72)


def synthesize_4act_score_v3(
    total_dur: float,
    voice_wav: Path,
    out_wav: Path,
    act1_end: float,
    dropout_start: float,
    dropout_end: float,
    act4_drop: float,
    crisis_mood: str = "minor_ticking_tension",
    bpm: float = 122.0,
    seed: int = 19,
) -> dict[str, Any]:
    """Generate 4-act dynamic score: Act 1 pluck -> minor ticking tension -> 1.5s dropout -> Act 4 bass drop."""
    if any(bad in crisis_mood.lower() for bad in ("cheerful", "upbeat", "happy", "major")):
        raise ValueError(f"Banned cheerful BGM mood {crisis_mood!r} during Act 2-3 crisis beat!")

    ddur = dropout_end - dropout_start
    if not (ACT3_DROPOUT_MIN_S <= ddur <= ACT3_DROPOUT_MAX_S):
        raise ValueError(f"Act 3 music dropout {ddur:.2f}s must sit within [{ACT3_DROPOUT_MIN_S}, {ACT3_DROPOUT_MAX_S}]s.")

    rng = np.random.default_rng(seed)
    n_total = max(1, int(round(total_dur * MASTER_SR)))
    out = np.zeros(n_total, dtype=np.float64)
    q = 60.0 / bpm
    eighth = q * 0.5

    # Act 1: Curious Pluck (D minor motif)
    n1 = max(1, int(min(act1_end, total_dur) * MASTER_SR))
    t1 = np.linspace(0, n1 / MASTER_SR, n1, endpoint=False)
    pad1 = 0.40 * np.sin(2 * np.pi * 73.42 * t1) + 0.24 * np.sin(2 * np.pi * 110.0 * t1)
    env1 = np.minimum(1.0, t1 / 0.10) * np.minimum(1.0, np.maximum(0.0, (n1 / MASTER_SR - t1) / 0.08))
    _place(out, _butter(pad1 * env1, 520.0, "low"), 0.0, 0.42)

    bass_minor = [73.42, 73.42, 87.31, 82.41, 73.42, 73.42, 98.0, 82.41]
    t = 0.0
    step = 0
    while t < min(act1_end, total_dur) - 0.06:
        _place(out, _synth_pluck(bass_minor[step % len(bass_minor)], 0.30, 0.88), t, 0.50)
        if step % 2 == 1:
            _place(out, _synth_tick(rng, accent=(step % 4 == 3)), t, 0.26)
        step += 1
        t += eighth

    # Act 2-3: Strict minor-key ticking tension percussion up to dropout_start
    if dropout_start > act1_end + 0.15:
        t = act1_end
        tick_idx = 0
        while t < dropout_start - 0.05:
            if tick_idx % 2 == 0:
                bf = 73.42 if (tick_idx // 2) % 2 == 0 else 58.27  # D2 -> Bb1 minor tension drop
                _place(out, _synth_pluck(bf, 0.30, 0.78), t, 0.46)
            _place(out, _synth_tick(rng, accent=(tick_idx % 2 == 0)), t, 0.38)
            tick_idx += 1
            t += eighth

    # Mandatory 1.5s Act 3 Climax Full Music Dropout (true 0.0 digital silence)
    i0 = max(0, int(round(dropout_start * MASTER_SR)))
    i1 = min(n_total, int(round(dropout_end * MASTER_SR)))
    fade_n = min(int(0.035 * MASTER_SR), max(1, (i1 - i0) // 6))
    if i0 > fade_n:
        out[i0 - fade_n : i0] *= np.linspace(1.0, 0.0, fade_n)
    out[i0:i1] = 0.0

    # Act 4: Bass Drop + Payoff Groove
    if act4_drop < total_dur - 0.12:
        nk0 = int(0.42 * MASTER_SR)
        tk0 = np.linspace(0, 0.42, nk0, endpoint=False)
        drop_hit = np.sin(2 * np.pi * np.cumsum(96.0 * np.exp(-15.0 * tk0) + 44.0) / MASTER_SR) * np.exp(-6.0 * tk0) * 0.70
        _place(out, drop_hit, act4_drop, 1.0)

        bass4 = [73.42, 146.83, 130.81, 110.0, 87.31, 98.0, 110.0, 130.81]
        t = act4_drop
        s4 = 0
        while t < total_dur - 0.10:
            _place(out, _synth_pluck(bass4[s4 % len(bass4)], 0.34, 1.08), t, 0.50)
            if s4 % 4 == 0:
                nk = int(0.16 * MASTER_SR)
                tk = np.linspace(0, 0.16, nk, endpoint=False)
                kick = np.sin(2 * np.pi * np.cumsum(54.0 + 76.0 * np.exp(-26.0 * tk)) / MASTER_SR) * np.exp(-12.0 * tk) * 0.48
                _place(out, kick, t, 1.0)
            s4 += 1
            t += eighth

    fade_tail = min(n_total // 10, int(0.06 * MASTER_SR))
    if fade_tail > 0:
        out[-fade_tail:] *= np.linspace(1.0, 0.0, fade_tail)

    raw_bed = out_wav.with_name("_bed_raw.wav")
    voice_48k = out_wav.with_name("_voice_48k.wav")
    _write_stereo_wav(raw_bed, out, peak_limit=0.80)

    # Sidechain duck BGM under voice cleanly, then enforce exact 0.0 silence across dropout window
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(voice_wav),
                "-af", f"apad=whole_len={n_total},atrim=end_sample={n_total}",
                "-ar", str(MASTER_SR), "-ac", "2", str(voice_48k),
            ],
            check=True,
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(raw_bed), "-i", str(voice_48k),
                "-filter_complex",
                (
                    f"[0:a]atrim=end_sample={n_total}[bed];"
                    f"[1:a]atrim=end_sample={n_total}[sc];"
                    f"[bed][sc]sidechaincompress=threshold=0.015:ratio=4.0:attack=22:release=180,"
                    f"apad=whole_len={n_total},atrim=end_sample={n_total}"
                ),
                "-ar", str(MASTER_SR), "-ac", "2", str(out_wav),
            ],
            check=True,
        )
        ducked, sr_d = sf.read(str(out_wav), dtype="float32")
        if sr_d == MASTER_SR and len(ducked) >= i1:
            ducked[i0:i1] = 0.0
            sf.write(str(out_wav), ducked, MASTER_SR, subtype="PCM_16")
    finally:
        raw_bed.unlink(missing_ok=True)
        voice_48k.unlink(missing_ok=True)

    return {
        "path": str(out_wav),
        "duration_s": round(n_total / float(MASTER_SR), 4),
        "act1_end": round(act1_end, 4),
        "dropout_start": round(dropout_start, 4),
        "dropout_end": round(dropout_end, 4),
        "act4_drop": round(act4_drop, 4),
        "crisis_mood": crisis_mood,
    }


SFX_CATEGORIES: dict[str, list[str]] = {
    "whip": ["whip_air", "whip_cloth", "whip_paper", "whip_sub"],
    "paper_slide": ["paper_flick", "ledger_slide", "parchment_snap"],
    "wood_thump": ["gavel_slam", "desk_thud", "crate_bump"],
    "cash_chime": ["coin_ping", "register_bell", "brass_coin_drop"],
    "camera_flash": ["shutter_snap", "bulb_pop", "flash_ping"],
    "sweat_pop": ["water_bloop", "drip_pop", "bubble_snap"],
    "bass_swipe": ["sub_whoosh", "low_impact_sweep", "taut_bass_whip"],
    "sign_flip": ["wood_clack", "hinge_creak_snap", "shutter_flip"],
    # Real-world story SFX beds (zero consecutive repeats)
    "rubber_tag_slap": ["rubber_thud_sticker_slap", "tire_drop_tag_snap"],
    "five_cash_dings": ["five_register_dings", "five_brass_pings"],
    "spit_take": ["coffee_spit_spray", "comic_mug_splutter"],
    "gate_mob_rattle": ["chain_fence_mob", "iron_gate_crowd"],
    "car_horns": ["gridlock_horns_chord", "three_block_honks"],
    "crowbar_snap": ["crowbar_metal_snap", "iron_pry_bolt_crack"],
    "shutter_burst": ["paparazzi_shutter_burst", "dslr_flash_volley"],
    "heartbeat_thump": ["sub_heartbeat", "muted_pulse_thump"],
    "zap_shatter": ["register_zap_boom_shatter", "short_circuit_explosion"],
    "shutter_slam": ["corrugated_shutter_slam", "steel_roll_door_crash"],
}


def synth_sfx_variant(variant: str, seed: int = 1) -> tuple[np.ndarray, float]:
    rng = np.random.default_rng(seed)

    def mk_noise_sweep(dur: float, f_lo: float, f_hi: float) -> np.ndarray:
        n = int(MASTER_SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        return _butter(rng.normal(0.0, 0.9, n), (f_lo, f_hi), "band") * np.sin(np.pi * t / dur) ** 1.4

    if variant in ("sub_heartbeat", "muted_pulse_thump"):
        # Subtle muted low heartbeat/sub-bass thump for short pre-climax breath beat
        dur = 0.28
        n = int(MASTER_SR * dur)
        buf = np.zeros(n, dtype=np.float64)
        for st, gain, f_hi, f_lo in ((0.0, 0.85, 86.0, 40.0), (0.12, 0.60, 74.0, 36.0)):
            nd = int(MASTER_SR * 0.14)
            tk = np.linspace(0, 0.14, nd, endpoint=False)
            thump = np.sin(2 * np.pi * np.cumsum(f_lo + (f_hi - f_lo) * np.exp(-26.0 * tk)) / MASTER_SR) * np.exp(-22.0 * tk)
            _place(buf, _butter(thump, 140.0, "low", order=3), st, gain)
        return buf, dur

    if variant in ("rubber_thud_sticker_slap", "tire_drop_tag_snap"):
        # Heavy rubber tire drop thud at t=0 + sharp neon sticker slap at t=0.34s
        dur = 0.62
        n = int(MASTER_SR * dur)
        buf = np.zeros(n, dtype=np.float64)
        t_thud = np.linspace(0, 0.28, int(MASTER_SR * 0.28), endpoint=False)
        f_rub = 54.0 + 95.0 * np.exp(-24.0 * t_thud)
        thud = np.sin(2 * np.pi * np.cumsum(f_rub) / MASTER_SR) * np.exp(-13.5 * t_thud) * 0.95
        thump_n = _butter(rng.normal(0, 0.7, len(t_thud)), (90, 420), "band") * np.exp(-26.0 * t_thud) * 0.65
        _place(buf, thud + thump_n, 0.0, 0.92)
        t_slap = np.linspace(0, 0.16, int(MASTER_SR * 0.16), endpoint=False)
        slap = _butter(rng.normal(0, 1.0, len(t_slap)), (1900, 7800), "band") * np.exp(-48.0 * t_slap) * 0.85
        snap_p = np.sin(2 * np.pi * 340.0 * t_slap) * np.exp(-52.0 * t_slap) * 0.42
        _place(buf, slap + snap_p, 0.34, 0.90)
        return _add_room_tail(buf, 0.16), dur

    if variant in ("five_register_dings", "five_brass_pings"):
        # 5 rapid cash-register bell dings matching Tim's 5-tire stock sellout
        dur = 1.45
        n = int(MASTER_SR * dur)
        buf = np.zeros(n, dtype=np.float64)
        freqs = [1975.0, 2093.0, 2217.0, 2349.0, 2637.0] if variant == "five_register_dings" else [1760.0, 1865.0, 1975.0, 2217.0, 2489.0]
        for k, f0 in enumerate(freqs):
            nd = int(MASTER_SR * 0.36)
            tk = np.linspace(0, 0.36, nd, endpoint=False)
            clk = _butter(rng.normal(0, 0.8, nd), (2200, 6800), "band") * np.exp(-85.0 * tk) * 0.45
            bell = (
                0.55 * np.sin(2 * np.pi * f0 * tk)
                + 0.30 * np.sin(2 * np.pi * f0 * 1.503 * tk)
                + 0.16 * np.sin(2 * np.pi * f0 * 2.41 * tk)
            ) * np.exp(-11.5 * tk)
            _place(buf, clk + bell, k * 0.21, 0.78)
        return _add_room_tail(buf, 0.20), dur

    if variant in ("coffee_spit_spray", "comic_mug_splutter"):
        # Explosive wet coffee spit-take burst + mug clink + liquid droplet scatter
        dur = 0.68
        n = int(MASTER_SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        env = np.minimum(1.0, t / 0.012) * np.exp(-6.2 * t)
        fm_chop = 0.55 + 0.45 * np.sin(2 * np.pi * 46.0 * t + 0.6 * np.sin(2 * np.pi * 17.0 * t))
        spray = _butter(rng.normal(0, 1.0, n), (650, 5200), "band") * env * fm_chop * 0.88
        throat = _butter(rng.normal(0, 0.8, n), (180, 620), "band") * np.exp(-12.0 * t) * 0.55
        buf = spray + throat
        for k in range(6):
            nd = int(MASTER_SR * 0.08)
            tk = np.linspace(0, 0.08, nd, endpoint=False)
            fb = 520.0 + k * 140.0 + 420.0 * (tk / 0.08)
            bloop = np.sin(2 * np.pi * np.cumsum(fb) / MASTER_SR) * np.exp(-32.0 * tk) * 0.36
            _place(buf, bloop, 0.08 + k * 0.065, 0.8)
        return _add_room_tail(buf, 0.18), dur

    if variant in ("chain_fence_mob", "iron_gate_crowd"):
        # Metallic chain-link gate shakes + angry low crowd murmur underneath
        dur = 1.25
        n = int(MASTER_SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        crowd_raw = rng.normal(0, 0.9, n)
        crowd = (
            _butter(crowd_raw, (220, 580), "band") * 0.75
            + _butter(rng.normal(0, 0.7, n), (750, 1550), "band") * 0.42
        ) * (0.65 + 0.35 * np.sin(2 * np.pi * 3.8 * t)) * np.sin(np.pi * t / dur)
        buf = crowd * 0.62
        for st in (0.04, 0.24, 0.46, 0.72, 0.92):
            nd = int(MASTER_SR * 0.19)
            tk = np.linspace(0, 0.19, nd, endpoint=False)
            clang = (
                np.sin(2 * np.pi * (860.0 + rng.uniform(-60, 80)) * tk)
                + 0.6 * np.sin(2 * np.pi * 1690.0 * tk)
                + 0.45 * np.sin(2 * np.pi * 2410.0 * tk)
            ) * np.exp(-22.0 * tk) * 0.34
            rattle = _butter(rng.normal(0, 0.95, nd), (1400, 6200), "band") * np.exp(-28.0 * tk) * 0.58
            _place(buf, clang + rattle, st, 0.90)
        return _add_room_tail(buf, 0.22), dur

    if variant in ("gridlock_horns_chord", "three_block_honks"):
        # Multi-car dissonant traffic horns (major-second + tritone brassy blasts)
        dur = 1.28
        n = int(MASTER_SR * dur)
        buf = np.zeros(n, dtype=np.float64)
        bursts = [(0.02, 0.24, (370.0, 466.0)), (0.31, 0.22, (415.0, 523.0)), (0.56, 0.62, (349.0, 440.0, 494.0))]
        for st, bd, chord in bursts:
            nd = int(MASTER_SR * bd)
            tb = np.linspace(0, bd, nd, endpoint=False)
            env = np.minimum(1.0, tb / 0.015) * np.minimum(1.0, (bd - tb) / 0.035)
            horn = np.zeros(nd, dtype=np.float64)
            for f0 in chord:
                # Reed/diaphragm car horn timbre (saw-weighted harmonics)
                for h_k in (1, 2, 3, 4, 5):
                    horn += (1.0 / (h_k ** 0.9)) * np.sin(2 * np.pi * f0 * h_k * tb)
            horn = _butter(horn, (310, 2600), "band") * env * 0.26
            _place(buf, horn, st, 0.88)
        return _add_room_tail(buf, 0.24), dur

    if variant in ("crowbar_metal_snap", "iron_pry_bolt_crack"):
        # Metallic crowbar screech pry followed by crisp high-energy bolt snap
        dur = 0.95
        n = int(MASTER_SR * dur)
        buf = np.zeros(n, dtype=np.float64)
        ns = int(MASTER_SR * 0.55)
        ts = np.linspace(0, 0.55, ns, endpoint=False)
        f_screech = 1150.0 + 1650.0 * (ts / 0.55) + 120.0 * np.sin(2 * np.pi * 24.0 * ts)
        screech = (
            np.sin(2 * np.pi * np.cumsum(f_screech) / MASTER_SR) * 0.45
            + np.sin(2 * np.pi * np.cumsum(f_screech * 1.49) / MASTER_SR) * 0.30
        ) * np.sin(np.pi * ts / 0.55)
        scrape_n = _butter(rng.normal(0, 0.85, ns), (1600, 6200), "band") * np.sin(np.pi * ts / 0.55) * 0.42
        _place(buf, screech + scrape_n, 0.02, 0.72)

        nc = int(MASTER_SR * 0.30)
        tc = np.linspace(0, 0.30, nc, endpoint=False)
        snap = _butter(rng.normal(0, 1.0, nc), (950, 8200), "band") * np.exp(-52.0 * tc) * 0.95
        ping = (np.sin(2 * np.pi * 2240.0 * tc) + 0.5 * np.sin(2 * np.pi * 3680.0 * tc)) * np.exp(-24.0 * tc) * 0.48
        _place(buf, snap + ping, 0.58, 0.95)
        return _add_room_tail(buf, 0.20), dur

    if variant in ("paparazzi_shutter_burst", "dslr_flash_volley"):
        # Rapid 6-shot camera shutter burst that cuts sharply cleanly before climax silence
        dur = 0.98
        n = int(MASTER_SR * dur)
        buf = np.zeros(n, dtype=np.float64)
        offsets = [0.02, 0.16, 0.30, 0.46, 0.62, 0.78]
        for k, st in enumerate(offsets):
            nd = int(MASTER_SR * 0.14)
            tk = np.linspace(0, 0.14, nd, endpoint=False)
            slap1 = _butter(rng.normal(0, 1.0, nd), (2200, 8800), "band") * np.exp(-82.0 * tk) * 0.85
            shutter2 = _butter(rng.normal(0, 0.85, nd), (1400, 6200), "band") * np.exp(-75.0 * np.maximum(0.0, tk - 0.032)) * (tk >= 0.032) * 0.68
            mech = np.sin(2 * np.pi * (920.0 + k * 45.0) * tk) * np.exp(-62.0 * tk) * 0.34
            _place(buf, slap1 + shutter2 + mech, st, 0.90)
        return _add_room_tail(buf, 0.10), dur

    if variant in ("register_zap_boom_shatter", "short_circuit_explosion"):
        # Impact climax: deep BOOM + crackling 60Hz/saw electric ZAP + cascading glass shatter
        dur = 1.45
        n = int(MASTER_SR * dur)
        buf = np.zeros(n, dtype=np.float64)
        nb = int(MASTER_SR * 0.65)
        tb = np.linspace(0, 0.65, nb, endpoint=False)
        f_boom = 42.0 + 130.0 * np.exp(-16.0 * tb)
        boom = np.sin(2 * np.pi * np.cumsum(f_boom) / MASTER_SR) * np.exp(-5.8 * tb) * 0.95
        _place(buf, boom, 0.0, 0.95)

        nz = int(MASTER_SR * 0.72)
        tz = np.linspace(0, 0.72, nz, endpoint=False)
        zap_arc = (
            np.sign(np.sin(2 * np.pi * 120.0 * tz + 2.5 * np.sin(2 * np.pi * 23.0 * tz))) * 0.35
            + rng.normal(0, 0.9, nz)
        )
        zap = _butter(zap_arc, (1100, 7400), "band") * np.exp(-4.5 * tz) * (0.65 + 0.35 * np.sin(2 * np.pi * 42.0 * tz))
        _place(buf, zap, 0.01, 0.82)

        for k in range(14):
            nd = int(MASTER_SR * 0.16)
            tk = np.linspace(0, 0.16, nd, endpoint=False)
            fg = 2800.0 + rng.uniform(0.0, 4800.0)
            shard = (
                np.sin(2 * np.pi * fg * tk) * 0.55
                + np.sin(2 * np.pi * fg * 1.414 * tk) * 0.35
                + _butter(rng.normal(0, 0.8, nd), (3400, 9200), "band") * 0.55
            ) * np.exp(-26.0 * tk)
            _place(buf, shard, 0.06 + k * 0.075, 0.55)
        return _add_room_tail(buf, 0.24), dur

    if variant in ("corrugated_shutter_slam", "steel_roll_door_crash"):
        # Rolling metal garage shutter drop -> massive reverberant steel slab slam
        dur = 1.05
        n = int(MASTER_SR * dur)
        buf = np.zeros(n, dtype=np.float64)
        nr = int(MASTER_SR * 0.34)
        tr = np.linspace(0, 0.34, nr, endpoint=False)
        roll = _butter(rng.normal(0, 0.9, nr), (500, 3400), "band") * (0.5 + 0.5 * np.sin(2 * np.pi * 34.0 * tr)) * (tr / 0.34) * 0.60
        _place(buf, roll, 0.0, 0.85)

        ns = int(MASTER_SR * 0.65)
        ts = np.linspace(0, 0.65, ns, endpoint=False)
        slam_low = np.sin(2 * np.pi * np.cumsum(48.0 + 92.0 * np.exp(-22.0 * ts)) / MASTER_SR) * np.exp(-9.0 * ts) * 0.92
        slam_metal = (
            np.sin(2 * np.pi * 246.0 * ts) * 0.45
            + np.sin(2 * np.pi * 512.0 * ts) * 0.32
            + np.sin(2 * np.pi * 890.0 * ts) * 0.22
        ) * np.exp(-10.5 * ts)
        crash_n = _butter(rng.normal(0, 0.95, ns), (280, 4400), "band") * np.exp(-19.0 * ts) * 0.72
        _place(buf, slam_low + slam_metal + crash_n, 0.28, 0.95)
        return _add_room_tail(buf, 0.28), dur

    if variant in ("whip_air", "whip_cloth", "whip_paper", "whip_sub"):
        dur = 0.18
        band = (600, 3200) if variant == "whip_cloth" else ((1500, 6200) if variant == "whip_paper" else (950, 4400))
        sig = mk_noise_sweep(dur, band[0], band[1])
        t = np.linspace(0, dur, len(sig), endpoint=False)
        f0 = 160.0 if variant == "whip_sub" else 360.0
        sig += np.sin(2 * np.pi * np.cumsum(f0 - 140.0 * t / dur) / MASTER_SR) * np.sin(np.pi * t / dur) * 0.28
        return _add_room_tail(sig, 0.14), dur

    if variant in ("shutter_snap", "bulb_pop", "flash_ping"):
        dur = 0.22
        n = int(MASTER_SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        snap = _butter(rng.normal(0, 0.9, n), (1800, 7200), "band") * np.exp(-52.0 * t)
        ring = np.sin(2 * np.pi * (3100.0 if variant == "flash_ping" else 2400.0) * t) * np.exp(-26.0 * t) * 0.35
        return _add_room_tail(snap + ring, 0.15), dur

    if variant in ("water_bloop", "drip_pop", "bubble_snap"):
        dur = 0.16
        n = int(MASTER_SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        f_sweep = 480.0 + 720.0 * (t / dur)
        sig = np.sin(2 * np.pi * np.cumsum(f_sweep) / MASTER_SR) * np.exp(-22.0 * t) * 0.72
        return _add_room_tail(sig, 0.12), dur

    if variant in ("paper_flick", "ledger_slide", "parchment_snap"):
        dur = 0.26
        n = int(MASTER_SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sig = mk_noise_sweep(dur, 1800, 6400) * 0.75 + np.sin(2 * np.pi * 240.0 * t) * np.exp(-30.0 * t) * 0.28
        return _add_room_tail(sig, 0.14), dur

    if variant in ("gavel_slam", "desk_thud", "crate_bump"):
        dur = 0.30
        n = int(MASTER_SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        body = np.sin(2 * np.pi * 150.0 * np.exp(-10.0 * t) * t) * np.exp(-16.0 * t) * 0.85
        crack = _butter(rng.normal(0, 0.85, n), (700, 3600), "band") * np.exp(-38.0 * t) * 0.52
        return _add_room_tail(body + crack, 0.20), dur

    if variant in ("sub_whoosh", "low_impact_sweep", "taut_bass_whip"):
        dur = 0.24
        n = int(MASTER_SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sub = np.sin(2 * np.pi * np.cumsum(145.0 - 95.0 * t / dur) / MASTER_SR) * np.sin(np.pi * t / dur) * 0.75
        air = mk_noise_sweep(dur, 420, 2100) * 0.45
        return _add_room_tail(sub + air, 0.18), dur

    if variant in ("wood_clack", "hinge_creak_snap", "shutter_flip"):
        dur = 0.28
        n = int(MASTER_SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        clack = (np.sin(2 * np.pi * 620.0 * t) + 0.5 * np.sin(2 * np.pi * 1240.0 * t)) * np.exp(-28.0 * t) * 0.65
        air = mk_noise_sweep(dur, 1100, 4000) * 0.42
        return _add_room_tail(clack + air, 0.18), dur

    # cash_chime
    dur = 0.52
    n = int(MASTER_SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    f_base = 2200.0 if variant == "coin_ping" else (1760.0 if variant == "register_bell" else 1980.0)
    sig = (0.60 * np.sin(2 * np.pi * f_base * t) + 0.35 * np.sin(2 * np.pi * f_base * 1.5 * t)) * np.exp(-8.0 * t)
    return _add_room_tail(sig, 0.24), dur


class AntiRepeatSfxPicker:
    """Selects procedural SFX variants strictly prohibiting consecutive repeats."""

    def __init__(self, out_dir: Path, seed: int = 13) -> None:
        self.out_dir = out_dir
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.last_variant: str | None = None
        self.counter = 0
        self.seed = seed

    def pick(self, category: str, start_s: float, volume: float = 0.28, track_index: int = 5, tag: str | None = None) -> dict[str, Any]:
        pool = SFX_CATEGORIES.get(category, SFX_CATEGORIES["whip"])
        cands = [v for v in pool if v != self.last_variant] or list(pool)
        choice = cands[self.counter % len(cands)]
        assert choice != self.last_variant or len(pool) <= 1, "Repeated consecutive SFX variant!"
        self.last_variant = choice
        self.counter += 1

        sig, _ = synth_sfx_variant(choice, seed=self.seed + self.counter * 19)
        safe_tag = re.sub(r"[^a-z0-9_]+", "_", (tag or f"sfx_{self.counter:02d}_{choice}").lower())
        wav_path = self.out_dir / f"{safe_tag}.wav"
        dur = _write_stereo_wav(wav_path, sig, peak_limit=0.80)
        return {
            "id": safe_tag.replace("_", "-"),
            "category": category,
            "variant": choice,
            "start": round(float(start_s), 4),
            "duration": round(float(dur), 4),
            "volume": round(float(volume), 3),
            "fade_in": 0.01,
            "fade_out": min(0.07, round(dur * 0.25, 3)),
            "track_index": track_index,
            "rel": f"audio/sfx/{wav_path.name}",
            "path": str(wav_path),
        }


def build_audio(slug: str, skip_asr: bool = False) -> dict[str, Any]:
    """Synthesize locked ElevenLabs eleven_v4 lines (cached), verify ASR, align WhisperX, and build 4-act score + SFX."""
    paths = get_episode_paths(slug)
    manifest_path = paths["root"] / "episode_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing episode_manifest.json: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    dialogue_lines = manifest.get("dialogue", [])
    if not dialogue_lines:
        raise ValueError("episode_manifest.json has no 'dialogue' entries.")

    registry = resolve_cast_registry(manifest)
    assert_voice_cast_lock(dialogue_lines, registry)
    print(f"[BUILD_AUDIO:{slug}] Cast lock verified: { {k: v['voice_id'] for k, v in registry.items()} }")

    el_client = None
    audio_plan = manifest.get("audio_plan", {})
    voice_tempo = float(audio_plan.get("voice_tempo", 1.0))
    compress_pauses = bool(audio_plan.get("compress_internal_pauses", abs(voice_tempo - 1.0) > 1e-3))

    synth_results: list[tuple[np.ndarray, dict[str, Any]]] = []
    cache_hits = 0
    for row in dialogue_lines:
        cid = str(row["character_id"]).strip()
        raw_arr, meta, el_client = _synthesize_line_cached(el_client, paths["audio_cache"], row, registry[cid])
        if meta["cache_hit"]:
            cache_hits += 1
        line_arr = raw_arr
        if compress_pauses:
            line_arr = _compress_internal_pauses_24k(line_arr, min_pause_s=0.14, target_pause_s=0.095)
        line_tempo = float(row.get("tempo", voice_tempo))
        if abs(line_tempo - 1.0) > 1e-3:
            line_arr = _apply_atempo_24k(line_arr, tempo=line_tempo)
        padded = _trim_and_pad_safety(line_arr, pad_head_s=VOICE_PAD_HEAD_S, pad_tail_s=VOICE_PAD_TAIL_S)
        normed = _rms_norm(padded, target_rms=0.142)
        synth_results.append((normed, meta))
    print(f"[BUILD_AUDIO:{slug}] Synthesized {len(synth_results)} segments (cache_hits={cache_hits}, tempo={voice_tempo:.2f}x)")

    # Post-synthesis runtime assertion: verify zero voice swaps occurred
    used_voices: dict[str, set[str]] = {}
    for _arr, meta in synth_results:
        used_voices.setdefault(meta["character_id"], set()).add(meta["voice_id"])
    bad_post = {c: sorted(v) for c, v in used_voices.items() if len(v) != 1}
    if bad_post:
        raise VoiceCastIntegrityError(f"Post-synthesis voice swap detected: {bad_post}")

    # Stitch lines with pre_pause_s buffers
    chunks: list[np.ndarray] = []
    line_segments: list[tuple[dict[str, Any], np.ndarray]] = []
    meta_rows: list[dict[str, Any]] = []
    cursor_samples = 0

    for idx, (row, (arr, synth_meta)) in enumerate(zip(dialogue_lines, synth_results), start=1):
        default_gap = 0.0 if idx == 1 else (0.11 if row["character_id"] != "narrator" else 0.06)
        gap_s = float(row.get("pre_pause_s", default_gap))
        if gap_s > 0 and idx > 1:
            gap_n = int(round(gap_s * VOICE_SR))
            chunks.append(np.zeros(gap_n, dtype=np.float32))
            cursor_samples += gap_n

        start_s = cursor_samples / float(VOICE_SR)
        chunks.append(arr)
        cursor_samples += len(arr)
        end_s = cursor_samples / float(VOICE_SR)

        entry = {
            "line": int(row.get("line", idx)),
            "shot_id": row.get("shot_id"),
            "character_id": synth_meta["character_id"],
            "voice_id": synth_meta["voice_id"],
            "model_id": synth_meta["model_id"],
            "cache_sha256": synth_meta["cache_sha256"],
            "pre_pause_s": round(gap_s, 4),
            "start_s": round(start_s, 4),
            "end_s": round(end_s, 4),
            "text": synth_meta["clean_text"],
            "tts_text": synth_meta["tts_text"],
            "emotion_tag": str(row.get("emotion_tag") or "").strip(),
        }
        meta_rows.append(entry)
        line_segments.append((entry, arr))

    full_voice = np.concatenate(chunks)
    # Trim final post-speech silence strictly <= 0.04s (keeping 0.025s clean release)
    active_all = np.where(np.abs(full_voice) > 0.004)[0]
    if active_all.size > 0:
        keep_tail_s = min(0.025, MAX_POST_SPEECH_TAIL_S - 0.012)
        end_trim = min(len(full_voice), int(active_all[-1]) + int(VOICE_SR * keep_tail_s))
        full_voice = full_voice[:end_trim]
        final_end = round(len(full_voice) / float(VOICE_SR), 4)
        meta_rows[-1]["end_s"] = final_end
        line_segments[-1][0]["end_s"] = final_end

    voice_dur_s = round(len(full_voice) / float(VOICE_SR), 4)
    voice_wav = paths["audio"] / "voice.wav"
    sf.write(str(voice_wav), full_voice, VOICE_SR, subtype="PCM_16")

    audition_mp3 = paths["review"] / "voice_audition.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(voice_wav), "-ar", "44100", "-ac", "2", "-b:a", "192k", str(audition_mp3)],
        check=True,
    )

    meta_json = paths["audio"] / "voice_lines_meta.json"
    meta_json.write_text(
        json.dumps({"slug": slug, "sample_rate": VOICE_SR, "duration_s": voice_dur_s, "lines": meta_rows}, indent=2),
        encoding="utf-8",
    )

    asr_info = None
    if not skip_asr:
        asr_info = verify_asr_pronunciation(voice_wav, meta_rows)

    caps_payload = align_lines_whisperx(line_segments, total_dur_s=voice_dur_s, fps=FPS)
    captions_json = paths["audio"] / "captions.json"
    captions_json.write_text(json.dumps(caps_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Synchronize shots cleanly to 30fps frame boundaries inside inter-shot gaps (ensuring >= 6 frames visibility per word)
    shots = manifest.get("shots", [])
    words_list = caps_payload.get("words", [])
    last_word_end = float(words_list[-1]["end"]) if words_list else voice_dur_s

    cuts: list[float] = []
    if shots:
        cursor_f = 0
        for s_idx, sh in enumerate(shots):
            sid = str(sh["id"])
            shot_lines = [r for r in meta_rows if r.get("shot_id") == sid]
            shot_words = [w for w in words_list if w.get("shot_id") == sid]

            if s_idx == len(shots) - 1:
                target_end = max(voice_dur_s, last_word_end + 0.015)
                n_frames = max(int(FPS * 1.0), int(math.ceil(target_end * FPS)) - cursor_f)
                while (cursor_f + n_frames) / float(FPS) - last_word_end > 0.045 and n_frames > 15:
                    n_frames -= 1
                while (cursor_f + n_frames) / float(FPS) < last_word_end + 0.004:
                    n_frames += 1
            elif s_idx + 1 < len(shots):
                next_sid = str(shots[s_idx + 1]["id"])
                next_lines = [r for r in meta_rows if r.get("shot_id") == next_sid]
                next_words = [w for w in words_list if w.get("shot_id") == next_sid]

                prev_line_end = float(shot_lines[-1]["end_s"]) if shot_lines else (cursor_f / float(FPS) + 2.0)
                next_line_start = float(next_lines[0]["start_s"]) if next_lines else (prev_line_end + 0.08)
                earliest_next_w = float(next_words[0]["start"]) if next_words else next_line_start
                last_prev_w_start_f = int(shot_words[-1]["startFrame"]) if shot_words else cursor_f

                # Place cut in the silence gap between prev shot and next shot; preserve >= 6 frames after last word start
                min_cut_f = max(cursor_f + int(FPS * 0.8), last_prev_w_start_f + 7)
                max_cut_f = max(min_cut_f, int(math.floor((earliest_next_w - 0.015) * FPS)))
                ideal_cut_s = 0.5 * (prev_line_end + earliest_next_w)
                if sid == str(manifest.get("audio_plan", {}).get("climax_dropout_shot_id", "shot_13")):
                    # Put climax cut right at the end of the ~1s pre-drop silence before Shot 14 hits
                    ideal_cut_s = earliest_next_w - 0.035
                ideal_f = int(round(ideal_cut_s * FPS))
                cut_f = max(min_cut_f, min(max_cut_f, ideal_f))
                n_frames = max(15, cut_f - cursor_f)
            else:
                n_frames = max(30, int(round(float(sh.get("duration", 2.5)) * FPS)))

            sh["start"] = round(cursor_f / float(FPS), 4)
            sh["duration"] = round(n_frames / float(FPS), 4)
            if s_idx > 0:
                cut_s = round(cursor_f / float(FPS), 4)
                sh["cutAt"] = cut_s
                cuts.append(cut_s)
            cursor_f += n_frames

        story_dur = round(cursor_f / float(FPS), 4)
        has_thumb = bool(manifest.get("has_thumbnail", True))
        total_dur = round(story_dur + (0.100 if has_thumb else 0.0), 4)
        manifest["cuts"] = cuts
        manifest["story_dur"] = story_dur
        manifest["total_dur"] = total_dur
    else:
        story_dur = voice_dur_s
        total_dur = round(story_dur + 0.100, 4)

    # 4-Act Score timing aligned to cuts and climax dropout
    act1_shot_end_idx = int(audio_plan.get("act1_shots", 3))
    act1_end = cuts[min(len(cuts) - 1, max(0, act1_shot_end_idx - 1))] if cuts else story_dur * 0.25

    dropout_dur = max(ACT3_DROPOUT_MIN_S, min(ACT3_DROPOUT_MAX_S, float(audio_plan.get("climax_dropout_s", ACT3_DROPOUT_S))))
    climax_shot_id = str(audio_plan.get("climax_dropout_shot_id", "shot_13"))
    climax_idx = next((i for i, s in enumerate(shots) if str(s["id"]) == climax_shot_id), None)
    if climax_idx is not None and climax_idx + 1 < len(shots):
        shot14_cut = float(shots[climax_idx + 1]["start"])
        dropout_end = round(shot14_cut - 0.02, 3)
        dropout_start = round(dropout_end - dropout_dur, 3)
        act4_drop = round(shot14_cut, 3)
    else:
        dropout_end = round(story_dur * 0.70, 3)
        dropout_start = round(max(act1_end + 0.2, dropout_end - dropout_dur), 3)
        act4_drop = round(dropout_end + 0.02, 3)

    crisis_mood = str(audio_plan.get("crisis_mood", "minor_ticking_tension"))
    bgm_wav = paths["audio"] / "bed_bgm.wav"
    bgm_info = synthesize_4act_score_v3(
        total_dur=total_dur,
        voice_wav=voice_wav,
        out_wav=bgm_wav,
        act1_end=act1_end,
        dropout_start=dropout_start,
        dropout_end=dropout_end,
        act4_drop=act4_drop,
        crisis_mood=crisis_mood,
    )

    # Anti-Repeat Transition & Story SFX (quiet inside the 1.3-1.5s dropout)
    picker = AntiRepeatSfxPicker(paths["sfx"], seed=29)
    sfx_list: list[dict[str, Any]] = []
    whip_cats = ["whip", "paper_slide", "bass_swipe", "wood_thump", "sign_flip"]
    for idx, c in enumerate(cuts, start=1):
        if abs(c - act4_drop) < 0.08 or (dropout_start - 0.15 <= c <= dropout_end + 0.05):
            continue
        cat = whip_cats[(idx - 1) % len(whip_cats)]
        sfx_list.append(picker.pick(cat, max(0.0, float(c) - 0.065), volume=0.20, track_index=6, tag=f"sfx_whip_{idx:02d}"))

    shot_map = {str(s["id"]): s for s in shots}
    for idx, cue in enumerate(audio_plan.get("sfx_cues", []), start=1):
        target_shot = str(cue.get("shot_id", ""))
        if cue.get("in_climax_gap"):
            picked = picker.pick(
                str(cue.get("category", "heartbeat_thump")),
                0.0,
                volume=float(cue.get("volume", 0.28)),
                track_index=int(cue.get("track_index", 5)),
                tag=str(cue.get("tag", f"sfx_cue_{idx:02d}")),
            )
            picked["start"] = round(max(0.0, dropout_end - float(picked["duration"]) - 0.05), 4)
            sfx_list.append(picked)
            continue
        if cue.get("end_before_shot_end_s") is not None and target_shot in shot_map:
            picked = picker.pick(
                str(cue.get("category", "shutter_burst")),
                0.0,
                volume=float(cue.get("volume", 0.30)),
                track_index=int(cue.get("track_index", 5)),
                tag=str(cue.get("tag", f"sfx_cue_{idx:02d}")),
            )
            shot_end = float(shot_map[target_shot]["start"]) + float(shot_map[target_shot]["duration"])
            picked["start"] = round(max(0.0, shot_end - float(picked["duration"]) - float(cue["end_before_shot_end_s"])), 4)
            sfx_list.append(picked)
            continue
        if cue.get("end_before_dropout"):
            picked = picker.pick(
                str(cue.get("category", "shutter_burst")),
                0.0,
                volume=float(cue.get("volume", 0.30)),
                track_index=int(cue.get("track_index", 5)),
                tag=str(cue.get("tag", f"sfx_cue_{idx:02d}")),
            )
            picked["start"] = round(max(0.0, dropout_start - float(picked["duration"]) - 0.04), 4)
            sfx_list.append(picked)
            continue
        if target_shot and target_shot in shot_map:
            start_s = float(shot_map[target_shot]["start"]) + float(cue.get("offset_s", 0.12))
        else:
            start_s = float(cue.get("start", 0.0))
        sfx_list.append(
            picker.pick(
                str(cue.get("category", "paper_slide")),
                max(0.0, start_s),
                volume=float(cue.get("volume", 0.30)),
                track_index=int(cue.get("track_index", 5)),
                tag=str(cue.get("tag", f"sfx_cue_{idx:02d}")),
            )
        )

    # Sync HUD windows cleanly to their bound shot windows (~0.10s clearance before cut)
    for hud in manifest.get("huds", []):
        sid = str(hud.get("shot_id", ""))
        if sid and sid in shot_map:
            sh = shot_map[sid]
            st = float(sh["start"]) + float(hud.get("offset_s", 0.04))
            dur = max(0.45, float(sh["duration"]) - float(hud.get("offset_s", 0.04)) - 0.10)
            hud["start"] = round(st, 4)
            hud["duration"] = round(dur, 4)

    manifest["audio"] = {
        "voice_rel": "audio/voice.wav",
        "voice_dur": voice_dur_s,
        "bgm_rel": "audio/bed_bgm.wav",
        "dropout_start": bgm_info["dropout_start"],
        "dropout_end": bgm_info["dropout_end"],
        "act4_drop": bgm_info["act4_drop"],
        "sfx": sfx_list,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "slug": slug,
        "voice_wav": str(voice_wav),
        "voice_audition_mp3": str(audition_mp3),
        "captions_json": str(captions_json),
        "bgm_wav": str(bgm_wav),
        "voice_dur": voice_dur_s,
        "story_dur": story_dur,
        "total_dur": total_dur,
        "cache_hits": cache_hits,
        "asr": asr_info,
        "bgm": bgm_info,
        "sfx_count": len(sfx_list),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Engine v3 ElevenLabs eleven_v4 audio spine, WhisperX, and 4-act score.")
    parser.add_argument("--slug", required=True)
    parser.add_argument("--skip-asr", action="store_true")
    args = parser.parse_args()

    res = build_audio(slug=args.slug, skip_asr=args.skip_asr)
    print("[V3_BUILD_AUDIO DONE]", json.dumps(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
