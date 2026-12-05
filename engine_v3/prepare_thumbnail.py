#!/usr/bin/env python3
"""Scale/crop 1080x1920 episode thumbnail and auto-heal bottom-right Gemini corner sparkle."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage

from engine_v3.config import HEIGHT, REPO_ROOT, WIDTH, get_episode_paths


def _make_gemini_star_template(sz: int = 64) -> tuple[np.ndarray, np.ndarray]:
    """Canonical 4-pointed Gemini sparkle template and binary mask."""
    yy, xx = np.mgrid[:sz, :sz].astype(np.float32)
    c = (sz - 1) / 2.0
    dx = np.abs(xx - c) / (sz * 0.44)
    dy = np.abs(yy - c) / (sz * 0.44)
    star = (np.power(dx + 1e-4, 0.56) + np.power(dy + 1e-4, 0.56)) <= 1.0
    tmpl = cv2.GaussianBlur(star.astype(np.float32), (5, 5), 0.9)
    return tmpl, star


def detect_corner_sparkle_mask(rgb: np.ndarray, roi_size: int = 260) -> tuple[np.ndarray, dict]:
    """Detect the 4-pointed Gemini sparkle watermark in the bottom-right corner across any download scale."""
    h, w, _ = rgb.shape
    scale = max(1.0, min(h, w) / 1080.0)
    eff_roi = min(int(round(roi_size * scale)), h, w)
    y0, x0 = h - eff_roi, w - eff_roi
    roi = rgb[y0:h, x0:w].astype(np.float32)

    luma = 0.299 * roi[:, :, 0] + 0.587 * roi[:, :, 1] + 0.114 * roi[:, :, 2]
    med_k = int(round(75 * scale)) | 1
    local_bg = cv2.medianBlur(np.clip(luma, 0, 255).astype(np.uint8), med_k).astype(np.float32)
    res = luma - local_bg

    tmpl, star_bin = _make_gemini_star_template(64)
    best: dict | None = None
    tw_min = int(round(44 * scale))
    tw_max = int(round(108 * scale))
    tw_step = max(6, int(round(6 * scale)))
    for tw in range(tw_min, tw_max, tw_step):
        if tw >= eff_roi:
            continue
        t_rz = cv2.resize(tmpl, (tw, tw), interpolation=cv2.INTER_AREA)
        sb = cv2.resize(star_bin.astype(np.float32), (tw, tw), interpolation=cv2.INTER_NEAREST) > 0.5
        corr = cv2.matchTemplate(res, t_rz, cv2.TM_CCOEFF_NORMED)
        _, max_v, _, max_loc = cv2.minMaxLoc(corr)
        patch = res[max_loc[1] : max_loc[1] + tw, max_loc[0] : max_loc[0] + tw]
        lift = float(patch[sb].mean() - patch[~sb].mean()) if (~sb).any() else 0.0
        if best is None or max_v > best["score"]:
            best = {
                "score": float(max_v),
                "tw": tw,
                "loc": max_loc,
                "lift": lift,
                "sb": sb,
            }

    detected = bool(best is not None and best["score"] >= 0.58 and best["lift"] >= 14.0)
    full_mask = np.zeros((h, w), dtype=bool)
    if detected and best is not None:
        lx, ly = best["loc"]
        tw = best["tw"]
        sb_u8 = best["sb"].astype(np.uint8) * 255
        dil_sz = 11 if scale <= 1.05 else (int(round(18 * scale)) | 1)
        dil = cv2.dilate(sb_u8, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dil_sz, dil_sz))) > 0
        full_mask[y0 + ly : y0 + ly + tw, x0 + lx : x0 + lx + tw] = dil

    return full_mask, {
        "sparkle_detected": detected,
        "score": round(best["score"], 3) if best else 0.0,
        "lift": round(best["lift"], 2) if best else 0.0,
        "mask_pixels": int(np.sum(full_mask)),
        "roi_box": [int(x0), int(y0), int(w), int(h)],
    }


def _harmonic_inpaint_mask(rgb: np.ndarray, mask: np.ndarray, roi_size: int = 260) -> np.ndarray:
    """Apply distance-initialized Laplace harmonic inpaint + grain matching over mask."""
    out = rgb.copy().astype(np.float32)
    h, w, _ = out.shape
    scale = max(1.0, min(h, w) / 1080.0)
    eff_roi = min(int(round(roi_size * scale)) + 20, h, w)
    y0, x0 = h - eff_roi, w - eff_roi
    sub_mask_roi = mask[y0:h, x0:w]
    if not sub_mask_roi.any():
        return rgb.copy()

    ys, xs = np.where(sub_mask_roi)
    pad = 24
    by0 = max(0, int(ys.min()) - pad)
    by1 = min(eff_roi, int(ys.max()) + pad + 1)
    bx0 = max(0, int(xs.min()) - pad)
    bx1 = min(eff_roi, int(xs.max()) + pad + 1)

    sub = out[y0 + by0 : y0 + by1, x0 + bx0 : x0 + bx1].copy()
    sub_mask = sub_mask_roi[by0:by1, bx0:bx1]

    inv_mask = ~sub_mask
    _, nearest_idx = ndimage.distance_transform_edt(sub_mask, return_indices=True)
    for c in range(3):
        sub[sub_mask, c] = sub[nearest_idx[0][sub_mask], nearest_idx[1][sub_mask], c]

    kernel = np.array([[0.05, 0.20, 0.05], [0.20, 0.0, 0.20], [0.05, 0.20, 0.05]], dtype=np.float32)
    for _ in range(420):
        blurred = cv2.filter2D(sub, -1, kernel, borderType=cv2.BORDER_REPLICATE)
        sub[sub_mask] = blurred[sub_mask]

    ring = ndimage.binary_dilation(sub_mask, iterations=6) & inv_mask
    if np.sum(ring) > 32:
        rng = np.random.default_rng(42)
        for c in range(3):
            ring_vals = sub[:, :, c][ring]
            hf_std = float(np.std(ring_vals - ndimage.gaussian_filter(sub[:, :, c], sigma=1.5)[ring]))
            noise_amp = min(3.5, hf_std * 0.65)
            sub[sub_mask, c] += rng.normal(0.0, noise_amp, size=int(np.sum(sub_mask))).astype(np.float32)

    out[y0 + by0 : y0 + by1, x0 + bx0 : x0 + bx1] = np.clip(sub, 0.0, 255.0)
    return out.astype(np.uint8)


def heal_corner_sparkle(rgb: np.ndarray, roi_size: int = 260) -> tuple[np.ndarray, dict]:
    """Harmonic inpaint heal for bottom-right Gemini sparkle pixels (up to 2 passes for outer halo)."""
    mask, info = detect_corner_sparkle_mask(rgb, roi_size=roi_size)
    if not info["sparkle_detected"]:
        return rgb.copy(), info

    healed = _harmonic_inpaint_mask(rgb, mask, roi_size=roi_size)
    mask2, info2 = detect_corner_sparkle_mask(healed, roi_size=roi_size)
    if info2["sparkle_detected"] and np.any(mask2 & mask):
        healed = _harmonic_inpaint_mask(healed, mask2, roi_size=roi_size)
    return healed, info


def resolve_thumbnail_source(slug: str, src: Path | None = None) -> Path:
    """Resolve thumbnail source from CLI arg, episode manifest, or root assets/."""
    if src is not None:
        return src if src.is_absolute() else (REPO_ROOT / src).resolve()

    paths = get_episode_paths(slug)
    manifest_path = paths["root"] / "episode_manifest.json"
    candidates: list[Path] = []
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("thumbnail_src"):
            p = Path(str(manifest["thumbnail_src"]))
            candidates.append(p if p.is_absolute() else (REPO_ROOT / p).resolve())

    candidates.extend(
        [
            REPO_ROOT / "assets" / f"{slug}_thumbnail.png",
            REPO_ROOT / "assets" / "ep01_five_tire_timmy_thumbnail.png",
            REPO_ROOT / "assets" / "ep03_five_tire_timmy_thumbnail.png",
            paths["assets"] / "thumbnail.png",
        ]
    )
    for cand in candidates:
        if cand.exists():
            return cand
    raise FileNotFoundError(f"No thumbnail source found for {slug}; checked {[str(c) for c in candidates]}")


def prepare_thumbnail(
    slug: str,
    src: Path | None = None,
    heal_sparkle: bool = True,
) -> dict:
    """Scale/crop cover thumbnail cleanly to 1080x1920, heal sparkle, and save to cast/ & assets/."""
    if not slug or slug == "thumbnail":
        raise ValueError(f"Unsafe generic slug {slug!r}; pass explicit episode slug.")

    paths = get_episode_paths(slug)
    src_path = resolve_thumbnail_source(slug, src=src)
    if src_path.name.lower() == "thumbnail.png" and src is None and src_path.parent != paths["assets"]:
        raise ValueError("Refusing to reuse un-slugged root assets/thumbnail.png")

    with Image.open(src_path) as raw_im:
        fitted = ImageOps.fit(
            raw_im.convert("RGB"),
            (WIDTH, HEIGHT),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
    arr = np.asarray(fitted, dtype=np.uint8)
    heal_info = {"sparkle_detected": False, "score": 0.0, "lift": 0.0, "mask_pixels": 0}
    if heal_sparkle:
        arr, heal_info = heal_corner_sparkle(arr)

    cleaned = Image.fromarray(arr, mode="RGB")
    cast_clean = paths["cast"] / "thumbnail_clean.png"
    ep_thumb = paths["assets"] / "thumbnail.png"
    repo_thumb = REPO_ROOT / "assets" / f"{slug}_thumbnail.png"

    cast_clean.parent.mkdir(parents=True, exist_ok=True)
    cleaned.save(cast_clean, format="PNG", optimize=True)
    ep_thumb.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(cast_clean, ep_thumb)
    repo_thumb.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(cast_clean, repo_thumb)

    return {
        "slug": slug,
        "source": str(src_path),
        "output_cast_clean": str(cast_clean),
        "output_episode": str(ep_thumb),
        "output_assets": str(repo_thumb),
        "dimensions": [WIDTH, HEIGHT],
        "heal": heal_info,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Scale/crop 1080x1920 thumbnail & heal bottom-right sparkle.")
    parser.add_argument("--slug", required=True)
    parser.add_argument("--src", type=Path, default=None)
    parser.add_argument("--no-heal", action="store_true")
    args = parser.parse_args()

    res = prepare_thumbnail(slug=args.slug, src=args.src, heal_sparkle=not args.no_heal)
    print("[V3_THUMB_PREP]", json.dumps(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
