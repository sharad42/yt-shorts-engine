#!/usr/bin/env python3
"""One-command CLI orchestrator for yt-code-studio V2."""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

from audit_video import audit_mp4

REPO_ROOT = Path(__file__).resolve().parent.parent
VIDEO_ENGINE_DIR = REPO_ROOT / "video-engine"
DEFAULT_VOICE_OUT = VIDEO_ENGINE_DIR / "public" / "audio" / "voice.wav"
DEFAULT_CAPTIONS_OUT = VIDEO_ENGINE_DIR / "public" / "audio" / "captions.json"
DEFAULT_PUBLIC_SCENE = VIDEO_ENGINE_DIR / "public" / "scene.json"


def detect_gl_backend() -> str:
    """Return platform-appropriate Remotion --gl backend."""
    sys_name = platform.system().lower()
    if sys_name in ("windows", "darwin"):
        return "angle"
    return "swiftshader"


def resolve_python_exe() -> str:
    """Prefer the project .venv Python if available."""
    venv_win = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    venv_unix = REPO_ROOT / ".venv" / "bin" / "python"
    if venv_win.exists():
        return str(venv_win)
    if venv_unix.exists():
        return str(venv_unix)
    return sys.executable


def resolve_npx_cmd() -> str:
    """Resolve npx executable cross-platform (npx.cmd on Windows)."""
    if platform.system().lower() == "windows":
        npx_cmd = shutil.which("npx.cmd") or shutil.which("npx")
    else:
        npx_cmd = shutil.which("npx")
    if not npx_cmd:
        raise RuntimeError("npx was not found on PATH. Install Node.js >= 18.")
    return npx_cmd


def run_step(cmd: list[str], cwd: Path | None = None, label: str = "") -> None:
    """Run subprocess step and raise on failure."""
    if label:
        print(f"\n=== {label} ===")
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, cwd=str(cwd or REPO_ROOT), check=True)


