/**
 * Custom GLSL Shaders & Studio PMREM Environment for the Frank Meisler 3D Gallery
 *
 * - Studio museum PMREM environment map for photographic bronze, silver & gold IBL
 * - Custom onBeforeCompile PBR anisotropic brushed metal + per-piece patina shader
 * - Reflective dark obsidian gallery floor with soft blurred analytical reflections
 * - Warm spotlight pools & volumetric gallery light cones
 * - Faint floating gold air shimmer particles
 */

import * as THREE from 'three';

export const MAX_FLOOR_SPOTS = 32;

/**
 * Build a warm museum studio PMREM environment map with bright gallery walls,
 * warm track-light softboxes, and crisp specular hot-bars so cast bronze,
 * sterling silver, and 24K gold-plated reliefs gleam like fine gallery pieces.
 */
export function buildGalleryEnvironment(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileCubemapShader();

  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color(0x111014);

  // Warm museum interior enclosure
  const box = new THREE.Mesh(
    new THREE.BoxGeometry(14, 7, 14),
    new THREE.MeshBasicMaterial({ color: 0x383430, side: THREE.BackSide })
  );
  envScene.add(box);

  const addPanel = (w, h, color, pos, rot = [0, 0, 0]) => {
    const mesh = new THREE.Mesh(
      new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide })
    );
    mesh.position.set(pos[0], pos[1], pos[2]);
    mesh.rotation.set(rot[0], rot[1], rot[2]);
    envScene.add(mesh);
  };

  // Bright warm-ivory museum walls for broad soft metallic reflections
  addPanel(11, 3.6, new THREE.Color(1.45, 1.38, 1.28), [0, 2.0, -6.6], [0, 0, 0]);
  addPanel(11, 3.6, new THREE.Color(1.25, 1.18, 1.08), [0, 2.0, 6.6], [0, Math.PI, 0]);
  addPanel(11, 3.6, new THREE.Color(1.35, 1.26, 1.14), [-6.6, 2.0, 0], [0, Math.PI / 2, 0]);
  addPanel(11, 3.6, new THREE.Color(1.35, 1.26, 1.14), [6.6, 2.0, 0], [0, -Math.PI / 2, 0]);

  // Overhead warm museum track-light softboxes
  addPanel(8.5, 0.55, new THREE.Color(4.2, 3.35, 2.15), [0, 3.35, -2.6], [Math.PI / 2, 0, 0]);
  addPanel(8.5, 0.55, new THREE.Color(4.2, 3.35, 2.15), [0, 3.35, 2.6], [Math.PI / 2, 0, 0]);
  addPanel(0.55, 8.5, new THREE.Color(3.6, 2.85, 1.85), [-3.2, 3.35, 0], [Math.PI / 2, 0, 0]);
  addPanel(0.55, 8.5, new THREE.Color(3.6, 2.85, 1.85), [3.2, 3.35, 0], [Math.PI / 2, 0, 0]);

  // Crisp vertical specular hot-bars for razor-sharp metallic edge highlights
  addPanel(0.32, 3.4, new THREE.Color(5.8, 4.7, 3.1), [-4.6, 1.8, -4.6], [0, Math.PI / 4, 0]);
  addPanel(0.32, 3.4, new THREE.Color(5.8, 4.7, 3.1), [4.6, 1.8, -4.6], [0, -Math.PI / 4, 0]);
  addPanel(0.28, 3.4, new THREE.Color(4.8, 4.3, 3.6), [4.6, 1.8, 4.6], [0, -3 * Math.PI / 4, 0]);
  addPanel(0.28, 3.4, new THREE.Color(4.8, 4.3, 3.6), [-4.6, 1.8, 4.6], [0, 3 * Math.PI / 4, 0]);

  // Subtle cool-daylight skylight strip so sterling silver stays crisp & noble
  addPanel(3.4, 3.4, new THREE.Color(1.45, 1.62, 1.95), [0, 3.42, 0], [Math.PI / 2, 0, 0]);

  // Dark obsidian floor reflection in lower hemisphere
  addPanel(13.5, 13.5, new THREE.Color(0.08, 0.075, 0.07), [0, -3.4, 0], [-Math.PI / 2, 0, 0]);

  const rt = pmrem.fromScene(envScene, 0.028);
  pmrem.dispose();
  return rt.texture;
}

