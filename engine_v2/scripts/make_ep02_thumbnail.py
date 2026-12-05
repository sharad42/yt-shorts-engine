#!/usr/bin/env python3
"""Render high-contrast 1080x1920 Balsa 3D ep02_thumbnail.png (Money-Loss Paradox Opener + CHEAPER = RICHER?!)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CLIP_PATH = REPO_ROOT / "engine_v2" / "assets" / "clips" / "ep02_dow_bromine_cartel" / "v1_shot01_shot-01-l01-hook-cut-more.mp4"
OUT_MAIN = REPO_ROOT / "assets" / "ep02_thumbnail.png"
OUT_V2 = REPO_ROOT / "engine_v2" / "assets" / "clips" / "ep02_dow_bromine_cartel" / "ep02_thumbnail.png"


def extract_hero_frame(out_png: Path, frame_idx: int = 58) -> None:
    if not CLIP_PATH.exists():
        raise FileNotFoundError(f"Export shot-01 clip first: {CLIP_PATH}")
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(CLIP_PATH),
            "-vf", f"select=eq(n\\,{frame_idx})", "-frames:v", "1",
            str(out_png),
        ],
        check=True,
    )


def build_high_ctr_thumbnail(base_png: Path, out_png: Path) -> None:
    img = Image.open(base_png).convert("RGBA")
    # Bright golden-amber & crisp contrast boost so characters & CUT MORE! note pop cleanly
    rgb = img.convert("RGB")
    rgb = ImageEnhance.Brightness(rgb).enhance(1.16)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.14)
    rgb = ImageEnhance.Color(rgb).enhance(1.18)
    img = rgb.convert("RGBA")

    # Subtle top gradient band strictly over top 28% for impact title readability + warm golden right-side glow
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(620):
        alpha = int(195 * ((1 - y / 620.0) ** 1.45))
        d.line([(0, y), (1080, y)], fill=(6, 12, 24, alpha))
    # Soft warm golden halo behind Dow/Profit arrow side & cool teal accent behind Boss edge
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([540, 420, 1180, 1280], fill=(250, 204, 21, 56))
    gd.ellipse([-120, 560, 460, 1340], fill=(56, 189, 248, 42))
    glow = glow.filter(ImageFilter.GaussianBlur(95))
    img = Image.alpha_composite(img, glow)
    img = Image.alpha_composite(img, ov)

    # Hard offset extruded drop shadow under oversized Impact title in upper third
    f1 = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 152)
    f2 = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 180)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.text((540, 208), "CHEAPER =", font=f1, anchor="mm", fill=(6, 9, 20, 245), stroke_width=20, stroke_fill=(6, 9, 20, 245))
    sd.text((540, 396), "RICHER?!", font=f2, anchor="mm", fill=(6, 9, 20, 245), stroke_width=22, stroke_fill=(6, 9, 20, 245))
    sh_blur = sh.filter(ImageFilter.GaussianBlur(12))
    img = Image.alpha_composite(img, sh_blur)

    draw = ImageDraw.Draw(img)
    # Hard crisp extruded shadow layer
    draw.text((540, 206), "CHEAPER =", font=f1, anchor="mm", fill="#090D16", stroke_width=18, stroke_fill="#090D16")
    draw.text((540, 392), "RICHER?!", font=f2, anchor="mm", fill="#090D16", stroke_width=20, stroke_fill="#090D16")
    # Crisp foreground typography
    draw.text((540, 192), "CHEAPER =", font=f1, anchor="mm", fill="#FFFFFF", stroke_width=16, stroke_fill="#090D16")
    draw.text((540, 376), "RICHER?!", font=f2, anchor="mm", fill="#FACC15", stroke_width=18, stroke_fill="#090D16")

    img.convert("RGB").save(out_png)


def main() -> int:
    OUT_MAIN.parent.mkdir(parents=True, exist_ok=True)
    OUT_V2.parent.mkdir(parents=True, exist_ok=True)
    if Path(OUT_MAIN).exists():
        pass
    # Prefer custom attached thumbnail only if invoked externally; by default build from Stage3DOnly hero shot-01
    with tempfile.TemporaryDirectory() as td:
        base_png = Path(td) / "base_3d.png"
        extract_hero_frame(base_png, frame_idx=58)
        build_high_ctr_thumbnail(base_png, OUT_MAIN)
    shutil.copyfile(OUT_MAIN, OUT_V2)
    print(f"[THUMB] Wrote {OUT_MAIN} & {OUT_V2}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
