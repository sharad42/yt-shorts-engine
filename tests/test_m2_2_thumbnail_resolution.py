"""Regression tests for M2.2 (F-07): episode-specific thumbnail resolution, explicit --src validation, & collision protection."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

from engine_v3 import config, prepare_thumbnail


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_sparkle_rgb(width: int = 1280, height: int = 2240) -> np.ndarray:
    """Create synthetic RGB image with a detectable 4-pointed Gemini sparkle in bottom-right."""
    rng = np.random.default_rng(7)
    arr = rng.integers(20, 45, size=(height, width, 3), dtype=np.uint8)
    tmpl, _ = prepare_thumbnail._make_gemini_star_template(64)
    star = np.clip(tmpl * 220.0, 0, 255).astype(np.uint8)
    y0, x0 = height - 110, width - 110
    for c in range(3):
        arr[y0 : y0 + 64, x0 : x0 + 64, c] = np.maximum(arr[y0 : y0 + 64, x0 : x0 + 64, c], star)
    return arr


class TestM22ThumbnailResolution(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory(prefix="m22_test_")
        self.tmp = Path(self._td.name)
        self.ep_dir = self.tmp / "episodes"
        self.assets_dir = self.tmp / "assets"
        self.ep_dir.mkdir(parents=True, exist_ok=True)
        self.assets_dir.mkdir(parents=True, exist_ok=True)

        decoy = Image.new("RGB", (1080, 1920), (120, 10, 10))
        decoy.save(self.assets_dir / "ep01_five_tire_timmy_thumbnail.png", format="PNG")
        decoy.save(self.assets_dir / "ep03_five_tire_timmy_thumbnail.png", format="PNG")

    def tearDown(self) -> None:
        self._td.cleanup()

    def _patch_roots(self):
        return mock.patch.multiple(
            config,
            EPISODES_DIR=self.ep_dir,
            REPO_ROOT=self.tmp,
        ), mock.patch.multiple(
            prepare_thumbnail,
            REPO_ROOT=self.tmp,
        )

    def _write_ep(self, slug: str, manifest: dict) -> Path:
        ep_root = self.ep_dir / slug
        ep_root.mkdir(parents=True, exist_ok=True)
        (ep_root / "episode_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return ep_root

    def test_episode_specific_source_resolution_and_processing_preserves_source_hash(self) -> None:
        slug = "ep04_clean_case"
        raw_src = self.assets_dir / f"{slug}_thumbnail.png"
        Image.fromarray(_make_sparkle_rgb(), mode="RGB").save(raw_src, format="PNG")
        orig_hash = _sha256(raw_src)

        self._write_ep(slug, {"slug": slug, "thumbnail_src": f"assets/{slug}_thumbnail.png"})

        p1, p2 = self._patch_roots()
        with p1, p2:
            resolved = prepare_thumbnail.resolve_thumbnail_source(slug)
            self.assertEqual(resolved.resolve(), raw_src.resolve())
            res = prepare_thumbnail.prepare_thumbnail(slug, heal_sparkle=True)

        self.assertEqual(_sha256(raw_src), orig_hash)

        cast_clean = Path(res["output_cast_clean"])
        ep_thumb = Path(res["output_episode"])
        repo_clean = Path(res["output_assets"])
        self.assertTrue(cast_clean.exists())
        self.assertTrue(ep_thumb.exists())
        self.assertTrue(repo_clean.exists())
        self.assertNotEqual(repo_clean.resolve(), raw_src.resolve())
        self.assertEqual(res["dimensions"], [config.WIDTH, config.HEIGHT])
        with Image.open(ep_thumb) as im:
            self.assertEqual(im.size, (1080, 1920))
            _, info = prepare_thumbnail.detect_corner_sparkle_mask(np.asarray(im.convert("RGB")))
            self.assertFalse(info["sparkle_detected"])

    def test_explicit_src_allows_legitimate_relative_absolute_and_episode_local_paths(self) -> None:
        slug = "ep01_local_ok"
        ep_root = self._write_ep(slug, {"slug": slug})
        ep_raw = ep_root / "raw" / "cover_art.png"
        ep_raw.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (1080, 1920), (30, 60, 90)).save(ep_raw, format="PNG")

        ext_cover = self.tmp / "external_cover.png"
        Image.new("RGB", (1080, 1920), (50, 70, 90)).save(ext_cover, format="PNG")

        p1, p2 = self._patch_roots()
        with p1, p2:
            r_rel = prepare_thumbnail.resolve_thumbnail_source(slug, src=Path("assets/ep01_five_tire_timmy_thumbnail.png"))
            self.assertEqual(r_rel.resolve(), (self.assets_dir / "ep01_five_tire_timmy_thumbnail.png").resolve())

            r_local = prepare_thumbnail.resolve_thumbnail_source(slug, src=ep_raw)
            self.assertEqual(r_local.resolve(), ep_raw.resolve())

            r_ext = prepare_thumbnail.resolve_thumbnail_source(slug, src=ext_cover)
            self.assertEqual(r_ext.resolve(), ext_cover.resolve())

    def test_explicit_src_cross_episode_rejected_for_ep01_and_ep03_and_traversal(self) -> None:
        self._write_ep("ep01_test", {"slug": "ep01_test"})
        self._write_ep("ep03_test", {"slug": "ep03_test"})
        other_ep_root = self._write_ep("custom_other_ep", {"slug": "custom_other_ep"})
        other_cover = other_ep_root / "raw" / "cover.png"
        other_cover.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (1080, 1920), (15, 25, 35)).save(other_cover, format="PNG")

        p1, p2 = self._patch_roots()
        with p1, p2:
            # 1. Ep01 rejects Ep03 (relative, absolute, backslash, and .. traversal)
            for bad in (
                Path("assets/ep03_five_tire_timmy_thumbnail.png"),
                self.assets_dir / "ep03_five_tire_timmy_thumbnail.png",
                Path(r"assets\ep03_five_tire_timmy_thumbnail.png"),
                Path("episodes/../assets/ep03_five_tire_timmy_thumbnail.png"),
            ):
                with self.assertRaises(ValueError) as ctx:
                    prepare_thumbnail.resolve_thumbnail_source("ep01_test", src=bad)
                self.assertIn("ep01_test", str(ctx.exception))

            # 2. Ep03 rejects Ep01 (relative and absolute)
            for bad in (
                Path("assets/ep01_five_tire_timmy_thumbnail.png"),
                self.assets_dir / "ep01_five_tire_timmy_thumbnail.png",
            ):
                with self.assertRaises(ValueError) as ctx2:
                    prepare_thumbnail.resolve_thumbnail_source("ep03_test", src=bad)
                self.assertIn("ep03_test", str(ctx2.exception))

            # 3. Episode-directory ownership check even without epXX filename prefix
            for bad in (
                other_cover,
                Path("episodes/ep01_test/../custom_other_ep/raw/cover.png"),
            ):
                with self.assertRaises(ValueError) as ctx3:
                    prepare_thumbnail.resolve_thumbnail_source("ep01_test", src=bad)
                self.assertIn("ep01_test", str(ctx3.exception))
                self.assertIn("custom_other_ep", str(ctx3.exception))

    def test_missing_thumbnail_src_raises_value_error_and_no_cross_ep_fallback(self) -> None:
        slug = "ep04_no_src"
        Image.new("RGB", (1080, 1920), (10, 90, 10)).save(self.assets_dir / f"{slug}_thumbnail.png", format="PNG")
        self._write_ep(slug, {"slug": slug})

        p1, p2 = self._patch_roots()
        with p1, p2:
            with self.assertRaises(ValueError) as ctx:
                prepare_thumbnail.resolve_thumbnail_source(slug)
        self.assertIn("Missing or empty 'thumbnail_src'", str(ctx.exception))

    def test_nonexistent_source_file_raises_file_not_found(self) -> None:
        slug = "ep05_missing_file"
        self._write_ep(slug, {"slug": slug, "thumbnail_src": f"assets/{slug}_thumbnail.png"})

        p1, p2 = self._patch_roots()
        with p1, p2:
            with self.assertRaises(FileNotFoundError):
                prepare_thumbnail.resolve_thumbnail_source(slug)
            self.assertFalse((self.ep_dir / slug / "cast").exists())

    def test_invalid_non_image_source_raises_value_error(self) -> None:
        slug = "ep06_bad_image"
        bad_file = self.assets_dir / f"{slug}_thumbnail.png"
        bad_file.write_text("not a png image", encoding="utf-8")
        self._write_ep(slug, {"slug": slug, "thumbnail_src": f"assets/{slug}_thumbnail.png"})

        p1, p2 = self._patch_roots()
        with p1, p2:
            with self.assertRaises(ValueError) as ctx:
                prepare_thumbnail.resolve_thumbnail_source(slug)
        self.assertIn("not a valid image", str(ctx.exception))

    def test_manifest_cross_episode_and_traversal_rejected(self) -> None:
        slug = "ep01_mismatch"
        self._write_ep(slug, {"slug": slug, "thumbnail_src": "assets/ep03_five_tire_timmy_thumbnail.png"})

        p1, p2 = self._patch_roots()
        with p1, p2:
            with self.assertRaises(ValueError) as ctx:
                prepare_thumbnail.resolve_thumbnail_source(slug)
            self.assertIn("ep01_mismatch", str(ctx.exception))

            self._write_ep(slug, {"slug": slug, "thumbnail_src": "episodes/ep01_mismatch/../ep03_other/assets/thumbnail.png"})
            with self.assertRaises(ValueError) as ctx2:
                prepare_thumbnail.resolve_thumbnail_source(slug)
            self.assertIn("ep01_mismatch", str(ctx2.exception))

    def test_source_output_collision_refused_and_source_intact(self) -> None:
        slug = "ep07_collision"
        ep_root = self._write_ep(slug, {"slug": slug, "thumbnail_src": f"episodes/{slug}/assets/thumbnail.png"})
        ep_thumb = ep_root / "assets" / "thumbnail.png"
        ep_thumb.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (600, 600), (40, 80, 160)).save(ep_thumb, format="PNG")
        orig_hash = _sha256(ep_thumb)

        p1, p2 = self._patch_roots()
        with p1, p2:
            with self.assertRaises(ValueError) as ctx:
                prepare_thumbnail.prepare_thumbnail(slug)
            self.assertIn("Source/output collision", str(ctx.exception))
            self.assertEqual(_sha256(ep_thumb), orig_hash)

            cast_clean = ep_root / "cast" / "thumbnail_clean.png"
            cast_clean.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (600, 600), (80, 40, 160)).save(cast_clean, format="PNG")
            clean_hash = _sha256(cast_clean)
            with self.assertRaises(ValueError) as ctx2:
                prepare_thumbnail.prepare_thumbnail(slug, src=cast_clean)
            self.assertIn("Source/output collision", str(ctx2.exception))
            self.assertEqual(_sha256(cast_clean), clean_hash)

    def test_no_hardcoded_ep01_ep03_fallback_when_manifest_missing(self) -> None:
        slug = "ep08_no_manifest"
        p1, p2 = self._patch_roots()
        with p1, p2:
            with self.assertRaises(FileNotFoundError):
                prepare_thumbnail.resolve_thumbnail_source(slug)

    def test_actual_ep01_manifest_resolves_to_ep01_thumbnail_read_only(self) -> None:
        expected = (config.REPO_ROOT / "assets" / "ep01_five_tire_timmy_thumbnail.png").resolve()
        resolved = prepare_thumbnail.resolve_thumbnail_source("ep01_five_tire_timmy")
        self.assertEqual(resolved.resolve(), expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
