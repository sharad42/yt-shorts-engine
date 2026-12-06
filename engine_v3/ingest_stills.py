#!/usr/bin/env python3
"""Ingest manually dropped Gemini keyframes, crop 1080x1920, auto-heal sparkles, build contact sheet, & render."""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

from engine_v3.config import (
    CAPTION_BOTTOM_PX,
    COMPOSITOR_DIR,
    FPS,
    HEIGHT,
    HUD_DEFAULT_TOP_PX,
    HYPERFRAMES_LOW_MEMORY,
    HYPERFRAMES_PKG,
    MASTER_SR,
    REPO_ROOT,
    TARGET_LUFS,
    TARGET_TRUE_PEAK_DB,
    THUMBNAIL_TAIL_SEC,
    V3_ROOT,
    WHIP_PRE_OVERLAP_S,
    WIDTH,
    get_episode_paths,
)
from engine_v3.prepare_thumbnail import detect_corner_sparkle_mask, heal_corner_sparkle, prepare_thumbnail

ALLOWED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")


def find_dropped_keyframe(keyframes_dir: Path, shot_id: str) -> Path | None:
    """Locate shot_XX.{png,jpg,jpeg,webp} (or unpadded shot_X) inside keyframes/."""
    names = [shot_id]
    m = re.fullmatch(r"shot_0(\d)", shot_id)
    if m:
        names.append(f"shot_{m.group(1)}")
    for stem in names:
        for ext in ALLOWED_IMAGE_EXTS:
            cand = keyframes_dir / f"{stem}{ext}"
            if cand.exists():
                return cand
    return None


def probe_video_info(mp4_path: Path) -> dict[str, Any]:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4_path)],
        text=True,
    )
    data = json.loads(out)
    streams = data.get("streams", [])
    vs = next((s for s in streams if s.get("codec_type") == "video"), None)
    aus = [s for s in streams if s.get("codec_type") == "audio"]
    if not vs:
        raise RuntimeError(f"No video stream found in {mp4_path}")
    raw_fps = vs.get("avg_frame_rate") or vs.get("r_frame_rate") or "30/1"
    if "/" in raw_fps:
        n, d = raw_fps.split("/", 1)
        fps_val = float(n) / max(1.0, float(d))
    else:
        fps_val = float(raw_fps)
    dur = float(vs.get("duration") or data.get("format", {}).get("duration") or 0.0)
    return {
        "width": int(vs["width"]),
        "height": int(vs["height"]),
        "fps": fps_val,
        "duration": dur,
        "audio_streams": len(aus),
    }


def _heal_video_corner_sparkle(norm_mp4: Path, out_mp4: Path, preserve_audio: bool = False) -> bool:
    """Detect and harmonic-inpaint bottom-right Gemini corner sparkle on video frames."""
    cap = cv2.VideoCapture(str(norm_mp4))
    ok, f0 = cap.read()
    if not ok:
        cap.release()
        return False

    f0_rgb = cv2.cvtColor(f0, cv2.COLOR_BGR2RGB)
    m0, info0 = detect_corner_sparkle_mask(f0_rgb)
    if not info0["sparkle_detected"]:
        cap.release()
        return False

    info = probe_video_info(norm_mp4)
    src_fps = info["fps"] if info["fps"] > 0 else float(FPS)
    has_audio = preserve_audio and info["audio_streams"] > 0

    h, w, _ = f0.shape
    enc_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", f"{src_fps:.6g}",
        "-i", "-",
    ]
    if has_audio:
        enc_cmd.extend(["-i", str(norm_mp4), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "copy"])
    enc_cmd.extend([
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ])
    proc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    last_mask = m0
    from engine_v3.prepare_thumbnail import _harmonic_inpaint_mask
    try:
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            rgb = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
            healed_rgb = _harmonic_inpaint_mask(rgb, last_mask)
            proc.stdin.write(cv2.cvtColor(healed_rgb, cv2.COLOR_RGB2BGR).tobytes())
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg sparkle heal encode exited with {ret}")
    finally:
        cap.release()
    return True


