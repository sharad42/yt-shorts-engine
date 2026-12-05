# Balsa 3D Path B — Episode 3+ Production Prompt Template

Copy and fill in the inputs below whenever producing a new vertical 1080x1920 30fps episode on branch `path-b`.

---

### EPISODE INPUTS
- **Episode Slug / Output Filename:** `<EPISODE_SLUG>` (final deliverable: `out/<EPISODE_SLUG>.mp4`)
- **Format & Target Duration:** `<Format A Paradox Bluff / Format B Documentary Explainer, ~45-65s>`
- **Cover Thumbnail Mode:** `<Choose ONE: "USE_FILE: assets/<EPISODE_SLUG>_thumbnail.png" OR "SKIP">`
- **Opening 0.3s Visual Teaser Spec:** `<Brief hook intrigue shot OR "NONE - open directly on Shot 1">`
- **Narration Script (`input/script.txt` or `engine_v2/episodes/<EPISODE_SLUG>/script.txt`):**
```txt
<Line-by-line narration; enclose spoken character quotes in "..." or add [voice:rival_gruff|boss_panicked|crowd_mock|hero_calm]>
```

---

### AUTONOMOUS PATH B WORKFLOW

1. **Non-Negotiable Safety & Hardware Flags:**
   - Never modify `v1` files (`scripts/`, `video-engine/src/MainShort.tsx`, `video-engine/src/components/Stage3D.tsx`, `KaraokeCaptions.tsx`, `out/sample_*`) or overwrite prior episode masters.
   - Always isolate work inside `engine_v2/episodes/<EPISODE_SLUG>/` via `--episode <EPISODE_SLUG>`.
   - Enforce hardware-safe concurrency: `--concurrency 2` (Remotion), `--workers 1` (Lemo), `--low-memory-mode` (HyperFrames).

2. **Pre-Flight Audio & Thumbnail Prep:**
   - Synthesize multi-voice Kokoro narration + WhisperX alignment + ASR verification (`match_ratio >= 0.90`, `<= 0.04s` loop tail):
     ```powershell
     .\.venv\Scripts\python.exe engine_v2\scripts\generate_episode_audio.py --slug <EPISODE_SLUG> --script <SCRIPT_PATH>
     ```
   - Generate 4-act dynamic BGM (`synthesize_4act_score` including explicit 1.2-1.6s Act 3 silence dropout when narrative has a climax beat) and diverse Foley/Whip stems (`AntiRepeatSfxPicker`).
   - Cover thumbnail ingest (only when `Cover Thumbnail Mode` is `USE_FILE`):
     ```powershell
     .\.venv\Scripts\python.exe engine_v2\scripts\prepare_thumbnail.py --slug <EPISODE_SLUG> --src <SRC_PATH>
     ```
     This center-crops cleanly to `1080x1920` and automatically corner-heals bottom-right AI watermarks via harmonic Laplace inpainting (`heal_corner_sparkle`).

3. **3D Acting Clips & Curved Lemo Maps:**
   - Build episode `scene.json` using Workstream 1 primitives:
     - Shoulder-parented FK/IK arm/hand chains & `PropInteractionController` (`slide_across_desk`, `slam_prop`, `hold_sign`, `hold_ledger`)
     - Declarative `ReactionPoseLibrary` + keyframed `poseBeats` (`smirk`, `furious_slam`, `jaw_drop`, `sweat_panic`, `mocking_laugh`, `eyebrow_squash`)
     - Genre room kits (`lab`, `executive_office`, `warehouse_dock`, `trading_floor`, `courtroom`, `street_alley`) and depth `foregroundSlots` (`desk_edge`, `barrel`, `coins`, `bookshelf`, `flasks`, `crate`)
   - Validate schema (`validate_scene_v2.py`) and export isolated `Stage3DOnly` clips (passes `--props`, leaves `video-engine/public/scene.json` untouched):
     ```powershell
     .\.venv\Scripts\python.exe engine_v2\scripts\validate_scene_v2.py --scene engine_v2\episodes\<EPISODE_SLUG>\scene.json
     .\.venv\Scripts\python.exe engine_v2\scripts\export_v1_3d_clips.py --episode <EPISODE_SLUG> --concurrency 2
     ```
   - Render any geographic/network explainer maps from the global cubic-Bezier Lemo template (`engine_v2/lemo_scenes/_templates/curved_world_map/`):
     ```powershell
     node <LEMO_HOME>\core\render\video.mjs engine_v2\lemo_scenes\_templates\curved_world_map --size 1080x1920 --fps 30 --workers 1 --q "region=atlantic&theme=teal&dur=3.0" --out engine_v2\episodes\<EPISODE_SLUG>\clips\lemo_map.mp4
     ```

4. **Gate 1 — Composition Assembly & Pre-Render Audit:**
   - Assemble HyperFrames `index.html`, zero-lag `.cap-scrim` (`bottom: 690px`) captions, upper-zone HUD cards (`top: 292px`), weighted whip/zoom transitions (`lib/transitions.js` with `4%` physical overshoot & `1.10` bleed), and optional 3-frame thumbnail tail:
     ```powershell
     .\.venv\Scripts\python.exe engine_v2\scripts\prepare_episode.py --slug <EPISODE_SLUG> --manifest engine_v2\episodes\<EPISODE_SLUG>\manifest.json --thumbnail <USE_FILE_OR_SKIP>
     .\.venv\Scripts\python.exe engine_v2\scripts\validate_v2_short.py --slug <EPISODE_SLUG> --gate1-only
     Push-Location engine_v2\episodes\<EPISODE_SLUG>; npx --yes hyperframes@0.9.102 check --no-cache --strict --safe-zone shorts; Pop-Location
     ```

5. **Gate 2 — Full Render & `-14 LUFS` Master:**
   - Render from `engine_v2\episodes\<EPISODE_SLUG>` via `hyperframes render --low-memory-mode --fps 30 --output ..\..\..\out\<EPISODE_SLUG>.mp4` and run two-pass linear loudnorm (`master_ep_audio_lufs` targeting `-14.0 LUFS`, `TP <= -1.6 dBTP`, `48kHz` stereo AAC).

6. **Gate 3 — Full Post-Render QA & Visual Inspection:**
   - Run full MP4 QA (drops, caption bounds/lag, zero black frames, `<=1.0s` max static hold, `-14 LUFS ± 1.0`, Act 3 dropout check, contact sheet, last-5-frames strip, and transition midpoints):
     ```powershell
     .\.venv\Scripts\python.exe engine_v2\scripts\validate_v2_short.py --slug <EPISODE_SLUG> --mp4 out\<EPISODE_SLUG>.mp4 --sheet out\<EPISODE_SLUG>_contact_sheet.png
     ```
   - Inspect generated contact sheet, transition midpoints, and `last5_strip.png` via `read_file`. Repeat Gate 1 -> Gate 3 up to 3 passes until 100% PASS.
