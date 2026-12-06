#!/usr/bin/env python3
"""Deterministic binary PASS/FAIL validator for Engine v3 Shorts (zero subjective scoring)."""

from __future__ import annotations

import argparse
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

from engine_v3.build_audio import (
    VoiceCastIntegrityError,
    assert_voice_cast_lock,
    evaluate_asr_lines,
    normalize_en,
    resolve_cast_registry,
    verify_asr_pronunciation,
)
from engine_v3.config import (
    ACT3_DROPOUT_MIN_S,
    ALLOWED_TRANSITIONS,
    CAPTION_BOTTOM_PX,
    CAPTION_FONT_MIN_PX,
    CAPTION_LEFT_PX,
    CAPTION_RIGHT_PX,
    CAPTION_STROKE_PX,
    COMPOSITOR_DIR,
    FPS,
    HEIGHT,
    LUFS_TOLERANCE,
    MAX_LOOP_GAP_S,
    MAX_POST_SPEECH_TAIL_S,
    MAX_TRUE_PEAK_DB,
    MIN_ASR_MATCH_RATIO,
    MIN_WORD_VIS_S,
    REPO_ROOT,
    TARGET_LUFS,
    THUMBNAIL_TAIL_FRAMES,
    WIDTH,
    get_episode_paths,
)


def run_ffprobe(mp4_path: Path) -> dict[str, Any]:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-count_frames", "-of", "json", str(mp4_path)],
        text=True,
    )
    return json.loads(out)


def parse_fps(raw: str) -> float:
    if "/" in raw:
        n, d = raw.split("/", 1)
        return float(n) / max(1.0, float(d))
    return float(raw)


def measure_loudnorm(mp4_path: Path) -> dict[str, str]:
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp4_path), "-af", "loudnorm=I=-14:TP=-1.6:LRA=11:print_format=json", "-f", "null", "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.DOTALL)
    if not m:
        raise RuntimeError(f"Failed to parse loudnorm stats: {res.stderr[-300:]}")
    return json.loads(m.group(0))


def run_ffmpeg_blackdetect(mp4_path: Path) -> list[dict[str, float]]:
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp4_path), "-vf", "blackdetect=d=0.02:pix_th=0.10", "-an", "-f", "null", "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    hits: list[dict[str, float]] = []
    for m in re.finditer(r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)", res.stderr):
        hits.append({"start": float(m.group(1)), "end": float(m.group(2)), "duration": float(m.group(3))})
    return hits


def inspect_stereo_pcm(mp4_path: Path) -> dict[str, Any]:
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
        samples = struct.unpack(f"<{nframes * nch}h", raw)
        max_abs = max((abs(s) for s in samples), default=0)
        peak_norm = max_abs / 32768.0
        peak_dbfs = 20.0 * math.log10(peak_norm) if peak_norm > 0 else -120.0
        clipped = sum(1 for s in samples if abs(s) >= 32767)
        return {"channels": nch, "sample_rate": sr, "peak_dbfs": round(peak_dbfs, 2), "clipped_samples": clipped}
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
    return round(20.0 * math.log10(max(1e-7, float(np.sqrt(np.mean(arr ** 2))))), 2)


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
        return len(arr) / float(sr)
    return round((len(arr) - 1 - int(active[-1])) / float(sr), 4)


def check_voice_line_envelopes(voice_wav: Path, meta_json: Path) -> list[str]:
    meta = json.loads(meta_json.read_text(encoding="utf-8"))
    with wave.open(str(voice_wav), "rb") as wf:
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    issues: list[str] = []
    win = max(8, int(0.004 * sr))
    for row in meta.get("lines", []):
        s0 = max(0, int(round(float(row["start_s"]) * sr)))
        s1 = min(len(arr), int(round(float(row["end_s"]) * sr)))
        if s1 - s0 < win * 4:
            continue
        head_peak = float(np.max(np.abs(arr[s0 : s0 + win])))
        tail_peak = float(np.max(np.abs(arr[s1 - win : s1])))
        if head_peak > 0.25:
            issues.append(f"Line {row['line']} head clipped (first 4ms peak={head_peak:.3f})")
        if tail_peak > 0.25:
            issues.append(f"Line {row['line']} tail clipped (last 4ms peak={tail_peak:.3f})")
    return issues


