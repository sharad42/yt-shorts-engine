# Balsa 3D Engine v3 (`feat/engine-v3-hybrid`) — Two-Step Production Workflow

Engine v3 upgrades Balsa 3D from hand-coded Three.js (`Stage3DOnly`) to **Option A**:
- **Tier 1 (Hero Acting Clips):** Multimodal Balsa-anchored keyframes (`gemini-3.1-flash-image`) animated via **Gemini Omni (`gemini-omni-1.2-flash`)** or **Google Flow Handoff (`flow_handoff`)**.
- **Tier 2 (2.5D Parallax Stills):** Multimodal Balsa-anchored keyframes (`gemini-3.1-flash-image`) animated with 1-second damped spring push/pull/dolly camera moves + reusable micro-VFX overlays (`sweat_beads`, `coffee_steam`, `camera_flash`, `rec_viewfinder`, `sparkle_pop`).
- **Tier 3 (Data & Map Graphics):** HyperFrames / Lemo kinetic counters, bars, and maps bound to single-source-of-truth `shared_math` expressions.

---

## Safety & Model Invariants
1. **Branch & Workspace Isolation:** All Engine v3 work lives in `engine_v3/` on `feat/engine-v3-hybrid`. Never modify `v1` (`scripts/`, `MainShort.tsx`, `Stage3D.tsx`), `engine_v2/`, or `out/ep02_*`.
2. **Secret Hygiene:** Root `.env` holds `GEMINI_API_KEY`, `ELEVENLABS_API_KEY`, `I2V_MODE`, `TTS_MODE` (strictly gitignored; never printed or logged).
3. **Strict 2026 GA Models:**
   - `gemini-3-pro-image`: `cast_sheet.png` and `thumbnail.png`
   - `gemini-3.1-flash-image`: Tier 1 & Tier 2 keyframes (always referencing `[styles/balsa_style_anchor.png, episode/cast/cast_sheet.png]`)
   - `gemini-omni-1.2-flash`: Automated Tier 1 I2V (`I2V_MODE=gemini_omni`)
4. **Hardware Flags:** Always enforce `--low-memory-mode` (`hyperframes render`) and `--workers 1` (`lemo-opuscar`).

---

## Step 1 — Audio Spine + Checkpoint A Stills & Human Sign-Off Gate

Author `engine_v3/episodes/<slug>/episode_manifest.json` (`cast`, `dialogue`, `shots`, `shared_math`, `huds`, `audio_plan`).

### 1A. Build Locked Multi-Voice Audio Spine
```powershell
.\.venv\Scripts\python.exe -m engine_v3.scripts.build_audio_spine --slug <slug>
```
- Enforces **Zero Voice-Swap Guarantee**: every `character_id` (`narrator`, `hero`, `foil`) locks to ONE `voice_id` across all lines (runtime assertion fails immediately on mismatch).
- `TTS_MODE=hybrid` uses local Kokoro for `narrator` and ElevenLabs (`eleven_v3` / `eleven_multilingual_v2`) for quoted character dialogue, with automatic deterministic Kokoro fallback when offline.
- Pads every line head/tail (`>= 30ms`), trims final dead tail `<= 0.04s`, runs Whisper ASR (`>= 0.90`), WhisperX forced alignment (`audio/captions.json`), builds 4-act score (minor-key crisis percussion + `1.2–1.6s` Act 3 climax dropout) + anti-repeat SFX, and writes `review/voice_audition.mp3`.

### 1B. Generate Cast Sheet, Keyframes & Checkpoint A Contact Sheet
```powershell
.\.venv\Scripts\python.exe -m engine_v3.scripts.generate_cast_and_stills --slug <slug>
```
- Generates `cast/cast_sheet.png` (`gemini-3-pro-image`) and Tier 1/2 `keyframes/<shot_id>.png` (`gemini-3.1-flash-image`).
- Builds `review/keyframes_contact_sheet.png` with translucent red safe-zone lines (`top: 265px`, `bottom: 690px`).
- **Pauses by default (`--pause-at-checkpoint-a`)** BEFORE spending I2V credits!
- Inspect `review/keyframes_contact_sheet.png` and listen to `review/voice_audition.mp3`.
- To regenerate only specific shots without re-billing approved stills:
  ```powershell
  .\.venv\Scripts\python.exe -m engine_v3.scripts.generate_cast_and_stills --slug <slug> --only-shots shot_05,shot_12
  ```
- Once happy, approve Checkpoint A:
  ```powershell
  .\.venv\Scripts\python.exe -m engine_v3.scripts.generate_cast_and_stills --slug <slug> --approve
  ```

---

## Step 2 — Tier 1 I2V Animation, Thumbnail, Composite Render & Binary QA

### 2A. Animate Tier 1 Hero Shots (`gemini_omni` OR `flow_handoff`)
```powershell
.\.venv\Scripts\python.exe -m engine_v3.scripts.animate_hero_shots --slug <slug>
```
- **`I2V_MODE=gemini_omni`:** Calls `gemini-omni-1.2-flash`, strips native audio, normalizes to `1080x1920 @ 30fps`.
- **`I2V_MODE=flow_handoff`:** Exports keyframes + exact copy-paste `review/flow_prompts.md` for `flow.google.com`. Drop downloaded clips into `i2v_clips/<shot_id>.mp4` and re-run `animate_hero_shots.py` to validate duration, strip native audio, and normalize to `1080x1920 @ 30fps`.

### 2B. Prepare Sparkle-Healed Cover Thumbnail
```powershell
.\.venv\Scripts\python.exe -m engine_v3.scripts.prepare_thumbnail --slug <slug> --src <path_to_cover_png>
```

### 2C. Compile HyperFrames Master, Check, Render (`--low-memory-mode`) & Master (`-14 LUFS`)
```powershell
.\.venv\Scripts\python.exe -m engine_v3.scripts.compose_episode --slug <slug> --out out/<slug>.mp4
```

### 2D. Run Deterministic Binary PASS/FAIL QA Suite
```powershell
.\.venv\Scripts\python.exe -m engine_v3.scripts.validate_v3_short --slug <slug> --mp4 out/<slug>.mp4
```
Verifies all 6 binary gates (`voice_cast_integrity`, `word_coverage`, `zero_ghost_captions`, `audio_clipping_guard`, `math_state_parity`, `visual_integrity`) and generates:
- `out/<slug>_contact_sheet.png`
- `engine_v3/episodes/<slug>/qa/hook_strip.png` (`0:00.0–0:01.2`)
- `engine_v3/episodes/<slug>/qa/transition_01_strip.png` ...
- `engine_v3/episodes/<slug>/qa/last5_strip.png` (confirming exact 3 trailing unobstructed thumbnail frames).
