#!/usr/bin/env python3
"""End-to-end Path B Fixed (Stage3DOnly + Lemo CRT Radar + HyperFrames) 10s Balsa 3D runner."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

V2_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = V2_ROOT.parent
DEFAULT_OUT = REPO_ROOT / "out" / "sample_path_b_fixed_10s.mp4"


def resolve_lemo_home() -> Path:
    env_home = os.getenv("LEMO_OPUSCAR_HOME")
    if env_home and Path(env_home).exists():
        return Path(env_home)
    home_clone = Path.home() / "lemo-opuscar"
    if home_clone.exists():
        return home_clone
    raise FileNotFoundError("Could not find Lemo-Opuscar library (set LEMO_OPUSCAR_HOME).")


def measure_loudnorm(mp4_path: Path) -> dict[str, str]:
    res = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(mp4_path),
            "-af",
            "loudnorm=I=-14:TP=-1.6:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.DOTALL)
    if not m:
        raise RuntimeError(f"Failed to parse loudnorm stats:\n{res.stderr[-400:]}")
    return json.loads(m.group(0))


def master_audio_copy_video(mp4_path: Path) -> dict[str, str]:
    stats = measure_loudnorm(mp4_path)
    vdur = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(mp4_path),
        ],
        text=True,
    ).strip().splitlines()[0].rstrip(",")

    ln = (
        f"loudnorm=I=-14:TP=-1.6:LRA=11:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true,"
        "aresample=192000,"
        "alimiter=level_in=1:level_out=1:limit=0.82:attack=2:release=40:level=disabled,"
        "aresample=48000"
    )

    with tempfile.NamedTemporaryFile(
        dir=str(mp4_path.parent), prefix=".hf_master_", suffix=".mp4", delete=False
    ) as tmp:
        tmp_path = Path(tmp.name)

    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(mp4_path),
                "-c:v",
                "copy",
                "-af",
                ln,
                "-c:a",
                "aac",
                "-b:a",
                "256k",
                "-ar",
                "48000",
                "-t",
                vdur,
                "-movflags",
                "+faststart",
                str(tmp_path),
            ],
            check=True,
        )
        shutil.move(str(tmp_path), str(mp4_path))
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    post = measure_loudnorm(mp4_path)
    print(
        f"[V2 MASTER] input=({stats['input_i']} LUFS, {stats['input_tp']} dBTP) -> "
        f"output=({post['input_i']} LUFS, {post['input_tp']} dBTP)"
    )
    return post


def main() -> int:
    parser = argparse.ArgumentParser(description="Build & master Path B (Stage3DOnly + Lemo + HyperFrames).")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--skip-clips", action="store_true", help="Reuse exported v1 Stage3DOnly & Lemo MP4 clips.")
    parser.add_argument("--skip-asr", action="store_true", help="Skip Whisper ASR pre-check.")
    parser.add_argument("--master-only", action="store_true", help="Only apply -14 LUFS audio master to --out.")
    args = parser.parse_args()

    out_mp4 = args.out if args.out.is_absolute() else (REPO_ROOT / args.out).resolve()
    if args.master_only:
        master_audio_copy_video(out_mp4)
        return 0

    py_win = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    py_exe = str(py_win if py_win.exists() else Path("python3"))

    if not args.skip_asr:
        subprocess.run(
            [
                py_exe,
                str(V2_ROOT / "scripts" / "asr_check.py"),
                "--audio",
                str(REPO_ROOT / "video-engine" / "public" / "audio" / "voice.wav"),
                "--script",
                str(REPO_ROOT / "input" / "script.txt"),
            ],
            check=True,
        )

    if not args.skip_clips:
        subprocess.run([py_exe, str(V2_ROOT / "scripts" / "export_v1_3d_clips.py"), "--concurrency", "2"], check=True)
        lemo_home = resolve_lemo_home()
        subprocess.run(
            [
                "node",
                "core/render/video.mjs",
                str(V2_ROOT / "lemo_scenes" / "shot_02_radar"),
                "--size",
                "1080x1920",
                "--fps",
                "30",
                "--workers",
                "1",
                "--out",
                str(V2_ROOT / "assets" / "video" / "lemo_shot02_radar.mp4"),
            ],
            cwd=str(lemo_home),
            check=True,
        )

    subprocess.run([py_exe, str(V2_ROOT / "scripts" / "prepare_v2_pilot.py")], check=True)

    npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
    subprocess.run([npx_cmd, "--yes", "hyperframes@0.9.102", "check", "--no-cache", "--strict"], cwd=str(V2_ROOT), check=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            npx_cmd,
            "--yes",
            "hyperframes@0.9.102",
            "render",
            "--low-memory-mode",
            "--fps",
            "30",
            "-o",
            str(out_mp4),
        ],
        cwd=str(V2_ROOT),
        check=True,
    )
    master_audio_copy_video(out_mp4)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
