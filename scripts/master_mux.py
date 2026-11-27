#!/usr/bin/env python3
"""Two-pass -14 LUFS loudness mastering & subtle film grain muxer inspired by Lemo-Opuscar mux.sh."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def measure_loudnorm(mp4_path: Path, target_i: float = -14.0, target_tp: float = -1.2, target_lra: float = 11.0) -> dict[str, str]:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-i",
        str(mp4_path),
        "-af",
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.DOTALL)
    if not m:
        raise RuntimeError(f"Could not parse ffmpeg loudnorm JSON:\n{res.stderr[-500:]}")
    return json.loads(m.group(0))


def probe_video_duration(mp4_path: Path) -> float | None:
    cmd = [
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
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
    raw = res.stdout.strip().rstrip(",")
    return float(raw.splitlines()[0].rstrip(",")) if raw else None


def master_video(
    in_mp4: Path,
    out_mp4: Path,
    grain: int = 2,
    target_i: float = -14.0,
    target_tp: float = -1.6,
    target_lra: float = 11.0,
) -> dict[str, str]:
    stats = measure_loudnorm(in_mp4, target_i, target_tp, target_lra)
    vdur = probe_video_duration(in_mp4)
    ln_filter = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true,"
        "aresample=192000,"
        "alimiter=level_in=1:level_out=1:limit=0.82:attack=2:release=40:level=disabled,"
        "aresample=48000"
    )

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=str(out_mp4.parent),
        prefix=f".master_{out_mp4.stem}_",
        suffix=".mp4",
        delete=False,
    ) as tmp:
        tmp_path = Path(tmp.name)

    try:
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(in_mp4)]
        if grain > 0:
            cmd += [
                "-vf",
                f"noise=alls={grain}:allf=t+u",
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-preset",
                "medium",
                "-pix_fmt",
                "yuv420p",
            ]
        else:
            cmd += ["-c:v", "copy"]

        cmd += [
            "-af",
            ln_filter,
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
        ]
        if vdur is not None:
            cmd += ["-t", f"{vdur:.3f}"]
        cmd += [
            "-movflags",
            "+faststart",
            str(tmp_path),
        ]
        subprocess.run(cmd, check=True)
        shutil.move(str(tmp_path), str(out_mp4))
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    post = measure_loudnorm(out_mp4, target_i, target_tp, target_lra)
    print(
        f"[MASTER] input=({stats['input_i']} LUFS, {stats['input_tp']} dBTP) -> "
        f"output=({post['input_i']} LUFS, {post['input_tp']} dBTP) grain={grain}"
    )
    return post


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply 2-pass -14 LUFS mastering and optional film grain to an MP4.")
    parser.add_argument("--in", dest="in_mp4", type=Path, required=True)
    parser.add_argument("--out", dest="out_mp4", type=Path, required=True)
    parser.add_argument("--grain", type=int, default=2, help="Temporal film grain intensity (0 = disabled).")
    args = parser.parse_args()

    master_video(args.in_mp4, args.out_mp4, grain=args.grain)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
