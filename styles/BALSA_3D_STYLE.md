# Balsa 3D — Official Channel Style & Pipeline Bible

> **Channel Identity:** Low-poly 3D animated true stories across **history, finance, and business** rendered at vertical `1080x1920`, `30 fps`, H.264 + AAC (`-14 LUFS`, true peak `<= -1.0 dBTP`).
> **Architecture:** Hybrid **Path B** compositor — **HeyGen HyperFrames** handles timeline assembly, GSAP HUDs, animated finance/comparison graphics, safe-zone karaoke captions, and pre-render checks; **`yt-shorts-engine` (`Stage3DOnly`)** renders all 3D character acting and diorama footage; **Lemo-Opuscar** renders stylized 2D Canvas/WebGL2 tactical maps, radars, blueprints, and archival inserts (`1080x1920 @ 30fps`) and supplies `DIRECTOR.md` craft & `-14 LUFS` audio mastering standards.

---

## 1. Non-Negotiable Visual & Pipeline Rules

### Rule 1 — Real 3D Character Pipeline Only (No Throwaway Placeholders)
- **All** 3D character acting, crowd reactions, ship/vehicle exterior scenes, and diorama worlds composited inside HyperFrames **MUST** come from `yt-shorts-engine` (`Stage3DOnly` Remotion composition -> clean caption-free `1080x1920` MP4 clips).
- Use the studio's real low-poly toon-outlined rigs (`Actor3D`, `Crowd3D`, `Props3D`, `Environments3D`): crisp `#090D16` outlines, articulated limbs, detailed uniforms/hats/expressions, and rich world props matching `sample_v1_baseline_10s.mp4`.
- **NEVER** author simplified, armless, outline-free "bowling pin" placeholder meshes in standalone HTML/Three.js files inside `engine_v2/`.

### Rule 2 — Zero Photorealistic Bloom or DoF Wash on Toon 3D
- **NEVER** run Path A's `post.js` `UnrealBloomPass` or Depth-of-Field blur over `yt-shorts-engine` toon-shaded 3D renders (Bloom blows out searchlight cones and fog gradients into flat yellow haze).
- Preserve clean cel/low-poly flat shading, crisp black ink outlines, distinct horizon/mist separation, and high-contrast nocturnal or sunrise lighting directly from `Stage3DOnly`.

### Rule 3 — 60/40 Mixed-Media Balance & Zero Empty 9:16 Dead Space
- **Episode Shot Split:** Aim for **~60% expressive low-poly 3D acting/world shots** (`Stage3DOnly`) paired with **~40% HyperFrames/Lemo pattern-interrupt inserts** (tactical naval radars, animated maps, rising financial/force-ratio bar charts, historical counters).
- **No Empty 9:16 Voids:** Never mount an isolated stat card in the top third over >25% empty dark-grid background. Always ground cards in one of two full-frame vertical layouts:
  1. **Preferred — Frosted/Glassmorphic Editorial Overlay:** Full-bleed `1080x1920` `Stage3DOnly` footage in the background with a smooth dark gradient scrim on the upper ~42% (`rgba(4, 11, 22, 0.90) -> 0`) + subtle contrast darkening behind captions, placing animated stat/bar cards cleanly in the upper safe sky zone (`top: 265px`) while keeping characters/sailors 100% unobstructed below.
  2. **Alternative — Clean Split Frame:** Top ~44% editorial graphic panel separated by a crisp `#FACC15` amber divider rule over a bottom ~56% framed `Stage3DOnly` video viewport.

---

## 2. Hard YouTube Shorts Formatting Invariants

- **Palette & Typography:** Deep nocturnal navy/teal (`#060914`, `#071329`, `#0F2942`), warm amber/gold highlights (`#FACC15`, `#F59E0B`), urgent crimson alerts (`#EF4444`), and `#F8FAFC` foreground copy. Bundled offline fonts: `Montserrat` (`800/900`) and `JetBrains Mono` (`700`), all reading text `>= 28px`.
- **0.3s Opening Hook:** `0.00–0.30s` teaser flash into Shot 1 bridged with a subtle riser/whoosh (`< -3 dBFS`, no masking of the first spoken word).
- **Safe Zones (9:16 Portrait):**
  - Top HUD badges & editorial stat cards stay inside **`top >= 265px`**, **`left >= 120px`**, **`right >= 200px`** (clear of Shorts top bar & right action buttons).
  - Captions stay horizontally centered inside the **30–35% bottom safe zone** (`bottom >= 685px`, `left: 165px`, `right: 205px`), `font-size >= 48px`, `#FFFFFF` + `#FACC15` active-word pop with heavy `#000000` stroke (`8px`) and drop shadow for crisp legibility over bright/busy 3D decks.
- **Strict Sentence-Boundary Captions:** Caption chunks must NEVER span sentence-ending punctuation (`.`, `!`, `?`) or cut across shot transitions (`regex [.!?]\s+\S+ == 0`).
- **Audio & Loudness Spine:** `input/script.txt` → Kokoro/ElevenLabs TTS (`scripts/generate_audio.py`) → Whisper pronunciation check → WhisperX alignment (`scripts/align_audio.py`) → speech-ducked bed/BGM + cut-aligned SFX → final 2-pass mastering to **`-14.0 LUFS ± 1.0 LU`** with true peak **`< -0.5 dBFS`** (`target TP -1.6 dBTP`).
- **Zero Double Captions:** All imported `Stage3DOnly` 3D clips MUST be rendered completely free of Remotion captions or Remotion callouts; HyperFrames owns 100% of caption and HUD layers.
- **Trailing Thumbnail Frame Slot (Optional End Cover):** When enabled for full episodes, append `3` clean frames (`~0.10s`) of `assets/thumbnail.png` with zero captions or end-card text and smooth audio taper.
