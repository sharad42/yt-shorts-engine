import React, { useMemo } from "react";
import { random, useCurrentFrame } from "remotion";
import * as THREE from "three";

const OUTLINE = "#090D16";

const TIRE_TAG_TEX_CACHE = new Map<string, THREE.CanvasTexture>();

function getPriceTagTexture(oldPrice = "$200", newPrice = "$9"): THREE.CanvasTexture {
  const key = `${oldPrice}|${newPrice}`;
  const hit = TIRE_TAG_TEX_CACHE.get(key);
  if (hit) return hit;
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 384;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#FACC15";
    ctx.fillRect(0, 0, 256, 384);
    ctx.strokeStyle = "#090D16";
    ctx.lineWidth = 14;
    ctx.strokeRect(7, 7, 242, 370);
    // Punch hole at top
    ctx.fillStyle = "#090D16";
    ctx.beginPath();
    ctx.arc(128, 42, 16, 0, Math.PI * 2);
    ctx.fill();
    // Old price crossed out in red
    ctx.fillStyle = "#111827";
    ctx.font = "900 58px sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(oldPrice, 128, 136);
    ctx.strokeStyle = "#DC2626";
    ctx.lineWidth = 12;
    ctx.beginPath();
    ctx.moveTo(44, 162);
    ctx.lineTo(212, 108);
    ctx.stroke();
    // Bold $9
    ctx.fillStyle = "#090D16";
    ctx.font = "900 124px sans-serif";
    ctx.fillText(newPrice, 128, 272);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  TIRE_TAG_TEX_CACHE.set(key, tex);
  return tex;
}

let CACHED_RECEIPT_TEX: THREE.CanvasTexture | null = null;
function getYellowReceiptTexture(): THREE.CanvasTexture {
  if (CACHED_RECEIPT_TEX) return CACHED_RECEIPT_TEX;
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 384;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#FEF08A";
    ctx.fillRect(0, 0, 256, 384);
    ctx.strokeStyle = "#CA8A04";
    ctx.lineWidth = 8;
    ctx.strokeRect(4, 4, 248, 376);
    // Header bars (abstract receipt rows — zero spoiler text!)
    ctx.fillStyle = "#0F172A";
    ctx.fillRect(46, 42, 164, 22);
    ctx.fillStyle = "#475569";
    for (let y = 96; y <= 236; y += 34) {
      ctx.fillRect(36, y, 118, 12);
      ctx.fillRect(178, y, 42, 12);
    }
    ctx.strokeStyle = "#0F172A";
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(32, 274);
    ctx.lineTo(224, 274);
    ctx.stroke();
    ctx.fillStyle = "#B91C1C";
    ctx.fillRect(38, 298, 92, 28);
    ctx.fillStyle = "#0F172A";
    ctx.fillRect(156, 298, 66, 28);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  CACHED_RECEIPT_TEX = tex;
  return tex;
}

const SIGN_TEX_CACHE = new Map<string, THREE.CanvasTexture>();
function getShopSignTexture(
  title: string,
  bg: string,
  fg: string,
  border: string,
  sub = ""
): THREE.CanvasTexture {
  const key = `${title}|${bg}|${fg}|${border}|${sub}`;
  const hit = SIGN_TEX_CACHE.get(key);
  if (hit) return hit;
  const canvas = document.createElement("canvas");
  canvas.width = 768;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, 768, 256);
    ctx.strokeStyle = border;
    ctx.lineWidth = 14;
    ctx.strokeRect(10, 10, 748, 236);
    ctx.fillStyle = fg;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    if (sub) {
      ctx.font = "900 72px sans-serif";
      ctx.fillText(title, 384, 96, 700);
      ctx.fillStyle = "#FDE047";
      ctx.font = "800 44px sans-serif";
      ctx.fillText(sub, 384, 178, 700);
    } else {
      ctx.font = title.length > 16 ? "900 58px sans-serif" : "900 84px sans-serif";
      ctx.fillText(title, 384, 128, 700);
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  SIGN_TEX_CACHE.set(key, tex);
  return tex;
}

