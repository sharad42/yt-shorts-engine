import React, { useLayoutEffect } from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { SceneShot } from "./types/scene";
import { MainShortProps } from "./MainShort";
import { Actor3D } from "./components/Actor3D";
import { Crowd3D } from "./components/Crowd3D";
import { Environments3D } from "./components/Environments3D";
import { ForegroundParallaxSlot } from "./components/Props3D";

/**
 * Analytic underdamped spring response evaluated deterministically at normalized time t in [0, 1].
 * Delivers punchy viral crash-zoom / whip-settle overshoot (~7%) without mutating state across random seeks.
 */
function dampedSpringProgress(t: number, zeta = 0.50, omega = 15.0): number {
  const u = Math.max(0, Math.min(1, t));
  if (u <= 0) return 0;
  if (u >= 1) return 1;
  const omegaD = omega * Math.sqrt(Math.max(0.01, 1 - zeta * zeta));
  const decay = Math.exp(-zeta * omega * u);
  const tailFade = Math.max(0, Math.min(1, (1 - u) * 5));
  const resp = 1 - decay * (Math.cos(omegaD * u) + (zeta * omega / omegaD) * Math.sin(omegaD * u));
  return u * (1 - tailFade) + resp * tailFade;
}

function cubicEaseOutFast(t: number): number {
  const u = Math.max(0, Math.min(1, t));
  return 1 - Math.pow(1 - u, 2.65);
}

interface CamPose {
  cx: number;
  cy: number;
  cz: number;
  lx: number;
  ly: number;
  lz: number;
  fov: number;
  roll: number;
}

function evaluateKineticCamera(shot: SceneShot, frame: number): CamPose {
  const durFrames = Math.max(1, shot.endFrame - shot.startFrame);
  const rawU = Math.max(0, Math.min(1, (frame - shot.startFrame) / durFrames));
  const baseFov = shot.camera.fov ?? 48;

  let cx = shot.camera.from[0];
  let cy = shot.camera.from[1];
  let cz = shot.camera.from[2];
  let lx = shot.camera.lookAtFrom[0];
  let ly = shot.camera.lookAtFrom[1];
  let lz = shot.camera.lookAtFrom[2];
  let fov = baseFov;
  let roll = 0;

  const kfs = shot.camera.keyframes;
  if (kfs && kfs.length >= 2) {
    let segIdx = 0;
    for (let i = 0; i < kfs.length - 1; i++) {
      if (rawU >= kfs[i].u) segIdx = i;
    }
    const a = kfs[segIdx];
    const b = kfs[Math.min(kfs.length - 1, segIdx + 1)];
    const span = Math.max(0.0005, b.u - a.u);
    const localT = Math.max(0, Math.min(1, (rawU - a.u) / span));
    const e = b.spring ? dampedSpringProgress(localT) : Easing.bezier(0.16, 0.92, 0.28, 1.0)(localT);

    cx = a.pos[0] + (b.pos[0] - a.pos[0]) * e;
    cy = a.pos[1] + (b.pos[1] - a.pos[1]) * e;
    cz = a.pos[2] + (b.pos[2] - a.pos[2]) * e;
    lx = a.lookAt[0] + (b.lookAt[0] - a.lookAt[0]) * e;
    ly = a.lookAt[1] + (b.lookAt[1] - a.lookAt[1]) * e;
    lz = a.lookAt[2] + (b.lookAt[2] - a.lookAt[2]) * e;
    const fA = a.fov ?? baseFov;
    const fB = b.fov ?? baseFov;
    fov = fA + (fB - fA) * e;
    const rA = a.roll ?? 0;
    const rB = b.roll ?? 0;
    roll = rA + (rB - rA) * e;
  } else {
    const p = interpolate(rawU, [0, 1], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.bezier(0.22, 0.90, 0.30, 1.0),
    });
    // Guarantee non-static continuous kinetic drift even when 2-point shots set from == to
    const samePos =
      Math.hypot(
        shot.camera.to[0] - shot.camera.from[0],
        shot.camera.to[1] - shot.camera.from[1],
        shot.camera.to[2] - shot.camera.from[2]
      ) < 0.05;
    const autoDriftX = samePos ? Math.sin(rawU * Math.PI * 1.3) * 0.24 : 0;
    const autoPushZ = samePos ? -0.32 * p : 0;
    const arcBoost = Math.sin(rawU * Math.PI) * 0.24;
    cx = shot.camera.from[0] + (shot.camera.to[0] - shot.camera.from[0]) * p + arcBoost * 0.65 + autoDriftX;
    cy = shot.camera.from[1] + (shot.camera.to[1] - shot.camera.from[1]) * p + Math.sin(rawU * Math.PI * 0.8) * 0.05;
    cz = shot.camera.from[2] + (shot.camera.to[2] - shot.camera.from[2]) * p + autoPushZ;
    lx = shot.camera.lookAtFrom[0] + (shot.camera.lookAtTo[0] - shot.camera.lookAtFrom[0]) * p;
    ly = shot.camera.lookAtFrom[1] + (shot.camera.lookAtTo[1] - shot.camera.lookAtFrom[1]) * p;
    lz = shot.camera.lookAtFrom[2] + (shot.camera.lookAtTo[2] - shot.camera.lookAtFrom[2]) * p;
    fov = baseFov - Math.sin(rawU * Math.PI) * 2.2;
  }

  // Velocity-matched outbound whip-pan kick over the closing ~0.18s of shot
  const whip = shot.camera.whipOut ?? 0;
  if (Math.abs(whip) > 0.01) {
    const remSec = (shot.endFrame - frame) / 30;
    if (remSec < 0.18 && remSec >= 0) {
      const wp = cubicEaseOutFast(1 - remSec / 0.18);
      lx += whip * 3.8 * wp * wp;
      cx += whip * 0.85 * wp;
      roll += -whip * 0.06 * wp;
    }
  }

  // Organic micro handheld float + shock tremor
  const shake = shot.camera.shakeIntensity ?? 0;
  const microX = Math.sin(frame * 0.21) * 0.018 + (shake > 0 ? Math.sin(frame * 2.15) * shake * 0.42 : 0);
  const microY = Math.cos(frame * 0.27) * 0.014 + (shake > 0 ? Math.cos(frame * 2.65) * shake * 0.34 : 0);

  return {
    cx: cx + microX,
    cy: cy + microY,
    cz,
    lx,
    ly,
    lz,
    fov,
    roll,
  };
}

