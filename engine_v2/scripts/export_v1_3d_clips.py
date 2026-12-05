#!/usr/bin/env python3
"""Export clean, caption-free, Bloom-free 3D clips from v1 Stage3DOnly for HyperFrames Path B."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import tempfile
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
    props_file: Path | None = None,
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
    if props_file is not None:
        cmd.append(f"--props={props_file}")
    print("+", " ".join(cmd))
    subprocess.run(cmd, cwd=str(VIDEO_ENGINE_DIR), check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export clean Stage3DOnly clips from scene.json for HyperFrames.")
    parser.add_argument("--episode", default="", help="Episode slug under engine_v2/episodes/<slug> for isolated output.")
    parser.add_argument("--scene", type=Path, default=None, help="Scene JSON path (defaults to episode scene or public/scene.json).")
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument(
        "--shots",
        default=None,
        help="Comma-separated shot IDs to export from scene.json, or 'all'.",
    )
    parser.add_argument(
        "--pilot-cap-frame",
        type=int,
        default=None,
        help="Clamp final frame for pilot renders (0 = full shot). Defaults to 0 with --episode, else 302.",
    )
    parser.add_argument("--concurrency", type=int, default=2)
    args = parser.parse_args()

    gl_backend = "angle" if platform.system().lower() in ("windows", "darwin") else "swiftshader"
    if args.episode:
        ep_dir = V2_ROOT / "episodes" / args.episode
        ep_scene = ep_dir / "scene.json"
        scene_path = (args.scene if args.scene is not None else (ep_scene if ep_scene.exists() else DEFAULT_SCENE)).resolve()
        out_dir = (args.out_dir if args.out_dir is not None else (ep_dir / "clips")).resolve()
        shots_arg = args.shots if args.shots is not None else "all"
        cap_frame = args.pilot_cap_frame if args.pilot_cap_frame is not None else 0
    else:
        scene_path = (args.scene if args.scene is not None else DEFAULT_SCENE).resolve()
        out_dir = (args.out_dir if args.out_dir is not None else DEFAULT_OUT_DIR).resolve()
        shots_arg = args.shots if args.shots is not None else "shot-01-java-sea-trapped,shot-03-aft-deck-sailors"
        cap_frame = args.pilot_cap_frame if args.pilot_cap_frame is not None else 302

    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    target_ids = None if shots_arg.strip().lower() == "all" else {s.strip() for s in shots_arg.split(",") if s.strip()}
    max_valid_frame = int(scene["shots"][-1]["endFrame"]) - 1

    use_isolated_props = scene_path != DEFAULT_SCENE.resolve()
    props_tmp_ctx = tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        suffix=".json",
        prefix="remotion_scene_props_",
        delete=False,
    ) if use_isolated_props else None
    props_path: Path | None = None
    try:
        if props_tmp_ctx is not None:
            json.dump({"scene": scene}, props_tmp_ctx)
            props_tmp_ctx.flush()
            props_tmp_ctx.close()
            props_path = Path(props_tmp_ctx.name)

        for idx, shot in enumerate(scene["shots"], start=1):
            sid = shot["id"]
            if target_ids is not None and sid not in target_ids:
                continue
            sf = int(shot["startFrame"])
            ef = int(shot["endFrame"]) - 1
            # Add +2 frame padding buffer when full shot or pilot cap permits so <video> never freezes on boundary
            padded_ef = min(ef + 2, max_valid_frame)
            if cap_frame > 0:
                padded_ef = min(padded_ef, cap_frame)
            name_map = {
                "shot-01-java-sea-trapped": "v1_shot01_warship.mp4",
                "shot-03-aft-deck-sailors": "v1_shot03_aftdeck.mp4",
            }
            out_name = name_map.get(sid, f"v1_shot{idx:02d}_{sid}.mp4")
            export_frame_range(
                out_dir / out_name,
                sf,
                padded_ef,
                gl_backend=gl_backend,
                concurrency=args.concurrency,
                props_file=props_path,
            )
    finally:
        if props_path is not None and props_path.exists():
            props_path.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
