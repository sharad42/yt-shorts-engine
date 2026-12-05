# yt-shorts-engine — Branch: `path-b`

This branch implements the **Path B Hybrid Pipeline (`engine_v2/`)**, combining **Remotion `Stage3DOnly`** (caption-free, Bloom-free 3D acting clips), **Lemo-Opuscar** tactical/radar scenes, and **HyperFrames** (`index.html` + `hyperframes.json`) for HUDs, infographics, and captions, alongside the `v1` pipeline (`scripts/` + `video-engine/`).

---

## 1. Prerequisites

- **Python**: `.venv\Scripts\python.exe` (or `pip install -r requirements.txt`)
- **Node.js**: `npm install` inside `video-engine/` and `engine_v2/`
- **FFmpeg / FFprobe**: On `PATH`

---

## 2. Using `engine_v2` (Path B Hybrid Pipeline)

### Step 1 — Prepare Audio & WhisperX Captions
```powershell
.\.venv\Scripts\python.exe engine_v2\scripts\prepare_v2_pilot.py
```
Run pre-render ASR pronunciation check:
```powershell
.\.venv\Scripts\python.exe engine_v2\scripts\asr_check.py
```

### Step 2 — Export Pure 3D Acting Clips (`Stage3DOnly`)
Renders `video-engine/src/Stage3DOnly.tsx` (registered in `video-engine/src/Root.tsx`) without captions or Bloom:
```powershell
.\.venv\Scripts\python.exe engine_v2\scripts\export_v1_3d_clips.py
```

### Step 3 — Build & Composite Pilot Short (HyperFrames + Lemo Radar + `-14 LUFS`)
Composites `engine_v2/index.html`, `engine_v2/compositions/` (`captions.html`, `shot_01_hud.html`, `shot_02_hud.html`, `shot_03_infographic.html`), and `engine_v2/lemo_scenes/shot_02_radar/index.html`:
```powershell
.\.venv\Scripts\python.exe engine_v2\scripts\build_v2_pilot.py
```

### Step 4 — Validate Rendered Short (Gate 3)
Checks `ffprobe` streams, `loudnorm`, stereo PCM, captions, and frame strips:
```powershell
.\.venv\Scripts\python.exe engine_v2\scripts\validate_v2_short.py
```

---

## 3. Style & Agent Guidelines on `path-b`

- Style Bible & Guardrails: `styles/BALSA_3D_STYLE.md`, `engine_v2/STYLE_BIBLE.md`, `engine_v2/AGENTS.md`, `.agents/skills/balsa3d-director/SKILL.md`.
- `v1` Remotion pipeline (`scripts/build_video.py`, `scripts/validate_scene.py`, `scripts/audit_video.py`) also remains intact.
