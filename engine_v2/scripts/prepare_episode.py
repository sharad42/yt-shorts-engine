#!/usr/bin/env python3
"""Scaffold an isolated episode workspace, captions, HUD overlays, thumbnail, and HyperFrames index.html."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

V2_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = V2_ROOT.parent
if str(V2_ROOT) not in sys.path:
    sys.path.insert(0, str(V2_ROOT))

from lib.episode_builder import (  # noqa: E402
    THUMB_TAIL_SEC,
    build_episode_index_html,
    ensure_episode_dirs,
    generate_captions_html,
    generate_hud_card_html,
)
from scripts.prepare_thumbnail import prepare_thumbnail  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare isolated Path B episode composition & optional HyperFrames render.")
    parser.add_argument("--slug", required=True, help="Episode slug (engine_v2/episodes/<slug>).")
    parser.add_argument("--manifest", type=Path, help="Optional episode_manifest.json describing shots, cuts, HUDs, audio.")
    parser.add_argument("--captions-json", type=Path, help="Path to WhisperX captions JSON (defaults to audio/captions.json).")
    parser.add_argument("--thumbnail", default="SKIP", help="'SKIP' or exact path to episode 9:16 thumbnail image.")
    parser.add_argument("--no-heal-thumbnail", action="store_true", help="Disable corner sparkle inpaint on thumbnail.")
    parser.add_argument("--render-out", type=Path, help="If set, runs hyperframes check & render (--low-memory-mode) to this MP4.")
    args = parser.parse_args()

    dirs = ensure_episode_dirs(args.slug)
    ep_root = dirs["root"]

    thumb_rel: str | None = None
    if args.thumbnail.strip().upper() != "SKIP":
        src_thumb = Path(args.thumbnail)
        if not src_thumb.is_absolute():
            src_thumb = (REPO_ROOT / src_thumb).resolve()
        thumb_info = prepare_thumbnail(
            slug=args.slug,
            src=src_thumb,
            heal_sparkle=not args.no_heal_thumbnail,
        )
        print(f"[PREPARE_EPISODE THUMB] {json.dumps(thumb_info)}")
        thumb_rel = "assets/thumbnail.png"

    if args.manifest is None:
        print(f"[EPISODE SCAFFOLDED] {ep_root}")
        return 0

    manifest_path = args.manifest if args.manifest.is_absolute() else (REPO_ROOT / args.manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    total_dur = float(manifest["total_dur"])
    story_dur = total_dur - (THUMB_TAIL_SEC if thumb_rel else 0.0)
    cuts = [float(c) for c in manifest.get("cuts", [])]

    cap_path = args.captions_json or (dirs["audio"] / "captions.json")
    if not cap_path.is_absolute():
        cap_path = (REPO_ROOT / cap_path).resolve()
    cap_data = json.loads(cap_path.read_text(encoding="utf-8"))
    words = cap_data.get("words", [])
    cap_stats = generate_captions_html(
        words=words,
        cuts=cuts,
        story_dur=story_dur,
        out_path=dirs["compositions"] / "captions.html",
    )

    hud_tracks: list[dict] = []
    for h in manifest.get("huds", []):
        comp_id = h["id"]
        rel_hud = f"compositions/{comp_id}.html"
        generate_hud_card_html(
            comp_id=comp_id,
            title=h["title"],
            metric=h["metric"],
            subtitle=h["subtitle"],
            duration=float(h["duration"]),
            out_path=dirs["compositions"] / f"{comp_id}.html",
            accent=h.get("accent", "#FACC15"),
        )
        hud_tracks.append({"id": comp_id, "src": rel_hud, "start": h["start"], "duration": h["duration"]})

    audio_manifest = manifest.get("audio", {})
    idx_path = build_episode_index_html(
        slug=args.slug,
        total_dur=total_dur,
        shots=manifest["shots"],
        audio_manifest=audio_manifest,
        out_path=ep_root / "index.html",
        hud_tracks=hud_tracks,
        captions_src="compositions/captions.html",
        captions_dur=cap_stats["story_dur"],
        thumbnail_rel_src=thumb_rel,
        transitions_script_rel="lib/transitions.js",
    )
    print(f"[PREPARE_EPISODE] index={idx_path} captions={cap_stats['page_count']} pages min_word_vis={cap_stats['min_word_vis_s']}s")

    if args.render_out is not None:
        npx_cmd = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
        out_mp4 = args.render_out if args.render_out.is_absolute() else (REPO_ROOT / args.render_out).resolve()
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [npx_cmd, "--yes", "hyperframes@0.9.102", "check", "--no-cache", "--strict", "--safe-zone", "shorts"],
            cwd=str(ep_root),
            check=True,
        )
        subprocess.run(
            [
                npx_cmd,
                "--yes",
                "hyperframes@0.9.102",
                "render",
                "--low-memory-mode",
                "--fps",
                "30",
                "--output",
                str(out_mp4),
            ],
            cwd=str(ep_root),
            check=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
