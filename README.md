# yt-shorts-engine — Branch: `feat/caperbox-lean-v3`

This branch contains the complete **Caperbox Lean v3 (`engine_v3/`)** hybrid YouTube Shorts pipeline (`1080x1920`, `30 fps`, `-14.0 LUFS`), alongside the `engine_v2/` HyperFrames/Lemo-Opuscar pipeline and `v1` Remotion (`video-engine/`) 3D engine.

---

## 1. Prerequisites & Environment

- **Python**: `.venv\Scripts\python.exe` (with `opencv-python`, `numpy`, `scipy`, `pillow`, `soundfile`, `python-dotenv`, `elevenlabs`, `whisperx`, etc.)
- **Node.js + HyperFrames**: `npx hyperframes@0.9.102` (used with `--low-memory-mode`)
- **FFmpeg / FFprobe**: On `PATH`
- **Root `.env`** (gitignored):
  ```env
  ELEVENLABS_API_KEY=...
  ```

---

## 2. Using `engine_v3` (Caperbox Lean v3 — Recommended)

`engine_v3` uses **zero paid image/video APIs**: keyframes are generated manually in **Gemini Pro**, optional Shot 1 motion is generated in **Google Flow**, and voice is synthesized via **ElevenLabs (`eleven_v4`)**.

### Step 1 — Author Episode Manifest
Create `engine_v3/episodes/<slug>/episode_manifest.json` (see `engine_v3/episodes/ep01_five_tire_timmy/episode_manifest.json` for the full schema: `cast`, `dialogue`, `shared_math`, `shots`, `hero_prop_appearance`).

### Step 2 — Export Gemini & Google Flow Prompt Pack
```powershell
.\.venv\Scripts\python.exe -m engine_v3.export_prompts --slug <slug>
```
Generates:
- `engine_v3/episodes/<slug>/review/gemini_image_prompts.md` (16:9 Cast Sheet + all 9:16 Tier 1/2 keyframe prompts)
- `engine_v3/episodes/<slug>/review/shot_01_flow_prompt.txt` (Shot 1 Image-to-Video prompt)
- Ensures `styles/caperbox_style_anchor.png` exists.

### Step 3 — Drop Manual Visuals & Ingest / Heal Watermarks
1. Save Cast Sheet to `engine_v3/episodes/<slug>/cast/cast_sheet.png`.
2. Save Tier 1/2 keyframes to `engine_v3/episodes/<slug>/keyframes/shot_XX.png`.
3. *(Optional)* Save 3s Google Flow Shot 1 clip to `engine_v3/episodes/<slug>/hook_flow.mp4`.
4. Run ingest, `1080x1920` crop/scale, corner-sparkle watermark healing, and contact-sheet generation:
```powershell
.\.venv\Scripts\python.exe -m engine_v3.ingest_stills --slug <slug>
```

#### Standalone Corner-Watermark Healing for Any Video (`_heal_video_corner_sparkle`)
To clean a bottom-right Gemini/Flow 4-point star watermark from any `.mp4` while preserving resolution, FPS, and audio:
```powershell
.\.venv\Scripts\python.exe -c "from pathlib import Path; from engine_v3.ingest_stills import _heal_video_corner_sparkle; _heal_video_corner_sparkle(Path('in.mp4'), Path('out.mp4'), preserve_audio=True)"
```

#### Standalone Thumbnail Prep & Sparkle Heal
```powershell
.\.venv\Scripts\python.exe -m engine_v3.prepare_thumbnail --slug <slug>
```

### Step 4 — Build Audio Spine, WhisperX Alignment, 4-Act BGM & -14 LUFS Master
```powershell
.\.venv\Scripts\python.exe -m engine_v3.build_audio --slug <slug>
```
*(Add `--skip-asr` to skip WhisperX pronunciation verification.)*

### Step 5 — Render Composite Video (HyperFrames)
```powershell
cd engine_v3/episodes/<slug>
npx hyperframes@0.9.102 render --low-memory-mode
```

### Step 6 — Run Binary QA & Validation Gates
```powershell
.\.venv\Scripts\python.exe -m engine_v3.validate_v3 --slug <slug> --run-asr
# Self-test negative validation gates:
.\.venv\Scripts\python.exe -m engine_v3.validate_v3 --negative-tests
```

---

## 3. Using `engine_v2` & `v1` on This Branch

- **`engine_v2` (HyperFrames + Lemo-Opuscar + Remotion `Stage3DOnly`)**:
  - `.\.venv\Scripts\python.exe engine_v2\scripts\generate_episode_audio.py --slug <slug> --script <path>`
  - `.\.venv\Scripts\python.exe engine_v2\scripts\prepare_episode.py ...`
  - `.\.venv\Scripts\python.exe engine_v2\scripts\validate_v2_short.py ...`
- **`v1` (`scripts/` + `video-engine/`)**:
  - `.\.venv\Scripts\python.exe scripts\build_video.py`
  - `.\.venv\Scripts\python.exe scripts\validate_scene.py`
