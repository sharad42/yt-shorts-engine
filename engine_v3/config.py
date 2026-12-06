"""Centralized configuration, safe-zone constants, locked defaults, and secret hygiene for Engine v3."""

from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import load_dotenv

V3_ROOT = Path(__file__).resolve().parent
REPO_ROOT = V3_ROOT.parent
EPISODES_DIR = V3_ROOT / "episodes"
COMPOSITOR_DIR = V3_ROOT / "compositor"

STYLE_ANCHOR_PATH = REPO_ROOT / "styles" / "caperbox_style_anchor.png"
STYLE_ANCHOR_CANDIDATES = (
    REPO_ROOT / "assets" / "ep03_five_tire_timmy_thumbnail.png",
    REPO_ROOT / "assets" / "ep01_five_tire_timmy_thumbnail.png",
    REPO_ROOT / "assets" / "ep02_thumbnail.png",
    REPO_ROOT / "styles" / "balsa_style_anchor.png",
)

# Load root .env once cleanly without ever printing or echoing secrets
_ENV_PATH = REPO_ROOT / ".env"
if _ENV_PATH.exists():
    load_dotenv(_ENV_PATH, override=False)

# ElevenLabs TTS defaults (locked by character_id; eleven_v4 primary with clean v2 fallback)
ELEVENLABS_DEFAULT_MODEL = "eleven_v4"
ELEVENLABS_FALLBACK_MODEL = "eleven_multilingual_v2"

DEFAULT_CAST_VOICES: dict[str, dict[str, object]] = {
    "narrator": {
        "voice_id": "TX3LPaxmHKxFdv7VOQHJ",  # Liam - Crisp, energetic Shorts storyteller
        "label": "Liam (Crisp Engaging Storyteller)",
        "stability": 0.55,
        "similarity_boost": 0.80,
    },
    "big_rex": {
        "voice_id": "pNInz6obpgDQGcFmaJgB",  # Adam - Deep, dominant, booming corporate boss
        "label": "Adam (Deep Booming Corporate Boss)",
        "stability": 0.25,
        "similarity_boost": 0.78,
    },
    "tim": {
        "voice_id": "bIHbv24MWmeRgasZH58o",  # Will - Relaxed, calm, witty male
        "label": "Will (Calm Witty Male)",
        "stability": 0.50,
        "similarity_boost": 0.82,
    },
}

# Video geometry & HyperFrames timing invariants
WIDTH = 1080
HEIGHT = 1920
FPS = 30
THUMBNAIL_TAIL_FRAMES = 3
THUMBNAIL_TAIL_SEC = THUMBNAIL_TAIL_FRAMES / float(FPS)  # 0.100s

# Whip transition invariants (150ms, 4% overshoot, zero opacity fades/wipes)
WHIP_DURATION_S = 0.150
WHIP_PRE_OVERLAP_S = 0.075
WHIP_OVERSHOOT_FRAC = 0.04
WHIP_BLEED_SCALE = 1.12
ALLOWED_TRANSITIONS = (
    "whip_left_blur",
    "whip_right_blur",
    "whip_up_blur",
    "whip_down_blur",
    "crash_zoom_blur",
)

# Shorts safe-zone invariants
CAPTION_BOTTOM_PX = 540
CAPTION_LEFT_PX = 165
CAPTION_RIGHT_PX = 205
CAPTION_FONT_MIN_PX = 48
CAPTION_STROKE_PX = 8
CAPTION_SCRIM_ALPHA = 0.25
CAPTION_HIGHLIGHT_HEX = "#FACC15"
MIN_WORD_VIS_S = 0.180

HUD_TOP_MIN_PX = 265
HUD_TOP_MAX_PX = 285
HUD_DEFAULT_TOP_PX = 268
HUD_LEFT_MIN_PX = 120
HUD_RIGHT_MIN_PX = 200
HUD_FONT_MIN_PX = 28
HUD_PRE_CUT_GAP_S = 0.100

