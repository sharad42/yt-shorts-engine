import React, { useLayoutEffect, useMemo, useRef } from "react";
import { random, useCurrentFrame } from "remotion";
import * as THREE from "three";

const OUTLINE = "#090D16";

export const SkyDome3D: React.FC<{
  skyTop: string;
  skyBottom: string;
  moonVisible: boolean;
  sunriseProgress?: number;
}> = ({ skyTop, skyBottom, moonVisible, sunriseProgress = 0 }) => {
  const uniforms = useMemo(
    () => ({
      uTop: { value: new THREE.Color(skyTop) },
      uBottom: { value: new THREE.Color(skyBottom) },
      uSunGlow: { value: sunriseProgress },
    }),
    [skyTop, skyBottom, sunriseProgress]
  );

  // Update uniforms cleanly when props change across shots
  useLayoutEffect(() => {
    uniforms.uTop.value.set(skyTop);
    uniforms.uBottom.value.set(skyBottom);
    uniforms.uSunGlow.value = sunriseProgress;
  }, [skyTop, skyBottom, sunriseProgress, uniforms]);

  const stars = useMemo(() => {
    const arr: Array<[number, number, number]> = [];
    for (let i = 0; i < 65; i++) {
      const x = (random(`star-x-${i}`) - 0.5) * 90;
      const y = 10 + random(`star-y-${i}`) * 30;
      const z = -42 - random(`star-z-${i}`) * 15;
      arr.push([x, y, z]);
    }
    return arr;
  }, []);

  return (
    <group>
      <mesh>
        <sphereGeometry args={[85, 24, 16]} />
        <shaderMaterial
          side={THREE.BackSide}
          depthWrite={false}
          uniforms={uniforms}
          vertexShader={`
            varying vec3 vWorldPos;
            void main() {
              vec4 wp = modelMatrix * vec4(position, 1.0);
              vWorldPos = wp.xyz;
              gl_Position = projectionMatrix * viewMatrix * wp;
            }
          `}
          fragmentShader={`
            uniform vec3 uTop;
            uniform vec3 uBottom;
            uniform float uSunGlow;
            varying vec3 vWorldPos;
            void main() {
              float h = clamp((vWorldPos.y + 4.0) / 42.0, 0.0, 1.0);
              vec3 col = mix(uBottom, uTop, pow(h, 0.75));
              if (uSunGlow > 0.01) {
                float horizon = exp(-abs(vWorldPos.y - 3.0) * 0.14);
                col = mix(col, vec3(1.0, 0.72, 0.28), horizon * uSunGlow * 0.65);
              }
              gl_FragColor = vec4(col, 1.0);
            }
          `}
        />
      </mesh>

      {moonVisible && (
        <group position={[9, 16, -38]}>
          <mesh>
            <sphereGeometry args={[3.0, 24, 24]} />
            <meshBasicMaterial color="#FEF9C3" fog={false} />
          </mesh>
          <mesh>
            <sphereGeometry args={[4.4, 24, 24]} />
            <meshBasicMaterial color="#FDE68A" transparent opacity={0.14} fog={false} />
          </mesh>
        </group>
      )}

      {sunriseProgress > 0.15 && (
        <group position={[-6, 7.5 + sunriseProgress * 4.5, -40]}>
          <mesh>
            <sphereGeometry args={[3.8, 24, 24]} />
            <meshBasicMaterial color="#FDE047" fog={false} />
          </mesh>
          <mesh>
            <sphereGeometry args={[6.4, 24, 24]} />
            <meshBasicMaterial color="#FB923C" transparent opacity={0.22} fog={false} />
          </mesh>
        </group>
      )}

      {sunriseProgress < 0.4 &&
        stars.map((pos, idx) => (
          <mesh key={idx} position={pos}>
            <sphereGeometry args={[0.12, 6, 6]} />
            <meshBasicMaterial color="#E2E8F0" fog={false} />
          </mesh>
        ))}
    </group>
  );
};

export const WaterPlane3D: React.FC<{
  y?: number;
  color?: string;
  emissive?: string;
  waveAmp?: number;
  roughness?: number;
  metalness?: number;
  moonReflection?: boolean;
}> = ({
  y = 0,
  color = "#0B1D3A",
  emissive = "#071428",
  waveAmp = 0.16,
  roughness = 0.48,
  metalness = 0.22,
  moonReflection = false,
}) => {
  const frame = useCurrentFrame();
  const geoRef = useRef<THREE.PlaneGeometry>(null);

  useLayoutEffect(() => {
    const geo = geoRef.current;
    if (!geo) return;
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const vx = pos.getX(i);
      const vy = pos.getY(i);
      const z =
        Math.sin(vx * 0.35 + frame * 0.12) * waveAmp +
        Math.cos(vy * 0.42 + frame * 0.09) * (waveAmp * 0.7);
      pos.setZ(i, z);
    }
    pos.needsUpdate = true;
    geo.computeVertexNormals();
  }, [frame, waveAmp]);

  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, y, 0]}>
        <planeGeometry ref={geoRef} args={[110, 110, 38, 38]} />
        <meshStandardMaterial
          color={color}
          emissive={emissive}
          roughness={roughness}
          metalness={metalness}
        />
      </mesh>
      {moonReflection &&
        Array.from({ length: 14 }).map((_, i) => {
          const z = -26 + i * 2.2;
          const x = 3.2 - i * 0.18 + Math.sin(frame * 0.15 + i * 1.1) * 0.35;
          const w = 1.6 + Math.sin(frame * 0.12 + i) * 0.45;
          return (
            <mesh key={i} position={[x, y + 0.08, z]} rotation={[-Math.PI / 2, 0, 0]}>
              <planeGeometry args={[w, 0.36]} />
              <meshBasicMaterial
                color="#BAE6FD"
                transparent
                opacity={0.28 + (i % 3) * 0.08}
                depthWrite={false}
              />
            </mesh>
          );
        })}
    </group>
  );
};