/** Chunky low-poly rubber tire with tread blocks and comic black outline. */
export const ChunkyTire3D: React.FC<{
  position: [number, number, number];
  rotation?: [number, number, number];
  scale?: number;
}> = ({ position, rotation = [Math.PI / 2, 0, 0], scale = 1 }) => (
  <group position={position} rotation={rotation} scale={scale}>
    <mesh>
      <torusGeometry args={[0.38, 0.16, 10, 18]} />
      <meshStandardMaterial color="#181C24" roughness={0.85} />
    </mesh>
    <mesh scale={1.07}>
      <torusGeometry args={[0.38, 0.165, 10, 18]} />
      <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
    </mesh>
    {/* Inner Steel Rim */}
    <mesh rotation={[Math.PI / 2, 0, 0]}>
      <cylinderGeometry args={[0.24, 0.24, 0.2, 12]} />
      <meshStandardMaterial color="#64748B" metalness={0.55} roughness={0.35} />
    </mesh>
    {/* Tread Blocks */}
    {Array.from({ length: 12 }).map((_, i) => {
      const a = (i / 12) * Math.PI * 2;
      return (
        <mesh
          key={i}
          position={[Math.cos(a) * 0.52, Math.sin(a) * 0.52, 0]}
          rotation={[0, 0, a]}
        >
          <boxGeometry args={[0.05, 0.09, 0.26]} />
          <meshStandardMaterial color="#11141A" roughness={0.9} />
        </mesh>
      );
    })}
  </group>
);

/** Stack of chunky low-poly tires with optional bright yellow $200 -> $9 hang tag. */
export const TireStack3D: React.FC<{
  position: [number, number, number];
  count?: number;
  scale?: number;
  withPriceTag?: boolean;
  tagSwing?: boolean;
  shotStartFrame?: number;
}> = ({
  position,
  count = 4,
  scale = 1,
  withPriceTag = false,
  tagSwing = false,
  shotStartFrame = 0,
}) => {
  const frame = useCurrentFrame();
  const tagTex = useMemo(() => getPriceTagTexture("$200", "$9"), []);
  const localT = Math.max(0, frame - shotStartFrame);
  // Crisp slap impact bounce right at frame 0..18
  const slapRot = tagSwing
    ? Math.sin(localT * 0.35) * Math.exp(-localT * 0.08) * 0.24
    : 0.04;

  return (
    <group position={position} scale={scale}>
      {Array.from({ length: count }).map((_, i) => (
        <ChunkyTire3D
          key={i}
          position={[0, 0.17 + i * 0.31, 0]}
          rotation={[Math.PI / 2, 0, i * 0.45]}
        />
      ))}
      {withPriceTag && (
        <group
          position={[0.12, 0.17 + (count - 1) * 0.31 - 0.16, 0.58]}
          rotation={[-0.08, 0.16, slapRot]}
        >
          {/* Yellow Loop Cord */}
          <mesh position={[0, 0.24, -0.02]}>
            <torusGeometry args={[0.09, 0.018, 6, 12]} />
            <meshBasicMaterial color="#FACC15" />
          </mesh>
          {/* Hang Tag Board */}
          <mesh position={[0, -0.14, 0]}>
            <boxGeometry args={[0.42, 0.62, 0.03]} />
            <meshBasicMaterial color="#FACC15" />
          </mesh>
          <mesh position={[0, -0.14, 0]} scale={[1.06, 1.04, 1.4]}>
            <boxGeometry args={[0.42, 0.62, 0.03]} />
            <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
          </mesh>
          <mesh position={[0, -0.14, 0.018]}>
            <planeGeometry args={[0.38, 0.58]} />
            <meshBasicMaterial map={tagTex} />
          </mesh>
        </group>
      )}
    </group>
  );
};

