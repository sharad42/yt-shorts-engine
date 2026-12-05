import { CharacterMood, PoseBeat, ReactionPosePreset } from "../types/scene";

export interface JointPoseState {
  bodyY: number;
  torsoLeanX: number;
  torsoTwistY: number;
  headNodX: number;
  headTurnY: number;
  headRollZ: number;
  lArmX: number;
  lArmZ: number;
  lElbowX: number;
  rArmX: number;
  rArmZ: number;
  rElbowX: number;
  blushIntensity: number;
  blushColor: string;
  sweatIntensity: number;
  effectiveMood?: CharacterMood;
  activePose?: ReactionPosePreset;
}

interface PoseTemplate {
  bodyY: number;
  torsoLeanX: number;
  torsoTwistY: number;
  headNodX: number;
  headTurnY: number;
  headRollZ: number;
  lArmX: number;
  lArmZ: number;
  lElbowX: number;
  rArmX: number;
  rArmZ: number;
  rElbowX: number;
  blushIntensity: number;
  blushColor: string;
  sweatIntensity: number;
  mappedMood: CharacterMood;
  oscFreq: number;
  oscAmp: number;
  slamDownbeat?: boolean;
}

/**
 * Reusable comedic & dramatic Balsa 3D character acting presets for Path B shots.
 * Keeps facial style, blush tinting, sweat beads, and FK shoulder/elbow posture synchronized.
 */
export const REACTION_POSE_LIBRARY: Record<ReactionPosePreset, PoseTemplate> = {
  smirk: {
    bodyY: 0.0,
    torsoLeanX: -0.06,
    torsoTwistY: 0.14,
    headNodX: -0.04,
    headTurnY: 0.12,
    headRollZ: -0.08,
    lArmX: -0.28,
    lArmZ: -0.26,
    lElbowX: -0.35,
    rArmX: -0.45,
    rArmZ: 0.24,
    rElbowX: -0.45,
    blushIntensity: 0.0,
    blushColor: "#FCD34D",
    sweatIntensity: 0.0,
    mappedMood: "smug",
    oscFreq: 0.14,
    oscAmp: 0.02,
  },
  furious_slam: {
    bodyY: -0.02,
    torsoLeanX: 0.26,
    torsoTwistY: -0.08,
    headNodX: 0.14,
    headTurnY: -0.06,
    headRollZ: 0.05,
    lArmX: -1.18,
    lArmZ: -0.22,
    lElbowX: -0.48,
    rArmX: -1.24,
    rArmZ: 0.22,
    rElbowX: -0.48,
    blushIntensity: 0.58,
    blushColor: "#EF4444",
    sweatIntensity: 0.2,
    mappedMood: "angry",
    oscFreq: 0.52,
    oscAmp: 0.045,
    slamDownbeat: true,
  },
  jaw_drop: {
    bodyY: 0.03,
    torsoLeanX: -0.18,
    torsoTwistY: 0.0,
    headNodX: -0.16,
    headTurnY: 0.0,
    headRollZ: 0.0,
    lArmX: -0.65,
    lArmZ: -0.48,
    lElbowX: -0.75,
    rArmX: -0.65,
    rArmZ: 0.48,
    rElbowX: -0.75,
    blushIntensity: 0.0,
    blushColor: "#FDE68A",
    sweatIntensity: 0.45,
    mappedMood: "shocked",
    oscFreq: 0.35,
    oscAmp: 0.025,
  },
  sweat_panic: {
    bodyY: 0.04,
    torsoLeanX: 0.08,
    torsoTwistY: 0.0,
    headNodX: -0.06,
    headTurnY: 0.0,
    headRollZ: 0.0,
    lArmX: -1.95,
    lArmZ: -0.58,
    lElbowX: -0.35,
    rArmX: -1.95,
    rArmZ: 0.58,
    rElbowX: -0.35,
    blushIntensity: 0.24,
    blushColor: "#FB7185",
    sweatIntensity: 1.0,
    mappedMood: "shocked",
    oscFreq: 0.62,
    oscAmp: 0.07,
  },
  mocking_laugh: {
    bodyY: 0.02,
    torsoLeanX: -0.28,
    torsoTwistY: 0.06,
    headNodX: -0.24,
    headTurnY: 0.08,
    headRollZ: -0.06,
    lArmX: -0.85,
    lArmZ: -0.52,
    lElbowX: -0.65,
    rArmX: -0.95,
    rArmZ: 0.45,
    rElbowX: -0.65,
    blushIntensity: 0.14,
    blushColor: "#FB923C",
    sweatIntensity: 0.0,
    mappedMood: "celebrating",
    oscFreq: 0.58,
    oscAmp: 0.055,
  },
  eyebrow_squash: {
    bodyY: 0.0,
    torsoLeanX: 0.12,
    torsoTwistY: -0.18,
    headNodX: 0.10,
    headTurnY: 0.20,
    headRollZ: 0.11,
    lArmX: -0.25,
    lArmZ: -0.22,
    lElbowX: -0.25,
    rArmX: -0.95,
    rArmZ: 0.15,
    rElbowX: -1.05,
    blushIntensity: 0.0,
    blushColor: "#FDE68A",
    sweatIntensity: 0.0,
    mappedMood: "thinking",
    oscFreq: 0.16,
    oscAmp: 0.015,
  },
};

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function springBlend(t: number): number {
  const u = Math.max(0, Math.min(1, t));
  if (u <= 0) return 0;
  if (u >= 1) return 1;
  const omega = 13.0;
  const zeta = 0.56;
  const omegaD = omega * Math.sqrt(1 - zeta * zeta);
  const resp =
    1 -
    Math.exp(-zeta * omega * u) *
      (Math.cos(omegaD * u) + ((zeta * omega) / omegaD) * Math.sin(omegaD * u));
  const tailFade = Math.max(0, Math.min(1, (1 - u) * 5));
  return u * (1 - tailFade) + resp * tailFade;
}

