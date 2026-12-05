import React, { useMemo } from "react";
import { Easing, interpolate, random, useCurrentFrame } from "remotion";
import * as THREE from "three";
import {
  ActorAction,
  ActorRole,
  ActorSpec,
  CharacterMood,
  HeldProp,
  ReactionPosePreset,
} from "../types/scene";
import { evaluateReactionPose } from "./ReactionPoses";
import {
  clampFloorAndDeskBounds,
  evaluatePropInteraction,
} from "./PropInteractionController";

const OUTLINE_COLOR = "#090D16";

// Bounded global cache for crisp 256x256 facial feature textures
const FACE_TEXTURE_CACHE = new Map<string, THREE.CanvasTexture>();

function getFaceTexture(
  role: ActorRole,
  mood: CharacterMood,
  blink: boolean,
  mouthState: 0 | 1 | 2,
  reactionPose?: ReactionPosePreset,
  blushIntensity: number = 0
): THREE.CanvasTexture {
  const key = `${role}|${mood}|${blink ? 1 : 0}|${mouthState}|${reactionPose ?? "none"}|${Math.round(blushIntensity * 10)}`;
  const existing = FACE_TEXTURE_CACHE.get(key);
  if (existing) {
    return existing;
  }

  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.clearRect(0, 0, 256, 256);

    // Optional crimson blush/rage gradient across upper face (used by furious_slam / sweat_panic)
    if (blushIntensity > 0.05) {
      const grad = ctx.createRadialGradient(128, 128, 12, 128, 128, 118);
      grad.addColorStop(0, `rgba(239, 68, 68, ${Math.min(0.68, blushIntensity * 0.72)})`);
      grad.addColorStop(1, "rgba(239, 68, 68, 0.0)");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, 256, 256);
    }

    if (role === "straw_dummy") {
      // Stitched burlap X-eyes & stitched twine mouth
      ctx.strokeStyle = "#451A03";
      ctx.lineWidth = 10;
      ctx.lineCap = "round";
      // Left X
      ctx.beginPath();
      ctx.moveTo(68, 96);
      ctx.lineTo(100, 128);
      ctx.moveTo(100, 96);
      ctx.lineTo(68, 128);
      // Right X
      ctx.moveTo(156, 96);
      ctx.lineTo(188, 128);
      ctx.moveTo(188, 96);
      ctx.lineTo(156, 128);
      ctx.stroke();

      // Burlap stitched line mouth
      ctx.beginPath();
      ctx.moveTo(88, 174);
      ctx.lineTo(168, 174);
      for (let sx = 98; sx <= 158; sx += 20) {
        ctx.moveTo(sx, 162);
        ctx.lineTo(sx, 186);
      }
      ctx.stroke();
    } else {
      ctx.lineCap = "round";
      ctx.lineJoin = "round";

      // Eyes
      const leftX = 86;
      const rightX = 170;
      const eyeY = 114;

      if (blink) {
        ctx.strokeStyle = OUTLINE_COLOR;
        ctx.lineWidth = 9;
        ctx.beginPath();
        ctx.moveTo(leftX - 18, eyeY);
        ctx.lineTo(leftX + 18, eyeY);
        ctx.moveTo(rightX - 18, eyeY);
        ctx.lineTo(rightX + 18, eyeY);
        ctx.stroke();
      } else if (reactionPose === "eyebrow_squash") {
        // Skeptical narrowed eye squint (one compressed, one attentive)
        for (const [idx, ex] of [leftX, rightX].entries()) {
          ctx.fillStyle = "#FFFFFF";
          ctx.strokeStyle = OUTLINE_COLOR;
          ctx.lineWidth = 6;
          ctx.beginPath();
          ctx.ellipse(ex, eyeY + (idx === 0 ? 3 : 0), 17, idx === 0 ? 8 : 13, 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.stroke();
          ctx.fillStyle = OUTLINE_COLOR;
          ctx.beginPath();
          ctx.arc(ex + 3, eyeY + (idx === 0 ? 3 : 0), 6.5, 0, Math.PI * 2);
          ctx.fill();
        }
      } else if (mood === "shocked" || reactionPose === "jaw_drop" || reactionPose === "sweat_panic") {
        for (const ex of [leftX, rightX]) {
          ctx.fillStyle = "#FFFFFF";
          ctx.strokeStyle = OUTLINE_COLOR;
          ctx.lineWidth = 7;
          ctx.beginPath();
          ctx.arc(ex, eyeY, reactionPose === "jaw_drop" ? 24 : 22, 0, Math.PI * 2);
          ctx.fill();
          ctx.stroke();

          ctx.fillStyle = OUTLINE_COLOR;
          ctx.beginPath();
          ctx.arc(ex, eyeY, 7, 0, Math.PI * 2);
          ctx.fill();
        }
      } else if (mood === "celebrating") {
        ctx.strokeStyle = OUTLINE_COLOR;
        ctx.lineWidth = 9;
        for (const ex of [leftX, rightX]) {
          ctx.beginPath();
          ctx.arc(ex, eyeY + 6, 16, Math.PI * 1.1, Math.PI * 1.9);
          ctx.stroke();
        }
      } else if (mood === "wink") {
        // Left eye open & sparkling, right eye playfully winked shut
        ctx.fillStyle = "#FFFFFF";
        ctx.strokeStyle = OUTLINE_COLOR;
        ctx.lineWidth = 6;
        ctx.beginPath();
        ctx.ellipse(leftX, eyeY, 17, 15, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = OUTLINE_COLOR;
        ctx.beginPath();
        ctx.arc(leftX + 2, eyeY, 8.5, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#FFFFFF";
        ctx.beginPath();
        ctx.arc(leftX - 3, eyeY - 4, 3.2, 0, Math.PI * 2);
        ctx.fill();

        ctx.strokeStyle = OUTLINE_COLOR;
        ctx.lineWidth = 9;
        ctx.beginPath();
        ctx.arc(rightX, eyeY + 4, 16, Math.PI * 1.12, Math.PI * 1.88);
        ctx.stroke();
      } else {
        for (const ex of [leftX, rightX]) {
          ctx.fillStyle = "#FFFFFF";
          ctx.strokeStyle = OUTLINE_COLOR;
          ctx.lineWidth = 6;
          ctx.beginPath();
          ctx.ellipse(
            ex,
            eyeY,
            17,
            mood === "smug" ? 11 : 17,
            0,
            0,
            Math.PI * 2
          );
          ctx.fill();
          ctx.stroke();

          ctx.fillStyle = OUTLINE_COLOR;
          ctx.beginPath();
          ctx.arc(ex + (mood === "smug" ? 3 : 0), eyeY, 8.5, 0, Math.PI * 2);
          ctx.fill();

          ctx.fillStyle = "#FFFFFF";
          ctx.beginPath();
          ctx.arc(ex - 4, eyeY - 4, 3.2, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // Eyebrows
      ctx.strokeStyle = OUTLINE_COLOR;
      ctx.lineWidth = 10;
      if (mood === "angry") {
        ctx.beginPath();
        ctx.moveTo(60, 74);
        ctx.lineTo(108, 92);
        ctx.moveTo(196, 74);
        ctx.lineTo(148, 92);
        ctx.stroke();
      } else if (mood === "shocked") {
        ctx.beginPath();
        ctx.moveTo(64, 72);
        ctx.quadraticCurveTo(86, 54, 108, 72);
        ctx.moveTo(148, 72);
        ctx.quadraticCurveTo(170, 54, 192, 72);
        ctx.stroke();
      } else if (mood === "thinking") {
        ctx.beginPath();
        ctx.moveTo(64, 82);
        ctx.lineTo(106, 82);
        ctx.moveTo(148, 74);
        ctx.quadraticCurveTo(170, 58, 192, 74);
        ctx.stroke();
      } else if (mood === "smug" || mood === "wink") {
        ctx.beginPath();
        ctx.moveTo(64, 82);
        ctx.quadraticCurveTo(86, 70, 106, 84);
        ctx.moveTo(148, 86);
        ctx.lineTo(192, 74);
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.moveTo(64, 80);
        ctx.quadraticCurveTo(86, 70, 106, 80);
        ctx.moveTo(148, 80);
        ctx.quadraticCurveTo(170, 70, 192, 80);
        ctx.stroke();
      }

      // Eyewear & sweat creases for 1900s industrial characters
      if (role === "herbert_dow") {
        ctx.strokeStyle = "#92400E";
        ctx.lineWidth = 4.5;
        ctx.beginPath();
        ctx.arc(86, 114, 24, 0, Math.PI * 2);
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(170, 114, 24, 0, Math.PI * 2);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(110, 114);
        ctx.lineTo(146, 114);
        ctx.stroke();
      } else if (role === "german_envoy" || role === "cartel_boss") {
        // Gold-rimmed monocle over right eye + chain line
        ctx.strokeStyle = "#D97706";
        ctx.lineWidth = 5;
        ctx.beginPath();
        ctx.arc(170, 114, 24, 0, Math.PI * 2);
        ctx.stroke();
        ctx.strokeStyle = "#FACC15";
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(194, 118);
        ctx.quadraticCurveTo(205, 148, 198, 176);
        ctx.stroke();
      }

      if (mood === "shocked" || reactionPose === "sweat_panic" || reactionPose === "jaw_drop") {
        // Classic cartoon brow sweat drop (plus secondary drop during panic)
        const drops = reactionPose === "sweat_panic" ? [[212, 68], [44, 78]] : [[212, 68]];
        for (const [dx, dy] of drops) {
          ctx.fillStyle = "#38BDF8";
          ctx.strokeStyle = OUTLINE_COLOR;
          ctx.lineWidth = 4;
          ctx.beginPath();
          ctx.moveTo(dx, dy);
          ctx.quadraticCurveTo(dx + 14, dy + 24, dx, dy + 34);
          ctx.quadraticCurveTo(dx - 14, dy + 24, dx, dy);
          ctx.fill();
          ctx.stroke();
        }
      }

      // Beard / mustache for general & enemy_general (drawn before mouth)
      if (role === "herbert_dow") {
        // Neat brown 1900s chemist mustache
        ctx.strokeStyle = "#451A03";
        ctx.lineWidth = 8;
        ctx.beginPath();
        ctx.moveTo(92, 166);
        ctx.quadraticCurveTo(110, 154, 128, 165);
        ctx.quadraticCurveTo(146, 154, 164, 166);
        ctx.stroke();
      } else if (role === "german_envoy") {
        // Sharp pointed dark envoy mustache
        ctx.strokeStyle = "#111827";
        ctx.lineWidth = 8;
        ctx.beginPath();
        ctx.moveTo(86, 162);
        ctx.quadraticCurveTo(110, 168, 128, 162);
        ctx.quadraticCurveTo(146, 168, 170, 162);
        ctx.stroke();
      } else if (role === "cartel_boss") {
        // Heavy silver-white imperial handlebar mustache
        ctx.strokeStyle = "#E2E8F0";
        ctx.lineWidth = 11;
        ctx.beginPath();
        ctx.moveTo(76, 160);
        ctx.quadraticCurveTo(106, 172, 128, 162);
        ctx.quadraticCurveTo(150, 172, 180, 160);
        ctx.stroke();
        ctx.strokeStyle = OUTLINE_COLOR;
        ctx.lineWidth = 2.5;
        ctx.stroke();
      } else if (role === "enemy_general") {
        // Thick fierce black chin beard & drooping warlord mustache
        ctx.fillStyle = "#111827";
        ctx.strokeStyle = OUTLINE_COLOR;
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.moveTo(74, 168);
        ctx.quadraticCurveTo(68, 238, 128, 248);
        ctx.quadraticCurveTo(188, 238, 182, 168);
        ctx.quadraticCurveTo(156, 182, 128, 178);
        ctx.quadraticCurveTo(100, 182, 74, 168);
        ctx.fill();
        ctx.stroke();

        // Drooping side mustache
        ctx.strokeStyle = "#090D16";
        ctx.lineWidth = 10;
        ctx.beginPath();
        ctx.moveTo(128, 166);
        ctx.quadraticCurveTo(96, 162, 82, 190);
        ctx.moveTo(128, 166);
        ctx.quadraticCurveTo(160, 162, 174, 190);
        ctx.stroke();
      } else if (role === "general") {
        // Refined goatee + mustache
        ctx.strokeStyle = "#1E293B";
        ctx.lineWidth = 6;
        ctx.beginPath();
        ctx.moveTo(98, 166);
        ctx.quadraticCurveTo(113, 159, 128, 166);
        ctx.quadraticCurveTo(143, 159, 158, 166);
        ctx.stroke();

        ctx.fillStyle = "#1E293B";
        ctx.beginPath();
        ctx.moveTo(116, 202);
        ctx.lineTo(140, 202);
        ctx.lineTo(128, 236);
        ctx.closePath();
        ctx.fill();
      } else if (role === "dutch_captain") {
        // Crisp naval commander mustache
        ctx.strokeStyle = "#334155";
        ctx.lineWidth = 8;
        ctx.beginPath();
        ctx.moveTo(94, 166);
        ctx.quadraticCurveTo(111, 156, 128, 165);
        ctx.quadraticCurveTo(145, 156, 162, 166);
        ctx.stroke();
      }

      // Mouth (drawn cleanly at chin height y=184, never looking like a nose)
      const mouthY = 184;
      ctx.strokeStyle = OUTLINE_COLOR;
      ctx.lineWidth = 7;
      if (mouthState > 0) {
        const openRx = mouthState === 2 ? 20 : 15;
        const openRy = mouthState === 2 ? 14 : 8;
        ctx.fillStyle = "#111827";
        ctx.beginPath();
        ctx.ellipse(128, mouthY, openRx, openRy, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      } else if (mood === "shocked") {
        ctx.fillStyle = "#111827";
        ctx.beginPath();
        ctx.roundRect(108, mouthY - 12, 40, 26, 11);
        ctx.fill();
        ctx.stroke();
        // Crisp upper teeth highlight
        ctx.fillStyle = "#FFFFFF";
        ctx.fillRect(116, mouthY - 9, 24, 5);
      } else if (mood === "angry") {
        ctx.fillStyle = "#FFFFFF";
        ctx.beginPath();
        ctx.moveTo(98, mouthY + 8);
        ctx.quadraticCurveTo(128, mouthY - 14, 158, mouthY + 8);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      } else if (mood === "smug" || mood === "wink") {
        ctx.beginPath();
        ctx.moveTo(100, mouthY);
        ctx.quadraticCurveTo(132, mouthY + 14, 160, mouthY - 8);
        ctx.stroke();
      } else if (mood === "celebrating") {
        ctx.fillStyle = "#DC2626";
        ctx.beginPath();
        ctx.moveTo(96, mouthY - 6);
        ctx.quadraticCurveTo(128, mouthY + 30, 160, mouthY - 6);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      } else if (mood === "thinking") {
        ctx.beginPath();
        ctx.moveTo(108, mouthY + 2);
        ctx.lineTo(148, mouthY - 2);
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.moveTo(104, mouthY - 2);
        ctx.quadraticCurveTo(128, mouthY + 12, 152, mouthY - 2);
        ctx.stroke();
      }
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  FACE_TEXTURE_CACHE.set(key, tex);
  return tex;
}

interface RolePalette {
  tunic: string;
  trim: string;
  pants: string;
  skin: string;
  helmet: string;
  accent: string;
}

const ROLE_PALETTES: Record<ActorRole, RolePalette> = {
  general: {
    tunic: "#1D4ED8",
    trim: "#FACC15",
    pants: "#1E293B",
    skin: "#FDE68A",
    helmet: "#CBD5E1",
    accent: "#DC2626",
  },
  soldier: {
    tunic: "#2563EB",
    trim: "#94A3B8",
    pants: "#1E293B",
    skin: "#FDE68A",
    helmet: "#94A3B8",
    accent: "#3B82F6",
  },
  drummer: {
    tunic: "#2563EB",
    trim: "#EF4444",
    pants: "#1E293B",
    skin: "#FDE68A",
    helmet: "#1E293B",
    accent: "#EF4444",
  },
  enemy_general: {
    tunic: "#991B1B",
    trim: "#F59E0B",
    pants: "#111827",
    skin: "#FCD34D",
    helmet: "#334155",
    accent: "#F59E0B",
  },
  enemy_archer: {
    tunic: "#7F1D1D",
    trim: "#78350F",
    pants: "#1C1917",
    skin: "#FDE68A",
    helmet: "#475569",
    accent: "#B45309",
  },
  straw_dummy: {
    tunic: "#CA8A04",
    trim: "#78350F",
    pants: "#1E293B",
    skin: "#EAB308",
    helmet: "#1E293B",
    accent: "#78350F",
  },
  dutch_captain: {
    tunic: "#1E3A8A",
    trim: "#FACC15",
    pants: "#0F172A",
    skin: "#FAD6A5",
    helmet: "#F8FAFC",
    accent: "#FACC15",
  },
  dutch_sailor: {
    tunic: "#1D4ED8",
    trim: "#F8FAFC",
    pants: "#1E293B",
    skin: "#FAD6A5",
    helmet: "#F8FAFC",
    accent: "#DC2626",
  },
  japanese_pilot: {
    tunic: "#57534E",
    trim: "#D6D3D1",
    pants: "#44403C",
    skin: "#FAD6A5",
    helmet: "#78350F",
    accent: "#EF4444",
  },
  dockworker: {
    tunic: "#B45309",
    trim: "#78350F",
    pants: "#1E3A8A",
    skin: "#FAD6A5",
    helmet: "#92400E",
    accent: "#FACC15",
  },
  herbert_dow: {
    tunic: "#1E40AF",
    trim: "#D97706",
    pants: "#1E293B",
    skin: "#FAD6A5",
    helmet: "#451A03",
    accent: "#FACC15",
  },
  german_envoy: {
    tunic: "#1F2937",
    trim: "#991B1B",
    pants: "#111827",
    skin: "#FDE68A",
    helmet: "#111827",
    accent: "#DC2626",
  },
  cartel_boss: {
    tunic: "#4C1D24",
    trim: "#FACC15",
    pants: "#111827",
    skin: "#FCD34D",
    helmet: "#0F172A",
    accent: "#FACC15",
  },
  secret_agent: {
    tunic: "#785A3C",
    trim: "#1E293B",
    pants: "#1F2937",
    skin: "#FAD6A5",
    helmet: "#1E293B",
    accent: "#FACC15",
  },
  tim_mechanic: {
    tunic: "#2563EB",
    trim: "#1D4ED8",
    pants: "#1E40AF",
    skin: "#FAD6A5",
    helmet: "#1E3A8A",
    accent: "#FACC15",
  },
  big_rex: {
    tunic: "#272B36",
    trim: "#FACC15",
    pants: "#111827",
    skin: "#FAD6A5",
    helmet: "#7C2D12",
    accent: "#DC2626",
  },
  angry_driver: {
    tunic: "#475569",
    trim: "#94A3B8",
    pants: "#1E293B",
    skin: "#FDE68A",
    helmet: "#334155",
    accent: "#EF4444",
  },
};

const HeldPropMesh: React.FC<{
  prop: HeldProp;
  drawPull: number;
}> = ({ prop, drawPull }) => {
  if (prop === "none") return null;

  if (prop === "drumstick_pair") {
    return (
      <group position={[0, -0.02, 0.2]} rotation={[Math.PI * 0.42, 0, 0]}>
        <mesh>
          <cylinderGeometry args={[0.024, 0.028, 0.46, 8]} />
          <meshStandardMaterial color="#92400E" roughness={0.7} />
        </mesh>
        <mesh position={[0, 0.24, 0]}>
          <sphereGeometry args={[0.045, 10, 10]} />
          <meshStandardMaterial color="#F8FAFC" roughness={0.5} />
        </mesh>
      </group>
    );
  }

  if (prop === "bow") {
    // Under left arm Rx(-1.45), Euler [0, PI/2, -PI/2] aligns bow belly -> World +Z and bow height -> World +Y
    return (
      <group position={[0, -0.08, 0.02]} rotation={[0, Math.PI / 2, -Math.PI / 2]}>
        {/* Curved bow stave facing forward */}
        <mesh rotation={[0, 0, -Math.PI * 0.42]}>
          <torusGeometry args={[0.42, 0.032, 8, 16, Math.PI * 0.85]} />
          <meshStandardMaterial color="#92400E" roughness={0.55} />
        </mesh>
        {/* Bowstring pulled back by drawPull */}
        <mesh position={[-0.14 - drawPull * 0.22, 0, 0]}>
          <cylinderGeometry args={[0.008, 0.008, 0.78, 6]} />
          <meshBasicMaterial color="#F8FAFC" />
        </mesh>
        {/* Nocked arrow pointing outward along Torus +X */}
        <group position={[0.14 - drawPull * 0.18, 0, 0]} rotation={[0, 0, -Math.PI / 2]}>
          <mesh>
            <cylinderGeometry args={[0.015, 0.015, 0.68, 6]} />
            <meshStandardMaterial color="#D97706" />
          </mesh>
          <mesh position={[0, 0.35, 0]}>
            <coneGeometry args={[0.04, 0.11, 6]} />
            <meshStandardMaterial color="#E2E8F0" metalness={0.5} roughness={0.3} />
          </mesh>
        </group>
      </group>
    );
  }

  if (prop === "spear") {
    return (
      <group position={[0, 0.15, 0.08]}>
        <mesh>
          <cylinderGeometry args={[0.026, 0.028, 1.85, 8]} />
          <meshStandardMaterial color="#78350F" roughness={0.75} />
        </mesh>
        <mesh position={[0, 1.0, 0]}>
          <coneGeometry args={[0.06, 0.26, 6]} />
          <meshStandardMaterial color="#E2E8F0" metalness={0.7} roughness={0.25} />
        </mesh>
        <mesh position={[0, 0.82, 0]}>
          <cylinderGeometry args={[0.05, 0.02, 0.14, 8]} />
          <meshStandardMaterial color="#DC2626" roughness={0.8} />
        </mesh>
      </group>
    );
  }

  if (prop === "sword") {
    return (
      <group position={[0, 0.06, 0.18]} rotation={[Math.PI * 0.3, 0, 0]}>
        <mesh position={[0, 0.32, 0]}>
          <boxGeometry args={[0.06, 0.64, 0.022]} />
          <meshStandardMaterial color="#E2E8F0" metalness={0.75} roughness={0.2} />
        </mesh>
        <mesh position={[0, 0.02, 0]}>
          <boxGeometry args={[0.2, 0.04, 0.04]} />
          <meshStandardMaterial color="#FACC15" metalness={0.5} roughness={0.3} />
        </mesh>
        <mesh position={[0, -0.09, 0]}>
          <cylinderGeometry args={[0.024, 0.024, 0.18, 8]} />
          <meshStandardMaterial color="#78350F" />
        </mesh>
      </group>
    );
  }

  if (prop === "torch") {
    return (
      <group position={[0, 0.12, 0.16]} rotation={[Math.PI * 0.2, 0, 0]}>
        <mesh>
          <cylinderGeometry args={[0.03, 0.025, 0.56, 8]} />
          <meshStandardMaterial color="#78350F" />
        </mesh>
        <mesh position={[0, 0.34, 0]}>
          <coneGeometry args={[0.09, 0.24, 8]} />
          <meshBasicMaterial color="#FB923C" />
        </mesh>
        <pointLight position={[0, 0.4, 0.1]} color="#FB923C" intensity={6} distance={5} decay={1.8} />
      </group>
    );
  }

  if (prop === "scroll") {
    return (
      <group position={[0, 0, 0.16]} rotation={[0, 0, Math.PI * 0.35]}>
        <mesh>
          <cylinderGeometry args={[0.055, 0.055, 0.42, 10]} />
          <meshStandardMaterial color="#FEF3C7" roughness={0.85} />
        </mesh>
        <mesh position={[0, 0.22, 0]}>
          <cylinderGeometry args={[0.065, 0.065, 0.04, 10]} />
          <meshStandardMaterial color="#B45309" />
        </mesh>
        <mesh position={[0, -0.22, 0]}>
          <cylinderGeometry args={[0.065, 0.065, 0.04, 10]} />
          <meshStandardMaterial color="#B45309" />
        </mesh>
      </group>
    );
  }

  if (prop === "cup") {
    return (
      <group position={[0, 0.02, 0.14]}>
        <mesh>
          <cylinderGeometry args={[0.07, 0.05, 0.11, 10]} />
          <meshStandardMaterial color="#A7F3D0" roughness={0.3} />
        </mesh>
      </group>
    );
  }

  if (prop === "axe") {
    return (
      <group position={[0, -0.02, 0.24]} rotation={[Math.PI * 0.45, 0, 0]}>
        <mesh>
          <cylinderGeometry args={[0.028, 0.032, 0.85, 8]} />
          <meshStandardMaterial color="#92400E" roughness={0.75} />
        </mesh>
        <mesh position={[0, 0.34, 0.08]}>
          <boxGeometry args={[0.045, 0.2, 0.22]} />
          <meshStandardMaterial color="#CBD5E1" metalness={0.7} roughness={0.25} />
        </mesh>
        <mesh position={[0, 0.34, 0.08]} scale={[1.15, 1.08, 1.08]}>
          <boxGeometry args={[0.045, 0.2, 0.22]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
      </group>
    );
  }

  if (prop === "rope_coil") {
    return (
      <group position={[0, -0.04, 0.14]} rotation={[0.3, Math.PI / 2, 0]}>
        {[-0.03, 0.03].map((oz, i) => (
          <mesh key={i} position={[0, 0, oz]}>
            <torusGeometry args={[0.17, 0.042, 8, 16]} />
            <meshStandardMaterial color="#A16207" roughness={0.9} />
          </mesh>
        ))}
        <mesh position={[0, 0, 0]} scale={1.06}>
          <torusGeometry args={[0.17, 0.045, 8, 16]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
      </group>
    );
  }

  if (prop === "palm_branch") {
    return (
      <group position={[0, -0.02, 0.24]} rotation={[Math.PI * 0.56, 0.25, -0.38]}>
        <mesh>
          <cylinderGeometry args={[0.026, 0.036, 1.35, 6]} />
          <meshStandardMaterial color="#4D7C0F" roughness={0.85} />
        </mesh>
        {[-0.35, -0.1, 0.15, 0.4, 0.6].map((ly, idx) => (
          <group key={idx} position={[0, ly, 0]}>
            <mesh position={[-0.18, 0.04, 0]} rotation={[0, 0, 0.52]}>
              <boxGeometry args={[0.4, 0.025, 0.12]} />
              <meshStandardMaterial color={idx % 2 === 0 ? "#16A34A" : "#22C55E"} roughness={0.75} />
            </mesh>
            <mesh position={[0.18, 0.04, 0]} rotation={[0, 0, -0.52]}>
              <boxGeometry args={[0.4, 0.025, 0.12]} />
              <meshStandardMaterial color={idx % 2 === 0 ? "#22C55E" : "#15803D"} roughness={0.75} />
            </mesh>
          </group>
        ))}
      </group>
    );
  }

  if (prop === "paint_brush") {
    return (
      <group position={[0, 0, 0.22]} rotation={[Math.PI * 0.48, 0, 0]}>
        <mesh>
          <cylinderGeometry args={[0.022, 0.018, 0.34, 8]} />
          <meshStandardMaterial color="#92400E" roughness={0.8} />
        </mesh>
        <mesh position={[0, 0.19, 0]}>
          <boxGeometry args={[0.14, 0.05, 0.045]} />
          <meshStandardMaterial color="#CBD5E1" metalness={0.6} roughness={0.3} />
        </mesh>
        <mesh position={[0, 0.27, 0]}>
          <boxGeometry args={[0.15, 0.12, 0.052]} />
          <meshStandardMaterial color="#365314" roughness={0.9} />
        </mesh>
      </group>
    );
  }

  if (prop === "paint_bucket") {
    return (
      <group position={[0, -0.12, 0.06]}>
        <mesh>
          <cylinderGeometry args={[0.14, 0.11, 0.24, 12]} />
          <meshStandardMaterial color="#64748B" metalness={0.4} roughness={0.5} />
        </mesh>
        <mesh scale={1.06}>
          <cylinderGeometry args={[0.14, 0.11, 0.24, 12]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0, 0.11, 0]}>
          <cylinderGeometry args={[0.13, 0.13, 0.03, 12]} />
          <meshStandardMaterial color="#3F6212" roughness={0.4} />
        </mesh>
      </group>
    );
  }

  if (prop === "binoculars") {
    return (
      <group position={[0, 0.02, 0.16]} rotation={[Math.PI * 0.42, 0, 0]}>
        {[-0.06, 0.06].map((bx, i) => (
          <mesh key={i} position={[bx, 0, 0]}>
            <cylinderGeometry args={[0.045, 0.036, 0.22, 10]} />
            <meshStandardMaterial color="#1E293B" roughness={0.45} />
          </mesh>
        ))}
        <mesh>
          <boxGeometry args={[0.14, 0.04, 0.05]} />
          <meshStandardMaterial color="#FACC15" metalness={0.5} />
        </mesh>
      </group>
    );
  }

  if (prop === "wrench") {
    return (
      <group position={[0, 0.02, 0.2]} rotation={[Math.PI * 0.45, 0, 0]}>
        <mesh>
          <boxGeometry args={[0.045, 0.46, 0.028]} />
          <meshStandardMaterial color="#94A3B8" metalness={0.7} roughness={0.3} />
        </mesh>
        <mesh position={[0, 0.24, 0]}>
          <cylinderGeometry args={[0.075, 0.075, 0.035, 8]} />
          <meshStandardMaterial color="#CBD5E1" metalness={0.7} roughness={0.3} />
        </mesh>
      </group>
    );
  }

  if (prop === "lantern") {
    return (
      <group position={[0, -0.14, 0.12]}>
        <mesh>
          <cylinderGeometry args={[0.09, 0.08, 0.22, 8]} />
          <meshBasicMaterial color="#FBBF24" />
        </mesh>
        <mesh position={[0, 0.13, 0]}>
          <coneGeometry args={[0.12, 0.09, 8]} />
          <meshStandardMaterial color="#1E293B" />
        </mesh>
        <mesh position={[0, -0.12, 0]}>
          <cylinderGeometry args={[0.1, 0.1, 0.04, 8]} />
          <meshStandardMaterial color="#1E293B" />
        </mesh>
        <pointLight position={[0, 0, 0.1]} color="#FBBF24" intensity={4.5} distance={4.5} decay={1.8} />
      </group>
    );
  }

  if (prop === "cash_stack") {
    return (
      <group position={[0, -0.02, 0.16]} rotation={[0.25, 0, 0]}>
        <mesh>
          <boxGeometry args={[0.22, 0.08, 0.14]} />
          <meshStandardMaterial color="#16A34A" roughness={0.7} />
        </mesh>
        <mesh scale={[1.08, 1.15, 1.08]}>
          <boxGeometry args={[0.22, 0.08, 0.14]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0, 0, 0]}>
          <boxGeometry args={[0.06, 0.088, 0.148]} />
          <meshStandardMaterial color="#FACC15" roughness={0.5} />
        </mesh>
      </group>
    );
  }

  if (prop === "leather_ledger") {
    return (
      <group position={[0, -0.02, 0.2]} rotation={[Math.PI * 0.42, 0.15, 0]}>
        <mesh>
          <boxGeometry args={[0.32, 0.055, 0.4]} />
          <meshStandardMaterial color="#451A03" roughness={0.8} />
        </mesh>
        <mesh scale={[1.06, 1.15, 1.06]}>
          <boxGeometry args={[0.32, 0.055, 0.4]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0.01, 0, 0]}>
          <boxGeometry args={[0.28, 0.042, 0.36]} />
          <meshStandardMaterial color="#FEF3C7" roughness={0.9} />
        </mesh>
      </group>
    );
  }

  if (prop === "shipping_stamp") {
    return (
      <group position={[0, -0.03, 0.14]} rotation={[Math.PI * 0.48, 0, 0]}>
        <mesh position={[0, 0.07, 0]}>
          <cylinderGeometry args={[0.045, 0.03, 0.12, 10]} />
          <meshStandardMaterial color="#78350F" roughness={0.75} />
        </mesh>
        <mesh position={[0, -0.01, 0]}>
          <boxGeometry args={[0.16, 0.05, 0.1]} />
          <meshStandardMaterial color="#991B1B" roughness={0.7} />
        </mesh>
        <mesh position={[0, -0.01, 0]} scale={[1.08, 1.18, 1.1]}>
          <boxGeometry args={[0.16, 0.05, 0.1]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
      </group>
    );
  }

  if (prop === "cigar") {
    return (
      <group position={[0, 0.02, 0.14]} rotation={[Math.PI * 0.42, 0.2, 0]}>
        <mesh>
          <cylinderGeometry args={[0.022, 0.024, 0.22, 8]} />
          <meshStandardMaterial color="#78350F" roughness={0.85} />
        </mesh>
        <mesh position={[0, 0.115, 0]}>
          <cylinderGeometry args={[0.023, 0.023, 0.025, 8]} />
          <meshBasicMaterial color="#FB923C" />
        </mesh>
      </group>
    );
  }

  if (prop === "crowbar") {
    return (
      <group position={[0, 0.06, 0.24]} rotation={[Math.PI * 0.44, 0, 0]}>
        <mesh>
          <cylinderGeometry args={[0.025, 0.025, 0.72, 8]} />
          <meshStandardMaterial color="#DC2626" metalness={0.5} roughness={0.35} />
        </mesh>
        <mesh scale={[1.2, 1.03, 1.2]}>
          <cylinderGeometry args={[0.025, 0.025, 0.72, 8]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0, 0.36, 0.07]} rotation={[0.7, 0, 0]}>
          <boxGeometry args={[0.05, 0.16, 0.03]} />
          <meshStandardMaterial color="#CBD5E1" metalness={0.75} roughness={0.25} />
        </mesh>
      </group>
    );
  }

  if (prop === "putty_knife") {
    return (
      <group position={[0, 0.0, 0.18]} rotation={[Math.PI * 0.46, 0, 0]}>
        <mesh position={[0, -0.04, 0]}>
          <cylinderGeometry args={[0.024, 0.028, 0.18, 8]} />
          <meshStandardMaterial color="#92400E" roughness={0.8} />
        </mesh>
        <mesh position={[0, 0.12, 0]}>
          <boxGeometry args={[0.14, 0.16, 0.014]} />
          <meshStandardMaterial color="#E2E8F0" metalness={0.8} roughness={0.22} />
        </mesh>
        <mesh position={[0, 0.12, 0]} scale={[1.08, 1.06, 1.5]}>
          <boxGeometry args={[0.14, 0.16, 0.014]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
      </group>
    );
  }

  if (prop === "gold_coin") {
    return (
      <group position={[0, 0.16, 0.18]} rotation={[Math.PI * 0.45, 0, 0]}>
        <mesh>
          <cylinderGeometry args={[0.1, 0.1, 0.026, 14]} />
          <meshStandardMaterial color="#FACC15" metalness={0.65} roughness={0.22} />
        </mesh>
        <mesh scale={[1.1, 1.3, 1.1]}>
          <cylinderGeometry args={[0.1, 0.1, 0.026, 14]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
      </group>
    );
  }

  if (prop === "gold_arrow") {
    return (
      <group position={[0, 0.05, 0.18]} rotation={[Math.PI * 0.45, 0, 0]}>
        <mesh>
          <cylinderGeometry args={[0.02, 0.02, 0.72, 8]} />
          <meshStandardMaterial color="#FACC15" metalness={0.5} roughness={0.28} />
        </mesh>
        <mesh position={[0, 0.37, 0]}>
          <coneGeometry args={[0.052, 0.12, 6]} />
          <meshBasicMaterial color="#FEF08A" />
        </mesh>
        <mesh position={[0, -0.32, 0]}>
          <boxGeometry args={[0.09, 0.14, 0.015]} />
          <meshStandardMaterial color="#F59E0B" />
        </mesh>
      </group>
    );
  }

  if (prop === "price_tag_9") {
    return (
      <group position={[0, 0.02, 0.16]} rotation={[Math.PI * 0.45, 0, 0.12]}>
        <mesh>
          <boxGeometry args={[0.24, 0.34, 0.024]} />
          <meshBasicMaterial color="#FACC15" />
        </mesh>
        <mesh scale={[1.08, 1.06, 1.4]}>
          <boxGeometry args={[0.24, 0.34, 0.024]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0, 0.07, 0.015]}>
          <boxGeometry args={[0.16, 0.025, 0.008]} />
          <meshBasicMaterial color="#DC2626" />
        </mesh>
        <mesh position={[0, -0.05, 0.015]}>
          <boxGeometry args={[0.14, 0.11, 0.008]} />
          <meshBasicMaterial color="#090D16" />
        </mesh>
      </group>
    );
  }

  if (prop === "yellow_receipt") {
    return (
      <group position={[0, 0.02, 0.15]} rotation={[Math.PI * 0.42, 0, 0]}>
        <mesh>
          <boxGeometry args={[0.2, 0.28, 0.016]} />
          <meshBasicMaterial color="#FEF08A" />
        </mesh>
        <mesh scale={[1.08, 1.06, 1.5]}>
          <boxGeometry args={[0.2, 0.28, 0.016]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
      </group>
    );
  }

  if (prop === "coffee_mug") {
    return (
      <group position={[0, 0.04, 0.14]} rotation={[-Math.PI * 0.12, 0, 0]}>
        <mesh>
          <cylinderGeometry args={[0.072, 0.064, 0.135, 12]} />
          <meshStandardMaterial color="#E7D8C1" roughness={0.45} />
        </mesh>
        <mesh scale={[1.1, 1.06, 1.1]}>
          <cylinderGeometry args={[0.072, 0.064, 0.135, 12]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0.075, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
          <torusGeometry args={[0.042, 0.013, 6, 10, Math.PI]} />
          <meshStandardMaterial color="#E7D8C1" roughness={0.45} />
        </mesh>
        <mesh position={[0, 0.064, 0]}>
          <cylinderGeometry args={[0.058, 0.058, 0.014, 10]} />
          <meshBasicMaterial color="#3F1D0E" />
        </mesh>
      </group>
    );
  }

  if (prop === "smartphone") {
    return (
      <group position={[0, 0.04, 0.16]} rotation={[Math.PI * 0.42, 0, 0]}>
        <mesh>
          <boxGeometry args={[0.17, 0.3, 0.024]} />
          <meshStandardMaterial color="#0F172A" roughness={0.4} />
        </mesh>
        <mesh scale={[1.08, 1.06, 1.5]}>
          <boxGeometry args={[0.17, 0.3, 0.024]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0, 0, 0.015]}>
          <boxGeometry args={[0.14, 0.24, 0.008]} />
          <meshBasicMaterial color="#FEF08A" />
        </mesh>
      </group>
    );
  }

  // arrow
  return (
    <group position={[0, 0.05, 0.18]} rotation={[Math.PI * 0.45, 0, 0]}>
      <mesh>
        <cylinderGeometry args={[0.016, 0.016, 0.62, 6]} />
        <meshStandardMaterial color="#92400E" />
      </mesh>
      <mesh position={[0, 0.32, 0]}>
        <coneGeometry args={[0.042, 0.1, 6]} />
        <meshStandardMaterial color="#E2E8F0" metalness={0.6} />
      </mesh>
    </group>
  );
};

interface Actor3DProps {
  spec: ActorSpec;
  shotStartFrame: number;
  shotEndFrame: number;
}

export const Actor3D: React.FC<Actor3DProps> = ({
  spec,
  shotStartFrame,
  shotEndFrame,
}) => {
  const frame = useCurrentFrame();
  const palette = ROLE_PALETTES[spec.role];
  const scale = spec.scale ?? 1.0;
  const heldProp: HeldProp =
    spec.heldProp ??
    (spec.role === "drummer"
      ? "drumstick_pair"
      : spec.role === "enemy_archer"
        ? "bow"
        : "none");

  const phase = useMemo(() => random(`actor-phase-${spec.id}`) * Math.PI * 2, [spec.id]);
  const moveProgress = interpolate(frame, [shotStartFrame, shotEndFrame], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.sin),
  });

  const px = interpolate(moveProgress, [0, 1], [spec.startPos[0], spec.endPos[0]]);
  const py = interpolate(moveProgress, [0, 1], [spec.startPos[1], spec.endPos[1]]);
  const pz = interpolate(moveProgress, [0, 1], [spec.startPos[2], spec.endPos[2]]);

  // Deterministic blink every ~95 frames
  const blinkCycle = Math.floor(frame + random(`blink-${spec.id}`) * 70) % 96;
  const isBlinking = spec.role !== "straw_dummy" && blinkCycle >= 92;

  // Talking mouth animation
  let mouthState: 0 | 1 | 2 = 0;
  if (spec.talking && spec.role !== "straw_dummy") {
    const mVal = Math.sin(frame * 0.9 + phase);
    mouthState = mVal > 0.35 ? 2 : mVal > -0.25 ? 1 : 0;
  }

  // Compute reaction pose + prop interaction overrides cleanly (preserving legacy v1 actions if unset)
  const localT = frame - shotStartFrame;
  const durFrames = Math.max(1, shotEndFrame - shotStartFrame);
  const localU = Math.max(0, Math.min(1, localT / durFrames));

  const reactionState = evaluateReactionPose(
    spec.pose,
    spec.poseBeats,
    spec.poseBlendFrames ?? 8,
    frame,
    shotStartFrame,
    shotEndFrame,
    phase
  );
  const activeMood: CharacterMood = reactionState?.effectiveMood ?? spec.mood;
  const effectiveBlush = Math.max(
    reactionState?.blushIntensity ?? 0,
    spec.role === "big_rex" && activeMood === "angry" ? 0.56 : 0
  );

  const faceTex = useMemo(
    () =>
      getFaceTexture(
        spec.role,
        activeMood,
        isBlinking,
        mouthState,
        reactionState?.activePose,
        effectiveBlush
      ),
    [
      spec.role,
      activeMood,
      isBlinking,
      mouthState,
      reactionState?.activePose,
      effectiveBlush,
    ]
  );

  // Compute procedural joint angles based on action
  const action: ActorAction = spec.action;
  let bodyY = 0;
  let torsoLeanX = 0;
  let torsoTwistY = 0;
  let headNodX = 0;
  let headTurnY = 0;
  let headRollZ = 0;
  let lArmX = 0.1;
  let lArmZ = -0.18;
  let lElbowX = -0.12;
  let rArmX = 0.1;
  let rArmZ = 0.18;
  let rElbowX = -0.12;
  let rWristX = 0;
  let rWristY = 0;
  let lLegX = 0;
  let rLegX = 0;
  let drawPull = 0;

  if (action === "idle_breathe") {
    bodyY = Math.sin(frame * 0.14 + phase) * 0.025;
    torsoLeanX = Math.sin(frame * 0.14 + phase) * 0.03;
    headNodX = Math.sin(frame * 0.14 + phase + 0.5) * 0.04;
  } else if (action === "walk") {
    const w = frame * 0.28 + phase;
    bodyY = Math.abs(Math.sin(w)) * 0.07;
    lLegX = Math.sin(w) * 0.55;
    rLegX = -Math.sin(w) * 0.55;
    lArmX = -Math.sin(w) * 0.45;
    rArmX = Math.sin(w) * 0.45;
    torsoLeanX = 0.08;
  } else if (action === "run_flee") {
    const w = frame * 0.45 + phase;
    bodyY = Math.abs(Math.sin(w)) * 0.12;
    lLegX = Math.sin(w) * 0.85;
    rLegX = -Math.sin(w) * 0.85;
    lArmX = -Math.sin(w) * 0.8 - 0.5;
    rArmX = Math.sin(w) * 0.8 - 0.5;
    torsoLeanX = 0.28;
    torsoTwistY = Math.sin(w) * 0.14;
  } else if (action === "command_point") {
    const thrust = Math.min(1, localT / 12);
    torsoTwistY = -0.22 * thrust;
    torsoLeanX = 0.08;
    rArmX = -1.45 * thrust + Math.sin(frame * 0.25) * 0.06;
    rArmZ = 0.12;
    lArmX = 0.2;
    lArmZ = -0.25;
    headNodX = Math.sin(frame * 0.2 + phase) * 0.06;
  } else if (action === "talk_gesticulate") {
    bodyY = Math.sin(frame * 0.18 + phase) * 0.025;
    torsoTwistY = Math.sin(frame * 0.12 + phase) * 0.12;
    rArmX = -0.65 + Math.sin(frame * 0.35 + phase) * 0.35;
    rArmZ = 0.35;
    lArmX = -0.35 + Math.cos(frame * 0.28 + phase) * 0.22;
    lArmZ = -0.3;
    headNodX = Math.sin(frame * 0.25 + phase) * 0.08;
  } else if (action === "beat_drum") {
    const beatSpeed = 0.42;
    const hitL = Math.sin(frame * beatSpeed + phase);
    const hitR = -Math.sin(frame * beatSpeed + phase);
    bodyY = Math.abs(Math.sin(frame * beatSpeed + phase)) * 0.04;
    torsoLeanX = 0.16;
    lArmX = -0.95 + hitL * 0.65;
    rArmX = -0.95 + hitR * 0.65;
    lArmZ = -0.12;
    rArmZ = 0.12;
    headNodX = Math.sin(frame * beatSpeed * 2 + phase) * 0.08;
  } else if (action === "draw_and_fire_bow") {
    const cycle = (localT + Math.floor(phase * 10)) % 45;
    if (cycle < 10) {
      drawPull = interpolate(cycle, [0, 10], [0, 0.2]);
    } else if (cycle < 28) {
      drawPull = interpolate(cycle, [10, 28], [0.2, 1.0]);
    } else if (cycle < 34) {
      drawPull = interpolate(cycle, [28, 34], [1.0, 0.0]);
    } else {
      drawPull = 0;
    }
    torsoTwistY = 0.28;
    lArmX = -1.45;
    lArmZ = -0.22;
    rArmX = -1.35 + drawPull * 0.25;
    rArmZ = 0.12;
    headTurnY = -0.24;
  } else if (action === "panic_flail") {
    const f = frame * 0.55 + phase;
    bodyY = Math.abs(Math.sin(f)) * 0.08;
    torsoTwistY = Math.sin(f * 0.7) * 0.25;
    lArmX = -2.0 + Math.sin(f) * 0.55;
    rArmX = -2.0 - Math.sin(f) * 0.55;
    lArmZ = -0.62;
    rArmZ = 0.62;
    headTurnY = Math.sin(f * 0.8) * 0.24;
  } else if (action === "cheer_jump") {
    const j = frame * 0.36 + phase;
    bodyY = Math.abs(Math.sin(j)) * 0.36;
    lArmX = -2.35 + Math.sin(j * 2) * 0.22;
    rArmX = -2.35 + Math.cos(j * 2) * 0.22;
    lArmZ = -0.52;
    rArmZ = 0.52;
    lLegX = -Math.abs(Math.sin(j)) * 0.25;
    rLegX = -Math.abs(Math.sin(j)) * 0.25;
  } else if (action === "row_oar") {
    const r = frame * 0.22 + phase;
    torsoLeanX = Math.sin(r) * 0.28;
    lArmX = -0.8 + Math.sin(r) * 0.55;
    rArmX = -0.8 + Math.sin(r) * 0.55;
  } else if (action === "stand_still_dummy") {
    // Stiff dummy with subtle boat/wind sway
    torsoLeanX = Math.sin(frame * 0.08 + phase) * 0.03;
    lArmZ = -0.55;
    rArmZ = 0.55;
    lArmX = -0.1;
    rArmX = -0.1;
  } else if (action === "grip_railing") {
    bodyY = Math.sin(frame * 0.14 + phase) * 0.02;
    torsoLeanX = 0.12 + Math.sin(frame * 0.35 + phase) * 0.025;
    lArmX = -0.95;
    rArmX = -0.95;
    lArmZ = 0.08;
    rArmZ = -0.08;
    headNodX = -0.34 + Math.sin(frame * 0.15 + phase) * 0.05;
    headTurnY = Math.sin(frame * 0.09 + phase) * 0.22;
  } else if (action === "captain_map_plan") {
    const u = Math.max(0, Math.min(1, localT / Math.max(1, shotEndFrame - shotStartFrame)));
    if (u < 0.36) {
      // Slam fist/finger onto nautical map
      const slam = interpolate(u, [0, 0.16, 0.3], [0, -1, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      torsoLeanX = slam > 0 ? 0.24 : 0.04;
      rArmX = slam < 0 ? -1.85 : -0.95;
      lArmX = -0.55;
      headNodX = 0.26;
    } else if (u < 0.7) {
      // Look up toward jungle island outside porthole
      torsoLeanX = 0.06;
      torsoTwistY = 0.22;
      rArmX = -0.95;
      lArmX = -0.3;
      headNodX = -0.22;
      headTurnY = 0.36;
    } else {
      // Decisive nod
      torsoLeanX = 0.08;
      torsoTwistY = 0.08;
      rArmX = -1.15;
      lArmX = 0.15;
      headNodX = Math.sin((u - 0.7) * Math.PI * 4) * 0.24;
      headTurnY = 0.12;
    }
  } else if (action === "chop_axe") {
    const c = frame * 0.34 + phase;
    const swing = Math.sin(c);
    bodyY = Math.abs(swing) * 0.05;
    torsoTwistY = swing * 0.32;
    torsoLeanX = 0.12 + Math.max(0, -swing) * 0.22;
    rArmX = -1.35 - swing * 1.1;
    lArmX = -0.85 - swing * 0.45;
    rArmZ = 0.08;
    lArmZ = -0.1;
    headNodX = Math.max(0, -swing) * 0.18;
  } else if (action === "carry_branch") {
    const w = frame * 0.32 + phase;
    bodyY = Math.abs(Math.sin(w)) * 0.08;
    lLegX = Math.sin(w) * 0.52;
    rLegX = -Math.sin(w) * 0.52;
    torsoLeanX = 0.16;
    rArmX = -1.1;
    lArmX = -1.0;
    lArmZ = 0.12;
    rArmZ = -0.12;
  } else if (action === "paint_hull") {
    const p = frame * 0.32 + phase;
    bodyY = Math.sin(frame * 0.1 + phase) * 0.03;
    torsoTwistY = Math.cos(p) * 0.18;
    rArmX = -1.38 + Math.sin(p) * 0.26;
    rArmZ = 0.15 + Math.cos(p) * 0.42;
    lArmX = -0.32;
    lArmZ = -0.35;
    headNodX = Math.sin(p) * 0.06;
  } else if (action === "pull_throttle") {
    const u = Math.max(0, Math.min(1, localT / Math.max(1, shotEndFrame - shotStartFrame)));
    const pull = Math.min(1, u / 0.45);
    torsoLeanX = interpolate(pull, [0, 1], [0.16, -0.16]);
    rArmX = interpolate(pull, [0, 1], [-1.95, -0.55]);
    rArmZ = 0.08;
    lArmX = -0.65;
    headNodX = 0.12;
  } else if (action === "crouch_freeze") {
    bodyY = -0.24;
    lLegX = -0.78;
    rLegX = -0.78;
    torsoLeanX = 0.44;
    lArmX = -0.65;
    rArmX = -0.65;
    lArmZ = 0.16;
    rArmZ = -0.16;
    headNodX = -0.26;
  } else if (action === "pilot_steer") {
    const u = Math.max(0, Math.min(1, localT / Math.max(1, shotEndFrame - shotStartFrame)));
    bodyY = -0.1;
    lLegX = -1.32;
    rLegX = -1.32;
    if (u < 0.42) {
      // Squint down at islets
      headNodX = 0.26;
      headTurnY = -0.18;
      rArmX = -1.15;
      lArmX = -0.5;
    } else if (u < 0.62) {
      // Brief shrug
      headNodX = 0.12;
      headTurnY = 0.08;
      lArmX = -0.75;
      lArmZ = -0.52;
      rArmX = -1.15;
    } else {
      // Yank control stick sharply to bank away
      const yank = Math.min(1, (u - 0.62) / 0.22);
      torsoTwistY = -0.24 * yank;
      rArmX = -1.25;
      rArmZ = -0.45 * yank;
      lArmX = -0.6;
      headTurnY = -0.25 * yank;
    }
  } else if (action === "salute_cheer") {
    const w = frame * 0.3 + phase;
    bodyY = Math.abs(Math.sin(w)) * 0.12;
    rArmX = -2.25;
    rArmZ = -0.32;
    lArmX = -2.0 + Math.sin(w) * 0.25;
    lArmZ = -0.45;
  } else if (action === "slide_cash") {
    const u = Math.max(0, Math.min(1, localT / Math.max(1, shotEndFrame - shotStartFrame)));
    const push = Math.min(1, u / 0.55);
    torsoLeanX = 0.08 + push * 0.08;
    rArmX = interpolate(push, [0, 1], [-0.4, -1.25]);
    rArmZ = 0.08;
    lArmX = -0.25;
    lArmZ = -0.2;
    headNodX = u > 0.6 ? Math.sin((u - 0.6) * Math.PI * 3) * 0.12 : 0;
  } else if (action === "tag_crate") {
    const w = frame * 0.34 + phase;
    torsoLeanX = 0.18;
    torsoTwistY = -0.15;
    rArmX = -1.15 + Math.sin(w) * 0.28;
    rArmZ = 0.14;
    lArmX = -0.45;
    headNodX = 0.2;
  } else if (action === "slam_ledger") {
    const u = Math.max(0, Math.min(1, localT / Math.max(1, shotEndFrame - shotStartFrame)));
    if (u < 0.38) {
      const s = interpolate(u, [0, 0.18, 0.35], [0, -1, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      torsoLeanX = s > 0 ? 0.26 : 0.04;
      rArmX = s < 0 ? -1.95 : -0.95;
      lArmX = -0.6;
      headNodX = 0.16;
    } else {
      // Aggressive jabbing finger toward Dow's chin
      torsoLeanX = 0.22;
      torsoTwistY = -0.18;
      rArmX = -1.48 + Math.sin(frame * 0.45) * 0.08;
      rArmZ = 0.05;
      lArmX = -0.85;
      headNodX = -0.05;
    }
  } else if (action === "stamp_sheet") {
    const p = frame * 0.35 + phase;
    const hit = Math.max(0, Math.sin(p));
    torsoLeanX = 0.1;
    rArmX = -0.85 - hit * 0.45;
    rArmZ = 0.1;
    lArmX = -0.65;
    headNodX = 0.14;
  } else if (action === "laugh_back") {
    const j = frame * 0.55 + phase;
    bodyY = Math.sin(j) * 0.035;
    torsoLeanX = -0.26 + Math.sin(j) * 0.05;
    headNodX = -0.22 + Math.sin(j * 1.3) * 0.09;
    rArmX = -0.95 + Math.sin(j * 0.5) * 0.22;
    rArmZ = 0.45;
    lArmX = -0.85 + Math.cos(j * 0.6) * 0.38;
    lArmZ = -0.52;
  } else if (action === "flip_sign") {
    const u = Math.max(0, Math.min(1, localT / Math.max(1, shotEndFrame - shotStartFrame)));
    if (u < 0.28) {
      // Extend right gloved arm from beside door to briskly turn FACTORY CLOSED plaque
      rArmX = interpolate(u, [0, 0.12, 0.28], [-0.85, -1.55, -0.95]);
      rArmZ = 0.32;
      torsoTwistY = 0.28;
      headTurnY = 0.25;
    } else {
      const w = frame * 0.32 + phase;
      bodyY = Math.abs(Math.sin(w)) * 0.06;
      torsoTwistY = -0.35;
      lArmX = -0.75;
      rArmX = -0.65 + Math.sin(w) * 0.22;
      lLegX = Math.sin(w) * 0.42;
      rLegX = -Math.sin(w) * 0.42;
    }
  } else if (action === "roll_barrel") {
    const w = frame * 0.32 + phase;
    bodyY = Math.abs(Math.sin(w)) * 0.06;
    torsoLeanX = 0.32;
    lArmX = -1.25 + Math.sin(w) * 0.2;
    rArmX = -1.25 - Math.sin(w) * 0.2;
    lLegX = Math.sin(w) * 0.5;
    rLegX = -Math.sin(w) * 0.5;
  } else if (action === "slam_fists_table") {
    const u = Math.max(0, Math.min(1, localT / Math.max(1, shotEndFrame - shotStartFrame)));
    const slam = interpolate(u, [0, 0.2, 0.42], [-1, 0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    bodyY = slam > 0 ? Math.max(0, Math.sin((u - 0.35) * 18) * 0.04) : 0.06;
    torsoLeanX = slam > 0 ? 0.28 : -0.1;
    lArmX = slam < 0 ? -2.2 : -1.05;
    rArmX = slam < 0 ? -2.2 : -1.05;
    lArmZ = -0.18;
    rArmZ = 0.18;
    headNodX = slam > 0 ? -0.18 + Math.sin(frame * 0.8) * 0.06 : -0.1;
  } else if (action === "lean_back_smug") {
    bodyY = Math.sin(frame * 0.14 + phase) * 0.02;
    torsoLeanX = -0.16;
    lArmX = -0.42;
    lArmZ = -0.35;
    rArmX = -0.55;
    rArmZ = 0.35;
    headNodX = -0.06 + Math.sin(frame * 0.12 + phase) * 0.03;
  } else if (action === "pry_barrel") {
    const u = Math.max(0, Math.min(1, localT / Math.max(1, shotEndFrame - shotStartFrame)));
    if (u < 0.55) {
      const p = Math.sin(u * Math.PI * 2);
      torsoLeanX = 0.18 - p * 0.14;
      rArmX = -1.35 + p * 0.45;
      lArmX = -1.25 + p * 0.38;
    } else {
      // Turn knowingly toward lens grinning
      torsoLeanX = -0.05;
      torsoTwistY = 0.12;
      rArmX = -0.85;
      rArmZ = 0.28;
      lArmX = -0.25;
      headNodX = -0.08;
    }
  } else if (action === "scrape_label") {
    const s = frame * 0.48 + phase;
    torsoLeanX = 0.14;
    rArmX = -1.15 + Math.sin(s) * 0.38;
    rArmZ = 0.12 + Math.cos(s) * 0.22;
    lArmX = -0.85;
    headNodX = 0.16;
  } else if (action === "pull_lever") {
    const u = Math.max(0, Math.min(1, localT / Math.max(1, shotEndFrame - shotStartFrame)));
    const cyc = 0.5 - 0.5 * Math.cos(u * Math.PI * 3);
    torsoLeanX = interpolate(cyc, [0, 1], [-0.15, 0.28]);
    rArmX = interpolate(cyc, [0, 1], [-2.0, -0.85]);
    lArmX = interpolate(cyc, [0, 1], [-1.85, -0.75]);
    headNodX = 0.14;
  } else if (action === "catch_arrows") {
    const s = frame * 0.36 + phase;
    bodyY = Math.abs(Math.sin(s)) * 0.14;
    torsoTwistY = Math.sin(s * 0.6) * 0.24;
    lArmX = -1.45 + Math.sin(s) * 0.45;
    rArmX = -1.45 - Math.sin(s) * 0.45;
    lArmZ = -0.38;
    rArmZ = 0.38;
  } else if (action === "toss_coin") {
    const cyc = (frame * 0.09 + phase) % (Math.PI * 2);
    const flick = Math.max(0, Math.sin(cyc));
    torsoLeanX = -0.04;
    lArmX = -0.55;
    lArmZ = -0.38;
    rArmX = -0.95 - flick * 0.65;
    rArmZ = 0.2;
    headNodX = -0.06 * flick;
  } else if (action === "slam_plunger") {
    const cyc = frame * 0.34 + phase;
    const impact = Math.max(0, Math.sin(cyc));
    bodyY = impact * -0.04;
    torsoLeanX = 0.14 + impact * 0.28;
    lArmX = -1.65 + impact * 0.85;
    rArmX = -1.65 + impact * 0.85;
    lArmZ = -0.14;
    rArmZ = 0.14;
    headNodX = 0.18 * impact - 0.08;
  } else if (action === "push_note") {
    const u = Math.max(0, Math.min(1, localT / Math.max(1, shotEndFrame - shotStartFrame)));
    const push = Math.min(1, Math.max(0, u / 0.28));
    const pullBack = Math.min(1, Math.max(0, (u - 0.28) / 0.14));
    const settle = Math.sin(u * Math.PI * 1.5) * 0.02;
    bodyY = settle;
    torsoLeanX = 0.06 + (1 - pullBack) * 0.14 * push;
    torsoTwistY = 0.12;
    rArmX = interpolate(pullBack, [0, 1], [interpolate(push, [0, 1], [-0.85, -1.25]), -0.48]);
    rArmZ = 0.26;
    lArmX = -0.35;
    lArmZ = -0.35;
    headNodX = -0.05;
    headTurnY = 0.12;
  } else if (action === "glare_desk") {
    const j = frame * 0.22 + phase;
    bodyY = Math.sin(j) * 0.015;
    torsoLeanX = 0.18;
    torsoTwistY = -0.08;
    lArmX = -0.92;
    rArmX = -0.92;
    lArmZ = -0.28;
    rArmZ = 0.28;
    headNodX = 0.16 + Math.sin(j * 1.4) * 0.04;
    headTurnY = -0.14;
  } else if (action === "slap_tag") {
    const u = localU;
    const slap = Math.min(1, u / 0.34);
    const bounce = u > 0.34 ? Math.sin((u - 0.34) * 14) * Math.exp(-(u - 0.34) * 6) * 0.08 : 0;
    torsoLeanX = 0.16 * slap;
    torsoTwistY = 0.14;
    rArmX = interpolate(slap, [0, 0.45, 1], [-1.85, -1.35, -1.15]) + bounce;
    rArmZ = 0.24;
    rElbowX = -0.25;
    lArmX = -0.52;
    lArmZ = -0.32;
    headNodX = -0.04 + bounce * 0.5;
    headTurnY = 0.1;
  } else if (action === "tape_receipt") {
    const u = localU;
    if (u < 0.52) {
      const press = Math.min(1, u / 0.35);
      torsoLeanX = 0.12 * press;
      rArmX = interpolate(press, [0, 1], [-0.75, -1.38]);
      rArmZ = 0.18;
      rElbowX = -0.22;
      lArmX = -0.95;
      headNodX = 0.08;
    } else {
      const turn = Math.min(1, (u - 0.52) / 0.3);
      torsoTwistY = -0.35 * turn;
      rArmX = interpolate(turn, [0, 1], [-1.38, -0.45]);
      lArmX = -0.35;
      headTurnY = -0.25 * turn;
    }
  } else if (action === "spit_coffee") {
    const cyc = Math.sin(frame * 0.48 + phase);
    bodyY = Math.abs(cyc) * 0.03;
    torsoLeanX = -0.24 + cyc * 0.08;
    headNodX = -0.26 + cyc * 0.1;
    rArmX = -1.05;
    rArmZ = 0.35;
    rElbowX = -0.65;
    lArmX = -0.65 + cyc * 0.25;
    lArmZ = -0.45;
  } else if (action === "rub_hands") {
    const cyc = frame * 0.52 + phase;
    bodyY = Math.sin(frame * 0.18 + phase) * 0.02;
    torsoLeanX = 0.12;
    lArmX = -1.05 + Math.sin(cyc) * 0.14;
    rArmX = -1.05 - Math.sin(cyc) * 0.14;
    lArmZ = 0.28;
    rArmZ = -0.28;
    lElbowX = -0.78;
    rElbowX = -0.78;
    headNodX = 0.08 + Math.sin(cyc * 0.5) * 0.05;
  } else if (action === "pry_billboard") {
    const cyc = frame * 0.44 + phase;
    const yank = Math.sin(cyc);
    bodyY = Math.abs(yank) * 0.04;
    torsoLeanX = 0.14 - yank * 0.18;
    torsoTwistY = yank * 0.16;
    rArmX = -1.78 + yank * 0.42;
    rArmZ = 0.16;
    rElbowX = -0.35;
    lArmX = -1.62 + yank * 0.35;
    lArmZ = -0.16;
    headNodX = -0.18;
  } else if (action === "sip_coffee_toast") {
    const raise = Math.min(1, localU / 0.45);
    bodyY = Math.sin(frame * 0.14 + phase) * 0.02;
    torsoLeanX = -0.08;
    rArmX = interpolate(raise, [0, 1], [-0.55, -1.25]);
    rArmZ = 0.28;
    rElbowX = -0.55;
    lArmX = -0.32;
    lArmZ = -0.28;
    headNodX = -0.06;
    headTurnY = 0.12;
  } else if (action === "flip_tag") {
    const cyc = Math.sin(frame * 0.38 + phase);
    torsoLeanX = -0.05;
    rArmX = -1.15 + cyc * 0.22;
    rArmZ = 0.26;
    rElbowX = -0.58;
    lArmX = localU > 0.48 ? -1.85 : -0.35;
    lArmZ = localU > 0.48 ? 0.15 : -0.25;
    lElbowX = localU > 0.48 ? -0.95 : -0.2;
    headNodX = localU > 0.48 ? -0.08 : 0.04;
    headRollZ = -0.06;
  } else if (action === "thrust_phone") {
    const thrust = Math.sin(frame * 0.36 + phase) * 0.12;
    torsoLeanX = 0.16;
    rArmX = -1.55 + thrust;
    rArmZ = 0.12;
    rElbowX = -0.18;
    lArmX = -0.95;
    lArmZ = -0.22;
    headNodX = 0.08;
  }

  const keepActionArms =
    action === "slap_tag" ||
    action === "tape_receipt" ||
    action === "spit_coffee" ||
    action === "rub_hands" ||
    action === "pry_billboard" ||
    action === "sip_coffee_toast" ||
    action === "flip_tag" ||
    action === "thrust_phone";

  // Layer ReactionPoseLibrary beat blending when `spec.pose` / `spec.poseBeats` is authored
  if (reactionState) {
    bodyY = reactionState.bodyY;
    torsoLeanX = reactionState.torsoLeanX;
    torsoTwistY = reactionState.torsoTwistY;
    headNodX = reactionState.headNodX;
    headTurnY = reactionState.headTurnY;
    headRollZ = reactionState.headRollZ;
    if (!keepActionArms) {
      lArmX = reactionState.lArmX;
      lArmZ = reactionState.lArmZ;
      lElbowX = reactionState.lElbowX;
      rArmX = reactionState.rArmX;
      rArmZ = reactionState.rArmZ;
      rElbowX = reactionState.rElbowX;
    }
  }

  // Override right-arm chain cleanly with shoulder-parented PropInteractionController when configured
  const propChain = evaluatePropInteraction(spec.propInteraction, localU);
  if (propChain) {
    rArmX = propChain.armX;
    rArmZ = propChain.armZ;
    rElbowX = propChain.elbowX;
    rWristX = propChain.wristX;
    rWristY = propChain.wristY;
  }

  // Enforce zero boot/floor and hand/desk clipping bounds
  const bounded = clampFloorAndDeskBounds({
    baseY: py,
    bodyY,
    lArmX,
    rArmX,
    scale,
    floorY: spec.floorY,
    deskSurfaceY: spec.deskSurfaceY,
  });
  bodyY = bounded.bodyY;
  lArmX = bounded.lArmX;
  rArmX = bounded.rArmX;

  // Impaled arrows strictly embedded in straw torso/shoulders (never blocking eyes)
  const impaledSeeds = useMemo(() => {
    const n = spec.impaledArrows ?? 0;
    const list: Array<{ pos: [number, number, number]; rot: [number, number, number] }> = [];
    for (let i = 0; i < n; i++) {
      const rx = (random(`imp-${spec.id}-${i}-x`) - 0.5) * 0.44;
      const ry = 0.16 + random(`imp-${spec.id}-${i}-y`) * 0.48;
      const rz = 0.24 + random(`imp-${spec.id}-${i}-z`) * 0.08;
      const ax = 0.95 + (random(`imp-${spec.id}-${i}-ax`) - 0.5) * 0.3;
      const ay = (random(`imp-${spec.id}-${i}-ay`) - 0.5) * 0.45;
      list.push({ pos: [rx, ry, rz], rot: [ax, ay, 0] });
    }
    return list;
  }, [spec.id, spec.impaledArrows]);

  // Note: for bow, left arm holds the bow; for drumstick_pair, BOTH hands hold drumsticks;
  // for paint_brush, left hand automatically carries the paint_bucket!
  const leftProp: HeldProp =
    heldProp === "bow"
      ? "bow"
      : heldProp === "drumstick_pair"
        ? "drumstick_pair"
        : heldProp === "paint_brush"
          ? "paint_bucket"
          : heldProp === "gold_arrow"
            ? "gold_arrow"
            : "none";
  const rightProp: HeldProp =
    heldProp === "bow" ? "none" : heldProp;

  return (
    <group
      position={[px, py + bodyY, pz]}
      rotation={[0, spec.rotationY, 0]}
      scale={scale}
    >
      {/* Ground Contact Shadow Disc */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02 - bodyY, 0]}>
        <circleGeometry args={[0.42, 18]} />
        <meshBasicMaterial color="#000000" transparent opacity={0.35} depthWrite={false} />
      </mesh>

      {/* Left Leg */}
      <group position={[-0.14, 0.58, 0]} rotation={[lLegX, 0, 0]}>
        <mesh position={[0, -0.26, 0]}>
          <cylinderGeometry args={[0.095, 0.085, 0.52, 10]} />
          <meshStandardMaterial color={palette.pants} roughness={0.85} />
        </mesh>
        <mesh position={[0, -0.26, 0]} scale={[1.18, 1.04, 1.18]}>
          <cylinderGeometry args={[0.095, 0.085, 0.52, 10]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
        {/* Boot */}
        <mesh position={[0, -0.52, 0.04]}>
          <boxGeometry args={[0.16, 0.12, 0.24]} />
          <meshStandardMaterial color="#0F172A" roughness={0.9} />
        </mesh>
      </group>

      {/* Right Leg */}
      <group position={[0.14, 0.58, 0]} rotation={[rLegX, 0, 0]}>
        <mesh position={[0, -0.26, 0]}>
          <cylinderGeometry args={[0.095, 0.085, 0.52, 10]} />
          <meshStandardMaterial color={palette.pants} roughness={0.85} />
        </mesh>
        <mesh position={[0, -0.26, 0]} scale={[1.18, 1.04, 1.18]}>
          <cylinderGeometry args={[0.095, 0.085, 0.52, 10]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0, -0.52, 0.04]}>
          <boxGeometry args={[0.16, 0.12, 0.24]} />
          <meshStandardMaterial color="#0F172A" roughness={0.9} />
        </mesh>
      </group>

      {/* Torso Pivot */}
      <group position={[0, 0.58, 0]} rotation={[torsoLeanX, torsoTwistY, 0]}>
        {/* Main Tunic / Straw Bundle */}
        <mesh position={[0, 0.34, 0]}>
          <cylinderGeometry args={[0.25, 0.3, 0.68, 12]} />
          <meshStandardMaterial color={palette.tunic} roughness={0.75} />
        </mesh>
        <mesh position={[0, 0.34, 0]} scale={[1.09, 1.05, 1.09]}>
          <cylinderGeometry args={[0.25, 0.3, 0.68, 12]} />
          <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
        </mesh>

        {/* Waist Belt / Straw Rope Band */}
        <mesh position={[0, 0.16, 0]}>
          <cylinderGeometry args={[0.285, 0.295, 0.09, 12]} />
          <meshStandardMaterial color={palette.trim} roughness={0.5} metalness={0.2} />
        </mesh>

        {/* Straw Dummy Rope Cross-Bands & Dark Cloak Shoulder Wrap */}
        {spec.role === "straw_dummy" && (
          <>
            <mesh position={[0, 0.44, 0]}>
              <cylinderGeometry args={[0.268, 0.272, 0.06, 12]} />
              <meshStandardMaterial color="#78350F" roughness={0.9} />
            </mesh>
            {/* Dark cloak silhouette on upper back/shoulders */}
            <mesh position={[0, 0.36, -0.14]} rotation={[0.08, 0, 0]}>
              <boxGeometry args={[0.56, 0.64, 0.12]} />
              <meshStandardMaterial color="#1E293B" roughness={0.9} />
            </mesh>
          </>
        )}

        {/* Officer Cape (General / Enemy General) */}
        {(spec.role === "general" || spec.role === "enemy_general") && (
          <mesh
            position={[0, 0.28, -0.26]}
            rotation={[0.18 + Math.sin(frame * 0.15 + phase) * 0.06, 0, 0]}
          >
            <boxGeometry args={[0.54, 0.82, 0.05]} />
            <meshStandardMaterial
              color={spec.role === "general" ? "#1E3A8A" : "#450A0A"}
              roughness={0.85}
            />
          </mesh>
        )}

        {/* Enemy Archer Quiver on Back */}
        {spec.role === "enemy_archer" && (
          <group position={[0.12, 0.45, -0.25]} rotation={[0, 0, -0.35]}>
            <mesh>
              <cylinderGeometry args={[0.075, 0.06, 0.44, 8]} />
              <meshStandardMaterial color="#78350F" roughness={0.85} />
            </mesh>
            {[-0.02, 0.02].map((ox, i) => (
              <mesh key={i} position={[ox, 0.25, 0]}>
                <coneGeometry args={[0.025, 0.1, 6]} />
                <meshStandardMaterial color="#EF4444" />
              </mesh>
            ))}
          </group>
        )}

        {/* Dutch Captain Double-Breasted Brass Buttons & Gold Epaulettes */}
        {spec.role === "dutch_captain" && (
          <group>
            {[-0.24, 0.24].map((ex, i) => (
              <mesh key={i} position={[ex, 0.67, 0]}>
                <boxGeometry args={[0.18, 0.06, 0.14]} />
                <meshStandardMaterial color="#FACC15" metalness={0.5} roughness={0.35} />
              </mesh>
            ))}
            {[-0.09, 0.09].map((bx, i) =>
              [0.32, 0.46, 0.58].map((by, j) => (
                <mesh key={`${i}-${j}`} position={[bx, by, 0.27]}>
                  <sphereGeometry args={[0.026, 8, 8]} />
                  <meshStandardMaterial color="#FACC15" metalness={0.5} roughness={0.3} />
                </mesh>
              ))
            )}
          </group>
        )}

        {/* Dutch Sailor Crisp White Navy Collar Flap & Neckerchief */}
        {spec.role === "dutch_sailor" && (
          <group>
            <mesh position={[0, 0.64, 0]}>
              <cylinderGeometry args={[0.258, 0.278, 0.09, 14]} />
              <meshStandardMaterial color="#F8FAFC" roughness={0.75} />
            </mesh>
            <mesh position={[0, 0.55, 0.23]} rotation={[0, 0, Math.PI / 4]}>
              <boxGeometry args={[0.14, 0.14, 0.07]} />
              <meshStandardMaterial color="#0F172A" roughness={0.8} />
            </mesh>
          </group>
        )}

        {/* Japanese Pilot Aviator Scarf & Fur Collar */}
        {spec.role === "japanese_pilot" && (
          <group>
            <mesh position={[0, 0.66, 0]} rotation={[Math.PI / 2, 0, 0]}>
              <torusGeometry args={[0.23, 0.075, 8, 16]} />
              <meshStandardMaterial color="#FEF3C7" roughness={0.9} />
            </mesh>
            <mesh position={[0.12, 0.44, -0.27]} rotation={[0.3 + Math.sin(frame * 0.25 + phase) * 0.1, 0, 0]}>
              <boxGeometry args={[0.14, 0.45, 0.03]} />
              <meshStandardMaterial color="#F8FAFC" roughness={0.85} />
            </mesh>
          </group>
        )}

        {/* Herbert Dow White Shirt Collar, Tie & Gold Watch Chain */}
        {spec.role === "herbert_dow" && (
          <group>
            <mesh position={[0, 0.66, 0]}>
              <cylinderGeometry args={[0.268, 0.285, 0.085, 14]} />
              <meshStandardMaterial color="#F8FAFC" roughness={0.75} />
            </mesh>
            <mesh position={[0, 0.46, 0.275]}>
              <boxGeometry args={[0.08, 0.34, 0.03]} />
              <meshStandardMaterial color="#B91C1C" roughness={0.7} />
            </mesh>
            <mesh position={[0.12, 0.22, 0.29]} rotation={[0, 0, 0.3]}>
              <torusGeometry args={[0.09, 0.012, 6, 12, Math.PI]} />
              <meshStandardMaterial color="#FACC15" metalness={0.6} roughness={0.3} />
            </mesh>
          </group>
        )}

        {/* German Envoy Trench Coat Lapels & Crimson Tie */}
        {spec.role === "german_envoy" && (
          <group>
            <mesh position={[0, 0.66, 0]}>
              <cylinderGeometry args={[0.27, 0.29, 0.11, 14]} />
              <meshStandardMaterial color="#111827" roughness={0.85} />
            </mesh>
            <mesh position={[0, 0.44, 0.27]}>
              <boxGeometry args={[0.08, 0.36, 0.03]} />
              <meshStandardMaterial color="#991B1B" roughness={0.7} />
            </mesh>
            <mesh position={[0, 0.18, -0.24]} rotation={[0.12, 0, 0]}>
              <boxGeometry args={[0.56, 0.85, 0.06]} />
              <meshStandardMaterial color="#1F2937" roughness={0.85} />
            </mesh>
          </group>
        )}

        {/* Cartel Boss Gold Watch Chain, Silk Cravat & Coat Tail */}
        {spec.role === "cartel_boss" && (
          <group>
            <mesh position={[0, 0.66, 0]}>
              <cylinderGeometry args={[0.25, 0.27, 0.08, 14]} />
              <meshStandardMaterial color="#F8FAFC" roughness={0.75} />
            </mesh>
            <mesh position={[0, 0.46, 0.27]}>
              <boxGeometry args={[0.11, 0.32, 0.03]} />
              <meshStandardMaterial color="#DC2626" roughness={0.55} />
            </mesh>
            {[-0.08, 0.08].map((bx, i) => (
              <mesh key={i} position={[bx, 0.34, 0.28]}>
                <sphereGeometry args={[0.025, 8, 8]} />
                <meshStandardMaterial color="#FACC15" metalness={0.6} />
              </mesh>
            ))}
          </group>
        )}

        {/* Secret Agent Trench Collar */}
        {spec.role === "secret_agent" && (
          <group>
            <mesh position={[0, 0.66, 0]}>
              <cylinderGeometry args={[0.265, 0.285, 0.11, 14]} />
              <meshStandardMaterial color="#574029" roughness={0.88} />
            </mesh>
            <mesh position={[0, 0.2, -0.24]} rotation={[0.1, 0, 0]}>
              <boxGeometry args={[0.54, 0.8, 0.05]} />
              <meshStandardMaterial color="#6B4F35" roughness={0.88} />
            </mesh>
          </group>
        )}

        {/* Tim Mechanic Denim Coveralls Flush Collar, Chest Pocket & Work Belt */}
        {spec.role === "tim_mechanic" && (
          <group>
            <mesh position={[0, 0.66, 0.01]}>
              <cylinderGeometry args={[0.252, 0.272, 0.078, 14]} />
              <meshStandardMaterial color="#F8FAFC" roughness={0.75} />
            </mesh>
            <mesh position={[0.11, 0.45, 0.255]}>
              <boxGeometry args={[0.13, 0.14, 0.025]} />
              <meshStandardMaterial color="#1E3A8A" roughness={0.75} />
            </mesh>
            <mesh position={[0, 0.16, 0]}>
              <cylinderGeometry args={[0.295, 0.305, 0.08, 12]} />
              <meshStandardMaterial color="#451A03" roughness={0.85} />
            </mesh>
          </group>
        )}

        {/* Big Rex Charcoal Suit with Gold-Trimmed Vest Lapels & Crimson Tie */}
        {spec.role === "big_rex" && (
          <group>
            <mesh position={[0, 0.66, 0]}>
              <cylinderGeometry args={[0.255, 0.275, 0.08, 14]} />
              <meshStandardMaterial color="#F8FAFC" roughness={0.72} />
            </mesh>
            <mesh position={[0, 0.47, 0.272]}>
              <boxGeometry args={[0.10, 0.31, 0.03]} />
              <meshStandardMaterial color="#B91C1C" roughness={0.55} />
            </mesh>
            {/* Gold Vest Trim Lapel Strips */}
            <mesh position={[-0.09, 0.46, 0.27]} rotation={[0, 0, -0.26]}>
              <boxGeometry args={[0.045, 0.36, 0.03]} />
              <meshStandardMaterial color="#FACC15" metalness={0.5} roughness={0.35} />
            </mesh>
            <mesh position={[0.09, 0.46, 0.27]} rotation={[0, 0, 0.26]}>
              <boxGeometry args={[0.045, 0.36, 0.03]} />
              <meshStandardMaterial color="#FACC15" metalness={0.5} roughness={0.35} />
            </mesh>
            {[0.24, 0.36].map((by, i) => (
              <mesh key={i} position={[0, by, 0.288]}>
                <sphereGeometry args={[0.025, 8, 8]} />
                <meshStandardMaterial color="#FACC15" metalness={0.6} />
              </mesh>
            ))}
          </group>
        )}

        {/* Head Pivot */}
        <group position={[0, 0.94, 0]} rotation={[headNodX, headTurnY, headRollZ]}>
          {/* Shaded 3D Skin Sphere */}
          <mesh scale={[1, 0.96, 0.94]}>
            <sphereGeometry args={[0.32, 22, 18]} />
            <meshStandardMaterial color={palette.skin} roughness={0.75} />
          </mesh>
          {/* Black Comic Outline Shell */}
          <mesh scale={[1.09, 1.05, 1.03]}>
            <sphereGeometry args={[0.32, 22, 18]} />
            <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
          </mesh>
          {/* Curved Front Face Expression Overlay */}
          <mesh scale={[1, 0.96, 0.94]}>
            <sphereGeometry
              args={[
                0.327,
                20,
                16,
                Math.PI * 0.24,
                Math.PI * 0.52,
                Math.PI * 0.22,
                Math.PI * 0.56,
              ]}
            />
            <meshBasicMaterial
              map={faceTex}
              transparent
              depthWrite={false}
              polygonOffset
              polygonOffsetFactor={-1}
            />
          </mesh>

          {/* Faction Headwear */}
          {spec.role === "general" && (
            <group position={[0, 0.14, 0]}>
              <mesh>
                <sphereGeometry args={[0.34, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.55]} />
                <meshStandardMaterial color="#CBD5E1" metalness={0.45} roughness={0.35} />
              </mesh>
              <mesh scale={1.08}>
                <sphereGeometry args={[0.34, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.55]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              <mesh position={[0, 0.04, 0]}>
                <cylinderGeometry args={[0.355, 0.355, 0.07, 18]} />
                <meshStandardMaterial color="#FACC15" metalness={0.4} roughness={0.35} />
              </mesh>
              {/* Red Officer Plume */}
              <mesh position={[0, 0.38, -0.02]}>
                <coneGeometry args={[0.09, 0.28, 8]} />
                <meshStandardMaterial color="#DC2626" roughness={0.6} />
              </mesh>
            </group>
          )}

          {spec.role === "soldier" && (
            <group position={[0, 0.13, 0]}>
              <mesh>
                <sphereGeometry args={[0.34, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.52]} />
                <meshStandardMaterial color="#94A3B8" metalness={0.4} roughness={0.45} />
              </mesh>
              <mesh scale={1.08}>
                <sphereGeometry args={[0.34, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.52]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
            </group>
          )}

          {spec.role === "drummer" && (
            <group position={[0, 0, 0]}>
              <mesh position={[0, 0, 0]}>
                <sphereGeometry args={[0.335, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.38]} />
                <meshStandardMaterial color="#1E293B" roughness={0.9} />
              </mesh>
              {/* Crimson Headband cleanly above eyebrows, flush with hair */}
              <mesh position={[0, 0.165, 0]}>
                <cylinderGeometry args={[0.315, 0.338, 0.075, 16]} />
                <meshStandardMaterial color="#EF4444" roughness={0.65} />
              </mesh>
            </group>
          )}

          {spec.role === "enemy_general" && (
            <group position={[0, 0.14, 0]}>
              <mesh>
                <sphereGeometry args={[0.345, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.55]} />
                <meshStandardMaterial color="#1E293B" metalness={0.5} roughness={0.35} />
              </mesh>
              <mesh scale={1.08}>
                <sphereGeometry args={[0.345, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.55]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              {/* Twin Gold Horns */}
              {[-1, 1].map((side) => (
                <mesh
                  key={side}
                  position={[side * 0.28, 0.24, 0]}
                  rotation={[0, 0, side * -0.55]}
                >
                  <coneGeometry args={[0.065, 0.32, 8]} />
                  <meshStandardMaterial color="#FACC15" metalness={0.5} roughness={0.3} />
                </mesh>
              ))}
            </group>
          )}

          {spec.role === "enemy_archer" && (
            <group position={[0, 0.06, 0]}>
              <mesh>
                <sphereGeometry args={[0.338, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.46]} />
                <meshStandardMaterial color="#334155" metalness={0.45} roughness={0.45} />
              </mesh>
              <mesh position={[0, 0.18, 0]}>
                <coneGeometry args={[0.44, 0.24, 16]} />
                <meshStandardMaterial color="#475569" metalness={0.4} roughness={0.45} />
              </mesh>
              <mesh position={[0, 0.18, 0]} scale={1.06}>
                <coneGeometry args={[0.44, 0.24, 16]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
            </group>
          )}

          {spec.role === "straw_dummy" && (
            <group position={[0, 0.06, 0]}>
              <mesh>
                <sphereGeometry args={[0.335, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.46]} />
                <meshStandardMaterial color="#1E293B" roughness={0.9} />
              </mesh>
              {/* Conical dark hood/straw hat cleanly covering crown */}
              <mesh position={[0, 0.18, 0]}>
                <coneGeometry args={[0.42, 0.26, 12]} />
                <meshStandardMaterial color="#334155" roughness={0.9} />
              </mesh>
              {/* Tied straw top tuft */}
              <mesh position={[0, 0.32, 0]}>
                <coneGeometry args={[0.13, 0.18, 8]} />
                <meshStandardMaterial color="#EAB308" roughness={0.95} />
              </mesh>
            </group>
          )}

          {spec.role === "dutch_captain" && (
            <group position={[0, 0.08, 0]}>
              {/* Dark Navy Officer Band snug on head */}
              <mesh position={[0, 0.1, 0]}>
                <cylinderGeometry args={[0.33, 0.328, 0.11, 20]} />
                <meshStandardMaterial color="#0F172A" roughness={0.7} />
              </mesh>
              {/* Crisp White Peaked Officer Crown */}
              <mesh position={[0, 0.2, 0]}>
                <cylinderGeometry args={[0.38, 0.335, 0.13, 20]} />
                <meshStandardMaterial color="#F8FAFC" roughness={0.65} />
              </mesh>
              <mesh position={[0, 0.2, 0]} scale={1.06}>
                <cylinderGeometry args={[0.38, 0.335, 0.13, 20]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              {/* Black Glossy Peak Visor */}
              <mesh position={[0, 0.06, 0.28]} rotation={[0.25, 0, 0]}>
                <boxGeometry args={[0.38, 0.032, 0.24]} />
                <meshStandardMaterial color="#090D16" roughness={0.35} />
              </mesh>
              {/* Gold Naval Anchor Crest */}
              <mesh position={[0, 0.18, 0.34]}>
                <sphereGeometry args={[0.048, 10, 10]} />
                <meshStandardMaterial color="#FACC15" metalness={0.5} roughness={0.3} />
              </mesh>
            </group>
          )}

          {spec.role === "dutch_sailor" && (
            <group position={[0, 0.06, 0]}>
              {/* Snug Navy Cap Base */}
              <mesh>
                <sphereGeometry args={[0.338, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.45]} />
                <meshStandardMaterial color="#0F172A" roughness={0.8} />
              </mesh>
              {/* Classic White Dutch Sailor Flat-Top Cap */}
              <mesh position={[0, 0.19, 0]}>
                <cylinderGeometry args={[0.37, 0.325, 0.11, 18]} />
                <meshStandardMaterial color="#F8FAFC" roughness={0.7} />
              </mesh>
              <mesh position={[0, 0.19, 0]} scale={1.06}>
                <cylinderGeometry args={[0.37, 0.325, 0.11, 18]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              {/* Navy Tally Band */}
              <mesh position={[0, 0.13, 0]}>
                <cylinderGeometry args={[0.335, 0.335, 0.045, 18]} />
                <meshStandardMaterial color="#1E3A8A" roughness={0.75} />
              </mesh>
            </group>
          )}

          {spec.role === "japanese_pilot" && (
            <group position={[0, 0.02, 0]}>
              {/* Brown Leather Aviator Skullcap */}
              <mesh>
                <sphereGeometry args={[0.338, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.56]} />
                <meshStandardMaterial color="#78350F" roughness={0.7} />
              </mesh>
              <mesh scale={1.07}>
                <sphereGeometry args={[0.338, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.56]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              {/* Aviator Ear Flaps */}
              {[-0.31, 0.31].map((ex, i) => (
                <mesh key={i} position={[ex, -0.02, 0]}>
                  <boxGeometry args={[0.07, 0.22, 0.16]} />
                  <meshStandardMaterial color="#78350F" roughness={0.75} />
                </mesh>
              ))}
              {/* Raised Brass & Cyan Glass Goggles on Forehead */}
              {[-0.1, 0.1].map((gx, i) => (
                <group key={i} position={[gx, 0.2, 0.28]}>
                  <mesh rotation={[Math.PI / 2, 0, 0]}>
                    <cylinderGeometry args={[0.075, 0.075, 0.05, 12]} />
                    <meshStandardMaterial color="#94A3B8" metalness={0.5} roughness={0.35} />
                  </mesh>
                  <mesh position={[0, 0, 0.026]} rotation={[Math.PI / 2, 0, 0]}>
                    <cylinderGeometry args={[0.058, 0.058, 0.015, 12]} />
                    <meshStandardMaterial color="#38BDF8" roughness={0.2} metalness={0.3} />
                  </mesh>
                </group>
              ))}
            </group>
          )}

          {spec.role === "dockworker" && (
            <group position={[0, 0.08, 0]}>
              {/* Wide-Brim Australian Slouch Work Hat */}
              <mesh position={[0, 0.12, 0]}>
                <cylinderGeometry args={[0.48, 0.48, 0.032, 20]} />
                <meshStandardMaterial color="#92400E" roughness={0.85} />
              </mesh>
              <mesh position={[0, 0.12, 0]} scale={[1.05, 1.15, 1.05]}>
                <cylinderGeometry args={[0.48, 0.48, 0.032, 20]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              <mesh position={[0, 0.21, 0]}>
                <cylinderGeometry args={[0.27, 0.31, 0.17, 16]} />
                <meshStandardMaterial color="#78350F" roughness={0.85} />
              </mesh>
              <mesh position={[0, 0.15, 0]}>
                <cylinderGeometry args={[0.312, 0.312, 0.04, 16]} />
                <meshStandardMaterial color="#1E293B" roughness={0.8} />
              </mesh>
            </group>
          )}

          {spec.role === "herbert_dow" && (
            <group position={[0, 0.02, -0.01]}>
              {/* Neat 1900s Parted Chestnut Hair Cap */}
              <mesh>
                <sphereGeometry args={[0.336, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.43]} />
                <meshStandardMaterial color="#451A03" roughness={0.88} />
              </mesh>
              <mesh scale={1.07}>
                <sphereGeometry args={[0.336, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.43]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              <mesh position={[-0.07, 0.26, 0.14]} rotation={[0.15, 0.15, -0.18]} scale={[0.95, 0.42, 0.72]}>
                <sphereGeometry args={[0.22, 12, 10]} />
                <meshStandardMaterial color="#5C2D16" roughness={0.88} />
              </mesh>
            </group>
          )}

          {spec.role === "german_envoy" && (
            <group position={[0, 0.08, 0]}>
              {/* Dark Homburg Envoy Hat with Crimson Band */}
              <mesh position={[0, 0.11, 0]}>
                <cylinderGeometry args={[0.43, 0.43, 0.032, 20]} />
                <meshStandardMaterial color="#111827" roughness={0.78} />
              </mesh>
              <mesh position={[0, 0.11, 0]} scale={[1.06, 1.15, 1.06]}>
                <cylinderGeometry args={[0.43, 0.43, 0.032, 20]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              <mesh position={[0, 0.22, 0]}>
                <cylinderGeometry args={[0.26, 0.31, 0.2, 16]} />
                <meshStandardMaterial color="#1F2937" roughness={0.78} />
              </mesh>
              <mesh position={[0, 0.14, 0]}>
                <cylinderGeometry args={[0.314, 0.314, 0.045, 16]} />
                <meshStandardMaterial color="#991B1B" roughness={0.7} />
              </mesh>
            </group>
          )}

          {spec.role === "cartel_boss" && (
            <group position={[0, 0.09, 0]}>
              {/* Tall Executive Silk Top Hat with Gold Band */}
              <mesh position={[0, 0.1, 0]}>
                <cylinderGeometry args={[0.44, 0.44, 0.034, 20]} />
                <meshStandardMaterial color="#0F172A" roughness={0.65} />
              </mesh>
              <mesh position={[0, 0.1, 0]} scale={[1.06, 1.15, 1.06]}>
                <cylinderGeometry args={[0.44, 0.44, 0.034, 20]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              <mesh position={[0, 0.31, 0]}>
                <cylinderGeometry args={[0.31, 0.28, 0.4, 18]} />
                <meshStandardMaterial color="#0F172A" roughness={0.6} />
              </mesh>
              <mesh position={[0, 0.31, 0]} scale={[1.07, 1.04, 1.07]}>
                <cylinderGeometry args={[0.31, 0.28, 0.4, 18]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              <mesh position={[0, 0.14, 0]}>
                <cylinderGeometry args={[0.292, 0.286, 0.055, 18]} />
                <meshStandardMaterial color="#FACC15" metalness={0.5} roughness={0.35} />
              </mesh>
            </group>
          )}

          {spec.role === "secret_agent" && (
            <group position={[0, 0.07, 0]} rotation={[0.08, 0, -0.06]}>
              {/* Undercover Detective Fedora Pulled Low */}
              <mesh position={[0, 0.1, 0]}>
                <cylinderGeometry args={[0.45, 0.45, 0.03, 20]} />
                <meshStandardMaterial color="#1E293B" roughness={0.82} />
              </mesh>
              <mesh position={[0, 0.1, 0]} scale={[1.06, 1.15, 1.06]}>
                <cylinderGeometry args={[0.45, 0.45, 0.03, 20]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              <mesh position={[0, 0.2, 0]}>
                <cylinderGeometry args={[0.26, 0.31, 0.18, 16]} />
                <meshStandardMaterial color="#334155" roughness={0.82} />
              </mesh>
              <mesh position={[0, 0.13, 0]}>
                <cylinderGeometry args={[0.312, 0.312, 0.04, 16]} />
                <meshStandardMaterial color="#0F172A" roughness={0.8} />
              </mesh>
            </group>
          )}

          {spec.role === "tim_mechanic" && (
            <group position={[0, 0.125, -0.01]}>
              {/* Slate-Blue Mechanic Baseball Cap Crown + Up-Tilted Visor (keeps eyes 100% clear) */}
              <mesh>
                <sphereGeometry args={[0.338, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.46]} />
                <meshStandardMaterial color="#1E3A8A" roughness={0.78} />
              </mesh>
              <mesh scale={1.07}>
                <sphereGeometry args={[0.338, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.46]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              {/* Gently Upturned Front Cap Brim */}
              <mesh position={[0, 0.03, 0.29]} rotation={[-0.08, 0, 0]}>
                <boxGeometry args={[0.38, 0.042, 0.25]} />
                <meshStandardMaterial color="#172554" roughness={0.75} />
              </mesh>
              <mesh position={[0, 0.03, 0.29]} rotation={[-0.08, 0, 0]} scale={[1.08, 1.25, 1.08]}>
                <boxGeometry args={[0.38, 0.042, 0.25]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
            </group>
          )}

          {spec.role === "big_rex" && (
            <group position={[0, 0.04, -0.02]}>
              {/* Executive Side & Back Hair Fringe Around Smooth Bald Crown (matches thumbnail) */}
              {[-0.29, 0.29].map((hx, i) => (
                <mesh key={i} position={[hx, 0.04, -0.02]} scale={[0.45, 0.72, 0.85]}>
                  <sphereGeometry args={[0.14, 10, 10]} />
                  <meshStandardMaterial color="#7C2D12" roughness={0.85} />
                </mesh>
              ))}
              <mesh position={[0, 0.02, -0.22]} scale={[1.35, 0.65, 0.55]}>
                <sphereGeometry args={[0.2, 12, 10]} />
                <meshStandardMaterial color="#7C2D12" roughness={0.85} />
              </mesh>
            </group>
          )}

          {spec.role === "angry_driver" && (
            <group position={[0, 0.05, 0]}>
              <mesh>
                <sphereGeometry args={[0.336, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.45]} />
                <meshStandardMaterial color="#334155" roughness={0.88} />
              </mesh>
              <mesh position={[0, 0.11, 0]}>
                <cylinderGeometry args={[0.338, 0.34, 0.07, 16]} />
                <meshStandardMaterial color="#475569" roughness={0.88} />
              </mesh>
            </group>
          )}
        </group>

        {/* Strict Hierarchical Shoulder -> Upper Arm -> Elbow -> Forearm -> Wrist -> Hand/Prop Chain */}
        {[
          {
            key: "left",
            shoulderX: -0.32,
            armX: lArmX,
            armZ: lArmZ,
            elbowX: lElbowX,
            wristX: 0,
            wristY: 0,
            prop: leftProp,
            attachedProp: undefined,
          },
          {
            key: "right",
            shoulderX: 0.32,
            armX: rArmX,
            armZ: rArmZ,
            elbowX: rElbowX,
            wristX: rWristX,
            wristY: rWristY,
            prop: rightProp,
            attachedProp: propChain?.attachedProp,
          },
        ].map((arm) => (
          <group key={arm.key} position={[arm.shoulderX, 0.62, 0]} rotation={[arm.armX, 0, arm.armZ]}>
            {/* Upper Arm */}
            <mesh position={[0, -0.11, 0]}>
              <cylinderGeometry args={[0.08, 0.075, 0.22, 10]} />
              <meshStandardMaterial color={palette.tunic} roughness={0.75} />
            </mesh>
            <mesh position={[0, -0.11, 0]} scale={[1.18, 1.05, 1.18]}>
              <cylinderGeometry args={[0.08, 0.075, 0.22, 10]} />
              <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
            </mesh>
            {/* Elbow Pivot -> Forearm -> Wrist/Gloved Hand */}
            <group position={[0, -0.22, 0]} rotation={[arm.elbowX, 0, 0]}>
              <mesh position={[0, -0.11, 0]}>
                <cylinderGeometry args={[0.074, 0.068, 0.22, 10]} />
                <meshStandardMaterial color={palette.tunic} roughness={0.75} />
              </mesh>
              <mesh position={[0, -0.11, 0]} scale={[1.18, 1.05, 1.18]}>
                <cylinderGeometry args={[0.074, 0.068, 0.22, 10]} />
                <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
              </mesh>
              {/* Wrist Pivot -> Hand + Parented Held Prop */}
              <group position={[0, -0.24, 0]} rotation={[arm.wristX, arm.wristY, 0]}>
                <mesh>
                  <sphereGeometry args={[0.085, 10, 10]} />
                  <meshStandardMaterial color={palette.skin} roughness={0.75} />
                </mesh>
                <mesh scale={1.14}>
                  <sphereGeometry args={[0.085, 10, 10]} />
                  <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
                </mesh>
                <HeldPropMesh prop={arm.prop} drawPull={drawPull} />
                {arm.attachedProp && (
                  <group position={[0, arm.attachedProp.worldClearY, 0.14]} rotation={[Math.PI * 0.44, 0, 0]}>
                    <mesh>
                      <boxGeometry
                        args={
                          arm.attachedProp.kind === "sign"
                            ? [0.46, 0.26, 0.03]
                            : [0.36, 0.24, 0.024]
                        }
                      />
                      <meshStandardMaterial
                        color={arm.attachedProp.kind === "sign" ? "#B91C1C" : "#FFFBEB"}
                        roughness={0.75}
                      />
                    </mesh>
                    <mesh scale={[1.05, 1.08, 1.35]}>
                      <boxGeometry
                        args={
                          arm.attachedProp.kind === "sign"
                            ? [0.46, 0.26, 0.03]
                            : [0.36, 0.24, 0.024]
                        }
                      />
                      <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
                    </mesh>
                  </group>
                )}
              </group>
            </group>
          </group>
        ))}

        {/* Impaled Arrows Stuck in Torso/Shoulders */}
        {impaledSeeds.map((imp, idx) => (
          <group key={idx} position={imp.pos} rotation={imp.rot}>
            <mesh>
              <cylinderGeometry args={[0.015, 0.015, 0.68, 6]} />
              <meshStandardMaterial color="#78350F" roughness={0.8} />
            </mesh>
            <mesh position={[0, 0.34, 0]}>
              <coneGeometry args={[0.045, 0.1, 4]} />
              <meshStandardMaterial color="#EF4444" roughness={0.7} />
            </mesh>
          </group>
        ))}
      </group>
    </group>
  );
};
