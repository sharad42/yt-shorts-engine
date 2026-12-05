import { PropInteractionSpec } from "../types/scene";

export interface ShoulderChainPose {
  armX: number;
  armZ: number;
  elbowX: number;
  wristX: number;
  wristY: number;
  attachedProp?: {
    kind: "desk_note" | "ledger" | "sign";
    label: string;
    worldClearY: number;
  };
}

export interface FloorDeskBoundsResult {
  bodyY: number;
  lArmX: number;
  rArmX: number;
}

/**
 * Clamp character root lift and shoulder reach angles so boots NEVER penetrate floorY
 * and wrists/hands/held-props NEVER clip below deskSurfaceY during slams or slides.
 */
export function clampFloorAndDeskBounds(params: {
  baseY: number;
  bodyY: number;
  lArmX: number;
  rArmX: number;
  scale: number;
  floorY?: number;
  deskSurfaceY?: number;
}): FloorDeskBoundsResult {
  const floorY = params.floorY ?? 0.0;
  const minRootBodyY = floorY - params.baseY;
  const safeBodyY = Math.max(minRootBodyY, params.bodyY);

  let safeLArmX = params.lArmX;
  let safeRArmX = params.rArmX;

  if (params.deskSurfaceY !== undefined) {
    // Shoulder pivot rests around baseY + safeBodyY + 1.20 * scale.
    // Extended arm length ~0.46m; prevent downward pitch into desk top surface.
    const shoulderWorldY = params.baseY + safeBodyY + 1.20 * params.scale;
    const armLen = 0.46 * params.scale;
    const minHandY = params.deskSurfaceY + 0.04;
    if (shoulderWorldY - armLen < minHandY) {
      const cosLim = Math.max(-0.98, Math.min(0.98, (shoulderWorldY - minHandY) / armLen));
      const maxDownAngle = Math.acos(cosLim); // angle away from straight down (0) -> lifted forward (-PI/2)
      const maxPermittedDown = -maxDownAngle * 0.42;
      safeLArmX = Math.min(safeLArmX, maxPermittedDown);
      safeRArmX = Math.min(safeRArmX, maxPermittedDown);
    }
  }

  return {
    bodyY: safeBodyY,
    lArmX: safeLArmX,
    rArmX: safeRArmX,
  };
}

/**
 * Strict shoulder-parented FK/IK solver for close-up prop interactions.
 * Keeps upper arm -> forearm -> gloved wrist -> prop physically locked together
 * inside the shoulder joint hierarchy so wrists NEVER detach or float off-body.
 */
export function evaluatePropInteraction(
  interaction: PropInteractionSpec | undefined,
  u: number
): ShoulderChainPose | null {
  if (!interaction) return null;

  const sU = interaction.startU ?? 0.0;
  const eU = interaction.endU ?? 0.45;
  const localP = Math.max(0, Math.min(1, (u - sU) / Math.max(0.01, eU - sU)));
  const easeOut = 1 - Math.pow(1 - localP, 2.8);

  if (interaction.type === "slide_across_desk") {
    // Sweep right shoulder from cocked back (-0.65 -> -1.28 rad) across desk toward target
    // while extending elbow smoothly from -0.78 -> -0.18 rad so the hand pushes horizontally.
    const retractP = Math.max(0, Math.min(1, (u - eU) / 0.18));
    const tx = interaction.targetOffset?.[0] ?? -0.35;
    return {
      armX: -0.68 - 0.62 * easeOut + 0.55 * retractP,
      armZ: 0.24 - 0.42 * easeOut * Math.sign(tx || -1) * -0.5,
      elbowX: -0.82 + 0.62 * easeOut - 0.35 * retractP,
      wristX: 0.32 - 0.24 * easeOut,
      wristY: 0.12 * (1 - easeOut),
      attachedProp:
        u <= eU + 0.06
          ? {
              kind: "desk_note",
              label: interaction.propLabel ?? "CUT MORE!",
              worldClearY: 0.04,
            }
          : undefined,
    };
  }

  if (interaction.type === "slam_prop") {
    const raiseP = Math.min(1, localP * 2.2);
    const dropP = Math.max(0, Math.min(1, (localP - 0.45) / 0.3));
    return {
      armX: -0.95 - 0.95 * raiseP + 1.05 * dropP,
      armZ: 0.14,
      elbowX: -0.55 + 0.25 * dropP,
      wristX: 0.15,
      wristY: 0.0,
      attachedProp: {
        kind: "ledger",
        label: interaction.propLabel ?? "TARIFF",
        worldClearY: 0.05,
      },
    };
  }

  if (interaction.type === "hold_sign") {
    return {
      armX: -1.18 + Math.sin(u * Math.PI * 2) * 0.06,
      armZ: 0.22,
      elbowX: -0.45,
      wristX: 0.12,
      wristY: 0.0,
      attachedProp: {
        kind: "sign",
        label: interaction.propLabel ?? "CLOSED",
        worldClearY: 0.08,
      },
    };
  }

  // hold_ledger
  return {
    armX: -0.92,
    armZ: 0.18,
    elbowX: -0.62,
    wristX: 0.22,
    wristY: 0.0,
    attachedProp: {
      kind: "ledger",
      label: interaction.propLabel ?? "LEDGER",
      worldClearY: 0.05,
    },
  };
}
