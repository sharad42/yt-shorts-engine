import React, { useMemo } from "react";
import { useCurrentFrame } from "remotion";
import * as THREE from "three";
import { FxSpec, SceneShot } from "../types/scene";

const OUTLINE = "#090D16";
import {
  ArrowRack3D,
  ArrowVolley3D,
  BoardroomTable3D,
  Boat3D,
  Campfire3D,
  CanopyPalmFrond3D,
  CashStackPile3D,
  Chalkboard3D,
  ChemLabBench3D,
  CockpitInterior3D,
  CutMoreNote3D,
  DeckGun3D,
  EnemyCruiser3D,
  EngineTelegraph3D,
  ExecutivePriceBoard3D,
  ExportCrate3D,
  FallingLeaves3D,
  FireEmbers3D,
  FogLayers3D,
  ForSaleStand3D,
  GiantBalanceScale3D,
  HarborPierAndCrane3D,
  LabApothecaryShelf3D,
  MapTable3D,
  MinesweeperShip3D,
  OakLabDoor3D,
  PalmTree3D,
  PanedFactoryWindow3D,
  PriceCutLever3D,
  PriceCutPlunger3D,
  ProfitArrowRocket3D,
  ScoutPlane3D,
  ShipBridgeChartTable3D,
  ShipWheel3D,
  SignalFlares3D,
  SkyDome3D,
  StorefrontSign3D,
  StreetGasLamp3D,
  Tent3D,
  WallFormulaBoard3D,
  WarehouseManifestBoard3D,
  WarDrum3D,
  WarmWallSconce3D,
  WaterPlane3D,
  WoodenBarrel3D,
} from "./Props3D";
import {
  ChunkyTire3D,
  CoffeeSpitSpray3D,
  FoldingChair3D,
  GarageWorkbench3D,
  GoldenRegister3D,
  NeonBillboard3D,
  SteelShutterGate3D,
  SweatBeads3D,
  TireStack3D,
  YellowReceiptClue3D,
} from "./TireShopProps3D";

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

      {/* ====================================================================
       * 21. BRICK WAREHOUSE (L1 Hook, L2 Cash Drain, L13 Crowbar Reveal, L19 Loop)
       * ==================================================================== */}
      {environment === "brick_warehouse" && (
        <group>
          {/* Planked Warehouse Floor */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[18, 18]} />
            <meshStandardMaterial color="#451A03" roughness={0.88} />
          </mesh>
          {/* Warm Red-Brown Brick Walls */}
          <mesh position={[0, 3.2, -4.6]}>
            <boxGeometry args={[16, 7.2, 0.4]} />
            <meshStandardMaterial color="#7C2D12" roughness={0.9} />
          </mesh>
          <mesh position={[-5.2, 3.2, 0]} rotation={[0, Math.PI / 2, 0]}>
            <boxGeometry args={[14, 7.2, 0.4]} />
            <meshStandardMaterial color="#6C2610" roughness={0.9} />
          </mesh>
          <mesh position={[5.2, 3.2, 0]} rotation={[0, -Math.PI / 2, 0]}>
            <boxGeometry args={[14, 7.2, 0.4]} />
            <meshStandardMaterial color="#6C2610" roughness={0.9} />
          </mesh>
          {/* Brick Pilasters & Timber Ceiling Beams */}
          {[-3.4, 0, 3.4].map((bx, i) => (
            <mesh key={i} position={[bx, 3.2, -4.3]}>
              <boxGeometry args={[0.55, 6.8, 0.35]} />
              <meshStandardMaterial color="#5A1F0C" roughness={0.92} />
            </mesh>
          ))}
          {[-2.2, 0.2, 2.6].map((bz, i) => (
            <mesh key={i} position={[0, 5.2, bz]}>
              <boxGeometry args={[11, 0.35, 0.35]} />
              <meshStandardMaterial color="#3F2414" roughness={0.88} />
            </mesh>
          ))}
          {/* Paned Iron-Mullion Clerestory Back Windows + Practical Wall Sconces & Shipping Manifest (ZERO Chemistry Board!) */}
          <PanedFactoryWindow3D position={[-1.7, 3.65, -4.35]} size={[1.65, 1.35]} paneColor="#FDE68A" />
          <PanedFactoryWindow3D position={[1.7, 3.65, -4.35]} size={[1.65, 1.35]} paneColor="#BAE6FD" />
          <WarmWallSconce3D position={[-3.1, 2.55, -4.05]} />
          <WarmWallSconce3D position={[3.1, 2.55, -4.05]} />
          <WarehouseManifestBoard3D position={[0.0, 2.45, -4.18]} scale={0.95} />
          {/* Wooden Storage Shelving Rack on Left Packed with Shipping Crates */}
          <group position={[-3.75, 0, -2.5]} rotation={[0, 1.1, 0]}>
            <mesh position={[0, 1.35, 0]}>
              <boxGeometry args={[1.8, 2.7, 0.55]} />
              <meshStandardMaterial color="#451A03" roughness={0.86} />
            </mesh>
            {[0.65, 1.45, 2.25].map((sy, r) => (
              <group key={r} position={[0, sy, 0.16]}>
                <mesh position={[-0.45, 0.14, 0]}>
                  <boxGeometry args={[0.52, 0.36, 0.42]} />
                  <meshStandardMaterial color="#B45309" roughness={0.85} />
                </mesh>
                <mesh position={[0.38, 0.14, 0]}>
                  <boxGeometry args={[0.62, 0.32, 0.42]} />
                  <meshStandardMaterial color="#92400E" roughness={0.85} />
                </mesh>
              </group>
            ))}
          </group>
          {/* Foreground Parallax Props Near Camera Lens */}
          <WoodenBarrel3D position={[-1.95, 0, 2.35]} rotationY={0.3} label="15¢" />
          <ExportCrate3D position={[2.05, 0, 2.25]} rotationY={-0.35} stampText="IMPORT" />
          {/* Background Stacked Wooden Barrels & Crates */}
          <WoodenBarrel3D position={[-2.1, 0, -2.6]} label="IMPORT" />
          <WoodenBarrel3D position={[-1.25, 0, -2.8]} label="15¢" />
          <WoodenBarrel3D position={[-1.65, 1.12, -2.7]} label="IMPORT" />
          <WoodenBarrel3D position={[1.95, 0, -2.7]} label="BROMINE" labelFg="#1E3A8A" />
          <WoodenBarrel3D position={[2.8, 0, -2.5]} label="15¢" />
          <ExportCrate3D position={[-2.6, 0, -1.1]} rotationY={0.28} stampText="IMPORT" />
          <ExportCrate3D position={[2.6, 0, -0.9]} rotationY={-0.3} stampText="15¢" />

          {/* Foreground Hero Barrel + Cash Stack (L1 / L19) or Open Lid (L13) */}
          {shot.id.includes("l13") ? (
            <WoodenBarrel3D position={[0.2, 0, 0.45]} rotationY={-0.15} scale={1.08} label="15¢" openLid />
          ) : (
            <>
              <WoodenBarrel3D position={[0.0, 0, 0.65]} rotationY={0.08} scale={1.08} label="IMPORT" />
              {(shot.id.includes("l01") || shot.id.includes("l19")) && (
                <CashStackPile3D position={[0.0, 1.21, 0.65]} scale={1.15} stacks={shot.id.includes("l01") ? 5 : 2} />
              )}
              {shot.id.includes("l19") && (
                <>
                  <WoodenBarrel3D position={[-0.95, 0, -0.35]} label="15¢" />
                  <WoodenBarrel3D position={[0.95, 0, -0.35]} label="IMPORT" />
                  <WoodenBarrel3D position={[-0.5, 1.12, -0.35]} label="27¢" labelFg="#047857" />
                </>
              )}
            </>
          )}
          {/* Warm Amber Pendant Lighting + Teal Clerestory Rim */}
          <pointLight position={[0, 4.4, 1.4]} color="#FBBF24" intensity={24} distance={14} decay={1.4} />
          <pointLight position={[0, 3.8, -3.2]} color="#7DD3FC" intensity={10} distance={14} />
        </group>
      )}

      {/* ====================================================================
       * 22. MICHIGAN CHEM LAB (L4 36c Crate & Door Slam, L5 Threat Closeup)
       * ==================================================================== */}
      {environment === "michigan_chem_lab" && (
        <group>
          {/* Warm Hardwood Floor */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[16, 16]} />
            <meshStandardMaterial color="#78350F" roughness={0.85} />
          </mesh>
          {/* Sunlit Plaster & Brick Lab Walls */}
          <mesh position={[0, 3.2, -3.6]}>
            <boxGeometry args={[14, 7, 0.35]} />
            <meshStandardMaterial color="#E2E8F0" roughness={0.9} />
          </mesh>
          <mesh position={[0, 0.7, -3.4]}>
            <boxGeometry args={[14, 1.4, 0.12]} />
            <meshStandardMaterial color="#7C2D12" roughness={0.88} />
          </mesh>
          <mesh position={[-4.5, 3.2, 0]} rotation={[0, Math.PI / 2, 0]}>
            <boxGeometry args={[12, 7, 0.35]} />
            <meshStandardMaterial color="#CBD5E1" roughness={0.9} />
          </mesh>
          <mesh position={[4.5, 3.2, 0]} rotation={[0, -Math.PI / 2, 0]}>
            <boxGeometry args={[12, 7, 0.35]} />
            <meshStandardMaterial color="#CBD5E1" roughness={0.9} />
          </mesh>
          {/* Tall Sunlit Paned Factory Window on Right Back Wall (mullioned grid, no blank flat rectangle) */}
          <PanedFactoryWindow3D position={[2.1, 2.7, -3.38]} size={[1.85, 2.15]} paneColor="#BAE6FD" />
          {/* Dark Oak Upper Frieze Trim behind Top-60% HUD safe strip so chalkboards NEVER overlap HUD */}
          <mesh position={[0, 4.35, -3.35]}>
            <boxGeometry args={[14, 1.85, 0.16]} />
            <meshStandardMaterial color="#2D160B" roughness={0.86} />
          </mesh>
          {/* Chemistry Formula Slate Mounted Strictly Below Upper HUD Safe Zone + Reagent Shelf + Sconces */}
          <WallFormulaBoard3D position={[-0.25, 2.02, -3.32]} scale={0.86} />
          <LabApothecaryShelf3D position={[3.45, 0, -2.35]} rotationY={-0.95} scale={0.95} />
          <WarmWallSconce3D position={[-3.1, 2.35, -3.32]} />
          <WarmWallSconce3D position={[0.95, 2.55, -3.32]} />
          {/* Heavy Oak Door on Left Back Wall (swings open on L4!) */}
          <OakLabDoor3D
            position={[-1.75, 0, -3.32]}
            shotStartFrame={shot.startFrame}
            shotEndFrame={shot.endFrame}
            animateOpen={shot.id.includes("l03") || shot.id.includes("l04")}
          />
          {/* Central Chemistry Workbench with Bubbling Blue Flasks */}
          <ChemLabBench3D
            position={[0.15, 0, 0.15]}
            showLedger={shot.id.includes("l04") || shot.id.includes("l05")}
          />
          {/* Export Crate Stamped 36c + Foreground Lens Parallax Crates */}
          <ExportCrate3D position={[1.25, 0, 0.25]} rotationY={-0.35} scale={0.92} stampText="36¢" />
          <ExportCrate3D position={[-1.95, 0, 2.15]} rotationY={0.4} scale={0.88} stampText="BROMINE" />
          <WoodenBarrel3D position={[2.05, 0, 2.2]} rotationY={-0.3} scale={0.92} label="36¢" />
          <pointLight position={[1.8, 3.4, 2.2]} color="#FEF08A" intensity={22} distance={15} decay={1.4} />
          <pointLight position={[-1.5, 2.8, -1.0]} color="#BAE6FD" intensity={10} distance={12} />
        </group>
      )}

      {/* ====================================================================
       * 23. U.S. PORT DOCK (L5b Waves of 15c German Barrels Flood American Pier)
       * ==================================================================== */}
      {environment === "us_port_dock" && (
        <group>
          <WaterPlane3D y={-0.3} color="#0E305E" emissive="#071B36" waveAmp={0.14} />
          <HarborPierAndCrane3D position={[0.4, 0, -0.5]} />
          {/* Cargo Barge Bow Unloading at Pier Side */}
          <group position={[-2.5, -0.15, -1.6]} rotation={[0, 0.22, 0]}>
            <mesh position={[0, 0.55, 0]}>
              <boxGeometry args={[2.2, 1.35, 6.4]} />
              <meshStandardMaterial color="#1E293B" roughness={0.78} />
            </mesh>
            <mesh position={[0, 1.25, 0]}>
              <boxGeometry args={[2.35, 0.18, 6.5]} />
              <meshStandardMaterial color="#78350F" roughness={0.85} />
            </mesh>
            <WoodenBarrel3D position={[-0.2, 1.34, 0.8]} scale={0.95} label="15¢" />
            <WoodenBarrel3D position={[0.4, 1.34, -0.3]} scale={0.95} label="IMPORT" />
          </group>
          {/* Animated Lowering Crane Sling Full of 15c German Import Barrels */}
          <group position={[0.55, 3.65 - shotProgress * 1.55, -0.65]}>
            <mesh position={[0, 1.35, 0]}>
              <cylinderGeometry args={[0.035, 0.035, 2.6, 6]} />
              <meshStandardMaterial color="#1E293B" />
            </mesh>
            <WoodenBarrel3D position={[-0.45, 0, 0.15]} scale={0.96} label="15¢" />
            <WoodenBarrel3D position={[0.42, 0, -0.12]} scale={0.96} label="IMPORT" />
            <ExportCrate3D position={[0, 0.92, 0]} scale={0.82} stampText="15¢" />
          </group>
          {/* Massive Pier Waves of 15c German Barrels & Crates Piling onto U.S. Dock */}
          <WoodenBarrel3D position={[-0.95, 0.77, -0.65]} scale={0.96} label="15¢" />
          <WoodenBarrel3D position={[-0.15, 0.77, -0.95]} scale={0.96} label="IMPORT" />
          <WoodenBarrel3D position={[-0.55, 1.85, -0.82]} scale={0.94} label="15¢" />
          <WoodenBarrel3D position={[1.35, 0.77, -1.55]} label="15¢" />
          <WoodenBarrel3D position={[0.62, 0.77, -1.65]} label="IMPORT" />
          <WoodenBarrel3D position={[1.0, 1.89, -1.6]} label="15¢" />
          <ExportCrate3D position={[-0.75, 0.77, 0.65]} rotationY={0.18} scale={0.95} stampText="15¢" />
          <ExportCrate3D position={[0.25, 0.77, 0.78]} rotationY={-0.25} scale={0.92} stampText="IMPORT" />
          {/* Foreground Parallax Barrels Near Camera Lens */}
          <WoodenBarrel3D position={[-1.95, 0.77, 2.1]} rotationY={0.28} label="15¢" />
          <WoodenBarrel3D position={[1.95, 0.77, 2.15]} rotationY={-0.3} label="IMPORT" />
          <pointLight position={[-1.5, 4.5, 3.5]} color="#FDE68A" intensity={18} distance={18} />
          <pointLight position={[1.2, 3.5, 1.5]} color="#38BDF8" intensity={9} distance={14} />
        </group>
      )}

      {/* ====================================================================
       * 24. BERLIN BOARDROOM (L7 Laughing Boss + $0 Chalkboard, L11 Fist Slam)
       * ==================================================================== */}
      {environment === "berlin_boardroom" && (
        <group>
          {/* Dark Walnut Parquet Floor */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[16, 16]} />
            <meshStandardMaterial color="#2D160B" roughness={0.78} />
          </mesh>
          {/* Tall Mahogany Wood-Paneled Walls */}
          <mesh position={[0, 3.2, -3.5]}>
            <boxGeometry args={[14, 7, 0.35]} />
            <meshStandardMaterial color="#451A03" roughness={0.75} />
          </mesh>
          <mesh position={[-4.5, 3.2, 0]} rotation={[0, Math.PI / 2, 0]}>
            <boxGeometry args={[12, 7, 0.35]} />
            <meshStandardMaterial color="#3F1D0E" roughness={0.78} />
          </mesh>
          <mesh position={[4.5, 3.2, 0]} rotation={[0, -Math.PI / 2, 0]}>
            <boxGeometry args={[12, 7, 0.35]} />
            <meshStandardMaterial color="#3F1D0E" roughness={0.78} />
          </mesh>
          {/* Crimson Velvet Drapes, Mahogany Pilasters, Wall Sconces & Gilded Portrait */}
          {[-3.1, -0.1, 3.1].map((px, idx) => (
            <mesh key={idx} position={[px, 3.1, -3.3]}>
              <boxGeometry args={[0.32, 6.4, 0.24]} />
              <meshStandardMaterial color="#2D1206" roughness={0.75} />
            </mesh>
          ))}
          <mesh position={[2.25, 2.7, -3.28]}>
            <boxGeometry args={[1.6, 3.6, 0.16]} />
            <meshStandardMaterial color="#7F1D1D" roughness={0.9} />
          </mesh>
          <WarmWallSconce3D position={[-2.65, 2.55, -3.2]} />
          <WarmWallSconce3D position={[1.15, 2.55, -3.2]} />
          {/* Executive Mahogany Ledger Bookcase & Tariff Board (ZERO Chemistry Apothecary Jars!) */}
          <ExecutivePriceBoard3D position={[1.35, 2.05, -3.22]} rotationY={-0.14} scale={0.85} />
          <group position={[3.55, 0, -2.0]} rotation={[0, -1.1, 0]}>
            <mesh position={[0, 1.25, 0]}>
              <boxGeometry args={[1.65, 2.4, 0.45]} />
              <meshStandardMaterial color="#3F1D0E" roughness={0.78} />
            </mesh>
            {[0.6, 1.25, 1.9].map((ly, li) => (
              <mesh key={li} position={[0, ly, 0.12]}>
                <boxGeometry args={[1.38, 0.26, 0.35]} />
                <meshStandardMaterial color="#78350F" roughness={0.82} />
              </mesh>
            ))}
          </group>
          {/* Diegetic $0 Chalkboard Mounted Cleanly Upper-Left Behind Boss */}
          <Chalkboard3D position={[-1.15, 2.55, -3.25]} rotationY={0.12} scale={0.95} />
          {/* Grand Mahogany Conference Table (with bouncing inkwell on L10/L11!) */}
          <BoardroomTable3D
            position={[0, 0, 0.15]}
            shotStartFrame={shot.startFrame}
            shotEndFrame={shot.endFrame}
            bounceInkwell={shot.id.includes("l10") || shot.id.includes("l11")}
          />
          {/* Foreground Side Barrels & Ledger Stand for Parallax */}
          <WoodenBarrel3D position={[-2.05, 0, 2.15]} label="49¢" />
          <ExportCrate3D position={[2.1, 0, 2.2]} stampText="BERLIN" />
          <pointLight position={[0, 3.8, 1.5]} color="#FBBF24" intensity={24} distance={14} decay={1.4} />
          <pointLight position={[-1.2, 2.8, -1.8]} color="#FDE68A" intensity={10} distance={10} />
        </group>
      )}

      {/* ====================================================================
       * 25. DOW STOREFRONT & ALLEY (L8 Sales Closed Flip + Rolling Barrels)
       * ==================================================================== */}
      {environment === "dow_storefront_alley" && (
        <group>
          {/* Cobblestone Street & Alley Floor */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[18, 18]} />
            <meshStandardMaterial color="#334155" roughness={0.9} />
          </mesh>
          {/* Brick Storefront Facade on Left */}
          <mesh position={[-1.35, 2.5, -1.5]}>
            <boxGeometry args={[3.4, 5.2, 2.2]} />
            <meshStandardMaterial color="#7C2D12" roughness={0.88} />
          </mesh>
          {/* Textured Wooden Factory Door with Carved Trim, Hinges, Transom Glass & FACTORY CLOSED Enamel Sign */}
          <group position={[-1.35, 1.25, -0.35]}>
            {/* Outer Dark Walnut Door Jamb Frame */}
            <mesh position={[0, 0, -0.01]}>
              <boxGeometry args={[1.50, 2.52, 0.10]} />
              <meshStandardMaterial color="#240E04" roughness={0.85} />
            </mesh>
            {/* 4 Vertical Rich Oak Planks */}
            {[-0.45, -0.15, 0.15, 0.45].map((px, i) => (
              <mesh key={i} position={[px, 0, 0.03]}>
                <boxGeometry args={[0.275, 2.36, 0.08]} />
                <meshStandardMaterial color={i % 2 === 0 ? "#5C2A12" : "#4E220D"} roughness={0.78} />
              </mesh>
            ))}
            {/* Horizontal Iron Door Braces & Wrought-Iron Rivets */}
            {[0.82, -0.78].map((by, i) => (
              <mesh key={i} position={[0, by, 0.075]}>
                <boxGeometry args={[1.22, 0.08, 0.02]} />
                <meshStandardMaterial color="#1E293B" metalness={0.55} roughness={0.45} />
              </mesh>
            ))}
            {/* Upper Multi-Pane Transom Glass Window WELL ABOVE Sign (zero flat gray box behind sign!) */}
            <PanedFactoryWindow3D position={[0, 1.56, 0.05]} size={[1.18, 0.56]} paneColor="#FDBA74" />
            {/* Brass Door Knob */}
            <mesh position={[0.48, -0.12, 0.10]}>
              <sphereGeometry args={[0.055, 12, 10]} />
              <meshStandardMaterial color="#FACC15" metalness={0.7} roughness={0.28} />
            </mesh>
          </group>
          <StorefrontSign3D
            position={[-1.35, 1.48, -0.22]}
            shotStartFrame={shot.startFrame}
            shotEndFrame={shot.endFrame}
          />
          {/* Back-Alley Brick Wall on Right & Open Warehouse Entrance */}
          <mesh position={[3.1, 2.5, -1.8]}>
            <boxGeometry args={[1.2, 5.2, 5.5]} />
            <meshStandardMaterial color="#5A1F0C" roughness={0.9} />
          </mesh>
          <mesh position={[1.35, 2.8, -4.4]}>
            <boxGeometry args={[3.6, 5.6, 0.4]} />
            <meshStandardMaterial color="#1E1B18" roughness={0.95} />
          </mesh>
          {/* Rolling 15c Rival Barrel Moving Into Back Alley + Gas Lamp + Foreground Parallax Crate */}
          <StreetGasLamp3D position={[-0.25, 0, 1.45]} />
          <WoodenBarrel3D
            position={[1.35, 0, 1.4 - shotProgress * 3.8]}
            scale={0.92}
            label="15¢"
            lyingDown
            rolling
          />
          <WoodenBarrel3D position={[2.0, 0, -2.5]} scale={0.92} label="IMPORT" />
          <ExportCrate3D position={[-2.15, 0, 2.25]} rotationY={0.35} stampText="15¢" />
          <pointLight position={[-1.2, 3.2, 2.2]} color="#FDE68A" intensity={18} distance={14} />
          <pointLight position={[1.4, 2.6, -2.5]} color="#F59E0B" intensity={12} distance={10} />
        </group>
      )}

      {/* ====================================================================
       * 26. DOW PROFIT OFFICE (L12 Towering Banknotes & Euro Flood)
       * ==================================================================== */}
      {environment === "dow_profit_office" && (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[16, 16]} />
            <meshStandardMaterial color="#451A03" roughness={0.85} />
          </mesh>
          {/* Deep Mahogany Executive Wainscot Back Wall (upper strip stays dark & clean behind Top HUD!) */}
          <mesh position={[0, 3.2, -3.8]}>
            <boxGeometry args={[14, 7, 0.35]} />
            <meshStandardMaterial color="#2D160B" roughness={0.84} />
          </mesh>
          {[-2.8, 0, 2.8].map((px, i) => (
            <mesh key={i} position={[px, 2.8, -3.6]}>
              <boxGeometry args={[0.34, 6.2, 0.16]} />
              <meshStandardMaterial color="#1F0E06" roughness={0.8} />
            </mesh>
          ))}
          {/* Low Executive Bookcase Credenzas (below y=1.65 so Top-60% HUD sits cleanly on dark mahogany!) */}
          {[-2.2, 2.2].map((sx, i) => (
            <group key={i} position={[sx, 0, -3.25]}>
              <mesh position={[0, 0.85, 0]}>
                <boxGeometry args={[1.65, 1.7, 0.55]} />
                <meshStandardMaterial color="#3F1D0E" roughness={0.82} />
              </mesh>
              {[0.45, 0.95].map((sy, j) => (
                <mesh key={j} position={[0, sy, 0.14]}>
                  <boxGeometry args={[1.35, 0.24, 0.42]} />
                  <meshStandardMaterial color="#78350F" roughness={0.78} />
                </mesh>
              ))}
              {/* Stacked Gold Bullion Bars on Credenza Top */}
              <mesh position={[0, 1.82, 0]}>
                <boxGeometry args={[0.85, 0.22, 0.32]} />
                <meshStandardMaterial color="#FACC15" metalness={0.55} roughness={0.3} />
              </mesh>
            </group>
          ))}
          {/* Subtle Warm Lower Sconces Clear of Top-60% HUD Zone */}
          <WarmWallSconce3D position={[-1.4, 2.05, -3.55]} />
          <WarmWallSconce3D position={[1.4, 2.05, -3.55]} />
          {/* Executive Desk Covered in Towering Cash Stacks + Foreground Lens Cash Stacks */}
          <BoardroomTable3D position={[0, 0, 0.25]} />
          <CashStackPile3D position={[-0.95, 0.93, 0.3]} scale={1.35} stacks={8} seed="prof-a" />
          <CashStackPile3D position={[0.95, 0.93, 0.25]} scale={1.35} stacks={8} seed="prof-b" />
          <CashStackPile3D position={[0.0, 0.93, 0.55]} scale={1.15} stacks={4} seed="prof-c" />
          <ExportCrate3D position={[1.95, 0, 2.2]} stampText="27¢" />
          <pointLight position={[0, 3.6, 2.0]} color="#FDE68A" intensity={22} distance={14} decay={1.4} />
          <pointLight position={[0, 2.8, -2.5]} color="#34D399" intensity={10} distance={12} />
        </group>
      )}

      {/* ====================================================================
       * 27. WAREHOUSE REPACK DOCK (L14 Stripping Labels & Repacking Barrels)
       * ==================================================================== */}
      {environment === "warehouse_repack_dock" && (
        <group>
          <WaterPlane3D y={-0.35} color="#0B2447" waveAmp={0.14} />
          {/* Timber Loading Dock & Brick Warehouse Wall on Left */}
          <mesh position={[0, 0.0, 0]}>
            <boxGeometry args={[7.2, 0.2, 12]} />
            <meshStandardMaterial color="#78350F" roughness={0.88} />
          </mesh>
          <mesh position={[-3.3, 2.8, -1.5]}>
            <boxGeometry args={[0.6, 5.8, 11]} />
            <meshStandardMaterial color="#7C2D12" roughness={0.9} />
          </mesh>
          {/* Steel Harbor Crane on Right */}
          <HarborPierAndCrane3D position={[3.6, -0.65, -2.5]} />
          {/* Row of Barrels Being Stripped & Repacked */}
          <WoodenBarrel3D position={[-0.55, 0.1, 0.35]} rotationY={0.1} label="15¢" peeling />
          <WoodenBarrel3D position={[0.55, 0.1, 0.25]} rotationY={-0.12} label="REPACKED" labelBg="#DCFCE7" labelFg="#065F46" />
          <ExportCrate3D position={[-1.55, 0.1, -1.35]} stampText="EXPORT" />
          <WoodenBarrel3D position={[-1.85, 0.1, 2.18]} rotationY={0.25} label="15¢" />
          <ExportCrate3D position={[1.95, 0.1, 2.12]} rotationY={-0.25} stampText="27¢" />
          <pointLight position={[0, 3.8, 2.5]} color="#FDE68A" intensity={20} distance={16} />
        </group>
      )}

      {/* ====================================================================
       * 28. CARTEL LEVER & GOLD SCALE (L16 Price Cut Pumps Dow Margins)
       * ==================================================================== */}
      {environment === "cartel_lever_scale" && (
        <group>
          {/* Grounded Editorial Stage Floor & Warm Mahogany Backdrop */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[16, 16]} />
            <meshStandardMaterial color="#334155" roughness={0.8} />
          </mesh>
          <mesh position={[0, 3.2, -3.8]}>
            <boxGeometry args={[14, 7, 0.35]} />
            <meshStandardMaterial color="#3F1D0E" roughness={0.85} />
          </mesh>
          {/* Dressed Wall Pilasters, Stacked Barrels & Warm Wall Sconces */}
          {[-2.8, 0, 2.8].map((px, i) => (
            <mesh key={i} position={[px, 3.2, -3.55]}>
              <boxGeometry args={[0.38, 6.8, 0.22]} />
              <meshStandardMaterial color="#2A1205" roughness={0.88} />
            </mesh>
          ))}
          <WarmWallSconce3D position={[-1.4, 2.9, -3.52]} />
          <WarmWallSconce3D position={[1.4, 2.9, -3.52]} />
          <WoodenBarrel3D position={[-2.2, 0, -2.5]} label="15¢" />
          <WoodenBarrel3D position={[2.2, 0, -2.5]} label="27¢" labelFg="#047857" />
          <ExportCrate3D position={[-2.05, 0, 2.3]} rotationY={0.35} stampText="CUT!" />
          {/* Brass Mechanical Linkage Rod Connecting Lever -> Gold Scale */}
          <mesh position={[0, 0.12, 0.35]} rotation={[0, 0, Math.PI / 2]}>
            <cylinderGeometry args={[0.06, 0.06, 1.9, 10]} />
            <meshStandardMaterial color="#FACC15" metalness={0.65} roughness={0.3} />
          </mesh>
          <PriceCutLever3D
            position={[-0.95, 0, 0.42]}
            shotStartFrame={shot.startFrame}
            shotEndFrame={shot.endFrame}
          />
          <group position={[0.92, 0, 0.28]} scale={0.82}>
            <GiantBalanceScale3D
              position={[0, 0, 0]}
              shotStartFrame={shot.startFrame}
              shotEndFrame={shot.endFrame}
            />
          </group>
          <pointLight position={[0, 3.8, 2.8]} color="#FDE68A" intensity={24} distance={14} />
          <pointLight position={[0, 3.4, -1.8]} color="#FDBA74" intensity={14} distance={12} />
          <pointLight position={[-1.5, 2.6, 0.5]} color="#EF4444" intensity={8} distance={10} />
        </group>
      )}

      {/* ====================================================================
       * 29. CASTLE COURTYARD ANALOGY (L17 Catching Golden Arrows -> FOR SALE)
       * ==================================================================== */}
      {environment === "castle_courtyard_analogy" && (
        <group>
          {/* Sunlit Grassy Courtyard & Cobblestone Path */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[40, 40]} />
            <meshStandardMaterial color="#65A30D" roughness={0.92} />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0.2]}>
            <planeGeometry args={[4.4, 14]} />
            <meshStandardMaterial color="#64748B" roughness={0.9} />
          </mesh>
          {/* Castle Stone Battlements in Background + Heraldic Banners */}
          {[-4.5, -2.5, -0.5, 1.5, 3.5].map((bx, i) => (
            <group key={i} position={[bx, 1.6, -5.8]}>
              <mesh>
                <boxGeometry args={[1.95, 3.2, 0.9]} />
                <meshStandardMaterial color="#475569" roughness={0.9} />
              </mesh>
              <mesh position={[0, 2.0, 0]}>
                <boxGeometry args={[1.05, 0.85, 0.92]} />
                <meshStandardMaterial color="#64748B" roughness={0.88} />
              </mesh>
              {i % 2 === 1 && (
                <mesh position={[0, 0.4, 0.48]}>
                  <boxGeometry args={[0.7, 1.55, 0.04]} />
                  <meshStandardMaterial color={i === 1 ? "#B91C1C" : "#FACC15"} roughness={0.7} />
                </mesh>
              )}
            </group>
          ))}
          <ExportCrate3D position={[-2.0, 0, 2.3]} rotationY={0.25} stampText="FREE" />
          {/* Wooden FOR SALE Stand Loaded with Golden Arrows */}
          <ForSaleStand3D position={[0.82, 0, 0.15]} rotationY={-0.32} />
          {/* 3 Glowing Golden Arrows Arcing Mid-Air Toward Hero Soldier */}
          {[0, 1, 2].map((ai) => {
            const p = (shotProgress * 1.4 + ai * 0.28) % 1.0;
            const az = -3.4 + p * 3.8;
            const ay = 1.45 + Math.sin(p * Math.PI) * 1.35;
            const ax = -0.75 + ai * 0.35 + (1 - p) * 0.25;
            return (
              <group key={ai} position={[ax, ay, az]} rotation={[Math.PI * 0.42 + (p - 0.5) * 0.5, 0, 0]}>
                <mesh>
                  <cylinderGeometry args={[0.024, 0.024, 0.85, 8]} />
                  <meshBasicMaterial color="#FACC15" />
                </mesh>
                <mesh position={[0, 0.45, 0]}>
                  <coneGeometry args={[0.06, 0.14, 6]} />
                  <meshBasicMaterial color="#FEF08A" />
                </mesh>
              </group>
            );
          })}
          <pointLight position={[0, 5.5, 4.5]} color="#FEF08A" intensity={18} distance={22} />
        </group>
      )}

      {/* ====================================================================
       * 30. HOOK #2 PLUNGER & PROFIT ROCKET STAGE (L1 Hook, L18 Loop, Thumbnail)
       * ==================================================================== */}
      {environment === "hook_plunger_scale" && (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[18, 18]} />
            <meshStandardMaterial color="#3B1508" roughness={0.86} />
          </mesh>
          {/* Brick Industrial Back Wall & Diagonal Steel Pilasters */}
          <mesh position={[0, 3.2, -4.2]}>
            <boxGeometry args={[16, 7.2, 0.4]} />
            <meshStandardMaterial color="#6C2610" roughness={0.9} />
          </mesh>
          {[-3.2, 0, 3.2].map((bx, i) => (
            <mesh key={i} position={[bx, 3.2, -3.95]}>
              <boxGeometry args={[0.52, 6.8, 0.3]} />
              <meshStandardMaterial color="#451A03" roughness={0.92} />
            </mesh>
          ))}
          <PanedFactoryWindow3D position={[-1.65, 3.55, -3.98]} size={[1.6, 1.35]} paneColor="#38BDF8" />
          <PanedFactoryWindow3D position={[1.65, 3.55, -3.98]} size={[1.6, 1.35]} paneColor="#FDE68A" />
          <WarmWallSconce3D position={[-2.4, 2.45, -3.85]} />
          <WarmWallSconce3D position={[2.4, 2.45, -3.85]} />
          <WarehouseManifestBoard3D position={[0.0, 2.75, -3.9]} scale={0.92} />
          {/* Background Barrels & Stacks */}
          <WoodenBarrel3D position={[-2.2, 0, -2.2]} label="15¢" />
          <WoodenBarrel3D position={[0.05, 0, -2.0]} label="BROMINE" labelFg="#1E3A8A" />
          <WoodenBarrel3D position={[2.15, 0, -2.1]} label="IMPORT" />
          <WoodenBarrel3D position={[1.95, 1.12, -2.1]} label="27¢" labelFg="#047857" />

          {/* Left: Crimson PRICE CUT (15c) Plunger */}
          <PriceCutPlunger3D
            position={[-0.78, 0, 0.35]}
            scale={1.06}
            shotStartFrame={shot.startFrame}
            shotEndFrame={shot.endFrame}
          />
          {/* Right: Soaring Glowing Golden PROFIT Rocket Arrow & Barrels */}
          <ProfitArrowRocket3D
            position={[1.08, 0, -0.25]}
            scale={1.06}
            shotStartFrame={shot.startFrame}
            shotEndFrame={shot.endFrame}
          />
          <WoodenBarrel3D position={[0.38, 0, 0.55]} rotationY={0.12} scale={0.95} label="IMPORT" />
          <CashStackPile3D position={[0.38, 1.07, 0.55]} scale={1.15} stacks={6} seed="hk-cash" />

          {/* Foreground Lens Parallax Props (Crate & Barrel Corners) */}
          <WoodenBarrel3D position={[-2.15, 0, 2.35]} rotationY={0.28} label="15¢" />
          <ExportCrate3D position={[2.15, 0, 2.35]} rotationY={-0.3} stampText="27¢" />

          {/* Dramatic Dual Tension Lighting: Crimson Plunger Key + Gold Profit Glory */}
          <pointLight position={[-1.4, 2.8, 1.5]} color="#F87171" intensity={18} distance={12} />
          <pointLight position={[1.4, 3.6, 1.8]} color="#FACC15" intensity={24} distance={14} decay={1.3} />
          <pointLight position={[0, 3.4, -2.4]} color="#38BDF8" intensity={11} distance={12} />
        </group>
      )}

      {/* ====================================================================
       * 31. HOOK CUT-MORE EXECUTIVE DESK (Shot 1 Opener, Shot 18 Finale, Thumbnail)
       * ==================================================================== */}
      {environment === "hook_cut_more_office" && (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[18, 18]} />
            <meshStandardMaterial color="#2D160B" roughness={0.8} />
          </mesh>
          {/* Mahogany Wood-Paneled Executive Wall & Dark Walnut Pilasters */}
          <mesh position={[0, 3.2, -3.9]}>
            <boxGeometry args={[15, 7.2, 0.35]} />
            <meshStandardMaterial color="#451A03" roughness={0.78} />
          </mesh>
          {[-3.4, 0, 3.4].map((px, i) => (
            <mesh key={i} position={[px, 3.2, -3.68]}>
              <boxGeometry args={[0.42, 6.8, 0.22]} />
              <meshStandardMaterial color="#240E04" roughness={0.8} />
            </mesh>
          ))}
          <PanedFactoryWindow3D position={[-1.85, 3.55, -3.7]} size={[1.7, 1.45]} paneColor="#FDE68A" />
          <PanedFactoryWindow3D position={[1.85, 3.55, -3.7]} size={[1.7, 1.45]} paneColor="#38BDF8" />
          <WarmWallSconce3D position={[-2.8, 2.35, -3.65]} />
          <WarmWallSconce3D position={[2.8, 2.35, -3.65]} />
          <ExecutivePriceBoard3D position={[-1.45, 2.15, -3.62]} rotationY={0.08} scale={0.88} />

          {/* Background Barrels & Stock Crates */}
          <WoodenBarrel3D position={[-2.25, 0, -2.1]} label="15¢" />
          <WoodenBarrel3D position={[2.2, 0, -2.0]} label="27¢" labelFg="#047857" />

          {/* Center Warm Balsa-Wood Desk Clear Below Boss & Dow Faces */}
          <BoardroomTable3D position={[0.0, 0, 0.56]} hideInkwell woodColor="#C97A40" />

          {/* Hero Sliding "CUT MORE!" Note Gliding From Dow Toward Fuming Boss */}
          <CutMoreNote3D
            position={[-0.18, 0.93, 0.92]}
            scale={1.08}
            shotStartFrame={shot.startFrame}
            shotEndFrame={shot.endFrame}
            slideActive={shot.id.includes("l01")}
          />

          {/* Right Side Behind Dow: Glowing Golden Coin Stack + Rising PROFIT Arrow Rocket */}
          <CashStackPile3D position={[0.82, 0.93, 0.52]} scale={1.12} stacks={6} seed="hook-cash" />
          <ProfitArrowRocket3D
            position={[0.96, 0, -0.72]}
            scale={1.02}
            shotStartFrame={shot.startFrame}
            shotEndFrame={shot.endFrame}
          />

          {/* Foreground Lens Parallax Props Near Camera Edge */}
          <WoodenBarrel3D position={[-2.05, 0, 2.28]} rotationY={0.32} label="15¢" />
          <ExportCrate3D position={[2.05, 0, 2.28]} rotationY={-0.32} stampText="CUT!" />

          {/* High-Contrast Golden-Amber Key Lighting + Deep Teal Rim Light */}
          <pointLight position={[1.2, 3.5, 2.5]} color="#FDE047" intensity={28} distance={16} decay={1.25} />
          <pointLight position={[-1.4, 2.9, 2.2]} color="#FB923C" intensity={18} distance={14} decay={1.3} />
          <pointLight position={[0.0, 3.4, -2.2]} color="#38BDF8" intensity={15} distance={14} />
        </group>
      )}

      {/* ====================================================================
       * 32. CARTEL TRADING OFFICE (Shot 9 Dimmed 3D Backdrop Under Newspaper)
       * ==================================================================== */}
      {environment === "cartel_trading_office" && (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[16, 16]} />
            <meshStandardMaterial color="#1F1008" roughness={0.85} />
          </mesh>
          <mesh position={[0, 3.2, -3.6]}>
            <boxGeometry args={[14, 7, 0.35]} />
            <meshStandardMaterial color="#351609" roughness={0.85} />
          </mesh>
          <PanedFactoryWindow3D position={[1.95, 3.2, -3.38]} size={[1.7, 1.55]} paneColor="#1E3A8A" />
          <ExecutivePriceBoard3D position={[-1.35, 2.35, -3.35]} rotationY={0.12} scale={1.05} />
          <WarmWallSconce3D position={[-2.75, 2.6, -3.35]} />
          <BoardroomTable3D position={[0, 0, 0.25]} bounceInkwell />
          {/* Scattered Red-ink Export Ledgers on Table */}
          <ExportCrate3D position={[-1.85, 0, 2.05]} rotationY={0.25} stampText="LOSS" />
          <WoodenBarrel3D position={[1.95, 0, 2.05]} label="10.5¢" />
          <pointLight position={[0.2, 3.2, 1.8]} color="#F59E0B" intensity={14} distance={12} />
          <pointLight position={[0, 3.6, -2.0]} color="#EF4444" intensity={9} distance={12} />
        </group>
      )}

      {/* ====================================================================
       * 33. MODULAR GENRE ROOM KITS (Zero Blank Gray Squares, Scoped Props)
       * ==================================================================== */}
      {(environment === "lab" ||
        environment === "executive_office" ||
        environment === "warehouse_dock" ||
        environment === "trading_floor" ||
        environment === "courtroom" ||
        environment === "street_alley") && (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[18, 18]} />
            <meshStandardMaterial
              color={
                environment === "warehouse_dock" || environment === "street_alley"
                  ? "#1E293B"
                  : environment === "lab"
                    ? "#334155"
                    : "#2D160B"
              }
              roughness={0.85}
            />
          </mesh>

          {/* Back Timber/Brick Dressed Wall + Paned Windows + Sconces */}
          {environment !== "warehouse_dock" && (
            <group>
              <mesh position={[0, 3.2, -3.8]}>
                <boxGeometry args={[15, 7.0, 0.35]} />
                <meshStandardMaterial
                  color={
                    environment === "lab"
                      ? "#475569"
                      : environment === "courtroom"
                        ? "#5C2A12"
                        : "#451A03"
                  }
                  roughness={0.82}
                />
              </mesh>
              <PanedFactoryWindow3D position={[-2.0, 3.45, -3.58]} size={[1.7, 1.45]} paneColor="#FDE68A" />
              <PanedFactoryWindow3D position={[2.0, 3.45, -3.58]} size={[1.7, 1.45]} paneColor="#7DD3FC" />
              <WarmWallSconce3D position={[-3.1, 2.35, -3.54]} />
              <WarmWallSconce3D position={[3.1, 2.35, -3.54]} />
            </group>
          )}

          {/* Genre-Scoped Signature Props (Chalkboard STRICTLY in lab!) */}
          {environment === "lab" && (
            <group>
              <WallFormulaBoard3D position={[0, 2.02, -3.56]} />
              <LabApothecaryShelf3D position={[-2.2, 1.35, -2.9]} />
              <ChemLabBench3D position={[0, 0, 0.3]} />
              <pointLight position={[0.4, 3.3, 1.8]} color="#FEF3C7" intensity={18} distance={14} />
            </group>
          )}

          {environment === "executive_office" && (
            <group>
              <ExecutivePriceBoard3D position={[-1.4, 2.18, -3.54]} scale={0.9} />
              <BoardroomTable3D position={[0, 0, 0.56]} hideInkwell woodColor="#C97A40" />
              <CashStackPile3D position={[0.92, 0.93, 0.45]} stacks={5} seed="kit-exec-cash" />
              <pointLight position={[1.0, 3.4, 2.3]} color="#FDE047" intensity={24} distance={15} />
              <pointLight position={[-1.2, 2.8, 1.8]} color="#FB923C" intensity={15} distance={13} />
            </group>
          )}

          {environment === "warehouse_dock" && (
            <group>
              <WaterPlane3D y={-0.35} color="#0F172A" />
              <HarborPierAndCrane3D position={[0, 0, -4.6]} />
              <WarehouseManifestBoard3D position={[1.5, 2.3, -3.2]} />
              <WoodenBarrel3D position={[-1.35, 0, -1.6]} label="15¢" />
              <ExportCrate3D position={[1.35, 0, -1.4]} stampText="IMPORT" />
              <pointLight position={[0, 3.8, 2.4]} color="#BAE6FD" intensity={16} distance={14} />
            </group>
          )}

          {environment === "trading_floor" && (
            <group>
              <ExecutivePriceBoard3D position={[0, 2.25, -3.52]} scale={1.1} />
              <BoardroomTable3D position={[0, 0, 0.3]} bounceInkwell />
              <pointLight position={[0, 3.2, 1.8]} color="#F59E0B" intensity={16} distance={13} />
              <pointLight position={[0, 3.5, -2.0]} color="#EF4444" intensity={10} distance={12} />
            </group>
          )}

          {environment === "courtroom" && (
            <group>
              <BoardroomTable3D position={[0, 0, 0.35]} woodColor="#7C2D12" />
              <WoodenBarrel3D position={[-1.9, 0, -2.2]} label="EVIDENCE" />
              <pointLight position={[0.5, 3.4, 2.2]} color="#FDE68A" intensity={20} distance={14} />
            </group>
          )}

          {environment === "street_alley" && (
            <group>
              <StreetGasLamp3D position={[-1.1, 0, 1.2]} />
              <WoodenBarrel3D position={[1.4, 0, -1.5]} label="CARGO" />
              <pointLight position={[-1.1, 3.2, 1.4]} color="#FDE68A" intensity={18} distance={14} />
            </group>
          )}
        </group>
      )}

      {/* ====================================================================
       * 34. EP03 TIM'S SMALL GARAGE INTERIOR (L1 Tag Slap, L20 Hero Callback)
       * ==================================================================== */}
      {environment === "tim_garage_interior" && (
        <group>
          {/* Warm Timber Garage Deck & Plank Floor */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[16, 16]} />
            <meshStandardMaterial color="#8B5A2B" roughness={0.85} />
          </mesh>
          {/* Warm Amber Wood-Planked Back & Side Walls */}
          <mesh position={[0, 3.2, -3.5]}>
            <boxGeometry args={[14, 7.0, 0.35]} />
            <meshStandardMaterial color="#78350F" roughness={0.84} />
          </mesh>
          <mesh position={[-4.5, 3.2, 0]} rotation={[0, Math.PI / 2, 0]}>
            <boxGeometry args={[12, 7.0, 0.35]} />
            <meshStandardMaterial color="#5C2D16" roughness={0.86} />
          </mesh>
          <mesh position={[4.5, 3.2, 0]} rotation={[0, -Math.PI / 2, 0]}>
            <boxGeometry args={[12, 7.0, 0.35]} />
            <meshStandardMaterial color="#5C2D16" roughness={0.86} />
          </mesh>
          {/* Timber Wall Beams & Warm Workshop Window */}
          {[-2.8, 0, 2.8].map((px, i) => (
            <mesh key={i} position={[px, 3.2, -3.3]}>
              <boxGeometry args={[0.32, 6.8, 0.18]} />
              <meshStandardMaterial color="#451A03" roughness={0.88} />
            </mesh>
          ))}
          <PanedFactoryWindow3D position={[1.75, 3.25, -3.3]} size={[1.75, 1.45]} paneColor="#FDE68A" />
          <WarmWallSconce3D position={[-2.4, 2.45, -3.28]} />
          <WarmWallSconce3D position={[2.4, 2.45, -3.28]} />
          {/* Mechanic Workbench + Pegboard Wrenches (matches thumbnail left background) */}
          <GarageWorkbench3D position={[-1.55, 0, -2.55]} rotationY={0.18} />
          {/* Center-Right Stack of 4 Chunky Rubber Tires with Bright Yellow $200 -> $9 Tag */}
          <TireStack3D
            position={[0.42, 0, 0.22]}
            count={4}
            scale={1.0}
            withPriceTag
            tagSwing={shot.id.includes("l01")}
            shotStartFrame={shot.startFrame}
          />
          {/* Spare Tire & Crate Props */}
          <ChunkyTire3D position={[-2.2, 0.55, -0.8]} rotation={[0.1, 0.5, 0]} scale={0.95} />
          <ExportCrate3D position={[2.1, 0, -1.9]} rotationY={-0.3} stampText="5 MAX" />
          <pointLight position={[0, 3.8, 1.8]} color="#FDE68A" intensity={24} distance={14} decay={1.3} />
          <pointLight position={[-1.4, 2.8, -1.6]} color="#FB923C" intensity={14} distance={12} />
        </group>
      )}

      {/* ====================================================================
       * 35. EP03 TIM'S GARAGE EXTERIOR (L3 Receipt Clue, L7 Mob, L16 Sunset Toast)
       * ==================================================================== */}
      {environment === "tim_garage_exterior" && (
        <group>
          {/* Sidewalk Curb & Street Asphalt */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[22, 22]} />
            <meshStandardMaterial color="#1E293B" roughness={0.92} />
          </mesh>
          <mesh position={[0, 0.08, -1.4]}>
            <boxGeometry args={[18, 0.16, 4.2]} />
            <meshStandardMaterial color="#64748B" roughness={0.88} />
          </mesh>
          {/* Modest Single-Bay Red-Brick & Timber Shop Facade */}
          <mesh position={[0, 2.8, -3.2]}>
            <boxGeometry args={[8.6, 5.8, 2.2]} />
            <meshStandardMaterial color="#7C2D12" roughness={0.88} />
          </mesh>
          <mesh position={[0, 4.75, -2.0]}>
            <boxGeometry args={[8.9, 0.6, 0.45]} />
            <meshStandardMaterial color="#451A03" roughness={0.85} />
          </mesh>
          {/* Rusty Locked Metal Garage Shutter Bay on Left */}
          <group position={[-1.55, 1.45, -2.05]}>
            <mesh>
              <boxGeometry args={[3.1, 2.7, 0.14]} />
              <meshStandardMaterial color="#475569" metalness={0.45} roughness={0.62} />
            </mesh>
            <mesh scale={[1.03, 1.03, 1.3]}>
              <boxGeometry args={[3.1, 2.7, 0.14]} />
              <meshBasicMaterial color={OUTLINE} side={THREE.BackSide} />
            </mesh>
            {[-0.9, -0.3, 0.3, 0.9].map((ry, i) => (
              <mesh key={i} position={[0, ry, 0.09]}>
                <boxGeometry args={[3.0, 0.08, 0.04]} />
                <meshStandardMaterial color="#334155" />
              </mesh>
            ))}
            {/* Heavy Iron Deadbolt Bar Across Locked Door */}
            <mesh position={[0, -0.15, 0.14]}>
              <boxGeometry args={[2.6, 0.14, 0.08]} />
              <meshStandardMaterial color="#92400E" metalness={0.5} roughness={0.5} />
            </mesh>
          </group>
          {/* Front Glass Entry Door on Right with Brass Deadbolt & Glowing Yellow Receipt Clue! */}
          <group position={[1.25, 1.45, -2.05]}>
            <mesh>
              <boxGeometry args={[1.45, 2.7, 0.12]} />
              <meshStandardMaterial color="#451A03" roughness={0.8} />
            </mesh>
            {/* Paned Glass Upper Half */}
            <mesh position={[0, 0.38, 0.07]}>
              <planeGeometry args={[1.05, 1.45]} />
              <meshBasicMaterial color={sunriseP > 0.5 ? "#FDBA74" : "#BAE6FD"} />
            </mesh>
            {/* Brass Deadbolt Lock */}
            <mesh position={[-0.52, -0.05, 0.11]}>
              <boxGeometry args={[0.16, 0.12, 0.08]} />
              <meshStandardMaterial color="#FACC15" metalness={0.65} />
            </mesh>
            {/* Bright Yellow Receipt Taped Flat on Front Glass (clear above bottom 690px) */}
            <YellowReceiptClue3D
              position={[0.02, 0.38, 0.11]}
              scale={1.08}
              highlightPulse={shot.id.includes("l03") || shot.id.includes("l07")}
            />
          </group>
          {/* Street Lamp & Foreground Tires */}
          <StreetGasLamp3D position={[-3.2, 0, -0.4]} />
          <TireStack3D position={[2.65, 0, -1.35]} count={2} scale={0.85} />
          <pointLight
            position={[0.4, 3.6, 1.8]}
            color={sunriseP > 0.5 ? "#FDBA74" : "#FEF08A"}
            intensity={sunriseP > 0.5 ? 26 : 18}
            distance={16}
          />
        </group>
      )}

      {/* ====================================================================
       * 36. EP03 MEGA-TIRE SHOWROOM (L4 Spit, L5-6 Mock, L9 Split, L10 Phones, L14 Explode)
       * ==================================================================== */}
      {environment === "mega_tire_showroom" && (
        <group>
          {/* Polished Black & White Checkered Tile Floor */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[18, 18]} />
            <meshStandardMaterial color="#1E293B" roughness={0.45} metalness={0.2} />
          </mesh>
          {[-2, -1, 0, 1, 2].map((gx) =>
            [-2, -1, 0, 1, 2].map((gz) =>
              (gx + gz) % 2 === 0 ? (
                <mesh
                  key={`${gx}-${gz}`}
                  rotation={[-Math.PI / 2, 0, 0]}
                  position={[gx * 1.4, 0.01, gz * 1.4]}
                >
                  <planeGeometry args={[1.36, 1.36]} />
                  <meshStandardMaterial color="#E2E8F0" roughness={0.38} />
                </mesh>
              ) : null
            )
          )}
          {/* Flashy Showroom Back Wall with Wide Street Window Looking Across to Tim's Shop */}
          <mesh position={[0, 0.7, -3.5]}>
            <boxGeometry args={[14, 1.4, 0.35]} />
            <meshStandardMaterial color="#334155" roughness={0.65} />
          </mesh>
          <mesh position={[0, 4.1, -3.5]}>
            <boxGeometry args={[14, 1.8, 0.35]} />
            <meshStandardMaterial color="#1E293B" roughness={0.65} />
          </mesh>
          {[-3.4, 3.4].map((wx, i) => (
            <mesh key={i} position={[wx, 2.5, -3.5]}>
              <boxGeometry args={[2.6, 2.4, 0.35]} />
              <meshStandardMaterial color="#334155" roughness={0.65} />
            </mesh>
          ))}
          {/* Gold Trim Pillars Framing Showroom Window */}
          {[-2.1, 2.1].map((px, i) => (
            <mesh key={i} position={[px, 2.4, -3.28]}>
              <cylinderGeometry args={[0.14, 0.16, 4.8, 12]} />
              <meshStandardMaterial color="#FACC15" metalness={0.65} roughness={0.28} />
            </mesh>
          ))}
          {/* Across-the-Street Streetlight & Tim's Tiny Garage Seen Through Left Side of Showroom Window */}
          <group position={[-1.75, 0, -6.8]} scale={0.78}>
            <mesh position={[0, 1.45, -1.6]}>
              <boxGeometry args={[3.6, 2.9, 1.8]} />
              <meshStandardMaterial color="#7C2D12" roughness={0.9} />
            </mesh>
            <mesh position={[0, 1.15, -0.65]}>
              <planeGeometry args={[1.55, 1.55]} />
              <meshBasicMaterial color="#FDE68A" />
            </mesh>
            <mesh position={[0, 3.05, -0.68]}>
              <boxGeometry args={[3.8, 0.35, 0.35]} />
              <meshStandardMaterial color="#451A03" />
            </mesh>
            {shot.id.includes("l09") && (
              <FoldingChair3D position={[0.45, 0, 0.9]} rotationY={0.22} />
            )}
          </group>
          {/* Sleek Mega-Tire Showroom Neon Header Banner & Tire Displays Behind Rex */}
          <mesh position={[0, 3.45, -3.28]}>
            <boxGeometry args={[3.9, 0.62, 0.14]} />
            <meshStandardMaterial color="#0F172A" roughness={0.5} />
          </mesh>
          <mesh position={[0, 3.45, -3.19]}>
            <boxGeometry args={[3.6, 0.10, 0.04]} />
            <meshBasicMaterial color="#FACC15" />
          </mesh>
          {/* Showroom Tire Display Rack on Right Side */}
          <TireStack3D position={[2.1, 0, -1.8]} count={3} scale={0.95} />
          <WarmWallSconce3D position={[-2.6, 2.9, -3.25]} />
          <WarmWallSconce3D position={[2.6, 2.9, -3.25]} />
          {/* Compact Golden Cash Register Counter (clear below Rex's chin/chest, explodes on L14!) */}
          <GoldenRegister3D
            position={
              shot.id.includes("l09")
                ? [0.32, 0, 0.16]
                : shot.id.includes("l10")
                  ? [0.65, 0, -0.05]
                  : shot.id.includes("l14")
                    ? [-0.15, 0, 0.28]
                    : [1.55, 0, -0.55]
            }
            rotationY={
              shot.id.includes("l09") || shot.id.includes("l10")
                ? -0.25
                : shot.id.includes("l14")
                  ? 0.12
                  : -0.45
            }
            exploding={shot.id.includes("l14")}
            shotStartFrame={shot.startFrame}
          />
          {/* Crisp Caramel Coffee Spit-Take Spray Diagonal Right (eyes unobstructed) */}
          {shot.id.includes("l04") && (
            <CoffeeSpitSpray3D origin={[0.04, 1.32, 0.34]} shotStartFrame={shot.startFrame} />
          )}
          <pointLight position={[0, 3.9, 2.2]} color="#FEF9C3" intensity={24} distance={15} />
          <pointLight position={[0, 3.0, -5.5]} color="#FDBA74" intensity={12} distance={12} />
        </group>
      )}

      {/* ====================================================================
       * 37. EP03 MEGA-TIRE ROOFTOP (L12 Crowbar Billboard, L13 Trap Snaps Shut)
       * ==================================================================== */}
      {environment === "mega_tire_rooftop" && (
        <group>
          {/* Gravel Rooftop Deck & Concrete Parapet */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[16, 16]} />
            <meshStandardMaterial color="#334155" roughness={0.92} />
          </mesh>
          <mesh position={[0, 0.45, 2.8]}>
            <boxGeometry args={[12, 0.9, 0.4]} />
            <meshStandardMaterial color="#475569" roughness={0.88} />
          </mesh>
          {/* Metal HVAC Rooftop Unit & Service Ladder */}
          <mesh position={[-2.1, 0.55, -1.8]}>
            <boxGeometry args={[1.4, 1.1, 1.2]} />
            <meshStandardMaterial color="#64748B" metalness={0.45} roughness={0.5} />
          </mesh>
          <group position={[1.15, 0, 0.65]}>
            {[-0.25, 0.25].map((lx, i) => (
              <mesh key={i} position={[lx, 1.2, 0]}>
                <cylinderGeometry args={[0.04, 0.04, 2.4, 8]} />
                <meshStandardMaterial color="#CBD5E1" metalness={0.65} />
              </mesh>
            ))}
            {[0.4, 0.9, 1.4, 1.9].map((ly, i) => (
              <mesh key={i} position={[0, ly, 0]} rotation={[0, 0, Math.PI / 2]}>
                <cylinderGeometry args={[0.028, 0.028, 0.52, 6]} />
                <meshStandardMaterial color="#94A3B8" metalness={0.65} />
              </mesh>
            ))}
          </group>
          {/* Distant Illuminated City Skyline Silhouettes Behind Rooftop (zero empty black night void!) */}
          {[
            [-4.6, 2.8, -6.5, 1.8, 5.6],
            [-2.4, 3.6, -7.8, 2.1, 7.2],
            [0.2, 3.1, -8.5, 2.4, 6.2],
            [2.8, 3.8, -7.4, 2.0, 7.6],
            [4.9, 2.6, -6.8, 1.9, 5.2],
          ].map(([bx, by, bz, bw, bh], bi) => (
            <group key={`sky-${bi}`} position={[bx, by, bz]}>
              <mesh>
                <boxGeometry args={[bw, bh, 1.4]} />
                <meshStandardMaterial color={bi % 2 === 0 ? "#0F172A" : "#1E293B"} roughness={0.9} />
              </mesh>
              {[-0.45, 0.45].map((wx, wi) =>
                [0.4, 1.1, 1.8].map((wy, wj) => (
                  <mesh key={`w-${wi}-${wj}`} position={[wx, wy, 0.72]}>
                    <planeGeometry args={[0.26, 0.34]} />
                    <meshBasicMaterial color={(bi + wi + wj) % 2 === 0 ? "#FDE68A" : "#38BDF8"} />
                  </mesh>
                ))
              )}
            </group>
          ))}
          {/* Giant Neon Billboard: WE MATCH ANY LOCAL RECEIPT! */}
          <NeonBillboard3D position={[-0.08, 0.25, -1.45]} sparking={shot.id.includes("l12")} />
          {/* Flying 3D Sweat Beads on Rex (L12) */}
          {shot.id.includes("l12") && <SweatBeads3D origin={[0.62, 1.38, -0.35]} />}
          <pointLight position={[0, 3.8, 2.5]} color="#BAE6FD" intensity={18} distance={16} />
          <pointLight position={[0, 2.5, -0.4]} color="#EF4444" intensity={12} distance={10} />
        </group>
      )}

      {/* ====================================================================
       * 38. EP03 MEGA-TIRE SHUTTERED (L15 Steel Shutters Crash Down + Curb Slump)
       * ==================================================================== */}
      {environment === "mega_tire_shuttered" && (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[20, 20]} />
            <meshStandardMaterial color="#1E293B" roughness={0.92} />
          </mesh>
          <mesh position={[0, 0.08, -0.8]}>
            <boxGeometry args={[18, 0.16, 4.0]} />
            <meshStandardMaterial color="#64748B" roughness={0.86} />
          </mesh>
          <SteelShutterGate3D
            position={[0, 0.16, -2.4]}
            shotStartFrame={shot.startFrame}
            shotEndFrame={shot.endFrame}
          />
          <StreetGasLamp3D position={[-2.8, 0.16, 0.2]} />
          <TireStack3D position={[2.4, 0.16, -0.6]} count={2} scale={0.85} />
          <pointLight position={[0, 4.2, 2.4]} color="#FDE68A" intensity={18} distance={16} />
        </group>
      )}

      {/* ====================================================================
       * 39. EP03 TIM VS REX SILHOUETTES (L19 Dimmed 3D Backdrop Under Chart)
       * ==================================================================== */}
      {environment === "tim_vs_rex_silhouettes" && (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[22, 22]} />
            <meshStandardMaterial color="#0F172A" roughness={0.92} />
          </mesh>
          {/* Across-Street Asphalt Strip & Illuminated City Horizon Behind Silhouettes */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, -1.6]}>
            <planeGeometry args={[12, 2.2]} />
            <meshStandardMaterial color="#1E293B" roughness={0.95} />
          </mesh>
          {/* Left: Tim's Cozy Lit Tiny Garage */}
          <group position={[-1.22, 0, -2.55]} scale={0.56}>
            <mesh position={[0, 1.3, 0]}>
              <boxGeometry args={[3.2, 2.6, 2.4]} />
              <meshStandardMaterial color="#9A3412" roughness={0.85} />
            </mesh>
            <mesh position={[0, 1.1, 1.24]}>
              <planeGeometry args={[1.4, 1.2]} />
              <meshBasicMaterial color="#FDE68A" />
            </mesh>
            <TireStack3D position={[0.4, 0, 1.75]} count={3} scale={0.85} />
            <pointLight position={[0, 2.2, 1.8]} color="#FACC15" intensity={16} distance={8} />
          </group>
          {/* Right: Rex's Massive Shuttered Smoking Warehouse */}
          <group position={[1.18, 0, -2.95]} scale={0.60}>
            <SteelShutterGate3D
              position={[0, 0, 0]}
              shotStartFrame={shot.startFrame}
              shotEndFrame={shot.endFrame}
              slammedOnly
            />
            {Array.from({ length: 8 }).map((_, i) => {
              const p = ((frame * 0.055 + i * 0.125) % 1.0);
              return (
                <mesh
                  key={i}
                  position={[-0.95 + (i % 4) * 0.62, 3.6 + p * 3.1, 0.25]}
                  scale={0.9 + p * 1.45}
                >
                  <sphereGeometry args={[0.42, 8, 8]} />
                  <meshStandardMaterial
                    color={i % 2 === 0 ? "#64748B" : "#94A3B8"}
                    transparent
                    opacity={Math.max(0.15, 0.85 * (1 - p))}
                    roughness={0.95}
                  />
                </mesh>
              );
            })}
          </group>
          <pointLight position={[0, 4.0, 2.0]} color="#FDE68A" intensity={18} distance={16} />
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