/** Tim's warm timber workbench & pegboard with hanging wrenches (matches thumbnail). */
export const GarageWorkbench3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
}> = ({ position, rotationY = 0 }) => (
  <group position={position} rotation={[0, rotationY, 0]}>
    {/* Bench Top */}
    <mesh position={[0, 0.92, 0]}>
      <boxGeometry args={[2.5, 0.12, 0.95]} />
      <meshStandardMaterial color="#C88D55" roughness={0.78} />
    </mesh>
    <mesh position={[0, 0.92, 0]} scale={[1.02, 1.15, 1.04]}>
      <boxGeometry args={[2.5, 0.12, 0.95]} />
      <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
    </mesh>
    {/* Bench Legs */}
    {[
      [-1.1, -0.36],
      [1.1, -0.36],
      [-1.1, 0.36],
      [1.1, 0.36],
    ].map(([lx, lz], i) => (
      <mesh key={i} position={[lx, 0.45, lz]}>
        <boxGeometry args={[0.14, 0.9, 0.14]} />
        <meshStandardMaterial color="#78350F" roughness={0.85} />
      </mesh>
    ))}
    {/* Tool Pegboard */}
    <mesh position={[0, 1.65, -0.44]}>
      <boxGeometry args={[2.4, 1.25, 0.08]} />
      <meshStandardMaterial color="#9A6234" roughness={0.85} />
    </mesh>
    {/* Hanging Wrenches on Pegboard */}
    {[-0.65, -0.25, 0.25].map((wx, i) => (
      <group key={i} position={[wx, 1.65, -0.38]}>
        <mesh>
          <boxGeometry args={[0.07, 0.52 - i * 0.06, 0.03]} />
          <meshStandardMaterial color="#CBD5E1" metalness={0.65} roughness={0.3} />
        </mesh>
        <mesh position={[0, 0.24 - i * 0.03, 0]}>
          <cylinderGeometry args={[0.075, 0.075, 0.04, 10]} />
          <meshStandardMaterial color="#E2E8F0" metalness={0.65} roughness={0.3} />
        </mesh>
      </group>
    ))}
    {/* Red Oil Can on Bench */}
    <mesh position={[0.75, 1.1, 0.1]}>
      <cylinderGeometry args={[0.09, 0.11, 0.24, 10]} />
      <meshStandardMaterial color="#DC2626" roughness={0.5} />
    </mesh>
  </group>
);

