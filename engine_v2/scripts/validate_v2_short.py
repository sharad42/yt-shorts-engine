#!/usr/bin/env python3
"""Hardened Gate 1/3 validator for Path B Fixed episodes (5s-90s Shorts & pilots).

Enforces all Workstream 4 checks cleanly without altering v1 assets:
  1. Zero dropped caption words + min word visibility >= 0.18s
  2. Zero cross-sentence, cross-cut, fade-in lag, or thumbnail-overlap caption violations (safe-zone bottom: 690px)
  3. Zero unintentional black frames across every decoded video frame (mean luma < 12.0)
  4. Sliding 1.0s motion audit across story frames (max static hold <= 1.0s, zero frozen Stage3D clips)
  5. Tight loop-end voice tail (voice.wav trailing silence <= 0.04s, post-word gap <= 0.05s)
  6. Audio mastering & dynamic checks (-14.0 LUFS +/- 1.0 LU, TP < -0.5 dBTP, PCM peak < -0.5 dBFS, 0 clipped, Act 3 dropout)
  7. Contact sheet + final 5 frames (N-4..N) + transition-midpoint strips
  8. Built-in `--negative-tests` proving synthetic dropped words, black frames, and frozen clips fail non-zero.
"""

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
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
V2_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MP4 = REPO_ROOT / "out" / "sample_path_b_fixed_10s.mp4"
DEFAULT_SHEET = REPO_ROOT / "out" / "sample_path_b_fixed_10s_contact_sheet.png"


def run_ffprobe(mp4_path: Path) -> dict[str, Any]:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-count_frames",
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


def inspect_stereo_pcm(mp4_path: Path) -> dict[str, Any]:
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


def wav_rms_db(wav_path: Path, t0: float, t1: float) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        nframes = wf.getnframes()
        s0 = max(0, min(nframes, int(t0 * sr)))
        s1 = max(s0 + 1, min(nframes, int(t1 * sr)))
        wf.setpos(s0)
        raw = wf.readframes(s1 - s0)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if arr.size == 0:
        return -96.0
    rms = float(np.sqrt(np.mean(arr ** 2)))
    return round(20.0 * math.log10(max(1e-7, rms)), 2)


