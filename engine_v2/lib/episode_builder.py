"""Isolated per-episode workspace scaffolding, safe-zone captions, upper HUD cards, and HyperFrames index builder."""

from __future__ import annotations

import html as html_lib
import json
import re
from pathlib import Path
from typing import Any

V2_ROOT = Path(__file__).resolve().parent.parent
SENTENCE_END_RE = re.compile(r"[.!?][\"')\]]*$")
NUMBER_TOKEN_RE = re.compile(r"^[$€£]?\d+(?:[.,]\d+)?%?$")
UNIT_FOLLOW_RE = re.compile(r"^(cents?|dollars?|percent|million|billion|thousand|years?|days?|hours?|miles?|tons?|kg|lbs?)[.,!?\"']*$", re.IGNORECASE)
THUMB_TAIL_FRAMES = 3
THUMB_TAIL_SEC = THUMB_TAIL_FRAMES / 30.0


def ensure_episode_dirs(slug: str, base_root: Path | None = None) -> dict[str, Path]:
    """Create isolated directory tree engine_v2/episodes/<slug>/... without touching shared/ep02 dirs."""
    root = (base_root or V2_ROOT) / "episodes" / slug
    paths = {
        "root": root,
        "clips": root / "clips",
        "lemo_scenes": root / "lemo_scenes",
        "audio": root / "audio",
        "compositions": root / "compositions",
        "assets": root / "assets",
        "meta": root / "meta",
        "lib": root / "lib",
    }
    for p in paths.values():
        p.mkdir(parents=True, exist_ok=True)
    # Sync self-contained HyperFrames config & transitions library into isolated episode workspace
    import shutil
    hf_src = V2_ROOT / "hyperframes.json"
    if hf_src.exists() and not (root / "hyperframes.json").exists():
        shutil.copyfile(hf_src, root / "hyperframes.json")
    tr_src = V2_ROOT / "lib" / "transitions.js"
    if tr_src.exists():
        shutil.copyfile(tr_src, paths["lib"] / "transitions.js")
    return paths


def _clean_caption_word(raw: str) -> str:
    return (
        raw.strip()
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2018", "'")
        .replace("\u2019", "'")
    )