function samplePose(preset: ReactionPosePreset, frame: number, phase: number, localU: number): PoseTemplate & { dynamicBodyY: number } {
  const base = REACTION_POSE_LIBRARY[preset];
  const osc = Math.sin(frame * base.oscFreq + phase);
  const absOsc = Math.abs(osc);
  let rArmX = base.rArmX;
  let lArmX = base.lArmX;
  let torsoLeanX = base.torsoLeanX + osc * base.oscAmp * 1.4;
  let headTurnY = base.headTurnY;
  let torsoTwistY = base.torsoTwistY;
  let bodyY = base.bodyY + absOsc * base.oscAmp;

  if (base.slamDownbeat) {
    // Wind-up (-0.9 rad above) -> forceful fist slam onto desk/podium + impact tremor
    const slamCyc = 0.5 - 0.5 * Math.cos(Math.min(1, localU * 1.45) * Math.PI * 2);
    rArmX = base.rArmX - 0.85 * Math.max(0, 1 - slamCyc * 1.3);
    lArmX = base.lArmX - 0.85 * Math.max(0, 1 - slamCyc * 1.3);
    torsoLeanX = base.torsoLeanX * slamCyc - 0.08 * (1 - slamCyc);
    bodyY += Math.max(0, Math.sin(frame * 0.9) * 0.025);
  } else if (preset === "sweat_panic") {
    lArmX = base.lArmX + osc * 0.45;
    rArmX = base.rArmX - osc * 0.45;
    torsoTwistY = Math.sin(frame * 0.48 + phase) * 0.22;
    headTurnY = Math.sin(frame * 0.56 + phase) * 0.25;
  } else if (preset === "mocking_laugh") {
    rArmX = base.rArmX + osc * 0.22;
    lArmX = base.lArmX + Math.cos(frame * 0.52 + phase) * 0.28;
  }

  return {
    ...base,
    torsoLeanX,
    torsoTwistY,
    headTurnY,
    lArmX,
    rArmX,
    dynamicBodyY: bodyY,
  };
}