def measure_voice_tail_silence_s(voice_wav: Path, threshold: float = 0.004) -> float:
    with wave.open(str(voice_wav), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if nch > 1:
        arr = arr.reshape(-1, nch).mean(axis=1)
    active = np.where(np.abs(arr) > threshold)[0]
    if active.size == 0:
        return float(len(arr)) / float(sr)
    return round((len(arr) - 1 - int(active[-1])) / float(sr), 4)


def audit_captions_and_coverage(
    caption_files: list[tuple[Path, float]],
    cuts: list[float],
    story_dur: float,
    captions_json: Path | None = None,
    min_word_vis_req: float = 0.18,
    max_loop_gap_req: float = 0.05,
) -> dict[str, Any]:
    """Audit all caption HTML tracks for safe-zone rules, 0 dropped words, min visibility, 0 lag, and 0 boundary crossings."""
    if not caption_files:
        raise ValueError("No caption HTML files provided to validate.")

    rendered_words: list[str] = []
    group_count = 0
    boundary_violations = 0
    lag_violations = 0
    thumb_overlaps = 0
    short_word_violations = 0
    min_word_vis = 999.0

    for cap_path, a0 in caption_files:
        text = cap_path.read_text(encoding="utf-8")
        bottom_m = re.search(r"\.cap-layer\s*\{[^}]*bottom:\s*(\d+)px", text, re.DOTALL)
        if not bottom_m:
            raise ValueError(f"Could not find .cap-layer bottom offset in {cap_path}")
        bottom_px = int(bottom_m.group(1))
        if not (576 <= bottom_px <= 740):
            raise ValueError(f"Caption bottom={bottom_px}px outside Shorts safe zone [576, 740] in {cap_path}")

        groups = re.findall(r'<div id="(cap-g-\d+)" class="cap-group">(.*?)</div>', text)
        if not groups:
            raise ValueError(f"No .cap-group elements found in {cap_path}")

        hides = {
            m.group(1): float(m.group(2))
            for m in re.finditer(r'tl\.set\("#(cap-g-\d+)",\s*\{\s*opacity:\s*0,\s*visibility:\s*"hidden"\s*\},\s*([\d.]+)\)', text)
        }
        # Support both zero-lag opacity=1 set and legacy fromTo opacity checks
        for m in re.finditer(r'tl\.fromTo\("#(cap-g-\d+)",\s*\{\s*opacity:\s*([\d.]+)', text):
            if float(m.group(2)) < 0.99:
                lag_violations += 1

        # Group window extraction from tl.set visible -> tl.set hidden (or tl.fromTo -> tl.set hidden)
        vis_starts: dict[str, float] = {}
        for m in re.finditer(r'tl\.(?:set|fromTo)\("#(cap-g-\d+)",[^;]*,\s*([\d.]+)\)', text):
            gid = m.group(1)
            t_val = float(m.group(2))
            if gid not in vis_starts:
                vis_starts[gid] = t_val

        # Word highlight onsets
        word_onsets = {
            m.group(1): float(m.group(2))
            for m in re.finditer(r'tl\.to\("#(cap-w-\d+-\d+)",\s*\{\s*color:\s*"#FACC15"[^}]*\},\s*([\d.]+)\)', text)
        }

        for gid, grp_html in groups:
            group_count += 1
            spans = re.findall(r'<span[^>]*id="([^"]+)"[^>]*>(.*?)</span>', grp_html)
            if not spans:
                # Fallback if older id pattern differs
                words_only = [html_lib.unescape(w.strip()) for w in re.findall(r"<span[^>]*>(.*?)</span>", grp_html)]
                spans = [(f"{gid}-w{i}", w) for i, w in enumerate(words_only)]

            words = [html_lib.unescape(w.strip()) for _, w in spans if w.strip()]
            rendered_words.extend(words)
            joined = " ".join(words)
            if re.search(r"[.!?][\"')\]]*\s+\S+", joined) or len(words) > 3:
                print(f"[CAPTION VIOLATION] Cross-sentence or >3w group: {joined!r}")
                boundary_violations += 1

            g_start = a0 + vis_starts.get(gid, 0.0)
            g_end = a0 + hides.get(gid, g_start + 0.5)
            if g_end > story_dur + 0.004:
                print(f"[CAPTION THUMB OVERLAP] {gid} ends {g_end:.3f}s > story_dur {story_dur:.3f}s")
                thumb_overlaps += 1

            for sid, wtxt in spans:
                if sid in word_onsets:
                    w_vis = max(0.0, g_end - (a0 + word_onsets[sid]))
                else:
                    w_vis = max(0.0, (g_end - g_start) / max(1, len(spans)))
                min_word_vis = min(min_word_vis, w_vis)
                if w_vis < min_word_vis_req - 0.005:
                    print(f"[CAPTION WORD TOO SHORT] {sid} ({wtxt!r}) visible {w_vis:.3f}s < {min_word_vis_req:.2f}s")
                    short_word_violations += 1

            for cut in cuts:
                if g_start < cut - 0.005 < g_end:
                    print(f"[CAPTION CUT VIOLATION] {gid} [{g_start:.3f}, {g_end:.3f}] crosses cut {cut:.3f}")
                    boundary_violations += 1

    dropped_words = 0
    aligned_count = len(rendered_words)
    loop_gap = 0.0
    if captions_json and captions_json.exists():
        caps = json.loads(captions_json.read_text(encoding="utf-8"))
        caps_words = [w for w in caps.get("words", []) if float(w["start"]) < story_dur - 0.015]
        aligned_count = len(caps_words)
        dropped_words = max(0, aligned_count - len(rendered_words))
        if caps_words:
            last_end = float(caps_words[-1]["end"])
            loop_gap = round(story_dur - last_end, 4)

    return {
        "groups": group_count,
        "aligned_words": aligned_count,
        "rendered_words": len(rendered_words),
        "dropped_words": dropped_words,
        "boundary_violations": boundary_violations,
        "lag_violations": lag_violations,
        "thumb_overlaps": thumb_overlaps,
        "short_word_violations": short_word_violations,
        "min_word_vis_s": round(min_word_vis if min_word_vis < 900 else 0.0, 4),
        "loop_gap_s": loop_gap,
        "max_loop_gap_req": max_loop_gap_req,
    }


def audit_every_frame_black_and_1s_motion(
    mp4_path: Path,
    story_frames: int,
    fps: float = 30.0,
    black_luma_thresh: float = 12.0,
    static_mad_thresh: float = 0.75,
) -> dict[str, Any]:
    """Decode every frame via ffmpeg and check for black frames and 1.0s sliding static holds."""
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(mp4_path),
            "-vf",
            "scale=108:192",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-",
        ]
    )
    arr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 192, 108)
    total_frames = int(arr.shape[0])
    means = arr.mean(axis=(1, 2))
    black_frames = [
        (int(i), round(i / fps, 3), round(float(means[i]), 2))
        for i in np.where(means < black_luma_thresh)[0]
    ]

    sf_lim = min(total_frames, story_frames)
    diffs = np.mean(np.abs(np.diff(arr[:sf_lim].astype(np.float32), axis=0)), axis=(1, 2))
    win = max(1, int(round(fps)))
    win_means = [float(np.mean(diffs[i : i + win])) for i in range(max(1, len(diffs) - win + 1))]
    min_1s_mad = min(win_means) if win_means else 0.0
    static_secs = [round(i / fps, 2) for i, m in enumerate(win_means) if m < static_mad_thresh]

    max_contig = 0
    cur = 0
    for m in win_means:
        if m < static_mad_thresh:
            cur += 1
            max_contig = max(max_contig, cur)
        else:
            cur = 0

    max_contig_still = 0
    cur_still = 0
    for d in diffs:
        if d < 0.22:
            cur_still += 1
            max_contig_still = max(max_contig_still, cur_still)
        else:
            cur_still = 0

    win_hold_s = ((win + max_contig - 1) / fps) if max_contig > 0 else 0.0
    contig_still_s = ((max_contig_still + 1) / fps) if max_contig_still > 0 else 0.0
    max_static_hold_s = max(win_hold_s, contig_still_s)

    return {
        "total_video_frames": total_frames,
        "black_frame_count": len(black_frames),
        "black_frames": black_frames[:10],
        "min_1s_window_mad": round(min_1s_mad, 3),
        "static_window_count": len(static_secs),
        "static_sample_times": static_secs[:10],
        "max_static_hold_s": round(max_static_hold_s, 3),
    }