def normalize_flow_hook(src_mp4: Path, dst_mp4: Path, max_dur_s: float) -> dict[str, Any]:
    """Mute native audio (-an), scale/crop to 1080x1920 @ 30fps, heal corner sparkle, and trim for Shot 1."""
    if dst_mp4.exists() and dst_mp4.stat().st_mtime >= src_mp4.stat().st_mtime:
        src_p = probe_video_info(src_mp4)
        dst_p = probe_video_info(dst_mp4)
        exp_dur = min(float(src_p["duration"]), float(max_dur_s))
        if (
            dst_p["width"] == WIDTH
            and dst_p["height"] == HEIGHT
            and abs(dst_p["fps"] - FPS) <= 0.1
            and dst_p["audio_streams"] == 0
            and abs(dst_p["duration"] - exp_dur) <= 0.15
        ):
            cap = cv2.VideoCapture(str(dst_mp4))
            ok, f0 = cap.read()
            cap.release()
            if ok:
                _, info0 = detect_corner_sparkle_mask(cv2.cvtColor(f0, cv2.COLOR_BGR2RGB))
                if not info0["sparkle_detected"]:
                    return dst_p

    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=str(dst_mp4.parent), prefix=".flow_", suffix=".mp4", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    with tempfile.NamedTemporaryFile(dir=str(dst_mp4.parent), prefix=".flow_healed_", suffix=".mp4", delete=False) as tmp2:
        healed_path = Path(tmp2.name)
    try:
        vf = f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},fps={FPS},setsar=1"
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src_mp4),
            "-an",
            "-vf", vf,
            "-t", f"{max_dur_s:.4f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "16",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(tmp_path),
        ]
        subprocess.run(cmd, check=True)
        if _heal_video_corner_sparkle(tmp_path, healed_path):
            shutil.move(str(healed_path), str(dst_mp4))
            print("  [HOOK FLOW] Auto-healed Gemini corner sparkle across normalized hook clip")
        else:
            shutil.move(str(tmp_path), str(dst_mp4))
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        if healed_path.exists():
            healed_path.unlink(missing_ok=True)
    return probe_video_info(dst_mp4)


def build_keyframes_contact_sheet(
    items: list[tuple[str, Path, bool]],
    out_png: Path,
) -> Path:
    """Build contact sheet with translucent red top: 265px and bottom: 540px safe-zone guides."""
    cols = min(4, max(1, len(items)))
    rows = max(1, (len(items) + cols - 1) // cols)
    tw, th, pad = 324, 576, 16  # exact 9:16 scaled 0.3x
    sheet = Image.new("RGBA", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (8, 12, 24, 255))

    top_guide_y = int(round((HUD_DEFAULT_TOP_PX / float(HEIGHT)) * th))
    cap_guide_y = int(round(((HEIGHT - CAPTION_BOTTOM_PX) / float(HEIGHT)) * th))

    for idx, (sid, p, healed) in enumerate(items):
        r, c = idx // cols, idx % cols
        x0, y0 = pad + c * (tw + pad), pad + r * (th + pad)
        with Image.open(p) as im:
            tile = im.convert("RGBA").resize((tw, th), Image.Resampling.LANCZOS)
        overlay = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)

        # Translucent red safe-zone bands & crisp guide lines
        odraw.rectangle([0, 0, tw, top_guide_y], fill=(239, 68, 68, 36))
        odraw.line([(0, top_guide_y), (tw, top_guide_y)], fill=(239, 68, 68, 220), width=2)
        odraw.rectangle([0, cap_guide_y, tw, th], fill=(239, 68, 68, 36))
        odraw.line([(0, cap_guide_y), (tw, cap_guide_y)], fill=(239, 68, 68, 220), width=2)

        tag = f"{sid} [HEALED]" if healed else sid
        odraw.rectangle([6, 6, 175 if healed else 108, 30], fill=(10, 15, 30, 220))
        odraw.text((12, 11), tag, fill=(250, 204, 21, 255))
        odraw.text((8, max(32, top_guide_y - 14)), "TOP 265px", fill=(254, 202, 202, 230))
        odraw.text((8, min(th - 16, cap_guide_y + 4)), f"CAP {CAPTION_BOTTOM_PX}px", fill=(254, 202, 202, 230))

        merged = Image.alpha_composite(tile, overlay)
        sheet.paste(merged, (x0, y0))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(out_png, format="PNG", optimize=True)
    return out_png