let CACHED_FOG_TEXTURE: THREE.CanvasTexture | null = null;
function getSoftFogTexture(): THREE.CanvasTexture {
  if (CACHED_FOG_TEXTURE) return CACHED_FOG_TEXTURE;
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 128;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.clearRect(0, 0, 256, 128);
    // Soft multi-lobe cloud puff fading completely to 0 at edges
    for (const [cx, cy, rx, ry] of [
      [128, 64, 116, 52],
      [82, 68, 72, 42],
      [174, 68, 72, 42],
    ]) {
      ctx.save();
      ctx.translate(cx, cy);
      ctx.scale(1, ry / rx);
      const grad = ctx.createRadialGradient(0, 0, 0, 0, 0, rx);
      grad.addColorStop(0.0, "rgba(255,255,255,0.85)");
      grad.addColorStop(0.5, "rgba(255,255,255,0.42)");
      grad.addColorStop(1.0, "rgba(255,255,255,0.0)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(0, 0, rx, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  CACHED_FOG_TEXTURE = tex;
  return tex;
}

export const FogLayers3D: React.FC<{
  color?: string;
  intensity?: number;
}> = ({ color = "#94A3B8", intensity = 1.0 }) => {
  const frame = useCurrentFrame();
  const fogTex = useMemo(() => getSoftFogTexture(), []);

  const puffs = useMemo(() => {
    const arr: Array<{ x: number; y: number; z: number; sx: number; sy: number; speed: number; op: number }> = [];
    for (let i = 0; i < 22; i++) {
      arr.push({
        x: (random(`fog-x-${i}`) - 0.5) * 32,
        y: 0.6 + random(`fog-y-${i}`) * 2.4,
        z: -22 + i * 1.4,
        sx: 9 + random(`fog-sx-${i}`) * 8,
        sy: 3.4 + random(`fog-sy-${i}`) * 2.2,
        speed: (random(`fog-sp-${i}`) - 0.5) * 0.045,
        op: 0.18 + random(`fog-op-${i}`) * 0.14,
      });
    }
    return arr;
  }, []);

  return (
    <group>
      {puffs.map((p, idx) => {
        const dx = ((p.x + frame * p.speed + 20) % 40) - 20;
        return (
          <mesh key={idx} position={[dx, p.y, p.z]}>
            <planeGeometry args={[p.sx, p.sy]} />
            <meshBasicMaterial
              map={fogTex}
              color={color}
              transparent
              opacity={Math.min(0.45, p.op * intensity)}
              depthWrite={false}
            />
          </mesh>
        );
      })}
    </group>
  );
};

export const Boat3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  scale?: number;
  seed?: string;
  dummyCount?: number;
  impaledArrowsPerDummy?: number;
  lanternOn?: boolean;
}> = ({
  position,
  rotationY = 0,
  scale = 1,
  seed = "boat",
  dummyCount = 12,
  impaledArrowsPerDummy = 0,
  lanternOn = true,
}) => {
  const frame = useCurrentFrame();
  const phase = useMemo(() => random(`boat-ph-${seed}`) * Math.PI * 2, [seed]);

  const bobY = Math.sin(frame * 0.09 + phase) * 0.11;
  const rollZ = Math.sin(frame * 0.07 + phase) * 0.045;
  const pitchX = Math.cos(frame * 0.06 + phase) * 0.03;

  const dummyPositions = useMemo(() => {
    const pts: Array<{ x: number; z: number; yaw: number }> = [];
    for (let i = 0; i < dummyCount; i++) {
      const col = i % 2 === 0 ? -0.42 : 0.42;
      const row = Math.floor(i / 2);
      const z = -1.6 + row * (3.2 / Math.max(1, Math.ceil(dummyCount / 2) - 1));
      pts.push({
        x: col + (random(`${seed}-dx-${i}`) - 0.5) * 0.14,
        z,
        yaw: (random(`${seed}-dy-${i}`) - 0.5) * 0.35,
      });
    }
    return pts;
  }, [dummyCount, seed]);

  return (
    <group
      position={[position[0], position[1] + bobY, position[2]]}
      rotation={[pitchX, rotationY, rollZ]}
      scale={scale}
    >
      {/* Main Wooden Hull */}
      <mesh position={[0, 0.25, 0]}>
        <boxGeometry args={[1.65, 0.55, 4.6]} />
        <meshStandardMaterial color="#5C2D16" roughness={0.85} />
      </mesh>
      <mesh position={[0, 0.25, 0]} scale={[1.05, 1.08, 1.03]}>
        <boxGeometry args={[1.65, 0.55, 4.6]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>

      {/* Deck Planks */}
      <mesh position={[0, 0.54, 0]}>
        <boxGeometry args={[1.5, 0.06, 4.35]} />
        <meshStandardMaterial color="#78350F" roughness={0.8} />
      </mesh>

      {/* Side Gunwales */}
      {[-0.78, 0.78].map((gx, i) => (
        <mesh key={i} position={[gx, 0.64, 0]}>
          <boxGeometry args={[0.14, 0.22, 4.5]} />
          <meshStandardMaterial color="#451A03" roughness={0.85} />
        </mesh>
      ))}

      {/* Curved Prow & Stern */}
      <mesh position={[0, 0.56, 2.55]} rotation={[-0.45, 0, 0]}>
        <boxGeometry args={[1.1, 0.45, 1.1]} />
        <meshStandardMaterial color="#451A03" roughness={0.85} />
      </mesh>
      <mesh position={[0, 0.52, -2.55]} rotation={[0.4, 0, 0]}>
        <boxGeometry args={[1.25, 0.42, 0.95]} />
        <meshStandardMaterial color="#451A03" roughness={0.85} />
      </mesh>

      {/* Bow Lantern */}
      {lanternOn && (
        <group position={[0, 1.25, 2.65]}>
          <mesh position={[0, -0.35, 0]}>
            <cylinderGeometry args={[0.04, 0.05, 0.9, 6]} />
            <meshStandardMaterial color="#292524" />
          </mesh>
          <mesh position={[0, 0.1, 0.14]}>
            <cylinderGeometry args={[0.14, 0.14, 0.28, 8]} />
            <meshBasicMaterial color="#FBBF24" />
          </mesh>
        </group>
      )}

      {/* Packed Straw Dummies Standing on Deck */}
      {dummyPositions.map((dp, idx) => (
        <group key={idx} position={[dp.x, 0.57, dp.z]} rotation={[0, dp.yaw, 0]}>
          {/* Dark Cloak & Golden Straw Body */}
          <mesh position={[0, 0.42, 0]}>
            <cylinderGeometry args={[0.16, 0.2, 0.74, 8]} />
            <meshStandardMaterial color="#CA8A04" roughness={0.9} />
          </mesh>
          <mesh position={[0, 0.4, -0.06]}>
            <boxGeometry args={[0.36, 0.68, 0.12]} />
            <meshStandardMaterial color="#1E293B" roughness={0.9} />
          </mesh>
          <mesh position={[0, 0.95, 0]}>
            <sphereGeometry args={[0.18, 10, 8]} />
            <meshStandardMaterial color="#EAB308" roughness={0.9} />
          </mesh>
          <mesh position={[0, 1.08, 0]}>
            <coneGeometry args={[0.22, 0.15, 8]} />
            <meshStandardMaterial color="#334155" roughness={0.9} />
          </mesh>

          {/* Impaled Arrows bristling from each straw dummy */}
          {Array.from({ length: impaledArrowsPerDummy }).map((_, ai) => {
            const ax = (random(`${seed}-${idx}-${ai}-ax`) - 0.5) * 0.22;
            const ay = 0.35 + random(`${seed}-${idx}-${ai}-ay`) * 0.55;
            const rx = 0.75 + (random(`${seed}-${idx}-${ai}-rx`) - 0.5) * 0.45;
            const ry = (random(`${seed}-${idx}-${ai}-ry`) - 0.5) * 0.55;
            return (
              <group key={ai} position={[ax, ay, 0.14]} rotation={[rx, ry, 0]}>
                <mesh>
                  <cylinderGeometry args={[0.012, 0.012, 0.56, 5]} />
                  <meshStandardMaterial color="#92400E" />
                </mesh>
                <mesh position={[0, 0.28, 0]}>
                  <coneGeometry args={[0.036, 0.08, 4]} />
                  <meshStandardMaterial color="#EF4444" />
                </mesh>
              </group>
            );
          })}
        </group>
      ))}
    </group>
  );
};

export const WarDrum3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  scale?: number;
  beating?: boolean;
  seed?: string;
}> = ({ position, rotationY = 0, scale = 1, beating = true, seed = "drum" }) => {
  const frame = useCurrentFrame();
  const phase = useMemo(() => random(`drum-${seed}`) * Math.PI * 2, [seed]);
  const hitPulse = beating ? Math.max(0, Math.sin(frame * 0.84 + phase)) : 0;
  const shockScale = beating ? ((frame * 0.12 + phase) % 1.0) : 0;

  return (
    <group position={position} rotation={[0, rotationY, 0]} scale={scale}>
      {/* Wooden Stand */}
      {[-0.42, 0.42].map((sx, i) => (
        <mesh key={i} position={[sx, 0.42, 0]} rotation={[0, 0, sx > 0 ? -0.15 : 0.15]}>
          <boxGeometry args={[0.1, 0.88, 0.56]} />
          <meshStandardMaterial color="#451A03" roughness={0.85} />
        </mesh>
      ))}

      {/* Red Lacquered Barrel */}
      <group position={[0, 0.72, 0]} scale={[1 + hitPulse * 0.04, 1, 1 + hitPulse * 0.04]}>
        <mesh>
          <cylinderGeometry args={[0.46, 0.42, 0.64, 16]} />
          <meshStandardMaterial color="#B91C1C" roughness={0.45} />
        </mesh>
        <mesh scale={1.06}>
          <cylinderGeometry args={[0.46, 0.42, 0.64, 16]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        {/* Gold Rim */}
        <mesh position={[0, 0.28, 0]}>
          <cylinderGeometry args={[0.475, 0.475, 0.07, 16]} />
          <meshStandardMaterial color="#FACC15" metalness={0.4} roughness={0.35} />
        </mesh>
        {/* Cream Drumhead */}
        <mesh position={[0, 0.33, 0]}>
          <cylinderGeometry args={[0.44, 0.44, 0.02, 16]} />
          <meshStandardMaterial color="#FEF3C7" roughness={0.7} />
        </mesh>
      </group>

      {/* Expanding Shockwave Ring */}
      {beating && (
        <mesh position={[0, 1.08 + shockScale * 0.65, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[0.35 + shockScale * 0.8, 0.44 + shockScale * 0.85, 24]} />
          <meshBasicMaterial
            color="#FDE047"
            transparent
            opacity={(1 - shockScale) * 0.72}
            side={THREE.DoubleSide}
          />
        </mesh>
      )}
    </group>
  );
};

export const Tent3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  scale?: number;
  color?: string;
  lit?: boolean;
}> = ({ position, rotationY = 0, scale = 1, color = "#7F1D1D", lit = true }) => {
  return (
    <group position={position} rotation={[0, rotationY, 0]} scale={scale}>
      <mesh position={[0, 1.1, 0]} rotation={[0, Math.PI / 4, 0]}>
        <coneGeometry args={[1.9, 2.2, 4]} />
        <meshStandardMaterial
          color={color}
          emissive={lit ? "#991B1B" : "#000000"}
          emissiveIntensity={lit ? 0.35 : 0}
          roughness={0.85}
        />
      </mesh>
      <mesh position={[0, 1.1, 0]} rotation={[0, Math.PI / 4, 0]} scale={1.04}>
        <coneGeometry args={[1.9, 2.2, 4]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>
      {/* Top Pole & Flag */}
      <mesh position={[0, 2.4, 0]}>
        <cylinderGeometry args={[0.04, 0.04, 0.7, 6]} />
        <meshStandardMaterial color="#78350F" />
      </mesh>
      <mesh position={[0.25, 2.58, 0]}>
        <boxGeometry args={[0.45, 0.24, 0.03]} />
        <meshStandardMaterial color="#FACC15" />
      </mesh>
    </group>
  );
};

export const Campfire3D: React.FC<{
  position: [number, number, number];
  scale?: number;
  seed?: string;
}> = ({ position, scale = 1, seed = "fire" }) => {
  const frame = useCurrentFrame();
  const phase = useMemo(() => random(`cf-${seed}`) * Math.PI * 2, [seed]);
  const flicker = 0.85 + Math.sin(frame * 0.48 + phase) * 0.22;

  return (
    <group position={position} scale={scale}>
      {/* Logs */}
      {[0, 1.1, 2.2].map((ang, i) => (
        <mesh key={i} position={[0, 0.08, 0]} rotation={[0, ang, 0.2]}>
          <cylinderGeometry args={[0.07, 0.08, 0.9, 6]} />
          <meshStandardMaterial color="#451A03" roughness={0.9} />
        </mesh>
      ))}
      {/* Outer Orange Flame */}
      <mesh position={[0, 0.42 * flicker, 0]} scale={[flicker, flicker * 1.25, flicker]}>
        <coneGeometry args={[0.28, 0.78, 8]} />
        <meshBasicMaterial color="#F97316" />
      </mesh>
      {/* Inner Yellow Core */}
      <mesh position={[0, 0.34 * flicker, 0]} scale={[flicker * 0.6, flicker * 0.95, flicker * 0.6]}>
        <coneGeometry args={[0.2, 0.55, 8]} />
        <meshBasicMaterial color="#FEF08A" />
      </mesh>
      <pointLight
        position={[0, 0.65, 0]}
        color="#FB923C"
        intensity={12 * flicker}
        distance={10}
        decay={1.8}
      />
    </group>
  );
};

export const MapTable3D: React.FC<{
  position: [number, number, number];
}> = ({ position }) => {
  return (
    <group position={position}>
      {/* Tabletop */}
      <mesh position={[0, 0.95, 0]}>
        <boxGeometry args={[2.3, 0.14, 1.5]} />
        <meshStandardMaterial color="#5C2D16" roughness={0.8} />
      </mesh>
      {/* Legs */}
      {[
        [-0.95, -0.58],
        [0.95, -0.58],
        [-0.95, 0.58],
        [0.95, 0.58],
      ].map(([lx, lz], i) => (
        <mesh key={i} position={[lx, 0.45, lz]}>
          <boxGeometry args={[0.14, 0.92, 0.14]} />
          <meshStandardMaterial color="#451A03" roughness={0.85} />
        </mesh>
      ))}
      {/* Unrolled Map Scroll */}
      <mesh position={[0, 1.03, 0]}>
        <boxGeometry args={[1.75, 0.03, 1.05]} />
        <meshStandardMaterial color="#FEF3C7" roughness={0.9} />
      </mesh>
      {/* Painted River Strip on Map */}
      <mesh position={[0, 1.05, 0]} rotation={[0, 0.25, 0]}>
        <boxGeometry args={[1.55, 0.015, 0.24]} />
        <meshStandardMaterial color="#38BDF8" roughness={0.6} />
      </mesh>
      {/* Miniature Boat & Army Tokens */}
      {[-0.4, 0.0, 0.4].map((tx, i) => (
        <mesh key={i} position={[tx, 1.09, 0.05 * (i % 2 === 0 ? 1 : -1)]}>
          <boxGeometry args={[0.14, 0.07, 0.08]} />
          <meshStandardMaterial color="#1D4ED8" />
        </mesh>
      ))}
      {[-0.35, 0.25].map((tx, i) => (
        <mesh key={i} position={[tx, 1.1, -0.35]}>
          <cylinderGeometry args={[0.05, 0.06, 0.12, 8]} />
          <meshStandardMaterial color="#DC2626" />
        </mesh>
      ))}
    </group>
  );
};

export const ArrowRack3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  filled?: boolean;
}> = ({ position, rotationY = 0, filled = false }) => {
  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      {/* Wooden Frame */}
      {[-0.5, 0.5].map((x, i) => (
        <mesh key={i} position={[x, 0.65, 0]}>
          <cylinderGeometry args={[0.05, 0.06, 1.3, 6]} />
          <meshStandardMaterial color="#5C2D16" />
        </mesh>
      ))}
      <mesh position={[0, 1.05, 0]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.04, 0.04, 1.15, 6]} />
        <meshStandardMaterial color="#78350F" />
      </mesh>
      <mesh position={[0, 0.35, 0]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.04, 0.04, 1.15, 6]} />
        <meshStandardMaterial color="#78350F" />
      </mesh>
      {/* Empty Barrel/Quiver */}
      <mesh position={[0, 0.22, 0.18]}>
        <cylinderGeometry args={[0.24, 0.2, 0.44, 10]} />
        <meshStandardMaterial color="#451A03" />
      </mesh>
      {filled &&
        [-0.3, -0.1, 0.1, 0.3].map((ax, idx) => (
          <mesh key={idx} position={[ax, 0.72, 0.05]}>
            <cylinderGeometry args={[0.015, 0.015, 0.9, 6]} />
            <meshStandardMaterial color="#E2E8F0" />
          </mesh>
        ))}
    </group>
  );
};

