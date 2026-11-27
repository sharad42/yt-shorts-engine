#!/usr/bin/env python3
"""Gate 3 post-render validator for Path B Fixed (ffprobe, loudnorm, stereo PCM, captions, frames)."""

from __future__ import annotations

import argparse
import html as html_lib
import json
import math
import re
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
V2_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MP4 = REPO_ROOT / "out" / "sample_path_b_fixed_10s.mp4"
DEFAULT_SHEET = REPO_ROOT / "out" / "sample_path_b_fixed_10s_contact_sheet.png"
SAMPLE_TIMESTAMPS = [0.5, 1.5, 3.0, 5.0, 6.5, 8.2, 9.2]


def run_ffprobe(mp4_path: Path) -> dict:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(mp4_path),
        ],
        text=True,
    )
    return json.loads(out)


def parse_fps(raw: str) -> float:
    if "/" in raw:
        num, den = raw.split("/", 1)
        return float(num) / float(den)
    return float(raw)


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


def inspect_stereo_pcm(mp4_path: Path) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = Path(tmp.name)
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
                "-ar",
                "48000",
                "-ac",
                "2",
                "-f",
                "wav",
                str(wav_path),
            ],
            check=True,
        )
        with wave.open(str(wav_path), "rb") as wf:
            nch = wf.getnchannels()
            sr = wf.getframerate()
            nframes = wf.getnframes()
            raw = wf.readframes(nframes)

        total_samples = nframes * nch
        samples = struct.unpack(f"<{total_samples}h", raw)
        max_abs = max((abs(s) for s in samples), default=0)
        peak_norm = max_abs / 32768.0
        peak_dbfs = 20.0 * math.log10(peak_norm) if peak_norm > 0 else -120.0
        clipped = sum(1 for s in samples if abs(s) >= 32767)

        # Compute 1-second RMS windows to check continuity & cut boundaries (3-4s, 7-8s)
        win_size = sr * nch
        sec_rms_db: list[float] = []
        for idx in range(0, len(samples), win_size):
            chunk = samples[idx : idx + win_size]
            if len(chunk) < win_size // 2:
                continue
            mean_sq = sum((s / 32768.0) ** 2 for s in chunk) / len(chunk)
            rms = math.sqrt(mean_sq)
            sec_rms_db.append(round(20.0 * math.log10(rms) if rms > 1e-8 else -96.0, 2))

        return {
            "channels": nch,
            "sample_rate": sr,
            "frames": nframes,
            "peak_norm": round(peak_norm, 4),
            "peak_dbfs": round(peak_dbfs, 2),
            "clipped_samples": clipped,
            "sec_rms_dbfs": sec_rms_db,
        }
    finally:
        wav_path.unlink(missing_ok=True)


def check_captions_html(captions_html: Path) -> tuple[int, int]:
    text = captions_html.read_text(encoding="utf-8")
    groups = re.findall(r'<div id="cap-g-\d+" class="cap-group">(.*?)</div>', text)
    if not groups:
        raise RuntimeError(f"No .cap-group elements found in {captions_html}")
    violations = 0
    for grp_html in groups:
        words = [html_lib.unescape(w.strip()) for w in re.findall(r"<span[^>]*>(.*?)</span>", grp_html)]
        joined = " ".join(words)
        if re.search(r"[.!?][\"')\]]*\s+\S+", joined) or len(words) > 3:
            print(f"[CAPTION VIOLATION] {joined}")
            violations += 1
    bottom_m = re.search(r"\.cap-layer\s*\{[^}]*bottom:\s*(\d+)px", text, re.DOTALL)
    if not bottom_m:
        raise RuntimeError("Could not verify .cap-layer bottom safe-zone offset")
    bottom_px = int(bottom_m.group(1))
    if not (576 <= bottom_px <= 740):
        raise RuntimeError(f"Caption bottom={bottom_px}px outside Shorts safe zone [576, 740]")
    return len(groups), violations


def extract_frames_and_sheet(mp4_path: Path, frames_dir: Path, sheet_path: Path) -> list[Path]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    for ts in SAMPLE_TIMESTAMPS:
        out_png = frames_dir / f"frame_{ts:.1f}s.png"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                f"{ts:.3f}",
                "-i",
                str(mp4_path),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(out_png),
            ],
            check=True,
        )
        extracted.append(out_png)

    # Build a crisp contact sheet across all extracted timestamps
    thumb_w, thumb_h = 360, 640
    cols = 4
    rows = 2
    pad = 16
    sheet = Image.new("RGB", (cols * thumb_w + (cols + 1) * pad, rows * thumb_h + (rows + 1) * pad), (8, 12, 24))
    draw = ImageDraw.Draw(sheet)
    for idx, png in enumerate(extracted):
        img = Image.open(png).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        r = idx // cols
        c = idx % cols
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + pad)
        sheet.paste(img, (x, y))
        draw.rectangle([x + 8, y + 8, x + 132, y + 40], fill=(10, 15, 30))
        draw.text((x + 16, y + 16), f"t={SAMPLE_TIMESTAMPS[idx]:.1f}s", fill=(250, 204, 21))

    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(sheet_path)
    return extracted


