#!/usr/bin/env python3
"""Export copy-paste Gemini Pro App prompt pack & optional Shot 1 Flow prompt (ZERO API calls)."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps

from engine_v3.config import (
    FLOW_MOTION_GUARDRAILS,
    HEIGHT,
    IMAGE_LAYOUT_GUARDRAILS,
    REPO_ROOT,
    STYLE_ANCHOR_CANDIDATES,
    STYLE_ANCHOR_PATH,
    WIDTH,
    get_episode_paths,
)
from engine_v3.prepare_thumbnail import heal_corner_sparkle


def ensure_style_anchor() -> Path:
    """Ensure styles/caperbox_style_anchor.png exists cleanly (heal corner sparkle if copied from raw anchor)."""
    if STYLE_ANCHOR_PATH.exists():
        return STYLE_ANCHOR_PATH

    src = next((c for c in STYLE_ANCHOR_CANDIDATES if c.exists()), None)
    if src is None:
        raise FileNotFoundError(
            f"Missing {STYLE_ANCHOR_PATH} and no fallback found in {[str(c) for c in STYLE_ANCHOR_CANDIDATES]}"
        )
    STYLE_ANCHOR_PATH.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        fitted = ImageOps.fit(im.convert("RGB"), (WIDTH, HEIGHT), method=Image.Resampling.LANCZOS)
    arr, _ = heal_corner_sparkle(np.asarray(fitted, dtype=np.uint8))
    Image.fromarray(arr, mode="RGB").save(STYLE_ANCHOR_PATH, format="PNG", optimize=True)
    return STYLE_ANCHOR_PATH


def _build_cast_sheet_prompt(manifest: dict[str, Any]) -> str:
    cast = manifest.get("cast", {})
    title = manifest.get("title") or manifest.get("slug", "Caperbox Episode")
    parts: list[str] = []
    for cid, spec in cast.items():
        if cid == "narrator":
            continue
        desc = str(spec.get("appearance") or spec.get("description") or cid).strip()
        parts.append(f"- {cid.upper()}: {desc}")
    if manifest.get("hero_prop_appearance"):
        parts.append(f"- HERO PROP: {str(manifest['hero_prop_appearance']).strip()}")
    cast_lines = "\n".join(parts)

    return (
        f"Using the attached style anchor image, generate a 16:9 horizontal character & prop model turnaround sheet for '{title}'. "
        "Match the exact stylized Balsa 3D toy-like matte vinyl/clay figurine style, expressive toon eyes, thick expressive eyebrows, "
        "crisp #090D16 ink outlines, warm amber-gold key light and deep dark-teal rim shadows on a clean dark-teal studio backdrop.\n"
        "Arrange these elements clearly side-by-side in neutral three-quarter poses with full outfits and details visible, NO text labels or gibberish:\n"
        f"{cast_lines}"
    )


def _build_keyframe_prompt(shot: dict[str, Any]) -> str:
    base = str(shot.get("prompt") or "").strip().rstrip(".")
    return f"{base}. STYLE & SAFE-ZONE RULES: {IMAGE_LAYOUT_GUARDRAILS}."


def _build_flow_prompt(shot1: dict[str, Any]) -> str:
    motion = str(shot1.get("motion_prompt") or shot1.get("prompt") or "").strip().rstrip(".")
    return f"{motion}. {FLOW_MOTION_GUARDRAILS}."


def export_prompts_pack(slug: str) -> dict[str, str]:
    """Generate review/gemini_image_prompts.md and review/shot_01_flow_prompt.txt."""
    anchor_path = ensure_style_anchor()
    paths = get_episode_paths(slug)
    manifest_path = paths["root"] / "episode_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing episode_manifest.json: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    shots: list[dict[str, Any]] = manifest.get("shots", [])
    keyframe_shots = [s for s in shots if int(s.get("tier", 2)) in (1, 2)]
    tier3_shots = [s for s in shots if int(s.get("tier", 2)) == 3]

    cast_sheet_rel = f"engine_v3/episodes/{slug}/cast/cast_sheet.png"
    keyframes_rel = f"engine_v3/episodes/{slug}/keyframes"
    flow_dest_rel = f"engine_v3/episodes/{slug}/hook_flow.mp4"

    md_lines: list[str] = [
        f"# Caperbox Gemini Pro App Prompt Pack — `{slug}`",
        "",
        f"> **Zero API Calls:** Generate these manually in the **Gemini Pro** app (`gemini.google.com`) and drop them into `{keyframes_rel}/`.",
        f"> **Auto-Rendered HyperFrames Data/Map Shots (NO Gemini images needed):** {', '.join('`' + str(s['id']) + '`' for s in tier3_shots)}",
        "",
        "---",
        "",
        "## Step 1 — Generate Cast Sheet (`cast/cast_sheet.png`)",
        "",
        f"1. Open a new chat in **Gemini Pro** and attach **`{anchor_path.relative_to(REPO_ROOT).as_posix()}`**.",
        "2. Copy & paste this prompt:",
        "",
        "```text",
        _build_cast_sheet_prompt(manifest),
        "```",
        "",
        f"3. Download the result and save it as **`{cast_sheet_rel}`**.",
        "",
        "---",
        "",
        f"## Step 2 — Generate {len(keyframe_shots)} Vertical 9:16 Keyframes (`keyframes/shot_XX.png`)",
        "",
        f"Keep **BOTH** **`{anchor_path.relative_to(REPO_ROOT).as_posix()}`** AND **`{cast_sheet_rel}`** attached in the Gemini chat for every shot below.",
        f"Set aspect ratio / ask for **9:16 vertical** and save each output into **`{keyframes_rel}/`** with the exact filename shown.",
        "",
    ]

    for idx, sh in enumerate(keyframe_shots, start=1):
        sid = str(sh["id"])
        line_num = sh.get("line", "?")
        note = " *(also optional Flow hook start frame)*" if sid == "shot_01" else ""
        md_lines.extend(
            [
                f"### {idx}. `{sid}.png` — Line {line_num}{note}",
                f"- **Save as:** `{keyframes_rel}/{sid}.png`",
                "```text",
                _build_keyframe_prompt(sh),
                "```",
                "",
            ]
        )

    shot1 = shots[0] if shots else {"id": "shot_01", "motion_prompt": "Tim flips a $9 price tag onto 5 tires."}
    flow_prompt_text = _build_flow_prompt(shot1)
    flow_txt_path = paths["review"] / "shot_01_flow_prompt.txt"
    flow_txt_path.write_text(flow_prompt_text + "\n", encoding="utf-8")

    md_lines.extend(
        [
            "---",
            "",
            "## Step 3 — Optional 3-Second Google Flow Opening Hook (`hook_flow.mp4`)",
            "",
            f"1. Open **`https://flow.google.com`** -> Image-to-Video -> **9:16 Portrait** -> **3s**.",
            f"2. Upload **`{keyframes_rel}/shot_01.png`** as the start frame.",
            f"3. Paste the exact prompt from **`engine_v3/episodes/{slug}/review/shot_01_flow_prompt.txt`**:",
            "",
            "```text",
            flow_prompt_text,
            "```",
            "",
            f"4. Download and save as **`{flow_dest_rel}`** (optional — if omitted, Shot 1 uses 2.5D spring animation automatically).",
            "",
        ]
    )

    prompts_md_path = paths["review"] / "gemini_image_prompts.md"
    prompts_md_path.write_text("\n".join(md_lines), encoding="utf-8")

    return {
        "slug": slug,
        "style_anchor": str(anchor_path),
        "prompts_md": str(prompts_md_path),
        "flow_prompt_txt": str(flow_txt_path),
        "keyframe_count": str(len(keyframe_shots)),
        "tier3_count": str(len(tier3_shots)),
        "drop_dir": str(paths["keyframes"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Export Gemini Pro App prompt pack & Shot 1 Flow prompt.")
    parser.add_argument("--slug", required=True)
    args = parser.parse_args()

    res = export_prompts_pack(args.slug)
    print("[V3_EXPORT_PROMPTS]", json.dumps(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