/** Bright yellow mystery receipt taped flat against glass with glowing dotted highlight. */
export const YellowReceiptClue3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  scale?: number;
  highlightPulse?: boolean;
}> = ({ position, rotationY = 0, scale = 1, highlightPulse = true }) => {
  const frame = useCurrentFrame();
  const receiptTex = useMemo(() => getYellowReceiptTexture(), []);
  const glow = highlightPulse ? 0.65 + 0.35 * Math.sin(frame * 0.32) : 0.7;

  return (
    <group position={position} rotation={[0, rotationY, 0]} scale={scale}>
      <mesh>
        <boxGeometry args={[0.36, 0.52, 0.018]} />
        <meshBasicMaterial color="#FEF08A" />
      </mesh>
      <mesh scale={[1.06, 1.05, 1.5]}>
        <boxGeometry args={[0.36, 0.52, 0.018]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>
      <mesh position={[0, 0, 0.011]}>
        <planeGeometry args={[0.33, 0.48]} />
        <meshBasicMaterial map={receiptTex} />
      </mesh>
      {/* White Tape Strip at Top */}
      <mesh position={[0, 0.26, 0.016]} rotation={[0, 0, 0.06]}>
        <boxGeometry args={[0.16, 0.055, 0.01]} />
        <meshStandardMaterial color="#F8FAFC" roughness={0.7} />
      </mesh>
      {/* Subtle Glowing Dotted Highlight Frame (zero text spoil) */}
      {highlightPulse && (
        <group position={[0, 0, 0.02]}>
          {[-0.22, 0.22].map((dx, i) =>
            [-0.24, -0.08, 0.08, 0.24].map((dy, j) => (
              <mesh key={`v-${i}-${j}`} position={[dx, dy, 0]}>
                <boxGeometry args={[0.024, 0.09, 0.008]} />
                <meshBasicMaterial color="#FACC15" transparent opacity={glow} />
              </mesh>
            ))
          )}
          {[-0.14, 0.0, 0.14].map((dx, i) =>
            [-0.31, 0.31].map((dy, j) => (
              <mesh key={`h-${i}-${j}`} position={[dx, dy, 0]}>
                <boxGeometry args={[0.09, 0.024, 0.008]} />
                <meshBasicMaterial color="#FACC15" transparent opacity={glow} />
              </mesh>
            ))
          )}
        </group>
      )}
    </group>
  );
};

/** Golden Mega-Tire cash register with optional red-spark/smoke climax explosion! */
export const GoldenRegister3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  scale?: number;
  exploding?: boolean;
  shotStartFrame?: number;
}> = ({ position, rotationY = 0, scale = 1, exploding = false, shotStartFrame = 0 }) => {
  const frame = useCurrentFrame();
  const localT = Math.max(0, frame - shotStartFrame);
  const jitterX = exploding ? Math.sin(localT * 1.9) * 0.05 : 0;
  const jitterZ = exploding ? Math.cos(localT * 2.3) * 0.04 : 0;
  const drawerOut = exploding ? 0.34 : 0.06;

  return (
    <group position={[position[0] + jitterX, position[1], position[2] + jitterZ]} rotation={[0, rotationY, 0]} scale={scale}>
      {/* Low Counter Pedestal (top at y=0.58m so actors stand completely visible above register!) */}
      <mesh position={[0, 0.27, 0]}>
        <boxGeometry args={[1.38, 0.54, 0.82]} />
        <meshStandardMaterial color="#1E293B" roughness={0.55} />
      </mesh>
      <mesh position={[0, 0.57, 0]}>
        <boxGeometry args={[1.48, 0.06, 0.88]} />
        <meshStandardMaterial color="#FACC15" metalness={0.5} roughness={0.3} />
      </mesh>
      {/* Compact Golden Cash Register Body (top turret <= 1.02m, clear below chest/chin) */}
      <group position={[0, 0.74, 0]}>
        <mesh>
          <boxGeometry args={[0.56, 0.30, 0.44]} />
          <meshStandardMaterial color={exploding ? "#B91C1C" : "#FACC15"} metalness={0.55} roughness={0.28} />
        </mesh>
        <mesh scale={[1.05, 1.07, 1.06]}>
          <boxGeometry args={[0.56, 0.30, 0.44]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        {/* Top Display Turret */}
        <mesh position={[0, 0.22, -0.08]}>
          <boxGeometry args={[0.34, 0.15, 0.14]} />
          <meshStandardMaterial color="#F59E0B" metalness={0.5} />
        </mesh>
        <mesh position={[0, 0.22, 0.0]}>
          <planeGeometry args={[0.28, 0.10]} />
          <meshBasicMaterial color={exploding ? "#EF4444" : "#22C55E"} />
        </mesh>
        {/* Popped Cash Drawer */}
        <mesh position={[0, -0.07, 0.20 + drawerOut]}>
          <boxGeometry args={[0.46, 0.10, 0.26]} />
          <meshStandardMaterial color="#CA8A04" metalness={0.45} />
        </mesh>
      </group>

      {/* Climax Sparks & Cartoon Smoke Puffs (spraying upward/outward without hiding face) */}
      {exploding && (
        <group position={[0, 1.02, 0.08]}>
          {Array.from({ length: 12 }).map((_, i) => {
            const ang = (i / 12) * Math.PI * 2 + localT * 0.14;
            const r = 0.28 + ((localT * 0.08 + i * 0.18) % 0.95);
            const sy = 0.05 + ((localT * 0.09 + i * 0.11) % 0.72);
            return (
              <mesh key={`sp-${i}`} position={[Math.cos(ang) * r, sy, Math.sin(ang) * r * 0.45]}>
                <dodecahedronGeometry args={[0.055, 0]} />
                <meshBasicMaterial color={i % 2 === 0 ? "#EF4444" : "#FACC15"} />
              </mesh>
            );
          })}
          {Array.from({ length: 6 }).map((_, i) => {
            const prog = (localT * 0.04 + i * 0.17) % 1.0;
            const sideShift = (i % 2 === 0 ? -1 : 1) * (0.25 + prog * 0.45);
            return (
              <mesh
                key={`sm-${i}`}
                position={[
                  sideShift + Math.sin(i * 2.1) * 0.18 * prog,
                  0.12 + prog * 0.95,
                  0.12 + Math.cos(i * 1.7) * 0.18 * prog,
                ]}
                scale={0.55 + prog * 0.75}
              >
                <sphereGeometry args={[0.15, 10, 8]} />
                <meshStandardMaterial
                  color={i % 2 === 0 ? "#64748B" : "#CBD5E1"}
                  transparent
                  opacity={Math.max(0.15, 0.85 * (1 - prog))}
                  roughness={0.95}
                />
              </mesh>
            );
          })}
          <pointLight position={[0, 0.35, 0.3]} color="#EF4444" intensity={22} distance={8} />
        </group>
      )}
    </group>
  );
};

/** Low-poly folding camp chair for Tim calmly sipping coffee across the street. */
export const FoldingChair3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
}> = ({ position, rotationY = 0 }) => (
  <group position={position} rotation={[0, rotationY, 0]}>
    <mesh position={[0, 0.46, 0]}>
      <boxGeometry args={[0.56, 0.06, 0.52]} />
      <meshStandardMaterial color="#1D4ED8" roughness={0.85} />
    </mesh>
    <mesh position={[0, 0.78, -0.24]} rotation={[-0.14, 0, 0]}>
      <boxGeometry args={[0.56, 0.56, 0.06]} />
      <meshStandardMaterial color="#1D4ED8" roughness={0.85} />
    </mesh>
    {[
      [-0.24, -0.2],
      [0.24, -0.2],
      [-0.24, 0.2],
      [0.24, 0.2],
    ].map(([lx, lz], i) => (
      <mesh key={i} position={[lx, 0.24, lz]}>
        <cylinderGeometry args={[0.024, 0.024, 0.48, 6]} />
        <meshStandardMaterial color="#94A3B8" metalness={0.6} />
      </mesh>
    ))}
  </group>
);

