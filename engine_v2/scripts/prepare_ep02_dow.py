#!/usr/bin/env python3
"""Prepare 4-act dynamic score (with Act 3 climax dropout), whip/foley SFX, and strict safe-zone captions for ep02_dow_bromine_cartel_v2."""

from __future__ import annotations

import html as html_lib
import json
import math
import re
import subprocess
import wave
from pathlib import Path

import numpy as np
from scipy import signal

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
V2_ROOT = Path(__file__).resolve().parent.parent
V1_PUBLIC = REPO_ROOT / "video-engine" / "public"
EP_SLUG = "ep02_dow_bromine_cartel"
OUT_AUDIO_DIR = V2_ROOT / "assets" / "audio" / EP_SLUG
OUT_CAPTIONS_HTML = V2_ROOT / "compositions" / "ep02_captions.html"

SR = 48000
SENTENCE_END_RE = re.compile(r"[.!?][\"')\]]*$")
THUMB_TAIL_FRAMES = 3


def butter_filter(data: np.ndarray, cutoff: float | tuple[float, float], btype: str = "low", order: int = 4) -> np.ndarray:
    nyq = 0.5 * SR
    if isinstance(cutoff, tuple):
        wn = [max(0.0005, min(0.99, c / nyq)) for c in cutoff]
    else:
        wn = max(0.0005, min(0.99, cutoff / nyq))
    sos = signal.butter(order, wn, btype=btype, output="sos")
    return signal.sosfilt(sos, data)


def add_room_tail(sig: np.ndarray, wet: float = 0.22) -> np.ndarray:
    delays_ms = [17, 34, 57, 83, 121]
    gains = [0.42, 0.30, 0.20, 0.13, 0.08]
    out = sig.copy()
    for d_ms, g in zip(delays_ms, gains):
        shift = int(SR * d_ms / 1000.0)
        if shift < len(sig):
            out[shift:] += sig[:-shift] * (g * wet)
    return out


def write_stereo_wav(path: Path, mono_or_stereo: np.ndarray, peak_limit: float = 0.84) -> float:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.asarray(mono_or_stereo, dtype=np.float64)
    if arr.ndim == 1:
        stereo = np.stack([arr, arr], axis=1)
    else:
        stereo = arr
    peak = float(np.max(np.abs(stereo))) if stereo.size else 1.0
    if peak > peak_limit:
        stereo = stereo * (peak_limit / peak)
    pcm = (np.clip(stereo, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return stereo.shape[0] / float(SR)


def synth_note_pluck(freq: float, dur: float, bright: float = 1.0) -> np.ndarray:
    n = max(1, int(SR * dur))
    t = np.linspace(0, dur, n, endpoint=False)
    attack = np.minimum(1.0, t / 0.005)
    decay = np.exp(-t * (5.0 if freq < 140 else 8.2))
    sig = (
        0.72 * np.sin(2 * np.pi * freq * t)
        + 0.28 * bright * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 14.0)
        + 0.14 * bright * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 22.0)
    )
    return butter_filter(sig * attack * decay, min(3400.0, freq * 6.8), btype="low", order=3)


def synth_marimba(freq: float, dur: float = 0.24) -> np.ndarray:
    n = max(1, int(SR * dur))
    t = np.linspace(0, dur, n, endpoint=False)
    attack = np.minimum(1.0, t / 0.004)
    sig = (
        0.82 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 13.0)
        + 0.24 * np.sin(2 * np.pi * freq * 4.0 * t) * np.exp(-t * 36.0)
    )
    return sig * attack


def synth_tick(rng: np.random.Generator, accent: bool = False) -> np.ndarray:
    dur = 0.08
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    f = 2400.0 if accent else 1750.0
    click = np.sin(2 * np.pi * f * t) * np.exp(-t * 65.0)
    wood = butter_filter(rng.normal(0, 0.8, n), (1200.0, 4600.0), btype="band") * np.exp(-t * 78.0)
    return (click * 0.55 + wood * 0.55) * (1.0 if accent else 0.72)


def synth_snare_clap(rng: np.random.Generator, gain: float = 0.55) -> np.ndarray:
    dur = 0.18
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    body = np.sin(2 * np.pi * np.cumsum(195.0 * np.exp(-18.0 * t) + 110.0) / SR) * np.exp(-24.0 * t)
    noise = butter_filter(rng.normal(0, 1.0, n), (900.0, 5200.0), btype="band") * np.exp(-19.0 * t)
    return (body * 0.45 + noise * 0.72) * gain


def synth_heartbeat(dur: float = 0.28) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    f = 58.0 * np.exp(-18.0 * t) + 38.0
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-11.0 * t) * np.minimum(1.0, t / 0.012)


