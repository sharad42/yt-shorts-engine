import React, { useLayoutEffect, useMemo, useRef } from "react";
import { random, useCurrentFrame } from "remotion";
import * as THREE from "three";
import { CrowdSpec } from "../types/scene";

interface Crowd3DProps {
  spec: CrowdSpec;
}

export const Crowd3D: React.FC<Crowd3DProps> = ({ spec }) => {
  const frame = useCurrentFrame();
  const bodyRef = useRef<THREE.InstancedMesh>(null);
  const headRef = useRef<THREE.InstancedMesh>(null);
  const helmRef = useRef<THREE.InstancedMesh>(null);
  const propRef = useRef<THREE.InstancedMesh>(null);
  const boatRef = useRef<THREE.InstancedMesh>(null);
  const lanternRef = useRef<THREE.InstancedMesh>(null);

  const items = useMemo(() => {
    const arr: Array<{ x: number; y: number; z: number; phase: number; scale: number; yaw: number }> = [];
    const cols = Math.max(1, Math.round(Math.sqrt(spec.count * (spec.spread[0] / spec.spread[1]))));
    const rows = Math.max(1, Math.ceil(spec.count / cols));

    for (let i = 0; i < spec.count; i++) {
      const col = i % cols;
      const row = Math.floor(i / cols);
      const nx = cols > 1 ? col / (cols - 1) - 0.5 : 0;
      const nz = rows > 1 ? row / (rows - 1) - 0.5 : 0;
      const jx = (random(`${spec.id}-${i}-x`) - 0.5) * (spec.spread[0] / Math.max(2, cols)) * 0.65;
      const jz = (random(`${spec.id}-${i}-z`) - 0.5) * (spec.spread[1] / Math.max(2, rows)) * 0.65;
      arr.push({
        x: spec.origin[0] + nx * spec.spread[0] + jx,
        y: spec.origin[1],
        z: spec.origin[2] + nz * spec.spread[1] + jz,
        phase: random(`${spec.id}-${i}-p`) * Math.PI * 2,
        scale: 0.9 + random(`${spec.id}-${i}-s`) * 0.18,
        yaw: (spec.facingY ?? 0) + (random(`${spec.id}-${i}-y`) - 0.5) * 0.25,
      });
    }
    return arr;
  }, [spec]);

  const colors = useMemo(() => {
    if (spec.type === "enemy_soldiers" || spec.type === "enemy_archers") {
      return { body: "#7F1D1D", head: "#FDE68A", helm: "#475569", prop: "#94A3B8" };
    }
    if (spec.type === "straw_dummies") {
      return { body: "#CA8A04", head: "#EAB308", helm: "#334155", prop: "#78350F" };
    }
    if (spec.type === "dutch_sailors") {
      return { body: "#1D4ED8", head: "#FAD6A5", helm: "#F8FAFC", prop: "#1E3A8A" };
    }
    if (spec.type === "dockworkers") {
      return { body: "#B45309", head: "#FAD6A5", helm: "#92400E", prop: "#FACC15" };
    }
    if (spec.type === "angry_drivers") {
      return { body: "#334155", head: "#FAD6A5", helm: "#1E293B", prop: "#FEF08A" };
    }
    return { body: "#1D4ED8", head: "#FDE68A", helm: "#94A3B8", prop: "#CBD5E1" };
  }, [spec.type]);

  useLayoutEffect(() => {
    const dummy = new THREE.Object3D();

    if (spec.type === "war_boats") {
      const bMesh = boatRef.current;
      const lMesh = lanternRef.current;
      if (!bMesh || !lMesh) return;
      items.forEach((it, idx) => {
        const bob = Math.sin(frame * 0.08 + it.phase) * 0.12;
        const roll = Math.sin(frame * 0.06 + it.phase) * 0.04;
        const driftZ = Math.sin(frame * 0.012) * 0.35;
        dummy.position.set(it.x, it.y + bob, it.z + driftZ);
        dummy.rotation.set(roll * 0.5, it.yaw, roll);
        dummy.scale.set(it.scale * 2.2, it.scale * 0.7, it.scale * 4.8);
        dummy.updateMatrix();
        bMesh.setMatrixAt(idx, dummy.matrix);

        dummy.position.set(it.x, it.y + bob + 0.9, it.z + driftZ + 2.1 * it.scale);
        dummy.rotation.set(0, 0, 0);
        dummy.scale.set(0.22, 0.28, 0.22);
        dummy.updateMatrix();
        lMesh.setMatrixAt(idx, dummy.matrix);
      });
      bMesh.instanceMatrix.needsUpdate = true;
      lMesh.instanceMatrix.needsUpdate = true;
      return;
    }

    const bMesh = bodyRef.current;
    const hMesh = headRef.current;
    const hlMesh = helmRef.current;
    const pMesh = propRef.current;
    if (!bMesh || !hMesh || !hlMesh) return;

    items.forEach((it, idx) => {
      const animBob =
        spec.type === "straw_dummies"
          ? Math.sin(frame * 0.08 + it.phase) * 0.04
          : spec.type === "dutch_sailors"
            ? Math.sin(frame * 0.09 + it.phase * 0.3) * 0.05
            : spec.type === "dockworkers"
              ? Math.abs(Math.sin(frame * 0.32 + it.phase)) * 0.24
              : spec.type === "angry_drivers"
                ? Math.abs(Math.sin(frame * 0.36 + it.phase)) * 0.14
                : Math.abs(Math.sin(frame * 0.22 + it.phase)) * 0.12;

      dummy.position.set(it.x, it.y + 0.56 * it.scale + animBob, it.z);
      dummy.rotation.set(0, it.yaw, 0);
      dummy.scale.set(it.scale * 1.15, it.scale, it.scale);
      dummy.updateMatrix();
      bMesh.setMatrixAt(idx, dummy.matrix);

      dummy.position.set(it.x, it.y + 1.24 * it.scale + animBob, it.z);
      dummy.rotation.set(spec.type === "dutch_sailors" ? -0.25 : 0, it.yaw, 0);
      dummy.scale.set(it.scale, it.scale, it.scale);
      dummy.updateMatrix();
      hMesh.setMatrixAt(idx, dummy.matrix);

      dummy.position.set(
        it.x,
        it.y + (spec.type === "dutch_sailors" || spec.type === "dockworkers" ? 1.46 : 1.44) * it.scale + animBob,
        it.z
      );
      dummy.rotation.set(spec.type === "dutch_sailors" ? -0.18 : 0, it.yaw, 0);
      dummy.scale.set(it.scale, it.scale, it.scale);
      dummy.updateMatrix();
      hlMesh.setMatrixAt(idx, dummy.matrix);

      if (pMesh) {
        if (spec.type === "dutch_sailors" || spec.type === "dockworkers" || spec.type === "angry_drivers") {
          dummy.position.set(0, -100, 0);
          dummy.scale.set(0.001, 0.001, 0.001);
        } else if (spec.impaledPerActor && spec.impaledPerActor > 0) {
          dummy.position.set(it.x, it.y + 0.85 * it.scale + animBob, it.z + 0.24);
          dummy.rotation.set(0.9, it.yaw, 0.2);
          dummy.scale.set(0.03, 0.6, 0.03);
        } else {
          dummy.position.set(it.x + 0.28, it.y + 1.18 * it.scale + animBob, it.z + 0.08);
          dummy.rotation.set(0.1, it.yaw, 0.04);
          dummy.scale.set(0.032, 1.75, 0.032);
        }
        dummy.updateMatrix();
        pMesh.setMatrixAt(idx, dummy.matrix);
      }
    });

    bMesh.instanceMatrix.needsUpdate = true;
    hMesh.instanceMatrix.needsUpdate = true;
    hlMesh.instanceMatrix.needsUpdate = true;
    if (pMesh) pMesh.instanceMatrix.needsUpdate = true;
  }, [frame, items, spec]);

  if (spec.type === "war_boats") {
    return (
      <group>
        <instancedMesh ref={boatRef} args={[undefined, undefined, items.length]}>
          <boxGeometry args={[1, 1, 1]} />
          <meshStandardMaterial color="#5C2D16" roughness={0.85} />
        </instancedMesh>
        <instancedMesh ref={lanternRef} args={[undefined, undefined, items.length]}>
          <boxGeometry args={[1, 1, 1]} />
          <meshBasicMaterial color="#FBBF24" />
        </instancedMesh>
      </group>
    );
  }

  return (
    <group>
      <instancedMesh ref={bodyRef} args={[undefined, undefined, items.length]}>
        <cylinderGeometry args={[0.24, 0.29, 0.88, 8]} />
        <meshStandardMaterial color={colors.body} roughness={0.8} />
      </instancedMesh>
      <instancedMesh ref={headRef} args={[undefined, undefined, items.length]}>
        <sphereGeometry args={[0.24, 10, 8]} />
        <meshStandardMaterial color={colors.head} roughness={0.8} />
      </instancedMesh>
      <instancedMesh ref={helmRef} args={[undefined, undefined, items.length]}>
        {spec.type === "dutch_sailors" ? (
          <cylinderGeometry args={[0.31, 0.26, 0.11, 12]} />
        ) : spec.type === "dockworkers" ? (
          <cylinderGeometry args={[0.4, 0.4, 0.05, 12]} />
        ) : spec.type === "angry_drivers" ? (
          <sphereGeometry args={[0.255, 12, 8, 0, Math.PI * 2, 0, Math.PI * 0.52]} />
        ) : (
          <coneGeometry args={[0.3, 0.22, 10]} />
        )}
        <meshStandardMaterial
          color={colors.helm}
          roughness={spec.type === "dutch_sailors" || spec.type === "dockworkers" || spec.type === "angry_drivers" ? 0.78 : 0.45}
          metalness={spec.type === "dutch_sailors" || spec.type === "dockworkers" || spec.type === "angry_drivers" ? 0.05 : 0.35}
        />
      </instancedMesh>
      <instancedMesh ref={propRef} args={[undefined, undefined, items.length]}>
        <cylinderGeometry args={[1, 1, 1, 6]} />
        <meshStandardMaterial color={colors.prop} roughness={0.5} />
      </instancedMesh>
    </group>
  );
};
