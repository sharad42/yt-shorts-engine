# yt-shorts-engine — Branch: `feat/engine-v3-hybrid`

> **Note:** This branch was created from `path-b` (`998a112`) as the staging point for the v3 hybrid pipeline. The full `engine_v3/` Caperbox Lean v3 implementation lives on **`feat/caperbox-lean-v3`**. On `feat/engine-v3-hybrid`, the `engine_v2/` (HyperFrames + Lemo-Opuscar + Remotion `Stage3DOnly`) and `v1` (`scripts/` + `video-engine/`) pipelines are available.

---

## 1. Prerequisites

- **Python**: `.venv\Scripts\python.exe` (or `pip install -r requirements.txt`)
- **Node.js**: `npm install` inside `video-engine/` and `engine_v2/`
- **FFmpeg / FFprobe**: On `PATH`

---

## 2. Using `engine_v2` (Path B Hybrid Pipeline)

`engine_v2` combines **Remotion `Stage3DOnly`** (caption-free/Bloom-free 3D acting clips), **Lemo-Opuscar** tactical/radar scenes, and **HyperFrames** (`index.html` + `hyperframes.json`) for HUDs, infographics, and captions.

### Step 1 — Prepare Audio & WhisperX Captions
```powershell
.\.venv\Scripts\python.exe engine_v2\scripts\prepare_v2_pilot.py
```
Optional ASR pronunciation check:
```powershell
.\.venv\Scripts\python.exe engine_v2\scripts\asr_check.py
```

### Step 2 — Export Pure 3D Acting Clips (`Stage3DOnly`)
```powershell
.\.venv\Scripts\python.exe engine_v2\scripts\export_v1_3d_clips.py
```

### Step 3 — Build & Composite Pilot Short (HyperFrames + `-14 LUFS` Mux)
```powershell
.\.venv\Scripts\python.exe engine_v2\scripts\build_v2_pilot.py
```

### Step 4 — Validate Rendered Short (Gate 3)
```powershell
.\.venv\Scripts\python.exe engine_v2\scripts\validate_v2_short.py
```

---

## 3. Using `v1` (`scripts/` + `video-engine/`)

- Generate voice + alignment + SFX + Remotion render:
  ```powershell
  .\.venv\Scripts\python.exe scripts\build_video.py
  ```
- Validate `video-engine/public/scene.json`:
  ```powershell
  .\.venv\Scripts\python.exe scripts\validate_scene.py
  ```
- Audit rendered `.mp4`:
  ```powershell
  .\.venv\Scripts\python.exe scripts\audit_video.py
  ```