/**
 * Custom GLSL Brushed/Polished Anisotropic Metal with Subtle Patina Variation.
 * Built on MeshStandardMaterial + onBeforeCompile so full PBR shadows, ACESFilmic,
 * and PMREM environment reflections stay active at high frame rates.
 */
export function createGalleryMetalMaterial({
  color = 0xc5a664,
  metalness = 0.92,
  roughness = 0.26,
  patinaColor = 0x3b2a17,
  patinaStrength = 0.28,
  anisoStrength = 0.32,
  brushScale = 64.0,
  patinaSeed = 1.0,
  envMapIntensity = 1.35,
} = {}) {
  const mat = new THREE.MeshStandardMaterial({
    color,
    metalness,
    roughness,
    envMapIntensity,
  });

  const uniforms = {
    uPatinaColor: { value: new THREE.Color(patinaColor) },
    uPatinaStrength: { value: patinaStrength },
    uAnisoStrength: { value: anisoStrength },
    uBrushScale: { value: brushScale },
    uPatinaSeed: { value: patinaSeed },
  };
  mat.userData.shaderUniforms = uniforms;

  mat.customProgramCacheKey = () => 'fm-aniso-patina-metal-v1';

  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uPatinaColor = uniforms.uPatinaColor;
    shader.uniforms.uPatinaStrength = uniforms.uPatinaStrength;
    shader.uniforms.uAnisoStrength = uniforms.uAnisoStrength;
    shader.uniforms.uBrushScale = uniforms.uBrushScale;
    shader.uniforms.uPatinaSeed = uniforms.uPatinaSeed;

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
        varying vec3 vFmWorldPos;
        varying vec3 vFmLocalPos;
        varying vec3 vFmWorldNormal;`
      )
      .replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
        vFmLocalPos = position;
        vec4 fmWp = modelMatrix * vec4(transformed, 1.0);
        vFmWorldPos = fmWp.xyz;
        vFmWorldNormal = normalize(mat3(modelMatrix) * objectNormal);`
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
        uniform vec3 uPatinaColor;
        uniform float uPatinaStrength;
        uniform float uAnisoStrength;
        uniform float uBrushScale;
        uniform float uPatinaSeed;
        varying vec3 vFmWorldPos;
        varying vec3 vFmLocalPos;
        varying vec3 vFmWorldNormal;

        float fmHash31(vec3 p) {
          p = fract(p * 0.1031);
          p += dot(p, p.yzx + 33.33);
          return fract((p.x + p.y) * p.z);
        }

        float fmNoise3(vec3 p) {
          vec3 i = floor(p);
          vec3 f = fract(p);
          f = f * f * (3.0 - 2.0 * f);
          float n000 = fmHash31(i + vec3(0.0, 0.0, 0.0));
          float n100 = fmHash31(i + vec3(1.0, 0.0, 0.0));
          float n010 = fmHash31(i + vec3(0.0, 1.0, 0.0));
          float n110 = fmHash31(i + vec3(1.0, 1.0, 0.0));
          float n001 = fmHash31(i + vec3(0.0, 0.0, 1.0));
          float n101 = fmHash31(i + vec3(1.0, 0.0, 1.0));
          float n011 = fmHash31(i + vec3(0.0, 1.0, 1.0));
          float n111 = fmHash31(i + vec3(1.0, 1.0, 1.0));
          return mix(
            mix(mix(n000, n100, f.x), mix(n010, n110, f.x), f.y),
            mix(mix(n001, n101, f.x), mix(n011, n111, f.x), f.y),
            f.z
          );
        }`
      )
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
        // Per-piece organic patina: slightly deeper oxidation in recessed/downward facets
        vec3 fmP = vFmLocalPos * 14.0 + vec3(uPatinaSeed * 17.3, uPatinaSeed * 9.1, uPatinaSeed * 23.7);
        float fmPatNoise = fmNoise3(fmP) * 0.65 + fmNoise3(fmP * 2.7) * 0.35;
        vec3 fmN = normalize(vFmWorldNormal);
        float fmRecess = smoothstep(0.55, -0.55, fmN.y) * 0.65 + 0.35;
        float fmPatinaMask = clamp(fmPatNoise * fmRecess * uPatinaStrength, 0.0, 0.65);

        // Micro brushed-metal grain lines (anisotropic horizontal/circumferential brushing)
        float fmBrush = fmNoise3(vec3(vFmLocalPos.x * uBrushScale * 0.25, vFmLocalPos.y * uBrushScale, vFmLocalPos.z * uBrushScale * 0.25));
        diffuseColor.rgb = mix(diffuseColor.rgb, uPatinaColor, fmPatinaMask);
        diffuseColor.rgb *= (0.94 + 0.12 * fmBrush);`
      )
      .replace(
        '#include <roughnessmap_fragment>',
        `#include <roughnessmap_fragment>
        // Patinated recesses stay slightly more matte; brushed ridges stay crisply specular
        roughnessFactor = clamp(roughnessFactor + fmPatinaMask * 0.28 + (fmBrush - 0.5) * 0.08, 0.08, 0.85);`
      )
      .replace(
        '#include <dithering_fragment>',
        `// Subtle anisotropic museum track-light highlight streak & sculptural Fresnel glint
        vec3 fmViewDir = normalize(cameraPosition - vFmWorldPos);
        vec3 fmWn = normalize(vFmWorldNormal);
        vec3 fmRefUp = abs(fmWn.y) > 0.92 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
        vec3 fmTan = normalize(cross(fmRefUp, fmWn));
        vec3 fmLightDir = normalize(vec3(0.28, 0.88, 0.38));
        vec3 fmHalf = normalize(fmLightDir + fmViewDir);
        float fmTdH = dot(fmTan, fmHalf);
        float fmNdH = max(dot(fmWn, fmHalf), 0.0);
        float fmAnisoLobe = pow(max(0.0, 1.0 - fmTdH * fmTdH), 10.0) * pow(fmNdH, 16.0);
        float fmFresnel = pow(1.0 - max(dot(fmWn, fmViewDir), 0.0), 3.6);
        vec3 fmSheenCol = mix(vec3(1.0, 0.92, 0.74), diffuseColor.rgb * 1.45, 0.55);
        gl_FragColor.rgb += fmSheenCol * (fmAnisoLobe * uAnisoStrength * (1.0 - fmPatinaMask * 0.65) + fmFresnel * 0.065);
        #include <dithering_fragment>`
      );
  };

  return mat;
}