def extract_png_at(mp4_path: Path, ts: float, out_png: Path) -> None:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{max(0.0, ts):.3f}",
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


def extract_visual_strips(
    mp4_path: Path,
    cuts: list[float],
    story_dur: float,
    total_frames: int,
    frames_dir: Path,
    sheet_path: Path,
) -> dict[str, Any]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    bounds = sorted(set([0.0] + [c for c in cuts if 0.05 < c < story_dur - 0.05] + [story_dur]))
    timestamps: list[float] = []
    if len(bounds) >= 2:
        for i in range(len(bounds) - 1):
            timestamps.append(round(0.5 * (bounds[i] + bounds[i + 1]), 3))
    else:
        timestamps = [round(story_dur * f, 3) for f in (0.15, 0.35, 0.55, 0.75, 0.90)]

    # Always include transition midpoints for cuts (excluding 0.0)
    trans_paths: list[Path] = []
    for idx, c in enumerate([c for c in cuts if 0.05 < c < story_dur - 0.05], start=1):
        p_t = frames_dir / f"transition_{idx:02d}_t{c:.2f}s.png"
        extract_png_at(mp4_path, c, p_t)
        trans_paths.append(p_t)

    mid_paths: list[tuple[float, Path]] = []
    for idx, ts in enumerate(timestamps, start=1):
        p_m = frames_dir / f"shot_{idx:02d}_t{ts:.2f}s.png"
        extract_png_at(mp4_path, ts, p_m)
        mid_paths.append((ts, p_m))

    # Last 5 exact frames N-4..N
    tail_paths: list[Path] = []
    start_idx = max(0, total_frames - 5)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(mp4_path),
            "-vf",
            f"select=gte(n\\,{start_idx})",
            "-fps_mode",
            "vfr",
            str(frames_dir / "last5_idx_%02d.png"),
        ],
        check=True,
    )
    tail_paths = sorted(frames_dir.glob("last5_idx_*.png"))

    # Combine last 5 frames into one horizontal verification strip
    last5_strip = frames_dir / "last5_strip.png"
    if tail_paths:
        tw, th = 270, 480
        strip = Image.new("RGB", (tw * len(tail_paths) + 10 * (len(tail_paths) + 1), th + 48), (8, 12, 24))
        d_st = ImageDraw.Draw(strip)
        for i, tp in enumerate(tail_paths):
            im = Image.open(tp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            x = 10 + i * (tw + 10)
            strip.paste(im, (x, 38))
            d_st.text((x + 8, 10), f"F{start_idx + i}", fill=(250, 204, 21))
        strip.save(last5_strip)

    # Contact sheet of midpoints + transitions
    tiles = mid_paths + [(float(c), tp) for c, tp in zip([c for c in cuts if 0.05 < c < story_dur - 0.05], trans_paths)]
    cols = min(4, max(1, len(tiles)))
    rows = max(1, math.ceil(len(tiles) / cols))
    thumb_w, thumb_h, pad = 324, 576, 14
    sheet = Image.new("RGB", (cols * thumb_w + (cols + 1) * pad, rows * thumb_h + (rows + 1) * pad), (8, 12, 24))
    draw = ImageDraw.Draw(sheet)
    for idx, (ts, png) in enumerate(tiles):
        im = Image.open(png).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        r, c = idx // cols, idx % cols
        x, y = pad + c * (thumb_w + pad), pad + r * (thumb_h + pad)
        sheet.paste(im, (x, y))
        tag = "CUT" if png in trans_paths else "SHOT"
        draw.rectangle([x + 8, y + 8, x + 190, y + 40], fill=(10, 15, 30))
        draw.text((x + 14, y + 16), f"{tag} t={ts:.2f}s", fill=(250, 204, 21))
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(sheet_path)

    return {
        "sheet": str(sheet_path),
        "last5_strip": str(last5_strip) if tail_paths else None,
        "transition_frames": [str(p) for p in trans_paths],
        "shot_frames": [str(p) for _, p in mid_paths],
    }


def run_negative_self_tests() -> int:
    """Prove validator catches synthetic dropped words, black frames, and frozen clips."""
    print("[NEG_TEST] Running hardened validator negative tests...")
    with tempfile.TemporaryDirectory(prefix="val_neg_") as td:
        tmp = Path(td)

        # Test 1: Synthetic black frame MP4 must be flagged
        blk_mp4 = tmp / "black_mid.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=blue:s=108x192:r=30:d=1.4",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=108x192:r=30:d=0.4",
                "-f",
                "lavfi",
                "-i",
                "color=c=red:s=108x192:r=30:d=1.0",
                "-filter_complex",
                "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]",
                "-map",
                "[v]",
                "-pix_fmt",
                "yuv420p",
                str(blk_mp4),
            ],
            check=True,
        )
        blk_audit = audit_every_frame_black_and_1s_motion(blk_mp4, story_frames=84)
        assert blk_audit["black_frame_count"] >= 10, f"Black frame detector missed synthetic black gap: {blk_audit}"
        assert blk_audit["max_static_hold_s"] > 1.0, f"Static hold detector missed flat synthetic video: {blk_audit}"
        print(
            f"[NEG_TEST PASS 1] Caught black_frame_count={blk_audit['black_frame_count']} "
            f"and static_hold={blk_audit['max_static_hold_s']}s on synthetic failing MP4."
        )

        # Test 2: Synthetic dropped caption word must be flagged
        cap_json = tmp / "captions.json"
        cap_json.write_text(
            json.dumps(
                {
                    "words": [
                        {"word": "First", "start": 0.1, "end": 0.4},
                        {"word": "second", "start": 0.5, "end": 0.8},
                        {"word": "DROPPED_LAST.", "start": 0.9, "end": 1.3},
                    ]
                }
            ),
            encoding="utf-8",
        )
        cap_html = tmp / "captions.html"
        cap_html.write_text(
            """<!doctype html><html><template><style>
.cap-layer { bottom: 690px; }
</style><div id="root"><div class="cap-layer">
<div id="cap-g-0" class="cap-group"><span id="cap-w-0-0">FIRST</span><span id="cap-w-0-1">SECOND</span></div>
</div></div><script>
const tl = gsap.timeline();
tl.set("#cap-g-0", { visibility: "visible", opacity: 1 }, 0.100);
tl.to("#cap-w-0-0", { color: "#FACC15" }, 0.100);
tl.to("#cap-w-0-1", { color: "#FACC15" }, 0.500);
tl.set("#cap-g-0", { opacity: 0, visibility: "hidden" }, 1.300);
</script></template></html>""",
            encoding="utf-8",
        )
        cap_audit = audit_captions_and_coverage([(cap_html, 0.0)], cuts=[], story_dur=2.0, captions_json=cap_json)
        assert cap_audit["dropped_words"] == 1, f"Dropped word detector missed 1 missing word: {cap_audit}"
        print(f"[NEG_TEST PASS 2] Caught dropped_words={cap_audit['dropped_words']} on synthetic caption HTML.")
    print("[NEG_TEST ALL PASSED] Negative tests confirmed non-zero rejection behavior.")
    return 0