def ingest_stills(slug: str) -> dict[str, Any]:
    """Validate all required dropped keyframes, crop 1080x1920, heal sparkles, wire optional hook_flow.mp4."""
    paths = get_episode_paths(slug)
    manifest_path = paths["root"] / "episode_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing episode_manifest.json: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    shots: list[dict[str, Any]] = manifest.get("shots", [])
    req_shots = [s for s in shots if int(s.get("tier", 2)) in (1, 2)]

    missing: list[str] = []
    found_map: dict[str, Path] = {}
    for sh in req_shots:
        sid = str(sh["id"])
        found = find_dropped_keyframe(paths["keyframes"], sid)
        if found is None:
            missing.append(str(paths["keyframes"] / f"{sid}.png"))
        else:
            found_map[sid] = found

    if missing:
        print(f"[INGEST_STILLS FAIL] Missing {len(missing)} required keyframe(s) in {paths['keyframes']}:")
        for m in missing:
            print(f"  - [ ] {m}")
        raise SystemExit(2)

    contact_items: list[tuple[str, Path, bool]] = []
    healed_shots: list[str] = []
    for sh in req_shots:
        sid = str(sh["id"])
        src_img = found_map[sid]
        clean_dst = paths["keyframes_clean"] / f"{sid}.png"
        with Image.open(src_img) as raw_im:
            fitted = ImageOps.fit(
                raw_im.convert("RGB"),
                (WIDTH, HEIGHT),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
        arr, heal_info = heal_corner_sparkle(np.asarray(fitted, dtype=np.uint8))
        Image.fromarray(arr, mode="RGB").save(clean_dst, format="PNG", optimize=True)
        was_healed = bool(heal_info.get("sparkle_detected", False))
        if was_healed:
            healed_shots.append(sid)
        contact_items.append((sid, clean_dst, was_healed))

    sheet_path = build_keyframes_contact_sheet(contact_items, paths["review"] / "keyframes_contact_sheet.png")

    # Optional Shot 1 Google Flow video clip drop-in
    hook_flow_src = paths["root"] / "hook_flow.mp4"
    hook_flow_info = None
    if shots:
        s1 = shots[0]
        s1_dur = float(s1.get("duration", 3.0)) + (WHIP_PRE_OVERLAP_S if len(shots) > 1 else 0.0) + 0.05
        if hook_flow_src.exists():
            clip_dst = paths["i2v_clips"] / "shot_01.mp4"
            hook_flow_info = normalize_flow_hook(hook_flow_src, clip_dst, max_dur_s=s1_dur + 0.10)
            s1["tier"] = 1
        else:
            s1["tier"] = 2
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "slug": slug,
        "ingested_count": len(req_shots),
        "healed_sparkles": healed_shots,
        "contact_sheet": str(sheet_path),
        "hook_flow_active": hook_flow_info is not None,
        "hook_flow_probe": hook_flow_info,
    }


def _sync_compositor_lib(ep_root: Path) -> None:
    lib_dst = ep_root / "lib"
    lib_dst.mkdir(parents=True, exist_ok=True)
    for fname in ("whip_transitions.js", "parallax_25d.js", "captions.js", "data_cards.js"):
        src = COMPOSITOR_DIR / "lib" / fname
        if not src.exists():
            raise FileNotFoundError(f"Missing compositor JS lib: {src}")
        shutil.copyfile(src, lib_dst / fname)
    hf_cfg = V3_ROOT / "hyperframes.json"
    if hf_cfg.exists():
        shutil.copyfile(hf_cfg, ep_root / "hyperframes.json")


