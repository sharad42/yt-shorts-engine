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
- **0.3s Opening Hook (or Instant Action Hook #2 Beat):** Open mid-motion (`0.00s` crash-zoom / teaser impact -> immediate camera whip into beat 2) bridged with a transient SFX hit (`< -3 dBFS`, no masking of the first spoken syllable).

### Rule 4 — Continuous 1-Second Kinetic Camera Rig & Whip-Bridges (Zero Static Holds > 1.0s)
- **Zero Static Holds (> 1.0s Forbidden):** No shot (3D acting, crowd, Lemo map, or ledger/chart insert) may hold a locked camera for longer than `1.0s`. Every `1.0–1.5s` story beat executes a readable camera move — ease-out push-in, whip pull-back, lateral dolly, `8°–15°` orbital arc, vertical tilt reveal, or crash-zoom spring overshoot — maintaining continuous velocity across 2-second dialogue lines.
- **Stage3DOnly Kinetic Camera Rig (`useFrame` Damped Spring + Cubic-Bezier Keyframes):** `Stage3DOnly` evaluates multi-waypoint `camera.keyframes` (`pos`, `lookAt`, `fov`, optional `roll` Dutch tilt & cubic-bezier easing) plus `@react-three/fiber` `useFrame` spring damping so 3D camera motion curves never flatten out at midpoint. (V1 `Stage3D.tsx` and `MainShort.tsx` stay frozen for backward compatibility.)
- **Foreground Parallax Depth Staging:** Every hero 3D shot stages foreground props close to the lens (`barrels`, `flasks`, `cash stacks`, `crate corners`, `desk edges`) so every lateral dolly or orbit yields unmistakable 3D depth separation.
- **Scene-to-Scene Camera Whip Bridges:**
  - *Within shared 3D environments:* Bridge consecutive beats with `0.18–0.25s` velocity-matched 3D whip-pans or lateral dollies.
  - *Across distinct locations/inserts (`engine_v2` HyperFrames GSAP):* Bridge consecutive clips with `0.15–0.22s` directional whip-pans, vertical dives, or crash-zooms overlapping by `+2` frames (`~0.067s`) on alternating `z-index` layers and synced to transition whoosh SFX — guaranteeing **0 black frames** at `.3333`/`.6667` boundaries.
- **Kinetic 2D Maps, Charts & Ledgers:** 2D vector maps (crisp SVG/Path coastlines — never crude 5-point polygons) and accounting ledgers MUST continuously pan, tilt, and zoom to track moving shipping routes, climbing ledger figures, or plunger-to-scale whips, grounded over dimmed moving 3D footage rather than flat empty voids.
- **Safe Zones (9:16 Portrait):**
  - Top HUD badges & editorial stat cards stay inside **`top >= 265px`**, **`left >= 120px`**, **`right >= 200px`** (clear of Shorts top bar & right action buttons).
  - Captions stay horizontally centered inside the **30–35% bottom safe zone** (`bottom >= 685px`, `left: 165px`, `right: 205px`), `font-size >= 48px`, `#FFFFFF` + `#FACC15` active-word pop with heavy `#000000` stroke (`8px`) and drop shadow for crisp legibility over bright/busy 3D decks.
- **Strict Sentence-Boundary Captions:** Caption chunks must NEVER span sentence-ending punctuation (`.`, `!`, `?`) or cut across shot transitions (`regex [.!?]\s+\S+ == 0`).
- **Audio, Character Dialogue Separation & Loudness Spine:** `input/script.txt` → Multi-voice Kokoro TTS (narrator preset e.g. `am_adam` + distinct character presets e.g. `am_onyx`/`bm_george`/`am_fenrir` + formant/EQ separation + `0.10–0.15s` pre-pause on quoted dialogue) → Whisper pronunciation check (`asr_check.py >= 0.90`) → WhisperX alignment (`scripts/align_audio.py`) → 4-act dynamic sidechain-ducked score (including a true Act 3 climax score dropout) + cut/whip-aligned SFX → 2-pass mastering to **`-14.0 LUFS ± 1.0 LU`**, true peak **`< -0.5 dBFS`** (`target TP -1.6 dBTP`).
- **Zero Double Captions:** All imported `Stage3DOnly` 3D clips MUST be rendered completely free of Remotion captions or Remotion callouts; HyperFrames owns 100% of caption and HUD layers (plus a 20–30% dark gradient contrast scrim behind bottom safe-zone captions).
- **Trailing High-CTR Cover Thumbnail (Final 3 Frames):** Full episodes append `3` clean frames (`0.10s` at `30fps`) of a custom `Stage3DOnly` + HyperFrames `1080x1920` episode thumbnail (`assets/<slug>_thumbnail.png`, or clean custom attachment) with **zero captions and zero HUD overlays** and a click-free audio tail (`< 0.04s` dead trailing silence on the final spoken loop word before the `0.10s` tail).


---

## Path B Engine v2 Upgraded Defaults (Workstreams 1–4)

- **3D Rigging & Acting (`video-engine/src/components/`):**
  - Strictly shoulder-parented FK/IK arm/hand groups in `Actor3D.tsx` + `PropInteractionController.ts` (`slide_across_desk`, `slam_prop`, `hold_sign`, `hold_ledger`) prevent wrist detachment and floor/desk clipping (`clampFloorAndDeskBounds`).
  - Declarative `ReactionPoseLibrary` (`ReactionPoses.ts`) + `poseBeats` support `smirk`, `furious_slam`, `jaw_drop`, `sweat_panic`, `mocking_laugh`, `eyebrow_squash` with squash-and-stretch eye overlays and cheek blush.
  - `Environments3D.tsx` provides modular genre room kits (`lab`, `executive_office`, `warehouse_dock`, `trading_floor`, `courtroom`, `street_alley`) keeping chalkboards strictly in `lab`; `Stage3DOnly.tsx` enforces continuous camera drift and `foregroundSlots` depth parallax (`desk_edge`, `barrel`, `coins`, `bookshelf`, `flasks`, `crate`).
- **Compositor, Transitions & Global Maps (`engine_v2/lib/`):**
  - `transitions.js` (`BalsaTransitions.addCameraBridge`) adds `0.18s` whip/zoom bridges with `4%` physical overshoot settle and `1.10` scale bleed (zero black edge seams).
  - `hud_presets.css` enforces `bottom: 690px` captions with `28%` gradient `.balsa-cap-scrim` and upper-zone `.balsa-hud-zone` glass cards (`top: 292px`, `font-size: 28px`, `backdrop-filter: blur(12px)`).
  - `maps/bezier_world_map.js` + `lemo_scenes/_templates/curved_world_map/` provide global curved cubic-Bezier continents across North/South America, UK/Ireland, Europe, Africa, Asia, and Australia.
  - `prepare_thumbnail.py` enforces `assets/<EPISODE_SLUG>_thumbnail.png` `1080x1920` crop + automatic bottom-right corner sparkle inpainting (`heal_corner_sparkle`).
- **Audio & QA (`engine_v2/audio_engine/`, `engine_v2/scripts/`):**
  - `generate_episode_audio.py` + `asr_check.py` auto-assign multi-voice character presets to quoted speech (`0.12-0.14s` pre-pause), verify pronunciation (`match_ratio >= 0.90` + homograph warnings), and trim trailing silence (`<= 0.04s`).
  - `score_and_sfx.py` provides `synthesize_4act_score` (including Act 3 dropout), `AntiRepeatSfxPicker`, and two-pass `-14 LUFS` `master_ep_audio_lufs`.
  - `validate_scene_v2.py` and `validate_v2_short.py` enforce 0 dropped words, `>= 0.18s` word visibility, 0 black frames, `<= 1.0s` static holds, `-14 LUFS ± 1.0 LU`, and visual strip extraction.