def synth_4act_score(total_dur: float, cuts: list[float]) -> np.ndarray:
    """Synthesize continuous 4-act dynamic score with explicit ~1.8s Act 3 climax dropout."""
    rng = np.random.default_rng(1904)
    n_total = int(round(total_dur * SR))
    out = np.zeros(n_total, dtype=np.float64)

    def place(buf: np.ndarray, sig: np.ndarray, t_sec: float, amp: float = 1.0) -> None:
        s = int(round(t_sec * SR))
        if s >= len(buf) or s + len(sig) <= 0:
            return
        b0 = max(0, s)
        s0 = b0 - s
        b1 = min(len(buf), s + len(sig))
        buf[b0:b1] += sig[s0 : s0 + (b1 - b0)] * amp

    q = 60.0 / 120.0
    eighth = q * 0.5

    # Act boundaries locked cleanly to scene shots:
    # cuts[0..3]: 0.0 -> cuts[3] (Act 1 Hook & Monopoly & Lab build)
    # cuts[3..9]: cuts[3] -> dropout_start (Act 2 Envoy Threat, Laughs, Dock Flood, Ledger Escalation, Surrender)
    # dropout:    cuts[10] - 0.65 -> cuts[11] (~1.92s TOTAL MUSIC CUT around "How is he still standing?")
    # swell:      cuts[11] -> cuts[12] (Act 3->4 shimmer rise into beat drop)
    # cuts[12..]: cuts[12] -> end (Act 4 Drop, Revenge Reveal, Archers, Victory Loop)
    act1_end = cuts[3]
    dropout_start = cuts[10] - 0.65
    dropout_end = cuts[11]
    act4_drop = cuts[12]

    # ACT 1 (0.00 -> 11.833s): Punchy intriguing tension pluck + marimba pulse
    bass_seq_1 = [73.42, 87.31, 110.0, 98.0, 82.41, 87.31, 110.0, 73.42]
    marimba_seq_1 = [293.66, 349.23, 440.0, 392.0, 329.63, 349.23, 440.0, 523.25]
    t = 0.0
    step = 0
    while t < act1_end - 0.08:
        place(out, synth_note_pluck(bass_seq_1[step % len(bass_seq_1)], 0.38, 0.8), t, 0.46)
        if step >= 2 and step % 2 == 1:
            place(out, synth_marimba(marimba_seq_1[step % len(marimba_seq_1)], 0.22), t, 0.26)
        if step % 4 == 2 and t >= cuts[1]:
            place(out, synth_tick(rng, accent=False), t, 0.22)
        step += 1
        t += eighth

    # ACT 2 (11.833 -> 30.650s): Dark rhythmic pulse + accelerating ticks across 15c->12c->10.5c ledger
    n2 = int((dropout_start - act1_end) * SR)
    t2 = np.linspace(0, dropout_start - act1_end, n2, endpoint=False)
    pad2 = (
        0.36 * np.tanh(1.6 * np.sin(2 * np.pi * 73.42 * t2))
        + 0.24 * np.sin(2 * np.pi * 146.83 * t2)
        + 0.18 * np.sin(2 * np.pi * 233.08 * t2)
    )
    pad2 = butter_filter(pad2, 960.0, btype="low")
    env2 = np.minimum(1.0, t2 / 0.18) * np.minimum(1.0, (dropout_start - act1_end - t2) / 0.06)
    place(out, pad2 * env2, act1_end, 0.36)

    l05b_start = cuts[5]   # 16.433s Port Flood
    l08_start = cuts[8]    # 24.033s Berlin Ledger
    t = act1_end
    tick_idx = 0
    while t < dropout_start - 0.06:
        dt = (q * 0.25) if t >= l08_start else (q * 0.5)
        if tick_idx % 4 == 0:
            bf = 73.42 if (tick_idx // 4) % 2 == 0 else 58.27
            place(out, synth_note_pluck(bf, 0.34, 0.7), t, 0.44)
        if t >= l05b_start:
            place(out, synth_tick(rng, accent=(tick_idx % 2 == 0)), t, 0.38 if t >= l08_start else 0.28)
        if t >= l08_start and tick_idx % 4 == 2:
            place(out, synth_snare_clap(rng, 0.34), t, 1.0)
        tick_idx += 1
        t += dt

    # Tension pitch riser into 30.65s hard cut
    riser_start = cuts[8] + 2.2
    riser_dur = dropout_start - riser_start
    if riser_dur > 0.5:
        nr = int(riser_dur * SR)
        tr = np.linspace(0, riser_dur, nr, endpoint=False)
        pr = tr / riser_dur
        rfreq = 110.0 * (2.0 ** (pr * 2.2))
        rsig = np.tanh(1.5 * np.sin(2 * np.pi * np.cumsum(rfreq) / SR)) * (pr ** 2.0) * 0.42
        rsig *= np.minimum(1.0, (riser_dur - tr) / 0.025)
        place(out, butter_filter(rsig, 1950.0, btype="low"), riser_start, 1.0)

    # ACT 3 DROPOUT: Dead stop on all score/percussion! Only eerie faint heartbeat + room air
    place(out, synth_heartbeat(0.28), dropout_start + 0.35, 0.14)
    place(out, synth_heartbeat(0.24), dropout_start + 0.60, 0.09)
    place(out, synth_heartbeat(0.28), dropout_start + 1.22, 0.12)

    # ACT 3->4 BRIDGE SWELL (32.667 -> 35.867s): Rising orchestral shimmer into 0:36 sub-drop
    d_sw = act4_drop - dropout_end
    n_sw = int(d_sw * SR)
    t_sw = np.linspace(0, d_sw, n_sw, endpoint=False)
    p_sw = t_sw / d_sw
    brass_sw = (
        0.35 * np.tanh(1.8 * np.sin(2 * np.pi * 146.83 * t_sw))
        + 0.28 * np.tanh(1.6 * np.sin(2 * np.pi * 220.0 * t_sw))
        + 0.24 * np.sin(2 * np.pi * 293.66 * t_sw)
        + 0.18 * np.sin(2 * np.pi * 369.99 * t_sw)
    )
    brass_sw = butter_filter(brass_sw, 1800.0, btype="low")
    env_sw = np.minimum(1.0, t_sw / 0.22) * (0.38 + 0.62 * p_sw) * np.minimum(1.0, (d_sw - t_sw) / 0.04)
    place(out, add_room_tail(brass_sw * env_sw, 0.25), dropout_end, 0.56)

    # ACT 4 HEROIC REVENGE SWELL & GROOVE (35.867s "You see..." -> end + 0.10s thumb tail)
    # Initial sub-bass impact drop at 35.867s!
    nk0 = int(0.45 * SR)
    tk0 = np.linspace(0, 0.45, nk0, endpoint=False)
    kf0 = 96.0 * np.exp(-16.0 * tk0) + 46.0
    drop_hit = np.sin(2 * np.pi * np.cumsum(kf0) / SR) * np.exp(-6.5 * tk0) * 0.68
    place(out, drop_hit, act4_drop, 1.0)

    bass_seq_4 = [73.42, 146.83, 130.81, 110.0, 87.31, 98.0, 110.0, 130.81]
    chord_roots = [146.83, 174.61, 196.0, 220.0]
    story_end = total_dur - (THUMB_TAIL_FRAMES / 30.0)
    t = act4_drop
    step4 = 0
    while t < story_end - 0.12:
        if t >= cuts[18] + 0.80:
            # Resolve smoothly on D2 root holding softly across end-loop -> 0.10s thumbnail tail
            place(out, synth_note_pluck(73.42, 0.72, 0.9), t, 0.52)
            break
        bf = bass_seq_4[step4 % len(bass_seq_4)]
        place(out, synth_note_pluck(bf, 0.36, 1.08), t, 0.50)
        if step4 % 4 == 2:
            place(out, synth_snare_clap(rng, 0.46), t, 1.0)
        if step4 % 4 == 0:
            nk = int(0.18 * SR)
            tk = np.linspace(0, 0.18, nk, endpoint=False)
            kf = 54.0 + 78.0 * np.exp(-26.0 * tk)
            kick = np.sin(2 * np.pi * np.cumsum(kf) / SR) * np.exp(-12.0 * tk) * 0.52
            place(out, kick, t, 1.0)
        if step4 % 8 == 0:
            cf = chord_roots[(step4 // 8) % len(chord_roots)]
            # Bright heroic brass/marimba swell stab
            place(out, synth_marimba(cf * 2.0, 0.35), t, 0.25)
            place(out, synth_marimba(cf * 2.5, 0.35), t + 0.08, 0.20)
            br = (np.tanh(1.6 * np.sin(2 * np.pi * cf * np.linspace(0, 0.85, int(0.85 * SR), endpoint=False))) *
                  np.exp(-2.8 * np.linspace(0, 0.85, int(0.85 * SR), endpoint=False)))
            place(out, butter_filter(br, 1450.0, "low"), t, 0.22)
        step4 += 1
        t += eighth

    # Room reverb BEFORE hard silent dropout gate so dropout window stays genuinely silent!
    rev = add_room_tail(out, wet=0.16)
    # Apply clean smooth fade-out before dropout & smooth 0.10s tail ramp across trailing 3 thumbnail frames
    d_fade_in = int(round((dropout_start - 0.05) * SR))
    d_fade_end = int(round((dropout_start + 0.07) * SR))
    rev[d_fade_in:d_fade_end] *= np.linspace(1.0, 0.04, d_fade_end - d_fade_in)
    # Re-add dry heartbeat inside dropout without loud tails
    gap_buf = np.zeros(n_total, dtype=np.float64)
    place(gap_buf, synth_heartbeat(0.28), dropout_start + 0.35, 0.15)
    place(gap_buf, synth_heartbeat(0.24), dropout_start + 0.60, 0.09)
    place(gap_buf, synth_heartbeat(0.28), dropout_start + 1.22, 0.13)
    d0 = int(round((dropout_start + 0.07) * SR))
    d1 = int(round((dropout_end - 0.04) * SR))
    rev[d0:d1] = rev[d0:d1] * 0.03 + gap_buf[d0:d1]

    fi = min(n_total, int(0.03 * SR))
    fo = min(n_total, int(0.11 * SR))
    rev[:fi] *= np.linspace(0.0, 1.0, fi)
    rev[-fo:] *= np.linspace(1.0, 0.0, fo)
    return rev


def build_sfx_library(cuts: list[float], total_dur: float) -> list[dict]:
    """Synthesize whip-pan transitions + cut-synced 1900s foley WAVs."""
    rng = np.random.default_rng(190402)
    entries: list[dict] = []

    def emit(cid: str, filename: str, start: float, samples: np.ndarray, vol: float, fi: float = 0.01, fo: float = 0.08) -> None:
        wav_path = OUT_AUDIO_DIR / filename
        dur = write_stereo_wav(wav_path, samples, peak_limit=0.84)
        clamped_dur = round(min(dur, max(0.08, total_dur - start)), 3)
        entries.append(
            {
                "id": cid,
                "src": f"assets/audio/{EP_SLUG}/{filename}",
                "start": round(start, 3),
                "duration": clamped_dur,
                "volume": vol,
                "fadeIn": fi,
                "fadeOut": min(fo, clamped_dur * 0.35),
            }
        )

    # 5 varied, context-matched transition SFX classes (never identical consecutively!)
    def make_paper_whoosh() -> np.ndarray:
        dur = 0.22
        nw = int(dur * SR)
        tw = np.linspace(0, dur, nw, endpoint=False)
        env = np.sin(np.pi * tw / dur) ** 1.35
        flutter = 0.65 + 0.35 * np.sin(2 * np.pi * 24.0 * tw)
        rustle = butter_filter(rng.normal(0, 1.0, nw), (1500.0, 5600.0), "band") * env * flutter
        sweep = np.sin(2 * np.pi * np.cumsum(260.0 + 340.0 * (tw / dur)) / SR) * env * 0.25
        return rustle * 0.85 + sweep

    def make_cloth_whip() -> np.ndarray:
        dur = 0.20
        nw = int(dur * SR)
        tw = np.linspace(0, dur, nw, endpoint=False)
        env = np.sin(np.pi * tw / dur) ** 1.7
        air = butter_filter(rng.normal(0, 1.0, nw), (420.0, 2600.0), "band") * env
        doppler = np.sin(2 * np.pi * (195.0 - 70.0 * np.cos(np.pi * tw / dur)) * tw) * env * 0.32
        return air * 0.9 + doppler

    def make_crate_thump() -> np.ndarray:
        dur = 0.22
        nw = int(dur * SR)
        tw = np.linspace(0, dur, nw, endpoint=False)
        thump = np.sin(2 * np.pi * np.cumsum(145.0 * np.exp(-20.0 * tw) + 56.0) / SR) * np.exp(-13.0 * tw) * 0.8
        tap = butter_filter(rng.normal(0, 1.0, nw), (320.0, 1650.0), "band") * np.sin(np.pi * tw / dur) ** 2 * 0.72
        return thump + tap

    def make_bass_swipe() -> np.ndarray:
        dur = 0.25
        nw = int(dur * SR)
        tw = np.linspace(0, dur, nw, endpoint=False)
        env = np.sin(np.pi * tw / dur) ** 1.4
        sub = np.sin(2 * np.pi * np.cumsum(52.0 + 95.0 * np.sin(np.pi * tw / dur)) / SR) * env * 0.72
        silk = butter_filter(rng.normal(0, 1.0, nw), (600.0, 3200.0), "band") * env * 0.55
        return sub + silk

    def make_scale_whip() -> np.ndarray:
        dur = 0.21
        nw = int(dur * SR)
        tw = np.linspace(0, dur, nw, endpoint=False)
        env = np.sin(np.pi * tw / dur) ** 1.5
        brass = (np.sin(2 * np.pi * 1180.0 * tw) * 0.4 + np.sin(2 * np.pi * 1770.0 * tw) * 0.25) * np.exp(-26.0 * tw)
        whoosh = butter_filter(rng.normal(0, 1.0, nw), (950.0, 4200.0), "band") * env * 0.75
        return brass * 0.65 + whoosh

    whip_plan = [
        (1, "paper", make_paper_whoosh()),
        (2, "cloth", make_cloth_whip()),
        (3, "bass", make_bass_swipe()),
        (5, "crate", make_crate_thump()),
        (6, "cloth", make_cloth_whip()),
        (7, "crate", make_crate_thump()),
        (8, "paper", make_paper_whoosh()),
        (9, "bass", make_bass_swipe()),
        (12, "crate", make_crate_thump()),
        (13, "cloth", make_cloth_whip()),
        (14, "paper", make_paper_whoosh()),
        (15, "scale", make_scale_whip()),
        (16, "cloth", make_cloth_whip()),
        (17, "bass", make_bass_swipe()),
        (18, "scale", make_scale_whip()),
    ]
    for idx, kind, sig_arr in whip_plan:
        t_cut = max(0.0, cuts[idx] - 0.105)
        emit(f"sfx-whip-{idx:02d}", f"sfx_whip_{idx:02d}_{kind}.wav", t_cut, sig_arr, 0.28, 0.01, 0.06)

    # L01 Money-Loss Opener (0.02s): Crisp desk paper slide on CUT MORE! note + golden profit coin shimmer
    n = int(3.0 * SR)
    t = np.linspace(0, 3.0, n, endpoint=False)
    slide_env = np.exp(-((t - 0.14) ** 2) / 0.008)
    paper_slide = butter_filter(rng.normal(0, 1.0, n), (1300, 4800), "band") * slide_env * 0.85
    desk_tap = np.sin(2 * np.pi * 165.0 * t) * np.exp(-((t - 0.22) ** 2) / 0.0012) * 0.45
    # Rising coin shimmer as camera whips toward rising gold PROFIT arrow at 1.95s
    shimmer = np.zeros(n)
    for k, freq in enumerate([1046.5, 1318.5, 1567.98, 2093.0]):
        s = int((1.90 + k * 0.14) * SR)
        m = int(0.32 * SR)
        tt = np.linspace(0, 0.32, m, endpoint=False)
        ch = (np.sin(2 * np.pi * freq * tt) + 0.35 * np.sin(2 * np.pi * freq * 2 * tt)) * np.exp(-12.0 * tt)
        shimmer[s : min(n, s + m)] += ch[: max(0, min(n, s + m) - s)] * 0.55
    emit("sfx-l01-note-profit", "sfx_l01_note_profit.wav", 0.02, add_room_tail(paper_slide + desk_tap + shimmer, 0.24), 0.44, 0.008, 0.16)

    # L02 (4.300s + 0.45s = 4.75s): Wax seal slam onto Berlin
    n = int(0.85 * SR)
    t = np.linspace(0, 0.85, n, endpoint=False)
    thud = np.sin(2 * np.pi * np.cumsum(135.0 * np.exp(-20.0 * t) + 48.0) / SR) * np.exp(-9.0 * t)
    crunch = butter_filter(rng.normal(0, 0.9, n), (450, 2600), "band") * np.exp(-36.0 * t) * 0.65
    emit("sfx-l02-wax-stamp", "sfx_l02_wax_stamp.wav", cuts[1] + 0.45, add_room_tail(thud + crunch, 0.28), 0.48, 0.01, 0.14)

    # L03 (7.367s + 1.85s = 9.22s): Heavy oak lab door slam
    n = int(0.95 * SR)
    t = np.linspace(0, 0.95, n, endpoint=False)
    door = np.sin(2 * np.pi * np.cumsum(115.0 * np.exp(-16.0 * t) + 42.0) / SR) * np.exp(-7.5 * t) * 0.85
    rattle = butter_filter(rng.normal(0, 0.9, n), (240, 1800), "band") * np.exp(-18.0 * t) * 0.72
    emit("sfx-l03-door-slam", "sfx_l03_door_slam.wav", cuts[2] + 1.85, add_room_tail(door + rattle, 0.32), 0.44, 0.01, 0.18)

    # L04 (11.833s): Sharp brass sting + ledger woodblock slam
    n = int(0.8 * SR)
    t = np.linspace(0, 0.8, n, endpoint=False)
    sting = (np.tanh(2.2 * np.sin(2 * np.pi * 220.0 * t)) + 0.6 * np.tanh(2.0 * np.sin(2 * np.pi * 311.13 * t))) * np.exp(-6.5 * t) * 0.55
    wood = np.sin(2 * np.pi * 620.0 * t) * np.exp(-35.0 * t) * 0.7
    emit("sfx-l04-ledger-sting", "sfx_l04_ledger_sting.wav", cuts[3], add_room_tail(butter_filter(sting, 1800, "low") + wood, 0.25), 0.40, 0.01, 0.14)

    # L05b (16.433s): Shipping stamp + dock cargo clank
    n = int(1.6 * SR)
    t = np.linspace(0, 1.6, n, endpoint=False)
    st = butter_filter(rng.normal(0, 0.9, n), (320, 2200), "band") * np.exp(-28.0 * t) * 0.75
    cl = np.sin(2 * np.pi * 155.0 * t) * np.exp(-14.0 * t) * 0.55
    emit("sfx-l05b-stamp-dock", "sfx_l05b_stamp_dock.wav", cuts[5] + 0.06, add_room_tail(st + cl, 0.22), 0.34, 0.02, 0.18)

    # L07 (20.133s): Sign flip snap + rolling barrel rumble
    n = int(2.6 * SR)
    t = np.linspace(0, 2.6, n, endpoint=False)
    flip = butter_filter(rng.normal(0, 0.9, n), (800, 3200), "band") * np.exp(-38.0 * t) * 0.75
    rumble = butter_filter(rng.normal(0, 0.75, n), (65.0, 260.0), "band") * np.minimum(1.0, np.maximum(0, t - 0.5) / 0.3) * (0.65 + 0.35 * np.sin(2 * np.pi * 4.5 * t))
    emit("sfx-l07-barrel-roll", "sfx_l07_barrel_roll.wav", cuts[7] + 0.1, add_room_tail(flip + rumble * 0.75, 0.2), 0.34, 0.02, 0.2)

    # L09 (28.500s): Dramatic gavel boom + crisp newspaper snap
    n = int(1.25 * SR)
    t = np.linspace(0, 1.25, n, endpoint=False)
    boom = np.sin(2 * np.pi * np.cumsum(92.0 * np.exp(-12.0 * t) + 38.0) / SR) * np.exp(-4.2 * t) * 0.92
    paper = butter_filter(rng.normal(0, 1.0, n), (1200, 5800), "band") * np.exp(-((t - 0.14) ** 2) / 0.002) * 0.85
    emit("sfx-l09-gavel-news", "sfx_l09_gavel_news.wav", cuts[9], add_room_tail(boom + paper, 0.36), 0.50, 0.008, 0.22)

    # L10 (31.333s): Fist slam + cartoon spring shock boing
    n = int(1.15 * SR)
    t = np.linspace(0, 1.15, n, endpoint=False)
    slam = np.sin(2 * np.pi * np.cumsum(130.0 * np.exp(-18.0 * t) + 52.0) / SR) * np.exp(-11.0 * t) * 0.78
    t_sp = np.maximum(0.0, t - 0.22)
    boing_f = 240.0 + 180.0 * np.sin(2 * np.pi * 16.0 * t_sp) * np.exp(-3.5 * t_sp)
    boing = (t >= 0.22) * np.sin(2 * np.pi * np.cumsum(boing_f) / SR) * np.exp(-4.5 * t_sp) * 0.42
    emit("sfx-l10-fist-spring", "sfx_l10_fist_spring.wav", cuts[10] + 0.04, add_room_tail(slam + boing, 0.26), 0.36, 0.01, 0.16)

    # L12 (35.867s): Rimshot + crowbar pry creak right at 0:36 beat drop
    n = int(1.05 * SR)
    t = np.linspace(0, 1.05, n, endpoint=False)
    rim = (np.sin(2 * np.pi * 520.0 * t) * np.exp(-32.0 * t) + butter_filter(rng.normal(0, 1.0, n), (1100, 4800), "band") * np.exp(-42.0 * t)) * 0.85
    creak = butter_filter(np.tanh(2.4 * np.sin(2 * np.pi * np.cumsum(160 + 40 * np.sin(14 * t)) / SR)), (120, 750), "band") * np.exp(-((t - 0.35) ** 2) / 0.04) * 0.55
    emit("sfx-l12-rimshot", "sfx_l12_rimshot.wav", cuts[12], add_room_tail(rim + creak, 0.22), 0.44, 0.01, 0.15)

    # L13 (37.967s): Fast knife scrapes + harbor steamship horn
    n = int(3.4 * SR)
    t = np.linspace(0, 3.4, n, endpoint=False)
    scrape = butter_filter(rng.normal(0, 0.9, n), (1600, 5600), "band") * ((0.5 + 0.5 * np.sin(2 * np.pi * 4.2 * t)) ** 3) * np.exp(-t * 0.58) * 0.65
    horn_env = np.exp(-((t - 2.35) ** 2) / 0.22)
    horn = butter_filter(0.5 * np.tanh(2.2 * np.sin(2 * np.pi * 110.0 * t)) + 0.3 * np.sin(2 * np.pi * 165.0 * t), 520, "low") * horn_env * 0.72
    emit("sfx-l13-scrape-horn", "sfx_l13_scrape_horn.wav", cuts[13] + 0.1, add_room_tail(scrape + horn, 0.28), 0.36, 0.02, 0.22)

    # L14 (43.033s + 2.55s = 45.58s): Crisp cash register CHA-CHING on SELL 27c impact
    n = int(0.85 * SR)
    t = np.linspace(0, 0.85, n, endpoint=False)
    drawer = butter_filter(rng.normal(0, 0.9, n), (900, 3800), "band") * np.exp(-38.0 * t) * 0.6
    t_bell = np.maximum(0.0, t - 0.09)
    bell = (t >= 0.09) * (
        0.55 * np.sin(2 * np.pi * 1760.0 * t_bell)
        + 0.38 * np.sin(2 * np.pi * 2637.0 * t_bell)
        + 0.24 * np.sin(2 * np.pi * 3520.0 * t_bell)
    ) * np.exp(-5.8 * t_bell)
    emit("sfx-l14-chaching", "sfx_l14_chaching.wav", cuts[14] + 2.52, add_room_tail(drawer + bell, 0.3), 0.48, 0.01, 0.14)

    # L15 (46.600s): Cascading gold coin chimes
    n = int(1.9 * SR)
    cascade = np.zeros(n)
    for k, freq in enumerate([1174.66, 1396.91, 1760.0, 2093.0, 2349.32]):
        pos = int((0.10 + k * 0.24) * SR)
        m = int(0.35 * SR)
        tt = np.linspace(0, 0.35, m, endpoint=False)
        ch = (np.sin(2 * np.pi * freq * tt) + 0.35 * np.sin(2 * np.pi * freq * 2 * tt)) * np.exp(-11.0 * tt)
        cascade[pos : min(n, pos + m)] += ch[: max(0, min(n, pos + m) - pos)] * 0.55
    emit("sfx-l15-coins", "sfx_l15_coins.wav", cuts[15] + 0.08, add_room_tail(cascade, 0.32), 0.35, 0.02, 0.16)

    # L16 (49.067s): Crisp arrow whoosh-catch
    n = int(2.2 * SR)
    arr = np.zeros(n)
    for dt in [0.14, 0.64, 1.16]:
        pos = int(dt * SR)
        m = int(0.28 * SR)
        tt = np.linspace(0, 0.28, m, endpoint=False)
        wh = butter_filter(rng.normal(0, 0.9, m), (1100, 4200), "band") * np.sin(np.pi * tt / 0.28)
        snatch = np.sin(2 * np.pi * 240.0 * tt) * np.exp(-32.0 * np.maximum(0, tt - 0.18)) * (tt >= 0.18)
        arr[pos : min(n, pos + m)] += (wh * 0.65 + snatch * 0.7)[: max(0, min(n, pos + m) - pos)]
    emit("sfx-l16-arrows", "sfx_l16_arrows.wav", cuts[16] + 0.05, add_room_tail(arr, 0.24), 0.36, 0.02, 0.16)

    # L17 (52.433s): Triumphant brass hit
    n = int(1.4 * SR)
    t = np.linspace(0, 1.4, n, endpoint=False)
    hit = (
        0.48 * np.tanh(1.9 * np.sin(2 * np.pi * 146.83 * t))
        + 0.36 * np.tanh(1.8 * np.sin(2 * np.pi * 220.0 * t))
        + 0.28 * np.tanh(1.7 * np.sin(2 * np.pi * 293.66 * t))
    ) * np.exp(-2.8 * t)
    emit("sfx-l17-triumph", "sfx_l17_triumph.wav", cuts[17], add_room_tail(butter_filter(hit, 1500, "low"), 0.34), 0.38, 0.01, 0.18)

    # L18 (55.300s): Bright gold coin flick ping
    n = int(0.85 * SR)
    t = np.linspace(0, 0.85, n, endpoint=False)
    ping = (0.65 * np.sin(2 * np.pi * 2637.0 * t) + 0.35 * np.sin(2 * np.pi * 3951.0 * t)) * np.exp(-8.5 * t)
    emit("sfx-l18-coin", "sfx_l18_coin.wav", cuts[18] + 0.45, add_room_tail(ping, 0.28), 0.34, 0.01, 0.12)

    return entries


def build_caption_pages(words: list[dict], max_dur: float) -> list[list[dict]]:
    pages: list[list[dict]] = []
    current: list[dict] = []
    char_count = 0
    trimmed_words = [
        (w, w["word"].strip().replace("“", '"').replace("”", '"').replace("’", "'"))
        for w in words
        if float(w["start"]) < max_dur - 0.01
    ]
    for i, (w, trimmed) in enumerate(trimmed_words):
        clean_len = len(trimmed)
        next_trimmed = trimmed_words[i + 1][1] if i + 1 < len(trimmed_words) else ""
        # Avoid orphaning a sentence-ending unit word like "cents." after "15"
        avoid_orphan_end = (
            len(current) == 2
            and not SENTENCE_END_RE.search(trimmed)
            and bool(SENTENCE_END_RE.search(next_trimmed))
        )
        if len(current) >= 3 or avoid_orphan_end or (len(current) >= 2 and char_count + clean_len > 14):
            pages.append(current)
            current = []
            char_count = 0
        w_copy = dict(w)
        w_copy["word"] = trimmed
        current.append(w_copy)
        char_count += clean_len + 1
        if SENTENCE_END_RE.search(trimmed):
            pages.append(current)
            current = []
            char_count = 0
    if current:
        pages.append(current)
    return pages


def generate_act_captions_html(
    act_num: str | int,
    pages_with_idx: list[tuple[int, list[dict]]],
    act_start: float,
    act_end: float,
    cuts: list[float],
    out_path: Path,
) -> None:
    act_dur = round(act_end - act_start, 4)
    groups_html: list[str] = []
    tween_lines: list[str] = []
    comp_id = f"captions_act_{act_num}"

    for pos, (p_idx, page) in enumerate(pages_with_idx):
        # Frame-accurate word onset + acoustic tail hold on sentence-end pages (fixes cropped "15 CENTS.")
        is_sent_end = bool(SENTENCE_END_RE.search(page[-1]["word"].strip()))
        post_hold = 0.34 if is_sent_end else 0.08
        raw_start = max(act_start, float(page[0]["start"]))
        raw_end = min(act_end - 0.015, float(page[-1]["end"]) + post_hold)
        if pos + 1 < len(pages_with_idx):
            next_start = float(pages_with_idx[pos + 1][1][0]["start"])
            raw_end = min(raw_end, next_start - 0.015)
        for cut in cuts[1:]:
            if float(page[0]["start"]) < cut <= raw_end:
                raw_end = min(raw_end, cut - 0.015)

        p_start = max(0.0, raw_start - act_start)
        p_end = max(p_start + 0.14, raw_end - act_start)
        p_end = min(p_end, act_dur - 0.01)

        exit_dur = min(0.05, (p_end - p_start) * 0.18)
        fade_at = max(p_start + 0.05, p_end - exit_dur - 0.005)

        spans = []
        for w_idx, w in enumerate(page):
            word_txt = html_lib.escape(w["word"].strip().upper())
            span_id = f"cap-w-{p_idx}-{w_idx}"
            spans.append(f'<span id="{span_id}" class="cap-word">{word_txt}</span>')
            ws = max(p_start, float(w["start"]) - act_start)
            extra_hl = 0.28 if (is_sent_end and w_idx == len(page) - 1) else 0.0
            we = min(fade_at - 0.035, float(w["end"]) + extra_hl - act_start)
            if we >= ws + 0.045:
                tween_lines.append(
                    f'tl.to("#{span_id}", {{ color: "#FACC15", scale: 1.07, duration: 0.02, ease: "power2.out" }}, {ws:.3f});'
                )
                tween_lines.append(
                    f'tl.to("#{span_id}", {{ color: "#FFFFFF", scale: 1.0, duration: 0.03 }}, {we:.3f});'
                )

        gid = f"cap-g-{p_idx}"
        groups_html.append(f'    <div id="{gid}" class="cap-group">{"".join(spans)}</div>')
        tween_lines.append(
            f'tl.set("#{gid}", {{ visibility: "visible", opacity: 1 }}, {p_start:.3f});'
        )
        tween_lines.append(
            f'tl.fromTo("#{gid}", {{ opacity: 1, scale: 0.94, y: 4 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.045, ease: "power3.out" }}, {p_start:.3f});'
        )
        tween_lines.append(
            f'tl.to("#{gid}", {{ opacity: 0, duration: {exit_dur:.3f}, ease: "power2.in" }}, {fade_at:.3f});'
        )
        tween_lines.append(
            f'tl.set("#{gid}", {{ opacity: 0, visibility: "hidden" }}, {p_end:.3f});'
        )

    joined_groups = "\n".join(groups_html)
    joined_tweens = "\n    ".join(tween_lines)

    html = f"""<!doctype html>
<html lang="en">
<template>
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; font-family: 'Montserrat', sans-serif; }}
    .cap-scrim {{
      position: absolute; left: 0; right: 0; bottom: 570px; height: 360px;
      background: linear-gradient(180deg, rgba(4, 11, 22, 0.0) 0%, rgba(4, 11, 22, 0.28) 38%, rgba(4, 11, 22, 0.28) 72%, rgba(4, 11, 22, 0.0) 100%);
    }}
    .cap-layer {{ position: absolute; left: 0; right: 0; bottom: 690px; padding: 0 205px 0 165px; overflow: visible; text-align: center; }}
    .cap-group {{
      position: absolute; left: 165px; right: 205px; bottom: 0; visibility: hidden; opacity: 0;
      display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 10px 22px; overflow: visible;
    }}
    .cap-word {{
      display: inline-block; font-size: 48px; font-weight: 900; line-height: 1.15; color: #ffffff;
      -webkit-text-stroke: 8px #000000; paint-order: stroke fill;
      text-shadow: 0 5px 0 #000000, 0 10px 22px rgba(0, 0, 0, 0.92);
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="1080" data-height="1920">
    <div class="cap-scrim" data-layout-ignore></div>
    <div id="captions-layer" class="cap-layer clip" data-start="0" data-duration="{act_dur:.4f}" data-track-index="0">
{joined_groups}
    </div>
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});
    {joined_tweens}
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")


def generate_captions_html(pages: list[list[dict]], cuts: list[float], story_dur: float, out_path: Path) -> None:
    act_bounds = [
        ("1", 0.0, cuts[3]),
        ("2", cuts[3], cuts[9]),
        ("3", cuts[9], cuts[12]),
        ("4a", cuts[12], cuts[15]),
        ("4b", cuts[15], story_dur),
    ]
    for tag, a_start, a_end in act_bounds:
        bucket = [
            (idx, pg)
            for idx, pg in enumerate(pages)
            if a_start - 0.005 <= float(pg[0]["start"]) < (a_end + (0.05 if tag == "4b" else -0.005))
        ]
        act_path = out_path.parent / "ep02_dow_bromine_cartel" / f"ep02_captions_act{tag}.html"
        generate_act_captions_html(tag, bucket, a_start, a_end, cuts, act_path)


def main() -> int:
    scene = json.loads((V1_PUBLIC / "scene.json").read_text(encoding="utf-8"))
    captions = json.loads((V1_PUBLIC / "audio" / "captions.json").read_text(encoding="utf-8"))

    fps = int(scene["fps"])
    story_frames = int(scene["shots"][-1]["endFrame"])
    total_frames = story_frames + THUMB_TAIL_FRAMES
    story_dur = round(story_frames / float(fps), 4)
    total_dur = round(total_frames / float(fps), 4)
    cuts = [round(int(s["startFrame"]) / float(fps), 4) for s in scene["shots"]]

    OUT_AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Convert voice.wav cleanly to exact 48kHz stereo & pad 0.10s thumb tail cleanly (zero clicks!)
    target_samples = int(round(total_dur * SR))
    voice_out = OUT_AUDIO_DIR / "voice.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(V1_PUBLIC / "audio" / "voice.wav"),
            "-af", f"apad=whole_len={target_samples},atrim=end_sample={target_samples}",
            "-ar", str(SR), "-ac", "2", str(voice_out),
        ],
        check=True,
    )

    # 2. Synthesize 4-act dynamic score & sidechain-duck cleanly under voice.wav
    bed_raw = OUT_AUDIO_DIR / "_bed_raw.wav"
    bed_ducked = OUT_AUDIO_DIR / "bed_bgm.wav"
    score = synth_4act_score(total_dur, cuts)
    write_stereo_wav(bed_raw, score, peak_limit=0.80)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(bed_raw), "-i", str(voice_out),
            "-filter_complex",
            (
                f"[0:a]atrim=end_sample={target_samples}[bed];"
                f"[1:a]atrim=end_sample={target_samples}[sc];"
                f"[bed][sc]sidechaincompress=threshold=0.015:ratio=4.5:attack=22:release=180,"
                f"apad=whole_len={target_samples},atrim=end_sample={target_samples},"
                f"afade=t=in:st=0:d=0.03,afade=t=out:st={total_dur - 0.10:.4f}:d=0.10"
            ),
            "-ar", str(SR), "-ac", "2", str(bed_ducked),
        ],
        check=True,
    )
    bed_raw.unlink(missing_ok=True)

    # 3. Synthesize whip + cut-synced procedural SFX & write manifest
    sfx_manifest = build_sfx_library(cuts, total_dur)
    manifest = {
        "episode": EP_SLUG,
        "storyFrames": story_frames,
        "totalFrames": total_frames,
        "storyDur": story_dur,
        "totalDur": total_dur,
        "cuts": cuts,
        "voice": {"src": f"assets/audio/{EP_SLUG}/voice.wav", "duration": total_dur},
        "bed": {"src": f"assets/audio/{EP_SLUG}/bed_bgm.wav", "duration": total_dur},
        "sfx": sfx_manifest,
    }
    (OUT_AUDIO_DIR / "audio_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # 4. Generate strict sentence-boundary & shot-boundary captions cleanly stopping at story_dur!
    pages = build_caption_pages(captions["words"], story_dur)
    for pg in pages:
        joined = " ".join(w["word"].strip() for w in pg)
        if re.search(r"[.!?][\"')\]]*\s+\S+", joined) or len(pg) > 3:
            raise RuntimeError(f"Sentence boundary violation in page: {joined}")
    generate_captions_html(pages, cuts, story_dur, OUT_CAPTIONS_HTML)

    print(
        f"[PREP EP02 V2] storyDur={story_dur:.4f}s ({story_frames}f) + 3f thumb = {total_dur:.4f}s ({total_frames}f), "
        f"captions={len(pages)} pages (0 violations), sfx={len(sfx_manifest)} cues"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