def validate_episode(
    mp4_path: Path,
    slug: str | None = None,
    manifest_path: Path | None = None,
    captions_arg: Path | None = None,
    captions_json: Path | None = None,
    voice_wav: Path | None = None,
    bgm_wav: Path | None = None,
    sheet_path: Path | None = None,
    gate1_only: bool = False,
) -> dict[str, Any]:
    results: list[tuple[str, str, str]] = []

    manifest: dict[str, Any] = {}
    if slug and not manifest_path:
        cand = V2_ROOT / "episodes" / slug / "manifest.json"
        if cand.exists():
            manifest_path = cand
    if manifest_path and manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    ep_dir = (V2_ROOT / "episodes" / slug) if slug else None
    has_thumb = bool(manifest.get("has_thumbnail")) or (
        ep_dir is not None and (ep_dir / "assets" / "thumbnail.png").exists()
    )
    cuts = [float(c) for c in manifest.get("cuts", [])]

    if not captions_json and ep_dir:
        cand = ep_dir / "audio" / "captions.json"
        if cand.exists():
            captions_json = cand
    if not voice_wav and ep_dir:
        cand = ep_dir / "audio" / "voice.wav"
        if cand.exists():
            voice_wav = cand
    if not bgm_wav and ep_dir:
        cand = ep_dir / "audio" / "bed_bgm.wav"
        if cand.exists():
            bgm_wav = cand

    caption_files: list[tuple[Path, float]] = []
    if captions_arg:
        if captions_arg.is_dir():
            for p in sorted(captions_arg.glob("*caption*.html")):
                caption_files.append((p, 0.0))
        elif captions_arg.exists():
            caption_files.append((captions_arg, 0.0))
    elif ep_dir and (ep_dir / "compositions" / "captions.html").exists():
        caption_files.append((ep_dir / "compositions" / "captions.html", 0.0))
    elif (V2_ROOT / "compositions" / "captions.html").exists() and not slug:
        caption_files.append((V2_ROOT / "compositions" / "captions.html", 0.0))

    if gate1_only:
        total_dur = float(manifest.get("total_dur", 6.0))
        story_dur = total_dur - (0.10 if has_thumb else 0.0)
        if caption_files:
            cap = audit_captions_and_coverage(caption_files, cuts=cuts, story_dur=story_dur, captions_json=captions_json)
            assert cap["dropped_words"] == 0, f"Dropped words: {cap['dropped_words']}"
            assert cap["boundary_violations"] == 0, f"Caption boundary violations: {cap['boundary_violations']}"
            assert cap["lag_violations"] == 0, f"Caption lag violations: {cap['lag_violations']}"
            assert cap["thumb_overlaps"] == 0, f"Thumbnail caption overlap: {cap['thumb_overlaps']}"
            assert cap["short_word_violations"] == 0, f"Short word visibility <0.18s: {cap['short_word_violations']}"
            results.append(("captions_gate1", "PASS", f"groups={cap['groups']} min_vis={cap['min_word_vis_s']}s dropped=0"))
        if voice_wav and voice_wav.exists():
            tail_s = measure_voice_tail_silence_s(voice_wav)
            assert tail_s <= 0.04, f"voice.wav tail silence {tail_s}s > 0.04s"
            results.append(("voice_tail_silence", "PASS", f"{tail_s}s <= 0.04s"))
        return {"mode": "gate1", "checks": results}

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
    assert 5.0 <= vdur <= 90.0, f"Episode duration {vdur}s outside 5-90s Shorts range"
    assert av_diff <= 0.04, f"A/V sync skew too high: {av_diff:.4f}s"
    results.append(("ffprobe_stream", "PASS", f"{w}x{h} @ {fps:.2f}fps vdur={vdur:.3f}s adur={adur:.3f}s av_diff={av_diff:.4f}s"))

    story_dur = vdur - (0.10 if has_thumb else 0.0)
    story_frames = int(round(story_dur * fps))

    ln = measure_loudnorm(mp4_path)
    in_i = float(ln["input_i"])
    in_tp = float(ln["input_tp"])
    assert -15.0 <= in_i <= -13.0, f"Loudness out of [-15.0, -13.0]: {in_i}"
    assert in_tp < -0.5, f"True peak too hot >= -0.5 dBTP: {in_tp}"
    results.append(("loudnorm_lufs", "PASS", f"I={in_i:.2f} LUFS, TP={in_tp:.2f} dBTP, LRA={ln['input_lra']}"))

    pcm = inspect_stereo_pcm(mp4_path)
    assert pcm["peak_dbfs"] < -0.5, f"Stereo PCM peak >= -0.5 dBFS: {pcm['peak_dbfs']}"
    assert pcm["clipped_samples"] == 0, f"Clipped stereo samples detected: {pcm['clipped_samples']}"
    results.append(("stereo_pcm", "PASS", f"peak={pcm['peak_dbfs']:.2f} dBFS, clipped=0"))

    if bgm_wav and bgm_wav.exists() and manifest.get("dropout_start") is not None and manifest.get("dropout_end") is not None:
        d0, d1 = float(manifest["dropout_start"]), float(manifest["dropout_end"])
        db_drop = wav_rms_db(bgm_wav, d0 + 0.05, d1 - 0.05)
        assert db_drop <= -40.0, f"Act 3 dropout BGM too loud ({db_drop} dBFS > -40 dBFS)"
        results.append(("act3_music_dropout", "PASS", f"[{d0:.2f}s..{d1:.2f}s] BGM RMS={db_drop:.2f} dBFS"))

    if voice_wav and voice_wav.exists():
        tail_s = measure_voice_tail_silence_s(voice_wav)
        assert tail_s <= 0.04, f"voice.wav trailing silence too long: {tail_s}s > 0.04s"
        results.append(("voice_tail_silence", "PASS", f"tail={tail_s:.4f}s <= 0.04s"))

    if caption_files:
        cap = audit_captions_and_coverage(
            caption_files,
            cuts=cuts,
            story_dur=story_dur,
            captions_json=captions_json,
        )
        assert cap["dropped_words"] == 0, f"Dropped caption words: {cap['dropped_words']}"
        assert cap["boundary_violations"] == 0, f"Caption boundary violations: {cap['boundary_violations']}"
        assert cap["lag_violations"] == 0, f"Caption lag violations: {cap['lag_violations']}"
        assert cap["thumb_overlaps"] == 0, f"Caption overlaps thumbnail frames: {cap['thumb_overlaps']}"
        assert cap["short_word_violations"] == 0, f"Word visibility <0.18s violations: {cap['short_word_violations']}"
        if captions_json and captions_json.exists():
            assert cap["loop_gap_s"] <= 0.05, f"Post-word story loop gap too large: {cap['loop_gap_s']}s"
        results.append(
            (
                "captions_coverage",
                "PASS",
                f"words={cap['rendered_words']}/{cap['aligned_words']} dropped=0 min_vis={cap['min_word_vis_s']}s loop_gap={cap['loop_gap_s']}s",
            )
        )

    motion = audit_every_frame_black_and_1s_motion(mp4_path, story_frames=story_frames, fps=fps)
    assert motion["black_frame_count"] == 0, f"Black frames detected: {motion['black_frames']}"
    assert motion["max_static_hold_s"] <= 1.0, (
        f"Static hold {motion['max_static_hold_s']}s > 1.0s at {motion['static_sample_times']}"
    )
    results.append(
        (
            "black_and_motion",
            "PASS",
            f"frames={motion['total_video_frames']} black=0 min_1s_MAD={motion['min_1s_window_mad']} max_static={motion['max_static_hold_s']}s",
        )
    )

    frames_dir = (ep_dir / ".gate3_frames") if ep_dir else (V2_ROOT / ".hyperframes" / "gate3_frames")
    eff_sheet = sheet_path or (mp4_path.parent / f"{mp4_path.stem}_contact_sheet.png")
    strips = extract_visual_strips(
        mp4_path=mp4_path,
        cuts=cuts,
        story_dur=story_dur,
        total_frames=motion["total_video_frames"],
        frames_dir=frames_dir,
        sheet_path=eff_sheet,
    )
    results.append(("visual_strips", "PASS", f"sheet={strips['sheet']} last5={strips['last5_strip']}"))
    return {"mode": "gate3", "checks": results, "strips": strips, "motion": motion}


