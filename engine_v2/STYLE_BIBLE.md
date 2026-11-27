# Balsa 3D v2 — Style & Pipeline Bible (HyperFrames + Lemo-Opuscar Hybrid)

## Visual Identity
- **Canvas**: Vertical `1080x1920`, `30 fps`, H.264 + AAC (`-14 LUFS`, `-1.6 dBTP` true peak ceiling).
- **Palette**: Deep nocturnal navy/teal (`#071329`, `#0f2942`), warm amber/gold (`#facc15`, `#f59e0b`), warning crimson (`#ef4444`), and clean slate/ivory (`#f8fafc`).
- **3D & Mixed-Media Layers**:
  - **Character & Diorama Acting**: Either existing `yt-shorts-engine` R3F rigs or Lemo-Opuscar `Three.js` miniature dioramas with GTAO contact shadows, spiral DoF, bloom, and vignette (`core/three/post.js`).
  - **Maps, Radar & Archives**: Lemo-Opuscar Canvas/WebGL2 CRT scenes rendered at `--size 1080x1920 --fps 30`.
  - **Telemetry, Force Charts, Counters & Captions**: Modular HyperFrames HTML/CSS/SVG + GSAP sub-compositions (`compositions/*.html`).

## Non-Negotiable Shorts Invariants
1. **0.3s Teaser Hook (`0.00–0.30s`)** bridged into Shot 1 with a subtle snap/riser SFX (`< -3 dBFS`, no masking of the first word).
2. **Shorts Safe Zone**: Captions centered inside `bottom >= 680px` (~35% from bottom) with clear left/right margins (`left >= 120px`, `right >= 160px`), never colliding with the bottom metadata bar or right action column.
3. **Strict Sentence-Boundary Captions**: Caption chunks never span `.`, `!`, `?` or visual cuts (`regex [.!?]\s+\S+ == 0`).
4. **Preflight Gates**: Always verify `npx hyperframes check` and `-14 LUFS` loudness measurement before delivery.

## Upstream Attribution
- Video & audio tooling integrates modules and patterns from **Lemo-Opuscar** (`github.com/lemomo-ai/lemo-opuscar`, local `$HOME/lemo-opuscar`) and **HeyGen HyperFrames** (`github.com/heygen-com/hyperframes`).