# --- Individual Binary Gates ---
def gate_voice_cast_integrity(manifest: dict[str, Any], meta_json: Path | None) -> tuple[bool, str]:
    try:
        registry = resolve_cast_registry(manifest)
        assert_voice_cast_lock(manifest.get("dialogue", []), registry)
        if meta_json and meta_json.exists():
            meta = json.loads(meta_json.read_text(encoding="utf-8"))
            seen: dict[str, set[str]] = {}
            for row in meta.get("lines", []):
                seen.setdefault(str(row["character_id"]), set()).add(str(row["voice_id"]))
            bad = {c: sorted(v) for c, v in seen.items() if len(v) != 1}
            if bad:
                return False, f"Voice swap in voice_lines_meta.json: {bad}"
            return True, f"locked_chars={len(seen)} swaps=0"
        return True, f"manifest_cast_locked={len(registry)} swaps=0"
    except (VoiceCastIntegrityError, Exception) as exc:  # noqa: BLE001
        return False, str(exc)


def _eval_js_caption_schedule(captions_json_data: dict[str, Any], cuts: list[float], story_dur: float) -> list[dict[str, Any]]:
    js_path = COMPOSITOR_DIR / "lib" / "captions.js"
    node_code = (
        "const cap = require(process.argv[1]);"
        "const payload = JSON.parse(process.argv[2]);"
        "const out = cap.buildCaptionGroups(payload.words, payload.cuts, payload.story_dur);"
        "process.stdout.write(JSON.stringify(out));"
    )
    arg = json.dumps({"words": captions_json_data.get("words", []), "cuts": cuts, "story_dur": story_dur})
    res = subprocess.check_output(["node", "-e", node_code, str(js_path), arg], text=True)
    return json.loads(res)


def gate_captions(
    manifest: dict[str, Any],
    captions_json: Path,
    index_html: Path | None,
) -> tuple[tuple[bool, str], tuple[bool, str]]:
    story_dur = float(manifest.get("story_dur", 8.0))
    story_frames = int(round(story_dur * FPS))
    cuts = [float(c) for c in manifest.get("cuts", [])]
    cut_frames = sorted(int(round(c * FPS)) for c in cuts if 0 < c < story_dur)

    caps_data = json.loads(captions_json.read_text(encoding="utf-8"))
    spoken_words = [w for w in caps_data.get("words", []) if float(w["start"]) < story_dur - 0.015 and str(w.get("word", "")).strip()]

    cap_js_src = (COMPOSITOR_DIR / "lib" / "captions.js").read_text(encoding="utf-8")
    if re.search(r"tl\.(to|fromTo)\([^;]+opacity", cap_js_src):
        return (False, "captions.js contains forbidden opacity tween"), (False, "Opacity tween in captions.js")

    sched_input = caps_data
    if index_html and index_html.exists():
        html_src = index_html.read_text(encoding="utf-8")
        if f"bottom: {CAPTION_BOTTOM_PX}px" not in html_src or f"left: {CAPTION_LEFT_PX}px" not in html_src or f"right: {CAPTION_RIGHT_PX}px" not in html_src:
            return (False, "Caption safe-zone CSS mismatch"), (False, "Safe-zone CSS mismatch")
        if "transition: none !important" not in html_src:
            return (False, "Missing transition: none"), (False, "Missing transition: none")
        if f"-webkit-text-stroke: {CAPTION_STROKE_PX}px" not in html_src:
            return (False, "Missing 8px caption stroke"), (False, "Missing 8px stroke")
        font_m = re.search(r"\.v3-cap-word\s*\{[^}]*font-size:\s*(\d+)px", html_src, re.DOTALL)
        if not font_m or int(font_m.group(1)) < CAPTION_FONT_MIN_PX:
            return (False, f"Caption font-size < {CAPTION_FONT_MIN_PX}px"), (False, "Font size too small")
        emb_m = re.search(r'<script id="captions-data" type="application/json">(.*?)</script>', html_src, re.DOTALL)
        if emb_m and not emb_m.group(1).strip().startswith("__"):
            sched_input = json.loads(emb_m.group(1).replace("<\\/", "</"))

    groups = _eval_js_caption_schedule(sched_input, cuts, story_dur)
    rendered_words = [w for g in groups for w in g.get("words", [])]
    dropped = max(0, len(spoken_words) - len(rendered_words))

    short_words: list[str] = []
    cut_crossings: list[str] = []
    sent_crossings: list[str] = []
    thumb_overlaps: list[str] = []

    for g in groups:
        sf = int(g["startFrame"])
        ef = int(g["endFrame"])
        joined = " ".join(w["word"] for w in g["words"])
        if re.search(r"[.!?][\"')\]]*\s+\S+", joined) or len(g["words"]) > 3:
            sent_crossings.append(joined)
        if ef >= story_frames:
            thumb_overlaps.append(f"{g['id']}: endF={ef} >= storyFrames={story_frames}")
        for cf in cut_frames:
            if sf < cf <= ef:
                cut_crossings.append(f"{g['id']}: [{sf},{ef}] crosses cutF={cf}")
        for w in g["words"]:
            w_vis = (ef - int(w["startFrame"])) / float(FPS)
            if w_vis < MIN_WORD_VIS_S - 0.006:
                short_words.append(f"{w['word']}({w_vis:.3f}s)")

    cov_ok = dropped == 0 and not short_words and not sent_crossings
    cov_detail = f"dropped_words={dropped} words={len(rendered_words)}/{len(spoken_words)} short={len(short_words)} sent_viol={len(sent_crossings)}"
    if not cov_ok:
        cov_detail += f" {short_words[:4] + sent_crossings[:2]}"

    ghost_count = len(cut_crossings) + len(thumb_overlaps)
    ghost_ok = ghost_count == 0
    ghost_detail = f"ghost_caption_frames={ghost_count} transition=none"
    if not ghost_ok:
        ghost_detail += f" {cut_crossings[:3] + thumb_overlaps[:2]}"

    return (cov_ok, cov_detail), (ghost_ok, ghost_detail)


