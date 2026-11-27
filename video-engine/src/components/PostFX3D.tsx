import React, { useEffect, useMemo } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";

const LemoGradeShader = {
  uniforms: {
    tDiffuse: { value: null },
    vignetteAmt: { value: 0.30 },
    warm: { value: 0.10 },
    contrast: { value: 0.16 },
    sat: { value: 1.08 },
  },
  vertexShader: `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: `
    varying vec2 vUv;
    uniform sampler2D tDiffuse;
    uniform float vignetteAmt;
    uniform float warm;
    uniform float contrast;
    uniform float sat;

    void main() {
      vec4 c = texture2D(tDiffuse, vUv);
      vec2 d = vUv - 0.5;
      d.x *= 1.15;
      float vig = 1.0 - vignetteAmt * smoothstep(0.32, 0.92, length(d));
      c.rgb *= vig;
      c.rgb *= mix(vec3(1.0), vec3(1.04, 1.01, 0.94), warm);
      float luma = dot(c.rgb, vec3(0.2126, 0.7152, 0.0722));
      c.rgb = mix(vec3(luma), c.rgb, sat);
      c.rgb = c.rgb * (1.0 + contrast) / (1.0 + contrast * c.rgb / (c.rgb + 0.6));
      gl_FragColor = c;
    }
  `,
};

interface PostFX3DProps {
  bloomStrength?: number;
  bloomThreshold?: number;
  vignetteAmt?: number;
}

export const PostFX3D: React.FC<PostFX3DProps> = ({
  bloomStrength = 0.24,
  bloomThreshold = 0.88,
  vignetteAmt = 0.28,
}) => {
  const { gl, scene, camera, size } = useThree();

  const composer = useMemo(() => {
    const w = Math.max(2, size.width);
    const h = Math.max(2, size.height);
    const rt = new THREE.WebGLRenderTarget(w, h, {
      samples: 4,
      type: THREE.HalfFloatType,
    });
    const comp = new EffectComposer(gl, rt);
    comp.setSize(w, h);

    const renderPass = new RenderPass(scene, camera);
    const bloomPass = new UnrealBloomPass(
      new THREE.Vector2(w, h),
      bloomStrength,
      0.42,
      bloomThreshold
    );
    const gradePass = new ShaderPass(LemoGradeShader);
    gradePass.uniforms.vignetteAmt.value = vignetteAmt;
    const outputPass = new OutputPass();

    comp.addPass(renderPass);
    comp.addPass(bloomPass);
    comp.addPass(gradePass);
    comp.addPass(outputPass);
    return comp;
  }, [gl, scene, camera, size.width, size.height, bloomStrength, bloomThreshold, vignetteAmt]);

  useEffect(() => {
    return () => {
      composer.dispose();
    };
  }, [composer]);

  useFrame(() => {
    composer.render();
  }, 1);

  return null;
};
