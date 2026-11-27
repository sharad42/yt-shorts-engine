import React, { useMemo } from "react";
import { Easing, interpolate, random, useCurrentFrame } from "remotion";
import * as THREE from "three";
import {
  ActorAction,
  ActorRole,
  ActorSpec,
  CharacterMood,
  HeldProp,
} from "../types/scene";

const OUTLINE_COLOR = "#090D16";

// Bounded global cache for crisp 256x256 facial feature textures
const FACE_TEXTURE_CACHE = new Map<string, THREE.CanvasTexture>();

function getFaceTexture(
  role: ActorRole,
  mood: CharacterMood,
  blink: boolean,
  mouthState: 0 | 1 | 2
): THREE.CanvasTexture {
  const key = `${role}|${mood}|${blink ? 1 : 0}|${mouthState}`;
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
      } else if (mood === "shocked") {
        for (const ex of [leftX, rightX]) {
          ctx.fillStyle = "#FFFFFF";
          ctx.strokeStyle = OUTLINE_COLOR;
          ctx.lineWidth = 7;
          ctx.beginPath();
          ctx.arc(ex, eyeY, 22, 0, Math.PI * 2);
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
      } else if (mood === "smug") {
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

      // Beard / mustache for general & enemy_general (drawn before mouth)
      if (role === "enemy_general") {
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
      } else if (mood === "smug") {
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

  const faceTex = useMemo(
    () => getFaceTexture(spec.role, spec.mood, isBlinking, mouthState),
    [spec.role, spec.mood, isBlinking, mouthState]
  );

  // Compute procedural joint angles based on action
  const action: ActorAction = spec.action;
  const localT = frame - shotStartFrame;
  let bodyY = 0;
  let torsoLeanX = 0;
  let torsoTwistY = 0;
  let headNodX = 0;
  let headTurnY = 0;
  let lArmX = 0.1;
  let lArmZ = -0.18;
  let rArmX = 0.1;
  let rArmZ = 0.18;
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
  }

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

        {/* Head Pivot */}
        <group position={[0, 0.94, 0]} rotation={[headNodX, headTurnY, 0]}>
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
        </group>

        {/* Left Shoulder -> Arm -> Hand */}
        <group position={[-0.32, 0.62, 0]} rotation={[lArmX, 0, lArmZ]}>
          <mesh position={[0, -0.22, 0]}>
            <cylinderGeometry args={[0.08, 0.072, 0.44, 10]} />
            <meshStandardMaterial color={palette.tunic} roughness={0.75} />
          </mesh>
          <mesh position={[0, -0.22, 0]} scale={[1.18, 1.05, 1.18]}>
            <cylinderGeometry args={[0.08, 0.072, 0.44, 10]} />
            <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
          </mesh>
          <mesh position={[0, -0.46, 0]}>
            <sphereGeometry args={[0.085, 10, 10]} />
            <meshStandardMaterial color={palette.skin} roughness={0.75} />
          </mesh>
          <group position={[0, -0.46, 0]}>
            <HeldPropMesh prop={leftProp} drawPull={drawPull} />
          </group>
        </group>

        {/* Right Shoulder -> Arm -> Hand */}
        <group position={[0.32, 0.62, 0]} rotation={[rArmX, 0, rArmZ]}>
          <mesh position={[0, -0.22, 0]}>
            <cylinderGeometry args={[0.08, 0.072, 0.44, 10]} />
            <meshStandardMaterial color={palette.tunic} roughness={0.75} />
          </mesh>
          <mesh position={[0, -0.22, 0]} scale={[1.18, 1.05, 1.18]}>
            <cylinderGeometry args={[0.08, 0.072, 0.44, 10]} />
            <meshBasicMaterial color={OUTLINE_COLOR} side={THREE.BackSide} />
          </mesh>
          <mesh position={[0, -0.46, 0]}>
            <sphereGeometry args={[0.085, 10, 10]} />
            <meshStandardMaterial color={palette.skin} roughness={0.75} />
          </mesh>
          <group position={[0, -0.46, 0]}>
            <HeldPropMesh prop={rightProp} drawPull={drawPull} />
          </group>
        </group>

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