export const ArrowVolley3D: React.FC<{
  shotStartFrame: number;
  count?: number;
  fromOrigin?: [number, number, number];
  toOrigin?: [number, number, number];
}> = ({
  shotStartFrame,
  count = 150,
  fromOrigin = [7.5, 2.2, -9.0],
  toOrigin = [-0.8, 1.1, 2.2],
}) => {
  const frame = useCurrentFrame();

  const arrows = useMemo(() => {
    const arr: Array<{
      sx: number;
      sy: number;
      sz: number;
      ex: number;
      ey: number;
      ez: number;
      delay: number;
      speed: number;
      arcH: number;
    }> = [];
    for (let i = 0; i < count; i++) {
      arr.push({
        sx: fromOrigin[0] + (random(`av-sx-${i}`) - 0.5) * 11,
        sy: fromOrigin[1] + random(`av-sy-${i}`) * 1.6,
        sz: fromOrigin[2] + (random(`av-sz-${i}`) - 0.5) * 8,
        ex: toOrigin[0] + (random(`av-ex-${i}`) - 0.5) * 7,
        ey: toOrigin[1] + (random(`av-ey-${i}`) - 0.5) * 1.1,
        ez: toOrigin[2] + (random(`av-ez-${i}`) - 0.5) * 6,
        delay: random(`av-del-${i}`) * 26,
        speed: 0.032 + random(`av-spd-${i}`) * 0.02,
        arcH: 2.2 + random(`av-arc-${i}`) * 3.0,
      });
    }
    return arr;
  }, [count, fromOrigin, toOrigin]);

  const localT = frame - shotStartFrame;
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const meshRef = useRef<THREE.InstancedMesh>(null);
  const headRef = useRef<THREE.InstancedMesh>(null);
  const fletchRef = useRef<THREE.InstancedMesh>(null);
  const trailRef = useRef<THREE.InstancedMesh>(null);

  useLayoutEffect(() => {
    const mesh = meshRef.current;
    const hMesh = headRef.current;
    const fMesh = fletchRef.current;
    const tMesh = trailRef.current;
    if (!mesh || !hMesh || !fMesh || !tMesh) return;

    const pCurr = new THREE.Vector3();
    const pNext = new THREE.Vector3();
    const dir = new THREE.Vector3();

    arrows.forEach((a, idx) => {
      const cycle = ((localT - a.delay) * a.speed) % 1.08;
      const u = Math.max(0, Math.min(1, cycle));

      const evalPos = (t: number, out: THREE.Vector3) => {
        out.set(
          a.sx + (a.ex - a.sx) * t,
          a.sy + (a.ey - a.sy) * t + 4 * a.arcH * t * (1 - t),
          a.sz + (a.ez - a.sz) * t
        );
      };

      if (localT < a.delay) {
        dummy.position.set(0, -100, 0);
        dummy.scale.set(0.001, 0.001, 0.001);
        dummy.updateMatrix();
        mesh.setMatrixAt(idx, dummy.matrix);
        hMesh.setMatrixAt(idx, dummy.matrix);
        fMesh.setMatrixAt(idx, dummy.matrix);
        tMesh.setMatrixAt(idx, dummy.matrix);
        return;
      }

      evalPos(u, pCurr);
      evalPos(Math.min(1, u + 0.025), pNext);
      dir.subVectors(pNext, pCurr).normalize();

      // Shaft
      dummy.position.copy(pCurr);
      dummy.lookAt(pNext);
      dummy.rotateX(Math.PI / 2);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      mesh.setMatrixAt(idx, dummy.matrix);

      // Sharp Iron Arrowhead at front tip
      dummy.position.copy(pCurr).addScaledVector(dir, 0.56);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      hMesh.setMatrixAt(idx, dummy.matrix);

      // Red Feather Fletching at tail
      dummy.position.copy(pCurr).addScaledVector(dir, -0.5);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      fMesh.setMatrixAt(idx, dummy.matrix);

      // Motion streak behind arrow
      dummy.position.copy(pCurr).addScaledVector(dir, -1.35);
      dummy.scale.set(0.7, 1.8, 0.7);
      dummy.updateMatrix();
      tMesh.setMatrixAt(idx, dummy.matrix);
    });

    mesh.instanceMatrix.needsUpdate = true;
    hMesh.instanceMatrix.needsUpdate = true;
    fMesh.instanceMatrix.needsUpdate = true;
    tMesh.instanceMatrix.needsUpdate = true;
  }, [arrows, dummy, localT]);

  return (
    <group>
      <instancedMesh ref={meshRef} args={[undefined, undefined, arrows.length]}>
        <cylinderGeometry args={[0.024, 0.024, 1.05, 5]} />
        <meshStandardMaterial color="#B45309" roughness={0.65} />
      </instancedMesh>
      <instancedMesh ref={headRef} args={[undefined, undefined, arrows.length]}>
        <coneGeometry args={[0.06, 0.2, 4]} />
        <meshStandardMaterial color="#E2E8F0" emissive="#F8FAFC" emissiveIntensity={0.25} />
      </instancedMesh>
      <instancedMesh ref={fletchRef} args={[undefined, undefined, arrows.length]}>
        <coneGeometry args={[0.065, 0.22, 4]} />
        <meshBasicMaterial color="#EF4444" />
      </instancedMesh>
      <instancedMesh ref={trailRef} args={[undefined, undefined, arrows.length]}>
        <cylinderGeometry args={[0.014, 0.003, 1.4, 4]} />
        <meshBasicMaterial color="#FEF08A" transparent opacity={0.35} />
      </instancedMesh>
    </group>
  );
};

export const FireEmbers3D: React.FC<{ count?: number }> = ({ count = 48 }) => {
  const frame = useCurrentFrame();
  const embers = useMemo(() => {
    const arr: Array<{ x: number; y0: number; z: number; speed: number; phase: number }> = [];
    for (let i = 0; i < count; i++) {
      arr.push({
        x: (random(`emb-x-${i}`) - 0.5) * 16,
        y0: random(`emb-y-${i}`) * 6,
        z: -10 + random(`emb-z-${i}`) * 14,
        speed: 0.035 + random(`emb-s-${i}`) * 0.045,
        phase: random(`emb-p-${i}`) * 10,
      });
    }
    return arr;
  }, [count]);

  return (
    <group>
      {embers.map((e, idx) => {
        const y = (e.y0 + frame * e.speed) % 7.5;
        const x = e.x + Math.sin(frame * 0.08 + e.phase) * 0.4;
        return (
          <mesh key={idx} position={[x, y, e.z]}>
            <sphereGeometry args={[0.045, 6, 6]} />
            <meshBasicMaterial color="#FB923C" />
          </mesh>
        );
      })}
    </group>
  );
};

/* ============================================================================
 * WWII NAVAL, JUNGLE, AIRCRAFT & HARBOR 3D PROPS (HNLMS Abraham Crijnssen)
 * ========================================================================== */

