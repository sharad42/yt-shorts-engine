#!/usr/bin/env python3
"""Automated 1080x1920 Episode Cover Thumbnail Ingest, Aspect-Fit, and Corner-Sparkle Cleaner.

Enforces per-episode thumbnail naming (`assets/<EPISODE_SLUG>_thumbnail.png`), prevents stale
reuse of prior thumbnails, center-crops cleanly to 1080x1920 with zero distortion or black bars,
and automatically heals faint four-pointed AI watermark sparkles in the bottom-right corner
via localized harmonic inpainting (pure NumPy/SciPy + Pillow).
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
V2_ROOT = Path(__file__).resolve().parent.parent


def detect_corner_sparkle_mask(rgb: np.ndarray, roi_size: int = 152) -> tuple[np.ndarray, dict]:
    """Detect compact bright four-pointed sparkle outliers in the bottom-right corner ROI."""
    h, w, _ = rgb.shape
    y0, x0 = max(0, h - roi_size), max(0, w - roi_size)
    roi = rgb[y0:h, x0:w].astype(np.float32)

    luma = 0.299 * roi[:, :, 0] + 0.587 * roi[:, :, 1] + 0.114 * roi[:, :, 2]
    # Use large percentile-25 neighborhood so a ~55x55px bright AI watermark cannot pull up the local baseline
    local_bg = ndimage.percentile_filter(luma, percentile=25, size=67)
    residual = luma - local_bg

    # Adaptive threshold relative to background clutter (never triggers on smooth gradients or plain edges)
    mad = float(np.median(np.abs(residual - np.median(residual)))) + 1e-3
    thresh = max(16.0, 4.2 * 1.4826 * mad)
    raw_mask = residual > thresh

    # Exclude exact 2px outer border noise, fill interior diamond core, and filter by corner quadrant
    raw_mask[-2:, :] = False
    raw_mask[:, -2:] = False
    raw_mask = ndimage.binary_fill_holes(raw_mask)
    labeled, n_comp = ndimage.label(raw_mask)
    clean_roi_mask = np.zeros_like(raw_mask)
    kept_components = 0
    for cid in range(1, n_comp + 1):
        comp = labeled == cid
        area = int(np.sum(comp))
        if 18 <= area <= 6500:
            ys, xs = np.where(comp)
            cy, cx = float(np.mean(ys)), float(np.mean(xs))
            # Prefer compact watermark located cleanly in the bottom-right corner zone
            if cy > roi_size * 0.25 and cx > roi_size * 0.25 and (roi_size - cy) < 110 and (roi_size - cx) < 110:
                clean_roi_mask |= comp
                kept_components += 1

    # Dilate mask so soft outer anti-aliased fringe is healed smoothly
    if kept_components > 0:
        clean_roi_mask = ndimage.binary_fill_holes(ndimage.binary_dilation(clean_roi_mask, iterations=6))

    full_mask = np.zeros((h, w), dtype=bool)
    full_mask[y0:h, x0:w] = clean_roi_mask
    return full_mask, {
        "sparkle_detected": kept_components > 0,
        "component_count": kept_components,
        "mask_pixels": int(np.sum(clean_roi_mask)),
        "roi_box": [int(x0), int(y0), int(w), int(h)],
    }


def heal_corner_sparkle(rgb: np.ndarray, roi_size: int = 152) -> tuple[np.ndarray, dict]:
    """Harmonic inpaint heal for bottom-right sparkle pixels while leaving the rest untouched."""
    mask, info = detect_corner_sparkle_mask(rgb, roi_size=roi_size)
    if not info["sparkle_detected"]:
        return rgb.copy(), info

    out = rgb.copy().astype(np.float32)
    h, w, _ = out.shape
    y0, x0 = max(0, h - roi_size - 10), max(0, w - roi_size - 10)
    sub = out[y0:h, x0:w].copy()
    sub_mask = mask[y0:h, x0:w]

    # Seed interior pixels from nearest clean boundary pixel, then run harmonic relaxation to smooth gradient
    inv_mask = ~sub_mask
    _, nearest_idx = ndimage.distance_transform_edt(sub_mask, return_indices=True)
    for c in range(3):
        sub[sub_mask, c] = sub[nearest_idx[0][sub_mask], nearest_idx[1][sub_mask], c]

    kernel = np.array([[0.05, 0.20, 0.05], [0.20, 0.0, 0.20], [0.05, 0.20, 0.05]], dtype=np.float32)
    for _ in range(420):
        for c in range(3):
            blurred = ndimage.convolve(sub[:, :, c], kernel, mode="nearest")
            sub[sub_mask, c] = blurred[sub_mask]

    # Match subtle organic film/grain variance from surrounding clean ring so patch never looks plastic
    ring = ndimage.binary_dilation(sub_mask, iterations=6) & inv_mask
    if np.sum(ring) > 32:
        rng = np.random.default_rng(42)
        for c in range(3):
            ring_vals = sub[:, :, c][ring]
            hf_std = float(np.std(ring_vals - ndimage.gaussian_filter(sub[:, :, c], sigma=1.5)[ring]))
            noise_amp = min(3.5, hf_std * 0.65)
            sub[sub_mask, c] += rng.normal(0.0, noise_amp, size=int(np.sum(sub_mask))).astype(np.float32)

    out[y0:h, x0:w] = np.clip(sub, 0.0, 255.0)
    return out.astype(np.uint8), info


def prepare_thumbnail(
    slug: str,
    src: Path | None = None,
    heal_sparkle: bool = True,
) -> dict:
    if not slug or slug == "thumbnail":
        raise ValueError(f"Unsafe generic slug {slug!r}; pass explicit EPISODE_SLUG.")

    expected_main = REPO_ROOT / "assets" / f"{slug}_thumbnail.png"
    src_path = src if src is not None else expected_main
    if not src_path.exists():
        raise FileNotFoundError(
            f"Missing episode-specific cover image: {src_path}. "
            f"Refusing to fall back to stale assets/thumbnail.png."
        )
    if src_path.name.lower() == "thumbnail.png" and src is None:
        raise ValueError("Refusing to reuse un-slugged assets/thumbnail.png")

    with Image.open(src_path) as raw_im:
        rgb_im = raw_im.convert("RGB")
        fitted = ImageOps.fit(
            rgb_im,
            (1080, 1920),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
    arr = np.asarray(fitted, dtype=np.uint8)
    heal_info = {"sparkle_detected": False, "component_count": 0, "mask_pixels": 0}
    if heal_sparkle:
        arr, heal_info = heal_corner_sparkle(arr)

    cleaned = Image.fromarray(arr, mode="RGB")
    expected_main.parent.mkdir(parents=True, exist_ok=True)
    cleaned.save(expected_main, format="PNG", optimize=True)

    ep_asset_dir = V2_ROOT / "episodes" / slug / "assets"
    ep_asset_dir.mkdir(parents=True, exist_ok=True)
    ep_thumb = ep_asset_dir / "thumbnail.png"
    shutil.copyfile(expected_main, ep_thumb)

    return {
        "slug": slug,
        "source": str(src_path),
        "output_assets": str(expected_main),
        "output_episode": str(ep_thumb),
        "dimensions": [1080, 1920],
        "heal": heal_info,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest, crop to 1080x1920, and sparkle-heal episode cover.")
    parser.add_argument("--slug", required=True, help="Episode slug (e.g. ep03_topic)")
    parser.add_argument("--src", type=Path, default=None, help="Optional input image path")
    parser.add_argument("--no-heal", action="store_true", help="Disable bottom-right sparkle healing")
    args = parser.parse_args()

    res = prepare_thumbnail(args.slug, src=args.src, heal_sparkle=not args.no_heal)
    print("[THUMB_PREP]", json.dumps(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