# Audio & -14 LUFS mastering invariants
VOICE_SR = 24000
MASTER_SR = 48000
VOICE_PAD_HEAD_S = 0.035  # >= 30ms safety head pad prevents first-word clipping
VOICE_PAD_TAIL_S = 0.035  # >= 30ms safety tail pad prevents last-word clipping
MAX_POST_SPEECH_TAIL_S = 0.040
MAX_LOOP_GAP_S = 0.050
MIN_ASR_MATCH_RATIO = 0.90
ASR_CANDIDATE_FLOOR_SHORT = 0.50       # 1-3 words (candidate floor; not proof of pronunciation)
ASR_CANDIDATE_FLOOR_MEDIUM = 0.70      # 4-7 words (candidate floor; not proof of pronunciation)
ASR_CANDIDATE_FLOOR_LONG = 0.80        # >=8 words (candidate floor; not proof of pronunciation)
ASR_BORDERLINE_MARGIN = 0.05           # Flag human-review warning when score < floor + margin

TARGET_LUFS = -14.0
LUFS_TOLERANCE = 1.0
TARGET_TRUE_PEAK_DB = -1.6
MAX_TRUE_PEAK_DB = -0.5

ACT3_DROPOUT_S = 1.50
ACT3_DROPOUT_MIN_S = 1.35
ACT3_DROPOUT_MAX_S = 1.65

# Hardware & CLI safety flags
HYPERFRAMES_PKG = "hyperframes@0.9.102"
HYPERFRAMES_LOW_MEMORY = True
LEMO_WORKERS = 1

# Prompt guardrails for manual Gemini Pro App generation
IMAGE_LAYOUT_GUARDRAILS = (
    "9:16 vertical full-bleed, exact characters and outfits from attached cast sheet, "
    "crisp #090D16 toon outlines, warm amber-gold and deep dark-teal rim lighting, "
    "faces centered in middle 35-60% vertical band, top 20% uncluttered for HUDs, "
    "bottom 38% clear for captions, no borders, no gibberish text"
)
FLOW_MOTION_GUARDRAILS = "No dialogue, no background music, steady camera style, no sudden cuts"


def assert_env_gitignored() -> None:
    """Verify .env is listed in .gitignore so secrets can never be tracked."""
    gi = REPO_ROOT / ".gitignore"
    if not gi.exists():
        raise RuntimeError(".gitignore missing at repository root; refusing to run with secrets.")
    lines = {ln.strip() for ln in gi.read_text(encoding="utf-8").splitlines() if ln.strip()}
    if ".env" not in lines:
        raise RuntimeError(".env MUST be listed in .gitignore for secret hygiene.")


def get_secret(name: str, required: bool = False) -> str | None:
    """Read secret from environment (loaded from .env). Never log or serialize return value."""
    assert_env_gitignored()
    val = os.getenv(name, "").strip()
    if required and not val:
        raise RuntimeError(f"Required secret {name} is missing or empty in root .env.")
    return val or None


def get_episode_paths(slug: str, create: bool = True) -> dict[str, Path]:
    """Return (and optionally create) isolated directory structure under engine_v3/episodes/<slug>/."""
    if not slug or not re.fullmatch(r"[a-zA-Z0-9_-]+", slug):
        raise ValueError(f"Invalid episode slug {slug!r}; use alphanumeric, underscore, or hyphen only.")
    ep_root = EPISODES_DIR / slug
    paths = {
        "root": ep_root,
        "cast": ep_root / "cast",
        "keyframes": ep_root / "keyframes",
        "keyframes_clean": ep_root / "keyframes_clean",
        "i2v_clips": ep_root / "i2v_clips",
        "audio": ep_root / "audio",
        "audio_cache": ep_root / "audio" / "cache",
        "sfx": ep_root / "audio" / "sfx",
        "review": ep_root / "review",
        "assets": ep_root / "assets",
        "lib": ep_root / "lib",
        "qa": ep_root / "qa",
    }
    if create:
        for p in paths.values():
            p.mkdir(parents=True, exist_ok=True)
    return paths