def _enrich_asr_rows_from_manifest(
    rows: list[dict[str, Any]],
    manifest: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Return read-only copies of meta rows enriched with manifest emotion_tag metadata when absent."""
    dialogue = (manifest or {}).get("dialogue", [])
    enriched: list[dict[str, Any]] = []
    for idx, row in enumerate(rows):
        copy_row = dict(row)
        if not copy_row.get("emotion_tag") and idx < len(dialogue):
            d_row = dialogue[idx]
            if (
                int(d_row.get("line", copy_row.get("line", -1))) == int(copy_row.get("line", -2))
                and str(d_row.get("character_id", "")) == str(copy_row.get("character_id", ""))
            ):
                tag = str(d_row.get("emotion_tag") or "").strip()
                if tag:
                    copy_row["emotion_tag"] = tag
        enriched.append(copy_row)
    return enriched


def gate_word_clipping_and_asr(
    voice_wav: Path | None,
    voice_meta_json: Path | None,
    run_asr: bool = False,
    manifest: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    if not voice_wav or not voice_wav.exists() or not voice_meta_json or not voice_meta_json.exists():
        return False, "Missing voice.wav or voice_lines_meta.json"
    issues = check_voice_line_envelopes(voice_wav, voice_meta_json)
    asr_note = "asr_skipped"
    if run_asr:
        meta = json.loads(voice_meta_json.read_text(encoding="utf-8"))
        rows = _enrich_asr_rows_from_manifest(meta.get("lines", []), manifest)
        try:
            asr_res = verify_asr_pronunciation(voice_wav, rows, min_ratio=MIN_ASR_MATCH_RATIO)
            flagged = asr_res.get("flagged_line_ids", [])
            warns = asr_res.get("warnings", [])
            flagged_str = f" flagged={','.join(flagged)}" if flagged else ""
            asr_note = (
                f"asr_raw={asr_res['raw_match_ratio']:.4f} "
                f"asr_adj={asr_res['match_ratio']:.4f} "
                f"review_warnings={len(warns)}{flagged_str}"
            )
        except Exception as exc:  # noqa: BLE001
            issues.append(str(exc))
            asr_note = "asr_fail"
    return (len(issues) == 0), f"word_clipping={len(issues)} {asr_note}" + (f" | {issues[:3]}" if issues else "")


def gate_math_state_parity(manifest: dict[str, Any], index_html: Path | None) -> tuple[bool, str]:
    shared_math = manifest.get("shared_math", {})
    js_path = COMPOSITOR_DIR / "lib" / "data_cards.js"
    whip_path = COMPOSITOR_DIR / "lib" / "whip_transitions.js"

    whip_src = whip_path.read_text(encoding="utf-8")
    if re.search(r"opacity\s*:", whip_src):
        return False, "whip_transitions.js contains forbidden opacity transition"
    for idx, sh in enumerate(manifest.get("shots", [])):
        if idx > 0:
            tr = sh.get("transitionIn", "whip_right_blur")
            if tr not in ALLOWED_TRANSITIONS:
                return False, f"Shot {sh.get('id')} uses disallowed transition {tr!r}"

    tier3_shots = [s for s in manifest.get("shots", []) if int(s.get("tier", 2)) == 3]
    if not tier3_shots:
        return True, "no_tier3_shots; transitions=whip_only"
    if not shared_math:
        return False, "Tier 3 shot present but manifest.shared_math is empty"

    node_code = (
        "const dc = require(process.argv[1]);"
        "const sm = JSON.parse(process.argv[2]);"
        "process.stdout.write(JSON.stringify({u0: dc.evaluateSharedMath(sm, 0), u1: dc.evaluateSharedMath(sm, 1)}));"
    )
    eval_res = json.loads(subprocess.check_output(["node", "-e", node_code, str(js_path), json.dumps(shared_math)], text=True))
    u0, u1 = eval_res["u0"], eval_res["u1"]

    bound_refs: list[str] = []
    for sh in tier3_shots:
        card = sh.get("tier3_card", {})
        bindings = card.get("bindings", [])
        if card.get("banner_only"):
            continue
        if not bindings:
            return False, f"Tier 3 shot {sh.get('id')} has zero shared_math bindings"
        for b in bindings:
            ref = b.get("math_ref")
            if not ref or ref not in u1:
                return False, f"Tier 3 shot {sh.get('id')} binding {ref!r} missing from shared_math"
            bound_refs.append(ref)
            if "expected_start" in b and abs(float(u0[ref]) - float(b["expected_start"])) > 1e-3:
                return False, f"shared_math mismatch at u=0 for {ref}: got {u0[ref]} expected {b['expected_start']}"
            if "expected_end" in b and abs(float(u1[ref]) - float(b["expected_end"])) > 1e-3:
                return False, f"shared_math mismatch at u=1 for {ref}: got {u1[ref]} expected {b['expected_end']}"
        pb = card.get("progress_bar")
        if pb and pb.get("math_ref") not in u1:
            return False, f"Tier 3 progress_bar math_ref {pb.get('math_ref')!r} missing from shared_math"

    if index_html and index_html.exists():
        html_src = index_html.read_text(encoding="utf-8")
        if "data_cards.js" not in html_src or "shared_math" not in html_src:
            return False, "index.html does not bind data_cards.js / shared_math"

    return True, f"tier3_shots={len(tier3_shots)} bound_refs={len(bound_refs)} parity=OK"


# --- QA Contact & Strip Extraction ---
def _extract_png(mp4_path: Path, ts: float, out_png: Path) -> None:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, ts):.3f}", "-i", str(mp4_path), "-frames:v", "1", "-q:v", "2", str(out_png)],
        check=True,
    )


def _make_strip(items: list[tuple[str, Path]], out_png: Path, tw: int = 270, th: int = 480) -> Path:
    strip = Image.new("RGB", (tw * len(items) + 10 * (len(items) + 1), th + 48), (8, 12, 24))
    draw = ImageDraw.Draw(strip)
    for i, (lbl, p) in enumerate(items):
        with Image.open(p) as im:
            resized = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x = 10 + i * (tw + 10)
        strip.paste(resized, (x, 38))
        draw.text((x + 8, 12), lbl, fill=(250, 204, 21))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    strip.save(out_png)
    return out_png


def generate_qa_strips(
    mp4_path: Path,
    manifest: dict[str, Any],
    total_frames: int,
    qa_dir: Path,
    sheet_path: Path,
) -> dict[str, Any]:
    qa_dir.mkdir(parents=True, exist_ok=True)
    tiles: list[tuple[str, Path]] = []
    for idx, sh in enumerate(manifest.get("shots", []), start=1):
        mid = float(sh["start"]) + 0.5 * float(sh["duration"])
        p = qa_dir / f"shot_{idx:02d}_t{mid:.2f}s.png"
        _extract_png(mp4_path, mid, p)
        tiles.append((f"S{idx:02d} T{sh.get('tier', 2)} {mid:.2f}s", p))

    cols = min(5, max(1, len(tiles)))
    rows = max(1, math.ceil(len(tiles) / cols))
    tw, th, pad = 270, 480, 12
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (8, 12, 24))
    draw = ImageDraw.Draw(sheet)
    for i, (lbl, p) in enumerate(tiles):
        with Image.open(p) as im:
            rim = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = i // cols, i % cols
        x, y = pad + c * (tw + pad), pad + r * (th + pad)
        sheet.paste(rim, (x, y))
        draw.rectangle([x + 6, y + 6, x + 195, y + 32], fill=(10, 15, 30))
        draw.text((x + 12, y + 12), lbl, fill=(250, 204, 21))
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(sheet_path)

    hook_items: list[tuple[str, Path]] = []
    for k in range(7):
        ts = round(k * 0.2, 1)
        hp = qa_dir / f"hook_{k:02d}_t{ts:.1f}s.png"
        _extract_png(mp4_path, ts, hp)
        hook_items.append((f"t={ts:.1f}s", hp))
    hook_strip = _make_strip(hook_items, qa_dir / "hook_strip.png")

    start_idx = max(0, total_frames - 5)
    for old_f in qa_dir.glob("last5_idx_*.png"):
        old_f.unlink()
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4_path), "-vf", f"select=gte(n\\,{start_idx})", "-fps_mode", "vfr", str(qa_dir / "last5_idx_%02d.png")],
        check=True,
    )
    tail_paths = sorted(qa_dir.glob("last5_idx_*.png"))
    last5_strip = _make_strip([(f"F{start_idx + i}", tp) for i, tp in enumerate(tail_paths)], qa_dir / "last5_strip.png")

    return {"contact_sheet": str(sheet_path), "hook_strip": str(hook_strip), "last5_strip": str(last5_strip)}


def validate_v3(
    slug: str,
    mp4_path: Path,
    manifest_path: Path | None = None,
    sheet_path: Path | None = None,
    run_asr: bool = False,
) -> tuple[bool, list[tuple[str, str, str]], dict[str, Any]]:
    paths = get_episode_paths(slug)
    m_path = manifest_path or (paths["root"] / "episode_manifest.json")
    manifest = json.loads(m_path.read_text(encoding="utf-8"))

    captions_json = paths["audio"] / "captions.json"
    voice_wav = paths["audio"] / "voice.wav"
    voice_meta = paths["audio"] / "voice_lines_meta.json"
    bgm_wav = paths["audio"] / "bed_bgm.wav"
    index_html = paths["root"] / "index.html"
    thumb_path = paths["cast"] / "thumbnail_clean.png"
    if not thumb_path.exists():
        thumb_path = paths["assets"] / "thumbnail.png"

    results: list[tuple[str, str, str]] = []

    ok, det = gate_voice_cast_integrity(manifest, voice_meta)
    results.append(("voice_cast_integrity", "PASS" if ok else "FAIL", det))

    (cov_ok, cov_det), (gh_ok, gh_det) = gate_captions(manifest, captions_json, index_html)
    results.append(("dropped_words", "PASS" if cov_ok else "FAIL", cov_det))
    results.append(("ghost_caption_frames", "PASS" if gh_ok else "FAIL", gh_det))

    wc_ok, wc_det = gate_word_clipping_and_asr(voice_wav, voice_meta, run_asr=run_asr, manifest=manifest)
    results.append(("word_clipping", "PASS" if wc_ok else "FAIL", wc_det))

    math_ok, math_det = gate_math_state_parity(manifest, index_html)
    results.append(("math_state_parity", "PASS" if math_ok else "FAIL", math_det))

    if not mp4_path.exists():
        results.append(("stream_render", "FAIL", f"Missing MP4: {mp4_path}"))
        return False, results, {}

    probe = run_ffprobe(mp4_path)
    vs = next((s for s in probe["streams"] if s.get("codec_type") == "video"), None)
    aus = next((s for s in probe["streams"] if s.get("codec_type") == "audio"), None)
    if not vs or not aus:
        results.append(("stream_render", "FAIL", "Missing video or audio stream"))
        return False, results, {}

    w, h = int(vs["width"]), int(vs["height"])
    fps = parse_fps(vs.get("avg_frame_rate") or vs.get("r_frame_rate") or "30/1")
    vdur = float(vs.get("duration") or probe["format"]["duration"])
    adur = float(aus.get("duration") or probe["format"]["duration"])

    # Audio mastering, AV sync, Act 3 dropout, and post-speech tail gates
    ln = measure_loudnorm(mp4_path)
    in_i, in_tp = float(ln["input_i"]), float(ln["input_tp"])
    lufs_ok = (TARGET_LUFS - LUFS_TOLERANCE <= in_i <= TARGET_LUFS + LUFS_TOLERANCE)
    results.append(("loudnorm_lufs", "PASS" if lufs_ok else "FAIL", f"I={in_i:.2f} LUFS (target -14.0 +/- 1.0)"))

    pcm = inspect_stereo_pcm(mp4_path)
    tp_ok = in_tp < MAX_TRUE_PEAK_DB and pcm["peak_dbfs"] < MAX_TRUE_PEAK_DB and pcm["clipped_samples"] == 0 and pcm["channels"] == 2 and pcm["sample_rate"] == 48000
    results.append(("true_peak", "PASS" if tp_ok else "FAIL", f"TP={in_tp:.2f}dBTP PCM_peak={pcm['peak_dbfs']:.2f}dBFS clipped={pcm['clipped_samples']} {pcm['channels']}ch@{pcm['sample_rate']}Hz"))

    av_diff = abs(vdur - adur)
    results.append(("av_sync", "PASS" if av_diff <= 0.03 else "FAIL", f"|vdur-adur|={av_diff:.4f}s (vdur={vdur:.3f}s adur={adur:.3f}s)"))

    audio_meta = manifest.get("audio", {})
    d0, d1 = audio_meta.get("dropout_start"), audio_meta.get("dropout_end")
    drop_ok = False
    drop_det = "Missing dropout window or bed_bgm.wav"
    if bgm_wav.exists() and d0 is not None and d1 is not None:
        d0f, d1f = float(d0), float(d1)
        rms_drop = wav_rms_db(bgm_wav, d0f + 0.05, d1f - 0.05)
        rms_pre = wav_rms_db(bgm_wav, max(0.0, d0f - 0.8), max(0.2, d0f - 0.05))
        sfx = audio_meta.get("sfx", [])
        rep = [sfx[i].get("variant") for i in range(1, len(sfx)) if sfx[i].get("variant") == sfx[i - 1].get("variant")]
        drop_ok = (d1f - d0f >= ACT3_DROPOUT_MIN_S) and (rms_drop <= -40.0) and ((rms_pre - rms_drop) >= 12.0) and not rep
        drop_det = f"dur={d1f-d0f:.2f}s drop={rms_drop:.1f}dBFS pre={rms_pre:.1f}dBFS sfx_repeats={len(rep)}"
    results.append(("act3_silence_dropout", "PASS" if drop_ok else "FAIL", drop_det))

    tail_s = measure_voice_tail_silence_s(voice_wav) if voice_wav.exists() else 99.0
    story_dur = float(manifest.get("story_dur", vdur - (0.10 if manifest.get("has_thumbnail") else 0.0)))
    caps = json.loads(captions_json.read_text(encoding="utf-8"))
    words = [w_item for w_item in caps.get("words", []) if float(w_item["start"]) < story_dur - 0.015]
    loop_gap = (story_dur - float(words[-1]["end"])) if words else 99.0
    tail_ok = (tail_s <= MAX_POST_SPEECH_TAIL_S) and (loop_gap <= MAX_LOOP_GAP_S)
    results.append(("post_speech_tail", "PASS" if tail_ok else "FAIL", f"voice_tail={tail_s:.4f}s loop_gap={loop_gap:.4f}s"))

    # Video stream, blackdetect, max_static_hold, and exact 3 trailing cover frames
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(mp4_path), "-vf", "scale=108:192", "-f", "rawvideo", "-pix_fmt", "gray", "-"])
    arr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 192, 108)
    total_frames = int(arr.shape[0])
    means = arr.mean(axis=(1, 2))
    bd_hits = run_ffmpeg_blackdetect(mp4_path)
    low_luma = [int(i) for i in np.where(means < 12.0)[0]]
    bd_ok = (len(bd_hits) == 0) and (len(low_luma) == 0) and (w, h) == (WIDTH, HEIGHT) and abs(fps - FPS) <= 0.05
    results.append(("blackdetect", "PASS" if bd_ok else "FAIL", f"blackdetect={len(bd_hits)} low_luma={len(low_luma)} stream={w}x{h}@{fps:.1f}"))

    has_thumb = bool(manifest.get("has_thumbnail", True)) and thumb_path.exists()
    story_frames = max(1, total_frames - (THUMBNAIL_TAIL_FRAMES if has_thumb else 0))
    diffs = np.mean(np.abs(np.diff(arr[:story_frames].astype(np.float32), axis=0)), axis=(1, 2))
    win = max(1, int(round(fps)))
    win_means = [float(np.mean(diffs[i : i + win])) for i in range(max(1, len(diffs) - win + 1))]
    min_1s_mad = min(win_means) if win_means else 0.0

    max_contig = cur = 0
    for m in win_means:
        if m < 0.70:
            cur += 1
            max_contig = max(max_contig, cur)
        else:
            cur = 0
    max_still = cur_s = 0
    for d in diffs:
        if d < 0.20:
            cur_s += 1
            max_still = max(max_still, cur_s)
        else:
            cur_s = 0
    max_static_s = max(((win + max_contig - 1) / fps) if max_contig > 0 else 0.0, ((max_still + 1) / fps) if max_still > 0 else 0.0)
    results.append(("max_static_hold", "PASS" if max_static_s <= 1.0 else "FAIL", f"max_static={max_static_s:.3f}s (<=1.0s) min_1s_MAD={min_1s_mad:.3f}"))

    cov_ok_tail = False
    cov_tail_det = "Missing thumbnail_clean.png"
    if has_thumb and total_frames >= 5:
        with Image.open(thumb_path) as tim:
            t_gray = np.asarray(tim.convert("L").resize((108, 192), Image.Resampling.LANCZOS), dtype=np.float32)
        tail_maes = [float(np.mean(np.abs(arr[total_frames - 5 + i].astype(np.float32) - t_gray))) for i in range(5)]
        cov_ok_tail = (min(tail_maes[:2]) >= 8.0) and (max(tail_maes[2:]) <= 12.0)
        cov_tail_det = f"last5_MAEs={[round(x, 2) for x in tail_maes]}"
    results.append(("trailing_cover_frames", "PASS" if cov_ok_tail else "FAIL", cov_tail_det))

    eff_sheet = sheet_path or (REPO_ROOT / "out" / f"{slug}_contact_sheet.png")
    strips = generate_qa_strips(mp4_path, manifest, total_frames, paths["qa"], eff_sheet)
    all_pass = all(st == "PASS" for _, st, _ in results)
    return all_pass, results, {"strips": strips, "total_frames": total_frames}


def run_negative_tests() -> int:
    """Verify deterministic FAIL on voice-ID swap, dropped word, and cut-clipped word."""
    print("[V3 NEGATIVE TESTS]")
    with tempfile.TemporaryDirectory(prefix="v3_neg_") as td:
        tmp = Path(td)
        swapped = {
            "cast": {"narrator": {"voice_id": "v_a"}, "big_rex": {"voice_id": "v_b"}},
            "dialogue": [{"line": 1, "character_id": "big_rex", "text": "Hi"}, {"line": 2, "character_id": "big_rex", "voice_id": "v_c", "text": "Bye"}],
        }
        ok1, det1 = gate_voice_cast_integrity(swapped, None)
        assert not ok1, f"Expected FAIL on voice swap, got PASS: {det1}"
        print(f"  [NEG PASS 1] Voice swap blocked: {det1}")

        caps_cut_short = tmp / "captions_short.json"
        caps_cut_short.write_text(
            json.dumps({"words": [{"word": "Tim", "start": 0.1, "end": 0.4}, {"word": "sold", "start": 0.96, "end": 1.05}]}),
            encoding="utf-8",
        )
        (cov_ok, cov_det), _ = gate_captions({"story_dur": 2.0, "cuts": [1.0]}, caps_cut_short, None)
        assert not cov_ok, f"Expected FAIL on <180ms word before cut, got PASS: {cov_det}"
        print(f"  [NEG PASS 2] Clipped word caught: {cov_det}")

        full_caps = tmp / "full_caps.json"
        full_caps.write_text(json.dumps({"words": [{"word": "One", "start": 0.1, "end": 0.4}, {"word": "Two.", "start": 0.45, "end": 0.8}]}), encoding="utf-8")
        fake_html = tmp / "index.html"
        fake_html.write_text(
            f".v3-cap-layer {{ bottom: {CAPTION_BOTTOM_PX}px; }} .v3-cap-group {{ left: 165px; right: 205px; transition: none !important; }} "
            ".v3-cap-word { font-size: 50px; -webkit-text-stroke: 8px #000000; } "
            '<script id="captions-data" type="application/json">{"words":[{"word":"One","start":0.1,"end":0.4}]}</script>',
            encoding="utf-8",
        )
        (cov_ok3, cov_det3), _ = gate_captions({"story_dur": 2.0, "cuts": []}, full_caps, fake_html)
        assert not cov_ok3, f"Expected FAIL on dropped word, got PASS: {cov_det3}"
        print(f"  [NEG PASS 3] Dropped word caught: {cov_det3}")

        from unittest import mock
        from engine_v3 import config as v3_cfg
        from engine_v3 import prepare_thumbnail as v3_thumb

        neg_ep_dir = tmp / "episodes"
        (neg_ep_dir / "ep01_neg").mkdir(parents=True, exist_ok=True)
        (neg_ep_dir / "ep01_neg" / "episode_manifest.json").write_text(
            json.dumps({"slug": "ep01_neg", "thumbnail_src": "assets/ep03_wrong_thumbnail.png"}),
            encoding="utf-8",
        )
        with mock.patch.object(v3_cfg, "EPISODES_DIR", neg_ep_dir), mock.patch.object(v3_thumb, "REPO_ROOT", tmp):
            try:
                v3_thumb.resolve_thumbnail_source("ep01_neg")
                raise AssertionError("Expected ValueError on cross-episode thumbnail_src")
            except ValueError as exc:
                print(f"  [NEG PASS 4] Cross-episode manifest thumbnail blocked: {exc}")
            try:
                v3_thumb.resolve_thumbnail_source("ep01_neg", src=Path("assets/ep03_wrong_thumbnail.png"))
                raise AssertionError("Expected ValueError on explicit cross-episode --src")
            except ValueError as exc:
                print(f"  [NEG PASS 5] Explicit cross-episode --src blocked: {exc}")

        got_its = normalize_en("its steel")
        assert got_its == ["its", "steel"], f"Broken 'its': {got_its}"
        got_it_is = normalize_en("it's steel")
        assert got_it_is == ["it", "is", "steel"], f"Broken contraction: {got_it_is}"
        asr_records = [
            ({"line": idx + 1, "shot_id": f"shot_{idx+1:02d}", "character_id": "narrator", "text": "Ten crisp words matched perfectly across every single trial line."},
             "Ten crisp words matched perfectly across every single trial line.")
            for idx in range(20)
        ] + [
            ({"line": 21, "shot_id": "shot_21", "character_id": "big_rex", "text": "Rex roared."},
             "Completely garbled"),
        ]
        neg_asr = evaluate_asr_lines(asr_records)
        assert neg_asr["aggregate_passed"] and not neg_asr["passed"], f"Expected short-line failure: {neg_asr}"
        assert "L21" in neg_asr["failing_line_ids"], f"Expected L21 in failing_line_ids: {neg_asr}"
        print(f"  [NEG PASS 6] Short-line ASR defect caught despite high aggregate ({neg_asr['match_ratio']:.4f}): failing={neg_asr['failing_line_ids']}")
    print("[V3 NEGATIVE TESTS PASSED]")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic binary PASS/FAIL validator for Engine v3.")
    parser.add_argument("--slug", default="")
    parser.add_argument("--mp4", type=Path, default=None)
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--sheet", type=Path, default=None)
    parser.add_argument("--run-asr", action="store_true")
    parser.add_argument("--negative-tests", action="store_true")
    args = parser.parse_args()

    if args.negative_tests:
        return run_negative_tests()
    if not args.slug:
        parser.error("--slug is required unless --negative-tests is passed.")

    mp4_path = args.mp4 or (REPO_ROOT / "out" / f"{args.slug}.mp4")
    if not mp4_path.is_absolute():
        mp4_path = (REPO_ROOT / mp4_path).resolve()
    sheet_path = args.sheet
    if sheet_path is not None and not sheet_path.is_absolute():
        sheet_path = (REPO_ROOT / sheet_path).resolve()

    all_pass, results, info = validate_v3(
        slug=args.slug,
        mp4_path=mp4_path,
        manifest_path=args.manifest,
        sheet_path=sheet_path,
        run_asr=args.run_asr,
    )
    print("\n" + "=" * 72)
    print(f"ENGINE V3 BINARY VALIDATOR — {args.slug}")
    print("=" * 72)
    for gate, status, detail in results:
        print(f"  [{status}] {gate:24s} -> {detail}")
    if info.get("strips"):
        print("-" * 72)
        for k, v in info["strips"].items():
            print(f"  {k:18s}: {v}")
    print("=" * 72)
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
