#!/usr/bin/env python3
"""Export clean, caption-free, Bloom-free 3D clips from v1 Stage3DOnly for HyperFrames Path B."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path

V2_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = V2_ROOT.parent
VIDEO_ENGINE_DIR = REPO_ROOT / "video-engine"
DEFAULT_SCENE = VIDEO_ENGINE_DIR / "public" / "scene.json"
DEFAULT_OUT_DIR = V2_ROOT / "assets" / "video"


def resolve_npx() -> str:
    if platform.system().lower() == "windows":
        cmd = shutil.which("npx.cmd") or shutil.which("npx")
    else:
        cmd = shutil.which("npx")
    if not cmd:
        raise RuntimeError("npx was not found on PATH.")
    return cmd


def export_frame_range(
    out_mp4: Path,
    start_frame: int,
    end_frame: int,
    gl_backend: str = "angle",
    concurrency: int = 2,
) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    npx_cmd = resolve_npx()
    cmd = [
        npx_cmd,
        "remotion",
        "render",
        "Stage3DOnly",
        str(out_mp4),
        f"--frames={start_frame}-{end_frame}",
        "--codec=h264",
        "--crf=16",
        f"--gl={gl_backend}",
        f"--concurrency={concurrency}",
        "--muted",
    ]
    print("+", " ".join(cmd))
    subprocess.run(cmd, cwd=str(VIDEO_ENGINE_DIR), check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export clean Stage3DOnly clips from scene.json for HyperFrames.")
    parser.add_argument("--scene", type=Path, default=DEFAULT_SCENE)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument(
        "--shots",
        default="shot-01-java-sea-trapped,shot-03-aft-deck-sailors",
        help="Comma-separated shot IDs to export from scene.json, or 'all'.",
    )
    parser.add_argument("--pilot-cap-frame", type=int, default=302, help="Clamp final frame for 10s pilot renders (0 = full shot).")
    parser.add_argument("--concurrency", type=int, default=2)
    args = parser.parse_args()

    gl_backend = "angle" if platform.system().lower() in ("windows", "darwin") else "swiftshader"
    scene = json.loads(args.scene.read_text(encoding="utf-8"))
    target_ids = None if args.shots.strip().lower() == "all" else {s.strip() for s in args.shots.split(",") if s.strip()}

    for idx, shot in enumerate(scene["shots"], start=1):
        sid = shot["id"]
        if target_ids is not None and sid not in target_ids:
            continue
        sf = int(shot["startFrame"])
        ef = int(shot["endFrame"]) - 1
        # Add +2 frame padding buffer when full shot or pilot cap permits so <video> never freezes on boundary
        padded_ef = ef + 2
        if args.pilot_cap_frame > 0:
            padded_ef = min(padded_ef, args.pilot_cap_frame)
        name_map = {
            "shot-01-java-sea-trapped": "v1_shot01_warship.mp4",
            "shot-03-aft-deck-sailors": "v1_shot03_aftdeck.mp4",
        }
        out_name = name_map.get(sid, f"v1_shot{idx:02d}_{sid}.mp4")
        export_frame_range(args.out_dir / out_name, sf, padded_ef, gl_backend=gl_backend, concurrency=args.concurrency)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
