# yt-shorts-engine — Branch: `main` (v1 Baseline)

This branch contains the **v1 Remotion + React Three Fiber + Kokoro/WhisperX** YouTube Shorts production pipeline (`1080x1920`, `30 fps`).

---

## 1. Prerequisites

- **Python**: `pip install -r requirements.txt`
- **Node.js**: `npm install` inside `video-engine/`
- **FFmpeg / FFprobe**: On `PATH`
- **Environment**: Copy `.env.example` to `.env` if using any external keys.

---

## 2. Using `v1` Functionalities Directly from Code

### A. Input Script
Place your narration script in `input/script.txt`.

### B. Audio, Alignment & SFX (`scripts/`)
1. **Generate TTS Narration (Kokoro)**:
   ```powershell
   python scripts/generate_audio.py
   ```
2. **Word-Level Forced Alignment (WhisperX)**:
   ```powershell
   python scripts/align_audio.py
   ```
   Outputs `video-engine/public/audio/captions.json`.
3. **Generate Procedural SFX & BGM**:
   ```powershell
   python scripts/generate_sfx.py
   ```
   Outputs `.wav` assets to `video-engine/public/sfx/`.

### C. Scene Validation & Video Build
1. **Validate `video-engine/public/scene.json`**:
   ```powershell
   python scripts/validate_scene.py
   ```
2. **Build Full Video** (audio + alignment + Remotion render):
   ```powershell
   python scripts/build_video.py
   ```
   Or run the daily production wrapper:
   ```powershell
   python scripts/daily_produce.py
   ```
3. **Post-Render Video Audit**:
   ```powershell
   python scripts/audit_video.py
   ```

### D. Remotion 3D Studio (`video-engine/`)
Launch Remotion Studio to preview or render `MainShort` (`video-engine/src/MainShort.tsx`, `Stage3D.tsx`, `Actor3D.tsx`, `Crowd3D.tsx`, `Environments3D.tsx`, `Props3D.tsx`, `KaraokeCaptions.tsx`) directly:
```powershell
cd video-engine
npx remotion studio
```