def compile_episode_index(slug: str) -> Path:
    """Compile episode_manifest.json + keyframes_clean/ + captions.json into episodes/<slug>/index.html."""
    paths = get_episode_paths(slug)
    ep_root = paths["root"]
    manifest_path = ep_root / "episode_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    captions_path = paths["audio"] / "captions.json"
    if not captions_path.exists():
        raise FileNotFoundError(f"Missing WhisperX captions.json: {captions_path}; run build_audio.py first.")
    captions_data = json.loads(captions_path.read_text(encoding="utf-8"))

    has_thumb = bool(manifest.get("has_thumbnail", True))
    if has_thumb and not (paths["assets"] / "thumbnail.png").exists():
        prepare_thumbnail(slug=slug, heal_sparkle=True)

    _sync_compositor_lib(ep_root)

    shots = manifest.get("shots", [])
    story_dur = float(manifest.get("story_dur") or sum(float(s.get("duration", 0)) for s in shots))
    total_dur = float(manifest.get("total_dur") or (story_dur + (THUMBNAIL_TAIL_SEC if has_thumb else 0.0)))

    shot_blocks: list[str] = []
    for idx, sh in enumerate(shots):
        cam_id = f"cam-{idx + 1:02d}"
        inner_id = f"cam-inner-{idx + 1:02d}"
        tier = int(sh.get("tier", 2))
        sid = str(sh["id"])
        st = float(sh["start"])
        dur = float(sh["duration"])

        pre = WHIP_PRE_OVERLAP_S if idx > 0 else 0.0
        post = WHIP_PRE_OVERLAP_S if idx < len(shots) - 1 else 0.0
        elem_start = max(0.0, round(st - pre, 4))
        elem_end = min(story_dur, round(st + dur + post, 4))
        elem_dur = max(0.1, round(elem_end - elem_start, 4))
        z_init = 2 if idx == 0 else 1

        if tier == 1:
            clip_rel = f"i2v_clips/{sid}.mp4"
            clip_abs = ep_root / clip_rel
            if not clip_abs.exists():
                raise FileNotFoundError(f"Missing Tier 1 video clip: {clip_abs}")
            probe = probe_video_info(clip_abs)
            if probe["audio_streams"] != 0:
                raise RuntimeError(f"Tier 1 clip {clip_abs} still has audio; run ingest_stills.py first.")
            rate = 1.0
            if probe["duration"] < elem_dur + 0.02:
                rate = max(0.75, round((probe["duration"] - 0.03) / max(0.1, elem_dur), 4))
            inner_html = (
                f'            <video id="vid-{idx + 1:02d}" class="clip v3-media-fill" '
                f'data-start="{elem_start:.4f}" data-duration="{elem_dur:.4f}" '
                f'data-playback-rate="{rate:.4f}" data-track-index="0" '
                f'src="{html_lib.escape(clip_rel)}" muted playsinline></video>'
            )
        elif tier == 2:
            kf_rel = f"keyframes_clean/{sid}.png"
            kf_abs = ep_root / kf_rel
            if not kf_abs.exists():
                raise FileNotFoundError(f"Missing cleaned Tier 2 keyframe {kf_abs}; run ingest_stills.py first.")
            inner_html = (
                f'            <img id="img-{idx + 1:02d}" class="clip v3-media-fill" '
                f'data-start="{elem_start:.4f}" data-duration="{elem_dur:.4f}" '
                f'data-track-index="0" src="{html_lib.escape(kf_rel)}" alt="{html_lib.escape(sid)}" />'
            )
        else:
            inner_html = (
                f'            <div id="t3-{idx + 1:02d}" class="clip v3-media-fill" '
                f'data-start="{elem_start:.4f}" data-duration="{elem_dur:.4f}" data-track-index="0"></div>'
            )

        shot_blocks.append(
            f'        <div id="{cam_id}" class="cam-rig" data-layout-allow-overflow data-layout-allow-occlusion data-layout-allow-safe-zone style="z-index: {z_init};">\n'
            f'          <div id="{inner_id}" class="cam-inner" data-layout-allow-overflow>\n'
            f'{inner_html}\n'
            f'          </div>\n'
            f'        </div>'
        )

    thumb_html = ""
    if has_thumb:
        thumb_html = (
            f'      <img id="cover-thumbnail" class="clip" data-motion-blur="off" '
            f'data-start="{max(0.0, story_dur - 0.001):.5f}" data-duration="{THUMBNAIL_TAIL_SEC + 0.003:.4f}" '
            f'data-track-index="0" src="assets/thumbnail.png" alt="{html_lib.escape(slug)}" '
            f'style="position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover; z-index: 99; visibility: hidden;" />'
        )

    audio_meta = manifest.get("audio", {})
    audio_lines: list[str] = []
    if audio_meta.get("voice_rel"):
        vdur = min(float(audio_meta.get("voice_dur", story_dur)), story_dur)
        audio_lines.append(
            f'      <audio id="audio-voice" data-start="0" data-duration="{vdur:.4f}" data-track-index="3" '
            f'data-volume="0.92" data-fade-out="0.015" src="{html_lib.escape(audio_meta["voice_rel"])}"></audio>'
        )
    if audio_meta.get("bgm_rel"):
        audio_lines.append(
            f'      <audio id="audio-bed" data-start="0" data-duration="{total_dur:.4f}" data-track-index="4" '
            f'data-volume="0.26" data-fade-in="0.03" data-fade-out="0.08" src="{html_lib.escape(audio_meta["bgm_rel"])}"></audio>'
        )
    for idx, sfx in enumerate(audio_meta.get("sfx", [])):
        sid = sfx.get("id", f"sfx-{idx + 1:02d}")
        audio_lines.append(
            f'      <audio id="{html_lib.escape(sid)}" data-start="{float(sfx["start"]):.4f}" '
            f'data-duration="{float(sfx["duration"]):.4f}" data-track-index="{int(sfx.get("track_index", 5))}" '
            f'data-volume="{float(sfx.get("volume", 0.28)):.2f}" data-fade-in="{float(sfx.get("fade_in", 0.01)):.3f}" '
            f'data-fade-out="{float(sfx.get("fade_out", 0.06)):.3f}" src="{html_lib.escape(sfx["rel"])}"></audio>'
        )

    tmpl = (COMPOSITOR_DIR / "index.html").read_text(encoding="utf-8")
    manifest_json = json.dumps(manifest).replace("</", "<\\/")
    captions_json = json.dumps(captions_data).replace("</", "<\\/")

    compiled = (
        tmpl.replace("__TOTAL_DUR__", f"{total_dur:.4f}")
        .replace("__SHOT_ELEMENTS__", "\n".join(shot_blocks))
        .replace("__THUMBNAIL_ELEMENT__", thumb_html)
        .replace("__AUDIO_ELEMENTS__", "\n".join(audio_lines))
        .replace("__MANIFEST_JSON__", manifest_json)
        .replace("__CAPTIONS_JSON__", captions_json)
    )

    out_html = ep_root / "index.html"
    out_html.write_text(compiled, encoding="utf-8")
    print(f"[COMPOSE_V3] Wrote {out_html} (shots={len(shots)}, story={story_dur:.3f}s, total={total_dur:.3f}s)")
    return out_html