def build_caption_pages(words: list[dict[str, Any]], max_dur: float) -> list[list[dict[str, Any]]]:
    """Group timed words into 1-3 word non-orphaned caption pages respecting sentence ends and number+unit pairs."""
    trimmed_words = [
        (w, _clean_caption_word(str(w["word"])))
        for w in words
        if float(w["start"]) < max_dur - 0.015 and _clean_caption_word(str(w["word"]))
    ]
    pages: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    char_count = 0

    for i, (w, trimmed) in enumerate(trimmed_words):
        clean_len = len(trimmed)
        next_trimmed = trimmed_words[i + 1][1] if i + 1 < len(trimmed_words) else ""

        # Anti-orphan rule 1: don't strand a number at the end of a 2-word page when next token is its unit
        is_number_before_unit = bool(NUMBER_TOKEN_RE.match(trimmed) and UNIT_FOLLOW_RE.match(next_trimmed))
        avoid_orphan_end = (
            len(current) == 2
            and not SENTENCE_END_RE.search(trimmed)
            and (bool(SENTENCE_END_RE.search(next_trimmed)) or is_number_before_unit)
        )
        # Anti-orphan rule 2: if current has 1 word and adding number+unit would fit better on next page
        split_before_num_unit = (
            len(current) >= 2
            and is_number_before_unit
        )

        if (
            len(current) >= 3
            or avoid_orphan_end
            or split_before_num_unit
            or (len(current) >= 2 and char_count + clean_len > 14 and not UNIT_FOLLOW_RE.match(trimmed))
        ):
            pages.append(current)
            current = []
            char_count = 0

        w_copy = dict(w)
        w_copy["word"] = trimmed
        current.append(w_copy)
        char_count += clean_len + 1

        if SENTENCE_END_RE.search(trimmed):
            pages.append(current)
            current = []
            char_count = 0

    if current:
        pages.append(current)

    # Rebalance pages so no page ends on a brief word (<0.20s before next page)
    min_tail_gap = 0.205
    for _pass in range(len(pages) * 2 + 4):
        changed = False
        i = 0
        while i + 1 < len(pages):
            pg = pages[i]
            nxt = pages[i + 1]
            if SENTENCE_END_RE.search(pg[-1]["word"]):
                i += 1
                continue
            gap_last = float(nxt[0]["start"]) - 0.015 - float(pg[-1]["start"])
            if gap_last >= min_tail_gap:
                i += 1
                continue

            if len(pg) + len(nxt) <= 3:
                pages[i : i + 2] = [pg + nxt]
                changed = True
                break
            elif len(pg) >= 2 and len(nxt) < 3:
                cand_prev_gap = float(pg[-1]["start"]) - 0.015 - float(pg[-2]["start"])
                if cand_prev_gap >= min_tail_gap or len(pg) == 3:
                    nxt.insert(0, pg.pop())
                    changed = True
                    break
            elif len(pg) == 2 and len(nxt) >= 2:
                # Pull first word of nxt into pg when nxt has >=2 words so pg ends on a longer word
                pg.append(nxt.pop(0))
                changed = True
                break
            elif len(pg) == 1 and len(nxt) < 3:
                nxt.insert(0, pg[0])
                pages.pop(i)
                changed = True
                break
            elif len(nxt) == 3 and not SENTENCE_END_RE.search(nxt[-1]["word"]):
                merged = pg + nxt
                if len(merged) == 6:
                    pages[i : i + 2] = [merged[:2], merged[2:4], merged[4:6]]
                elif len(merged) == 5:
                    pages[i : i + 2] = [merged[:2], merged[2:5]]
                else:
                    pages[i : i + 2] = [merged[:2], merged[2:]]
                changed = True
                break
            elif len(pg) >= 2 and len(nxt) == 3 and SENTENCE_END_RE.search(nxt[-1]["word"]):
                merged = pg + nxt
                pages[i : i + 2] = [merged[:2], merged[2:4], merged[4:]]
                changed = True
                break
            i += 1
        if not changed:
            break

    return [pg for pg in pages if pg]


