#!/usr/bin/env python3
"""Prepare untouched v1 audio & WhisperX captions cleanly for engine_v2 (HyperFrames)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
V2_ROOT = Path(__file__).resolve().parent.parent
V1_PUBLIC = REPO_ROOT / "video-engine" / "public"
V2_ASSETS = V2_ROOT / "assets"
V2_AUDIO = V2_ASSETS / "audio"
V2_COMPS = V2_ROOT / "compositions"

SENTENCE_END_RE = re.compile(r"[.!?][\"')\]]*$")
SHOT_CUTS_SEC = [0.0, 4.3333, 7.9667, 10.00]


def build_caption_pages(words: list[dict]) -> list[list[dict]]:
    pages: list[list[dict]] = []
    current: list[dict] = []
    char_count = 0
    for w in words:
        if float(w["start"]) >= 9.95:
            break
        trimmed = w["word"].strip()
        clean_len = len(trimmed)
        if len(current) >= 3 or (len(current) >= 2 and char_count + clean_len > 14):
            pages.append(current)
            current = []
            char_count = 0
        current.append(w)
        char_count += clean_len + 1
        if SENTENCE_END_RE.search(trimmed):
            pages.append(current)
            current = []
            char_count = 0
    if current:
        pages.append(current)
    return pages


def slice_audio_clip(src: Path, dst: Path, start: float, dur: float) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{dur:.3f}",
            "-i",
            str(src),
            "-ar",
            "48000",
            "-ac",
            "2",
            str(dst),
        ],
        check=True,
    )


def build_ambient_bed(voice_clip: Path, dst: Path, dur: float = 10.0) -> None:
    """Loop/mix v1 ocean_tension_bed + naval_suspense_bgm and sidechain-duck under narration."""
    bed_src = V1_PUBLIC / "sfx" / "ocean_tension_bed.wav"
    bgm_src = V1_PUBLIC / "sfx" / "naval_suspense_bgm.wav"
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-stream_loop",
            "-1",
            "-i",
            str(bed_src),
            "-stream_loop",
            "-1",
            "-i",
            str(bgm_src),
            "-i",
            str(voice_clip),
            "-filter_complex",
            (
                f"[0:a]volume=0.58[a0];[1:a]volume=0.44[a1];"
                f"[a0][a1]amix=inputs=2:duration=first,atrim=0:{dur:.3f}[bed];"
                f"[2:a]atrim=0:{dur:.3f}[sc];"
                f"[bed][sc]sidechaincompress=threshold=0.015:ratio=4.5:attack=25:release=220,"
                f"afade=t=in:st=0:d=0.08,afade=t=out:st={dur-0.18:.3f}:d=0.18"
            ),
            "-ar",
            "48000",
            "-ac",
            "2",
            str(dst),
        ],
        check=True,
    )


def generate_captions_html(pages: list[list[dict]], out_path: Path) -> None:
    """Generate HyperFrames sub-composition for safe-zone karaoke captions."""
    groups_html: list[str] = []
    tween_lines: list[str] = []

    for p_idx, page in enumerate(pages):
        p_start = max(0.15, float(page[0]["start"]))
        p_end = min(9.98, float(page[-1]["end"]) + 0.08)
        for cut in SHOT_CUTS_SEC[1:]:
            if float(page[0]["start"]) < cut <= p_end:
                p_end = min(p_end, cut - 0.02)
        if p_end - p_start < 0.22:
            continue

        enter_dur = min(0.08, (p_end - p_start) * 0.25)
        exit_dur = min(0.08, (p_end - p_start) * 0.25)
        fade_at = p_end - exit_dur - 0.01

        spans = []
        for w_idx, w in enumerate(page):
            word_txt = w["word"].strip().upper()
            span_id = f"cap-w-{p_idx}-{w_idx}"
            spans.append(f'<span id="{span_id}" class="cap-word">{word_txt}</span>')
            ws = max(p_start, float(w["start"]))
            we = min(fade_at - 0.07, float(w["end"]))
            if we > ws + 0.06:
                tween_lines.append(
                    f'tl.to("#{span_id}", {{ color: "#FACC15", scale: 1.07, duration: 0.05, ease: "power2.out" }}, {ws:.3f});'
                )
                tween_lines.append(
                    f'tl.to("#{span_id}", {{ color: "#FFFFFF", scale: 1.0, duration: 0.05 }}, {we:.3f});'
                )

        gid = f"cap-g-{p_idx}"
        groups_html.append(f'    <div id="{gid}" class="cap-group">{"".join(spans)}</div>')
        tween_lines.append(
            f'tl.set("#{gid}", {{ visibility: "visible", opacity: 0 }}, {max(0, p_start - 0.02):.3f});'
        )
        tween_lines.append(
            f'tl.fromTo("#{gid}", {{ opacity: 0, y: 10 }}, {{ opacity: 1, y: 0, duration: {enter_dur:.3f}, ease: "power2.out" }}, {p_start:.3f});'
        )
        tween_lines.append(
            f'tl.to("#{gid}", {{ opacity: 0, duration: {exit_dur:.3f}, ease: "power2.in" }}, {fade_at:.3f});'
        )
        tween_lines.append(
            f'tl.set("#{gid}", {{ opacity: 0, visibility: "hidden" }}, {p_end:.3f});'
        )

    joined_groups = "\n".join(groups_html)
    joined_tweens = "\n    ".join(tween_lines)

    html = f"""<!doctype html>