def _measure_loudnorm(media_path: Path) -> dict[str, str]:
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(media_path), "-af", "loudnorm=I=-14:TP=-1.6:LRA=11:print_format=json", "-f", "null", "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.DOTALL)
    if not m:
        raise RuntimeError(f"Failed to parse loudnorm stats:\n{res.stderr[-400:]}")
    return json.loads(m.group(0))


def _master_ep_audio_lufs(mp4_path: Path, target_lufs: float = TARGET_LUFS, true_peak: float = TARGET_TRUE_PEAK_DB) -> dict[str, str]:
    stats = _measure_loudnorm(mp4_path)
    vdur = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp4_path)],
        text=True,
    ).strip().splitlines()[0].rstrip(",")

    ln = (
        f"loudnorm=I={target_lufs:.1f}:TP={true_peak:.1f}:LRA=11:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true,"
        "aresample=192000,"
        "alimiter=level_in=1:level_out=1:limit=0.82:attack=2:release=40:level=disabled,"
        "aresample=48000"
    )
    with tempfile.NamedTemporaryFile(dir=str(mp4_path.parent), prefix=".v3_master_", suffix=".mp4", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(mp4_path), "-c:v", "copy", "-af", ln,
                "-c:a", "aac", "-b:a", "256k", "-ar", str(MASTER_SR), "-ac", "2",
                "-t", vdur, "-movflags", "+faststart", str(tmp_path),
            ],
            check=True,
        )
        shutil.move(str(tmp_path), str(mp4_path))
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
    return _measure_loudnorm(mp4_path)


