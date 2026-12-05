#!/usr/bin/env python3
"""End-to-end unit check + CLI negative QA check + 6s 2-shot Path B Engine v2 smoke test."""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("PYTHONUNBUFFERED", "1")
if (Path.home() / ".cache" / "huggingface" / "hub" / "models--hexgrad--Kokoro-82M").exists():
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

V2_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = V2_ROOT.parent
if str(V2_ROOT) not in sys.path:
    sys.path.insert(0, str(V2_ROOT))

from audio_engine.score_and_sfx import AntiRepeatSfxPicker, master_ep_audio_lufs, synthesize_4act_score  # noqa: E402
from scripts.asr_check import analyze_mismatches, normalize_en  # noqa: E402
from scripts.generate_episode_audio import parse_script_lines  # noqa: E402
from scripts.validate_v2_short import wav_rms_db  # noqa: E402


def resolve_lemo_home() -> Path:
    env_home = os.getenv("LEMO_OPUSCAR_HOME")
    if env_home and Path(env_home).exists():
        return Path(env_home)
    home_clone = Path.home() / "lemo-opuscar"
    if home_clone.exists():
        return home_clone
    raise FileNotFoundError("Could not find Lemo-Opuscar directory (set LEMO_OPUSCAR_HOME).")


def run_unit_and_cli_negative_checks(py_exe: str) -> None:
    assert normalize_en('She paid 15c and $10 (25%) for Dow’s lead.') == [
        "she", "paid", "fifteen", "cents", "and", "ten", "dollars", "twenty", "five", "percent", "for", "dows", "lead"
    ]
    _ratio, warnings = analyze_mismatches(["the", "record", "stood"], ["the", "recorded", "stood"])
    assert any("HOMOGRAPH" in w for w in warnings), f"Missing homograph warning: {warnings}"

    lines = parse_script_lines('Hook line here.\n"Stop exporting now!"\n"How is he still standing?"')
    assert lines[0]["preset"] == "narrator_hook"
    assert lines[1]["preset"] == "rival_gruff"
    assert lines[2]["preset"] == "boss_panicked"

    with tempfile.TemporaryDirectory(prefix="smoke_unit_") as td:
        tmp = Path(td)
        picker = AntiRepeatSfxPicker(tmp / "sfx")
        picks = [picker.pick("whip", i * 0.5) for i in range(6)]
        assert all(picks[i]["variant"] != picks[i - 1]["variant"] for i in range(1, len(picks)))

        # Verify procedural 4-act score Act 3 full music dropout drops BGM RMS <= -50 dBFS
        score_wav = tmp / "test_4act.wav"
        synthesize_4act_score(
            total_dur=14.0,
            out_wav=score_wav,
            act1_end=3.5,
            dropout_start=7.0,
            dropout_end=8.5,
            act4_drop=8.6,
        )
        assert wav_rms_db(score_wav, 7.1, 8.4) <= -50.0, "Expected silent Act 3 dropout!"
        assert wav_rms_db(score_wav, 0.5, 2.5) >= -30.0, "Expected audible Act 1 tension score!"

        # Verify actual non-zero CLI rejection on synthetic black+frozen MP4
        bad_mp4 = tmp / "bad_black.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30:d=5.2",
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=5.2",
                "-shortest", "-pix_fmt", "yuv420p", str(bad_mp4),
            ],
            check=True,
        )
        proc = subprocess.run(
            [py_exe, str(V2_ROOT / "scripts" / "validate_v2_short.py"), "--mp4", str(bad_mp4)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert proc.returncode != 0, "Expected non-zero CLI exit on synthetic black MP4!"
        print(f"[CLI NEG CHECK PASS] Black+silent MP4 rejected with exit code {proc.returncode}.")

    # Built-in negative tests (black frames + dropped words + frozen hold)
    subprocess.run([py_exe, str(V2_ROOT / "scripts" / "validate_v2_short.py"), "--negative-tests"], check=True)
    print("[UNIT CHECKS PASS] ASR, quote parser, AntiRepeatSfxPicker, and negative QA verified.")


def main() -> int:
    py_win = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    py_exe = str(py_win if py_win.exists() else sys.executable)
    npx_cmd = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
    slug = "_smoke_test"
    ep_dir = V2_ROOT / "episodes" / slug
    ep_dir.mkdir(parents=True, exist_ok=True)

    run_unit_and_cli_negative_checks(py_exe)

    # 1. Generate multi-voice audio + WhisperX captions + ASR verify
    script_path = ep_dir / "script.txt"
    script_path.write_text(
        "His competitors slashed prices to bury him, unaware every barrel funded his rise.\n"
        '"Crash those mills by winter, whatever the cost!"\n',
        encoding="utf-8",
    )
    subprocess.run(
        [
            py_exe,
            str(V2_ROOT / "scripts" / "generate_episode_audio.py"),
            "--slug",
            slug,
            "--script",
            str(script_path),
        ],
        check=True,
    )

    meta = json.loads((ep_dir / "audio" / "voice_lines_meta.json").read_text(encoding="utf-8"))
    caps = json.loads((ep_dir / "audio" / "captions.json").read_text(encoding="utf-8"))
    l1_end = float(meta["lines"][0]["end_s"])
    l2_start = float(meta["lines"][1]["start_s"])
    cut_sec = round(0.5 * (l1_end + l2_start), 4)
    last_word_end = float(caps["words"][-1]["end"])
    story_dur = round(max(float(meta["duration_s"]), last_word_end + 0.02), 4)
    total_dur = round(story_dur + 0.1001, 4)

    # 2. Build isolated Shot 1 scene.json testing WS1 upgrades (executive_office, poseBeats, slide_across_desk, foregroundSlots)
    shot1_clip_dur = round(cut_sec + 0.25, 3)
    shot1_frames = max(45, int(round(shot1_clip_dur * 30)))
    scene = {
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "bgmTrack": "upbeat_lofi.wav",
        "bgmVolume": 0.0,
        "appendThumbnailFrames": False,
        "shots": [
            {
                "id": "smoke-s01-office",
                "startFrame": 0,
                "endFrame": shot1_frames,
                "environment": "executive_office",
                "lighting": {
                    "skyTop": "#0B1120",
                    "skyBottom": "#1E293B",
                    "fogColor": "#1C1917",
                    "fogDensity": 0.012,
                    "moonVisible": False,
                    "sunriseProgress": 0.35,
                },
                "camera": {
                    "from": [0.55, 1.92, 3.35],
                    "to": [-0.18, 2.02, 2.95],
                    "lookAtFrom": [0.0, 1.18, -0.35],
                    "lookAtTo": [0.0, 1.24, -0.45],
                    "fov": 50,
                    "shakeIntensity": 0.03,
                },
                "foregroundSlots": [
                    {"kind": "desk_edge", "side": "center", "scale": 1.0},
                    {"kind": "coins", "side": "right", "scale": 1.0},
                    {"kind": "barrel", "side": "left", "label": "BROMINE", "scale": 0.9},
                ],
                "actors": [
                    {
                        "id": "smoke-dow",
                        "role": "herbert_dow",
                        "mood": "smug",
                        "action": "push_note",
                        "pose": "smirk",
                        "poseBeats": [
                            {"u": 0.0, "pose": "smirk"},
                            {"u": 0.55, "pose": "furious_slam"},
                        ],
                        "poseBlendFrames": 8,
                        "propInteraction": {
                            "type": "slide_across_desk",
                            "startU": 0.15,
                            "endU": 0.65,
                            "targetOffset": [-0.35, 0.0, 0.18],
                            "propLabel": "CUT MORE!",
                        },
                        "floorY": 0.0,
                        "deskSurfaceY": 0.88,
                        "startPos": [0.52, 0.0, -0.52],
                        "endPos": [0.52, 0.0, -0.52],
                        "rotationY": -0.22,
                        "heldProp": "none",
                    },
                    {
                        "id": "smoke-boss",
                        "role": "cartel_boss",
                        "mood": "angry",
                        "action": "glare_desk",
                        "pose": "eyebrow_squash",
                        "floorY": 0.0,
                        "deskSurfaceY": 0.88,
                        "startPos": [-0.56, 0.0, -0.55],
                        "endPos": [-0.56, 0.0, -0.55],
                        "rotationY": 0.24,
                        "heldProp": "none",
                    },
                ],
            }
        ],
    }
    scene_path = ep_dir / "scene.json"
    scene_path.write_text(json.dumps(scene, indent=2), encoding="utf-8")
    subprocess.run([py_exe, str(V2_ROOT / "scripts" / "validate_scene_v2.py"), "--scene", str(scene_path)], check=True)
    subprocess.run(
        [py_exe, str(V2_ROOT / "scripts" / "export_v1_3d_clips.py"), "--episode", slug, "--concurrency", "2"],
        check=True,
    )
    shot1_mp4 = ep_dir / "clips" / f"v1_shot01_smoke-s01-office.mp4"
    assert shot1_mp4.exists(), f"Missing exported Stage3D clip: {shot1_mp4}"

    # 3. Render curved global Bezier Lemo map for Shot 2 (--workers 1)
    shot2_dur = round((story_dur - cut_sec) + 0.20, 3)
    shot2_mp4 = ep_dir / "clips" / "lemo_shot02_curved_map.mp4"
    lemo_home = resolve_lemo_home()
    subprocess.run(
        [
            "node",
            str(lemo_home / "core" / "render" / "video.mjs"),
            str(V2_ROOT / "lemo_scenes" / "_templates" / "curved_world_map"),
            "--size",
            "1080x1920",
            "--fps",
            "30",
            "--workers",
            "1",
            "--q",
            f"region=global&theme=teal&dur={shot2_dur:.3f}",
            "--out",
            str(shot2_mp4),
        ],
        check=True,
    )

    # 4. Audio Bed + AntiRepeat SFX
    bgm_wav = ep_dir / "audio" / "bed_bgm.wav"
    synthesize_4act_score(
        total_dur=total_dur,
        out_wav=bgm_wav,
        act1_end=cut_sec,
        dropout_start=None,
        dropout_end=None,
        act4_drop=cut_sec + 0.05,
        bpm=122.0,
    )
    picker = AntiRepeatSfxPicker(ep_dir / "audio")
    sfx_list = [
        picker.pick("paper_slide", 0.35, volume=0.36, tag="sfx_01_note_slide"),
        picker.pick("whip", max(0.0, cut_sec - 0.05), volume=0.32, track_index=6, tag="sfx_02_whip"),
        picker.pick("wood_thump", cut_sec + 0.15, volume=0.34, tag="sfx_03_map_lock"),
        picker.pick("cash_chime", max(0.0, story_dur - 0.70), volume=0.30, tag="sfx_04_chime"),
    ]

    # 5. Assemble Episode Manifest -> HyperFrames index + Gate 1 -> Gate 2 -> Gate 3
    manifest = {
        "slug": slug,
        "total_dur": total_dur,
        "story_dur": story_dur,
        "has_thumbnail": True,
        "cuts": [cut_sec],
        "shots": [
            {
                "id": "s01-office",
                "src": f"clips/{shot1_mp4.name}",
                "start": 0.0,
                "duration": round(cut_sec + 0.08, 4),
                "playbackRate": 1.0,
            },
            {
                "id": "s02-curved-map",
                "src": f"clips/{shot2_mp4.name}",
                "start": round(max(0.0, cut_sec - 0.08), 4),
                "duration": round((story_dur - cut_sec) + 0.08, 4),
                "playbackRate": 1.0,
                "transitionIn": "whip-right",
                "cutAt": cut_sec,
            },
        ],
        "huds": [
            {
                "id": "hud_smoke_map",
                "title": "CARTEL TRADE FLOW",
                "metric": "TRANS-ATLANTIC ARBITRAGE",
                "subtitle": "Buying US Surplus -> Dumping Europe",
                "start": cut_sec,
                "duration": round(max(0.8, story_dur - cut_sec - 0.05), 4),
                "accent": "#FACC15",
            }
        ],
        "audio": {
            "voice_rel": "audio/voice.wav",
            "voice_dur": float(meta["duration_s"]),
            "bgm_rel": "audio/bed_bgm.wav",
            "sfx": sfx_list,
        },
    }
    manifest_path = ep_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    subprocess.run(
        [
            py_exe,
            str(V2_ROOT / "scripts" / "prepare_episode.py"),
            "--slug",
            slug,
            "--manifest",
            str(manifest_path),
            "--thumbnail",
            "assets/ep02_thumbnail.png",
        ],
        check=True,
    )

    # Gate 1
    subprocess.run([py_exe, str(V2_ROOT / "scripts" / "validate_v2_short.py"), "--slug", slug, "--gate1-only"], check=True)
    subprocess.run(
        [npx_cmd, "--yes", "hyperframes@0.9.102", "check", "--no-cache", "--strict", "--safe-zone", "shorts"],
        cwd=str(ep_dir),
        check=True,
    )

    # Gate 2: Render + -14 LUFS Master
    out_mp4 = REPO_ROOT / "out" / "_engine_v2_smoke_test.mp4"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            npx_cmd,
            "--yes",
            "hyperframes@0.9.102",
            "render",
            "--low-memory-mode",
            "--fps",
            "30",
            "--output",
            str(out_mp4),
        ],
        cwd=str(ep_dir),
        check=True,
    )
    post = master_ep_audio_lufs(out_mp4)
    print(f"[SMOKE MASTER] {json.dumps(post)}")

    # Gate 3: Full Post-Render QA + Contact Sheet + Strips
    sheet_path = REPO_ROOT / "out" / "_engine_v2_smoke_test_contact_sheet.png"
    subprocess.run(
        [
            py_exe,
            str(V2_ROOT / "scripts" / "validate_v2_short.py"),
            "--slug",
            slug,
            "--mp4",
            str(out_mp4),
            "--sheet",
            str(sheet_path),
        ],
        check=True,
    )
    print(f"[SMOKE TEST COMPLETE] {out_mp4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
