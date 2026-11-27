import React, { useLayoutEffect } from "react";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import { Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import * as THREE from "three";
import { SceneShot } from "../types/scene";
import { Actor3D } from "./Actor3D";
import { Crowd3D } from "./Crowd3D";
import { Environments3D } from "./Environments3D";
import { PostFX3D } from "./PostFX3D";

interface Stage3DProps {
  activeShot: SceneShot;
}

const CameraRig: React.FC<{ shot: SceneShot; frame: number; isOpeningTeaser: boolean }> = ({
  shot,
  frame,
  isOpeningTeaser,
}) => {
  const { camera } = useThree();
  const progress = interpolate(
    frame,
    [shot.startFrame, shot.endFrame],
    [0, 1],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.inOut(Easing.cubic),
    }
  );

  const teaserProgress = isOpeningTeaser
    ? Math.max(0, Math.min(1, (frame - shot.startFrame) / 8))
    : 0;

  const cx = isOpeningTeaser
    ? interpolate(teaserProgress, [0, 1], [-4.2, -3.5])
    : interpolate(progress, [0, 1], [shot.camera.from[0], shot.camera.to[0]]);
  const cy = isOpeningTeaser
    ? interpolate(teaserProgress, [0, 1], [3.65, 3.35])
    : interpolate(progress, [0, 1], [shot.camera.from[1], shot.camera.to[1]]);
  const cz = isOpeningTeaser
    ? interpolate(teaserProgress, [0, 1], [7.8, 7.0])
    : interpolate(progress, [0, 1], [shot.camera.from[2], shot.camera.to[2]]);

  const lx = isOpeningTeaser
    ? 0
    : interpolate(progress, [0, 1], [shot.camera.lookAtFrom[0], shot.camera.lookAtTo[0]]);
  const ly = isOpeningTeaser
    ? 1.5
    : interpolate(progress, [0, 1], [shot.camera.lookAtFrom[1], shot.camera.lookAtTo[1]]);
  const lz = isOpeningTeaser
    ? -0.2
    : interpolate(progress, [0, 1], [shot.camera.lookAtFrom[2], shot.camera.lookAtTo[2]]);

  const shake = shot.camera.shakeIntensity ?? 0;
  const sx = shake > 0 ? Math.sin(frame * 1.9) * shake * 0.45 : 0;
  const sy = shake > 0 ? Math.cos(frame * 2.4) * shake * 0.35 : 0;

  useLayoutEffect(() => {
    if (camera instanceof THREE.PerspectiveCamera) {
      const targetFov = isOpeningTeaser ? 56 : (shot.camera.fov ?? 48);
      if (camera.fov !== targetFov) {
        camera.fov = targetFov;
      }
    }
    camera.position.set(cx + sx, cy + sy, cz);
    camera.lookAt(lx, ly, lz);
    camera.updateProjectionMatrix();
  }, [camera, cx, cy, cz, lx, ly, lz, sx, sy, shot.camera.fov, isOpeningTeaser]);

  return null;
};

export const Stage3D: React.FC<Stage3DProps> = ({ activeShot }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const isOpeningTeaser =
    activeShot.id === "shot-01-java-sea-trapped" && frame < activeShot.startFrame + 9;

  return (
    <div style={{ position: "absolute", inset: 0, width, height, zIndex: 1 }}>
      <ThreeCanvas
        width={width}
        height={height}
        camera={{
          fov: activeShot.camera.fov ?? 48,
          near: 0.1,
          far: 180,
          position: activeShot.camera.from,
        }}
      >
        <CameraRig shot={activeShot} frame={frame} isOpeningTeaser={isOpeningTeaser} />
        <Environments3D shot={activeShot} />

        {!isOpeningTeaser &&
          activeShot.crowds?.map((crowd) => (
            <Crowd3D key={crowd.id} spec={crowd} />
          ))}

        {!isOpeningTeaser &&
          activeShot.actors.map((actor) => (
            <Actor3D
              key={actor.id}
              spec={actor}
              shotStartFrame={activeShot.startFrame}
              shotEndFrame={activeShot.endFrame}
            />
          ))}

        <PostFX3D />
      </ThreeCanvas>
    </div>
  );
};
