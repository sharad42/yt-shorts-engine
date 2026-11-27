import React, { useMemo } from "react";
import { useCurrentFrame } from "remotion";
import * as THREE from "three";
import { FxSpec, SceneShot } from "../types/scene";

const OUTLINE = "#090D16";
import {
  ArrowRack3D,
  ArrowVolley3D,
  Boat3D,
  Campfire3D,
  CanopyPalmFrond3D,
  CockpitInterior3D,
  DeckGun3D,
  EnemyCruiser3D,
  EngineTelegraph3D,
  FallingLeaves3D,
  FireEmbers3D,
  FogLayers3D,
  HarborPierAndCrane3D,
  MapTable3D,
  MinesweeperShip3D,
  PalmTree3D,
  ScoutPlane3D,
  ShipBridgeChartTable3D,
  ShipWheel3D,
  SignalFlares3D,
  SkyDome3D,
  Tent3D,
  WarDrum3D,
  WaterPlane3D,
} from "./Props3D";

interface Environments3DProps {
  shot: SceneShot;
}

const FLEET_20_BOATS: Array<{ x: number; z: number; yaw: number }> = [
  // Front hero vanguard
  { x: 0.0, z: 1.5, yaw: 0.15 },
  { x: -3.2, z: -0.8, yaw: 0.12 },
  { x: 3.4, z: -1.4, yaw: 0.18 },
  { x: -6.2, z: -3.4, yaw: 0.1 },
  { x: 0.4, z: -4.2, yaw: 0.15 },
  { x: 6.4, z: -4.0, yaw: 0.2 },
  // Mid formation
  { x: -9.0, z: -6.5, yaw: 0.14 },
  { x: -3.6, z: -7.2, yaw: 0.16 },
  { x: 2.8, z: -7.8, yaw: 0.13 },
  { x: 8.8, z: -7.0, yaw: 0.19 },
  { x: -6.5, z: -10.5, yaw: 0.15 },
  { x: -0.2, z: -11.2, yaw: 0.14 },
  { x: 6.0, z: -11.0, yaw: 0.17 },
  { x: -11.5, z: -13.5, yaw: 0.12 },
  { x: -4.0, z: -14.8, yaw: 0.16 },
  // Rear mist fleet
  { x: 3.5, z: -15.2, yaw: 0.15 },
  { x: 10.5, z: -14.2, yaw: 0.18 },
  { x: -7.5, z: -18.5, yaw: 0.14 },
  { x: 0.0, z: -19.2, yaw: 0.15 },
  { x: 7.2, z: -18.8, yaw: 0.16 },
];