def generate_captions_html(
    words: list[dict[str, Any]],
    cuts: list[float],
    story_dur: float,
    out_path: Path,
    comp_id: str = "captions_track",
    bottom_px: int = 690,
) -> dict[str, Any]:
    """Generate zero-lag safe-zone HyperFrames caption overlay HTML with 28% scrim & balanced cut clamping."""
    pages = build_caption_pages(words, story_dur)
    if not pages:
        raise ValueError("Cannot generate captions HTML: zero caption pages within story_dur.")

    groups_html: list[str] = []
    tween_lines: list[str] = []
    min_word_vis = 999.0

    prev_page_end = -0.020
    for p_idx, page in enumerate(pages):
        is_sent_end = bool(SENTENCE_END_RE.search(page[-1]["word"].strip()))
        post_hold = 0.34 if is_sent_end else 0.08
        raw_start = max(0.0, float(page[0]["start"]), prev_page_end + 0.015)
        raw_end = min(story_dur - 0.015, float(page[-1]["end"]) + post_hold)

        if p_idx + 1 < len(pages):
            next_start = float(pages[p_idx + 1][0]["start"])
            # Ensure even the last word of a page stays visible >= 0.185s (nudge next page by <=1 frame only if needed)
            min_end_for_last = max(raw_start, float(page[-1]["start"])) + 0.185
            if next_start - 0.015 < min_end_for_last:
                raw_end = max(raw_end, min_end_for_last)
            else:
                raw_end = min(raw_end, next_start - 0.015)

        for cut in cuts:
            if raw_start < cut <= raw_end:
                raw_end = min(raw_end, cut - 0.015)

        p_start = max(0.0, raw_start)
        p_end = max(p_start + 0.185, raw_end)
        p_end = min(p_end, story_dur - 0.01)
        prev_page_end = p_end

        exit_dur = min(0.05, (p_end - p_start) * 0.18)
        fade_at = max(p_start + 0.05, p_end - exit_dur - 0.005)

        spans: list[str] = []
        for w_idx, w in enumerate(page):
            word_txt = html_lib.escape(w["word"].strip().upper())
            span_id = f"cap-w-{p_idx}-{w_idx}"
            spans.append(f'<span id="{span_id}" class="cap-word">{word_txt}</span>')

            ws = max(p_start, float(w["start"]))
            extra_hl = 0.22 if (is_sent_end and w_idx == len(page) - 1) else 0.0
            we = min(fade_at - 0.035, max(ws + 0.04, float(w["end"]) + extra_hl))
            vis_dur = max(0.0, min(fade_at, float(w["end"]) + extra_hl) - ws)
            min_word_vis = min(min_word_vis, max(vis_dur, p_end - ws))

            if we >= ws + 0.035 and p_end - ws >= 0.06:
                tween_lines.append(
                    f'tl.to("#{span_id}", {{ color: "#FACC15", scale: 1.07, duration: 0.02, ease: "power2.out" }}, {ws:.3f});'
                )
                tween_lines.append(
                    f'tl.to("#{span_id}", {{ color: "#FFFFFF", scale: 1.0, duration: 0.03 }}, {we:.3f});'
                )

        gid = f"cap-g-{p_idx}"
        groups_html.append(f'    <div id="{gid}" class="cap-group">{"".join(spans)}</div>')
        tween_lines.append(f'tl.set("#{gid}", {{ visibility: "visible", opacity: 1 }}, {p_start:.3f});')
        tween_lines.append(
            f'tl.fromTo("#{gid}", {{ opacity: 1, scale: 0.94, y: 4 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.045, ease: "power3.out" }}, {p_start:.3f});'
        )
        tween_lines.append(
            f'tl.to("#{gid}", {{ opacity: 0, duration: {exit_dur:.3f}, ease: "power2.in" }}, {fade_at:.3f});'
        )
        tween_lines.append(f'tl.set("#{gid}", {{ opacity: 0, visibility: "hidden" }}, {p_end:.3f});')

    joined_groups = "\n".join(groups_html)
    joined_tweens = "\n    ".join(tween_lines)

    html = f"""<!doctype html>
<html lang="en">
<template>
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; font-family: 'Montserrat', sans-serif; }}
    .cap-scrim {{
      position: absolute; left: 0; right: 0; bottom: 570px; height: 360px;
      background: linear-gradient(180deg, rgba(4, 11, 22, 0.0) 0%, rgba(4, 11, 22, 0.28) 38%, rgba(4, 11, 22, 0.28) 72%, rgba(4, 11, 22, 0.0) 100%);
    }}
    .cap-layer {{ position: absolute; left: 0; right: 0; bottom: {bottom_px}px; padding: 0 205px 0 165px; overflow: visible; text-align: center; }}
    .cap-group {{
      position: absolute; left: 165px; right: 205px; bottom: 0; visibility: hidden; opacity: 0;
      display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 10px 22px; overflow: visible;
    }}
    .cap-word {{
      display: inline-block; font-size: 48px; font-weight: 900; line-height: 1.15; color: #ffffff;
      -webkit-text-stroke: 8px #000000; paint-order: stroke fill;
      text-shadow: 0 5px 0 #000000, 0 10px 22px rgba(0, 0, 0, 0.92);
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="1080" data-height="1920">
    <div class="cap-scrim" data-layout-ignore></div>
    <div id="captions-layer" class="cap-layer clip" data-start="0" data-duration="{story_dur:.4f}" data-track-index="0">
{joined_groups}
    </div>
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});
    {joined_tweens}
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    return {
        "page_count": len(pages),
        "story_dur": round(story_dur, 4),
        "min_word_vis_s": round(min_word_vis, 4),
        "out_path": str(out_path),
    }


def generate_hud_card_html(
    comp_id: str,
    title: str,
    metric: str,
    subtitle: str,
    duration: float,
    out_path: Path,
    accent: str = "#FACC15",
) -> Path:
    """Create an upper-zone HUD glass card (>=28px body font, top=268px, safe left/right margins)."""
    safe_title = html_lib.escape(title)
    safe_metric = html_lib.escape(metric)
    safe_sub = html_lib.escape(subtitle)
    html = f"""<!doctype html>