let CACHED_MAP_TEXTURE: THREE.CanvasTexture | null = null;
function getNauticalMapTexture(): THREE.CanvasTexture {
  if (CACHED_MAP_TEXTURE) return CACHED_MAP_TEXTURE;
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 384;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#FDE68A";
    ctx.fillRect(0, 0, 512, 384);
    ctx.strokeStyle = "#92400E";
    ctx.lineWidth = 6;
    ctx.strokeRect(14, 14, 484, 356);
    // Sea grid lines
    ctx.strokeStyle = "rgba(146, 64, 14, 0.25)";
    ctx.lineWidth = 2;
    for (let x = 64; x < 480; x += 64) {
      ctx.beginPath();
      ctx.moveTo(x, 18);
      ctx.lineTo(x, 366);
      ctx.stroke();
    }
    for (let y = 64; y < 350; y += 64) {
      ctx.beginPath();
      ctx.moveTo(18, y);
      ctx.lineTo(494, y);
      ctx.stroke();
    }
    // Java & Borneo Island silhouettes
    ctx.fillStyle = "#4D7C0F";
    ctx.strokeStyle = "#1E293B";
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(70, 185);
    ctx.quadraticCurveTo(160, 155, 250, 180);
    ctx.quadraticCurveTo(320, 200, 360, 185);
    ctx.quadraticCurveTo(310, 235, 195, 225);
    ctx.quadraticCurveTo(100, 220, 70, 185);
    ctx.fill();
    ctx.stroke();

    // Small jungle islets
    for (const [ix, iy, r] of [
      [140, 105, 22],
      [255, 92, 26],
      [375, 128, 20],
      [420, 265, 28],
    ]) {
      ctx.beginPath();
      ctx.arc(ix, iy, r, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }

    // Dotted red escape route south
    ctx.strokeStyle = "#DC2626";
    ctx.lineWidth = 5;
    ctx.setLineDash([12, 9]);
    ctx.beginPath();
    ctx.moveTo(140, 130);
    ctx.quadraticCurveTo(210, 245, 395, 325);
    ctx.stroke();
    ctx.setLineDash([]);

    // Red X target mark
    ctx.strokeStyle = "#DC2626";
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.moveTo(385, 310);
    ctx.lineTo(415, 340);
    ctx.moveTo(415, 310);
    ctx.lineTo(385, 340);
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  CACHED_MAP_TEXTURE = tex;
  return tex;
}

let CACHED_SCRATCH_GLASS_TEXTURE: THREE.CanvasTexture | null = null;
function getScratchedGlassTexture(): THREE.CanvasTexture {
  if (CACHED_SCRATCH_GLASS_TEXTURE) return CACHED_SCRATCH_GLASS_TEXTURE;
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "rgba(186, 230, 253, 0.12)";
    ctx.fillRect(0, 0, 256, 256);
    ctx.strokeStyle = "rgba(255, 255, 255, 0.36)";
    ctx.lineWidth = 1.6;
    for (let i = 0; i < 24; i++) {
      const x1 = random(`sc-x1-${i}`) * 256;
      const y1 = random(`sc-y1-${i}`) * 256;
      const dx = (random(`sc-dx-${i}`) - 0.5) * 90;
      const dy = (random(`sc-dy-${i}`) - 0.5) * 70;
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x1 + dx, y1 + dy);
      ctx.stroke();
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  CACHED_SCRATCH_GLASS_TEXTURE = tex;
  return tex;
}

export const PalmTree3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  scale?: number;
  seed?: string;
  drying?: boolean;
  lean?: number;
}> = ({
  position,
  rotationY = 0,
  scale = 1,
  seed = "palm",
  drying = false,
  lean = 0.08,
}) => {
  const frame = useCurrentFrame();
  const phase = useMemo(() => random(`palm-${seed}`) * Math.PI * 2, [seed]);
  const sway = Math.sin(frame * 0.06 + phase) * 0.04;
  const leafA = drying ? "#84A93C" : "#15803D";
  const leafB = drying ? "#A18E3C" : "#22C55E";
  const leafC = drying ? "#78713C" : "#166534";

  return (
    <group
      position={position}
      rotation={[sway * 0.5, rotationY, lean + sway]}
      scale={scale}
    >
      {/* Curved Segmented Trunk */}
      <group position={[0, 0, 0]} rotation={[0, 0, 0.08]}>
        <mesh position={[0, 0.55, 0]}>
          <cylinderGeometry args={[0.13, 0.18, 1.15, 8]} />
          <meshStandardMaterial color="#78350F" roughness={0.92} />
        </mesh>
        <mesh position={[0, 0.55, 0]} scale={[1.1, 1.02, 1.1]}>
          <cylinderGeometry args={[0.13, 0.18, 1.15, 8]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        <group position={[0.08, 1.1, 0]} rotation={[0, 0, 0.1]}>
          <mesh position={[0, 0.55, 0]}>
            <cylinderGeometry args={[0.1, 0.13, 1.15, 8]} />
            <meshStandardMaterial color="#92400E" roughness={0.92} />
          </mesh>
          <mesh position={[0, 0.55, 0]} scale={[1.1, 1.02, 1.1]}>
            <cylinderGeometry args={[0.1, 0.13, 1.15, 8]} />
            <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
          </mesh>
          <group position={[0.08, 1.08, 0]} rotation={[0, 0, -0.06]}>
            <mesh position={[0, 0.45, 0]}>
              <cylinderGeometry args={[0.075, 0.1, 0.95, 8]} />
              <meshStandardMaterial color="#78350F" roughness={0.92} />
            </mesh>
            {/* Coconuts */}
            {[0, 2.1, 4.2].map((ang, ci) => (
              <mesh
                key={ci}
                position={[Math.cos(ang) * 0.12, 0.85, Math.sin(ang) * 0.12]}
              >
                <sphereGeometry args={[0.09, 8, 8]} />
                <meshStandardMaterial color="#451A03" roughness={0.85} />
              </mesh>
            ))}
            {/* Radiating Arched Palm Fronds */}
            {Array.from({ length: 7 }).map((_, fi) => {
              const yaw = (fi / 7) * Math.PI * 2;
              const droop = 0.25 + (fi % 2) * 0.18 + Math.sin(frame * 0.08 + fi + phase) * 0.05;
              const col = fi % 3 === 0 ? leafA : fi % 3 === 1 ? leafB : leafC;
              return (
                <group key={fi} position={[0, 0.94, 0]} rotation={[0, yaw, 0]}>
                  <group rotation={[droop, 0, 0]}>
                    <mesh position={[0, 0.04, 0.65]} rotation={[0.18, 0, 0]}>
                      <boxGeometry args={[0.38, 0.035, 1.3]} />
                      <meshStandardMaterial color={col} roughness={0.78} />
                    </mesh>
                    <mesh position={[0, 0.04, 0.65]} rotation={[0.18, 0, 0]} scale={[1.06, 1.3, 1.04]}>
                      <boxGeometry args={[0.38, 0.035, 1.3]} />
                      <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
                    </mesh>
                    <mesh position={[0, -0.14, 1.38]} rotation={[0.62, 0, 0]}>
                      <boxGeometry args={[0.24, 0.03, 0.65]} />
                      <meshStandardMaterial color={col} roughness={0.78} />
                    </mesh>
                  </group>
                </group>
              );
            })}
          </group>
        </group>
      </group>
    </group>
  );
};

export const CanopyPalmFrond3D: React.FC<{
  position: [number, number, number];
  rotation?: [number, number, number];
  scale?: number;
  seed?: string;
  color?: string;
}> = ({
  position,
  rotation = [0, 0, 0],
  scale = 1,
  seed = "frond",
  color = "#15803D",
}) => {
  const frame = useCurrentFrame();
  const phase = useMemo(() => random(`fr-${seed}`) * Math.PI * 2, [seed]);
  // Tiny subtle breath sway matching stillness beneath leaves
  const microSway = Math.sin(frame * 0.05 + phase) * 0.015;

  const segments = [
    { z: 0.28, y: 0.03, rx: 0.04, w: 0.22, len: 0.46, tip: false },
    { z: 0.72, y: 0.01, rx: 0.14, w: 0.19, len: 0.44, tip: false },
    { z: 1.12, y: -0.07, rx: 0.28, w: 0.14, len: 0.38, tip: true },
  ];

  return (
    <group
      position={position}
      rotation={[rotation[0] + microSway, rotation[1], rotation[2]]}
      scale={scale}
    >
      {/* Gently Arched Tapered Midrib Stem (matched to PalmTree3D silhouette) */}
      <mesh position={[0, 0.02, 0.56]} rotation={[Math.PI / 2 + 0.06, 0, 0]}>
        <cylinderGeometry args={[0.018, 0.036, 1.16, 6]} />
        <meshStandardMaterial color="#65A30D" roughness={0.86} />
      </mesh>
      {/* Slender Stepped Low-Poly Palm Leaf Blades & Pointed Tip */}
      {segments.map((seg, idx) => (
        <group key={idx} position={[0, seg.y, seg.z]} rotation={[seg.rx, 0, 0]}>
          {[-1, 1].map((side) => (
            <group
              key={side}
              position={[side * (seg.w * 0.52), -0.015, 0]}
              rotation={[0, side * -0.28, side * -0.26]}
            >
              <mesh>
                <boxGeometry args={[seg.w, 0.028, seg.len]} />
                <meshStandardMaterial color={color} roughness={0.8} />
              </mesh>
              <mesh scale={[1.07, 1.32, 1.05]}>
                <boxGeometry args={[seg.w, 0.028, seg.len]} />
                <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
              </mesh>
            </group>
          ))}
          {seg.tip && (
            <group position={[0, -0.025, 0.28]} rotation={[Math.PI / 2 + 0.16, 0, 0]}>
              <mesh scale={[1.1, 1.0, 0.35]}>
                <coneGeometry args={[0.095, 0.34, 4]} />
                <meshStandardMaterial color={color} roughness={0.8} />
              </mesh>
              <mesh scale={[1.18, 1.06, 0.4]}>
                <coneGeometry args={[0.095, 0.34, 4]} />
                <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
              </mesh>
            </group>
          )}
        </group>
      ))}
    </group>
  );
};

export const DeckGun3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  scale?: number;
  aimPitch?: number;
}> = ({ position, rotationY = 0, scale = 1, aimPitch = -0.35 }) => {
  return (
    <group position={position} rotation={[0, rotationY, 0]} scale={scale}>
      {/* Pedestal Mount */}
      <mesh position={[0, 0.35, 0]}>
        <cylinderGeometry args={[0.24, 0.32, 0.7, 12]} />
        <meshStandardMaterial color="#475569" roughness={0.65} metalness={0.35} />
      </mesh>
      <mesh position={[0, 0.35, 0]} scale={[1.08, 1.03, 1.08]}>
        <cylinderGeometry args={[0.24, 0.32, 0.7, 12]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>
      {/* Gun Shield & Pivoting Thin Naval Barrel */}
      <group position={[0, 0.78, 0]} rotation={[aimPitch, 0, 0]}>
        <mesh position={[0, 0.08, 0.16]}>
          <boxGeometry args={[0.62, 0.52, 0.1]} />
          <meshStandardMaterial color="#64748B" roughness={0.55} metalness={0.4} />
        </mesh>
        <mesh position={[0, 0.08, 0.16]} scale={[1.06, 1.06, 1.15]}>
          <boxGeometry args={[0.62, 0.52, 0.1]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0, 0.05, 0.72]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.048, 0.068, 1.35, 10]} />
          <meshStandardMaterial color="#334155" roughness={0.45} metalness={0.55} />
        </mesh>
        <mesh position={[0, 0.05, 0.72]} rotation={[Math.PI / 2, 0, 0]} scale={[1.25, 1.02, 1.25]}>
          <cylinderGeometry args={[0.048, 0.068, 1.35, 10]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        <mesh position={[0, 0.05, -0.15]}>
          <boxGeometry args={[0.22, 0.2, 0.42]} />
          <meshStandardMaterial color="#1E293B" roughness={0.55} metalness={0.45} />
        </mesh>
      </group>
    </group>
  );
};

