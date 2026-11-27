# `yt-code-studio` V2 — Daily Production Manual

Welcome to **yt-code-studio V2**: a multi-actor 2.5D/3D cinematic YouTube Shorts (1080×1920, 30fps, H.264) engine inspired by *Study with Figaro*. Powered by Remotion, Three.js (`@remotion/three`), Kokoro TTS, WhisperX, and FFmpeg.

---

## 1. Daily 4-Step Workflow to Create a New Video

### Step 1: Write Your Narration Script
Edit `input/script.txt` with **95–135 words** of punchy, visual sentences (aim for 35–45 seconds total). Write sentences that can be **literally acted out in 3D**—one visual beat every 2.5–4.0 seconds.

### Step 2: Generate Voiceover & Word Timestamps
Synthesize free local narration with Kokoro TTS and force-align exact word frames with WhisperX (using `--script` to lock exact spelling):

**Windows (PowerShell):**
```powershell
.venv\Scripts\python.exe scripts/generate_audio.py --script input/script.txt --out video-engine/public/audio/voice.wav --engine kokoro --speed 1.12
.venv\Scripts\python.exe scripts/align_audio.py --audio video-engine/public/audio/voice.wav --out video-engine/public/audio/captions.json --script input/script.txt
```

**macOS / Linux (bash):**
```bash
.venv/bin/python scripts/generate_audio.py --script input/script.txt --out video-engine/public/audio/voice.wav --engine kokoro --speed 1.12
.venv/bin/python scripts/align_audio.py --audio video-engine/public/audio/voice.wav --out video-engine/public/audio/captions.json --script input/script.txt
```

### Step 3: Direct the 10–14 Shot `scene.json` with AI
1. Open `scripts/director_prompt.md` and copy everything under **SYSTEM PROMPT**.
2. Paste it into Antigravity (or Claude/Gemini/ChatGPT) followed by the contents of `video-engine/public/audio/captions.json`.
3. Save the generated JSON into `video-engine/public/scene.json`.
4. Validate every enum, frame boundary, and SFX path:
   ```powershell
   .venv\Scripts\python.exe scripts/validate_scene.py video-engine/public/scene.json
   ```

### Step 4: Render & Inspect the Auto-Generated Contact Sheet
Run the single-command builder (pass `--skip-tts --skip-align` since you already ran Step 2):
```powershell
.venv\Scripts\python.exe scripts/build_video.py --script input/script.txt --scene video-engine/public/scene.json --out out/my_episode.mp4 --skip-tts --skip-align
```
Or run everything end-to-end from scratch in one command:
```powershell
.venv\Scripts\python.exe scripts/build_video.py --script input/script.txt --scene video-engine/public/scene.json --out out/my_episode.mp4
```
When the render finishes, `build_video.py` automatically audits the MP4 (`ffprobe`, variance, and motion deltas) and generates **`out/my_episode_contact_sheet.png`** (a 4×3 grid showing every shot). Open that PNG first to inspect framing, lighting, and captions before uploading!

---

## 2. Complete Visual Catalog (`scene.json` Reference)

### Environments (`shots[].environment`)
| Environment | Visual Set & Built-In Props |
| :--- | :--- |
| `"fortress_battlements"` | Stone rampart deck, crenellations, flickering wall braziers, empty arrow racks, dark river & distant campfires |
| `"enemy_camp_shore"` | Riverside shore, crimson military tents, crackling campfires, arrow racks, river edge |
| `"war_room_tent"` | Crimson command tent interior, hanging blue banners, wooden tactical river map table with miniature tokens, oil lamps |
| `"river_fog_fleet"` | Rippling dark river, drifting layered mist, moonlit sky, 20 wooden riverboats packed with straw dummies & bow lanterns |
| `"boat_deck_closeup"` | Rocking foreground planked boat deck, 3 giant red-and-gold war drums with shockwaves, background straw dummies |
| `"arrow_storm_volley"` | Split foggy river battle with 12+ boats under fire, distant burning shore campfires, parabolic arrow volleys |
| `"sunrise_river_return"` | Dynamic golden-amber sunrise sky, sunlit rippling river, clearing fog, 20 returning boats bristling with impaled arrows |
| `"stone_fortress_wall"` | Reusable stone castle wall + ground courtyard + campfires for future historical episodes |
| `"finance_hills"` | Daylight green rolling hills backdrop for future finance/parable Shorts |

