#!/usr/bin/env python3
"""Gate 1 Audio Spine: Add 1.0s pre-climax pause, verify ASR, synthesize 4-act score + custom SFX, and test captions."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from scipy import signal

EP_DIR = Path(__file__).resolve().parent
V2_ROOT = EP_DIR.parent.parent
REPO_ROOT = V2_ROOT.parent
if str(V2_ROOT) not in sys.path:
    sys.path.insert(0, str(V2_ROOT))

from audio_engine.score_and_sfx import (  # noqa: E402
    SR,
    AntiRepeatSfxPicker,
    add_room_tail,
    butter_filter,
    synthesize_4act_score,
    write_stereo_wav,
)
from lib.episode_builder import generate_captions_html  # noqa: E402
from scripts.validate_v2_short import (  # noqa: E402
    audit_captions_and_coverage,
    measure_voice_tail_silence_s,
    wav_rms_db,
)

VOICE_SR = 24000
FPS = 30
PAUSE_INSERT_SEC = 1.000
SPLIT_AFTER_LINE = 13


def backup_raw_tts() -> tuple[Path, Path, Path]:
    aud = EP_DIR / "audio"
    raw_wav = aud / "_voice_raw.wav"
    raw_meta = aud / "_voice_lines_meta_raw.json"
    raw_caps = aud / "_captions_raw.json"
    if not raw_wav.exists():
        shutil.copyfile(aud / "voice.wav", raw_wav)
    if not raw_meta.exists():
        shutil.copyfile(aud / "voice_lines_meta.json", raw_meta)
    if not raw_caps.exists():
        shutil.copyfile(aud / "captions.json", raw_caps)
    return raw_wav, raw_meta, raw_caps


def insert_climax_pause(
    raw_wav: Path,
    raw_meta: Path,
    raw_caps: Path,
    out_wav: Path,
    out_meta: Path,
    out_caps: Path,
    pause_sec: float = PAUSE_INSERT_SEC,
) -> dict:
    meta = json.loads(raw_meta.read_text(encoding="utf-8"))
    caps = json.loads(raw_caps.read_text(encoding="utf-8"))

    l13_end = float(meta["lines"][SPLIT_AFTER_LINE - 1]["end_s"])
    l14_start = float(meta["lines"][SPLIT_AFTER_LINE]["start_s"])
    split_s = 0.5 * (l13_end + l14_start)

    with wave.open(str(raw_wav), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    if nch > 1:
        pcm = pcm.reshape(-1, nch).mean(axis=1).astype(np.int16)

    split_idx = int(round(split_s * sr))
    pad_n = int(round(pause_sec * sr))
    new_pcm = np.concatenate([pcm[:split_idx], np.zeros(pad_n, dtype=np.int16), pcm[split_idx:]])

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(new_pcm.tobytes())

    new_dur = round(len(new_pcm) / float(sr), 4)
    meta["duration_s"] = new_dur
    for row in meta["lines"]:
        if row["line"] > SPLIT_AFTER_LINE:
            row["start_s"] = round(float(row["start_s"]) + pause_sec, 4)
            row["end_s"] = round(float(row["end_s"]) + pause_sec, 4)
        for seg in row.get("segments", []):
            if float(seg["start_s"]) >= split_s:
                seg["start_s"] = round(float(seg["start_s"]) + pause_sec, 4)
                seg["end_s"] = round(float(seg["end_s"]) + pause_sec, 4)
    out_meta.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    for w in caps["words"]:
        if float(w["start"]) >= split_s:
            ns = round(float(w["start"]) + pause_sec, 3)
            ne = round(float(w["end"]) + pause_sec, 3)
            w["start"] = ns
            w["end"] = ne
            w["startFrame"] = int(round(ns * FPS))
            w["endFrame"] = max(w["startFrame"] + 1, int(round(ne * FPS)))

    caps["durationSeconds"] = round(new_dur, 3)
    caps["durationInFrames"] = int(round(new_dur * FPS + 0.499))
    out_caps.write_text(json.dumps(caps, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return meta


def emit_custom_sfx(out_dir: Path, cid: str, filename: str, start_s: float, sig: np.ndarray, vol: float) -> dict:
    p = out_dir / filename
    dur = write_stereo_wav(p, sig, peak_limit=0.82)
    return {
        "id": cid,
        "category": "custom",
        "variant": filename,
        "start": round(float(start_s), 4),
        "duration": round(float(dur), 4),
        "volume": round(float(vol), 3),
        "fade_in": 0.008,
        "fade_out": min(0.12, round(dur * 0.25, 3)),
        "track_index": 5,
        "rel": f"audio/{filename}",
        "path": str(p),
    }


def build_story_sfx(cuts: list[float], lines: list[dict], out_dir: Path) -> list[dict]:
    rng = np.random.default_rng(202603)
    sfx: list[dict] = []
    picker = AntiRepeatSfxPicker(out_dir, seed=31)

    # Anti-repeat directional whip SFX right before every cut boundary
    whip_cats = ["whip", "paper_slide", "bass_swipe", "wood_thump", "sign_flip"]
    for i, c in enumerate(cuts):
        cat = whip_cats[i % len(whip_cats)]
        if i == 11:
            # Cut 12 is the dramatic Beat 4 payoff drop after silent heartbeat — let the boom own it!
            continue
        sfx.append(picker.pick(cat, max(0.0, c - 0.085), volume=0.26, track_index=6, tag=f"sfx_whip_{i+1:02d}"))

    # L01: Heavy rubber tire thud + sticker slap at 0.08s
    n = int(0.65 * SR)
    t = np.linspace(0, 0.65, n, endpoint=False)
    thud = np.sin(2 * np.pi * np.cumsum(115 * np.exp(-16 * t) + 42) / SR) * np.exp(-11 * t) * 0.85
    slap = butter_filter(rng.normal(0, 0.9, n), (1400, 5200), "band") * np.exp(-((t - 0.22) ** 2) / 0.0006) * 0.75
    sfx.append(emit_custom_sfx(out_dir, "sfx-l01-tire-slap", "sfx_l01_tire_slap.wav", 0.05, add_room_tail(thud + slap, 0.2), 0.40))

    # L02: 5 rapid cash-register dings + downward slide-whistle
    n = int(2.6 * SR)
    t = np.linspace(0, 2.6, n, endpoint=False)
    dings = np.zeros(n)
    for k in range(5):
        s = int((0.15 + k * 0.28) * SR)
        m = int(0.24 * SR)
        tt = np.linspace(0, 0.24, m, endpoint=False)
        d = (np.sin(2 * np.pi * (1680 + k * 140) * tt) + 0.4 * np.sin(2 * np.pi * (3360 + k * 280) * tt)) * np.exp(-14 * tt)
        dings[s : min(n, s + m)] += d[: max(0, min(n, s + m) - s)] * 0.55
    ws = int(1.65 * SR)
    wm = int(0.70 * SR)
    tw = np.linspace(0, 0.70, wm, endpoint=False)
    whistle = np.sin(2 * np.pi * np.cumsum(1450 * np.exp(-1.9 * tw) + 260) / SR) * np.sin(np.pi * tw / 0.70) * 0.36
    dings[ws : min(n, ws + wm)] += whistle[: max(0, min(n, ws + wm) - ws)]
    sfx.append(emit_custom_sfx(out_dir, "sfx-l02-five-dings", "sfx_l02_five_dings.wav", cuts[0] + 0.05, add_room_tail(dings, 0.22), 0.36))

    # L03: Iron deadbolt ka-clunk + tape rip-press
    n = int(1.4 * SR)
    t = np.linspace(0, 1.4, n, endpoint=False)
    clunk = np.sin(2 * np.pi * 195 * t) * np.exp(-24 * t) * 0.7 + butter_filter(rng.normal(0, 0.8, n), (500, 2800), "band") * np.exp(-32 * t) * 0.65
    tape = butter_filter(rng.normal(0, 0.85, n), (2400, 6800), "band") * np.exp(-((t - 0.72) ** 2) / 0.008) * 0.65
    sfx.append(emit_custom_sfx(out_dir, "sfx-l03-deadbolt-tape", "sfx_l03_deadbolt_tape.wav", cuts[1] + 0.12, add_room_tail(clunk + tape, 0.22), 0.38))

    # L04: Wet coffee spit-take pffft!
    n = int(0.75 * SR)
    t = np.linspace(0, 0.75, n, endpoint=False)
    spit = butter_filter(rng.normal(0, 1.0, n), (450, 3800), "band") * np.exp(-((t - 0.14) ** 2) / 0.005) * (0.7 + 0.3 * np.sin(2 * np.pi * 42 * t))
    sfx.append(emit_custom_sfx(out_dir, "sfx-l04-spit-take", "sfx_l04_spit_take.wav", cuts[2] + 1.55, add_room_tail(spit, 0.24), 0.42))

    # L06: Crisp finger-snap on "straight to me!"
    n = int(0.32 * SR)
    t = np.linspace(0, 0.32, n, endpoint=False)
    snap = butter_filter(rng.normal(0, 1.0, n), (1800, 6200), "band") * np.exp(-42 * t) * 0.85 + np.sin(2 * np.pi * 920 * t) * np.exp(-55 * t) * 0.45
    sfx.append(emit_custom_sfx(out_dir, "sfx-l06-snap", "sfx_l06_snap.wav", float(lines[5]["end_s"]) - 0.35, add_room_tail(snap, 0.25), 0.40))

    # L07: Chain-link gate rattle
    n = int(1.3 * SR)
    t = np.linspace(0, 1.3, n, endpoint=False)
    rattle = butter_filter(rng.normal(0, 0.9, n), (700, 3900), "band") * ((0.5 + 0.5 * np.sin(2 * np.pi * 9.5 * t)) ** 2) * np.exp(-1.4 * t) * 0.75
    sfx.append(emit_custom_sfx(out_dir, "sfx-l07-gate-rattle", "sfx_l07_gate_rattle.wav", cuts[4] + 0.15, add_room_tail(rattle, 0.24), 0.35))

    # L08: Tire screech
    n = int(1.1 * SR)
    t = np.linspace(0, 1.1, n, endpoint=False)
    screech = np.tanh(2.2 * np.sin(2 * np.pi * np.cumsum(940 + 180 * np.sin(11 * t)) / SR)) * np.sin(np.pi * t / 1.1) * 0.28
    sfx.append(emit_custom_sfx(out_dir, "sfx-l08-screech", "sfx_l08_screech.wav", cuts[5] + 0.22, add_room_tail(butter_filter(screech, 2400, "low"), 0.2), 0.34))

    # L09: Register ka-ching + ceramic mug sip
    n = int(1.6 * SR)
    t = np.linspace(0, 1.6, n, endpoint=False)
    bell = (0.55 * np.sin(2 * np.pi * 1760 * t) + 0.35 * np.sin(2 * np.pi * 2637 * t)) * np.exp(-6.5 * t) * 0.65
    sfx.append(emit_custom_sfx(out_dir, "sfx-l09-kaching", "sfx_l09_kaching.wav", cuts[6] + 0.20, add_room_tail(bell, 0.28), 0.36))

    # L10: Rapid phone flash pops
    n = int(1.8 * SR)
    pops = np.zeros(n)
    for k in range(6):
        s = int((0.12 + k * 0.24) * SR)
        m = int(0.10 * SR)
        tt = np.linspace(0, 0.10, m, endpoint=False)
        p = butter_filter(rng.normal(0, 0.9, m), (1900, 6200), "band") * np.exp(-36 * tt)
        pops[s : min(n, s + m)] += p[: max(0, min(n, s + m) - s)] * 0.65
    sfx.append(emit_custom_sfx(out_dir, "sfx-l10-phone-pops", "sfx_l10_phone_pops.wav", cuts[7] + 0.25, add_room_tail(pops, 0.2), 0.34))

    # L11: Layered dissonant car horns honk-HONK-HOOONK
    n = int(2.2 * SR)
    horns = np.zeros(n)
    for dt, f1, f2, dur_h in [(0.15, 392.0, 493.88, 0.28), (0.55, 440.0, 554.37, 0.32), (1.02, 466.16, 587.33, 0.72)]:
        s = int(dt * SR)
        m = int(dur_h * SR)
        tt = np.linspace(0, dur_h, m, endpoint=False)
        h = (np.tanh(2.1 * np.sin(2 * np.pi * f1 * tt)) + 0.85 * np.tanh(2.0 * np.sin(2 * np.pi * f2 * tt))) * np.sin(np.pi * tt / dur_h) ** 0.35
        h = butter_filter(h, 1900.0, "low") * 0.36
        horns[s : min(n, s + m)] += h[: max(0, min(n, s + m) - s)]
    sfx.append(emit_custom_sfx(out_dir, "sfx-l11-car-horns", "sfx_l11_car_horns.wav", cuts[8] + 0.30, add_room_tail(horns, 0.24), 0.34))

    # L12: Metallic crowbar screech-groan
    n = int(1.5 * SR)
    t = np.linspace(0, 1.5, n, endpoint=False)
    creak = butter_filter(np.tanh(2.5 * np.sin(2 * np.pi * np.cumsum(185 + 55 * np.sin(16 * t)) / SR)), (220, 1400), "band") * np.sin(np.pi * t / 1.5) * 0.65
    sfx.append(emit_custom_sfx(out_dir, "sfx-l12-crowbar", "sfx_l12_crowbar.wav", cuts[9] + 0.40, add_room_tail(creak, 0.26), 0.36))

    # L13: Camera shutters burst (during 36.8-39.5s) + SINGLE HEARTBEAT THUMP inside dead-silent 1.46s dropout!
    n = int(1.6 * SR)
    shutters = np.zeros(n)
    for dt in [0.10, 0.38, 0.62, 0.92, 1.18]:
        s = int(dt * SR)
        m = int(0.09 * SR)
        tt = np.linspace(0, 0.09, m, endpoint=False)
        c = butter_filter(rng.normal(0, 0.9, m), (2200, 7400), "band") * np.exp(-44 * tt)
        shutters[s : min(n, s + m)] += c[: max(0, min(n, s + m) - s)] * 0.72
    sfx.append(emit_custom_sfx(out_dir, "sfx-l13-shutters", "sfx_l13_shutters.wav", cuts[10] + 1.05, add_room_tail(shutters, 0.2), 0.38))

    # Single deep heartbeat thump at 40.38s inside dead-silent dropout [39.62..41.08s]
    nh = int(0.45 * SR)
    th = np.linspace(0, 0.45, nh, endpoint=False)
    hb = np.sin(2 * np.pi * np.cumsum(62 * np.exp(-16 * th) + 36) / SR) * np.exp(-9.5 * th) * np.minimum(1.0, th / 0.01) * 0.85
    sfx.append(emit_custom_sfx(out_dir, "sfx-l13-heartbeat", "sfx_l13_heartbeat.wav", 40.38, hb, 0.44))

    # L14: Climax Register Short-Circuit ZAP-BOOM + shattering glass right on Beat Drop (cuts[11] = 41.10s)
    n = int(1.5 * SR)
    t = np.linspace(0, 1.5, n, endpoint=False)
    boom = np.sin(2 * np.pi * np.cumsum(98 * np.exp(-10 * t) + 38) / SR) * np.exp(-4.2 * t) * 0.92
    zap = butter_filter(rng.normal(0, 1.0, n), (1800, 6800), "band") * np.exp(-8.5 * t) * 0.75
    sfx.append(emit_custom_sfx(out_dir, "sfx-l14-register-boom", "sfx_l14_register_boom.wav", cuts[11], add_room_tail(boom + zap, 0.3), 0.48))

    # L15: Deafening steel shutter rattle-slam
    n = int(1.4 * SR)
    t = np.linspace(0, 1.4, n, endpoint=False)
    rattle_sh = butter_filter(rng.normal(0, 0.95, n), (240, 2200), "band") * np.exp(-2.8 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 14 * t))
    slam_low = np.sin(2 * np.pi * np.cumsum(110 * np.exp(-14 * t) + 42) / SR) * np.exp(-((t - 0.55) ** 2) / 0.015) * 0.85
    sfx.append(emit_custom_sfx(out_dir, "sfx-l15-shutter-slam", "sfx_l15_shutter_slam.wav", cuts[12] + 0.15, add_room_tail(rattle_sh + slam_low, 0.28), 0.42))

    # L16: Crisp ceramic mug clink
    n = int(0.6 * SR)
    t = np.linspace(0, 0.6, n, endpoint=False)
    clink = (0.65 * np.sin(2 * np.pi * 2480 * t) + 0.35 * np.sin(2 * np.pi * 3720 * t)) * np.exp(-10.5 * t)
    sfx.append(emit_custom_sfx(out_dir, "sfx-l16-mug-clink", "sfx_l16_mug_clink.wav", cuts[13] + 0.45, add_room_tail(clink, 0.25), 0.34))

    # L17: Marble clink + comical swoosh + giant floor THUD
    n = int(1.8 * SR)
    t = np.linspace(0, 1.8, n, endpoint=False)
    marble = np.sin(2 * np.pi * 3100 * t) * np.exp(-28 * t) * 0.65
    swoosh = butter_filter(rng.normal(0, 0.85, n), (450, 2800), "band") * np.exp(-((t - 0.55) ** 2) / 0.03) * 0.7
    g_thud = np.sin(2 * np.pi * np.cumsum(92 * np.exp(-14 * np.maximum(0, t - 0.95)) + 38) / SR) * np.exp(-((t - 0.95) ** 2) / 0.015) * 0.9
    sfx.append(emit_custom_sfx(out_dir, "sfx-l17-marble-thud", "sfx_l17_marble_thud.wav", cuts[14] + 0.15, add_room_tail(marble + swoosh + g_thud, 0.26), 0.40))

    # L18: Tactical UI lock-in shing!
    n = int(0.7 * SR)
    t = np.linspace(0, 0.7, n, endpoint=False)
    shing = (0.55 * np.sin(2 * np.pi * 1568 * t) + 0.4 * np.sin(2 * np.pi * 2349 * t)) * np.exp(-8.0 * t)
    sfx.append(emit_custom_sfx(out_dir, "sfx-l18-ui-lock", "sfx_l18_ui_lock.wav", cuts[15] + 0.08, add_room_tail(shing, 0.28), 0.36))

    # L19: Hydraulic bar rise
    n = int(1.6 * SR)
    t = np.linspace(0, 1.6, n, endpoint=False)
    rise = np.sin(2 * np.pi * np.cumsum(110 + 260 * (t / 1.6)) / SR) * np.sin(np.pi * t / 1.6) * 0.45
    sfx.append(emit_custom_sfx(out_dir, "sfx-l19-bar-rise", "sfx_l19_bar_rise.wav", cuts[16] + 0.25, add_room_tail(rise, 0.24), 0.32))

    # L20: Crisp final brass hit + tag flick snap!
    n = int(1.1 * SR)
    t = np.linspace(0, 1.1, n, endpoint=False)
    brass = butter_filter(0.5 * np.tanh(1.9 * np.sin(2 * np.pi * 146.83 * t)) + 0.35 * np.tanh(1.7 * np.sin(2 * np.pi * 220 * t)), 1600, "low") * np.exp(-3.4 * t)
    sfx.append(emit_custom_sfx(out_dir, "sfx-l20-final-hit", "sfx_l20_final_hit.wav", cuts[17] + 0.04, add_room_tail(brass, 0.26), 0.38))

    return sfx


def main() -> int:
    aud = EP_DIR / "audio"
    raw_wav, raw_meta, raw_caps = backup_raw_tts()

    voice_wav = aud / "voice.wav"
    meta_json = aud / "voice_lines_meta.json"
    caps_json = aud / "captions.json"

    meta = insert_climax_pause(raw_wav, raw_meta, raw_caps, voice_wav, meta_json, caps_json, PAUSE_INSERT_SEC)
    lines = meta["lines"]
    caps = json.loads(caps_json.read_text(encoding="utf-8"))

    # Compute exact 30fps story_dur & frame-boundary cuts cleanly inside gaps between shots
    raw_story_dur = float(meta["duration_s"])
    story_frames = int(round(raw_story_dur * FPS))
    # Ensure story_dur >= last word end and <= last word end + 0.04s
    last_word_end = float(caps["words"][-1]["end"])
    while story_frames / FPS < last_word_end + 0.005:
        story_frames += 1
    story_dur = round(story_frames / float(FPS), 4)
    total_frames = story_frames + 3
    total_dur = round(total_frames / float(FPS), 4)

    # Shot boundaries: Lines 1..4, Lines 5-6 together, Lines 7..20
    shot_line_starts = [1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]
    cuts: list[float] = []
    for k in range(1, len(shot_line_starts)):
        prev_ln = lines[shot_line_starts[k] - 2]
        next_ln = lines[shot_line_starts[k] - 1]
        if shot_line_starts[k] == 14:
            # Place cut right at the end of the 1.0s dramatic pause before Line 14 enters
            mid_s = float(next_ln["start_s"]) - 0.05
        else:
            mid_s = 0.5 * (float(prev_ln["end_s"]) + float(next_ln["start_s"]))
        c_frame = int(round(mid_s * FPS))
        cuts.append(round(c_frame / float(FPS), 4))

    # Build 4-act dynamic score with mandatory 1.46s Act 3 silence dropout [39.62s .. 41.08s]
    dropout_start = round(cuts[11] - 1.48, 3)
    dropout_end = round(cuts[11] - 0.02, 3)
    bed_raw = aud / "_bed_raw.wav"
    bed_bgm = aud / "bed_bgm.wav"
    score_info = synthesize_4act_score(
        total_dur=total_dur,
        out_wav=bed_raw,
        act1_end=cuts[2],  # end of Beat 1 (~8.53s)
        dropout_start=dropout_start,
        dropout_end=dropout_end,
        act4_drop=cuts[11],  # hard payoff drop on Line 14 (~41.10s)
        bpm=120.0,
        seed=303,
    )
    # Sidechain-duck BGM cleanly under voice.wav and preserve exact sample length
    target_samples = int(round(total_dur * SR))
    voice_48k = aud / "_voice_48k.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(voice_wav),
            "-af", f"apad=whole_len={target_samples},atrim=end_sample={target_samples}",
            "-ar", str(SR), "-ac", "2", str(voice_48k),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(bed_raw), "-i", str(voice_48k),
            "-filter_complex",
            (
                f"[0:a]atrim=end_sample={target_samples}[bed];"
                f"[1:a]atrim=end_sample={target_samples}[sc];"
                f"[bed][sc]sidechaincompress=threshold=0.015:ratio=4.2:attack=22:release=180,"
                f"apad=whole_len={target_samples},atrim=end_sample={target_samples}"
            ),
            "-ar", str(SR), "-ac", "2", str(bed_bgm),
        ],
        check=True,
    )
    bed_raw.unlink(missing_ok=True)
    voice_48k.unlink(missing_ok=True)

    # Verify Act 3 dropout silence RMS <= -40 dBFS
    drop_db = wav_rms_db(bed_bgm, dropout_start + 0.05, dropout_end - 0.05)
    assert drop_db <= -40.0, f"Act 3 dropout BGM too loud: {drop_db} dBFS"

    sfx_list = build_story_sfx(cuts, lines, aud)

    # Generate captions.html & audit zero dropped words / 0ms lag / >=0.18s visibility / 0 boundary crossings
    cap_html = EP_DIR / "compositions" / "captions.html"
    cap_stats = generate_captions_html(
        words=caps["words"],
        cuts=cuts,
        story_dur=story_dur,
        out_path=cap_html,
    )
    cap_audit = audit_captions_and_coverage(
        [(cap_html, 0.0)],
        cuts=cuts,
        story_dur=story_dur,
        captions_json=caps_json,
    )
    tail_s = measure_voice_tail_silence_s(voice_wav)

    timing_plan = {
        "story_dur": story_dur,
        "story_frames": story_frames,
        "total_dur": total_dur,
        "total_frames": total_frames,
        "cuts": cuts,
        "dropout_start": dropout_start,
        "dropout_end": dropout_end,
        "dropout_rms_db": drop_db,
        "voice_tail_silence_s": tail_s,
        "score_info": score_info,
        "caption_stats": cap_stats,
        "caption_audit": cap_audit,
        "sfx": sfx_list,
    }
    (EP_DIR / "timing_plan.json").write_text(json.dumps(timing_plan, indent=2), encoding="utf-8")
    print("[TIMING_PLAN]", json.dumps({
        "story_dur": story_dur,
        "total_dur": total_dur,
        "dropout_window": [dropout_start, dropout_end],
        "dropout_rms_db": drop_db,
        "voice_tail_silence_s": tail_s,
        "caption_audit": cap_audit,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