def probe_mp4(mp4_path: Path) -> dict[str, str | float]:
    """Run ffprobe on rendered MP4 and extract summary stats."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration,size",
        "-of",
        "json",
        str(mp4_path),
    ]
    res = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    info = json.loads(res.stdout)
    streams = info.get("streams", [])
    fmt = info.get("format", {})

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})
    duration = float(fmt.get("duration", 0.0))
    size_mb = float(fmt.get("size", mp4_path.stat().st_size)) / (1024 * 1024)

    return {
        "width": video_stream.get("width", 0),
        "height": video_stream.get("height", 0),
        "fps": video_stream.get("r_frame_rate", "?"),
        "vcodec": video_stream.get("codec_name", "?"),
        "acodec": audio_stream.get("codec_name", "none"),
        "duration": duration,
        "size_mb": size_mb,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a complete 1080x1920 2.5D/3D YouTube Short from script.txt + scene.json."
    )
    parser.add_argument("--script", type=Path, default=Path("input/script.txt"))
    parser.add_argument("--scene", type=Path, default=Path("video-engine/public/scene.json"))
    parser.add_argument("--out", type=Path, default=Path("out/episode_01_cinematic.mp4"))
    parser.add_argument("--engine", choices=["kokoro", "elevenlabs"], default="kokoro")
    parser.add_argument("--voice", default="am_adam", help="Kokoro voice ID (default: am_adam).")
    parser.add_argument("--speed", type=float, default=1.12, help="TTS speaking speed (default: 1.12).")
    parser.add_argument("--skip-tts", action="store_true", help="Reuse existing voice.wav.")
    parser.add_argument("--skip-align", action="store_true", help="Reuse existing captions.json.")
    parser.add_argument("--preview", action="store_true", help="Launch Remotion Studio instead of rendering.")
    parser.add_argument("--no-audit", action="store_true", help="Skip automatic contact sheet generation.")
    parser.add_argument("--gl", default=None, help="Remotion WebGL backend (auto-detected if omitted).")
    parser.add_argument(
        "--append-thumbnail",
        action="store_true",
        help="Optionally append 3 frames (~0.1s) of a custom 9:16 thumbnail at the end (disabled by default).",
    )
    parser.add_argument(
        "--thumbnail",
        type=Path,
        default=None,
        help="Optional path to custom 9:16 thumbnail PNG (requires --append-thumbnail).",
    )
    parser.add_argument(
        "--frames",
        default=None,
        help="Optional Remotion frame range (e.g. '0-299' for a 10s sample).",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=None,
        help="Optional Remotion browser tab concurrency (use 1 or 2 on low-memory systems).",
    )
    parser.add_argument(
        "--asr-gate",
        action="store_true",
        help="Verify narration audio pronunciation against script via Whisper before rendering.",
    )
    parser.add_argument(
        "--master",
        action="store_true",
        help="Apply Lemo-style 2-pass -14 LUFS loudness mastering & subtle film grain after render.",
    )
    parser.add_argument(
        "--grain",
        type=int,
        default=2,
        help="Temporal film grain strength when --master is enabled (default: 2).",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    py_exe = resolve_python_exe()
    npx_cmd = resolve_npx_cmd()
    gl_backend = args.gl or detect_gl_backend()

    script_path = (REPO_ROOT / args.script).resolve() if not args.script.is_absolute() else args.script.resolve()
    scene_path = (REPO_ROOT / args.scene).resolve() if not args.scene.is_absolute() else args.scene.resolve()
    out_path = (REPO_ROOT / args.out).resolve() if not args.out.is_absolute() else args.out.resolve()

    if not args.skip_tts:
        run_step(
            [
                py_exe,
                str(REPO_ROOT / "scripts" / "generate_audio.py"),
                "--script",
                str(script_path),
                "--out",
                str(DEFAULT_VOICE_OUT),
                "--engine",
                args.engine,
                "--voice",
                args.voice,
                "--speed",
                str(args.speed),
            ],
            label="Step 1/4: Generating Narration Audio",
        )

    if not args.skip_align:
        run_step(
            [
                py_exe,
                str(REPO_ROOT / "scripts" / "align_audio.py"),
                "--audio",
                str(DEFAULT_VOICE_OUT),
                "--out",
                str(DEFAULT_CAPTIONS_OUT),
                "--script",
                str(script_path),
            ],
            label="Step 2/4: Running WhisperX Word Alignment",
        )

    if args.asr_gate:
        run_step(
            [
                py_exe,
                str(REPO_ROOT / "scripts" / "asr_gate.py"),
                "--audio",
                str(DEFAULT_VOICE_OUT),
                "--script",
                str(script_path),
            ],
            label="Pre-Render Gate: Verifying TTS Pronunciation via Whisper",
        )

    if scene_path != DEFAULT_PUBLIC_SCENE.resolve():
        if not scene_path.exists():
            print(f"[ERROR] Scene file not found: {scene_path}", file=sys.stderr)
            return 1
        DEFAULT_PUBLIC_SCENE.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(scene_path, DEFAULT_PUBLIC_SCENE)

    if args.append_thumbnail:
        candidates = [args.thumbnail] if args.thumbnail else [Path("assets/thumbnail.png"), Path("thumbnail.png")]
        chosen = next((p for p in candidates if p and p.exists()), None)
        if chosen:
            pub_thumb = VIDEO_ENGINE_DIR / "public" / chosen.name
            shutil.copy2(chosen, pub_thumb)
            scene_obj = json.loads(DEFAULT_PUBLIC_SCENE.read_text(encoding="utf-8"))
            scene_obj["appendThumbnailFrames"] = True
            scene_obj["thumbnailFile"] = chosen.name
            DEFAULT_PUBLIC_SCENE.write_text(json.dumps(scene_obj, indent=2) + "\n", encoding="utf-8")
            print(f"[THUMB] Enabled 3 trailing thumbnail frames from {chosen}")
        else:
            print("[THUMB] --append-thumbnail requested but no custom thumbnail found; skipping.")

    run_step(
        [
            py_exe,
            str(REPO_ROOT / "scripts" / "validate_scene.py"),
            str(DEFAULT_PUBLIC_SCENE),
            "--captions",
            str(DEFAULT_CAPTIONS_OUT),
        ],
        label="Step 3/4: Validating V2 scene.json",
    )

    if args.preview:
        run_step([npx_cmd, "remotion", "studio"], cwd=VIDEO_ENGINE_DIR, label="Launching Remotion Studio")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    render_cmd = [
        npx_cmd,
        "remotion",
        "render",
        "MainShort",
        str(out_path),
        "--codec=h264",
        f"--gl={gl_backend}",
    ]
    if args.frames:
        render_cmd.append(f"--frames={args.frames}")
    if args.concurrency:
        render_cmd.append(f"--concurrency={args.concurrency}")

    run_step(
        render_cmd,
        cwd=VIDEO_ENGINE_DIR,
        label=f"Step 4/4: Rendering MP4 (--gl={gl_backend})",
    )

    if args.master:
        run_step(
            [
                py_exe,
                str(REPO_ROOT / "scripts" / "master_mux.py"),
                "--in",
                str(out_path),
                "--out",
                str(out_path),
                "--grain",
                str(args.grain),
            ],
            label="Post-Process: -14 LUFS Loudness Mastering & Film Grain",
        )

    stats = probe_mp4(out_path)
    sheet_path: Path | None = None
    if not args.no_audit:
        frames_dir = out_path.parent / "audit_frames" / out_path.stem
        sheet_path = out_path.parent / f"{out_path.stem}_contact_sheet.png"
        audit_mp4(
            out_path,
            frames_dir,
            contact_sheet_path=sheet_path,
            num_frames=12,
            scene_path=None if args.frames else DEFAULT_PUBLIC_SCENE,
        )

    elapsed = time.perf_counter() - t0
    print("\n[SUCCESS] Build Complete!")
    print(f"  Output        : {out_path}")
    print(f"  Resolution    : {stats['width']}x{stats['height']} @ {stats['fps']} fps")
    print(f"  Codecs        : {stats['vcodec']} + {stats['acodec']}")
    print(f"  Duration      : {stats['duration']:.2f}s")
    print(f"  File Size     : {stats['size_mb']:.2f} MB")
    if sheet_path:
        print(f"  Contact Sheet : {sheet_path}")
    print(f"  Total Time    : {elapsed:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