### Articulated Actor Roles (`shots[].actors[].role`)
| Role | Distinct Silhouette & Uniform |
| :--- | :--- |
| `"general"` | Blue & gold lamellar armor, flowing navy cape, steel/gold crested officer helmet with red plume, goatee |
| `"soldier"` | Cobalt blue tunic, steel bowl helmet, leather belt |
| `"drummer"` | Blue tunic, dark hair with crimson headband |
| `"enemy_general"` | Crimson & gold armor, dark cape, fierce horned black helmet, drooping mustache & beard |
| `"enemy_archer"` | Dark maroon tunic, conical steel archer hat, back arrow quiver |
| `"straw_dummy"` | Golden bundled straw body wrapped with brown twine, dark cloak, stitched X-eyes, conical hood |

### Moods, Actions & Held Props
- **`mood`**: `"neutral"` | `"shocked"` | `"angry"` | `"smug"` | `"thinking"` | `"celebrating"`
- **`action`**: `"idle_breathe"` | `"walk"` | `"run_flee"` | `"command_point"` | `"talk_gesticulate"` | `"beat_drum"` | `"draw_and_fire_bow"` | `"panic_flail"` | `"cheer_jump"` | `"row_oar"` | `"stand_still_dummy"`
- **`heldProp`**: `"none"` | `"bow"` | `"arrow"` | `"drumstick_pair"` | `"spear"` | `"sword"` | `"torch"` | `"scroll"` | `"cup"`
- Optional actor fields: `"scale": 1.0`, `"talking": true` (mouth animates!), `"impaledArrows": 10` (arrows embedded in torso).

### Instanced Crowds (`shots[].crowds[]`) & 3D FX (`shots[].fx[]`)
- **`crowds[].type`**: `"enemy_soldiers"` | `"enemy_archers"` | `"straw_dummies"` | `"friendly_soldiers"` | `"war_boats"`
- **`fx[].type`**: `"arrow_volley"` | `"floating_fog"` | `"water_ripples"` | `"fire_embers"` | `"drum_shockwaves"` | `"impaled_arrows"`

### Cinematic SFX & BGM (`video-engine/public/sfx/`)
- **BGM (`bgmTrack`)**: `"cinematic_tension_bgm.wav"`, `"ambient_tension.wav"`, `"upbeat_lofi.wav"`, `"none"`
- **Layered Shot SFX (`shots[].sfx[]`)**: `"war_drum_hit.wav"`, `"war_drum_loop.wav"`, `"arrow_volley.wav"`, `"arrow_thunk.wav"`, `"bow_draw.wav"`, `"river_fog_ambience.wav"`, `"crowd_panic.wav"`, `"victory_horn.wav"`, `"whoosh.wav"`, `"pop.wav"`, `"ding.wav"`, `"stamp.wav"`, `"riser.wav"`

### Copy-Paste Multi-Actor Shot Snippet
```json
{
  "id": "shot-05-war-drums-deck",
  "startFrame": 454,
  "endFrame": 546,
  "environment": "boat_deck_closeup",
  "lighting": {
    "skyTop": "#060B1E",
    "skyBottom": "#1E293B",
    "fogColor": "#475569",
    "fogDensity": 0.03,
    "moonVisible": true,
    "sunriseProgress": 0
  },
  "camera": {
    "from": [-1.2, 2.4, 5.8],
    "to": [1.0, 2.2, 4.9],
    "lookAtFrom": [0, 1.25, 0.8],
    "lookAtTo": [0, 1.35, 0.6],
    "fov": 48,
    "shakeIntensity": 0.12
  },
  "actors": [
    { "id": "drummer-1", "role": "drummer", "mood": "angry", "action": "beat_drum", "startPos": [0, 0.05, 1.05], "endPos": [0, 0.05, 1.05], "rotationY": 0, "heldProp": "drumstick_pair" },
    { "id": "general-1", "role": "general", "mood": "smug", "action": "idle_breathe", "startPos": [-0.05, 0.05, -0.85], "endPos": [-0.05, 0.05, -0.85], "rotationY": 0, "heldProp": "cup" }
  ],
  "fx": [{ "type": "floating_fog", "intensity": 1.0 }],
  "sfx": [{ "frameOffset": 0, "file": "war_drum_loop.wav", "volume": 0.72 }]
}
```

---

## 3. Preview & Fine-Tune Shots Visually in Remotion Studio

