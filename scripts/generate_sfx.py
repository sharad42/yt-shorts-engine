#!/usr/bin/env python3
"""Procedural cinematic foley & BGM generator using numpy + scipy.signal."""

from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np
from scipy import signal

SAMPLE_RATE = 44100


def write_wav(path: Path, samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> None:
    """Peak-normalize safely and write mono 16-bit PCM WAV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(samples))) if samples.size else 1.0
    if peak > 0.95:
        samples = samples * (0.92 / peak)
    pcm = (np.clip(samples, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def butter_filter(
    data: np.ndarray,
    cutoff: float | tuple[float, float],
    btype: str = "low",
    order: int = 4,
) -> np.ndarray:
    """Apply zero-phase Butterworth filter safely."""
    nyq = 0.5 * SAMPLE_RATE
    if isinstance(cutoff, tuple):
        wn = [max(0.001, min(0.99, c / nyq)) for c in cutoff]
    else:
        wn = max(0.001, min(0.99, cutoff / nyq))
    sos = signal.butter(order, wn, btype=btype, output="sos")
    return signal.sosfilt(sos, data)


def add_room_tail(sig: np.ndarray, wet: float = 0.22) -> np.ndarray:
    """Add short early-reflection hall tail for cinematic depth."""
    delays_ms = [19, 37, 61, 89, 131]
    gains = [0.42, 0.31, 0.22, 0.14, 0.09]
    out = sig.copy()
    for d_ms, g in zip(delays_ms, gains):
        shift = int(SAMPLE_RATE * d_ms / 1000.0)
        if shift < len(sig):
            out[shift:] += sig[:-shift] * (g * wet)
    return out


def make_war_drum_hit(rng: np.random.Generator) -> np.ndarray:
    """Deep 52Hz-95Hz taiko/war drum impact with leather slap & hall tail."""
    dur = 0.95
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)

    # Pitch-dropping sub membrane
    freq = 54.0 + 68.0 * np.exp(-24.0 * t)
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    body = np.sin(phase) * np.exp(-4.8 * t) * np.minimum(1.0, t / 0.004)
    # Warm second harmonic punch
    harmonic = 0.32 * np.sin(phase * 1.98) * np.exp(-8.5 * t)
    # Leather stick transient
    slap_noise = butter_filter(rng.normal(0, 1, n), (350.0, 2400.0), btype="band")
    slap = slap_noise * np.exp(-42.0 * t) * 0.65

    raw = np.tanh((body + harmonic + slap) * 1.35) * 0.85
    return add_room_tail(raw, wet=0.35)


def make_war_drum_loop(rng: np.random.Generator) -> np.ndarray:
    """4.0s driving 120-BPM war drum cadence."""
    dur = 4.0
    n = int(SAMPLE_RATE * dur)
    out = np.zeros(n, dtype=np.float64)
    hit = make_war_drum_hit(rng)
    # Cadence at 0.0, 0.5, 0.75, 1.0, 1.5, 2.0, 2.5, 2.75, 3.0, 3.5s
    beats = [(0.0, 1.0), (0.5, 0.72), (0.75, 0.55), (1.0, 0.95), (1.5, 0.78),
             (2.0, 1.0), (2.5, 0.72), (2.75, 0.55), (3.0, 0.95), (3.5, 0.8)]
    for pos_s, amp in beats:
        start = int(pos_s * SAMPLE_RATE)
        end = min(n, start + len(hit))
        out[start:end] += hit[: end - start] * amp
    return np.tanh(out * 0.95) * 0.85


def make_arrow_volley(rng: np.random.Generator) -> np.ndarray:
    """1.2s dense swarm of 16 staggered whistling/swishing arrows."""
    dur = 1.25
    n = int(SAMPLE_RATE * dur)
    out = np.zeros(n, dtype=np.float64)

    for i in range(16):
        offset_s = rng.uniform(0.0, 0.72)
        arrow_dur = rng.uniform(0.22, 0.36)
        m = int(SAMPLE_RATE * arrow_dur)
        tt = np.linspace(0, arrow_dur, m, endpoint=False)
        env = (np.sin(np.pi * tt / arrow_dur) ** 1.3) * rng.uniform(0.45, 0.95)
        band_lo = rng.uniform(1100, 2200)
        band_hi = band_lo + rng.uniform(1200, 2400)
        swish = butter_filter(rng.normal(0, 1, m), (band_lo, band_hi), btype="band")
        # Subtle Doppler whistle
        w_freq = rng.uniform(1900, 3100) * np.exp(-1.1 * tt)
        whistle = np.sin(2 * np.pi * np.cumsum(w_freq) / SAMPLE_RATE) * 0.08
        chunk = (swish * 0.8 + whistle) * env
        s_idx = int(offset_s * SAMPLE_RATE)
        e_idx = min(n, s_idx + m)
        out[s_idx:e_idx] += chunk[: e_idx - s_idx]

    return add_room_tail(out * 0.75, wet=0.25)


def make_arrow_thunk(rng: np.random.Generator) -> np.ndarray:
    """0.55s cluster of crisp wooden & straw arrow impacts."""
    dur = 0.55
    n = int(SAMPLE_RATE * dur)
    out = np.zeros(n, dtype=np.float64)

    for offset_s, pitch in [(0.0, 195.0), (0.09, 225.0), (0.21, 175.0), (0.34, 210.0)]:
        m = int(SAMPLE_RATE * 0.14)
        tt = np.linspace(0, 0.14, m, endpoint=False)
        freq = pitch * np.exp(-18.0 * tt) + 65.0
        thud = np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * np.exp(-26.0 * tt)
        crunch = butter_filter(rng.normal(0, 1, m), (800, 3500), btype="band") * np.exp(-45.0 * tt) * 0.5
        s_idx = int(offset_s * SAMPLE_RATE)
        e_idx = min(n, s_idx + m)
        out[s_idx:e_idx] += (thud + crunch)[: e_idx - s_idx]

    return add_room_tail(out * 0.8, wet=0.18)


def make_bow_draw(rng: np.random.Generator) -> np.ndarray:
    """0.65s wooden bow creak + taut string tension."""
    dur = 0.65
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # Wood creak pulses + rising string tension
    creak_mod = 0.5 + 0.5 * np.sin(2 * np.pi * 19.0 * t)
    creak_noise = butter_filter(rng.normal(0, 1, n), (320, 980), btype="band") * creak_mod
    string_freq = 220.0 + 180.0 * (t / dur)
    string_sig = np.sin(2 * np.pi * np.cumsum(string_freq) / SAMPLE_RATE) * 0.18
    env = np.sin(np.pi * t / dur) ** 0.8
    return (creak_noise * 0.9 + string_sig) * env * 0.7


def make_river_fog_ambience(rng: np.random.Generator) -> np.ndarray:
    """6.0s seamless low-pass wind + gentle river water lapping."""
    dur = 6.0
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    wind = butter_filter(rng.normal(0, 1, n), 420.0, btype="low", order=3)
    swell = 0.65 + 0.35 * np.sin(2 * np.pi * (1.0 / dur) * t)
    lap_noise = butter_filter(rng.normal(0, 1, n), (240.0, 950.0), btype="band", order=2)
    lap_env = 0.4 + 0.6 * (0.5 + 0.5 * np.sin(2 * np.pi * (3.0 / dur) * t)) ** 2
    raw = (wind * swell * 0.65 + lap_noise * lap_env * 0.25) * 0.55
    # Cross-fade boundary for click-free looping
    fade_len = int(SAMPLE_RATE * 0.25)
    w = np.linspace(0, 1, fade_len)
    raw[:fade_len] = raw[:fade_len] * w + raw[-fade_len:] * (1 - w)
    return raw


def make_crowd_panic(rng: np.random.Generator) -> np.ndarray:
    """1.2s layered battlefield alarm shout/murmur + tense brass swell."""
    dur = 1.2
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    murmur = butter_filter(rng.normal(0, 1, n), (300, 1600), btype="band")
    # Modulate like excited voices
    mod = 0.6 + 0.4 * np.sin(2 * np.pi * 7.5 * t) * np.cos(2 * np.pi * 4.2 * t)
    # Brassy alarm chord (D3 + Eb3 tension)
    brass = (
        0.35 * np.tanh(2.2 * np.sin(2 * np.pi * 146.83 * t))
        + 0.28 * np.tanh(2.2 * np.sin(2 * np.pi * 155.56 * t))
    )
    brass = butter_filter(brass, 950.0, btype="low")
    env = np.minimum(1.0, t / 0.08) * np.exp(-1.5 * t)
    return add_room_tail((murmur * mod * 0.5 + brass * 0.65) * env, wet=0.35)


def make_victory_horn() -> np.ndarray:
    """1.6s epic warm brass fifth/octave war horn chord."""
    dur = 1.6
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # D3, A3, D4
    freqs = [146.83, 220.0, 293.66]
    sig = np.zeros(n, dtype=np.float64)
    for idx, f in enumerate(freqs):
        vib = 1.0 + 0.004 * np.sin(2 * np.pi * 5.2 * t + idx)
        saw_ish = np.tanh(2.8 * np.sin(2 * np.pi * f * vib * t))
        sig += saw_ish * (0.45 / (1 + 0.35 * idx))
    sig = butter_filter(sig, 1250.0, btype="low", order=3)
    env = np.minimum(1.0, t / 0.14) * np.minimum(1.0, (dur - t) / 0.35)
    return add_room_tail(sig * env * 0.72, wet=0.45)


def make_cinematic_tension_bgm(rng: np.random.Generator) -> np.ndarray:
    """10.0s seamless brooding cinematic score (minor drone + sub pulse + high pad)."""
    dur = 10.0
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)

    # Integer-cycle frequencies for seamless 10s loop
    bass_f = round(55.0 * dur) / dur  # A1
    fifth_f = round(82.41 * dur) / dur  # E2
    minor_f = round(261.63 * dur) / dur  # C4
    high_f = round(329.63 * dur) / dur  # E4

    pulse = 0.65 + 0.35 * (0.5 + 0.5 * np.sin(2 * np.pi * (20.0 / dur) * t)) ** 2
    sub = np.tanh(1.8 * np.sin(2 * np.pi * bass_f * t)) * 0.5 * pulse
    drone = np.sin(2 * np.pi * fifth_f * t) * 0.32
    pad = (
        np.sin(2 * np.pi * minor_f * t) * 0.16
        + np.sin(2 * np.pi * high_f * t) * 0.12
    ) * (0.7 + 0.3 * np.sin(2 * np.pi * (2.0 / dur) * t))

    air = butter_filter(rng.normal(0, 0.06, n), 550.0, btype="low")
    mix = butter_filter(sub + drone + pad + air, 1600.0, btype="low")
    return mix * 0.6


def make_whoosh(rng: np.random.Generator) -> np.ndarray:
    dur = 0.42
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    env = np.sin(np.pi * t / dur) ** 1.4
    noise = butter_filter(rng.normal(0, 1, n), (280.0, 1800.0), btype="band")
    return add_room_tail(noise * env * 0.75, wet=0.2)


def make_pop() -> np.ndarray:
    dur = 0.14
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    freq = 640.0 * np.exp(-15.0 * t) + 160.0
    env = np.exp(-24.0 * t) * np.minimum(1.0, t / 0.004)
    return np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * env * 0.75


def make_ding() -> np.ndarray:
    dur = 0.65
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    env = np.exp(-5.5 * t) * np.minimum(1.0, t / 0.005)
    sig = (
        0.55 * np.sin(2 * np.pi * 880.0 * t)
        + 0.32 * np.sin(2 * np.pi * 1318.5 * t)
        + 0.18 * np.sin(2 * np.pi * 1760.0 * t)
    )
    return add_room_tail(sig * env * 0.65, wet=0.35)


def make_stamp(rng: np.random.Generator) -> np.ndarray:
    return make_war_drum_hit(rng)[: int(SAMPLE_RATE * 0.35)]


def make_riser(rng: np.random.Generator) -> np.ndarray:
    dur = 1.1
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    p = t / dur
    freq = 95.0 * (2.0 ** (p * 2.4))
    tone = np.tanh(1.6 * np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE)) * 0.45
    air = butter_filter(rng.normal(0, 0.45, n), (400, 2600), btype="band")
    env = (p ** 1.9) * np.minimum(1.0, (dur - t) / 0.05)
    return add_room_tail(butter_filter((tone + air) * env, 2200.0, btype="low"), wet=0.3)


def make_ambient_tension(rng: np.random.Generator) -> np.ndarray:
    return make_cinematic_tension_bgm(rng)


def make_upbeat_lofi() -> np.ndarray:
    dur = 10.0
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    freqs = [130.8, 164.8, 196.0, 246.9]
    sig = np.zeros(n, dtype=np.float64)
    pulse = 0.78 + 0.22 * np.sin(2 * np.pi * (20.0 / dur) * t)
    for idx, f in enumerate(freqs):
        exact_f = round(f * dur) / dur
        sig += np.sin(2 * np.pi * exact_f * t) * (0.35 / (1 + 0.3 * idx))
    return butter_filter(sig * pulse * 0.55, 1400.0, btype="low")


def make_foghorn_drone(rng: np.random.Generator) -> np.ndarray:
    """2.8s low oceanic sub-bass drone with distant hollow ship foghorn."""
    dur = 2.8
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    sub = np.tanh(1.5 * np.sin(2 * np.pi * 52.0 * t)) * 0.45
    horn_env = np.exp(-((t - 1.15) ** 2) / 0.28)
    horn = (
        0.55 * np.tanh(2.4 * np.sin(2 * np.pi * 116.54 * t))
        + 0.35 * np.tanh(2.0 * np.sin(2 * np.pi * 174.61 * t))
    )
    horn = butter_filter(horn, 480.0, btype="low") * horn_env
    sea_air = butter_filter(rng.normal(0, 0.25, n), 340.0, btype="low")
    env = np.minimum(1.0, t / 0.15) * np.minimum(1.0, (dur - t) / 0.35)
    return add_room_tail((sub + horn + sea_air) * env * 0.75, wet=0.45)


def make_propeller_hum(rng: np.random.Generator) -> np.ndarray:
    """2.6s heavy aircraft propeller hum with cyclic blade pulse."""
    dur = 2.6
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    blade_mod = 0.65 + 0.35 * np.sin(2 * np.pi * 16.0 * t)
    eng = (
        0.55 * np.tanh(2.2 * np.sin(2 * np.pi * 68.0 * t))
        + 0.3 * np.sin(2 * np.pi * 136.0 * t)
        + 0.18 * np.sin(2 * np.pi * 204.0 * t)
    )
    wind = butter_filter(rng.normal(0, 0.45, n), (180.0, 900.0), btype="band")
    env = np.minimum(1.0, t / 0.12) * np.minimum(1.0, (dur - t) / 0.35)
    return butter_filter((eng * blade_mod + wind) * env * 0.65, 1100.0, btype="low")


def make_sonar_ping() -> np.ndarray:
    """1.6s sweeping naval sonar ping with echoing decay."""
    dur = 1.6
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    ping = np.sin(2 * np.pi * 1120.0 * t) + 0.25 * np.sin(2 * np.pi * 2240.0 * t)
    env = np.minimum(1.0, t / 0.008) * np.exp(-3.2 * t)
    return add_room_tail(ping * env * 0.65, wet=0.5)


def make_hull_creak_wind(rng: np.random.Generator) -> np.ndarray:
    """2.7s groaning steel hull creak and brisk ocean wind."""
    dur = 2.7
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    wind = butter_filter(rng.normal(0, 0.6, n), (240.0, 1450.0), btype="band")
    wind_swell = 0.55 + 0.45 * np.sin(2 * np.pi * 0.7 * t)
    creak_freq = 145.0 + 35.0 * np.sin(2 * np.pi * 1.9 * t)
    creak = butter_filter(
        np.tanh(2.5 * np.sin(2 * np.pi * np.cumsum(creak_freq) / SAMPLE_RATE)),
        (110.0, 620.0),
        btype="band",
    ) * np.exp(-((t - 1.1) ** 2) / 0.18)
    env = np.minimum(1.0, t / 0.1) * np.minimum(1.0, (dur - t) / 0.3)
    return add_room_tail((wind * wind_swell * 0.6 + creak * 0.7) * env, wet=0.3)


def make_map_slap(rng: np.random.Generator) -> np.ndarray:
    """0.55s sharp palm/finger slap onto a wooden chart table."""
    dur = 0.55
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    thump = np.sin(2 * np.pi * np.cumsum(140.0 * np.exp(-20.0 * t) + 65.0) / SAMPLE_RATE) * np.exp(-24.0 * t)
    paper_snap = butter_filter(rng.normal(0, 1.0, n), (700.0, 3800.0), btype="band") * np.exp(-52.0 * t)
    return add_room_tail((thump * 0.75 + paper_snap * 0.85) * 0.85, wet=0.22)


def make_anchor_splash(rng: np.random.Generator) -> np.ndarray:
    """1.9s iron anchor chain clank followed by deep ocean plunge splash."""
    dur = 1.9
    n = int(SAMPLE_RATE * dur)
    out = np.zeros(n, dtype=np.float64)
    # Chain clanks from 0.05s to 0.55s
    for k in range(5):
        pos = int((0.05 + k * 0.11) * SAMPLE_RATE)
        m = int(0.09 * SAMPLE_RATE)
        tt = np.linspace(0, 0.09, m, endpoint=False)
        clink = (
            np.sin(2 * np.pi * (860 + k * 55) * tt) * 0.5
            + np.sin(2 * np.pi * (1420 + k * 70) * tt) * 0.35
        ) * np.exp(-38.0 * tt)
        end = min(n, pos + m)
        out[pos:end] += clink[: end - pos] * 0.6
    # Heavy water splash at 0.62s
    sp_start = int(0.62 * SAMPLE_RATE)
    sp_len = n - sp_start
    tt = np.linspace(0, sp_len / SAMPLE_RATE, sp_len, endpoint=False)
    sub_plunge = np.sin(2 * np.pi * np.cumsum(160.0 * np.exp(-12.0 * tt) + 45.0) / SAMPLE_RATE) * np.exp(-8.0 * tt)
    foam = butter_filter(rng.normal(0, 1.0, sp_len), (320.0, 2600.0), btype="band") * np.exp(-3.2 * tt)
    out[sp_start:] += (sub_plunge * 0.65 + foam * 0.85)
    return add_room_tail(out * 0.78, wet=0.25)


def make_axe_chop(rng: np.random.Generator) -> np.ndarray:
    """2.3s rhythmic trio of sharp wooden axe-chopping thuds."""
    dur = 2.3
    n = int(SAMPLE_RATE * dur)
    out = np.zeros(n, dtype=np.float64)
    for offset, pitch in [(0.15, 220.0), (0.85, 205.0), (1.55, 235.0)]:
        m = int(0.28 * SAMPLE_RATE)
        tt = np.linspace(0, 0.28, m, endpoint=False)
        freq = pitch * np.exp(-26.0 * tt) + 75.0
        wood_thud = np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * np.exp(-22.0 * tt)
        crack = butter_filter(rng.normal(0, 1.0, m), (900.0, 4200.0), btype="band") * np.exp(-48.0 * tt)
        s = int(offset * SAMPLE_RATE)
        e = min(n, s + m)
        out[s:e] += (wood_thud * 0.85 + crack * 0.75)[: e - s]
    return add_room_tail(out * 0.8, wet=0.22)


def make_foliage_rustle_snap(rng: np.random.Generator) -> np.ndarray:
    """2.4s rustling palm branches, snapping twigs, and taut rope creaks."""
    dur = 2.4
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    rustle = butter_filter(rng.normal(0, 0.8, n), (1200.0, 4800.0), btype="band")
    rustle *= 0.45 + 0.55 * (0.5 + 0.5 * np.sin(2 * np.pi * 3.8 * t))
    out = rustle * 0.55
    for offset in [0.35, 1.05, 1.75]:
        m = int(0.08 * SAMPLE_RATE)
        tt = np.linspace(0, 0.08, m, endpoint=False)
        snap = butter_filter(rng.normal(0, 1.0, m), (1400.0, 5200.0), btype="band") * np.exp(-62.0 * tt)
        s = int(offset * SAMPLE_RATE)
        e = min(n, s + m)
        out[s:e] += snap[: e - s] * 0.9
    env = np.minimum(1.0, t / 0.08) * np.minimum(1.0, (dur - t) / 0.25)
    return add_room_tail(out * env * 0.8, wet=0.18)


def make_wet_brush_slosh(rng: np.random.Generator) -> np.ndarray:
    """2.5s wet paint brush strokes over steel hull + gentle ocean sloshing."""
    dur = 2.5
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    brush_env = np.maximum(0.0, np.sin(2 * np.pi * 1.45 * t)) ** 1.4
    brush = butter_filter(rng.normal(0, 0.9, n), (800.0, 3200.0), btype="band") * brush_env
    slosh_env = 0.4 + 0.6 * (0.5 + 0.5 * np.cos(2 * np.pi * 0.9 * t))
    slosh = butter_filter(rng.normal(0, 0.65, n), (220.0, 880.0), btype="band") * slosh_env
    env = np.minimum(1.0, t / 0.08) * np.minimum(1.0, (dur - t) / 0.25)
    return add_room_tail((brush * 0.65 + slosh * 0.5) * env * 0.8, wet=0.2)


def make_plane_flyby_doppler(rng: np.random.Generator) -> np.ndarray:
    """2.6s dramatic twin-engine scout plane flyby roar with Doppler pitch drop."""
    dur = 2.6
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # Doppler curve centered around t=1.15s
    doppler = 1.28 - 0.52 * (1.0 / (1.0 + np.exp(-4.5 * (t - 1.15))))
    f1 = 88.0 * doppler
    phase = 2 * np.pi * np.cumsum(f1) / SAMPLE_RATE
    roar = (
        0.55 * np.tanh(2.5 * np.sin(phase))
        + 0.35 * np.sin(phase * 2.0)
        + 0.22 * np.sin(phase * 3.0)
    )
    jet_air = butter_filter(rng.normal(0, 0.7, n), (240.0, 2200.0), btype="band")
    fly_env = np.exp(-((t - 1.15) ** 2) / 0.38)
    edge = np.minimum(1.0, t / 0.1) * np.minimum(1.0, (dur - t) / 0.25)
    return add_room_tail((roar * 0.75 + jet_air * 0.55) * fly_env * edge * 0.9, wet=0.28)


def make_engine_wind_down(rng: np.random.Generator) -> np.ndarray:
    """1.8s marine diesel engine decelerating to dead silence."""
    dur = 1.8
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    p = t / dur
    # Frequency drops smoothly from 75Hz down to 14Hz
    freq = 75.0 * ((1.0 - p * 0.82) ** 1.3)
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    chug = np.tanh(2.2 * np.sin(phase)) * (1.0 - p * 0.92)
    hiss = butter_filter(rng.normal(0, 0.35, n), (350.0, 1500.0), btype="band") * np.exp(-2.8 * t)
    env = np.minimum(1.0, t / 0.05) * np.minimum(1.0, (dur - t) / 0.22)
    return add_room_tail(butter_filter((chug * 0.75 + hiss) * env, 950.0, btype="low"), wet=0.22)


def make_heartbeat() -> np.ndarray:
    """2.2s tense slow double-thump heartbeat in silence."""
    dur = 2.2
    n = int(SAMPLE_RATE * dur)
    out = np.zeros(n, dtype=np.float64)
    for beat_t in [0.25, 0.52, 1.25, 1.52]:
        m = int(0.18 * SAMPLE_RATE)
        tt = np.linspace(0, 0.18, m, endpoint=False)
        freq = 64.0 * np.exp(-14.0 * tt) + 34.0
        thump = np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * np.exp(-16.0 * tt) * np.minimum(1.0, tt / 0.008)
        s = int(beat_t * SAMPLE_RATE)
        e = min(n, s + m)
        amp = 1.0 if int(beat_t * 10) in (2, 12) else 0.72
        out[s:e] += thump[: e - s] * amp
    return butter_filter(out * 0.9, 240.0, btype="low")


def make_cockpit_hum_static(rng: np.random.Generator) -> np.ndarray:
    """2.5s muffled cockpit engine drone + fading radio static."""
    dur = 2.5
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    hum = butter_filter(np.tanh(1.8 * np.sin(2 * np.pi * 76.0 * t)) + 0.4 * np.sin(2 * np.pi * 152.0 * t), 420.0, btype="low")
    static = butter_filter(rng.normal(0, 0.5, n), (1200.0, 3800.0), btype="band") * np.exp(-1.1 * t)
    env = np.minimum(1.0, t / 0.1) * np.minimum(1.0, (dur - t) / 0.35)
    return (hum * 0.55 + static * 0.4) * env * 0.72


def make_diesel_wake(rng: np.random.Generator) -> np.ndarray:
    """2.7s steady marine diesel thrum + rushing foaming ocean wake."""
    dur = 2.7
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    thrum = butter_filter(
        np.tanh(2.0 * np.sin(2 * np.pi * 56.0 * t)) * (0.75 + 0.25 * np.sin(2 * np.pi * 11.0 * t)),
        320.0,
        btype="low",
    )
    wake = butter_filter(rng.normal(0, 0.75, n), (320.0, 2100.0), btype="band")
    wake_swell = 0.7 + 0.3 * np.sin(2 * np.pi * 1.2 * t)
    env = np.minimum(1.0, t / 0.1) * np.minimum(1.0, (dur - t) / 0.3)
    return add_room_tail((thrum * 0.65 + wake * wake_swell * 0.55) * env * 0.75, wet=0.22)


def make_harbor_bell_cheer(rng: np.random.Generator) -> np.ndarray:
    """2.7s bright harbor brass bell clang + warm crowd cheer."""
    dur = 2.7
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    out = np.zeros(n, dtype=np.float64)
    # Harbor bell double clang
    for b_t in [0.1, 0.52]:
        m = int(1.3 * SAMPLE_RATE)
        tt = np.linspace(0, 1.3, m, endpoint=False)
        bell = (
            0.55 * np.sin(2 * np.pi * 784.0 * tt)
            + 0.32 * np.sin(2 * np.pi * 1568.0 * tt)
            + 0.18 * np.sin(2 * np.pi * 2340.0 * tt)
        ) * np.exp(-3.6 * tt) * np.minimum(1.0, tt / 0.004)
        s = int(b_t * SAMPLE_RATE)
        e = min(n, s + m)
        out[s:e] += bell[: e - s] * 0.6
    # Distant dockworker cheers (filtered formant-modulated noise)
    cheer_noise = butter_filter(rng.normal(0, 0.8, n), (420.0, 2200.0), btype="band")
    cheer_env = np.minimum(1.0, np.maximum(0.0, t - 0.35) / 0.35) * np.minimum(1.0, (dur - t) / 0.4)
    out += cheer_noise * cheer_env * 0.55
    return add_room_tail(out * 0.8, wet=0.35)


def make_naval_suspense_bgm(rng: np.random.Generator) -> np.ndarray:
    """12.0s seamless oceanic suspense score (D1 sub drone + rhythmic sonar pulse + minor pad)."""
    dur = 12.0
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    d1 = round(36.71 * dur) / dur
    a1 = round(55.0 * dur) / dur
    d3 = round(146.83 * dur) / dur
    f3 = round(174.61 * dur) / dur
    pulse = 0.62 + 0.38 * (0.5 + 0.5 * np.sin(2 * np.pi * (24.0 / dur) * t)) ** 2
    sub = np.tanh(1.6 * np.sin(2 * np.pi * d1 * t)) * 0.52 * pulse
    drone = np.sin(2 * np.pi * a1 * t) * 0.28
    pad = (np.sin(2 * np.pi * d3 * t) * 0.16 + np.sin(2 * np.pi * f3 * t) * 0.12) * (
        0.68 + 0.32 * np.sin(2 * np.pi * (2.0 / dur) * t)
    )
    ocean = butter_filter(rng.normal(0, 0.06, n), 420.0, btype="low")
    return butter_filter(sub + drone + pad + ocean, 1400.0, btype="low") * 0.62


def make_ocean_tension_bed(rng: np.random.Generator) -> np.ndarray:
    """12.0s continuous low-pass oceanic swell + soft atmospheric hull tension bed."""
    dur = 12.0
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    surf = butter_filter(rng.normal(0, 0.7, n), (90.0, 480.0), btype="band", order=3)
    swell = 0.62 + 0.38 * np.sin(2 * np.pi * (3.0 / dur) * t)
    hull_hum = np.sin(2 * np.pi * (round(58.0 * dur) / dur) * t) * 0.22
    air = butter_filter(rng.normal(0, 0.32, n), 280.0, btype="low", order=2)
    raw = (surf * swell * 0.58 + hull_hum + air * 0.4) * 0.52
    fade_len = int(SAMPLE_RATE * 0.35)
    w = np.linspace(0, 1, fade_len)
    raw[:fade_len] = raw[:fade_len] * w + raw[-fade_len:] * (1.0 - w)
    return raw


def make_teaser_snap_riser(rng: np.random.Generator) -> np.ndarray:
    """0.38s punchy upward whoosh-riser + crisp snap bridging the 0.3s teaser flash into Shot 1."""
    dur = 0.38
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # Upward airy whoosh sweep peaking at t=0.27s (frame 8)
    rise_p = np.clip(t / 0.27, 0.0, 1.0)
    air = butter_filter(rng.normal(0, 1.0, n), (350.0, 2200.0), btype="band")
    whoosh_env = (rise_p ** 1.6) * np.exp(-np.maximum(0.0, t - 0.27) * 26.0)
    # Soft pitch-rising harmonic shimmer
    freq = 160.0 * (2.0 ** (rise_p * 1.4))
    shimmer = np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * whoosh_env * 0.22
    # Crisp soft snap/impact right at t=0.27s
    snap_t = np.maximum(0.0, t - 0.265)
    snap_gate = (t >= 0.265).astype(np.float64)
    snap_thud = (
        np.sin(2 * np.pi * np.cumsum(110.0 * np.exp(-22.0 * snap_t) + 52.0) / SAMPLE_RATE)
        * np.exp(-24.0 * snap_t)
        * snap_gate
    )
    snap_click = butter_filter(rng.normal(0, 0.8, n), (900.0, 3200.0), btype="band") * np.exp(-55.0 * snap_t) * snap_gate
    edge = np.minimum(1.0, t / 0.015) * np.minimum(1.0, (dur - t) / 0.03)
    return add_room_tail((air * whoosh_env * 0.62 + shimmer + snap_thud * 0.48 + snap_click * 0.45) * edge * 0.82, wet=0.22)


def generate_all(out_dir: Path, preserve_custom: bool = False) -> None:
    rng = np.random.default_rng(42)
    assets = {
        "war_drum_hit.wav": make_war_drum_hit(rng),
        "war_drum_loop.wav": make_war_drum_loop(rng),
        "arrow_volley.wav": make_arrow_volley(rng),
        "arrow_thunk.wav": make_arrow_thunk(rng),
        "bow_draw.wav": make_bow_draw(rng),
        "river_fog_ambience.wav": make_river_fog_ambience(rng),
        "crowd_panic.wav": make_crowd_panic(rng),
        "victory_horn.wav": make_victory_horn(),
        "cinematic_tension_bgm.wav": make_cinematic_tension_bgm(rng),
        "whoosh.wav": make_whoosh(rng),
        "pop.wav": make_pop(),
        "ding.wav": make_ding(),
        "stamp.wav": make_stamp(rng),
        "riser.wav": make_riser(rng),
        "ambient_tension.wav": make_ambient_tension(rng),
        "upbeat_lofi.wav": make_upbeat_lofi(),
        "foghorn_drone.wav": make_foghorn_drone(rng),
        "propeller_hum.wav": make_propeller_hum(rng),
        "sonar_ping.wav": make_sonar_ping(),
        "hull_creak_wind.wav": make_hull_creak_wind(rng),
        "map_slap.wav": make_map_slap(rng),
        "anchor_splash.wav": make_anchor_splash(rng),
        "axe_chop.wav": make_axe_chop(rng),
        "foliage_rustle_snap.wav": make_foliage_rustle_snap(rng),
        "wet_brush_slosh.wav": make_wet_brush_slosh(rng),
        "plane_flyby_doppler.wav": make_plane_flyby_doppler(rng),
        "engine_wind_down.wav": make_engine_wind_down(rng),
        "heartbeat.wav": make_heartbeat(),
        "cockpit_hum_static.wav": make_cockpit_hum_static(rng),
        "diesel_wake.wav": make_diesel_wake(rng),
        "harbor_bell_cheer.wav": make_harbor_bell_cheer(rng),
        "naval_suspense_bgm.wav": make_naval_suspense_bgm(rng),
        "ocean_tension_bed.wav": make_ocean_tension_bed(rng),
        "teaser_snap_riser.wav": make_teaser_snap_riser(rng),
    }
    for name, samples in assets.items():
        target = out_dir / name
        mp3_override = target.with_suffix(".mp3")
        if preserve_custom and (target.exists() or mp3_override.exists()):
            print(f"[SFX] Preserving existing custom file for {name}")
            continue
        write_wav(target, samples)
        print(f"[SFX] Wrote {target} ({len(samples) / SAMPLE_RATE:.2f}s)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate procedural cinematic foley & BGM WAV files.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("video-engine/public/sfx"),
        help="Destination directory for WAV files.",
    )
    parser.add_argument(
        "--preserve-custom",
        action="store_true",
        help="Do not overwrite existing WAV/MP3 files in out-dir.",
    )
    args = parser.parse_args()
    generate_all(args.out_dir, preserve_custom=args.preserve_custom)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