/**
 * Custom GLSL Reflective Dark Obsidian Gallery Floor with Soft Blurred Reflections.
 * Analytically computes blurred golden reflections of overhead track lights, walls,
 * and every illuminated sculpture plinth spotlight — fast on desktop and mobile.
 */
export function createGalleryFloorMaterial(roomWidth, roomDepth) {
  const spotPositions = [];
  for (let i = 0; i < MAX_FLOOR_SPOTS; i++) {
    spotPositions.push(new THREE.Vector4(0, 0, 0, 0)); // x, z, radius, intensity
  }

  return new THREE.ShaderMaterial({
    uniforms: {
      uRoomSize: { value: new THREE.Vector2(roomWidth, roomDepth) },
      uTime: { value: 0 },
      uSpotCount: { value: 0 },
      uSpots: { value: spotPositions },
      uBaseColor: { value: new THREE.Color(0x0b0b0e) },
      uGoldColor: { value: new THREE.Color(0xdcb86a) },
      uWallGlowColor: { value: new THREE.Color(0xece6da) },
    },
    vertexShader: /* glsl */ `
      varying vec3 vWorldPos;
      varying vec2 vUv;
      void main() {
        vUv = uv;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      #define MAX_SPOTS ${MAX_FLOOR_SPOTS}
      uniform vec2 uRoomSize;
      uniform float uTime;
      uniform int uSpotCount;
      uniform vec4 uSpots[MAX_SPOTS];
      uniform vec3 uBaseColor;
      uniform vec3 uGoldColor;
      uniform vec3 uWallGlowColor;

      varying vec3 vWorldPos;
      varying vec2 vUv;

      float hash21(vec2 p) {
        p = fract(p * vec2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return fract(p.x * p.y);
      }

      float noise2(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        f = f * f * (3.0 - 2.0 * f);
        float a = hash21(i);
        float b = hash21(i + vec2(1.0, 0.0));
        float c = hash21(i + vec2(0.0, 1.0));
        float d = hash21(i + vec2(1.0, 1.0));
        return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
      }

      float fbm(vec2 p) {
        float v = 0.0;
        float a = 0.5;
        for (int i = 0; i < 3; i++) {
          v += a * noise2(p);
          p = p * 2.03 + vec2(17.1, 31.7);
          a *= 0.5;
        }
        return v;
      }

      void main() {
        vec2 xz = vWorldPos.xz;
        vec2 halfRoom = uRoomSize * 0.5;

        // Large-format honed obsidian stone tiles (1.25 m grid) with delicate beveled seams
        vec2 tileUv = xz / 1.25;
        vec2 tileId = floor(tileUv);
        vec2 tileF = fract(tileUv);
        float seamX = smoothstep(0.0, 0.014, tileF.x) * smoothstep(0.0, 0.014, 1.0 - tileF.x);
        float seamY = smoothstep(0.0, 0.014, tileF.y) * smoothstep(0.0, 0.014, 1.0 - tileF.y);
        float seamMask = seamX * seamY;
        float tileTone = 0.94 + 0.12 * hash21(tileId);

        // Subtle honed mineral veining
        float vein = fbm(xz * 1.45 + vec2(hash21(tileId) * 5.0));
        float microGrain = noise2(xz * 18.0);
        vec3 col = uBaseColor * tileTone * (0.85 + 0.30 * vein);
        col = mix(col * 0.55, col, seamMask);

        // Perturbed floor normal for soft blurred reflection micro-roughness
        vec3 N = normalize(vec3(
          (vein - 0.5) * 0.045 + (microGrain - 0.5) * 0.018,
          1.0,
          (fbm(xz * 1.45 + 11.3) - 0.5) * 0.045
        ));
        vec3 V = normalize(cameraPosition - vWorldPos);
        vec3 R = reflect(-V, N);
        float ndotv = clamp(dot(N, V), 0.0, 1.0);
        float fresnel = 0.055 + 0.52 * pow(1.0 - ndotv, 3.4);

        // Soft blurred gallery wall reflections along reflection ray
        float tWallX = (R.x > 0.0 ? (halfRoom.x - xz.x) : (-halfRoom.x - xz.x)) / (abs(R.x) + 0.0001);
        float tWallZ = (R.z > 0.0 ? (halfRoom.y - xz.y) : (-halfRoom.y - xz.y)) / (abs(R.z) + 0.0001);
        float tHit = min(abs(tWallX), abs(tWallZ));
        float hitY = max(0.0, R.y * tHit);

        // Wall reflection: bright museum white plaster fading smoothly with blur distance
        float wallBlur = exp(-tHit * 0.16);
        float wallBand = smoothstep(0.18, 0.85, hitY) * smoothstep(4.5, 3.1, hitY);
        float goldTrimLine = exp(-pow((hitY - 0.92) * 8.5, 2.0)) * 0.55
                           + exp(-pow((hitY - 3.75) * 5.5, 2.0)) * 0.65;
        vec3 wallRefl = uWallGlowColor * wallBand * 0.34 * wallBlur
                      + uGoldColor * goldTrimLine * 0.55 * wallBlur;

        // Soft overhead ceiling track-light reflection streaks
        float tCeil = 4.2 / max(R.y, 0.06);
        vec2 ceilHit = xz + R.xz * tCeil;
        float inRoom = step(abs(ceilHit.x), halfRoom.x) * step(abs(ceilHit.y), halfRoom.y);
        float track1 = exp(-pow((abs(ceilHit.x) - halfRoom.x * 0.54) * 1.65, 2.0));
        float track2 = exp(-pow((abs(ceilHit.y) - halfRoom.y * 0.48) * 1.45, 2.0));
        vec3 ceilRefl = uGoldColor * (track1 * 0.18 + track2 * 0.15) * inRoom * exp(-tCeil * 0.08);

        // Warm blurred spotlight pools & reflected golden plinth halos
        vec3 spotAccum = vec3(0.0);
        for (int i = 0; i < MAX_SPOTS; i++) {
          if (i >= uSpotCount) break;
          vec4 sp = uSpots[i];
          vec2 d = xz - sp.xy;
          float dist2 = dot(d, d);
          float r = max(sp.z, 0.35);

          // Diffuse warm pool on floor around plinth
          float pool = exp(-dist2 / (r * r * 1.45)) * sp.w;

          // Blurred glossy specular reflection of the overhead spotlight above each plinth
          vec3 lightPos = vec3(sp.x, 3.85, sp.y);
          vec3 L = normalize(lightPos - vWorldPos);
          vec3 H = normalize(L + V);
          float spec = pow(max(dot(N, H), 0.0), 22.0) * exp(-dist2 / (r * r * 5.5)) * sp.w;

          // Subtle plinth-base reflection glow ring
          float plinthBounce = exp(-abs(sqrt(dist2) - 0.32) * 3.8) * 0.22 * sp.w;

          spotAccum += mix(vec3(1.0, 0.90, 0.72), uGoldColor, 0.45) * (pool * 0.24 + spec * 0.42 + plinthBounce);
        }

        // Subtle gallery perimeter ambient occlusion where walls meet floor
        float edgeX = min(halfRoom.x - abs(xz.x), 1.4) / 1.4;
        float edgeZ = min(halfRoom.y - abs(xz.y), 1.4) / 1.4;
        float wallAO = 0.52 + 0.48 * smoothstep(0.0, 1.0, min(edgeX, edgeZ));

        vec3 finalCol = col + (wallRefl + ceilRefl) * fresnel * (0.72 + 0.28 * seamMask) + spotAccum;
        finalCol *= wallAO;

        // Subtle warm center floor sheen
        float centerSheen = exp(-dot(xz, xz) / (max(uRoomSize.x, uRoomSize.y) * 5.2)) * 0.04;
        finalCol += uGoldColor * centerSheen;

        gl_FragColor = vec4(finalCol, 1.0);
      }
    `,
  });
}

