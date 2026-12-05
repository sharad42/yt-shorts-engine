"""Procedural 4-act tension/dropout/payoff score engine, anti-repeat SFX picker, and -14 LUFS linear master."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Iterable

import numpy as np
from scipy import signal

SR = 48000


def butter_filter(data: np.ndarray, cutoff: float | tuple[float, float], btype: str = "low", order: int = 4) -> np.ndarray:
    nyq = 0.5 * SR
    if isinstance(cutoff, tuple):
        wn = [max(0.0005, min(0.99, c / nyq)) for c in cutoff]
    else:
        wn = max(0.0005, min(0.99, cutoff / nyq))
    sos = signal.butter(order, wn, btype=btype, output="sos")
    return signal.sosfilt(sos, data)


def add_room_tail(sig: np.ndarray, wet: float = 0.20) -> np.ndarray:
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
    stereo = np.stack([arr, arr], axis=1) if arr.ndim == 1 else arr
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


def _place(buf: np.ndarray, sig: np.ndarray, start_s: float, gain: float = 1.0) -> None:
    i0 = int(round(start_s * SR))
    if i0 >= len(buf):
        return
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    n = min(len(sig), len(buf) - i0)
    if n > 0:
        buf[i0 : i0 + n] += sig[:n] * gain


def _synth_pluck(freq: float, dur: float, bright: float = 1.0) -> np.ndarray:
    n = max(1, int(SR * dur))
    t = np.linspace(0, dur, n, endpoint=False)
    att = np.minimum(1.0, t / 0.005)
    dec = np.exp(-t * (5.2 if freq < 140 else 8.4))
    sig = (
        0.72 * np.sin(2 * np.pi * freq * t)
        + 0.28 * bright * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 14.0)
        + 0.12 * bright * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 22.0)
    )
    return butter_filter(sig * att * dec, min(3200.0, freq * 6.5), btype="low", order=3)


def _synth_tick(rng: np.random.Generator, accent: bool = False) -> np.ndarray:
    dur = 0.08
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    click = np.sin(2 * np.pi * (2350.0 if accent else 1720.0) * t) * np.exp(-t * 65.0)
    wood = butter_filter(rng.normal(0, 0.8, n), (1200.0, 4500.0), btype="band") * np.exp(-t * 78.0)
    return (click * 0.52 + wood * 0.52) * (1.0 if accent else 0.72)


def synthesize_4act_score(
    total_dur: float,
    out_wav: Path,
    act1_end: float | None = None,
    dropout_start: float | None = None,
    dropout_end: float | None = None,
    act4_drop: float | None = None,
    bpm: float = 118.0,
    seed: int = 11,
) -> dict:
    """Generate 4-act tension -> escalation -> full music dropout -> payoff BGM bed.

    When total_dur >= 12s and act timings are omitted, sensible proportional defaults are used.
    When explicit dropout_start < dropout_end is given, music drops completely to <= -50 dBFS room silence.
    """
    rng = np.random.default_rng(seed)
    n_total = max(1, int(round(total_dur * SR)))
    out = np.zeros(n_total, dtype=np.float64)

    q = 60.0 / bpm
    eighth = q * 0.5

    if act1_end is None:
        act1_end = min(total_dur * 0.30, 11.5)
    if dropout_start is None and total_dur >= 12.0:
        dropout_start = total_dur * 0.52
        dropout_end = min(total_dur - 1.5, dropout_start + 1.45)
    if act4_drop is None:
        act4_drop = (dropout_end + 0.12) if dropout_end is not None else min(total_dur * 0.58, total_dur)

    # Act 1: Hook & Intrigue pulse (D minor motif)
    n1 = max(1, int(min(act1_end, total_dur) * SR))
    t1 = np.linspace(0, n1 / SR, n1, endpoint=False)
    pad1 = (
        0.42 * np.sin(2 * np.pi * 73.42 * t1)
        + 0.25 * np.sin(2 * np.pi * 110.0 * t1)
        + 0.14 * np.sin(2 * np.pi * 146.83 * t1)
    )
    env1 = np.minimum(1.0, t1 / 0.12) * np.minimum(1.0, np.maximum(0.0, (n1 / SR - t1) / 0.08))
    _place(out, butter_filter(pad1 * env1, 520.0, "low"), 0.0, 0.44)

    bass1 = [73.42, 73.42, 87.31, 82.41, 73.42, 73.42, 98.0, 82.41]
    t = 0.0
    step = 0
    while t < min(act1_end, total_dur) - 0.06:
        _place(out, _synth_pluck(bass1[step % len(bass1)], 0.32, 0.85), t, 0.52)
        if step % 2 == 1:
            _place(out, _synth_tick(rng, accent=(step % 4 == 3)), t, 0.30)
        step += 1
        t += eighth

    # Act 2: Escalation pulse up to dropout_start (or act4_drop)
    a2_end = dropout_start if dropout_start is not None else min(act4_drop, total_dur)
    if a2_end > act1_end + 0.25:
        t = act1_end
        tick_idx = 0
        while t < a2_end - 0.06:
            dt = q * 0.5
            if tick_idx % 2 == 0:
                bf = 73.42 if (tick_idx // 2) % 2 == 0 else 58.27
                _place(out, _synth_pluck(bf, 0.34, 0.8), t, 0.48)
            _place(out, _synth_tick(rng, accent=(tick_idx % 2 == 0)), t, 0.34)
            tick_idx += 1
            t += dt

    # Act 3: Full music dropout (1.2-1.6s dramatic total silence on bed track)
    if dropout_start is not None and dropout_end is not None and dropout_end > dropout_start:
        i0 = max(0, int(round(dropout_start * SR)))
        i1 = min(n_total, int(round(dropout_end * SR)))
        fade_n = min(int(0.04 * SR), max(1, (i1 - i0) // 6))
        if i0 > fade_n:
            out[i0 - fade_n : i0] *= np.linspace(1.0, 0.0, fade_n)
        out[i0:i1] = 0.0

    # Act 4: Heroic Reveal & Payoff Groove
    if act4_drop < total_dur - 0.15:
        nk0 = int(0.40 * SR)
        tk0 = np.linspace(0, 0.40, nk0, endpoint=False)
        drop_hit = np.sin(2 * np.pi * np.cumsum(94.0 * np.exp(-15.0 * tk0) + 46.0) / SR) * np.exp(-6.5 * tk0) * 0.65
        _place(out, drop_hit, act4_drop, 1.0)

        bass4 = [73.42, 146.83, 130.81, 110.0, 87.31, 98.0, 110.0, 130.81]
        t = act4_drop
        s4 = 0
        while t < total_dur - 0.12:
            _place(out, _synth_pluck(bass4[s4 % len(bass4)], 0.36, 1.08), t, 0.50)
            if s4 % 4 == 0:
                nk = int(0.16 * SR)
                tk = np.linspace(0, 0.16, nk, endpoint=False)
                kick = np.sin(2 * np.pi * np.cumsum(54.0 + 76.0 * np.exp(-26.0 * tk)) / SR) * np.exp(-12.0 * tk) * 0.48
                _place(out, kick, t, 1.0)
            s4 += 1
            t += eighth

    fade_tail = min(n_total // 10, int(0.08 * SR))
    if fade_tail > 0:
        out[-fade_tail:] *= np.linspace(1.0, 0.0, fade_tail)

    dur_written = write_stereo_wav(out_wav, out, peak_limit=0.80)
    return {
        "path": str(out_wav),
        "duration_s": round(dur_written, 4),
        "act1_end": round(act1_end, 3),
        "dropout_start": round(dropout_start, 3) if dropout_start is not None else None,
        "dropout_end": round(dropout_end, 3) if dropout_end is not None else None,
        "act4_drop": round(act4_drop, 3),
    }


SFX_CATEGORIES: dict[str, list[str]] = {
    "whip": ["whip_air", "whip_cloth", "whip_paper"],
    "paper_slide": ["paper_flick", "ledger_slide", "parchment_snap"],
    "wood_thump": ["gavel_slam", "desk_thud", "crate_bump"],
    "cash_chime": ["coin_ping", "register_bell", "brass_coin_drop"],
    "bass_swipe": ["sub_whoosh", "low_impact_sweep", "taut_bass_whip"],
    "sign_flip": ["wood_clack", "hinge_creak_snap", "shutter_flip"],
}


def synth_sfx_variant(variant: str, seed: int = 1) -> tuple[np.ndarray, float]:
    """Synthesize a crisp, clean procedural 48kHz Foley/Transition SFX for any registered variant."""
    rng = np.random.default_rng(seed)

    def mk_noise_sweep(dur: float, f_lo: float, f_hi: float) -> np.ndarray:
        n = int(SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        raw = rng.normal(0.0, 0.9, n)
        shaped = butter_filter(raw, (f_lo, f_hi), "band") * np.sin(np.pi * t / dur) ** 1.4
        return shaped

    if variant in ("whip_air", "whip_cloth", "whip_paper"):
        band = (600, 3200) if variant == "whip_cloth" else ((1500, 6200) if variant == "whip_paper" else (950, 4400))
        sig = mk_noise_sweep(0.20, band[0], band[1])
        t = np.linspace(0, 0.20, len(sig), endpoint=False)
        sig += np.sin(2 * np.pi * np.cumsum(380 - 200 * t / 0.20) / SR) * np.sin(np.pi * t / 0.20) * 0.24
        return add_room_tail(sig, 0.16), 0.20

    if variant in ("paper_flick", "ledger_slide", "parchment_snap"):
        dur = 0.28
        n = int(SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        f = (1700, 5600) if variant == "ledger_slide" else (2100, 7200)
        sig = butter_filter(rng.normal(0, 0.9, n), f, "band") * np.sin(np.pi * t / dur)
        snap = np.sin(2 * np.pi * 240.0 * t) * np.exp(-30.0 * t) * 0.30
        return add_room_tail(sig * 0.72 + snap, 0.15), dur

    if variant in ("gavel_slam", "desk_thud", "crate_bump"):
        dur = 0.34
        n = int(SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        f0 = 130.0 if variant == "desk_thud" else (165.0 if variant == "crate_bump" else 190.0)
        body = np.sin(2 * np.pi * f0 * np.exp(-10.0 * t) * t) * np.exp(-16.0 * t) * 0.85
        crack = butter_filter(rng.normal(0, 0.85, n), (700, 3600), "band") * np.exp(-38.0 * t) * 0.55
        return add_room_tail(body + crack, 0.22), dur

    if variant in ("coin_ping", "register_bell", "brass_coin_drop"):
        dur = 0.62
        n = int(SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        f_base = 2200.0 if variant == "coin_ping" else (1760.0 if variant == "register_bell" else 1980.0)
        sig = (
            0.60 * np.sin(2 * np.pi * f_base * t)
            + 0.35 * np.sin(2 * np.pi * f_base * 1.5 * t)
            + 0.20 * np.sin(2 * np.pi * f_base * 2.0 * t)
        ) * np.exp(-7.5 * t)
        return add_room_tail(sig, 0.26), dur

    if variant in ("sub_whoosh", "low_impact_sweep", "taut_bass_whip"):
        dur = 0.26
        n = int(SR * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sub = np.sin(2 * np.pi * np.cumsum(145.0 - 95.0 * t / dur) / SR) * np.sin(np.pi * t / dur) * 0.75
        air = mk_noise_sweep(dur, 420, 2100) * 0.45
        return add_room_tail(sub + air, 0.20), dur

    # sign_flip family
    dur = 0.30
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    clack = (np.sin(2 * np.pi * 620.0 * t) + 0.5 * np.sin(2 * np.pi * 1240.0 * t)) * np.exp(-28.0 * t) * 0.65
    air = mk_noise_sweep(dur, 1100, 4000) * 0.42
    return add_room_tail(clack + air, 0.20), dur


class AntiRepeatSfxPicker:
    """Selects procedural SFX across diverse categories while strictly forbidding consecutive repeats."""

    def __init__(self, out_dir: Path, seed: int = 7) -> None:
        self.out_dir = out_dir
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.last_variant: str | None = None
        self.counter = 0
        self.seed = seed

    def pick(
        self,
        category: str,
        start_s: float,
        volume: float = 0.32,
        track_index: int = 5,
        tag: str | None = None,
    ) -> dict:
        pool = SFX_CATEGORIES.get(category, SFX_CATEGORIES["whip"])
        candidates = [v for v in pool if v != self.last_variant]
        if not candidates:
            candidates = list(pool)
        choice = candidates[self.counter % len(candidates)]
        assert choice != self.last_variant or len(pool) <= 1, "AntiRepeatSfxPicker repeated same variant!"
        self.last_variant = choice
        self.counter += 1

        sig, dur = synth_sfx_variant(choice, seed=self.seed + self.counter * 17)
        safe_tag = re.sub(r"[^a-z0-9_]+", "_", (tag or f"sfx_{self.counter:02d}_{choice}").lower())
        wav_path = self.out_dir / f"{safe_tag}.wav"
        actual_dur = write_stereo_wav(wav_path, sig, peak_limit=0.80)
        return {
            "id": safe_tag.replace("_", "-"),
            "category": category,
            "variant": choice,
            "start": round(float(start_s), 4),
            "duration": round(float(actual_dur), 4),
            "volume": round(float(volume), 3),
            "fade_in": 0.01,
            "fade_out": min(0.08, round(actual_dur * 0.25, 3)),
            "track_index": track_index,
            "rel": f"audio/{wav_path.name}",
            "path": str(wav_path),
        }


def measure_loudnorm(media_path: Path) -> dict[str, str]:
    res = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(media_path),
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


def master_ep_audio_lufs(mp4_path: Path, target_lufs: float = -14.0, true_peak: float = -1.6) -> dict[str, str]:
    """Two-pass linear loudnorm + alimiter master preserving video stream cleanly."""
    stats = measure_loudnorm(mp4_path)
    vdur = subprocess.check_output(
        [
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
        ],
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

    with tempfile.NamedTemporaryFile(dir=str(mp4_path.parent), prefix=".master_", suffix=".mp4", delete=False) as tmp:
        tmp_path = Path(tmp.name)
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
                "-c:v",
                "copy",
                "-af",
                ln,
                "-c:a",
                "aac",
                "-b:a",
                "256k",
                "-ar",
                "48000",
                "-t",
                vdur,
                "-movflags",
                "+faststart",
                str(tmp_path),
            ],
            check=True,
        )
        shutil.move(str(tmp_path), str(mp4_path))
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
    return measure_loudnorm(mp4_path)