<html lang="en">
<template>
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; font-family: 'Montserrat', sans-serif; }}
    .hud-zone {{ position: absolute; top: 292px; left: 120px; right: 200px; }}
    .hud-card {{
      border-radius: 22px; padding: 20px 28px;
      background: rgba(6, 12, 26, 0.84);
      backdrop-filter: blur(12px);
      border: 2.5px solid {accent};
      box-shadow: 0 16px 36px rgba(0, 0, 0, 0.48);
      color: #f8fafc;
      opacity: 0;
      transform: translateY(-18px) scale(0.96);
    }}
    .hud-kicker {{ font-size: 28px; font-weight: 800; letter-spacing: 0.08em; color: {accent}; text-transform: uppercase; margin-bottom: 6px; }}
    .hud-metric {{ font-size: 46px; font-weight: 900; line-height: 1.08; color: #ffffff; margin-bottom: 6px; }}
    .hud-sub {{ font-size: 28px; font-weight: 600; line-height: 1.25; color: #cbd5e1; }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="1080" data-height="1920">
    <div id="{comp_id}-zone" class="hud-zone clip" data-start="0" data-duration="{duration:.4f}" data-track-index="0">
      <div id="{comp_id}-card" class="hud-card">
        <div class="hud-kicker">{safe_title}</div>
        <div class="hud-metric">{safe_metric}</div>
        <div class="hud-sub">{safe_sub}</div>
      </div>
    </div>
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});
    tl.to("#{comp_id}-card", {{ opacity: 1, y: 0, scale: 1.0, duration: 0.24, ease: "power3.out" }}, 0.04);
    tl.to("#{comp_id}-card", {{ opacity: 0, y: -12, duration: 0.16, ease: "power2.in" }}, {max(0.3, duration - 0.18):.3f});
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    return out_path


def build_episode_index_html(
    slug: str,
    total_dur: float,
    shots: list[dict[str, Any]],
    audio_manifest: dict[str, Any],
    out_path: Path,
    hud_tracks: list[dict[str, Any]] | None = None,
    captions_src: str = "compositions/captions.html",
    captions_dur: float | None = None,
    thumbnail_rel_src: str | None = None,
    transitions_script_rel: str = "../../lib/transitions.js",
) -> Path:
    """Assemble HyperFrames composition index.html inside episodes/<slug>/ with overshoot camera bridges."""
    story_dur = total_dur - (THUMB_TAIL_SEC if thumbnail_rel_src else 0.0)
    cap_dur = round(captions_dur if captions_dur is not None else story_dur, 4)

    shot_divs: list[str] = []
    bridge_calls: list[str] = []
    for idx, sh in enumerate(shots):
        z = idx + 1
        sid = sh.get("id", f"shot-{idx+1:02d}")
        src = sh["src"]
        st = float(sh["start"])
        dur = float(sh["duration"])
        rate = float(sh.get("playbackRate", 1.0))
        cam_id = f"cam-{idx+1:02d}"
        vid_id = f"vid-{idx+1:02d}"
        shot_divs.append(
            f'        <div id="{cam_id}" class="cam-rig" data-layout-allow-overflow style="z-index: {z};">\n'
            f'          <video id="{vid_id}" class="clip" data-start="{st:.4f}" data-duration="{dur:.4f}" '
            f'data-playback-rate="{rate:.3f}" data-track-index="0" src="{html_lib.escape(src)}" muted playsinline '
            f'style="position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover;"></video>\n'
            f'        </div>'
        )
        if idx > 0:
            kind = sh.get("transitionIn", "whip-right")
            prev_cam = f"#cam-{idx:02d}"
            curr_cam = f"#{cam_id}"
            cut_sec = float(sh.get("cutAt", st + 0.08))
            bridge_calls.append(
                f'        BalsaTransitions.addCameraBridge(tl, "{prev_cam}", "{curr_cam}", {cut_sec:.4f}, "{kind}", {{ overshootFrac: 0.04, bleedScale: 1.10 }});'
            )

    thumb_block = ""
    if thumbnail_rel_src:
        thumb_block = (
            f'\n      <img id="{slug}-thumbnail" class="clip" data-motion-blur="off" '
            f'data-start="{story_dur:.5f}" data-duration="{THUMB_TAIL_SEC + 0.001:.4f}" data-track-index="0" '
            f'src="{html_lib.escape(thumbnail_rel_src)}" alt="{html_lib.escape(slug)}" '
            f'style="position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover; z-index: 99;" />\n'
        )

    hud_blocks = "\n".join(
        f'      <div id="{h["id"]}" data-motion-blur="off" data-composition-id="{h["id"]}" '
        f'data-composition-src="{html_lib.escape(h["src"])}" data-start="{float(h["start"]):.4f}" '
        f'data-duration="{float(h["duration"]):.4f}" data-track-index="1" data-track-kind="graphics" '
        f'data-width="1080" data-height="1920" style="z-index: 25;"></div>'
        for h in (hud_tracks or [])
    )

    audio_tags: list[str] = []
    if audio_manifest.get("voice_rel"):
        vdur = float(audio_manifest.get("voice_dur", story_dur))
        audio_tags.append(
            f'      <audio id="audio-voice" data-start="0" data-duration="{vdur:.4f}" data-track-index="3" data-volume="0.90" src="{html_lib.escape(audio_manifest["voice_rel"])}"></audio>'
        )
    if audio_manifest.get("bgm_rel"):
        audio_tags.append(
            f'      <audio id="audio-bed" data-start="0" data-duration="{total_dur:.4f}" data-track-index="4" data-volume="0.26" data-fade-in="0.03" data-fade-out="0.08" src="{html_lib.escape(audio_manifest["bgm_rel"])}"></audio>'
        )
    for idx, sfx in enumerate(audio_manifest.get("sfx", [])):
        sid = sfx.get("id", f"sfx-{idx+1:02d}")
        st = float(sfx["start"])
        sdur = float(sfx["duration"])
        vol = float(sfx.get("volume", 0.32))
        fi = float(sfx.get("fade_in", 0.01))
        fo = float(sfx.get("fade_out", 0.06))
        t_idx = int(sfx.get("track_index", 5))
        audio_tags.append(
            f'      <audio id="{html_lib.escape(sid)}" data-start="{st:.4f}" data-duration="{sdur:.4f}" '
            f'data-track-index="{t_idx}" data-volume="{vol:.2f}" data-fade-in="{fi:.3f}" data-fade-out="{fo:.3f}" '
            f'src="{html_lib.escape(sfx["rel"])}"></audio>'
        )

    shots_html = "\n".join(shot_divs)
    audio_html = "\n".join(audio_tags)
    bridges_js = "\n".join(bridge_calls)

    index_html = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <script src="{html_lib.escape(transitions_script_rel)}"></script>
    <style>
      :root {{ --ground: #060914; }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: 1080px; height: 1920px; overflow: hidden; background: var(--ground); }}
      #root {{ position: relative; width: 100%; height: 100%; }}
      .cam-rig {{ position: absolute; inset: 0; overflow: hidden; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.4f}" data-width="1080" data-height="1920">
      <div id="video-stage" data-motion-blur="on" data-motion-blur-shutter="240" data-layout-allow-overflow style="position: absolute; inset: 0; overflow: hidden; z-index: 1;">
{shots_html}
      </div>{thumb_block}
{hud_blocks}
      <div id="captions_track" data-motion-blur="off" data-composition-id="captions_track" data-composition-src="{html_lib.escape(captions_src)}" data-start="0" data-duration="{cap_dur:.4f}" data-track-index="2" data-track-kind="captions" data-width="1080" data-height="1920" style="z-index: 35;"></div>
{audio_html}
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      if (window.BalsaTransitions) {{
{bridges_js}
      }}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(index_html, encoding="utf-8")
    return out_path
