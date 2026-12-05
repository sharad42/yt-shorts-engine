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
   - **60/40 mixed-media balance & zero empty 9:16 voids** (~60% expressive 3D clips, ~40% Lemo tactile SVG-coastline maps/charts & HyperFrames GSAP stat cards grounded over dimmed moving 3D footage with `<= 25%` empty grid/solid backdrop).
   - **Continuous 1-Second Kinetic Camera Rig (`BALSA_3D_STYLE.md` Rule 4):** Never hold a static camera `> 1.0s` anywhere in 3D or 2D (`Stage3DOnly` multi-waypoint `camera.keyframes` + `useFrame` damped spring rig; foreground depth props near lens; kinetic pan/zoom/tilt across 2D maps and ledgers; `0.15–0.25s` velocity-matched 3D whips and `+2`-frame overlapped HyperFrames whip-pan bridges synced to transition SFX for **0 black frames**).
2. Respect HyperFrames composition contracts (`data-composition-src` `<template>` scenes, `id` === `data-composition-id` === `window.__timelines[id]`, `fromTo` targeting children not `.clip`, `<video muted playsinline>` top-level, `<audio id=...>`, bundled `Montserrat`/`JetBrains Mono` fonts).
3. Keep `main` / v1 fallback (`MainShort`, `scripts/`) intact and backward-compatible.

---

## End-to-End 4-Stage Production Loop

### Stage 1: Script, Multi-Voice Audio & Strict Pronunciation/Caption Sync
1. Author narration in `input/script.txt` (one sentence per line, phonetic-safe words verified; quoted character lines delimited cleanly in `"..."` and final loop line tuned to cut seamlessly back to Line 1).
2. Synthesize distinct multi-voice Kokoro narration (authoritative narrator + character presets + pitch/formant & EQ separation + `0.10–0.15s` dramatic pre-pause on quotes, `< 0.04s` trailing dead silence on final word), verify pronunciation (`>= 0.90`), and force-align WhisperX captions (`0` sentence/cut boundary violations, `20–30%` dark scrim under bottom `690px` track):
   ```powershell
   .venv\Scripts\python.exe engine_v2/scripts/prepare_ep02_dow.py   # or multi-voice Kokoro prep + IPA lexicon
   .venv\Scripts\python.exe engine_v2/scripts/asr_check.py --audio video-engine/public/audio/voice.wav --script input/script.txt
   .venv\Scripts\python.exe scripts/align_audio.py --audio video-engine/public/audio/voice.wav --out video-engine/public/audio/captions.json --script input/script.txt
   ```
3. Build 4-act dynamic score (**Act 1** curious rhythm -> **Act 2** accelerating tension ticks -> **Act 3** crisp `~1.5s` complete music dropout at climax quote -> **Act 4** sub-drop & heroic swell) plus cut/whip-synced foley SFX and exact-sample `.0` loop/thumbnail audio stems.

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
2. **Append 3-Frame Episode Cover Thumbnail:** Render/prepare `assets/<slug>_thumbnail.png` (`1080x1920`, custom `Stage3DOnly` + HyperFrames high-CTR typography) and append **exactly 3 unobstructed frames (`0.10s` at `30fps`)** at the end of `index.html` with zero captions or HUDs.
3. **Never render a full MP4 blindly.** Run Gate 1 first:
   ```powershell
   cd engine_v2
   npx --yes hyperframes@0.9.102 timeline --json
   npx --yes hyperframes@0.9.102 check --no-cache --strict --snapshots
   npx --yes hyperframes@0.9.102 snapshot --at 0.4,3.5,8.2,...
   ```
4. Inspect every extracted Gate 1 PNG visually (plus standalone thumbnail) to confirm 1s kinetic camera motion, foreground depth props, accurate SVG coastlines, dressed walls, character audio/visual lip-sync match, and high thumbnail contrast.

### Stage 4: Full Render, `-14 LUFS` Master & Gate 3 Motion/Black Audit
1. Render MP4 (`--low-memory-mode` on 8 GB hosts) and run 2-pass `-14 LUFS / -1.6 dBTP` mastering:
   ```powershell
   .venv\Scripts\python.exe engine_v2/scripts/build_v2_pilot.py --out out/<slug>_v2.mp4
   ```