/**
 * Evaluate deterministic reaction pose (and optional multi-beat blending across a shot).
 * Returns null if neither `pose` nor `poseBeats` is configured (preserving v1 behavior).
 */
export function evaluateReactionPose(
  pose: ReactionPosePreset | undefined,
  poseBeats: PoseBeat[] | undefined,
  blendFrames: number,
  frame: number,
  shotStartFrame: number,
  shotEndFrame: number,
  phase: number
): JointPoseState | null {
  if (!pose && (!poseBeats || poseBeats.length === 0)) {
    return null;
  }

  const durFrames = Math.max(1, shotEndFrame - shotStartFrame);
  const rawU = Math.max(0, Math.min(1, (frame - shotStartFrame) / durFrames));

  if (!poseBeats || poseBeats.length === 0) {
    const s = samplePose(pose!, frame, phase, rawU);
    return {
      bodyY: s.dynamicBodyY,
      torsoLeanX: s.torsoLeanX,
      torsoTwistY: s.torsoTwistY,
      headNodX: s.headNodX,
      headTurnY: s.headTurnY,
      headRollZ: s.headRollZ,
      lArmX: s.lArmX,
      lArmZ: s.lArmZ,
      lElbowX: s.lElbowX,
      rArmX: s.rArmX,
      rArmZ: s.rArmZ,
      rElbowX: s.rElbowX,
      blushIntensity: s.blushIntensity,
      blushColor: s.blushColor,
      sweatIntensity: s.sweatIntensity,
      effectiveMood: s.mappedMood,
      activePose: pose!,
    };
  }

  const sorted = [...poseBeats].sort((a, b) => a.u - b.u);
  let activeIdx = 0;
  for (let i = 0; i < sorted.length; i++) {
    if (rawU >= sorted[i].u) activeIdx = i;
  }

  const currBeat = sorted[activeIdx];
  const prevBeat = activeIdx > 0 ? sorted[activeIdx - 1] : currBeat;
  const blendU = Math.max(0.02, blendFrames / durFrames);
  const elapsedSinceBeat = rawU - currBeat.u;
  const t = activeIdx > 0 ? springBlend(elapsedSinceBeat / blendU) : 1.0;

  const pA = samplePose(prevBeat.pose, frame, phase, rawU);
  const pB = samplePose(currBeat.pose, frame, phase, Math.max(0, (rawU - currBeat.u) / Math.max(0.05, 1 - currBeat.u)));

  return {
    bodyY: lerp(pA.dynamicBodyY, pB.dynamicBodyY, t),
    torsoLeanX: lerp(pA.torsoLeanX, pB.torsoLeanX, t),
    torsoTwistY: lerp(pA.torsoTwistY, pB.torsoTwistY, t),
    headNodX: lerp(pA.headNodX, pB.headNodX, t),
    headTurnY: lerp(pA.headTurnY, pB.headTurnY, t),
    headRollZ: lerp(pA.headRollZ, pB.headRollZ, t),
    lArmX: lerp(pA.lArmX, pB.lArmX, t),
    lArmZ: lerp(pA.lArmZ, pB.lArmZ, t),
    lElbowX: lerp(pA.lElbowX, pB.lElbowX, t),
    rArmX: lerp(pA.rArmX, pB.rArmX, t),
    rArmZ: lerp(pA.rArmZ, pB.rArmZ, t),
    rElbowX: lerp(pA.rElbowX, pB.rElbowX, t),
    blushIntensity: lerp(pA.blushIntensity, pB.blushIntensity, t),
    blushColor: t >= 0.4 ? pB.blushColor : pA.blushColor,
    sweatIntensity: lerp(pA.sweatIntensity, pB.sweatIntensity, t),
    effectiveMood: currBeat.mood ?? pB.mappedMood,
    activePose: t >= 0.35 ? currBeat.pose : prevBeat.pose,
  };
}