To scrub every frame, test camera moves, and live-reload edits to `scene.json`:
```powershell
cd video-engine; npm run dev
```
Or launch via the CLI:
```powershell
.venv\Scripts\python.exe scripts/build_video.py --skip-tts --skip-align --preview
```
Open the local URL printed in the terminal (`http://localhost:3000`) and select **`MainShort`**.

---

## 4. How to Add a Brand-New Custom Prop or 3D Environment

1. **New 3D Prop**: Add a React Three Fiber component to [Props3D.tsx](file:///C:/Users/shpa/yt-shorts-engine/video-engine/src/components/Props3D.tsx) (all motion must derive strictly from `useCurrentFrame()`, never `useFrame()` or `Math.random()`).
2. **New 3D Environment**:
   - Add a branch inside [Environments3D.tsx](file:///C:/Users/shpa/yt-shorts-engine/video-engine/src/components/Environments3D.tsx).
   - Register its name in `EnvironmentSchema` ([scene.ts](file:///C:/Users/shpa/yt-shorts-engine/video-engine/src/types/scene.ts)), `ENVIRONMENTS` ([validate_scene.py](file:///C:/Users/shpa/yt-shorts-engine/scripts/validate_scene.py)), and [director_prompt.md](file:///C:/Users/shpa/yt-shorts-engine/scripts/director_prompt.md).
3. **Shortcut Prompt for Antigravity**:
   > *"Add a new 3D environment named `snow_mountain_pass` in `Environments3D.tsx` (using Props3D and deterministic `frame` animation only) and register it across `scene.ts`, `validate_scene.py`, and `director_prompt.md`."*

---

## 5. Upgrade Voiceover (Kokoro → ElevenLabs) & Drop Custom SFX/BGM

### ElevenLabs Voiceover
1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Set `ELEVENLABS_API_KEY=...` and `ELEVENLABS_VOICE_ID=...` inside `.env`.
3. Build with `--engine elevenlabs`:
   ```powershell
   .venv\Scripts\python.exe scripts/build_video.py --script input/script.txt --scene video-engine/public/scene.json --out out/my_episode.mp4 --engine elevenlabs
   ```

### Custom Pixabay / YouTube Audio Library SFX & BGM
- Drop any `.wav` or `.mp3` file directly into **`video-engine/public/sfx/`** (for example, replace `cinematic_tension_bgm.wav` with your favorite track or add `epic_taiko.mp3`).
- Reference the exact filename in `scene.json`'s `bgmTrack` or `shots[].sfx[].file`.
- If regenerating synthesized defaults later, pass `--preserve-custom` so your custom files are never overwritten:
  ```powershell
  .venv\Scripts\python.exe scripts/generate_sfx.py --preserve-custom
  ```

---

## 6. Pre-Upload YouTube Shorts Checklist & Troubleshooting

### Pre-Upload Checklist
- [ ] Open `out/<name>_contact_sheet.png` — verify all 12 shots look distinct, crisp, and unobstructed.
- [ ] Check captions at `bottom: 360px` — zero glued words, zero overlap with YouTube Shorts bottom title (`< 320px`) or right action bar (`> 940px`).
- [ ] Confirm first 3 seconds have immediate camera motion and visual intrigue.
- [ ] Listen to the exported MP4 on phone speakers to confirm narration is loud and clear over BGM (`0.14` ducking) and SFX hits.

### Troubleshooting Guide
| Symptom | Cause & Fix |
| :--- | :--- |
| **Actor clipped off left/right edges** | 9:16 portrait (`0.5625` aspect) is narrow horizontally. Keep foreground `startPos[0]` within `[-1.5, +1.5]` when `camera.z` is `4.5–6.0`, or raise `fov` to `52`. |
| **Blank or pure-black frames** | Wrong WebGL backend. Pass `--gl=angle` on Windows/macOS or `--gl=swiftshader` on headless Linux. |
| **Missing/misspelled word in captions** | Always pass `--script input/script.txt` to `align_audio.py` (done automatically by `build_video.py`) to snap WhisperX tokens to your exact script text. |
| **SFX file error in `validate_scene.py`** | Ensure the exact `.wav`/`.mp3` filename exists inside `video-engine/public/sfx/`. |
| **Audio cuts off early** | Ensure the final shot's `endFrame` in `scene.json` equals `captions.durationInFrames + 15`. |