2. Run full Gate 3 validator (`validate_ep02.py` / `validate_v2_short.py`) verifying `ffprobe` (`1080x1920`, `30fps`, `|vdur - adur| <= 0.03s`), `-14.0 LUFS ± 1.0 LU`, `TP < -0.5 dBFS`, **0 black frames** across all frames, **per-second motion delta (`max static hold <= 1.0s`)**, Act 3 music dropout RMS signature, caption regex (`0` violations), contact sheet, and **visual inspection of the final 5 frames (`N-4`..`N`)** confirming clean 3-frame thumbnail append.


---

## Automated Engine v2 Infrastructure (Use Always for Episode 3+)

- **Per-Episode Workspace Isolation:** Scaffold via `engine_v2/scripts/prepare_episode.py --slug <slug>` (`engine_v2/episodes/<slug>/`); never overwrite `video-engine/public/scene.json` (`export_v1_3d_clips.py --episode <slug>` passes Remotion `--props`) or prior `ep02` masters.
- **3D Scene Schema & Acting:** Validate with `engine_v2/scripts/validate_scene_v2.py --scene <path>`. Use `poseBeats`, `propInteraction`, `foregroundSlots`, and room `theme` kits (`lab`, `executive_office`, `warehouse_dock`, `trading_floor`, `courtroom`, `street_alley`).
- **Curved Global Maps:** Render from `engine_v2/lemo_scenes/_templates/curved_world_map` (`--workers 1`) using query params (`region=global|atlantic|americas|europe_africa|indo_pacific`).
- **Multi-Voice Audio & 4-Act Score:** Run `generate_episode_audio.py --slug <slug> --script <path>` for automatic narrator/quote casting, pre-pauses, WhisperX alignment, ASR check, and tight `<= 0.04s` loop tail; pair with `score_and_sfx.py` (`synthesize_4act_score`, `AntiRepeatSfxPicker`, `master_ep_audio_lufs`).
- **Thumbnails & Validation:** Process covers via `prepare_thumbnail.py --slug <slug> --src <path>` (sparkle healing + LANCZOS 1080x1920 fit); validate Gate 1 & Gate 3 with `engine_v2/scripts/validate_v2_short.py --slug <slug> ...` before delivering any MP4.
- **Template Reference:** Always follow [docs/EPISODE_PRODUCTION_TEMPLATE.md](file:///c:/Users/shpa/yt-shorts-engine/docs/EPISODE_PRODUCTION_TEMPLATE.md) for Episode 3+ runs on `engine_v2`.

---

## Engine v3 Hybrid Pipeline (`feat/engine-v3-hybrid` — Recommended Option A)

For episodes matching `styles/balsa_style_anchor.png` illustration fidelity (`engine_v3/`):
1. **Two-Step Production Flow:** See [docs/ENGINE_V3_WORKFLOW.md](file:///c:/Users/shpa/yt-shorts-engine/docs/ENGINE_V3_WORKFLOW.md).
2. **Checkpoint A Gate (Audio + Stills Sign-Off Before I2V Spend):**
   - `.\.venv\Scripts\python.exe -m engine_v3.scripts.build_audio_spine --slug <slug>` (locked `character_id -> voice_id` assertion, Kokoro narrator + ElevenLabs character dialogue, `>= 30ms` safety padding, ASR `>= 0.90`, WhisperX `captions.json`, minor-key 4-act score with `1.2–1.6s` Act 3 dropout, `review/voice_audition.mp3`).
   - `.\.venv\Scripts\python.exe -m engine_v3.scripts.generate_cast_and_stills --slug <slug>` (`gemini-3-pro-image` `cast_sheet.png`, `gemini-3.1-flash-image` Tier 1/2 stills referencing `[styles/balsa_style_anchor.png, cast/cast_sheet.png]`, `review/keyframes_contact_sheet.png` with safe-zone lines; pauses by default until `--approve` or `--only-shots`).
3. **Final Master & Binary QA:**
   - `.\.venv\Scripts\python.exe -m engine_v3.scripts.animate_hero_shots --slug <slug>` (`gemini_omni` via `gemini-omni-1.2-flash` OR `flow_handoff` checklist/normalizer).
   - `.\.venv\Scripts\python.exe -m engine_v3.scripts.compose_episode --slug <slug> --out out/<slug>.mp4` (150ms directional blur whips with 4% bounce, 2.5D parallax + micro-VFX, `shared_math` Tier 3 cards, hard-cut `transition: none` captions at `bottom: 690px`, 3-frame healed thumbnail tail, `--low-memory-mode`, `-14 LUFS`).
   - `.\.venv\Scripts\python.exe -m engine_v3.scripts.validate_v3_short --slug <slug> --mp4 out/<slug>.mp4` (strict binary PASS/FAIL across all 6 gates + contact sheet & strip extraction).

