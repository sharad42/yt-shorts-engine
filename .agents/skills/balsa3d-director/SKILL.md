---
name: balsa3d-director
description: Produce vertical 1080x1920 30fps Balsa 3D YouTube Shorts using the Path B Hybrid Pipeline (yt-shorts-engine Stage3DOnly 3D acting clips + Lemo-Opuscar tactical/map visuals + HyperFrames HTML/GSAP compositor + -14 LUFS audio mastering). Use whenever creating, fixing, or validating Balsa 3D Shorts or pilot clips in engine_v2/.
---

# Balsa 3D Director Workflow (Path B Hybrid)

Follow this workflow strictly before authoring scenes or rendering MP4s for **Balsa 3D**.

## Mandatory Reading & Guardrails
1. Read `styles/BALSA_3D_STYLE.md` first — obey **all three architecture rules**:
   - **Real `Stage3DOnly` 3D clips only** (`video-engine` toon-outlined `Actor3D`/`Crowd3D`/`Environments3D`); never create simplified boxy/armless Three.js character placeholders.
   - **Zero Bloom/DoF wash** on 3D toon footage; preserve clean outlines and crisp shadows.
   - **60/40 mixed-media balance & zero empty 9:16 voids** (~60% expressive 3D clips, ~40% Lemo tactical maps/radars & HyperFrames GSAP stat cards grounded via frosted/glassmorphic top scrims over dimmed 3D footage or balanced split frames).
2. Respect HyperFrames composition contracts (`data-composition-src` `<template>` scenes, `id` === `data-composition-id` === `window.__timelines[id]`, `fromTo` targeting children not `.clip`, `<video muted playsinline>` top-level, `<audio id=...>`, bundled `Montserrat`/`JetBrains Mono` fonts).
3. Keep `main` / v1 fallback (`MainShort`, `scripts/`) intact and backward-compatible.

---

## End-to-End 4-Stage Production Loop

### Stage 1: Script, Audio & Strict Pronunciation/Caption Sync
1. Author narration in `input/script.txt` (one sentence per line, phonetic-safe words verified).
2. Generate & verify audio with v1 tools + Whisper pronunciation check:
   ```powershell
   .venv\Scripts\python.exe scripts/generate_audio.py --script input/script.txt --out video-engine/public/audio/voice.wav --engine kokoro --speed 1.12
   .venv\Scripts\python.exe engine_v2/scripts/asr_check.py --audio video-engine/public/audio/voice.wav --script input/script.txt
   .venv\Scripts\python.exe scripts/align_audio.py --audio video-engine/public/audio/voice.wav --out video-engine/public/audio/captions.json --script input/script.txt
   ```
3. Run `engine_v2/scripts/prepare_v2_pilot.py` to slice voice/speech-ducked bed stems and build `engine_v2/compositions/captions.html` (asserting `[.!?]\s+\S+ == 0` and `bottom: 690px` inside the 30–35% Shorts safe zone).

### Stage 2: Export Clean 3D Clips (`Stage3DOnly`) & Lemo 2D Inserts
1. Render caption-free, bloom-free 3D character/ship shots straight from `video-engine` using `Stage3DOnly`:
   ```powershell
   .venv\Scripts\python.exe engine_v2/scripts/export_v1_3d_clips.py
   ```
   (Calls `npx remotion render Stage3DOnly ... --frames=<start>-<end> --codec=h264 --gl=angle --muted`.)
2. Render any stylized 2D Canvas/CRT tactical maps, radars, or data inserts in `C:\Users\shpa\lemo-opuscar`:
   ```powershell
   node core/render/video.mjs "<project>/engine_v2/lemo_scenes/<scene>" --size 1080x1920 --fps 30 --workers 1 --out "<project>/engine_v2/assets/video/<clip>.mp4"
   ```

### Stage 3: Compose & Gate 1 Preflight Proofing
1. Wire base `<video>` clips (`Track 0`), Lemo overlays/GSAP charts (`Track 0/1`), `captions.html` (`Track 2`), and speech-ducked `<audio>` stems (`Track 3–5`) in `engine_v2/index.html`.
2. **Never render a full MP4 blindly.** Run Gate 1 first:
   ```powershell
   cd engine_v2
   npx --yes hyperframes@0.9.102 timeline --json
   npx --yes hyperframes@0.9.102 check --no-cache --strict --snapshots
   npx --yes hyperframes@0.9.102 snapshot --at 1.5,5.5,8.8
   ```
3. Inspect the extracted PNGs visually to confirm crisp 3D outlines, zero placeholder meshes, zero bloom wash, sharp radar/stat cards, zero empty voids, and zero double captions.

### Stage 4: Full Render, `-14 LUFS` Master & Gate 3 Audit
1. Render MP4 (`--low-memory-mode` on 8 GB hosts) and run 2-pass `-14 LUFS / -1.6 dBTP` mastering:
   ```powershell
   .venv\Scripts\python.exe engine_v2/scripts/build_v2_pilot.py --out out/sample_path_b_fixed_10s.mp4
   ```
2. Run `engine_v2/scripts/validate_v2_short.py` to verify `ffprobe` (`1080x1920`, `30/1`, `diff <= 0.03s`), `-14.0 LUFS ± 1.0 LU`, `TP < -0.5 dBFS`, transition continuity, caption regex (`0` violations), and multi-timestamp visual PNG checks across Shots 1–3.