/** Jet of crisp low-poly caramel coffee droplets spraying diagonally down-right from Rex's mouth (never blocking eyes). */
export const CoffeeSpitSpray3D: React.FC<{
  origin: [number, number, number];
  shotStartFrame: number;
}> = ({ origin, shotStartFrame }) => {
  const frame = useCurrentFrame();
  const localT = Math.max(0, frame - shotStartFrame);
  return (
    <group position={origin}>
      {Array.from({ length: 16 }).map((_, i) => {
        const speed = 0.085 + (i % 5) * 0.022;
        const p = (localT * speed + i * 0.085) % 1.25;
        const spreadX = 0.08 + p * (0.25 + random(`spit-x-${i}`) * 0.55);
        const spreadY = -0.05 + (random(`spit-y-${i}`) - 0.55) * 0.22 * p - 0.42 * p * p;
        const z = 0.15 + p * 1.15;
        return (
          <mesh key={i} position={[spreadX, spreadY, z]} scale={Math.max(0.35, 1.0 - p * 0.4)}>
            <sphereGeometry args={[0.026, 8, 8]} />
            <meshBasicMaterial color={i % 4 === 0 ? "#FDE68A" : i % 2 === 0 ? "#92400E" : "#B45309"} />
          </mesh>
        );
      })}
    </group>
  );
};