def _assert_hyperframes_check(ep_root: Path) -> dict[str, Any]:
    checks_dir = ep_root / ".hyperframes" / "artifacts" / "checks"
    reports = sorted(checks_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not reports:
        raise RuntimeError(f"HyperFrames check produced no JSON report in {checks_dir}")
    rep = json.loads(reports[0].read_text(encoding="utf-8"))
    for section in ("lint", "runtime", "layout", "motion", "audio"):
        sec = rep.get(section, {})
        if int(sec.get("errorCount", 0)) > 0:
            raise RuntimeError(f"HyperFrames check error in {section}: {sec.get('findings', [])[:3]}")
    bad_layout = [
        f for f in rep.get("layout", {}).get("findings", [])
        if f.get("code") == "outside_safe_zone"
    ]
    if bad_layout:
        raise RuntimeError(f"HyperFrames safe-zone violation(s): {bad_layout[:3]}")
    bad_craft = [
        f for f in rep.get("motion", {}).get("findings", []) + rep.get("craft", {}).get("findings", [])
        if f.get("code") == "text_below_floor"
    ]
    if bad_craft:
        raise RuntimeError(f"HyperFrames text_below_floor violation(s): {bad_craft[:3]}")
    return rep


def preflight_check_episode(slug: str) -> dict[str, Any]:
    """Perform a strictly read-only preflight check of compiled episode artifacts without modifying files."""
    paths = get_episode_paths(slug, create=False)
    ep_root = paths["root"]
    if not ep_root.exists():
        raise FileNotFoundError(f"Episode directory not found for {slug!r}: {ep_root}")

    manifest_path = ep_root / "episode_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing episode_manifest.json: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    errors: list[str] = []
    shots: list[dict[str, Any]] = manifest.get("shots", [])
    for sh in shots:
        sid = str(sh["id"])
        tier = int(sh.get("tier", 2))
        if tier in (1, 2):
            kf_clean = paths["keyframes_clean"] / f"{sid}.png"
            if not kf_clean.exists():
                errors.append(f"Missing cleaned keyframe {kf_clean}; run --compile first.")
        if tier == 1:
            clip_abs = paths["i2v_clips"] / f"{sid}.mp4"
            if not clip_abs.exists():
                errors.append(f"Missing Tier 1 video clip {clip_abs}; run --compile first.")
            else:
                probe = probe_video_info(clip_abs)
                if probe["audio_streams"] != 0:
                    errors.append(f"Tier 1 clip {clip_abs} still has audio; run ingest_stills.py first.")

    captions_path = paths["audio"] / "captions.json"
    if not captions_path.exists():
        errors.append(f"Missing WhisperX captions.json: {captions_path}; run build_audio.py first.")

    if bool(manifest.get("has_thumbnail", True)) and not (paths["assets"] / "thumbnail.png").exists():
        errors.append(f"Missing episode thumbnail {paths['assets'] / 'thumbnail.png'}; run prepare_thumbnail or --compile first.")

    index_html = ep_root / "index.html"
    if not index_html.exists():
        errors.append(f"Missing compiled index.html: {index_html}; run --compile first.")

    hf_cfg = ep_root / "hyperframes.json"
    if not hf_cfg.exists():
        errors.append(f"Missing hyperframes.json: {hf_cfg}; run --compile first.")

    for fname in ("whip_transitions.js", "parallax_25d.js", "captions.js", "data_cards.js"):
        src_js = COMPOSITOR_DIR / "lib" / fname
        ep_js = paths["lib"] / fname
        if not ep_js.exists():
            errors.append(f"Missing episode compositor lib {ep_js}; run --compile first.")
        elif src_js.exists() and ep_js.read_bytes() != src_js.read_bytes():
            errors.append(f"Stale episode compositor lib {ep_js} differs from {src_js}; run --compile first.")

    if errors:
        raise RuntimeError("Read-only preflight check failed:\n  - " + "\n  - ".join(errors))

    return {
        "slug": slug,
        "read_only": True,
        "shots": len(shots),
        "index_html": str(index_html),
    }


def _cleanup_temp_dir(td: Path, retries: int = 10, delay_s: float = 0.25) -> None:
    """Remove temporary check directory, retrying briefly on Windows handle release and raising on persistent failure."""
    last_err: OSError | None = None
    for attempt in range(max(1, retries)):
        if not td.exists():
            return
        try:
            shutil.rmtree(td)
            return
        except OSError as exc:
            last_err = exc
            if attempt < retries - 1:
                time.sleep(delay_s)
    if td.exists():
        raise RuntimeError(
            f"Failed to clean up temporary HyperFrames check directory {td}: {last_err}"
        ) from last_err


def _run_hyperframes_check_isolated(ep_root: Path, npx_cmd: str) -> dict[str, Any]:
    """Run hyperframes check inside a temporary copy so zero .hyperframes state/artifacts touch ep_root."""
    td = Path(tempfile.mkdtemp(prefix="v3_hf_check_"))
    try:
        tmp_ep = td / ep_root.name
        shutil.copytree(
            ep_root,
            tmp_ep,
            ignore=shutil.ignore_patterns(".hyperframes", "qa", "cache", "__pycache__"),
        )
        subprocess.run(
            [npx_cmd, "--yes", HYPERFRAMES_PKG, "check", "--no-cache", "--safe-zone", "shorts"],
            cwd=str(tmp_ep),
            check=True,
        )
        return _assert_hyperframes_check(tmp_ep)
    finally:
        _cleanup_temp_dir(td)


def render_episode(slug: str, out_mp4: Path, check_only: bool = False) -> dict[str, Any]:
    paths = get_episode_paths(slug, create=not check_only)
    ep_root = paths["root"]
    npx_cmd = shutil.which("npx.cmd") or shutil.which("npx") or "npx"

    if check_only:
        _run_hyperframes_check_isolated(ep_root, npx_cmd)
        return {"slug": slug, "checked": True, "rendered": False, "isolated": True}

    subprocess.run(
        [npx_cmd, "--yes", HYPERFRAMES_PKG, "check", "--no-cache", "--safe-zone", "shorts"],
        cwd=str(ep_root),
        check=True,
    )
    _assert_hyperframes_check(ep_root)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [npx_cmd, "--yes", HYPERFRAMES_PKG, "render"]
    if HYPERFRAMES_LOW_MEMORY:
        cmd.append("--low-memory-mode")
    cmd.extend(["--fps", str(FPS), "--output", str(out_mp4)])
    subprocess.run(cmd, cwd=str(ep_root), check=True)

    lufs_stats = _master_ep_audio_lufs(out_mp4)
    print(f"[COMPOSE_V3 MASTERED] {out_mp4} -> LUFS={lufs_stats['input_i']}, TP={lufs_stats['input_tp']}")
    return {"slug": slug, "checked": True, "rendered": True, "mp4": str(out_mp4), "loudnorm": lufs_stats}


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest dropped Gemini keyframes, heal sparkles, build contact sheet, & optionally render.")
    parser.add_argument("--slug", required=True)
    parser.add_argument("--compile", action="store_true", help="Compile episode index.html after ingesting stills.")
    parser.add_argument("--check-only", action="store_true", help="Run read-only preflight and HyperFrames check without ingesting, compiling, or rendering.")
    parser.add_argument("--render", action="store_true", help="Compile, check, render (--low-memory-mode), and master -14 LUFS.")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    if args.check_only and (args.compile or args.render):
        parser.error("--check-only is mutually exclusive with --compile and --render.")

    if args.check_only:
        pre = preflight_check_episode(args.slug)
        print("[V3_PREFLIGHT_CHECK]", json.dumps(pre))
        out_mp4 = args.out or (REPO_ROOT / "out" / f"{args.slug}.mp4")
        if not out_mp4.is_absolute():
            out_mp4 = (REPO_ROOT / out_mp4).resolve()
        r_res = render_episode(args.slug, out_mp4=out_mp4, check_only=True)
        print("[V3_RENDER]", json.dumps(r_res))
        return 0

    res = ingest_stills(args.slug)
    print("[V3_INGEST_STILLS]", json.dumps(res))

    if args.compile or args.render:
        compile_episode_index(args.slug)
    if args.render:
        out_mp4 = args.out or (REPO_ROOT / "out" / f"{args.slug}.mp4")
        if not out_mp4.is_absolute():
            out_mp4 = (REPO_ROOT / out_mp4).resolve()
        r_res = render_episode(args.slug, out_mp4=out_mp4, check_only=False)
        print("[V3_RENDER]", json.dumps(r_res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
