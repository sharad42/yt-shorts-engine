import React from "react";
import { CalculateMetadataFunction, Composition, staticFile } from "remotion";
import { MainShort, MainShortProps } from "./MainShort";
import { Stage3DOnly } from "./Stage3DOnly";
import { CaptionsSchema, SceneData, SceneSchema } from "./types/scene";

const DEFAULT_CAPTIONS = {
  fps: 30,
  durationSeconds: 30,
  durationInFrames: 900,
  words: [{ word: "Loading", start: 0, end: 0.5, startFrame: 0, endFrame: 15 }],
};

const DEFAULT_SCENE: SceneData = {
  fps: 30,
  bgmTrack: "cinematic_tension_bgm.wav",
  bgmVolume: 0.14,
  shots: [
    {
      id: "default-shot",
      startFrame: 0,
      endFrame: 900,
      environment: "fortress_battlements",
      lighting: {
        skyTop: "#060B1E",
        skyBottom: "#172554",
        fogColor: "#0F172A",
        fogDensity: 0.025,
        moonVisible: true,
        sunriseProgress: 0,
      },
      camera: {
        from: [0, 2.8, 8.5],
        to: [0.6, 2.6, 7.2],
        lookAtFrom: [0, 1.4, 0],
        lookAtTo: [0, 1.4, 0],
        fov: 48,
      },
      actors: [
        {
          id: "general-default",
          role: "general",
          mood: "thinking",
          action: "idle_breathe",
          startPos: [0, 0, 0],
          endPos: [0, 0, 0],
          rotationY: 0,
        },
      ],
    },
  ],
};

const calculateMetadata: CalculateMetadataFunction<MainShortProps> = async ({ props }) => {
  // Support isolated per-episode props overrides via `--props` without overwriting shared public/scene.json
  if (props?.scene && props.scene.shots?.[0]?.id && props.scene.shots[0].id !== "default-shot") {
    const scene = SceneSchema.parse(props.scene);
    const captions = props.captions
      ? CaptionsSchema.parse(props.captions)
      : { ...DEFAULT_CAPTIONS, durationInFrames: scene.shots[scene.shots.length - 1].endFrame };
    const extraThumbFrames = scene.appendThumbnailFrames && scene.thumbnailFile ? 3 : 0;
    const maxShotEnd = scene.shots[scene.shots.length - 1].endFrame;
    return {
      durationInFrames: Math.max(captions.durationInFrames, maxShotEnd) + extraThumbFrames,
      fps: scene.fps ?? 30,
      width: 1080,
      height: 1920,
      props: { captions, scene },
    };
  }

  const [captionsRes, sceneRes] = await Promise.all([
    fetch(staticFile("audio/captions.json")),
    fetch(staticFile("scene.json")),
  ]);

  if (!captionsRes.ok) {
    throw new Error(`Failed to fetch audio/captions.json: ${captionsRes.status}`);
  }
  if (!sceneRes.ok) {
    throw new Error(`Failed to fetch scene.json: ${sceneRes.status}`);
  }

  const captions = CaptionsSchema.parse(await captionsRes.json());
  const scene = SceneSchema.parse(await sceneRes.json());
  const extraThumbFrames =
    scene.appendThumbnailFrames && scene.thumbnailFile ? 3 : 0;

  return {
    durationInFrames: captions.durationInFrames + extraThumbFrames,
    fps: captions.fps,
    width: 1080,
    height: 1920,
    props: {
      captions,
      scene,
    },
  };
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="MainShort"
        component={MainShort}
        durationInFrames={900}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{
          captions: DEFAULT_CAPTIONS,
          scene: DEFAULT_SCENE,
        }}
        calculateMetadata={calculateMetadata}
      />
      <Composition
        id="Stage3DOnly"
        component={Stage3DOnly}
        durationInFrames={900}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{
          captions: DEFAULT_CAPTIONS,
          scene: DEFAULT_SCENE,
        }}
        calculateMetadata={calculateMetadata}
      />
    </>
  );
};
