#!/usr/bin/env python3
"""Render all 5 Lemo 2D inserts (--workers 1) and all 14 Stage3DOnly 3D clips (--concurrency 2)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

EP_DIR = Path(__file__).resolve().parent
V2_ROOT = EP_DIR.parent.parent
REPO_ROOT = V2_ROOT.parent


def resolve_lemo_home() -> Path:
    env_home = os.getenv("LEMO_OPUSCAR_HOME")
    if env_home and Path(env_home).exists():
        return Path(env_home)
    home_clone = Path.home() / "lemo-opuscar"
    if home_clone.exists():
        return home_clone
    raise FileNotFoundError("Could not find Lemo-Opuscar directory.")


def main() -> int:
    lemo_home = resolve_lemo_home()
    lemo_jobs = json.loads((EP_DIR / "lemo_jobs.json").read_text(encoding="utf-8"))

    for job in lemo_jobs:
        scene_dir = (EP_DIR / job["scene_dir"]).resolve()
        out_mp4 = (EP_DIR / job["mp4"]).resolve()
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "node",
            str(lemo_home / "core" / "render" / "video.mjs"),
            str(scene_dir),
            "--size", "1080x1920",
            "--fps", "30",
            "--workers", "1",
            "--q", f"dur={job['dur']:.3f}",
            "--out", str(out_mp4),
        ]
        print("+", " ".join(cmd), flush=True)
        subprocess.run(cmd, cwd=str(lemo_home), check=True)

    py_exe = str(REPO_ROOT / ".venv" / "Scripts" / "python.exe")
    cmd_3d = [
        py_exe,
        str(V2_ROOT / "scripts" / "export_v1_3d_clips.py"),
        "--episode", "ep03_five_tire_timmy",
        "--concurrency", "2",
    ]
    print("+", " ".join(cmd_3d), flush=True)
    subprocess.run(cmd_3d, cwd=str(REPO_ROOT), check=True)
    print("[ALL CLIPS RENDERED]", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
