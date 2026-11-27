import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { KaraokeCaptions } from "./components/KaraokeCaptions";
import { Stage3D } from "./components/Stage3D";
import { CaptionsData, SceneData } from "./types/scene";

export type MainShortProps = {
  captions: CaptionsData;
  scene: SceneData;
};

const CALLOUT_COLORS: Record<"gold" | "emerald" | "crimson", string> = {
  gold: "#FACC15",
  emerald: "#34D399",
  crimson: "#F87171",
};

export const MainShort: React.FC<MainShortProps> = ({ captions, scene }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const speechEnv = useMemo(() => {
    const total = Math.max(captions.durationInFrames + 16, 1200);
    const raw = new Float32Array(total);
    for (const w of captions.words) {
      const s = Math.max(0, w.startFrame - 2);
      const e = Math.min(total - 1, w.endFrame + 2);
      for (let i = s; i <= e; i++) {
        raw[i] = 1.0;
      }
    }
    // 5-frame (~167ms) smooth attack/release sidechain envelope
    const smooth = new Float32Array(total);
    for (let i = 0; i < total; i++) {
      let acc = 0;
      let cnt = 0;
      for (let k = -2; k <= 2; k++) {
        const idx = i + k;
        if (idx >= 0 && idx < total) {
          acc += raw[idx];
          cnt++;
        }
      }
      smooth[i] = cnt > 0 ? acc / cnt : 0;
    }
    return smooth;
  }, [captions]);

  const speechAt = (f: number): number => {
    const idx = Math.max(0, Math.min(speechEnv.length - 1, Math.round(f)));
    return speechEnv[idx] ?? 0;
  };

  const activeShot =
    scene.shots.find((s) => frame >= s.startFrame && frame < s.endFrame) ??
    scene.shots[scene.shots.length - 1];

  const showThumbnailOverlay =
    Boolean(scene.appendThumbnailFrames && scene.thumbnailFile) &&
    frame >= captions.durationInFrames;

  const callout = activeShot.callout;
  const calloutElapsed = Math.max(0, frame - activeShot.startFrame);
  const calloutSpring = callout
    ? spring({
        frame: calloutElapsed,
        fps,
        config: { damping: 11, stiffness: 220, mass: 0.6 },
      })
    : 0;
  const calloutOpacity = callout
    ? interpolate(calloutElapsed, [0, 6], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : 0;

  const bedTrack = scene.ambientBedTrack ?? "ocean_tension_bed.wav";
  const bedBase = scene.ambientBedVolume ?? 0.16;
  const bgmBase = scene.bgmVolume ?? 0.13;

  return (
    <AbsoluteFill style={{ backgroundColor: "#060914", overflow: "hidden" }}>
      {/* Narration Track (with -1.7 dB headroom trim for clean peak ceiling) */}
      <Audio src={staticFile("audio/voice.wav")} volume={0.82} />

      {/* Continuous Ocean/Tension Ambient Bed with Sidechain Speech Ducking */}
      {bedTrack !== "none" ? (
        <Audio
          src={staticFile(`sfx/${bedTrack}`)}
          volume={(f) => {
            const duck = 1.0 - 0.4 * speechAt(f);
            const fadeIn = f < 3 ? (f + 1) / 3 : 1.0;
            const endTaper = interpolate(
              f,
              [Math.max(0, durationInFrames - 4), durationInFrames - 1],
              [1.0, 0.22],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            );
            return bedBase * duck * fadeIn * endTaper;
          }}
          loop
        />
      ) : null}

      {/* Auto-Ducked Cinematic Background Music */}
      {scene.bgmTrack !== "none" ? (
        <Audio
          src={staticFile(`sfx/${scene.bgmTrack}`)}
          volume={(f) => {
            const duck = 1.0 - 0.44 * speechAt(f);
            const fadeIn = f < 3 ? (f + 1) / 3 : 1.0;
            const endTaper = interpolate(
              f,
              [Math.max(0, durationInFrames - 4), durationInFrames - 1],
              [1.0, 0.22],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            );
            return bgmBase * duck * fadeIn * endTaper;
          }}
          loop
        />
      ) : null}

      {/* Per-Shot Layered Cinematic Foley SFX with ~133ms-167ms Crossfades & Ducking */}
      {scene.shots.map((shot) =>
        (shot.sfx ?? []).map((cue, idx) => {
          const cueStart = shot.startFrame + cue.frameOffset;
          const remaining = Math.max(6, durationInFrames - cueStart);
          const defaultDur = Math.max(24, shot.endFrame - cueStart + 5);
          const seqDur = Math.min(remaining, cue.durationFrames ?? defaultDur, 110);
          if (seqDur < 4) return null;
          const baseVol = (cue.volume ?? 0.55) * 0.62;
          return (
            <Sequence
              key={`sfx-${shot.id}-${idx}-${cue.file}`}
              from={cueStart}
              durationInFrames={seqDur}
            >
              <Audio
                src={staticFile(`sfx/${cue.file}`)}
                volume={(localF) => {
                  const fadeIn = interpolate(localF, [0, 4], [0, 1], {
                    extrapolateLeft: "clamp",
                    extrapolateRight: "clamp",
                  });
                  const fadeOut = interpolate(
                    localF,
                    [Math.max(0, seqDur - 5), seqDur - 1],
                    [1, 0],
                    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
                  );
                  const duck = 1.0 - 0.35 * speechAt(cueStart + localF);
                  return baseVol * fadeIn * fadeOut * duck;
                }}
              />
            </Sequence>
          );
        })
      )}

      {/* Layer 1: Full-Screen 2.5D/3D World or Optional Lemo Mixed-Media B-Roll Clip */}
      {activeShot.mediaClip ? (
        <Sequence
          key={`clip-${activeShot.id}`}
          from={activeShot.startFrame}
          durationInFrames={Math.max(1, activeShot.endFrame - activeShot.startFrame)}
        >
          <AbsoluteFill style={{ zIndex: 1 }}>
            <OffthreadVideo
              src={staticFile(activeShot.mediaClip)}
              muted
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          </AbsoluteFill>
        </Sequence>
      ) : (
        <Stage3D activeShot={activeShot} />
      )}

      {/* Layer 2: Optional Diegetic Stat Callout (Hero Reveal Only) */}
      {callout && !showThumbnailOverlay ? (
        <div
          style={{
            position: "absolute",
            top: 230,
            left: 80,
            right: 100,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            pointerEvents: "none",
            zIndex: 35,
            opacity: calloutOpacity,
            transform: `scale(${(0.8 + 0.2 * calloutSpring).toFixed(4)})`,
          }}
        >
          <div
            style={{
              fontFamily: "'Montserrat', 'Inter', 'Arial Black', system-ui, sans-serif",
              fontWeight: 900,
              fontSize: 72,
              lineHeight: 1.05,
              textAlign: "center",
              textTransform: "uppercase",
              color: CALLOUT_COLORS[callout.color ?? "gold"],
              paintOrder: "stroke fill",
              WebkitTextStroke: "12px #000000",
              textShadow: "0 6px 0 #000000, 0 14px 28px rgba(0, 0, 0, 0.9)",
            }}
          >
            {callout.text}
          </div>
          {callout.subtext ? (
            <div
              style={{
                marginTop: 8,
                fontFamily: "'Montserrat', 'Inter', system-ui, sans-serif",
                fontWeight: 800,
                fontSize: 34,
                letterSpacing: "0.08em",
                textTransform: "uppercase",
                color: "#FFFFFF",
                paintOrder: "stroke fill",
                WebkitTextStroke: "6px #000000",
                textShadow: "0 3px 0 #000000",
              }}
            >
              {callout.subtext}
            </div>
          ) : null}
        </div>
      ) : null}

      {/* Layer 3: Crisp Safe-Zone Outlined Karaoke Captions */}
      {!showThumbnailOverlay ? (
        <KaraokeCaptions captions={captions} activeShot={activeShot} />
      ) : null}

      {/* Layer 4: Optional Trailing Thumbnail Frames (Disabled Unless Configured) */}
      {showThumbnailOverlay && scene.thumbnailFile ? (
        <AbsoluteFill style={{ zIndex: 100 }}>
          <Img
            src={staticFile(scene.thumbnailFile)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};
