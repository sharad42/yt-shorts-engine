"""Regression tests for M2.1 (F-11): read-only --check-only, .hyperframes isolation, and CLI flag matrix."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from engine_v3 import config, ingest_stills


def _snapshot_tree(root: Path) -> dict[str, tuple[int, int, str]]:
    snap: dict[str, tuple[int, int, str]] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            st = p.stat()
            snap[str(p.relative_to(root)).replace("\\", "/")] = (st.st_size, st.st_mtime_ns, h)
    return snap


def _build_fixture_episode(ep_dir: Path, slug: str = "ep99_test") -> Path:
    root = ep_dir / slug
    for sub in ("keyframes", "keyframes_clean", "audio", "assets", "lib", "review", "cast"):
        (root / sub).mkdir(parents=True, exist_ok=True)

    im = Image.new("RGB", (config.WIDTH, config.HEIGHT), (24, 48, 72))
    im.save(root / "keyframes" / "shot_01.png", format="PNG")
    im.save(root / "keyframes_clean" / "shot_01.png", format="PNG")
    im.save(root / "assets" / "thumbnail.png", format="PNG")
    im.save(root / "cast" / "thumbnail_clean.png", format="PNG")

    manifest = {
        "slug": slug,
        "has_thumbnail": True,
        "story_dur": 2.0,
        "total_dur": 2.1,
        "cuts": [],
        "shots": [{"id": "shot_01", "tier": 2, "start": 0.0, "duration": 2.0}],
        "audio": {"voice_rel": "audio/voice.wav", "voice_dur": 2.0, "sfx": []},
    }
    (root / "episode_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (root / "audio" / "captions.json").write_text(json.dumps({"fps": 30, "words": []}), encoding="utf-8")
    (root / "hyperframes.json").write_text((config.V3_ROOT / "hyperframes.json").read_text(encoding="utf-8"), encoding="utf-8")
    for fname in ("whip_transitions.js", "parallax_25d.js", "captions.js", "data_cards.js"):
        (root / "lib" / fname).write_bytes((config.COMPOSITOR_DIR / "lib" / fname).read_bytes())
    (root / "index.html").write_text("<html><body>compiled</body></html>", encoding="utf-8")
    return root


def _simulate_hyperframes_writes(cwd_path: Path, *, error_count: int = 0) -> None:
    """Simulate all 3 files HyperFrames 0.9.102 creates under projectDir/.hyperframes."""
    hf = cwd_path / ".hyperframes"
    chk_dir = hf / "artifacts" / "checks"
    chk_dir.mkdir(parents=True, exist_ok=True)
    (hf / "history-id").write_text("11111111-1111-1111-1111-111111111111\n", encoding="utf-8")
    (hf / "video-state.json").write_text('{"version": 1}\n', encoding="utf-8")
    (chk_dir / "check.json").write_text(
        json.dumps({s: {"errorCount": error_count, "findings": []} for s in ("lint", "runtime", "layout", "motion", "audio")}),
        encoding="utf-8",
    )


class TestM21ReadOnlyCheck(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory(prefix="m21_test_")
        self.tmp = Path(self._td.name)
        self.ep_dir = self.tmp / "episodes"
        self.ep_dir.mkdir(parents=True, exist_ok=True)
        self.slug = "ep99_test"
        self.ep_root = _build_fixture_episode(self.ep_dir, self.slug)

    def tearDown(self) -> None:
        self._td.cleanup()

    def _patch_episodes(self):
        return mock.patch.multiple(config, EPISODES_DIR=self.ep_dir)

    def test_check_only_no_existing_hyperframes_leaves_zero_writes(self) -> None:
        self.assertFalse((self.ep_root / ".hyperframes").exists())
        before = _snapshot_tree(self.ep_root)
        observed_cwds: list[Path] = []

        def fake_run(cmd, cwd=None, check=False, **kwargs):
            cwd_p = Path(cwd)
            observed_cwds.append(cwd_p)
            _simulate_hyperframes_writes(cwd_p)
            return subprocess.CompletedProcess(cmd, 0)

        with self._patch_episodes(), \
             mock.patch.object(ingest_stills, "ingest_stills", side_effect=AssertionError("ingest_stills must not run")), \
             mock.patch.object(ingest_stills, "compile_episode_index", side_effect=AssertionError("compile_episode_index must not run")), \
             mock.patch.object(ingest_stills, "_master_ep_audio_lufs", side_effect=AssertionError("loudnorm must not run")), \
             mock.patch.object(ingest_stills.subprocess, "run", side_effect=fake_run), \
             mock.patch.object(sys, "argv", ["ingest_stills.py", "--slug", self.slug, "--check-only"]):
            rc = ingest_stills.main()

        self.assertEqual(rc, 0)
        self.assertEqual(len(observed_cwds), 1)
        self.assertNotEqual(observed_cwds[0].resolve(), self.ep_root.resolve())
        self.assertFalse(observed_cwds[0].exists())  # temp copy cleaned up
        self.assertFalse((self.ep_root / ".hyperframes").exists())  # no persistent .hyperframes created
        self.assertEqual(before, _snapshot_tree(self.ep_root))

    def test_check_only_with_existing_hyperframes_leaves_it_untouched(self) -> None:
        hf = self.ep_root / ".hyperframes"
        (hf / "artifacts" / "checks").mkdir(parents=True, exist_ok=True)
        (hf / "history-id").write_text("existing-id\n", encoding="utf-8")
        (hf / "video-state.json").write_text('{"existing": true}\n', encoding="utf-8")
        (hf / "artifacts" / "checks" / "prior.json").write_text('{"prior": true}\n', encoding="utf-8")
        before = _snapshot_tree(self.ep_root)

        def fake_run(cmd, cwd=None, check=False, **kwargs):
            _simulate_hyperframes_writes(Path(cwd))
            return subprocess.CompletedProcess(cmd, 0)

        with self._patch_episodes(), \
             mock.patch.object(ingest_stills.subprocess, "run", side_effect=fake_run), \
             mock.patch.object(sys, "argv", ["ingest_stills.py", "--slug", self.slug, "--check-only"]):
            rc = ingest_stills.main()

        self.assertEqual(rc, 0)
        self.assertEqual(before, _snapshot_tree(self.ep_root))

    def test_check_only_failure_cleans_up_temp_dir_and_leaves_episode_untouched(self) -> None:
        before = _snapshot_tree(self.ep_root)
        observed_cwds: list[Path] = []

        def fake_run_fail(cmd, cwd=None, check=False, **kwargs):
            cwd_p = Path(cwd)
            observed_cwds.append(cwd_p)
            _simulate_hyperframes_writes(cwd_p, error_count=1)
            raise subprocess.CalledProcessError(1, cmd)

        with self._patch_episodes(), \
             mock.patch.object(ingest_stills.subprocess, "run", side_effect=fake_run_fail), \
             mock.patch.object(sys, "argv", ["ingest_stills.py", "--slug", self.slug, "--check-only"]):
            with self.assertRaises(subprocess.CalledProcessError):
                ingest_stills.main()

        self.assertEqual(len(observed_cwds), 1)
        self.assertFalse(observed_cwds[0].exists())
        self.assertFalse(observed_cwds[0].parent.exists())
        self.assertEqual(before, _snapshot_tree(self.ep_root))

    def test_cleanup_failure_raises_visible_error_with_path(self) -> None:
        before = _snapshot_tree(self.ep_root)
        observed_cwds: list[Path] = []

        def fake_run(cmd, cwd=None, check=False, **kwargs):
            cwd_p = Path(cwd)
            observed_cwds.append(cwd_p)
            _simulate_hyperframes_writes(cwd_p)
            return subprocess.CompletedProcess(cmd, 0)

        real_rmtree = ingest_stills.shutil.rmtree
        created_tds: list[Path] = []

        def fail_v3_rmtree(path, *args, **kwargs):
            p = Path(path)
            if p.name.startswith("v3_hf_check_"):
                created_tds.append(p)
                raise PermissionError(32, "The process cannot access the file because it is being used by another process", str(p))
            return real_rmtree(path, *args, **kwargs)

        try:
            with self._patch_episodes(), \
                 mock.patch.object(ingest_stills.subprocess, "run", side_effect=fake_run), \
                 mock.patch.object(ingest_stills.shutil, "rmtree", side_effect=fail_v3_rmtree), \
                 mock.patch.object(ingest_stills.time, "sleep"), \
                 mock.patch.object(sys, "argv", ["ingest_stills.py", "--slug", self.slug, "--check-only"]):
                with self.assertRaises(RuntimeError) as ctx:
                    ingest_stills.main()

            self.assertEqual(len(observed_cwds), 1)
            td_root = observed_cwds[0].parent
            self.assertIn(str(td_root), str(ctx.exception))
            self.assertIn("WinError 32", str(ctx.exception)) if "WinError" in str(ctx.exception) else self.assertIn("used by another process", str(ctx.exception))
            self.assertEqual(before, _snapshot_tree(self.ep_root))
        finally:
            for p in created_tds:
                if p.exists():
                    real_rmtree(p, ignore_errors=True)

    def test_check_only_missing_index_and_stale_lib_fail_without_writes(self) -> None:
        (self.ep_root / "index.html").unlink()
        before_missing = _snapshot_tree(self.ep_root)
        with self._patch_episodes(), \
             mock.patch.object(sys, "argv", ["ingest_stills.py", "--slug", self.slug, "--check-only"]):
            with self.assertRaises(RuntimeError) as ctx:
                ingest_stills.main()
        self.assertIn("Missing compiled index.html", str(ctx.exception))
        self.assertEqual(before_missing, _snapshot_tree(self.ep_root))

        (self.ep_root / "index.html").write_text("<html></html>", encoding="utf-8")
        (self.ep_root / "lib" / "captions.js").write_text("// stale", encoding="utf-8")
        before_stale = _snapshot_tree(self.ep_root)
        with self._patch_episodes(), \
             mock.patch.object(sys, "argv", ["ingest_stills.py", "--slug", self.slug, "--check-only"]):
            with self.assertRaises(RuntimeError) as ctx2:
                ingest_stills.main()
        self.assertIn("Stale episode compositor lib", str(ctx2.exception))
        self.assertEqual(before_stale, _snapshot_tree(self.ep_root))

    def test_nonexistent_slug_check_only_creates_no_directory(self) -> None:
        missing_slug = "ep_does_not_exist_999"
        with self._patch_episodes(), \
             mock.patch.object(sys, "argv", ["ingest_stills.py", "--slug", missing_slug, "--check-only"]):
            with self.assertRaises(FileNotFoundError):
                ingest_stills.main()
        self.assertFalse((self.ep_dir / missing_slug).exists())

    def test_compile_preserves_existing_behavior(self) -> None:
        events: list[str] = []
        with self._patch_episodes(), \
             mock.patch.object(ingest_stills, "ingest_stills", side_effect=lambda s: events.append("ingest") or {"slug": s}), \
             mock.patch.object(ingest_stills, "compile_episode_index", side_effect=lambda s: events.append("compile") or (self.ep_root / "index.html")), \
             mock.patch.object(ingest_stills, "render_episode", side_effect=AssertionError("render_episode must not run on --compile")), \
             mock.patch.object(sys, "argv", ["ingest_stills.py", "--slug", self.slug, "--compile"]):
            rc = ingest_stills.main()
        self.assertEqual(rc, 0)
        self.assertEqual(events, ["ingest", "compile"])

    def test_render_preserves_execution_order(self) -> None:
        events: list[str] = []
        out_mp4 = self.tmp / "out" / f"{self.slug}.mp4"

        def fake_run(cmd, cwd=None, check=False, **kwargs):
            if "check" in cmd:
                events.append("hyperframes_check")
                _simulate_hyperframes_writes(Path(cwd))
            elif "render" in cmd:
                events.append("hyperframes_render")
                out_mp4.parent.mkdir(parents=True, exist_ok=True)
                out_mp4.write_bytes(b"fake_mp4")
            return subprocess.CompletedProcess(cmd, 0)

        with self._patch_episodes(), \
             mock.patch.object(ingest_stills, "ingest_stills", side_effect=lambda s: events.append("ingest") or {"slug": s}), \
             mock.patch.object(ingest_stills, "compile_episode_index", side_effect=lambda s: events.append("compile") or (self.ep_root / "index.html")), \
             mock.patch.object(ingest_stills, "_master_ep_audio_lufs", side_effect=lambda p: events.append("loudnorm") or {"input_i": "-14.0", "input_tp": "-1.6"}), \
             mock.patch.object(ingest_stills.subprocess, "run", side_effect=fake_run), \
             mock.patch.object(sys, "argv", ["ingest_stills.py", "--slug", self.slug, "--render", "--out", str(out_mp4)]):
            rc = ingest_stills.main()

        self.assertEqual(rc, 0)
        self.assertEqual(events, ["ingest", "compile", "hyperframes_check", "hyperframes_render", "loudnorm"])

    def test_invalid_flag_combinations_rejected_exit_2_no_side_effects(self) -> None:
        for bad_flags in (["--check-only", "--compile"], ["--check-only", "--render"]):
            before = _snapshot_tree(self.ep_root)
            with self._patch_episodes(), \
                 mock.patch.object(ingest_stills, "ingest_stills", side_effect=AssertionError("must not run")), \
                 mock.patch.object(ingest_stills, "compile_episode_index", side_effect=AssertionError("must not run")), \
                 mock.patch.object(ingest_stills, "render_episode", side_effect=AssertionError("must not run")), \
                 mock.patch.object(sys, "argv", ["ingest_stills.py", "--slug", self.slug, *bad_flags]):
                with self.assertRaises(SystemExit) as ctx:
                    ingest_stills.main()
            self.assertEqual(ctx.exception.code, 2)
            self.assertEqual(before, _snapshot_tree(self.ep_root))


if __name__ == "__main__":
    unittest.main(verbosity=2)