export const Environments3D: React.FC<Environments3DProps> = ({ shot }) => {
  const frame = useCurrentFrame();
  const { environment, lighting } = shot;
  const fxList: FxSpec[] = shot.fx ?? [];

  const hasFx = (t: FxSpec["type"]) => fxList.find((f) => f.type === t);
  const arrowVolleyFx = hasFx("arrow_volley");
  const fogFx = hasFx("floating_fog");
  const embersFx = hasFx("fire_embers");
  const impaledFx = hasFx("impaled_arrows");
  const flaresFx = hasFx("signal_flares");
  const leavesFx = hasFx("falling_leaves");
  const searchlightsFx = hasFx("searchlights");
  const sprayFx = hasFx("ocean_spray");

  const sunriseP = lighting.sunriseProgress ?? 0;

  const fortressWallBricks = useMemo(() => {
    const arr: Array<{ x: number; y: number; z: number }> = [];
    for (let r = 0; r < 6; r++) {
      for (let c = -7; c <= 7; c++) {
        arr.push({
          x: c * 1.18 + (r % 2) * 0.55,
          y: -2.2 + r * 0.58,
          z: -2.6,
        });
      }
    }
    return arr;
  }, []);

  const shotProgress = Math.max(
    0,
    Math.min(1, (frame - shot.startFrame) / Math.max(1, shot.endFrame - shot.startFrame))
  );

  return (
    <>
      <fogExp2 attach="fog" args={[lighting.fogColor, lighting.fogDensity]} />

      <SkyDome3D
        skyTop={lighting.skyTop}
        skyBottom={lighting.skyBottom}
        moonVisible={lighting.moonVisible}
        sunriseProgress={sunriseP}
      />

      {/* Base Key + Rim + Fill Lighting tuned per time-of-day */}
      <ambientLight
        intensity={sunriseP > 0.3 ? 1.15 : 0.85}
        color={sunriseP > 0.3 ? "#FDE68A" : "#94A3B8"}
      />
      <directionalLight
        position={sunriseP > 0.3 ? [6, 12, 8] : [-5, 14, 10]}
        intensity={sunriseP > 0.3 ? 1.75 : 1.35}
        color={sunriseP > 0.3 ? "#FDBA74" : "#BAE6FD"}
      />
      {/* Subtle rim light from behind to separate silhouettes from dark fog */}
      <directionalLight position={[0, 7, -12]} intensity={0.8} color="#60A5FA" />

      {/* 1. FORTRESS BATTLEMENTS (Hook & Ramparts) */}
      {environment === "fortress_battlements" && (
        <group>
          {/* Rampart Stone Deck */}
          <mesh position={[0, -0.2, 0.5]}>
            <boxGeometry args={[18, 0.4, 7]} />
            <meshStandardMaterial color="#334155" roughness={0.9} />
          </mesh>
          {/* Stone Wall Drop & Battlement Crenellations */}
          {fortressWallBricks.map((b, i) => (
            <mesh key={i} position={[b.x, b.y, b.z]}>
              <boxGeometry args={[1.1, 0.52, 0.9]} />
              <meshStandardMaterial color="#475569" roughness={0.9} />
            </mesh>
          ))}
          {[-6, -3.5, -1, 1.5, 4, 6.5].map((cx, i) => (
            <mesh key={i} position={[cx, 1.45, -2.6]}>
              <boxGeometry args={[1.35, 0.9, 0.95]} />
              <meshStandardMaterial color="#475569" roughness={0.88} />
            </mesh>
          ))}
          {/* Empty Arrow Racks on Rampart */}
          <ArrowRack3D position={[-1.4, 0, -0.5]} rotationY={0.45} filled={false} />
          <ArrowRack3D position={[1.4, 0, -0.5]} rotationY={-0.45} filled={false} />
          {/* Warm Braziers */}
          <Campfire3D position={[-2.3, 0.1, -1.5]} scale={0.75} seed="fort-1" />
          <Campfire3D position={[2.3, 0.1, -1.5]} scale={0.75} seed="fort-2" />
          {/* Dark River & Distant Enemy Campfire Glows */}
          <WaterPlane3D y={-2.8} color="#09152B" waveAmp={0.1} />
          {[-10, -5, 0, 5, 10].map((fx, i) => (
            <Campfire3D key={i} position={[fx, -2.4, -22 - (i % 2) * 3]} scale={1.1} seed={`dist-${i}`} />
          ))}
        </group>
      )}

      {/* 2. ENEMY CAMP SHORE */}
      {environment === "enemy_camp_shore" && (
        <group>
          {/* Earthen Camp Ground */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, -6]}>
            <planeGeometry args={[90, 36]} />
            <meshStandardMaterial color="#292524" roughness={0.95} />
          </mesh>
          {/* River Edge in Foreground/Side */}
          <WaterPlane3D y={-0.25} color="#09152B" waveAmp={0.12} />
          {/* Enemy Command Tents */}
          <Tent3D position={[-4.8, 0, -6.5]} rotationY={0.4} scale={1.25} color="#7F1D1D" lit />
          <Tent3D position={[5.2, 0, -7.2]} rotationY={-0.35} scale={1.15} color="#991B1B" lit />
          <Tent3D position={[-9.5, 0, -11]} rotationY={0.2} scale={1.4} color="#7F1D1D" lit />
          <Tent3D position={[9.2, 0, -11.5]} rotationY={-0.2} scale={1.35} color="#7F1D1D" lit />
          <Tent3D position={[0.2, 0, -13]} rotationY={0} scale={1.6} color="#991B1B" lit />
          {/* Campfires */}
          <Campfire3D position={[-2.6, 0, -3.4]} scale={0.95} seed="ec-1" />
          <Campfire3D position={[2.8, 0, -3.2]} scale={0.95} seed="ec-2" />
          <Campfire3D position={[0, 0, -9.2]} scale={1.15} seed="ec-3" />
          {/* Arrow Racks */}
          <ArrowRack3D
            position={[-1.45, 0, -0.7]}
            rotationY={0.35}
            filled={shot.id !== "shot-11-rival-disbelief"}
          />
          <ArrowRack3D
            position={[1.45, 0, -0.7]}
            rotationY={-0.35}
            filled={shot.id !== "shot-11-rival-disbelief"}
          />
        </group>
      )}

      {/* 3. WAR ROOM TENT */}
      {environment === "war_room_tent" && (
        <group>
          {/* Plank Floor */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[20, 20]} />
            <meshStandardMaterial color="#3F2414" roughness={0.85} />
          </mesh>
          {/* Tent Canvas Walls */}
          <mesh position={[0, 3.5, -5.5]}>
            <planeGeometry args={[18, 8]} />
            <meshStandardMaterial color="#450A0A" roughness={0.9} />
          </mesh>
          <mesh position={[-6.5, 3.5, 0]} rotation={[0, Math.PI / 2, 0]}>
            <planeGeometry args={[16, 8]} />
            <meshStandardMaterial color="#3B0A0A" roughness={0.9} />
          </mesh>
          <mesh position={[6.5, 3.5, 0]} rotation={[0, -Math.PI / 2, 0]}>
            <planeGeometry args={[16, 8]} />
            <meshStandardMaterial color="#3B0A0A" roughness={0.9} />
          </mesh>
          {/* Hanging Gold & Blue Banners */}
          {[-2.5, 2.5].map((bx, i) => (
            <mesh key={i} position={[bx, 3.6, -5.2]}>
              <boxGeometry args={[1.1, 3.4, 0.08]} />
              <meshStandardMaterial color="#1D4ED8" roughness={0.75} />
            </mesh>
          ))}
          {/* Central Tactical Map Table */}
          <MapTable3D position={[0, 0, 0.2]} />
          {/* Warm Table Oil Lamps / Lanterns */}
          <pointLight position={[0, 2.6, 0.5]} color="#FBBF24" intensity={22} distance={14} decay={1.5} />
          <Campfire3D position={[-3.2, 0, -2.8]} scale={0.7} seed="wr-1" />
          <Campfire3D position={[3.2, 0, -2.8]} scale={0.7} seed="wr-2" />
        </group>
      )}

      {/* 4. RIVER FOG FLEET (20 Wooden Boats Packed with 1,000 Straw Dummies) */}
      {environment === "river_fog_fleet" && (
        <group>
          <WaterPlane3D y={0} color="#091933" waveAmp={0.18} />
          {FLEET_20_BOATS.map((b, idx) => (
            <Boat3D
              key={idx}
              position={[b.x, 0, b.z + shotProgress * 1.4]}
              rotationY={idx === 0 ? 0 : b.yaw}
              scale={0.92}
              seed={`fleet-${idx}`}
              dummyCount={idx === 0 ? 0 : 14}
              impaledArrowsPerDummy={impaledFx ? 4 : 0}
              lanternOn
            />
          ))}
          <FogLayers3D color={lighting.fogColor} intensity={fogFx?.intensity ?? 1.25} />
        </group>
      )}

      {/* 5. BOAT DECK CLOSEUP (War Drums Pounding in Fog) */}
      {environment === "boat_deck_closeup" && (
        <group>
          <WaterPlane3D y={-0.35} color="#091933" waveAmp={0.2} />
          {/* Hero Foreground Deck */}
          <group
            position={[0, Math.sin(frame * 0.08) * 0.08, 0]}
            rotation={[Math.cos(frame * 0.06) * 0.02, 0, Math.sin(frame * 0.07) * 0.025]}
          >
            <mesh position={[0, -0.05, 0]}>
              <boxGeometry args={[5.4, 0.2, 9.5]} />
              <meshStandardMaterial color="#78350F" roughness={0.85} />
            </mesh>
            {[-2.6, 2.6].map((gx, i) => (
              <mesh key={i} position={[gx, 0.25, 0]}>
                <boxGeometry args={[0.22, 0.55, 9.6]} />
                <meshStandardMaterial color="#451A03" roughness={0.88} />
              </mesh>
            ))}
            {/* 3 Giant Red & Gold War Drums */}
            <WarDrum3D position={[-1.4, 0.05, 1.4]} scale={0.95} beating seed="wd-1" />
            <WarDrum3D position={[0.0, 0.05, 1.9]} scale={1.08} beating seed="wd-2" />
            <WarDrum3D position={[1.45, 0.05, 1.35]} scale={0.95} beating seed="wd-3" />

            {/* Straw Dummies packed behind on deck */}
            {[-1.5, -0.75, 0.75, 1.5].map((dx, i) => (
              <group key={i} position={[dx, 0.05, -2.5]}>
                <mesh position={[0, 0.55, 0]}>
                  <cylinderGeometry args={[0.2, 0.25, 0.9, 8]} />
                  <meshStandardMaterial color="#CA8A04" roughness={0.9} />
                </mesh>
                <mesh position={[0, 1.15, 0]}>
                  <sphereGeometry args={[0.22, 10, 8]} />
                  <meshStandardMaterial color="#EAB308" roughness={0.9} />
                </mesh>
              </group>
            ))}
          </group>
          {/* Escort Boats in Fog */}
          <Boat3D position={[-5.8, -0.25, -8.0]} rotationY={0.18} scale={0.9} seed="esc-1" dummyCount={10} />
          <Boat3D position={[5.8, -0.25, -9.5]} rotationY={-0.12} scale={0.9} seed="esc-2" dummyCount={10} />
          <FogLayers3D color={lighting.fogColor} intensity={1.1} />
        </group>
      )}

      {/* 6. ARROW STORM VOLLEY (River Battle + Impaling Dummies) */}
      {environment === "arrow_storm_volley" && (
        <group>
          <WaterPlane3D y={0} color="#08152C" waveAmp={0.2} />
          {/* Boat Fleet Under Fire (Lead Boat keeps clear center for Hero Straw Dummies) */}
          {FLEET_20_BOATS.slice(0, 12).map((b, idx) => (
            <Boat3D
              key={idx}
              position={[b.x * 0.85, 0, b.z + 1.0]}
              rotationY={idx === 0 ? 0 : b.yaw}
              scale={0.95}
              seed={`storm-${idx}`}
              dummyCount={idx === 0 ? 0 : 12}
              impaledArrowsPerDummy={
                impaledFx
                  ? Math.max(1, Math.round((impaledFx.count ?? 5) * Math.min(1, 0.3 + shotProgress * 0.7)))
                  : 2
              }
              lanternOn
            />
          ))}
          {/* Distant Enemy Campfires on Right/Back Shore */}
          <Campfire3D position={[9, 0.6, -15]} scale={1.4} seed="st-f1" />
          <Campfire3D position={[12, 0.6, -12]} scale={1.3} seed="st-f2" />
          <Campfire3D position={[6, 0.6, -17]} scale={1.3} seed="st-f3" />
          <FogLayers3D color={lighting.fogColor} intensity={0.95} />
        </group>
      )}

      {/* 7. SUNRISE RIVER RETURN (Clearing Mist & Arrow-Bristling Boats) */}
      {environment === "sunrise_river_return" && (
        <group>
          <WaterPlane3D y={0} color="#1D4ED8" emissive="#0F2942" waveAmp={0.15} />
          {FLEET_20_BOATS.map((b, idx) => (
            <Boat3D
              key={idx}
              position={[b.x, 0, b.z - shotProgress * 1.2]}
              rotationY={idx === 0 ? 0 : b.yaw + Math.PI}
              scale={0.94}
              seed={`sun-${idx}`}
              dummyCount={idx === 0 ? 0 : 14}
              impaledArrowsPerDummy={6}
              lanternOn={false}
            />
          ))}
          {fogFx && <FogLayers3D color={lighting.fogColor} intensity={fogFx.intensity ?? 0.35} />}
        </group>
      )}

      {/* 8. REUSABLE FUTURE BACKDROPS */}
      {environment === "stone_fortress_wall" && (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[60, 60]} />
            <meshStandardMaterial color="#1E293B" roughness={0.9} />
          </mesh>
          {fortressWallBricks.map((b, i) => (
            <mesh key={i} position={[b.x, b.y + 2.5, b.z - 2]}>
              <boxGeometry args={[1.1, 0.52, 0.9]} />
              <meshStandardMaterial color="#475569" roughness={0.9} />
            </mesh>
          ))}
          <Campfire3D position={[-3.5, 0, -2]} scale={0.9} seed="sfw-1" />
          <Campfire3D position={[3.5, 0, -2]} scale={0.9} seed="sfw-2" />
        </group>
      )}

      {environment === "finance_hills" && (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[80, 80]} />
            <meshStandardMaterial color="#84CC16" roughness={0.9} />
          </mesh>
          <mesh position={[-5, -0.5, -8]} scale={[1.5, 0.9, 1.2]}>
            <sphereGeometry args={[4.5, 18, 14]} />
            <meshStandardMaterial color="#65A30D" roughness={0.9} />
          </mesh>
          <mesh position={[5.5, -0.4, -10]} scale={[1.7, 1.0, 1.3]}>
            <sphereGeometry args={[5.0, 18, 14]} />
            <meshStandardMaterial color="#4D7C0F" roughness={0.9} />
          </mesh>
        </group>
      )}

      {/* ====================================================================
       * 9. JAVA SEA TRAPPED (Shot 1: 0.3s Palm Teaser Hook + Bright Nocturnal)
       * ==================================================================== */}
      {environment === "java_sea_trapped" && (
        <group>
          {frame < shot.startFrame + 9 ? (
            /* Punchy 0.3s (frames 0..8) Visual Teaser Flash of Palm-Covered Warship */
            <group>
              <WaterPlane3D
                y={0}
                color="#0E7490"
                emissive="#083344"
                waveAmp={0.2}
                roughness={0.22}
                metalness={0.45}
                moonReflection
              />
              <MinesweeperShip3D
                position={[0, 0, -0.2]}
                rotationY={0.48}
                scale={1.04}
                seed="teaser-hero"
                camouflageLevel={1.0}
                hullPainted
                wakeIntensity={1.0}
                bobAmp={0.25}
              />
              <ambientLight intensity={1.15} color="#FDE68A" />
              <pointLight position={[-3.5, 4.8, 4.5]} color="#FDE047" intensity={26} distance={20} />
              <pointLight position={[3.0, 4.2, -3.5]} color="#38BDF8" intensity={16} distance={18} />
            </group>
          ) : (
            /* Main Shot 1: High-Contrast Brightened Nocturnal Java Sea Minesweeper */
            <group>
              <WaterPlane3D
                y={0}
                color="#0E305E"
                emissive="#091E3C"
                waveAmp={0.22}
                roughness={0.22}
                metalness={0.48}
                moonReflection
              />
              <MinesweeperShip3D
                position={[0, 0, -1.2]}
                rotationY={0.42}
                scale={0.95}
                seed="java-hero"
                camouflageLevel={0}
                wakeIntensity={0.35}
                bobAmp={1.15}
                steelBright
              />
              {/* Distant Encircling Japanese Patrol Cruisers with Boosted Searchlights */}
              <EnemyCruiser3D
                position={[-11.5, 0, -21]}
                rotationY={1.1}
                scale={0.82}
                searchlightPhase={0.4}
                searchlightBright
              />
              <EnemyCruiser3D
                position={[12.5, 0, -19]}
                rotationY={-1.15}
                scale={0.86}
                searchlightPhase={2.4}
                searchlightBright
              />
              <EnemyCruiser3D
                position={[-1.5, 0, -27]}
                rotationY={0.15}
                scale={0.78}
                searchlightPhase={4.1}
                searchlightBright
              />
              {/* Sweeping Searchlight Cone Highlighting the Dutch Hull */}
              <group position={[8.5, 3.6, -12]} rotation={[0.24, -0.55 + Math.sin(frame * 0.05) * 0.28, 0]}>
                <mesh position={[0, 0, 8.2]} rotation={[-Math.PI / 2, 0, 0]}>
                  <coneGeometry args={[2.3, 16.5, 16, 1, true]} />
                  <meshBasicMaterial
                    color="#FEF9C3"
                    transparent
                    opacity={0.22}
                    side={THREE.DoubleSide}
                    depthWrite={false}
                  />
                </mesh>
              </group>
              {/* Atmospheric Mist Separation Layer Behind Hero Ship */}
              <FogLayers3D color="#60A5FA" intensity={0.72} />
              {/* Strong Rim & Specular Moonlight on Hull & Waves */}
              <pointLight position={[0, 4.5, 3.8]} color="#E0F2FE" intensity={18} distance={18} />
              <pointLight position={[-4.5, 5.2, -3.5]} color="#BAE6FD" intensity={16} distance={20} />
              <pointLight position={[0, 6.0, -14]} color="#EF4444" intensity={12} distance={28} />
            </group>
          )}
        </group>
      )}

      {/* ====================================================================
       * 10. ENEMY PATROL STRAIT (Shot 2: Cruisers, Searchlights & Planes)
       * ==================================================================== */}
      {environment === "enemy_patrol_strait" && (
        <group>
          <WaterPlane3D y={0} color="#08162C" emissive="#050E1E" waveAmp={0.24} />
          {/* Towering Japanese Cruisers Ahead */}
          <EnemyCruiser3D position={[-3.2, 0, -13]} rotationY={0.62} scale={1.05} searchlightPhase={0.2} />
          <EnemyCruiser3D position={[4.2, 0, -16]} rotationY={-0.68} scale={1.12} searchlightPhase={2.2} />
          {/* Twin Fighter/Scout Planes Dipping Overhead (fully inside portrait frame) */}
          <ScoutPlane3D
            position={[-4.5 + shotProgress * 9.5, 4.1 - Math.sin(shotProgress * Math.PI) * 1.1, -6.2 + shotProgress * 2.2]}
            rotation={[0.16, 1.05, -0.38]}
            scale={0.72}
            bodyColor="#52525B"
          />
          <ScoutPlane3D
            position={[-6.4 + shotProgress * 9.8, 4.8 - Math.sin(shotProgress * Math.PI) * 0.9, -7.8 + shotProgress * 2.0]}
            rotation={[0.14, 1.02, -0.32]}
            scale={0.68}
            bodyColor="#3F3F46"
          />
          {/* Subtle Distant Mist Layer */}
          <FogLayers3D color="#475569" intensity={0.42} />
          <pointLight position={[0, 4.5, -9]} color="#FDE047" intensity={10} distance={26} />
          <pointLight position={[-2, 5.5, -4]} color="#BAE6FD" intensity={8} distance={18} />
        </group>
      )}

      {/* ====================================================================
       * 11. MINESWEEPER AFT DECK (Shot 3: 45 Sailors & Undersized Gun)
       * ==================================================================== */}
      {environment === "minesweeper_aft_deck" && (
        <group
          position={[0, Math.sin(frame * 0.08) * 0.07, 0]}
          rotation={[Math.cos(frame * 0.06) * 0.02, 0, Math.sin(frame * 0.07) * 0.028]}
        >
          <WaterPlane3D y={-0.75} color="#0A1D38" waveAmp={0.18} />
          {/* Cramped Steel Aft Deck */}
          <mesh position={[0, -0.1, -1.2]}>
            <boxGeometry args={[4.4, 0.24, 10.5]} />
            <meshStandardMaterial color="#475569" roughness={0.82} metalness={0.25} />
          </mesh>
          {/* Steel Gunwales & Railings */}
          {[-2.15, 2.15].map((rx, i) => (
            <group key={i} position={[rx, 0.42, -1.2]}>
              <mesh>
                <boxGeometry args={[0.12, 0.85, 10.5]} />
                <meshStandardMaterial color="#334155" roughness={0.8} />
              </mesh>
              <mesh position={[0, 0.56, 0]}>
                <boxGeometry args={[0.08, 0.08, 10.5]} />
                <meshStandardMaterial color="#94A3B8" roughness={0.5} />
              </mesh>
            </group>
          ))}
          {/* Forward Bulwark & Smokestack Silhouette in Background */}
          <mesh position={[0, 1.25, -5.8]}>
            <boxGeometry args={[4.2, 2.4, 1.4]} />
            <meshStandardMaterial color="#334155" roughness={0.78} />
          </mesh>
          <mesh position={[0, 2.95, -5.8]}>
            <cylinderGeometry args={[0.55, 0.65, 1.5, 12]} />
            <meshStandardMaterial color="#1E293B" roughness={0.75} />
          </mesh>
          {/* Orange/White Life Ring on Side Rail */}
          <mesh position={[-2.05, 0.62, 1.6]} rotation={[0, Math.PI / 2, 0]}>
            <torusGeometry args={[0.25, 0.07, 8, 16]} />
            <meshStandardMaterial color="#EA580C" roughness={0.6} />
          </mesh>
          {/* Lone Undersized Deck Gun */}
          <DeckGun3D position={[0, 0.02, 0.85]} rotationY={0.15} scale={0.92} aimPitch={-0.42} />
          <pointLight position={[0, 2.8, 2.5]} color="#E2E8F0" intensity={9} distance={14} />
        </group>
      )}

      {/* ====================================================================
       * 12. SHIP BRIDGE INTERIOR (Shot 4: Map Table & Island Outside Porthole)
       * ==================================================================== */}
      {environment === "ship_bridge_interior" && (
        <group>
          {/* Wooden Bridge Floor */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[12, 12]} />
            <meshStandardMaterial color="#451A03" roughness={0.88} />
          </mesh>
          {/* Mahogany Bulkhead Walls Framing Wide Bridge Window */}
          <mesh position={[0, 0.6, -2.4]}>
            <boxGeometry args={[9, 1.2, 0.28]} />
            <meshStandardMaterial color="#5C2D16" roughness={0.82} />
          </mesh>
          <mesh position={[0, 3.6, -2.4]}>
            <boxGeometry args={[9, 1.5, 0.28]} />
            <meshStandardMaterial color="#451A03" roughness={0.85} />
          </mesh>
          {[-2.8, 2.8].map((wx, i) => (
            <mesh key={i} position={[wx, 2.1, -2.4]}>
              <boxGeometry args={[2.2, 2.4, 0.28]} />
              <meshStandardMaterial color="#5C2D16" roughness={0.82} />
            </mesh>
          ))}
          {/* Side Wooden Walls */}
          <mesh position={[-4.2, 2.2, 0]} rotation={[0, Math.PI / 2, 0]}>
            <planeGeometry args={[10, 5]} />
            <meshStandardMaterial color="#3F2414" roughness={0.9} />
          </mesh>
          <mesh position={[4.2, 2.2, 0]} rotation={[0, -Math.PI / 2, 0]}>
            <planeGeometry args={[10, 5]} />
            <meshStandardMaterial color="#3F2414" roughness={0.9} />
          </mesh>
          {/* Brass Window Mullions */}
          <mesh position={[0, 2.05, -2.26]}>
            <boxGeometry args={[0.1, 1.75, 0.08]} />
            <meshStandardMaterial color="#D97706" metalness={0.5} />
          </mesh>
          {/* Lush Tropical Island Looming Outside the Bridge Porthole */}
          <WaterPlane3D y={-0.65} color="#0B2447" waveAmp={0.12} />
          <group position={[0.6, -0.4, -7.8]}>
            <mesh position={[0, 0.9, 0]} scale={[2.4, 1.4, 1.6]}>
              <dodecahedronGeometry args={[1.6, 1]} />
              <meshStandardMaterial color="#15803D" roughness={0.9} />
            </mesh>
            <PalmTree3D position={[-1.4, 1.3, 0.2]} scale={0.95} seed="br-p1" lean={-0.16} />
            <PalmTree3D position={[0.3, 1.6, -0.3]} scale={1.15} seed="br-p2" lean={0.1} />
            <PalmTree3D position={[1.7, 1.1, 0.4]} scale={0.9} seed="br-p3" lean={0.22} />
          </group>
          {/* Bridge Nautical Chart Table, Compass & Wooden Helm Wheel */}
          <ShipBridgeChartTable3D position={[0, 0, 0.95]} />
          <ShipWheel3D position={[-0.92, 0, -0.42]} rotationY={0.45} />
          {/* Warm Brass Overhead Cabin Lamp */}
          <pointLight position={[0, 2.75, 1.1]} color="#FBBF24" intensity={18} distance={10} decay={1.5} />
          <pointLight position={[0.6, 3.2, -5.5]} color="#4ADE80" intensity={10} distance={14} />
        </group>
      )}

      {/* ====================================================================
       * 13. JUNGLE COVE MIDNIGHT (Shot 5: Anchoring & Grabbing Axes)
       * ==================================================================== */}
      {environment === "jungle_cove_midnight" && (
        <group>
          <WaterPlane3D y={0} color="#071936" emissive="#051126" waveAmp={0.14} />
          {/* Shallow Sandy Cove Shoal & Jungle Terrain on Right/Back */}
          <mesh position={[2.8, 0.04, -1.2]} rotation={[-Math.PI / 2, 0, 0]}>
            <circleGeometry args={[6.2, 24]} />
            <meshStandardMaterial color="#A16207" roughness={0.95} />
          </mesh>
          <mesh position={[3.8, 0.7, -5.5]} scale={[2.2, 1.2, 1.6]}>
            <dodecahedronGeometry args={[2.5, 1]} />
            <meshStandardMaterial color="#14532D" roughness={0.92} />
          </mesh>
          {/* Anchored Dutch Minesweeper Bow with Plunging Anchor */}
          <MinesweeperShip3D
            position={[-3.7, 0, -3.6]}
            rotationY={0.48}
            scale={0.86}
            seed="cove-ship"
            camouflageLevel={0}
            anchorDropped
            bobAmp={0.55}
          />
          {/* Dense Jungle Palm Trees Ringing the Cove */}
          <PalmTree3D position={[1.28, 0.08, -0.45]} scale={1.15} seed="cv-1" lean={-0.14} />
          <PalmTree3D position={[2.35, 0.12, -2.6]} scale={1.25} seed="cv-2" lean={0.12} />
          <PalmTree3D position={[0.45, 0.08, -3.5]} scale={1.1} seed="cv-3" lean={-0.18} />
          <PalmTree3D position={[3.2, 0.25, -4.4]} scale={1.3} seed="cv-4" lean={0.16} />
          <PalmTree3D position={[-1.4, 0.06, -5.6]} scale={1.15} seed="cv-5" lean={-0.1} />
          {/* Hanging Jungle Vines */}
          {[-0.2, 0.9, 2.0].map((vx, i) => (
            <mesh key={i} position={[vx, 2.8, -2.4 + i * 0.4]} rotation={[0, 0, Math.sin(frame * 0.07 + i) * 0.06]}>
              <cylinderGeometry args={[0.025, 0.025, 2.8, 6]} />
              <meshStandardMaterial color="#15803D" roughness={0.9} />
            </mesh>
          ))}
          <pointLight position={[0.6, 2.8, 2.0]} color="#93C5FD" intensity={10} distance={15} />
          <pointLight position={[-1.2, 1.8, 0.6]} color="#FBBF24" intensity={6} distance={8} />
        </group>
      )}

      {/* ====================================================================
       * 14. CAMOUFLAGE DECK MONTAGE (Shot 6: Shielded Lanterns & Foliage)
       * ==================================================================== */}
      {environment === "camouflage_deck_montage" && (
        <group>
          <WaterPlane3D y={-0.3} color="#06142A" waveAmp={0.14} />
          {/* Foreground Pier / Shore Apron on Left leading onto Gangplank */}
          <mesh position={[-2.2, 0.18, 1.6]}>
            <boxGeometry args={[3.4, 0.45, 4.2]} />
            <meshStandardMaterial color="#78350F" roughness={0.9} />
          </mesh>
          {/* Wooden Gangplank angled up onto Ship Deck */}
          <mesh position={[-0.75, 0.56, 0.45]} rotation={[0.05, 0.25, 0.22]}>
            <boxGeometry args={[2.5, 0.09, 0.95]} />
            <meshStandardMaterial color="#92400E" roughness={0.85} />
          </mesh>
          {/* Minesweeper Filling with Growing Camouflage Piles */}
          <MinesweeperShip3D
            position={[1.3, -0.25, -1.6]}
            rotationY={0.18}
            scale={0.92}
            seed="montage-ship"
            camouflageLevel={0.62 + shotProgress * 0.38}
            bobAmp={0.45}
          />
          {/* Cut Palm Trunks & Branch Mounds Piled on Shore/Deck */}
          <PalmTree3D position={[-2.6, 0.4, 0.2]} scale={1.0} seed="mg-p1" lean={0.15} />
          <mesh position={[-1.9, 0.48, 2.2]} rotation={[0, 0.4, Math.PI / 2]}>
            <cylinderGeometry args={[0.14, 0.16, 1.8, 8]} />
            <meshStandardMaterial color="#78350F" roughness={0.9} />
          </mesh>
          {/* Warm Shielded Work Lantern Lights */}
          <pointLight position={[-1.0, 2.2, 1.6]} color="#FBBF24" intensity={15} distance={10} decay={1.6} />
          <pointLight position={[1.1, 2.6, -0.5]} color="#F59E0B" intensity={14} distance={12} decay={1.6} />
        </group>
      )}

      {/* ====================================================================
       * 15. HULL PAINTING CLOSEUP (Shot 7: Bow Steel Wall & Suspended Planks)
       * ==================================================================== */}
      {environment === "hull_painting_closeup" && (
        <group>
          <WaterPlane3D y={0} color="#071832" emissive="#040D1E" waveAmp={0.16} />
          {/* Steep Iron Ship Bow Wall Running Along Right Side Above Lapping Waves */}
          <group position={[1.35, Math.sin(frame * 0.07) * 0.06, -0.4]} rotation={[0, -0.16, 0]}>
            {/* Gray Steel Hull Wall (oriented along Z, face pointing -X) */}
            <mesh position={[0.35, 1.65, 0]}>
              <boxGeometry args={[0.7, 3.5, 9.8]} />
              <meshStandardMaterial color="#64748B" roughness={0.65} metalness={0.35} />
            </mesh>
            {/* Dark Waterline Stripe */}
            <mesh position={[-0.01, 0.2, 0]}>
              <boxGeometry args={[0.1, 0.45, 9.8]} />
              <meshStandardMaterial color="#0F172A" roughness={0.85} />
            </mesh>
            {/* Horizontal Hull Strake Ribs */}
            {[0.8, 1.75, 2.65].map((hy, i) => (
              <mesh key={i} position={[-0.01, hy, 0]}>
                <boxGeometry args={[0.07, 0.07, 9.8]} />
                <meshStandardMaterial color="#475569" metalness={0.4} />
              </mesh>
            ))}
            {/* Dynamic Rock-Cliff Camouflage Paint Strokes Growing Over Steel */}
            {[
              { z: 1.55, y: 1.45, w: 1.65, h: 1.45, col: "#451A03" },
              { z: 0.05, y: 1.62, w: 1.75, h: 1.55, col: "#365314" },
              { z: -1.45, y: 1.38, w: 1.65, h: 1.35, col: "#1F2937" },
              { z: 0.7, y: 2.25, w: 2.1, h: 0.9, col: "#1F2937" },
              { z: -0.65, y: 0.95, w: 1.9, h: 0.85, col: "#451A03" },
            ].map((p, idx) => {
              const reveal = Math.max(0.25, Math.min(1, shotProgress * 1.35 - idx * 0.1));
              return (
                <mesh key={idx} position={[-0.02, p.y, p.z]} scale={[1, 1, reveal]}>
                  <boxGeometry args={[0.05, p.h, p.w]} />
                  <meshStandardMaterial color={p.col} roughness={0.95} />
                </mesh>
              );
            })}
            {/* Suspended Wooden Painter's Scaffold Planks & Ropes */}
            <group position={[-0.52, 0.86, 0.15]}>
              <mesh>
                <boxGeometry args={[0.68, 0.09, 4.4]} />
                <meshStandardMaterial color="#78350F" roughness={0.88} />
              </mesh>
              <mesh scale={[1.06, 1.3, 1.02]}>
                <boxGeometry args={[0.68, 0.09, 4.4]} />
                <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
              </mesh>
              {[-1.75, 0, 1.75].map((rz, i) => (
                <mesh key={i} position={[0.18, 1.3, rz]}>
                  <cylinderGeometry args={[0.025, 0.025, 2.6, 6]} />
                  <meshStandardMaterial color="#A16207" roughness={0.9} />
                </mesh>
              ))}
            </group>
          </group>
          <pointLight position={[-1.8, 2.2, 2.6]} color="#FDE68A" intensity={13} distance={12} />
        </group>
      )}

      {/* ====================================================================
       * 16. SUNRISE VOLCANIC SHORE (Shot 8: Planes Fly Over Floating Forest)
       * ==================================================================== */}
      {environment === "sunrise_volcanic_shore" && (
        <group>
          <WaterPlane3D y={0} color="#0E7490" emissive="#083344" waveAmp={0.14} />
          {/* Real Volcanic Jungle Headland on Right/Back */}
          <group position={[4.2, 0, -5.2]}>
            <mesh position={[0, 1.8, 0]} scale={[1.6, 1.35, 1.4]}>
              <coneGeometry args={[3.4, 4.2, 8]} />
              <meshStandardMaterial color="#3F6212" roughness={0.92} />
            </mesh>
            <mesh position={[-1.4, 0.9, 1.5]} scale={[1.4, 0.9, 1.3]}>
              <dodecahedronGeometry args={[1.6, 1]} />
              <meshStandardMaterial color="#365314" roughness={0.95} />
            </mesh>
            <PalmTree3D position={[-0.8, 2.5, 0.8]} scale={1.15} seed="vol-1" lean={-0.12} />
            <PalmTree3D position={[0.6, 3.1, -0.4]} scale={1.25} seed="vol-2" lean={0.14} />
            <PalmTree3D position={[-1.6, 1.3, 1.9]} scale={0.95} seed="vol-3" lean={-0.18} />
          </group>
          {/* Camouflaged Warship Hugging the Volcanic Shoreline */}
          <MinesweeperShip3D
            position={[-0.85, 0, -1.35]}
            rotationY={0.22}
            scale={0.96}
            seed="camo-shore"
            camouflageLevel={1.0}
            hullPainted
            bobAmp={0.45}
          />
          {/* Expanding Water Ripples Around Disguised Hull */}
          <mesh position={[-0.85, 0.05, -1.35]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[2.6 + ((frame * 0.04) % 1.4), 2.85 + ((frame * 0.04) % 1.4), 32]} />
            <meshBasicMaterial color="#BAE6FD" transparent opacity={0.35} side={THREE.DoubleSide} />
          </mesh>
          {/* Two Enemy Scout Planes Roaring Directly Over the Floating Forest */}
          <ScoutPlane3D
            position={[-6.5 + shotProgress * 13.0, 4.8, -3.5 + shotProgress * 4.5]}
            rotation={[0.08, 0.95, -0.18]}
            scale={0.92}
            bodyColor="#4D5D53"
          />
          <ScoutPlane3D
            position={[-8.8 + shotProgress * 13.5, 5.4, -5.2 + shotProgress * 4.5]}
            rotation={[0.08, 0.95, -0.14]}
            scale={0.86}
            bodyColor="#4D5D53"
          />
          {/* Racing Plane Shadows Across the Palm-Covered Deck */}
          <mesh
            position={[-4.5 + shotProgress * 9.5, 1.95, -2.0 + shotProgress * 3.2]}
            rotation={[-Math.PI / 2, 0, 0.95]}
          >
            <planeGeometry args={[2.4, 0.7]} />
            <meshBasicMaterial color="#090D16" transparent opacity={0.42} depthWrite={false} />
          </mesh>
        </group>
      )}

      {/* ====================================================================
       * 17. ENGINE CANOPY HIDEOUT (Shot 9: Grounded Enclosed Canopy & Telegraph)
       * ==================================================================== */}
      {environment === "engine_canopy_hideout" && (
        <group>
          {/* Steel Deck Floor with Dappled Leaf Shadow Patches */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[12, 12]} />
            <meshStandardMaterial color="#1E293B" roughness={0.9} metalness={0.2} />
          </mesh>
          {[
            [-0.7, 0.4, 1.3, 0.9],
            [0.6, -0.3, 1.5, 1.1],
            [-0.1, -0.9, 1.8, 1.0],
          ].map(([sx, sz, sw, sh], i) => (
            <mesh key={i} position={[sx, 0.015, sz]} rotation={[-Math.PI / 2, 0, i * 0.4]}>
              <circleGeometry args={[sw * 0.55, 10]} />
              <meshBasicMaterial color="#090D16" transparent opacity={0.42} depthWrite={false} />
            </mesh>
          ))}

          {/* Cramped Steel Engine Bulkhead + Copper Pipes on Left */}
          <mesh position={[-1.95, 1.5, 0.2]}>
            <boxGeometry args={[0.45, 3.2, 6.2]} />
            <meshStandardMaterial color="#1E293B" roughness={0.78} metalness={0.3} />
          </mesh>
          <mesh position={[1.95, 1.5, 0.2]}>
            <boxGeometry args={[0.45, 3.2, 6.2]} />
            <meshStandardMaterial color="#14532D" roughness={0.92} />
          </mesh>
          {[1.9, 2.2].map((py, i) => (
            <mesh key={i} position={[-1.65, py, 0.2]} rotation={[Math.PI / 2, 0, 0]}>
              <cylinderGeometry args={[0.08, 0.08, 4.8, 8]} />
              <meshStandardMaterial color="#B45309" metalness={0.6} roughness={0.35} />
            </mesh>
          ))}

          {/* Solid Enclosed Rear Foliage & Bulkhead Wall (blocks open sky & moon completely) */}
          <mesh position={[0, 2.2, -2.15]}>
            <boxGeometry args={[6.8, 5.0, 0.6]} />
            <meshStandardMaterial color="#0A2918" roughness={0.95} />
          </mesh>
          {[
            { pos: [-1.2, 0.85, -1.6] as [number, number, number], s: [1.6, 1.5, 1.1] as [number, number, number], c: "#14532D" },
            { pos: [0.0, 1.1, -1.7] as [number, number, number], s: [1.9, 1.7, 1.1] as [number, number, number], c: "#15803D" },
            { pos: [1.25, 0.9, -1.55] as [number, number, number], s: [1.6, 1.55, 1.1] as [number, number, number], c: "#166534" },
            { pos: [-0.95, 2.35, -1.5] as [number, number, number], s: [2.0, 1.4, 1.3] as [number, number, number], c: "#166534" },
            { pos: [0.95, 2.4, -1.45] as [number, number, number], s: [2.05, 1.4, 1.3] as [number, number, number], c: "#14532D" },
          ].map((b, i) => (
            <mesh key={i} position={b.pos} scale={b.s}>
              <dodecahedronGeometry args={[0.85, 1]} />
              <meshStandardMaterial color={b.c} roughness={0.94} />
            </mesh>
          ))}

          {/* Anchored Support Posts & Overhead Crossbeams Holding the Canopy */}
          {[
            [-1.35, -1.15],
            [1.35, -1.15],
            [-1.35, 1.35],
            [1.35, 1.35],
          ].map(([px, pz], i) => (
            <mesh key={i} position={[px, 1.25, pz]}>
              <cylinderGeometry args={[0.07, 0.09, 2.55, 8]} />
              <meshStandardMaterial color="#451A03" roughness={0.9} />
            </mesh>
          ))}
          {[-1.15, 0.1, 1.35].map((bz, i) => (
            <mesh key={i} position={[0, 2.44, bz]} rotation={[0, 0, Math.PI / 2]}>
              <cylinderGeometry args={[0.055, 0.055, 3.0, 8]} />
              <meshStandardMaterial color="#451A03" roughness={0.9} />
            </mesh>
          ))}

          {/* Dense Grounded Multi-Layered Palm-Frond Canopy Archway Overhead */}
          <group position={[0, 2.42, 0.1]}>
            {/* Deep Canopy Roof Dome strictly ABOVE fronds & beams (underside at +0.34) */}
            <mesh position={[0, 0.92, 0.35]} scale={[4.2, 0.58, 4.6]}>
              <dodecahedronGeometry args={[1.0, 1]} />
              <meshStandardMaterial color="#092917" roughness={0.95} />
            </mesh>
            {/* 19 Overlapping Tapered Low-Poly Palm Fronds Framing Overhead & Top Corners */}
            {[
              { pos: [-1.15, 0.0, 1.25] as [number, number, number], rot: [0.1, 0.95, -0.14] as [number, number, number], s: 1.02, c: "#15803D" },
              { pos: [-0.55, 0.08, 1.25] as [number, number, number], rot: [-0.04, 2.35, 0.06] as [number, number, number], s: 1.05, c: "#16A34A" },
              { pos: [0.55, 0.08, 1.25] as [number, number, number], rot: [-0.04, -2.35, -0.06] as [number, number, number], s: 1.05, c: "#166534" },
              { pos: [1.15, 0.0, 1.25] as [number, number, number], rot: [0.1, -0.95, 0.14] as [number, number, number], s: 1.02, c: "#15803D" },

              { pos: [-1.15, 0.18, 1.85] as [number, number, number], rot: [0.06, 2.1, -0.08] as [number, number, number], s: 1.12, c: "#15803D" },
              { pos: [0.0, 0.22, 1.95] as [number, number, number], rot: [0.05, Math.PI, 0.0] as [number, number, number], s: 1.14, c: "#166534" },
              { pos: [1.15, 0.18, 1.85] as [number, number, number], rot: [0.06, -2.1, 0.08] as [number, number, number], s: 1.12, c: "#15803D" },
              { pos: [-0.85, 0.16, 1.5] as [number, number, number], rot: [0.04, 2.55, -0.05] as [number, number, number], s: 1.08, c: "#16A34A" },
              { pos: [0.85, 0.16, 1.5] as [number, number, number], rot: [0.04, -2.55, 0.05] as [number, number, number], s: 1.08, c: "#14532D" },

              { pos: [-1.25, 0.02, 0.0] as [number, number, number], rot: [0.1, 0.78, -0.16] as [number, number, number], s: 1.1, c: "#166534" },
              { pos: [-0.45, 0.08, 0.0] as [number, number, number], rot: [0.04, 0.25, -0.05] as [number, number, number], s: 1.08, c: "#15803D" },
              { pos: [0.4, 0.08, 0.0] as [number, number, number], rot: [0.04, -0.25, 0.05] as [number, number, number], s: 1.1, c: "#16A34A" },
              { pos: [1.25, 0.02, 0.0] as [number, number, number], rot: [0.1, -0.78, 0.16] as [number, number, number], s: 1.08, c: "#14532D" },

              { pos: [-1.1, 0.04, -1.25] as [number, number, number], rot: [0.06, 0.38, -0.08] as [number, number, number], s: 1.18, c: "#15803D" },
              { pos: [-0.28, 0.1, -1.25] as [number, number, number], rot: [0.06, 0.08, 0.0] as [number, number, number], s: 1.2, c: "#166534" },
              { pos: [0.52, 0.09, -1.25] as [number, number, number], rot: [0.06, -0.2, 0.05] as [number, number, number], s: 1.16, c: "#16A34A" },
              { pos: [1.18, 0.04, -1.25] as [number, number, number], rot: [0.06, -0.45, 0.12] as [number, number, number], s: 1.14, c: "#14532D" },

              { pos: [-1.35, -0.06, 0.7] as [number, number, number], rot: [0.14, 1.35, -0.12] as [number, number, number], s: 0.96, c: "#16A34A" },
              { pos: [1.35, -0.06, 0.7] as [number, number, number], rot: [0.14, -1.35, 0.12] as [number, number, number], s: 0.96, c: "#15803D" },
            ].map((fr, idx) => (
              <CanopyPalmFrond3D
                key={idx}
                position={fr.pos}
                rotation={fr.rot}
                scale={fr.s}
                seed={`s9-fr-${idx}`}
                color={fr.c}
              />
            ))}
          </group>

          {/* Anchored Palm Trees Flanking the Canopy Frame */}
          <PalmTree3D position={[1.45, 0, -1.2]} scale={0.95} seed="can-p1" lean={-0.14} />
          <PalmTree3D position={[-1.45, 0, -1.25]} scale={0.95} seed="can-p2" lean={0.14} />

          {/* Brass Engine Order Telegraph (clearly framed center-foreground) */}
          <group position={[0.12, 0, 1.55]} rotation={[0, -0.45, 0]}>
            <EngineTelegraph3D
              position={[0, 0, 0]}
              shotStartFrame={shot.startFrame}
              shotEndFrame={shot.endFrame}
            />
          </group>

          {/* Warm Engine Lamp Fading Out + Soft Dappled Moss-Green Canopy Light */}
          <pointLight
            position={[-0.65, 1.65, 1.45]}
            color="#FB923C"
            intensity={Math.max(1.5, 9 * (1 - shotProgress * 0.85))}
            distance={6}
          />
          <pointLight position={[0.2, 1.65, 0.45]} color="#4ADE80" intensity={3.8} distance={7.5} />
        </group>
      )}

      {/* ====================================================================
       * 18. COCKPIT POV ISLANDS (Shot 10: Pilot Squints, Shrugs & Banks)
       * ==================================================================== */}
      {environment === "cockpit_pov_islands" && (
        <group>
          {/* Cockpit Frame, Gauges, Stick & Scratched Glass */}
          <CockpitInterior3D shotStartFrame={shot.startFrame} shotEndFrame={shot.endFrame} />
          {/* Tilting Ocean & Cluster of Untouched Green Islets Below (simulates banking!) */}
          <group
            rotation={[
              0,
              0,
              shotProgress > 0.62
                ? Math.min(1, (shotProgress - 0.62) / 0.28) * 0.34
                : 0,
            ]}
          >
            <WaterPlane3D y={-11.5} color="#0E7490" emissive="#083344" waveAmp={0.12} />
            {[
              { x: -4.2, z: -14, s: 1.25 },
              { x: 0.4, z: -11.5, s: 1.0 },
              { x: 4.8, z: -16.5, s: 1.35 },
              { x: -1.8, z: -19.5, s: 1.15 },
              { x: 2.5, z: -8.5, s: 0.9 },
            ].map((isl, idx) => (
              <group key={idx} position={[isl.x, -11.4, isl.z]} scale={isl.s}>
                <mesh position={[0, 0.35, 0]} scale={[1.4, 0.75, 1.8]}>
                  <dodecahedronGeometry args={[1.15, 1]} />
                  <meshStandardMaterial color="#15803D" roughness={0.92} />
                </mesh>
                <mesh position={[0, 0.08, 0]} rotation={[-Math.PI / 2, 0, 0]}>
                  <ringGeometry args={[1.65, 2.05, 20]} />
                  <meshBasicMaterial color="#BAE6FD" transparent opacity={0.42} side={THREE.DoubleSide} />
                </mesh>
                <PalmTree3D position={[-0.3, 0.7, 0.2]} scale={0.55} seed={`isl-${idx}-a`} />
                <PalmTree3D position={[0.4, 0.75, -0.3]} scale={0.62} seed={`isl-${idx}-b`} />
              </group>
            ))}
          </group>
          <pointLight position={[0, 2.4, 1.8]} color="#FDBA74" intensity={11} distance={12} />
        </group>
      )}

      {/* ====================================================================
       * 19. NIGHT ISLAND STEAMING (Shot 11: Surreal Jungle Island Surging South)
       * ==================================================================== */}
      {environment === "night_island_steaming" && (
        <group>
          <WaterPlane3D y={0} color="#040D20" emissive="#020814" waveAmp={0.18} />
          {/* Surreal Floating Jungle Warship Gliding Swiftly Through Darkness */}
          <MinesweeperShip3D
            position={[0, 0, -2.6 + shotProgress * 3.8]}
            rotationY={0.28}
            scale={0.96}
            seed="steam-night"
            camouflageLevel={1.0}
            hullPainted
            wakeIntensity={1.0}
            bobAmp={0.8}
          />
          <pointLight position={[0, 5.5, 4.0]} color="#93C5FD" intensity={10} distance={22} />
        </group>
      )}

      {/* ====================================================================
       * 20. AUSTRALIAN HARBOR ARRIVAL (Shot 12: Sunlit Pier, Cranes & Cheers)
       * ==================================================================== */}
      {environment === "australian_harbor_arrival" && (
        <group>
          {/* Clear Turquoise Harbor Water */}
          <WaterPlane3D y={0} color="#06B6D4" emissive="#0E7490" waveAmp={0.1} />
          {/* Sunlit Wooden Pier & Towering Harbor Crane on Right */}
          <HarborPierAndCrane3D position={[2.8, 0, 0.5]} />
          {/* Battered Leafy Warship Draped in Drying Palms Steaming Proudly In */}
          <MinesweeperShip3D
            position={[-1.45, 0, -2.2 + shotProgress * 1.9]}
            rotationY={0.1}
            scale={0.95}
            seed="aus-arrival"
            camouflageLevel={0.88}
            dryingLeaves
            hullPainted
            wakeIntensity={0.45}
            bobAmp={0.35}
          />
          <pointLight position={[0, 6, 4]} color="#FEF08A" intensity={10} distance={22} />
        </group>
      )}

      {/* Global Shot-Level FX */}
      {arrowVolleyFx && (
        <ArrowVolley3D
          shotStartFrame={shot.startFrame}
          count={arrowVolleyFx.count ?? 150}
        />
      )}
      {fogFx && environment !== "river_fog_fleet" && environment !== "boat_deck_closeup" && environment !== "enemy_patrol_strait" && (
        <FogLayers3D color={lighting.fogColor} intensity={fogFx.intensity ?? 1.0} />
      )}
      {embersFx && <FireEmbers3D count={embersFx.count ?? 42} />}
      {flaresFx && !(environment === "java_sea_trapped" && frame < shot.startFrame + 9) && (
        <SignalFlares3D count={flaresFx.count ?? 9} />
      )}
      {leavesFx && <FallingLeaves3D count={leavesFx.count ?? 42} />}
      {searchlightsFx && <FogLayers3D color="#FEF08A" intensity={0.35} />}
      {sprayFx && <FallingLeaves3D count={0} />}
    </>
  );
};
