# yt-shorts-engine — Branch: `path-a`

This branch implements **Path A** — an enhanced **v1 Remotion + React Three Fiber (`video-engine/`)** pipeline with **Three.js Post-Processing** (`UnrealBloomPass` + `LemoGradeShader`), **Lemo B-roll** support, a **Whisper ASR pronunciation gate**, and **two-pass `-14 LUFS` loudness mastering + subtle film grain muxing**.

---

## 1. Prerequisites

- **Python**: `pip install -r requirements.txt` (or `.venv\Scripts\python.exe`)
- **Node.js**: `npm install` inside `video-engine/`
- **FFmpeg / FFprobe**: On `PATH`

---

## 2. Using Path A Functionalities Directly from Code

### A. Pre-Render Whisper ASR Pronunciation Gate (`scripts/asr_gate.py`)
Verify TTS audio against the expected script before rendering:
```powershell
.\.venv\Scripts\python.exe scripts\asr_gate.py --help
```

### B. Scene Validation with Lemo B-Roll Support (`scripts/validate_scene.py`)
Validates `video-engine/public/scene.json` (including `lemoBroll` fields in `video-engine/src/types/scene.ts`):
```powershell
.\.venv\Scripts\python.exe scripts\validate_scene.py
```

### C. Three.js Post-FX & Lemo B-Roll (`video-engine/`)
- `video-engine/src/components/PostFX3D.tsx`: `EffectComposer` with `UnrealBloomPass` and `LemoGradeShader` (vignette, warmth, contrast).
- `video-engine/src/components/Stage3D.tsx` & `video-engine/src/MainShort.tsx`: Integrates `PostFX3D` and Lemo B-roll overlays.

### D. Two-Pass `-14 LUFS` Mastering & Grain Muxer (`scripts/master_mux.py`)
Master any rendered video + audio to `-14 LUFS` with subtle film grain:
```powershell
.\.venv\Scripts\python.exe scripts\master_mux.py --help
```

### E. Full Path A Video Build (`scripts/build_video.py`)
```powershell
.\.venv\Scripts\python.exe scripts\build_video.py
```

### F. Post-Render Audit (`scripts/audit_video.py`)
```powershell
.\.venv\Scripts\python.exe scripts\audit_video.py
```
