import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { Stage3D } from "./components/Stage3D";
import { MainShortProps } from "./MainShort";

/**
 * Renders pure caption-free, callout-free, Bloom-free 3D shots directly from
 * scene.json so HyperFrames (Path B) can composite HUDs, charts, and captions cleanly.
 */
export const Stage3DOnly: React.FC<MainShortProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const activeShot =
    scene.shots.find((s) => frame >= s.startFrame && frame < s.endFrame) ??
    scene.shots[scene.shots.length - 1];

  return (
    <AbsoluteFill style={{ backgroundColor: "#060914", overflow: "hidden" }}>
      <Stage3D activeShot={activeShot} />
    </AbsoluteFill>
  );
};