def main() -> int:
    parser = argparse.ArgumentParser(description="Gate 3 post-render validator for Path B Fixed MP4.")
    parser.add_argument("--mp4", type=Path, default=DEFAULT_MP4)
    parser.add_argument("--sheet", type=Path, default=DEFAULT_SHEET)
    args = parser.parse_args()

    mp4_path = args.mp4 if args.mp4.is_absolute() else (REPO_ROOT / args.mp4).resolve()
    if not mp4_path.exists():
        raise FileNotFoundError(f"Missing target MP4: {mp4_path}")

    probe = run_ffprobe(mp4_path)
    v_stream = next((s for s in probe["streams"] if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in probe["streams"] if s.get("codec_type") == "audio"), None)
    if not v_stream or not a_stream:
        raise RuntimeError("Missing required video or audio stream in rendered MP4.")

    w = int(v_stream["width"])
    h = int(v_stream["height"])
    fps = parse_fps(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate"))
    vdur = float(v_stream.get("duration") or probe["format"]["duration"])
    adur = float(a_stream.get("duration") or probe["format"]["duration"])
    av_diff = abs(vdur - adur)

    assert (w, h) == (1080, 1920), f"Unexpected dimensions: {w}x{h}"
    assert abs(fps - 30.0) < 0.05, f"Unexpected FPS: {fps}"
    assert 9.90 <= vdur <= 10.10, f"Unexpected duration: {vdur}"
    assert av_diff <= 0.03, f"A/V sync skew too high: {av_diff:.4f}s"

    ln = measure_loudnorm(mp4_path)
    in_i = float(ln["input_i"])
    in_tp = float(ln["input_tp"])
    in_lra = float(ln["input_lra"])
    assert -15.0 <= in_i <= -13.0, f"Integrated loudness out of spec [-15.0, -13.0]: {in_i}"
    assert in_tp < -0.5, f"True peak too hot (>= -0.5 dBTP): {in_tp}"

    pcm = inspect_stereo_pcm(mp4_path)
    assert pcm["peak_dbfs"] < -0.5, f"Stereo PCM peak >= -0.5 dBFS: {pcm['peak_dbfs']}"
    assert pcm["clipped_samples"] == 0, f"Clipped stereo samples detected: {pcm['clipped_samples']}"
    cut_jumps = [
        round(pcm["sec_rms_dbfs"][3] - pcm["sec_rms_dbfs"][2], 2),
        round(pcm["sec_rms_dbfs"][7] - pcm["sec_rms_dbfs"][6], 2),
    ]
    assert all(db > -32.0 for db in pcm["sec_rms_dbfs"]), f"Near-silent 1s window: {pcm['sec_rms_dbfs']}"

    grp_count, cap_viol = check_captions_html(V2_ROOT / "compositions" / "captions.html")
    assert cap_viol == 0, f"Caption sentence-boundary violations: {cap_viol}"

    frames_dir = V2_ROOT / ".hyperframes" / "gate3_frames"
    sheet_path = args.sheet if args.sheet.is_absolute() else (REPO_ROOT / args.sheet).resolve()
    extracted = extract_frames_and_sheet(mp4_path, frames_dir, sheet_path)

    print(f"[GATE3 PROBE] {w}x{h} @ {fps:.2f}fps vdur={vdur:.3f}s adur={adur:.3f}s av_diff={av_diff:.4f}s")
    print(f"[GATE3 LOUDNORM] I={in_i:.2f} LUFS  TP={in_tp:.2f} dBTP  LRA={in_lra:.2f} LU")
    print(
        f"[GATE3 STEREO_PCM] peak={pcm['peak_dbfs']:.2f} dBFS (norm={pcm['peak_norm']}), "
        f"clipped={pcm['clipped_samples']}, cut_rms_delta_3to4_7to8={cut_jumps} dB"
    )
    print(f"[GATE3 CAPTIONS] groups={grp_count}, violations={cap_viol}")
    print(f"[GATE3 FRAMES] sheet={sheet_path}")
    for p in extracted:
        print(f"  - {p}")
    print("[GATE3 PASS] All automated checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