<html lang="en">
<template>
  <style>
    #root {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      font-family: 'Montserrat', sans-serif;
    }}
    .cap-layer {{
      position: absolute;
      left: 0;
      right: 0;
      bottom: 690px;
      padding: 0 205px 0 165px;
      overflow: visible;
      text-align: center;
    }}
    .cap-group {{
      position: absolute;
      left: 165px;
      right: 205px;
      bottom: 0;
      visibility: hidden;
      opacity: 0;
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      align-items: center;
      gap: 10px 22px;
      overflow: visible;
    }}
    .cap-word {{
      display: inline-block;
      font-size: 48px;
      font-weight: 900;
      line-height: 1.15;
      color: #ffffff;
      -webkit-text-stroke: 8px #000000;
      paint-order: stroke fill;
      text-shadow: 0 5px 0 #000000, 0 10px 22px rgba(0, 0, 0, 0.92);
    }}
  </style>
  <div id="root" data-composition-id="captions_track" data-width="1080" data-height="1920">
    <div id="captions-layer" class="cap-layer clip" data-start="0" data-duration="10" data-track-index="0">
{joined_groups}
    </div>
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});
    {joined_tweens}
    window.__timelines["captions_track"] = tl;
  </script>
</template>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")


def main() -> int:
    captions = json.loads((V1_PUBLIC / "audio" / "captions.json").read_text(encoding="utf-8"))
    pages = build_caption_pages(captions["words"])
    # Strict sentence-boundary check
    for pg in pages:
        joined = " ".join(w["word"].strip() for w in pg)
        if re.search(r"[.!?][\"')\]]*\s+\S+", joined):
            raise RuntimeError(f"Sentence boundary violation in page: {joined}")
    print(f"[V2 PREP] Built {len(pages)} strict sentence-boundary caption pages (0 violations)")

    generate_captions_html(pages, V2_COMPS / "captions.html")
    voice_out = V2_AUDIO / "voice_10s.wav"
    slice_audio_clip(V1_PUBLIC / "audio" / "voice.wav", voice_out, 0.0, 10.0)
    build_ambient_bed(voice_out, V2_AUDIO / "bed_bgm_10s.wav", 10.0)

    for src_name, dst_name, dur in [
        ("teaser_snap_riser.wav", "sfx_riser.wav", 0.38),
        ("foghorn_drone.wav", "sfx_foghorn.wav", 2.8),
        ("propeller_hum.wav", "sfx_propeller.wav", 2.5),
        ("sonar_ping.wav", "sfx_sonar.wav", 0.95),
        ("hull_creak_wind.wav", "sfx_creak.wav", 1.9),
    ]:
        slice_audio_clip(V1_PUBLIC / "sfx" / src_name, V2_AUDIO / dst_name, 0.0, dur)
    print(f"[V2 PREP] Wrote sliced v1 audio stems to {V2_AUDIO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