/**
 * Warm radial spotlight pool decal for plinth tops & wall-art floor pools.
 */
export function createSpotlightPoolMaterial(color = 0xffe4b2, opacity = 0.36) {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: {
      uColor: { value: new THREE.Color(color) },
      uOpacity: { value: opacity },
    },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor;
      uniform float uOpacity;
      varying vec2 vUv;
      void main() {
        vec2 p = (vUv - 0.5) * 2.0;
        float r2 = dot(p, p);
        float core = exp(-r2 * 3.8);
        float halo = exp(-r2 * 1.45) * 0.42;
        float alpha = (core + halo) * smoothstep(1.0, 0.55, sqrt(r2)) * uOpacity;
        gl_FragColor = vec4(uColor, alpha);
      }
    `,
  });
}

/**
 * Soft volumetric gallery spotlight cone descending from ceiling track fixtures.
 * Uses smooth Fresnel edge fade and vertical attenuation; zero overdraw cost.
 */
export function createLightConeMaterial(color = 0xf5d69b, opacity = 0.065) {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
    uniforms: {
      uColor: { value: new THREE.Color(color) },
      uOpacity: { value: opacity },
      uTime: { value: 0 },
    },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      varying vec3 vNormalW;
      varying vec3 vWorldPos;
      void main() {
        vUv = uv;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        vNormalW = normalize(mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor;
      uniform float uOpacity;
      uniform float uTime;
      varying vec2 vUv;
      varying vec3 vNormalW;
      varying vec3 vWorldPos;
      void main() {
        vec3 V = normalize(cameraPosition - vWorldPos);
        float edge = pow(abs(dot(normalize(vNormalW), V)), 1.75);
        // vUv.y = 1 near ceiling fixture, 0 near plinth
        float topFade = smoothstep(1.0, 0.86, vUv.y);
        float botFade = smoothstep(0.0, 0.45, vUv.y);
        float shimmer = 0.92 + 0.08 * sin(uTime * 0.7 + vWorldPos.x * 2.1 + vWorldPos.z * 1.7);
        float alpha = edge * topFade * botFade * uOpacity * shimmer;
        gl_FragColor = vec4(uColor, alpha);
      }
    `,
  });
}