export const MinesweeperShip3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  scale?: number;
  seed?: string;
  camouflageLevel?: number;
  hullPainted?: boolean;
  dryingLeaves?: boolean;
  wakeIntensity?: number;
  anchorDropped?: boolean;
  bobAmp?: number;
  steelBright?: boolean;
}> = ({
  position,
  rotationY = 0,
  scale = 1,
  seed = "crijnssen",
  camouflageLevel = 0,
  hullPainted = false,
  dryingLeaves = false,
  wakeIntensity = 0,
  anchorDropped = false,
  bobAmp = 1.0,
  steelBright = false,
}) => {
  const frame = useCurrentFrame();
  const phase = useMemo(() => random(`ship-${seed}`) * Math.PI * 2, [seed]);

  const bobY = Math.sin(frame * 0.08 + phase) * 0.12 * bobAmp;
  const rollZ = Math.sin(frame * 0.065 + phase) * 0.045 * bobAmp;
  const pitchX = Math.cos(frame * 0.055 + phase) * 0.03 * bobAmp;

  const hullColor = hullPainted ? "#4B5332" : steelBright ? "#8CA0B8" : "#64748B";
  const deckColor = hullPainted ? "#3F4E2E" : steelBright ? "#64748B" : "#475569";

  const foliageColorA = dryingLeaves ? "#84A93C" : "#15803D";
  const foliageColorB = dryingLeaves ? "#A18E3C" : "#166534";

  const camouPalms: Array<{ x: number; y: number; z: number; s: number; lean: number }> = [
    { x: -0.3, y: 1.05, z: 2.2, s: 0.72, lean: -0.18 },
    { x: 0.35, y: 1.05, z: 1.3, s: 0.85, lean: 0.16 },
    { x: -0.2, y: 1.9, z: 0.2, s: 0.92, lean: -0.1 },
    { x: 0.25, y: 1.65, z: -0.9, s: 0.88, lean: 0.14 },
    { x: -0.35, y: 1.05, z: -2.0, s: 0.78, lean: -0.16 },
    { x: 0.32, y: 1.05, z: -2.9, s: 0.75, lean: 0.18 },
    { x: 0.0, y: 1.15, z: 3.1, s: 0.65, lean: 0.05 },
  ];

  const rockPatches: Array<{ x: number; y: number; z: number; sx: number; sy: number; sz: number; col: string }> = [
    { x: 1.04, y: 0.55, z: 2.4, sx: 0.12, sy: 0.65, sz: 1.4, col: "#451A03" },
    { x: 1.05, y: 0.48, z: 0.5, sx: 0.12, sy: 0.75, sz: 1.8, col: "#365314" },
    { x: 1.04, y: 0.56, z: -1.6, sx: 0.12, sy: 0.68, sz: 1.7, col: "#1F2937" },
    { x: 1.03, y: 0.46, z: -3.2, sx: 0.12, sy: 0.6, sz: 1.2, col: "#451A03" },
    { x: -1.04, y: 0.55, z: 2.2, sx: 0.12, sy: 0.65, sz: 1.5, col: "#365314" },
    { x: -1.05, y: 0.48, z: 0.1, sx: 0.12, sy: 0.75, sz: 1.9, col: "#1F2937" },
    { x: -1.04, y: 0.56, z: -2.0, sx: 0.12, sy: 0.68, sz: 1.6, col: "#451A03" },
  ];

  return (
    <group
      position={[position[0], position[1] + bobY, position[2]]}
      rotation={[pitchX, rotationY, rollZ]}
      scale={scale}
    >
      {/* Main Steel Hull */}
      <mesh position={[0, 0.52, 0]}>
        <boxGeometry args={[2.05, 1.08, 7.6]} />
        <meshStandardMaterial color={hullColor} roughness={0.75} metalness={0.25} />
      </mesh>
      <mesh position={[0, 0.52, 0]} scale={[1.04, 1.06, 1.02]}>
        <boxGeometry args={[2.05, 1.08, 7.6]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>

      {/* Dark Waterline Boot-Top */}
      <mesh position={[0, 0.08, 0.1]}>
        <boxGeometry args={[2.12, 0.22, 7.8]} />
        <meshStandardMaterial color="#0F172A" roughness={0.85} />
      </mesh>

      {/* Sharp Tapered Naval Bow Prow (Wedge Stem) */}
      <group position={[0, 0.62, 4.3]}>
        {/* Tapered V-shaped prow built from 4-sided prism rotated 45deg */}
        <mesh position={[0, 0, 0.1]} rotation={[Math.PI / 2, Math.PI / 4, 0]} scale={[1.15, 1.45, 0.92]}>
          <cylinderGeometry args={[0.12, 1.12, 1.55, 4]} />
          <meshStandardMaterial color={hullColor} roughness={0.75} metalness={0.25} />
        </mesh>
        <mesh position={[0, 0, 0.1]} rotation={[Math.PI / 2, Math.PI / 4, 0]} scale={[1.2, 1.49, 0.97]}>
          <cylinderGeometry args={[0.12, 1.12, 1.55, 4]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        {/* Flat Forecastle Bow Deck Plate */}
        <mesh position={[0, 0.56, -0.05]} rotation={[-Math.PI / 2, 0, Math.PI / 4]}>
          <circleGeometry args={[1.05, 4]} />
          <meshStandardMaterial color={deckColor} roughness={0.82} />
        </mesh>
      </group>

      {/* Raised Forecastle & Main Steel Deck */}
      <mesh position={[0, 1.14, 2.3]}>
        <boxGeometry args={[1.95, 0.24, 3.3]} />
        <meshStandardMaterial color={deckColor} roughness={0.82} />
      </mesh>
      <mesh position={[0, 1.05, -1.6]}>
        <boxGeometry args={[1.95, 0.1, 4.4]} />
        <meshStandardMaterial color={deckColor} roughness={0.82} />
      </mesh>

      {/* Rocky Cliff Camouflage Paint Patches Along Hull */}
      {hullPainted &&
        rockPatches.map((rp, i) => (
          <mesh key={i} position={[rp.x, rp.y, rp.z]}>
            <boxGeometry args={[rp.sx, rp.sy, rp.sz]} />
            <meshStandardMaterial color={rp.col} roughness={0.95} />
          </mesh>
        ))}

      {/* Central Superstructure & Wheelhouse Bridge */}
      <group position={[0, 1.25, 0.2]}>
        <mesh position={[0, 0.48, 0]}>
          <boxGeometry args={[1.45, 0.96, 2.5]} />
          <meshStandardMaterial color={hullPainted ? "#365314" : "#94A3B8"} roughness={0.72} />
        </mesh>
        <mesh position={[0, 0.48, 0]} scale={[1.05, 1.06, 1.04]}>
          <boxGeometry args={[1.45, 0.96, 2.5]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        {/* Upper Wheelhouse */}
        <mesh position={[0, 1.22, 0.45]}>
          <boxGeometry args={[1.28, 0.56, 1.1]} />
          <meshStandardMaterial color={hullPainted ? "#4D7C0F" : "#CBD5E1"} roughness={0.7} />
        </mesh>
        {/* Bridge Dark Windows */}
        <mesh position={[0, 1.28, 1.01]}>
          <boxGeometry args={[1.08, 0.2, 0.05]} />
          <meshStandardMaterial color="#0F172A" roughness={0.3} />
        </mesh>
        {/* Smokestack Funnel */}
        <group position={[0, 1.35, -0.75]} rotation={[-0.1, 0, 0]}>
          <mesh>
            <cylinderGeometry args={[0.28, 0.34, 1.25, 12]} />
            <meshStandardMaterial color={hullPainted ? "#3F6212" : "#475569"} roughness={0.7} />
          </mesh>
          <mesh scale={[1.08, 1.03, 1.08]}>
            <cylinderGeometry args={[0.28, 0.34, 1.25, 12]} />
            <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
          </mesh>
          <mesh position={[0, 0.55, 0]}>
            <cylinderGeometry args={[0.29, 0.29, 0.18, 12]} />
            <meshStandardMaterial color="#0F172A" roughness={0.8} />
          </mesh>
        </group>
        {/* Mast & Dutch Tricolor Flag (hidden if heavily buried in camouflage) */}
        <mesh position={[0, 2.15, 0.1]}>
          <cylinderGeometry args={[0.04, 0.055, 2.2, 8]} />
          <meshStandardMaterial color="#334155" />
        </mesh>
        <mesh position={[0, 2.75, 0.1]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.025, 0.025, 1.25, 6]} />
          <meshStandardMaterial color="#334155" />
        </mesh>
        {camouflageLevel < 0.7 && (
          <group position={[0, 3.02, -0.25]} rotation={[0, Math.sin(frame * 0.18) * 0.12, 0]}>
            <mesh position={[0, 0.12, 0]}>
              <boxGeometry args={[0.03, 0.12, 0.55]} />
              <meshStandardMaterial color="#DC2626" />
            </mesh>
            <mesh position={[0, 0, 0]}>
              <boxGeometry args={[0.03, 0.12, 0.55]} />
              <meshStandardMaterial color="#F8FAFC" />
            </mesh>
            <mesh position={[0, -0.12, 0]}>
              <boxGeometry args={[0.03, 0.12, 0.55]} />
              <meshStandardMaterial color="#1D4ED8" />
            </mesh>
          </group>
        )}
      </group>

      {/* Undersized Bow Deck Gun (hidden under foliage when heavily camouflaged) */}
      {camouflageLevel < 0.65 && (
        <DeckGun3D position={[0, 1.26, 2.9]} scale={0.62} aimPitch={-0.38} />
      )}

      {/* Dense Camouflage Branch Mounds & Palm Trees */}
      {camouflageLevel > 0.15 && (
        <group>
          {/* Draped Green Netting & Branch Piles over Bow, Deck & Bridge */}
          {[
            { pos: [0, 1.38, 3.65] as [number, number, number], args: [1.55, 0.72, 1.65] as [number, number, number], col: foliageColorB },
            { pos: [0, 1.48, 2.3] as [number, number, number], args: [2.25, 0.85, 2.4] as [number, number, number], col: foliageColorA },
            { pos: [0, 2.15, 0.25] as [number, number, number], args: [2.35, 1.65, 3.15] as [number, number, number], col: foliageColorB },
            { pos: [0, 1.42, -2.2] as [number, number, number], args: [2.25, 0.85, 3.1] as [number, number, number], col: foliageColorA },
            { pos: [-0.85, 1.3, 0.5] as [number, number, number], args: [0.95, 0.95, 4.8] as [number, number, number], col: foliageColorB },
            { pos: [0.85, 1.3, 0.5] as [number, number, number], args: [0.95, 0.95, 4.8] as [number, number, number], col: foliageColorA },
          ].map((m, i) => (
            <group key={i} position={m.pos} scale={[1, Math.min(1, camouflageLevel * 1.2), 1]}>
              <mesh>
                <dodecahedronGeometry args={[0.55, 1]} />
                <meshStandardMaterial color={m.col} roughness={0.92} />
              </mesh>
              <mesh scale={[m.args[0], m.args[1], m.args[2]]}>
                <dodecahedronGeometry args={[0.52, 0]} />
                <meshStandardMaterial color={m.col} roughness={0.92} />
              </mesh>
            </group>
          ))}
          {/* Full Palm Trees Rising Out of the Disguised Warship */}
          {camouPalms
            .slice(0, Math.max(2, Math.round(camouPalms.length * camouflageLevel)))
            .map((p, idx) => (
              <PalmTree3D
                key={idx}
                position={[p.x, p.y, p.z]}
                rotationY={idx * 1.1}
                scale={p.s * Math.min(1.05, 0.65 + camouflageLevel * 0.4)}
                seed={`${seed}-cp-${idx}`}
                drying={dryingLeaves}
                lean={p.lean}
              />
            ))}
        </group>
      )}

      {/* Anchor Chain & Plunge Splash */}
      {anchorDropped && (
        <group position={[0.92, 0.85, 4.1]}>
          <mesh position={[0, -0.55, 0]}>
            <cylinderGeometry args={[0.04, 0.04, 1.3, 6]} />
            <meshStandardMaterial color="#1E293B" metalness={0.6} />
          </mesh>
          <mesh position={[0, -1.02, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[0.3 + ((frame * 0.06) % 0.9), 0.45 + ((frame * 0.06) % 0.9), 20]} />
            <meshBasicMaterial color="#E0F2FE" transparent opacity={0.65} side={THREE.DoubleSide} />
          </mesh>
        </group>
      )}

      {/* Bow Foam & Rushing Wake */}
      {wakeIntensity > 0.05 && (
        <group>
          {/* V-Chevron Wake Lines */}
          {[-1, 1].map((side) => (
            <mesh
              key={side}
              position={[side * 1.45, 0.05 - bobY, -0.5]}
              rotation={[-Math.PI / 2, 0, side * 0.24]}
            >
              <planeGeometry args={[0.55, 9.5]} />
              <meshBasicMaterial
                color="#E0F2FE"
                transparent
                opacity={0.48 * wakeIntensity}
                depthWrite={false}
              />
            </mesh>
          ))}
          {/* Churning Bow Spray Spheres */}
          {Array.from({ length: 12 }).map((_, wi) => {
            const t = ((frame * 0.09 + wi * 0.18) % 1.0);
            const side = wi % 2 === 0 ? -1 : 1;
            const wx = side * (0.3 + t * 1.25);
            const wy = 0.08 + Math.sin(t * Math.PI) * 0.45 * wakeIntensity - bobY;
            const wz = 4.9 - t * 3.2;
            const ws = (0.14 + Math.sin(t * Math.PI) * 0.22) * wakeIntensity;
            return (
              <mesh key={wi} position={[wx, wy, wz]} scale={ws}>
                <sphereGeometry args={[1, 8, 8]} />
                <meshBasicMaterial color="#F0F9FF" transparent opacity={(1 - t) * 0.85} />
              </mesh>
            );
          })}
        </group>
      )}
    </group>
  );
};

export const EnemyCruiser3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
  scale?: number;
  searchlightPhase?: number;
  searchlightBright?: boolean;
}> = ({ position, rotationY = 0, scale = 1, searchlightPhase = 0, searchlightBright = false }) => {
  const frame = useCurrentFrame();
  const sweepYaw = Math.sin(frame * 0.055 + searchlightPhase) * 0.55;

  return (
    <group position={position} rotation={[0, rotationY, 0]} scale={scale}>
      {/* Massive Dark Hull */}
      <mesh position={[0, 0.9, 0]}>
        <boxGeometry args={[2.6, 1.8, 13.5]} />
        <meshStandardMaterial color="#1E293B" roughness={0.8} metalness={0.35} />
      </mesh>
      <mesh position={[0, 0.9, 0]} scale={[1.03, 1.04, 1.01]}>
        <boxGeometry args={[2.6, 1.8, 13.5]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>
      {/* Tiered Pagoda Mast */}
      <mesh position={[0, 3.2, 1.5]}>
        <boxGeometry args={[1.5, 2.9, 2.2]} />
        <meshStandardMaterial color="#0F172A" roughness={0.85} />
      </mesh>
      <mesh position={[0, 5.1, 1.5]}>
        <boxGeometry args={[0.95, 1.3, 1.2]} />
        <meshStandardMaterial color="#0F172A" roughness={0.85} />
      </mesh>
      <mesh position={[0, 6.2, 1.5]}>
        <cylinderGeometry args={[0.08, 0.14, 1.8, 8]} />
        <meshStandardMaterial color="#334155" />
      </mesh>
      {/* Twin Gun Turrets */}
      {[4.5, -4.4].map((tz, i) => (
        <group key={i} position={[0, 2.05, tz]}>
          <mesh>
            <boxGeometry args={[1.25, 0.65, 1.4]} />
            <meshStandardMaterial color="#334155" roughness={0.6} />
          </mesh>
          {[-0.25, 0.25].map((bx, bi) => (
            <mesh key={bi} position={[bx, 0.1, tz > 0 ? 1.3 : -1.3]} rotation={[Math.PI / 2, 0, 0]}>
              <cylinderGeometry args={[0.07, 0.09, 1.8, 8]} />
              <meshStandardMaterial color="#475569" />
            </mesh>
          ))}
        </group>
      ))}
      {/* Red Bridge Indicator Lamps */}
      <mesh position={[0, 4.4, 2.65]}>
        <sphereGeometry args={[0.16, 8, 8]} />
        <meshBasicMaterial color="#EF4444" />
      </mesh>
      {/* Sweeping Volumetric Searchlight Beam */}
      <group position={[0, 4.2, 2.1]} rotation={[0.28, sweepYaw, 0]}>
        <mesh position={[0, 0, 8.5]} rotation={[-Math.PI / 2, 0, 0]}>
          <coneGeometry args={[2.8, 17, 16, 1, true]} />
          <meshBasicMaterial
            color="#FEF9C3"
            transparent
            opacity={searchlightBright ? 0.28 : 0.16}
            side={THREE.DoubleSide}
            depthWrite={false}
          />
        </mesh>
        {searchlightBright && (
          <mesh position={[0, 0, 8.5]} rotation={[-Math.PI / 2, 0, 0]}>
            <coneGeometry args={[1.3, 17, 14, 1, true]} />
            <meshBasicMaterial
              color="#FFFFFF"
              transparent
              opacity={0.22}
              side={THREE.DoubleSide}
              depthWrite={false}
            />
          </mesh>
        )}
      </group>
    </group>
  );
};

export const ScoutPlane3D: React.FC<{
  position: [number, number, number];
  rotation?: [number, number, number];
  scale?: number;
  bodyColor?: string;
}> = ({
  position,
  rotation = [0, 0, 0],
  scale = 1,
  bodyColor = "#4D5D53",
}) => {
  const frame = useCurrentFrame();
  const propAngle = frame * 2.1;

  return (
    <group position={position} rotation={rotation} scale={scale}>
      {/* Fuselage */}
      <mesh rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.24, 0.14, 2.4, 12]} />
        <meshStandardMaterial color={bodyColor} roughness={0.55} metalness={0.35} />
      </mesh>
      <mesh rotation={[Math.PI / 2, 0, 0]} scale={[1.08, 1.02, 1.08]}>
        <cylinderGeometry args={[0.24, 0.14, 2.4, 12]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>
      {/* Engine Cowling */}
      <mesh position={[0, 0, 1.25]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.22, 0.25, 0.35, 12]} />
        <meshStandardMaterial color="#1E293B" roughness={0.45} metalness={0.5} />
      </mesh>
      {/* Cockpit Glass Canopy */}
      <mesh position={[0, 0.22, 0.15]} scale={[0.9, 0.8, 1.6]}>
        <sphereGeometry args={[0.22, 12, 10]} />
        <meshStandardMaterial color="#38BDF8" roughness={0.2} metalness={0.4} />
      </mesh>
      {/* Main Tapered Wings */}
      <mesh position={[0, -0.04, 0.32]}>
        <boxGeometry args={[3.4, 0.07, 0.72]} />
        <meshStandardMaterial color={bodyColor} roughness={0.55} metalness={0.3} />
      </mesh>
      <mesh position={[0, -0.04, 0.32]} scale={[1.02, 1.4, 1.06]}>
        <boxGeometry args={[3.4, 0.07, 0.72]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>
      {/* Crimson Hinomaru Wing Roundels (top & bottom) */}
      {[-1.05, 1.05].map((wx, i) => (
        <mesh key={i} position={[wx, 0.005, 0.32]} rotation={[-Math.PI / 2, 0, 0]}>
          <circleGeometry args={[0.22, 16]} />
          <meshBasicMaterial color="#DC2626" side={THREE.DoubleSide} />
        </mesh>
      ))}
      {/* Tailplane & Vertical Fin */}
      <mesh position={[0, 0.04, -1.02]}>
        <boxGeometry args={[1.15, 0.05, 0.34]} />
        <meshStandardMaterial color={bodyColor} roughness={0.6} />
      </mesh>
      <mesh position={[0, 0.28, -1.02]}>
        <boxGeometry args={[0.06, 0.48, 0.38]} />
        <meshStandardMaterial color={bodyColor} roughness={0.6} />
      </mesh>
      {/* Spinning Propeller Blur Disc + Blades */}
      <group position={[0, 0, 1.48]} rotation={[0, 0, propAngle]}>
        <mesh>
          <boxGeometry args={[1.05, 0.07, 0.02]} />
          <meshStandardMaterial color="#0F172A" />
        </mesh>
        <mesh rotation={[0, 0, Math.PI / 2]}>
          <boxGeometry args={[1.05, 0.07, 0.02]} />
          <meshStandardMaterial color="#0F172A" />
        </mesh>
        <mesh>
          <circleGeometry args={[0.52, 18]} />
          <meshBasicMaterial color="#E2E8F0" transparent opacity={0.22} side={THREE.DoubleSide} />
        </mesh>
      </group>
    </group>
  );
};

export const SignalFlares3D: React.FC<{ count?: number }> = ({ count = 9 }) => {
  const frame = useCurrentFrame();
  return (
    <group>
      {Array.from({ length: count }).map((_, i) => {
        const angle = -Math.PI * 0.82 + (i / Math.max(1, count - 1)) * Math.PI * 1.64;
        const radius = 14.5 + (i % 2) * 2.5;
        const x = Math.sin(angle) * radius;
        const z = -Math.cos(angle) * radius - 3;
        const drop = ((frame * 0.022 + i * 0.37) % 1.0);
        const y = 7.8 - drop * 4.2;
        const pulse = 0.85 + Math.sin(frame * 0.35 + i * 1.3) * 0.2;
        return (
          <group key={i} position={[x, y, z]}>
            {/* Parachute canopy */}
            <mesh position={[0, 0.65, 0]}>
              <sphereGeometry args={[0.38, 10, 8, 0, Math.PI * 2, 0, Math.PI * 0.5]} />
              <meshStandardMaterial color="#CBD5E1" roughness={0.9} />
            </mesh>
            {/* Glowing Crimson Flare */}
            <mesh scale={pulse}>
              <sphereGeometry args={[0.24, 10, 10]} />
              <meshBasicMaterial color="#EF4444" fog={false} />
            </mesh>
            <mesh scale={pulse * 1.9}>
              <sphereGeometry args={[0.28, 10, 10]} />
              <meshBasicMaterial color="#FCA5A5" transparent opacity={0.28} fog={false} />
            </mesh>
            {/* Trailing smoke streak above */}
            <mesh position={[0, 1.3, 0]}>
              <cylinderGeometry args={[0.04, 0.14, 1.4, 6]} />
              <meshBasicMaterial color="#F87171" transparent opacity={0.22} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};

export const FallingLeaves3D: React.FC<{ count?: number }> = ({ count = 42 }) => {
  const frame = useCurrentFrame();
  const leaves = useMemo(() => {
    const arr: Array<{ x: number; y0: number; z: number; sp: number; ph: number }> = [];
    for (let i = 0; i < count; i++) {
      arr.push({
        x: (random(`lf-x-${i}`) - 0.5) * 10,
        y0: 1.5 + random(`lf-y-${i}`) * 5,
        z: -4 + random(`lf-z-${i}`) * 8,
        sp: 0.03 + random(`lf-sp-${i}`) * 0.04,
        ph: random(`lf-ph-${i}`) * 10,
      });
    }
    return arr;
  }, [count]);

  return (
    <group>
      {leaves.map((l, idx) => {
        const y = 5.5 - ((frame * l.sp + l.y0) % 5.5);
        const x = l.x + Math.sin(frame * 0.12 + l.ph) * 0.55;
        return (
          <mesh
            key={idx}
            position={[x, y, l.z]}
            rotation={[frame * 0.14 + l.ph, frame * 0.1, l.ph]}
          >
            <boxGeometry args={[0.16, 0.02, 0.09]} />
            <meshStandardMaterial color={idx % 2 === 0 ? "#22C55E" : "#15803D"} />
          </mesh>
        );
      })}
    </group>
  );
};

export const ShipBridgeChartTable3D: React.FC<{ position: [number, number, number] }> = ({
  position,
}) => {
  const mapTex = useMemo(() => getNauticalMapTexture(), []);
  return (
    <group position={position}>
      {/* Heavy Wooden Chart Table */}
      <mesh position={[0, 0.92, 0]}>
        <boxGeometry args={[2.1, 0.12, 1.35]} />
        <meshStandardMaterial color="#5C2D16" roughness={0.8} />
      </mesh>
      <mesh position={[0, 0.45, 0]}>
        <boxGeometry args={[1.85, 0.88, 1.1]} />
        <meshStandardMaterial color="#451A03" roughness={0.88} />
      </mesh>
      {/* Nautical Map on Table */}
      <mesh position={[0, 0.99, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[1.68, 1.05]} />
        <meshStandardMaterial map={mapTex} roughness={0.85} />
      </mesh>
      {/* Brass Naval Compass */}
      <group position={[0.62, 1.04, 0.25]}>
        <mesh>
          <cylinderGeometry args={[0.14, 0.15, 0.07, 16]} />
          <meshStandardMaterial color="#FACC15" metalness={0.65} roughness={0.28} />
        </mesh>
        <mesh position={[0, 0.04, 0]}>
          <cylinderGeometry args={[0.11, 0.11, 0.015, 16]} />
          <meshStandardMaterial color="#F8FAFC" />
        </mesh>
        <mesh position={[0, 0.052, 0]}>
          <boxGeometry args={[0.02, 0.01, 0.16]} />
          <meshBasicMaterial color="#DC2626" />
        </mesh>
      </group>
    </group>
  );
};

export const ShipWheel3D: React.FC<{
  position: [number, number, number];
  rotationY?: number;
}> = ({ position, rotationY = 0 }) => {
  const frame = useCurrentFrame();
  const spin = Math.sin(frame * 0.05) * 0.15;
  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <mesh position={[0, 0.55, 0]}>
        <cylinderGeometry args={[0.14, 0.18, 1.1, 10]} />
        <meshStandardMaterial color="#451A03" roughness={0.8} />
      </mesh>
      <group position={[0, 1.05, 0.16]} rotation={[0, 0, spin]}>
        <mesh>
          <torusGeometry args={[0.42, 0.045, 8, 20]} />
          <meshStandardMaterial color="#92400E" roughness={0.65} />
        </mesh>
        {Array.from({ length: 8 }).map((_, i) => (
          <mesh key={i} rotation={[0, 0, (i / 8) * Math.PI * 2]}>
            <cylinderGeometry args={[0.02, 0.02, 1.05, 6]} />
            <meshStandardMaterial color="#B45309" roughness={0.65} />
          </mesh>
        ))}
        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.09, 0.09, 0.1, 12]} />
          <meshStandardMaterial color="#FACC15" metalness={0.6} />
        </mesh>
      </group>
    </group>
  );
};

export const EngineTelegraph3D: React.FC<{
  position: [number, number, number];
  shotStartFrame: number;
  shotEndFrame: number;
}> = ({ position, shotStartFrame, shotEndFrame }) => {
  const frame = useCurrentFrame();
  const u = Math.max(
    0,
    Math.min(1, (frame - shotStartFrame) / Math.max(1, shotEndFrame - shotStartFrame))
  );
  const pull = Math.min(1, u / 0.45);
  // Lever starts angled forward/up (-0.65) and pulls down to STOP (+0.85)
  const leverRot = -0.65 + pull * 1.5;

  return (
    <group position={position}>
      {/* Brass Pedestal */}
      <mesh position={[0, 0.52, 0]}>
        <cylinderGeometry args={[0.14, 0.22, 1.04, 12]} />
        <meshStandardMaterial color="#B45309" metalness={0.55} roughness={0.38} />
      </mesh>
      {/* Brass Dial Head */}
      <mesh position={[0, 1.15, 0]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.26, 0.26, 0.16, 18]} />
        <meshStandardMaterial color="#FACC15" metalness={0.6} roughness={0.3} />
      </mesh>
      <mesh position={[0, 1.15, 0]} rotation={[0, 0, Math.PI / 2]} scale={1.06}>
        <cylinderGeometry args={[0.26, 0.26, 0.16, 18]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>
      {/* Dial Face with STOP Sector */}
      <mesh position={[0.085, 1.15, 0]} rotation={[0, Math.PI / 2, 0]}>
        <circleGeometry args={[0.22, 18]} />
        <meshStandardMaterial color="#FEF3C7" />
      </mesh>
      {/* Animated Brass Throttle Lever */}
      <group position={[0, 1.15, 0]} rotation={[leverRot, 0, 0]}>
        <mesh position={[0.11, 0.26, 0]}>
          <cylinderGeometry args={[0.022, 0.022, 0.52, 8]} />
          <meshStandardMaterial color="#CBD5E1" metalness={0.7} />
        </mesh>
        <mesh position={[0.11, 0.52, 0]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.045, 0.045, 0.18, 10]} />
          <meshStandardMaterial color="#DC2626" roughness={0.45} />
        </mesh>
      </group>
    </group>
  );
};

export const CockpitInterior3D: React.FC<{
  shotStartFrame: number;
  shotEndFrame: number;
}> = ({ shotStartFrame, shotEndFrame }) => {
  const frame = useCurrentFrame();
  const glassTex = useMemo(() => getScratchedGlassTexture(), []);
  const u = Math.max(
    0,
    Math.min(1, (frame - shotStartFrame) / Math.max(1, shotEndFrame - shotStartFrame))
  );
  const yank = u > 0.62 ? Math.min(1, (u - 0.62) / 0.22) : 0;
  const stickRoll = -yank * 0.45;
  const propAngle = frame * 2.3;

  return (
    <group>
      {/* Solid Enclosed Cockpit Floor Pan & Lower Hull Belly (prevents boot clipping or see-through) */}
      <mesh position={[0, 0.02, 0.25]}>
        <boxGeometry args={[1.92, 0.16, 2.75]} />
        <meshStandardMaterial color="#1E293B" roughness={0.75} metalness={0.3} />
      </mesh>
      <mesh position={[0, 0.28, -1.05]}>
        <boxGeometry args={[1.85, 0.55, 0.22]} />
        <meshStandardMaterial color="#0F172A" roughness={0.8} />
      </mesh>
      {/* Pilot Leather Seat Base & Backrest */}
      <mesh position={[-0.1, 0.18, 0.45]}>
        <boxGeometry args={[0.72, 0.18, 0.68]} />
        <meshStandardMaterial color="#451A03" roughness={0.85} />
      </mesh>
      <mesh position={[-0.1, 0.56, 0.78]}>
        <boxGeometry args={[0.72, 0.72, 0.14]} />
        <meshStandardMaterial color="#334155" roughness={0.8} />
      </mesh>
      {/* Cockpit Tub Side Rails & Enclosed Lower Side Walls */}
      {[-0.92, 0.92].map((sx, i) => (
        <group key={i}>
          <mesh position={[sx, 0.45, 0.2]}>
            <boxGeometry args={[0.14, 0.72, 2.5]} />
            <meshStandardMaterial color="#334155" roughness={0.65} metalness={0.35} />
          </mesh>
          <mesh position={[sx, 0.18, 0.2]}>
            <boxGeometry args={[0.12, 0.32, 2.6]} />
            <meshStandardMaterial color="#1E293B" roughness={0.75} />
          </mesh>
        </group>
      ))}
      {/* Instrument Dashboard Panel */}
      <mesh position={[0, 0.68, -0.75]} rotation={[-0.2, 0, 0]}>
        <boxGeometry args={[1.75, 0.56, 0.28]} />
        <meshStandardMaterial color="#1E293B" roughness={0.6} />
      </mesh>
      {/* Glowing Cockpit Gauges */}
      {[-0.45, 0, 0.45].map((gx, i) => (
        <mesh key={i} position={[gx, 0.72, -0.6]} rotation={[-0.2, 0, 0]}>
          <circleGeometry args={[0.12, 14]} />
          <meshBasicMaterial color={i === 1 ? "#FACC15" : "#4ADE80"} />
        </mesh>
      ))}
      {/* Control Stick */}
      <group position={[0.12, 0.2, -0.18]} rotation={[0, 0, stickRoll]}>
        <mesh position={[0, 0.28, 0]}>
          <cylinderGeometry args={[0.026, 0.032, 0.56, 8]} />
          <meshStandardMaterial color="#0F172A" />
        </mesh>
        <mesh position={[0, 0.56, 0]}>
          <sphereGeometry args={[0.06, 8, 8]} />
          <meshStandardMaterial color="#DC2626" />
        </mesh>
      </group>
      {/* Forward Engine Cowling & Spinning Propeller Blur */}
      <mesh position={[0, 0.35, -1.85]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.48, 0.66, 1.8, 14]} />
        <meshStandardMaterial color="#4D5D53" roughness={0.55} metalness={0.35} />
      </mesh>
      <group position={[0, 0.35, -2.8]} rotation={[0, 0, propAngle]}>
        <mesh>
          <boxGeometry args={[1.65, 0.08, 0.02]} />
          <meshStandardMaterial color="#0F172A" />
        </mesh>
        <mesh>
          <circleGeometry args={[0.85, 20]} />
          <meshBasicMaterial color="#F8FAFC" transparent opacity={0.18} side={THREE.DoubleSide} />
        </mesh>
      </group>
      {/* Metal Canopy Struts + Scratched Glass Windshield */}
      {[-0.78, 0.78].map((cx, i) => (
        <mesh key={i} position={[cx, 1.25, -0.45]} rotation={[0.45, 0, cx > 0 ? 0.2 : -0.2]}>
          <boxGeometry args={[0.06, 1.15, 0.06]} />
          <meshStandardMaterial color="#334155" metalness={0.5} />
        </mesh>
      ))}
      <mesh position={[0, 1.65, -0.15]}>
        <boxGeometry args={[1.38, 0.06, 0.06]} />
        <meshStandardMaterial color="#334155" metalness={0.5} />
      </mesh>
      <mesh position={[0, 1.25, -0.45]} rotation={[0.45, 0, 0]}>
        <planeGeometry args={[1.65, 1.12]} />
        <meshBasicMaterial
          map={glassTex}
          transparent
          opacity={0.75}
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>
    </group>
  );
};

export const HarborPierAndCrane3D: React.FC<{
  position: [number, number, number];
}> = ({ position }) => {
  return (
    <group position={position}>
      {/* Main Timber Wharf Deck */}
      <mesh position={[0, 0.65, 0]}>
        <boxGeometry args={[5.5, 0.24, 16]} />
        <meshStandardMaterial color="#78350F" roughness={0.88} />
      </mesh>
      <mesh position={[0, 0.65, 0]} scale={[1.02, 1.12, 1.01]}>
        <boxGeometry args={[5.5, 0.24, 16]} />
        <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
      </mesh>
      {/* Timber Pilings into Turquoise Harbor */}
      {[-6.5, -3.5, -0.5, 2.5, 5.5].map((pz, i) => (
        <group key={i}>
          {[-2.4, 2.4].map((px, j) => (
            <mesh key={j} position={[px, -0.15, pz]}>
              <cylinderGeometry args={[0.16, 0.18, 1.85, 8]} />
              <meshStandardMaterial color="#451A03" roughness={0.92} />
            </mesh>
          ))}
        </group>
      ))}
      {/* Mooring Bollards & Cargo Crates */}
      {[-4.5, 0.5, 4.5].map((bz, i) => (
        <mesh key={i} position={[-2.25, 0.95, bz]}>
          <cylinderGeometry args={[0.12, 0.15, 0.42, 10]} />
          <meshStandardMaterial color="#1E293B" metalness={0.5} />
        </mesh>
      ))}
      <mesh position={[1.4, 1.15, -3.2]}>
        <boxGeometry args={[0.9, 0.75, 0.9]} />
        <meshStandardMaterial color="#B45309" roughness={0.85} />
      </mesh>
      <mesh position={[1.6, 1.05, -2.0]}>
        <boxGeometry args={[0.7, 0.55, 0.7]} />
        <meshStandardMaterial color="#92400E" roughness={0.85} />
      </mesh>
      {/* Towering Steel Harbor Crane */}
      <group position={[1.8, 0.77, -6.5]}>
        <mesh position={[0, 2.2, 0]}>
          <boxGeometry args={[0.75, 4.4, 0.75]} />
          <meshStandardMaterial color="#DC2626" roughness={0.6} />
        </mesh>
        <mesh position={[0, 2.2, 0]} scale={[1.08, 1.02, 1.08]}>
          <boxGeometry args={[0.75, 4.4, 0.75]} />
          <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
        </mesh>
        {/* Crane Boom Arm anchored at tower top [0, 4.3, 0] */}
        <group position={[0, 4.3, 0]} rotation={[0.14, 0.22, 0.78]}>
          <mesh position={[0, 1.9, 0]}>
            <boxGeometry args={[0.32, 3.8, 0.32]} />
            <meshStandardMaterial color="#B91C1C" roughness={0.6} />
          </mesh>
          {/* Connected Cable & Golden Hook attached directly to Boom Tip [0, 3.7, 0] */}
          <group position={[0, 3.7, 0]} rotation={[-0.14, -0.22, -0.78]}>
            <mesh position={[0, 0, 0]}>
              <boxGeometry args={[0.26, 0.26, 0.26]} />
              <meshStandardMaterial color="#1E293B" />
            </mesh>
            <mesh position={[0, -0.85, 0]}>
              <cylinderGeometry args={[0.025, 0.025, 1.7, 6]} />
              <meshStandardMaterial color="#1E293B" />
            </mesh>
            <mesh position={[0, -1.72, 0]}>
              <boxGeometry args={[0.2, 0.22, 0.2]} />
              <meshStandardMaterial color="#FACC15" metalness={0.5} />
            </mesh>
          </group>
        </group>
      </group>
    </group>
  );
};
