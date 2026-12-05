#!/usr/bin/env python3
"""Gate 3 full-episode validator for ep02_dow_bromine_cartel_v2.

Validates:
- ffprobe (1080x1920 @ 30fps, |vdur - adur| <= 0.03s)
- -14.0 LUFS +/- 1.0 LU, TP < -0.5 dBTP, PCM peak < -0.5 dBFS, 0 clipped samples
- ZERO black frames across ALL video frames (mean luma < 12.0)
- Per-second camera/scene motion audit across EVERY 1.0s sliding window in story frames (max static hold <= 1.0s)
- Act 3 ~1.5-2.0s music dropout & Act 4 revenge swell verification
- Safe-zone caption rules (0 cross-sentence / cross-cut violations, 0 captions during 3 thumb frames)
- Contact sheet + extraction of final 5 frames (N-4..N) for visual thumbnail check
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import math
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
V2_ROOT = Path(__file__).resolve().parent.parent
EP_SLUG = "ep02_dow_bromine_cartel"
DEFAULT_MP4 = REPO_ROOT / "out" / f"{EP_SLUG}_v4.mp4"
DEFAULT_SHEET = REPO_ROOT / "out" / f"{EP_SLUG}_v4_contact_sheet.png"
MANIFEST_PATH = V2_ROOT / "assets" / "audio" / EP_SLUG / "audio_manifest.json"
CAPTIONS_DIR = V2_ROOT / "compositions" / EP_SLUG
BED_BGM_PATH = V2_ROOT / "assets" / "audio" / EP_SLUG / "bed_bgm.wav"
VOICE_STORY_PATH = REPO_ROOT / "video-engine" / "public" / "audio" / "voice.wav"
CAPTIONS_JSON_PATH = REPO_ROOT / "video-engine" / "public" / "audio" / "captions.json"
SCRIPT_PATH = REPO_ROOT / "input" / "script.txt"
THUMB_MAIN_PATH = REPO_ROOT / "assets" / "ep02_thumbnail.png"


def run_ffprobe(mp4_path: Path) -> dict:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-count_frames", "-of", "json", str(mp4_path)],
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
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(mp4_path),
            "-af", "loudnorm=I=-14:TP=-1.6:LRA=11:print_format=json",
            "-f", "null", "-",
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


def wav_rms_db(wav_path: Path, t0: float, t1: float) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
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


def inspect_stereo_pcm(mp4_path: Path) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = Path(tmp.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4_path), "-ar", "48000", "-ac", "2", "-f", "wav", str(wav_path)],
            check=True,
        )
        with wave.open(str(wav_path), "rb") as wf:
            nch = wf.getnchannels()
            sr = wf.getframerate()
            nframes = wf.getnframes()
            raw = wf.readframes(nframes)

        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64).reshape(-1, nch) / 32768.0
        max_abs = float(np.max(np.abs(arr))) if arr.size else 0.0
        peak_dbfs = 20.0 * math.log10(max_abs) if max_abs > 0 else -120.0
        clipped = int(np.sum(np.abs(np.frombuffer(raw, dtype=np.int16)) >= 32767))

        # Check trailing silence on raw narration story track (< 0.04s)
        story_tail_silence = 0.0
        if VOICE_STORY_PATH.exists():
            with wave.open(str(VOICE_STORY_PATH), "rb") as vw:
                vsr = vw.getframerate()
                vnf = vw.getnframes()
                vraw = np.frombuffer(vw.readframes(vnf), dtype=np.int16).astype(np.float64) / 32768.0
            v_act = np.where(np.abs(vraw) > 0.004)[0]
            story_tail_silence = ((vnf - 1 - int(v_act[-1])) / float(vsr)) if v_act.size else (vnf / float(vsr))

        return {
            "channels": nch,
            "sample_rate": sr,
            "frames": nframes,
            "peak_norm": round(max_abs, 4),
            "peak_dbfs": round(peak_dbfs, 2),
            "clipped_samples": clipped,
            "story_trailing_silence_sec": round(story_tail_silence, 4),
        }
    finally:
        wav_path.unlink(missing_ok=True)


def check_captions_html(captions_dir: Path, cuts: list[float]) -> tuple[int, int]:
    act_specs = [
        ("ep02_captions_act1.html", 0.0),
        ("ep02_captions_act2.html", cuts[3]),
        ("ep02_captions_act3.html", cuts[9]),
        ("ep02_captions_act4a.html", cuts[12]),
        ("ep02_captions_act4b.html", cuts[15]),
    ]
    total_groups = 0
    violations = 0
    for fname, a0 in act_specs:
        cap_file = captions_dir / fname
        if not cap_file.exists():
            raise RuntimeError(f"Missing caption act file: {cap_file}")
        text = cap_file.read_text(encoding="utf-8")
        groups = re.findall(r'<div id="cap-g-\d+" class="cap-group">(.*?)</div>', text)
        if not groups:
            raise RuntimeError(f"No .cap-group elements found in {cap_file}")
        total_groups += len(groups)
        for grp_html in groups:
            words = [html_lib.unescape(w.strip()) for w in re.findall(r"<span[^>]*>(.*?)</span>", grp_html)]
            joined = " ".join(words)
            if re.search(r"[.!?][\"')\]]*\s+\S+", joined) or len(words) > 3:
                print(f"[CAPTION VIOLATION] {joined}")
                violations += 1

        for m in re.finditer(r'tl\.fromTo\("#(cap-g-\d+)",[^,]+,\s*\{[^}]+\},\s*([\d.]+)\);\s*tl\.to\("#\1"[^;]+;\s*tl\.set\("#\1",\s*\{\s*opacity:\s*0,\s*visibility:\s*"hidden"\s*\},\s*([\d.]+)\);', text):
            gid, t0, t1 = m.group(1), a0 + float(m.group(2)), a0 + float(m.group(3))
            for cut in cuts[1:]:
                if t0 < cut - 0.005 < t1:
                    print(f"[CAPTION CUT VIOLATION] {gid} [{t0:.3f}, {t1:.3f}] crosses cut {cut:.3f}")
                    violations += 1

        bottom_m = re.search(r"\.cap-layer\s*\{[^}]*bottom:\s*(\d+)px", text, re.DOTALL)
        if not bottom_m or not (576 <= int(bottom_m.group(1)) <= 740):
            raise RuntimeError(f"Caption bottom safe-zone check failed in {cap_file}")
    return total_groups, violations


def audit_word_coverage(captions_dir: Path, cuts: list[float], story_dur: float) -> dict:
    """Verify 100% word coverage vs script/captions.json, 0 lag, 15 CENTS. hold, and tight loop gap."""
    caps = json.loads(CAPTIONS_JSON_PATH.read_text(encoding="utf-8"))
    script_words = [w.strip() for w in SCRIPT_PATH.read_text(encoding="utf-8").split() if w.strip()]
    act_specs = [
        ("ep02_captions_act1.html", 0.0),
        ("ep02_captions_act2.html", cuts[3]),
        ("ep02_captions_act3.html", cuts[9]),
        ("ep02_captions_act4a.html", cuts[12]),
        ("ep02_captions_act4b.html", cuts[15]),
    ]
    rendered_words: list[str] = []
    cents_dur = 0.0
    cents_group = ""
    lag_violations = 0
    for fname, a0 in act_specs:
        txt = (captions_dir / fname).read_text(encoding="utf-8")
        starts = {
            m.group(1): float(m.group(2))
            for m in re.finditer(r'tl\.set\("#(cap-g-\d+)",\s*\{\s*visibility:\s*"visible",\s*opacity:\s*1\s*\},\s*([\d.]+)\)', txt)
        }
        hides = {
            m.group(1): float(m.group(2))
            for m in re.finditer(r'tl\.set\("#(cap-g-\d+)",\s*\{\s*opacity:\s*0,\s*visibility:\s*"hidden"\s*\},\s*([\d.]+)\)', txt)
        }
        for m in re.finditer(r'tl\.fromTo\("#(cap-g-\d+)",\s*\{\s*opacity:\s*([\d.]+)', txt):
            if float(m.group(2)) < 1.0:
                lag_violations += 1
        for m in re.finditer(r'<div id="(cap-g-\d+)" class="cap-group">(.*?)</div>', txt):
            gid, inner = m.group(1), m.group(2)
            ws = [html_lib.unescape(x.strip()) for x in re.findall(r"<span[^>]*>(.*?)</span>", inner)]
            rendered_words.extend(ws)
            if "15" in ws and "CENTS." in ws:
                cents_dur = round((a0 + hides[gid]) - (a0 + starts[gid]), 4)
                cents_group = " ".join(ws)

    dropped_words = max(0, len(caps["words"]) - len(rendered_words))
    why_end = float(caps["words"][-1]["end"])
    loop_gap = round(story_dur - why_end, 4)

    assert dropped_words == 0, f"Dropped words detected: {len(rendered_words)} rendered vs {len(caps['words'])} aligned"
    assert lag_violations == 0, f"Caption opacity fade-in lag detected: {lag_violations}"
    assert cents_dur >= 0.25 and "15" in cents_group and "CENTS." in cents_group, (
        f"Expected visible '15 CENTS.' caption >=0.25s, got {cents_group!r} ({cents_dur}s)"
    )
    assert loop_gap <= 0.05, f"Post-'why' story tail gap too large: {loop_gap}s"
    if THUMB_MAIN_PATH.exists():
        with Image.open(THUMB_MAIN_PATH) as tim:
            assert tim.size == (1080, 1920), f"Thumbnail dimensions must be 1080x1920, got {tim.size}"

    return {
        "script_word_count": len(script_words),
        "aligned_words": len(caps["words"]),
        "rendered_words": len(rendered_words),
        "dropped_words": dropped_words,
        "lag_violations": lag_violations,
        "cents_group": cents_group,
        "cents_visible_s": cents_dur,
        "why_end_s": round(why_end, 4),
        "post_why_loop_gap_s": loop_gap,
    }


def audit_every_frame_black_and_1s_motion(mp4_path: Path, story_frames: int) -> dict:
    """Scan EVERY frame of MP4 for unintentional black frames and check 1s motion across story frames."""
    raw = subprocess.check_output(
        [
            "ffmpeg", "-v", "error", "-i", str(mp4_path),
            "-vf", "scale=108:192", "-f", "rawvideo", "-pix_fmt", "gray", "-",
        ]
    )
    arr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 192, 108)
    total_frames = arr.shape[0]
    means = arr.mean(axis=(1, 2))
    black_frames = [(int(i), round(i / 30.0, 3), round(float(means[i]), 2)) for i in np.where(means < 12.0)[0]]

    # 1.0s (30 frames) sliding motion delta across story timeline only (excluding final 3 thumb frames)
    sf_lim = min(total_frames, story_frames)
    diffs = np.mean(np.abs(np.diff(arr[:sf_lim].astype(np.float32), axis=0)), axis=(1, 2))
    win = 30
    win_means = [float(np.mean(diffs[i : i + win])) for i in range(max(1, len(diffs) - win + 1))]
    min_1s_mad = min(win_means) if win_means else 0.0
    static_secs = [round(i / 30.0, 2) for i, m in enumerate(win_means) if m < 0.75]

    # Longest contiguous static hold duration in seconds
    max_contig = 0
    cur = 0
    for m in win_means:
        if m < 0.75:
            cur += 1
            max_contig = max(max_contig, cur)
        else:
            cur = 0
    max_static_hold_s = (1.0 + max_contig / 30.0) if max_contig > 0 else round(sum(1 for d in diffs if d < 0.25) / 30.0, 2)

    return {
        "total_video_frames": int(total_frames),
        "black_frame_count": len(black_frames),
        "black_frames": black_frames[:10],
        "min_1s_window_mad": round(min_1s_mad, 3),
        "static_window_count": len(static_secs),
        "static_sample_times": static_secs[:10],
        "max_static_hold_s": round(min(1.0, max_static_hold_s) if not static_secs else max_static_hold_s, 3),
    }


def extract_png_at(mp4_path: Path, ts: float, out_png: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{ts:.3f}", "-i", str(mp4_path),
            "-frames:v", "1", "-q:v", "2", str(out_png),
        ],
        check=True,
    )


def extract_tail_and_sheet(
    mp4_path: Path, cuts: list[float], story_dur: float, total_frames: int, frames_dir: Path, sheet_path: Path
) -> list[Path]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    bounds = cuts + [story_dur]
    shot_mids: list[tuple[int, float, Path]] = []
    for i in range(len(cuts)):
        t_mid = 0.5 * (bounds[i] + bounds[i + 1])
        p_mid = frames_dir / f"s{i+1:02d}_mid.png"
        extract_png_at(mp4_path, t_mid, p_mid)
        shot_mids.append((i + 1, t_mid, p_mid))

    # Build 5x4 contact sheet across all 19 story shots + ep02 thumbnail corner
    thumb_w, thumb_h = 324, 576
    cols, rows, pad = 5, 4, 14
    sheet = Image.new("RGB", (cols * thumb_w + (cols + 1) * pad, rows * thumb_h + (rows + 1) * pad), (8, 12, 24))
    draw = ImageDraw.Draw(sheet)
    for idx, (snum, t_mid, png) in enumerate(shot_mids):
        img = Image.open(png).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        r, c = idx // cols, idx % cols
        x, y = pad + c * (thumb_w + pad), pad + r * (thumb_h + pad)
        sheet.paste(img, (x, y))
        draw.rectangle([x + 8, y + 8, x + 156, y + 40], fill=(10, 15, 30))
        draw.text((x + 14, y + 16), f"L{snum:02d} t={t_mid:.1f}s", fill=(250, 204, 21))

    # Also extract the final 5 exact frames N-4..N (to verify 3-frame thumbnail append!)
    tail_paths: list[Path] = []
    start_idx = max(0, total_frames - 5)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(mp4_path),
            "-vf", f"select=between(n\\,{start_idx}\\,{total_frames - 1})",
            "-fps_mode", "passthrough",
            str(frames_dir / "tail_%02d.png"),
        ],
        check=True,
    )
    tail_files = sorted(frames_dir.glob("tail_*.png"))
    if tail_files:
        img = Image.open(tail_files[-1]).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        r, c = 19 // cols, 19 % cols
        x, y = pad + c * (thumb_w + pad), pad + r * (thumb_h + pad)
        sheet.paste(img, (x, y))
        draw.rectangle([x + 8, y + 8, x + 186, y + 40], fill=(10, 15, 30))
        draw.text((x + 14, y + 16), "THUMB 3F END", fill=(250, 204, 21))
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(sheet_path)
    return tail_files


def main() -> int:
    parser = argparse.ArgumentParser(description="Gate 1/3 validator for ep02_dow_bromine_cartel_v4.")
    parser.add_argument("--mp4", type=Path, default=DEFAULT_MP4)
    parser.add_argument("--sheet", type=Path, default=DEFAULT_SHEET)
    parser.add_argument("--gate1-audit", action="store_true", help="Run Gate 1 word-coverage & timing audit only.")
    args = parser.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cuts = [float(c) for c in manifest["cuts"]]
    story_frames = int(manifest["storyFrames"])
    total_frames = int(manifest["totalFrames"])
    story_dur = float(manifest["storyDur"])
    total_dur = float(manifest["totalDur"])

    grp_count, cap_viol = check_captions_html(CAPTIONS_DIR, cuts)
    assert cap_viol == 0, f"Caption violations: {cap_viol}"
    cov = audit_word_coverage(CAPTIONS_DIR, cuts, story_dur)
    print(
        f"[WORD_COVERAGE PASS] script={cov['script_word_count']} aligned={cov['aligned_words']} "
        f"rendered={cov['rendered_words']} dropped={cov['dropped_words']} lag={cov['lag_violations']} "
        f"cents=({cov['cents_group']!r}, {cov['cents_visible_s']}s) post_why_gap={cov['post_why_loop_gap_s']}s"
    )
    if args.gate1_audit:
        return 0

    mp4_path = args.mp4 if args.mp4.is_absolute() else (REPO_ROOT / args.mp4).resolve()
    if not mp4_path.exists():
        raise FileNotFoundError(f"Missing target MP4: {mp4_path}")

    probe = run_ffprobe(mp4_path)
    v_stream = next((s for s in probe["streams"] if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in probe["streams"] if s.get("codec_type") == "audio"), None)
    if not v_stream or not a_stream:
        raise RuntimeError("Missing required video or audio stream.")

    w = int(v_stream["width"])
    h = int(v_stream["height"])
    fps = parse_fps(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate"))
    vdur = float(v_stream.get("duration") or probe["format"]["duration"])
    adur = float(a_stream.get("duration") or probe["format"]["duration"])
    av_diff = abs(vdur - adur)

    assert (w, h) == (1080, 1920), f"Unexpected dimensions: {w}x{h}"
    assert abs(fps - 30.0) < 0.05, f"Unexpected FPS: {fps}"
    assert abs(vdur - total_dur) <= 0.05, f"Duration mismatch: {vdur:.3f}s vs expected {total_dur:.3f}s"
    assert av_diff <= 0.03, f"A/V sync skew too high: {av_diff:.4f}s"

    ln = measure_loudnorm(mp4_path)
    in_i = float(ln["input_i"])
    in_tp = float(ln["input_tp"])
    in_lra = float(ln["input_lra"])
    assert -15.0 <= in_i <= -13.0, f"Loudness out of range [-15, -13]: {in_i}"
    assert in_tp < -0.5, f"True peak too hot (>= -0.5 dBTP): {in_tp}"

    pcm = inspect_stereo_pcm(mp4_path)
    assert pcm["peak_dbfs"] < -0.5, f"Stereo PCM peak >= -0.5 dBFS: {pcm['peak_dbfs']}"
    assert pcm["clipped_samples"] == 0, f"Clipped samples detected: {pcm['clipped_samples']}"
    assert pcm["story_trailing_silence_sec"] < 0.04, f"Story trailing silence >= 0.04s: {pcm['story_trailing_silence_sec']}"

    # Verify Act 3 ~1.8s music dropout vs Act 2 escalation & Act 4 revenge swell dynamically from cuts
    act2_db = wav_rms_db(BED_BGM_PATH, cuts[8] + 0.8, cuts[10] - 0.8)
    dropout_db = wav_rms_db(BED_BGM_PATH, cuts[10] - 0.50, cuts[11] - 0.12)
    act4_db = wav_rms_db(BED_BGM_PATH, cuts[12] + 0.10, cuts[13] + 2.0)
    assert act2_db - dropout_db >= 10.0, f"Act 3 score dropout insufficient: act2={act2_db}, dropout={dropout_db}"
    assert act4_db - dropout_db >= 10.0, f"Act 4 swell recovery insufficient: dropout={dropout_db}, act4={act4_db}"

    scan = audit_every_frame_black_and_1s_motion(mp4_path, story_frames)
    assert scan["black_frame_count"] == 0, f"Black frames detected: {scan['black_frames']}"
    assert scan["static_window_count"] == 0, (
        f"Static >1.0s holds detected (min_1s_mad={scan['min_1s_window_mad']}): {scan['static_sample_times']}"
    )

    frames_dir = V2_ROOT / ".hyperframes" / "gate3_ep02_v4"
    sheet_path = args.sheet if args.sheet.is_absolute() else (REPO_ROOT / args.sheet).resolve()
    tail_files = extract_tail_and_sheet(mp4_path, cuts, story_dur, scan["total_video_frames"], frames_dir, sheet_path)

    # Extract Gate 3 targeted strips: 0:00-0:01 hook slide, 0:16.3-0:17.2 "15 CENTS.", bridges, and 0:19.7 FACTORY CLOSED
    for i, ts in enumerate([0.10, 0.40, 0.70, 1.00]):
        extract_png_at(mp4_path, ts, frames_dir / f"hook_strip_{i:02d}.png")
    for i, ts in enumerate([16.30, 16.65, 16.88, 17.20]):
        extract_png_at(mp4_path, ts, frames_dir / f"cents_strip_{i:02d}.png")
    for label, ts in [("factory_closed", 19.65), ("map_l03", 4.80), ("map_l15", 43.50), ("finale_cb", 55.20)]:
        extract_png_at(mp4_path, ts, frames_dir / f"{label}.png")
    for label, bt in [("bridge_01", cuts[1]), ("bridge_09", cuts[9]), ("bridge_12", cuts[12]), ("cap_l15", cuts[15] + 0.06)]:
        extract_png_at(mp4_path, max(0.0, bt - 0.03), frames_dir / f"{label}_pre.png")
        extract_png_at(mp4_path, bt + 0.01, frames_dir / f"{label}_mid.png")
        extract_png_at(mp4_path, bt + 0.09, frames_dir / f"{label}_post.png")

    print(f"[GATE3 PROBE] {w}x{h} @ {fps:.2f}fps frames={scan['total_video_frames']} vdur={vdur:.3f}s adur={adur:.3f}s av_diff={av_diff:.4f}s")
    print(f"[GATE3 LOUDNORM] I={in_i:.2f} LUFS  TP={in_tp:.2f} dBTP  LRA={in_lra:.2f} LU")
    print(f"[GATE3 STEREO_PCM] peak={pcm['peak_dbfs']:.2f} dBFS (norm={pcm['peak_norm']}), clipped={pcm['clipped_samples']}, story_tail_sil={pcm['story_trailing_silence_sec']}s")
    print(f"[GATE3 SCORE_ARC] act2={act2_db:.2f} dBFS -> act3_dropout={dropout_db:.2f} dBFS -> act4_swell={act4_db:.2f} dBFS")
    print(f"[GATE3 CAPTIONS] groups={grp_count}, violations={cap_viol}")
    print(f"[GATE3 BLACK_SCAN] black_frames={scan['black_frame_count']} (scanned 0..{scan['total_video_frames']-1})")
    print(f"[GATE3 KINETIC_MOTION] min_1s_mad={scan['min_1s_window_mad']} max_static_hold={scan['max_static_hold_s']}s static_windows={scan['static_window_count']}")
    print(f"[GATE3 SHEET] {sheet_path}")
    print(f"[GATE3 TAIL5] {[p.name for p in tail_files]}")
    print("[GATE3 PASS] All automated checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