/**
 * Faint floating gold shimmer motes drifting gently through gallery light beams.
 */
export function createGoldDustSystem(width, height, depth, count = 260) {
  const geo = new THREE.BufferGeometry();
  const positions = new Float32Array(count * 3);
  const phases = new Float32Array(count);
  const sizes = new Float32Array(count);

  let seed = 192907;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };

  for (let i = 0; i < count; i++) {
    positions[i * 3] = (rand() - 0.5) * (width - 1.2);
    positions[i * 3 + 1] = 0.45 + rand() * (height - 0.9);
    positions[i * 3 + 2] = (rand() - 0.5) * (depth - 1.2);
    phases[i] = rand() * Math.PI * 2;
    sizes[i] = 4.5 + rand() * 8.5;
  }

  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('aPhase', new THREE.BufferAttribute(phases, 1));
  geo.setAttribute('aSize', new THREE.BufferAttribute(sizes, 1));

  const mat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: {
      uTime: { value: 0 },
      uPixelRatio: { value: Math.min(window.devicePixelRatio || 1, 2) },
      uColor: { value: new THREE.Color(0xe6c77c) },
    },
    vertexShader: /* glsl */ `
      attribute float aPhase;
      attribute float aSize;
      uniform float uTime;
      uniform float uPixelRatio;
      varying float vAlpha;

      void main() {
        vec3 p = position;
        p.x += sin(uTime * 0.22 + aPhase) * 0.14;
        p.y += sin(uTime * 0.16 + aPhase * 1.7) * 0.10;
        p.z += cos(uTime * 0.19 + aPhase * 0.8) * 0.14;

        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        float twinkle = 0.35 + 0.65 * pow(0.5 + 0.5 * sin(uTime * 1.15 + aPhase * 3.1), 2.0);
        float distFade = smoothstep(14.0, 2.2, -mv.z);
        vAlpha = twinkle * distFade * 0.48;

        gl_PointSize = aSize * uPixelRatio * (5.5 / max(-mv.z, 1.2));
        gl_Position = projectionMatrix * mv;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor;
      varying float vAlpha;

      void main() {
        vec2 c = gl_PointCoord - 0.5;
        float d = length(c) * 2.0;
        if (d > 1.0) discard;
        float glow = pow(1.0 - d, 2.4);
        gl_FragColor = vec4(uColor, glow * vAlpha);
      }
    `,
  });

  const points = new THREE.Points(geo, mat);
  points.name = 'gallery-gold-shimmer';
  points.frustumCulled = false;
  return points;
}
