#!/usr/bin/env python3
"""Automated MP4 audit, frame extractor, and 4x3 contact sheet generator."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def make_contact_sheet(
    image_paths: list[Path],
    labels: list[str],
    out_path: Path,
    cols: int = 4,
    rows: int = 3,
    thumb_w: int = 360,
    thumb_h: int = 640,
) -> Path:
    """Stitch extracted frames into a labeled 4x3 contact sheet PNG."""
    sheet = Image.new("RGB", (cols * thumb_w, rows * thumb_h), (12, 16, 28))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for idx, (img_path, label) in enumerate(zip(image_paths, labels)):
        if idx >= cols * rows:
            break
        r = idx // cols
        c = idx % cols
        x0 = c * thumb_w
        y0 = r * thumb_h
        im = Image.open(img_path).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        sheet.paste(im, (x0, y0))
        # Label banner at top-left of tile
        draw.rectangle([x0 + 6, y0 + 6, x0 + 210, y0 + 30], fill=(0, 0, 0))
        draw.text((x0 + 12, y0 + 12), label, fill=(250, 204, 21), font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return out_path


def audit_mp4(
    mp4_path: Path,
    frames_dir: Path,
    contact_sheet_path: Path | None = None,
    num_frames: int = 12,
    motion_pairs: list[tuple[float, float]] | None = None,
    scene_path: Path | None = None,
) -> Path:
    """Verify video/audio streams, sample frames, check motion deltas, and build contact sheet."""
    if not mp4_path.exists():
        raise FileNotFoundError(f"Rendered MP4 not found: {mp4_path}")

    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,width,height,r_frame_rate,duration:format=duration",
                "-of",
                "json",
                str(mp4_path),
            ],
            text=True,
        )
    )

    streams = info["streams"]
    vs = next(s for s in streams if s["codec_type"] == "video")
    aus = next(s for s in streams if s["codec_type"] == "audio")

    assert vs["width"] == 1080 and vs["height"] == 1920, f"Unexpected dimensions: {vs}"
    assert vs["r_frame_rate"] == "30/1", f"Unexpected fps: {vs}"
    assert vs["codec_name"] == "h264", f"Unexpected video codec: {vs}"
    assert aus["codec_name"] == "aac", f"Unexpected audio codec: {aus}"

    vdur = float(vs.get("duration") or info["format"]["duration"])
    adur = float(aus.get("duration") or info["format"]["duration"])
    assert abs(vdur - adur) <= 1.0, f"Video/audio duration mismatch: video={vdur}, audio={adur}"

    print(
        f"[AUDIT] ffprobe OK: {vs['width']}x{vs['height']} {vs['r_frame_rate']} "
        f"{vs['codec_name']}+{aus['codec_name']} video={vdur:.2f}s audio={adur:.2f}s"
    )

    frames_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    labels: list[str] = []
    arrays: list[np.ndarray] = []

    sample_points: list[tuple[float, str]] = []
    if scene_path and scene_path.exists():
        scene_data = json.loads(scene_path.read_text(encoding="utf-8"))
        fps = float(scene_data.get("fps", 30))
        for idx, sh in enumerate(scene_data.get("shots", [])[:12], start=1):
            ts = min(vdur - 0.12, ((sh["startFrame"] + sh["endFrame"]) / 2.0) / fps)
            sample_points.append((max(0.1, ts), f"S{idx:02d} {sh['environment'][:12]} ({ts:.1f}s)"))
    else:
        for idx in range(num_frames):
            ts = min(max(0.2, ((idx + 0.5) / num_frames) * vdur), max(0.2, vdur - 0.15))
            sample_points.append((ts, f"Shot {idx + 1:02d} @ {ts:.1f}s"))

    for idx, (ts, lbl) in enumerate(sample_points):
        out_png = frames_dir / f"shot_{idx + 1:02d}_t{ts:04.1f}s.png"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(out_png)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        arr = np.asarray(Image.open(out_png), dtype=np.float32)
        std = float(arr.std())
        assert std > 15.0, f"{out_png} has low variance (std={std:.2f})"
        print(f"[AUDIT] {out_png.name} (t={ts:.2f}s): std={std:.2f}")
        extracted.append(out_png)
        labels.append(lbl)
        arrays.append(arr)

    # Check consecutive motion pairs inside active shots (e.g. drumming & arrow storm)
    pairs = motion_pairs or [(15.0, 15.5), (23.5, 24.0)]
    for t_a, t_b in pairs:
        if t_b >= vdur:
            continue
        p_a = frames_dir / f"motion_{t_a:.1f}s.png"
        p_b = frames_dir / f"motion_{t_b:.1f}s.png"
        for t, p in [(t_a, p_a), (t_b, p_b)]:
            subprocess.run(
                ["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(p)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        arr_a = np.asarray(Image.open(p_a), dtype=np.float32)
        arr_b = np.asarray(Image.open(p_b), dtype=np.float32)
        # Inspect central action band (exclude bottom caption strip y>1350)
        diff = float(np.mean(np.abs(arr_b[:1350] - arr_a[:1350])))
        print(f"[AUDIT] Action motion diff ({t_a:.1f}s -> {t_b:.1f}s): mean_abs_diff={diff:.2f}")
        assert diff > 1.0, f"Frozen action between {t_a}s and {t_b}s (diff={diff:.2f})"

    sheet_out = contact_sheet_path or (frames_dir / "contact_sheet.png")
    make_contact_sheet(extracted, labels, sheet_out)
    print(f"[AUDIT] Saved contact sheet: {sheet_out}")
    return sheet_out


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit rendered MP4 and generate contact sheet.")
    parser.add_argument("mp4", nargs="?", type=Path, default=Path("out/episode_01_cinematic.mp4"))
    parser.add_argument("--frames-dir", type=Path, default=Path("out/audit_frames/pass_1"))
    parser.add_argument("--contact-sheet", type=Path, default=None)
    parser.add_argument("--num-frames", type=int, default=12)
    parser.add_argument("--scene", type=Path, default=Path("video-engine/public/scene.json"))
    args = parser.parse_args()
    audit_mp4(
        args.mp4,
        args.frames_dir,
        contact_sheet_path=args.contact_sheet,
        num_frames=args.num_frames,
        scene_path=args.scene,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