/** Flying 3D cartoon sweat beads spraying off Rex during panic. */
export const SweatBeads3D: React.FC<{
  origin: [number, number, number];
}> = ({ origin }) => {
  const frame = useCurrentFrame();
  return (
    <group position={origin}>
      {Array.from({ length: 10 }).map((_, i) => {
        const ang = (i / 10) * Math.PI * 2;
        const p = ((frame * 0.08 + i * 0.13) % 1.0);
        const r = 0.28 + p * 0.72;
        const y = 0.25 + p * 0.45 - p * p * 0.85;
        return (
          <mesh key={i} position={[Math.cos(ang) * r, y, Math.sin(ang) * r * 0.4]}>
            <sphereGeometry args={[0.045, 8, 8]} />
            <meshBasicMaterial color="#38BDF8" />
          </mesh>
        );
      })}
    </group>
  );
};

/** Giant rooftop neon billboard reading WE MATCH ANY LOCAL RECEIPT! scaled cleanly inside 1080px width. */
export const NeonBillboard3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  sparking?: boolean;
}> = ({ position, rotationY = 0, sparking = false }) => {
  const frame = useCurrentFrame();
  const tex = useMemo(
    () => getShopSignTexture("WE MATCH ANY", "#0F172A", "#F8FAFC", "#EF4444", "LOCAL RECEIPT!"),
    []
  );
  const flicker = sparking && frame % 7 < 2 ? 0.4 : 1.0;

  return (
    <group position={position} rotation={[0, rotationY, 0]} scale={0.76}>
      {/* Steel Support Struts */}
      {[-1.25, 1.25].map((sx, i) => (
        <mesh key={i} position={[sx, 1.3, -0.22]}>
          <boxGeometry args={[0.16, 2.8, 0.16]} />
          <meshStandardMaterial color="#334155" metalness={0.55} />
        </mesh>
      ))}
      {/* Main Billboard Frame */}
      <mesh position={[0, 2.45, 0]}>
        <boxGeometry args={[3.4, 1.38, 0.24]} />
        <meshStandardMaterial color="#1E293B" roughness={0.6} />
      </mesh>
      <mesh position={[0, 2.45, 0]} scale={[1.03, 1.05, 1.15]}>
        <boxGeometry args={[3.4, 1.38, 0.24]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>
      <mesh position={[0, 2.45, 0.13]}>
        <planeGeometry args={[3.15, 1.18]} />
        <meshBasicMaterial map={tex} color={flicker < 1 ? "#94A3B8" : "#FFFFFF"} />
      </mesh>
      {sparking && (
        <pointLight position={[0.4, 2.4, 0.5]} color="#38BDF8" intensity={flicker * 18} distance={8} />
      )}
    </group>
  );
};

/** Giant corrugated steel shutters crashing down across Mega-Tire warehouse. */
export const SteelShutterGate3D: React.FC<{
  position: [number, number, number];
  shotStartFrame: number;
  shotEndFrame: number;
  slammedOnly?: boolean;
}> = ({ position, shotStartFrame, shotEndFrame, slammedOnly = false }) => {
  const frame = useCurrentFrame();
  const u = Math.max(0, Math.min(1, (frame - shotStartFrame) / Math.max(1, shotEndFrame - shotStartFrame)));
  const dropP = slammedOnly ? 1.0 : Math.min(1.0, u / 0.42);
  const shutterH = 0.4 + dropP * 2.7;
  const shutterY = 3.15 - shutterH * 0.5;
  const signTex = useMemo(
    () => getShopSignTexture("MEGA-TIRE", "#1E293B", "#FACC15", "#EF4444", "FLAGSHIP WAREHOUSE"),
    []
  );

  return (
    <group position={position}>
      {/* Warehouse Concrete Archway */}
      <mesh position={[0, 4.05, -0.15]}>
        <boxGeometry args={[6.4, 1.35, 0.7]} />
        <meshStandardMaterial color="#334155" roughness={0.85} />
      </mesh>
      <mesh position={[0, 4.05, 0.22]}>
        <planeGeometry args={[3.2, 0.92]} />
        <meshBasicMaterial map={signTex} />
      </mesh>
      {[-2.85, 2.85].map((px, i) => (
        <mesh key={i} position={[px, 1.85, -0.15]}>
          <boxGeometry args={[0.7, 3.7, 0.7]} />
          <meshStandardMaterial color="#475569" roughness={0.85} />
        </mesh>
      ))}
      {/* Corrugated Steel Roll-Down Shutter */}
      <mesh position={[0, shutterY, 0.02]}>
        <boxGeometry args={[5.0, shutterH, 0.14]} />
        <meshStandardMaterial color="#64748B" metalness={0.55} roughness={0.42} />
      </mesh>
      <mesh position={[0, shutterY, 0.02]} scale={[1.02, 1.03, 1.3]}>
        <boxGeometry args={[5.0, shutterH, 0.14]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>
      {/* Horizontal Rib Slats */}
      {Array.from({ length: 8 }).map((_, i) => {
        const sy = 3.0 - i * 0.34;
        if (sy < 3.15 - shutterH) return null;
        return (
          <mesh key={i} position={[0, sy, 0.1]}>
            <boxGeometry args={[4.92, 0.06, 0.04]} />
            <meshStandardMaterial color="#334155" />
          </mesh>
        );
      })}
      {/* Dust Puffs bursting outward on shutter slam */}
      {!slammedOnly && u > 0.35 && (
        <group position={[0, 0.16, 0.38]}>
          {[-1.8, -0.9, 0.0, 0.9, 1.8].map((dx, i) => {
            const p = Math.min(1, (u - 0.35) / 0.45);
            return (
              <mesh
                key={i}
                position={[dx * (1 + p * 0.35), 0.15 + p * 0.35, p * 0.55]}
                scale={0.6 + p * 0.95}
              >
                <sphereGeometry args={[0.26, 8, 8]} />
                <meshStandardMaterial
                  color="#CBD5E1"
                  transparent
                  opacity={Math.max(0.05, 0.85 * (1 - p))}
                  roughness={0.95}
                />
              </mesh>
            );
          })}
        </group>
      )}
    </group>
  );
};

/** Foreground depth parallax slots for Tim's wrench, Rex's espresso cup, steering wheel, and 50 smartphones. */
export const TireShopForegroundSlot: React.FC<{
  kind: "wrench" | "espresso_cup" | "steering_wheel" | "smartphones";
  side?: "left" | "right" | "center";
  scale?: number;
}> = ({ kind, side = "left", scale = 1 }) => {
  const frame = useCurrentFrame();
  const xPos = side === "center" ? 0.0 : side === "left" ? -1.45 : 1.45;
  const rotY = side === "left" ? 0.35 : side === "right" ? -0.35 : 0.0;

  if (kind === "wrench") {
    return (
      <group position={[xPos, 0.85, 2.25]} rotation={[0.15, rotY, -0.45]} scale={scale * 1.45}>
        <mesh>
          <boxGeometry args={[0.11, 1.05, 0.06]} />
          <meshStandardMaterial color="#94A3B8" metalness={0.75} roughness={0.28} />
        </mesh>
        <mesh scale={[1.15, 1.05, 1.3]}>
          <boxGeometry args={[0.11, 1.05, 0.06]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0, 0.54, 0]}>
          <cylinderGeometry args={[0.16, 0.16, 0.07, 10]} />
          <meshStandardMaterial color="#CBD5E1" metalness={0.75} roughness={0.28} />
        </mesh>
      </group>
    );
  }

  if (kind === "espresso_cup") {
    return (
      <group position={[xPos * 0.85, 0.92, 2.05]} rotation={[0.08, rotY, 0]} scale={scale * 1.35}>
        <mesh position={[0, 0.02, 0]}>
          <cylinderGeometry args={[0.24, 0.18, 0.04, 14]} />
          <meshStandardMaterial color="#F8FAFC" roughness={0.35} />
        </mesh>
        <mesh position={[0, 0.14, 0]}>
          <cylinderGeometry args={[0.14, 0.1, 0.22, 14]} />
          <meshStandardMaterial color="#F8FAFC" roughness={0.3} />
        </mesh>
        <mesh position={[0, 0.14, 0]} scale={[1.09, 1.06, 1.09]}>
          <cylinderGeometry args={[0.14, 0.1, 0.22, 14]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0, 0.24, 0]}>
          <cylinderGeometry args={[0.125, 0.125, 0.02, 14]} />
          <meshBasicMaterial color="#451A03" />
        </mesh>
      </group>
    );
  }

  if (kind === "steering_wheel") {
    return (
      <group position={[xPos * 0.95, 0.78, 2.15]} rotation={[0.45, rotY, 0.25]} scale={scale * 1.25}>
        <mesh>
          <torusGeometry args={[0.38, 0.065, 10, 18]} />
          <meshStandardMaterial color="#1E293B" roughness={0.7} />
        </mesh>
        <mesh scale={1.07}>
          <torusGeometry args={[0.38, 0.068, 10, 18]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        <mesh>
          <boxGeometry args={[0.72, 0.08, 0.06]} />
          <meshStandardMaterial color="#64748B" metalness={0.6} />
        </mesh>
        <mesh position={[0, -0.18, 0]}>
          <boxGeometry args={[0.09, 0.36, 0.06]} />
          <meshStandardMaterial color="#64748B" metalness={0.6} />
        </mesh>
      </group>
    );
  }

  // smartphones: staggered lower-arc wall of hands thrusting glowing receipt phones + camera flashes (clearly framed in bottom corners, center unobstructed!)
  const receiptTex = useMemo(() => getYellowReceiptTexture(), []);
  return (
    <group position={[0, 0.78, 1.98]} scale={scale * 0.78}>
      {[-0.84, -0.48, 0.48, 0.84].map((px, i) => {
        const bob = Math.sin(frame * 0.35 + i * 1.2) * 0.04;
        const flashOn = (frame + i * 7) % 15 < 2;
        return (
          <group
            key={i}
            position={[px, 0.14 + (i === 1 || i === 2 ? -0.02 : 0.14) + bob, Math.abs(px) * -0.18]}
            rotation={[-0.10, -px * 0.25, (i < 2 ? -1 : 1) * 0.12]}
          >
            {/* Hand Grip */}
            <mesh position={[0, -0.22, 0.05]}>
              <sphereGeometry args={[0.095, 10, 10]} />
              <meshStandardMaterial color="#FAD6A5" roughness={0.75} />
            </mesh>
            {/* Dark Smartphone Case */}
            <mesh>
              <boxGeometry args={[0.26, 0.44, 0.032]} />
              <meshStandardMaterial color="#0F172A" roughness={0.4} />
            </mesh>
            <mesh scale={[1.06, 1.04, 1.4]}>
              <boxGeometry args={[0.26, 0.44, 0.032]} />
              <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
            </mesh>
            {/* Glowing Yellow Receipt Screen */}
            <mesh position={[0, 0, 0.019]}>
              <planeGeometry args={[0.22, 0.38]} />
              <meshBasicMaterial map={receiptTex} />
            </mesh>
            {/* White Camera Flash Burst */}
            {flashOn && (
              <mesh position={[0, 0.18, 0.04]}>
                <sphereGeometry args={[0.16, 8, 8]} />
                <meshBasicMaterial color="#FFFFFF" transparent opacity={0.9} />
              </mesh>
            )}
          </group>
        );
      })}
    </group>
  );
};