const KineticCameraRig: React.FC<{ shot: SceneShot; frame: number }> = ({ shot, frame }) => {
  const { camera } = useThree();

  const applyPose = () => {
    const pose = evaluateKineticCamera(shot, frame);
    if (camera instanceof THREE.PerspectiveCamera && Math.abs(camera.fov - pose.fov) > 0.02) {
      camera.fov = pose.fov;
      camera.updateProjectionMatrix();
    }
    camera.up.set(Math.sin(pose.roll), Math.cos(pose.roll), 0);
    camera.position.set(pose.cx, pose.cy, pose.cz);
    camera.lookAt(pose.lx, pose.ly, pose.lz);
  };

  useLayoutEffect(() => {
    applyPose();
  });

  // React Three Fiber useFrame ensures damped spring/keyframe transforms track every render tick
  useFrame(() => {
    applyPose();
  });

  return null;
};

/**
 * Renders pure caption-free, callout-free, Bloom-free 3D shots directly from
 * scene.json using our continuous 1-second KineticCameraRig for HyperFrames Path B.
 */
export const Stage3DOnly: React.FC<MainShortProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const activeShot =
    scene.shots.find((s) => frame >= s.startFrame && frame < s.endFrame) ??
    scene.shots[scene.shots.length - 1];

  return (
    <AbsoluteFill style={{ backgroundColor: "#060914", overflow: "hidden" }}>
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
          <KineticCameraRig shot={activeShot} frame={frame} />
          <Environments3D shot={activeShot} />

          {activeShot.foregroundSlots?.map((slot, sIdx) => (
            <ForegroundParallaxSlot
              key={`${activeShot.id}-fg-${sIdx}`}
              kind={slot.kind}
              side={slot.side}
              label={slot.label}
              scale={slot.scale}
            />
          ))}

          {activeShot.crowds?.map((crowd) => (
            <Crowd3D key={crowd.id} spec={crowd} />
          ))}

          {activeShot.actors.map((actor) => (
            <Actor3D
              key={actor.id}
              spec={actor}
              shotStartFrame={activeShot.startFrame}
              shotEndFrame={activeShot.endFrame}
            />
          ))}
        </ThreeCanvas>
      </div>
    </AbsoluteFill>
  );
};