def main() -> int:
    parser = argparse.ArgumentParser(description="Hardened Gate 1/3 validator for Path B Fixed MP4s (5-90s).")
    parser.add_argument("--slug", default="", help="Episode slug under engine_v2/episodes/<slug>.")
    parser.add_argument("--mp4", type=Path, default=DEFAULT_MP4)
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--captions", type=Path, default=None)
    parser.add_argument("--captions-json", type=Path, default=None)
    parser.add_argument("--voice-wav", type=Path, default=None)
    parser.add_argument("--bgm-wav", type=Path, default=None)
    parser.add_argument("--sheet", type=Path, default=None)
    parser.add_argument("--gate1-only", action="store_true")
    parser.add_argument("--negative-tests", action="store_true", help="Run built-in negative detection self-tests.")
    args = parser.parse_args()

    if args.negative_tests:
        return run_negative_self_tests()

    mp4_path = args.mp4 if args.mp4.is_absolute() else (REPO_ROOT / args.mp4).resolve()
    res = validate_episode(
        mp4_path=mp4_path,
        slug=args.slug or None,
        manifest_path=args.manifest,
        captions_arg=args.captions,
        captions_json=args.captions_json,
        voice_wav=args.voice_wav,
        bgm_wav=args.bgm_wav,
        sheet_path=args.sheet,
        gate1_only=args.gate1_only,
    )
    for name, status, detail in res["checks"]:
        print(f"[QA {status}] {name:20s} | {detail}")
    print("[VALIDATE_V2_SHORT PASS] All automated checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
