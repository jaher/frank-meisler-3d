/**
 * Ray-Marched Parallax Occlusion Mapping (POM) Shader Extension for Three.js r170 PBR Materials
 *
 * Implements up to 64-step steep parallax ray-marching with linear/secant refinement,
 * directional gallery key-light soft self-shadowing, distance-based LOD attenuation,
 * and automatic hardware/software quality tiering + runtime FPS fallback.
 *
 * Hooks cleanly into Three.js MeshStandardMaterial and MeshPhysicalMaterial via
 * `onBeforeCompile`, keeping 100% native PBR shading (IBL, clearcoat, normalMap,
 * roughnessMap, metalnessMap, aoMap, shadows, and ACES Filmic tone mapping intact).
 *
 * Supports three heightmap sources:
 *   - 'heightMap' : dedicated grayscale height texture (0 = recessed, 1 = raised)
 *   - 'aoMap'     : packed glTF ORM occlusion red channel remapped [0.58..1.0] -> [0..1]
 *   - 'luma'      : diffuse albedo luminance proxy for seamless planar wall reliefs
 *
 * URL query overrides for testing & before/after verification:
 *   - ?pom=0      : disable POM completely (0 ray-march steps, exact baseline)
 *   - ?pom=low    : 16 max steps, no self-shadowing
 *   - ?pom=medium : 32 max steps, 6-step self-shadowing
 *   - ?pom=high   : 64 max steps, 12-step self-shadowing (default on hardware desktop GPUs)
 */

import * as THREE from 'three';

const _SHARED_UNIFORMS = {
  uPomQuality: { value: 1.0 },   // 1.0 = 64 steps, 0.5 = 32 steps, 0.25 = 16 steps, 0.0 = off
  uPomEnabled: { value: 1.0 },   // global master toggle (0.0 when ?pom=0)
};

let _pomTier = 'high';
let _pomModeOverride = null;
let _rendererDetected = false;
let _fpsAccum = 0;
let _fpsFrames = 0;
let _slowWindows = 0;

/**
 * Detect WebGL GPU tier and apply any URL `?pom=` override.
 * Call once right after creating `THREE.WebGLRenderer`.
 */
export function initPomSystem(renderer) {
  const params = new URLSearchParams(window.location.search);
  const q = (params.get('pom') || '').toLowerCase();

  if (q === '0' || q === 'off' || q === 'false') {
    _pomModeOverride = 'off';
    _pomTier = 'off';
    _SHARED_UNIFORMS.uPomEnabled.value = 0.0;
    _SHARED_UNIFORMS.uPomQuality.value = 0.0;
    _rendererDetected = true;
    return getPomStatus();
  }
  if (q === 'high' || q === '64') {
    _pomModeOverride = 'high';
    _pomTier = 'high';
    _SHARED_UNIFORMS.uPomEnabled.value = 1.0;
    _SHARED_UNIFORMS.uPomQuality.value = 1.0;
    _rendererDetected = true;
    return getPomStatus();
  }
  if (q === 'medium' || q === '32') {
    _pomModeOverride = 'medium';
    _pomTier = 'medium';
    _SHARED_UNIFORMS.uPomEnabled.value = 1.0;
    _SHARED_UNIFORMS.uPomQuality.value = 0.5;
    _rendererDetected = true;
    return getPomStatus();
  }
  if (q === 'low' || q === '16') {
    _pomModeOverride = 'low';
    _pomTier = 'low';
    _SHARED_UNIFORMS.uPomEnabled.value = 1.0;
    _SHARED_UNIFORMS.uPomQuality.value = 0.25;
    _rendererDetected = true;
    return getPomStatus();
  }

  // Automatic hardware vs software/mobile WebGL tier detection
  let isSoftware = false;
  let rendererName = '';
  try {
    const gl = renderer?.getContext?.();
    if (gl) {
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      rendererName = ext
        ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || '')
        : String(gl.getParameter(gl.RENDERER) || '');
      isSoftware = /swiftshader|llvmpipe|softpipe|software|mesa offscreen|angle.*basic/i.test(rendererName);
    }
  } catch {
    // ignore
  }

  const isMobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent || '') || window.innerWidth < 768;

  if (isSoftware) {
    // Keep software WebGL crisp & responsive at 32-step fallback (use ?pom=high to force 64-step)
    _pomTier = 'medium';
    _SHARED_UNIFORMS.uPomQuality.value = 0.5;
  } else if (isMobile) {
    _pomTier = 'medium';
    _SHARED_UNIFORMS.uPomQuality.value = 0.5;
  } else {
    _pomTier = 'high';
    _SHARED_UNIFORMS.uPomQuality.value = 1.0;
  }
  _SHARED_UNIFORMS.uPomEnabled.value = 1.0;
  _rendererDetected = true;
  return { ...getPomStatus(), rendererName };
}

/**
 * Lightweight rolling frame-time watchdog: smoothly steps down POM ray-march budget
 * if sustained interactive frame time exceeds 42 ms (< 24 fps) on slow GPUs.
 * Respects explicit `?pom=` overrides so benchmark captures stay deterministic.
 */
export function updatePomPerfWatchdog(deltaSec) {
  if (_pomModeOverride || _SHARED_UNIFORMS.uPomEnabled.value <= 0.0) return;
  if (!(deltaSec > 0 && deltaSec < 0.5)) return;

  _fpsAccum += deltaSec;
  _fpsFrames += 1;
  if (_fpsAccum >= 1.5 && _fpsFrames >= 12) {
    const avgMs = (_fpsAccum / _fpsFrames) * 1000.0;
    if (avgMs > 42.0) {
      _slowWindows += 1;
      if (_slowWindows >= 2) {
        if (_SHARED_UNIFORMS.uPomQuality.value > 0.55) {
          _SHARED_UNIFORMS.uPomQuality.value = 0.5;
          _pomTier = 'medium';
        } else if (_SHARED_UNIFORMS.uPomQuality.value > 0.3) {
          _SHARED_UNIFORMS.uPomQuality.value = 0.25;
          _pomTier = 'low';
        }
        _slowWindows = 0;
      }
    } else {
      _slowWindows = 0;
    }
    _fpsAccum = 0;
    _fpsFrames = 0;
  }
}

export function setPomMode(mode) {
  const m = String(mode || '').toLowerCase();
  if (m === '0' || m === 'off' || m === 'false') {
    _pomModeOverride = 'off';
    _pomTier = 'off';
    _SHARED_UNIFORMS.uPomEnabled.value = 0.0;
    _SHARED_UNIFORMS.uPomQuality.value = 0.0;
  } else if (m === 'low' || m === '16') {
    _pomModeOverride = 'low';
    _pomTier = 'low';
    _SHARED_UNIFORMS.uPomEnabled.value = 1.0;
    _SHARED_UNIFORMS.uPomQuality.value = 0.25;
  } else if (m === 'medium' || m === '32') {
    _pomModeOverride = 'medium';
    _pomTier = 'medium';
    _SHARED_UNIFORMS.uPomEnabled.value = 1.0;
    _SHARED_UNIFORMS.uPomQuality.value = 0.5;
  } else if (m === 'high' || m === '64') {
    _pomModeOverride = 'high';
    _pomTier = 'high';
    _SHARED_UNIFORMS.uPomEnabled.value = 1.0;
    _SHARED_UNIFORMS.uPomQuality.value = 1.0;
  }
  return getPomStatus();
}

export function getPomStatus() {
  const q = _SHARED_UNIFORMS.uPomQuality.value;
  const maxSteps = _SHARED_UNIFORMS.uPomEnabled.value <= 0.0 ? 0 : Math.round(64 * q);
  return {
    enabled: _SHARED_UNIFORMS.uPomEnabled.value > 0.0,
    tier: _pomTier,
    quality: q,
    maxSteps,
    detected: _rendererDetected,
  };
}

/**
 * Attach Ray-Marched Parallax Occlusion Mapping (up to 64 steps) to any Three.js
 * MeshStandardMaterial or MeshPhysicalMaterial without breaking PBR compliance.
 *
 * @param {THREE.MeshStandardMaterial|THREE.MeshPhysicalMaterial} material
 * @param {object} opts
 * @param {THREE.Texture|null} [opts.heightMap]   - Dedicated height texture (R in [0..1])
 * @param {'heightMap'|'aoMap'|'luma'} [opts.source='heightMap'] - Height sample source
 * @param {number} [opts.scale=0.018]             - Relief depth in UV-tile units
 * @param {number} [opts.minSteps=12]             - Steps at head-on viewing angle (at quality=1)
 * @param {number} [opts.maxSteps=64]             - Max steps at steep oblique angles (at quality=1)
 * @param {number} [opts.shadowStrength=0.38]     - Directional overhead self-shadow strength [0..0.75]
 * @param {number} [opts.fadeStart=7.5]           - Distance (m) where POM begins fading out
 * @param {number} [opts.fadeEnd=16.5]            - Distance (m) where POM reaches 0 steps
 * @param {boolean} [opts.clampUv=false]          - Clamp UVs to [0.002..0.998] for non-tiling plaques/art
 * @param {number} [opts.maxOffset=0.045]         - Safety cap on UV displacement magnitude
 * @param {number} [opts.aoLow=0.58]              - Low remap bound when source === 'aoMap'
 * @param {number} [opts.aoHigh=1.0]              - High remap bound when source === 'aoMap'
 */
export function applyParallaxOcclusionMapping(material, opts = {}) {
  if (!material || (!material.isMeshStandardMaterial && !material.isMeshPhysicalMaterial)) {
    return material;
  }
  if (!material.map) return material;
  const source = opts.source || (opts.heightMap ? 'heightMap' : 'aoMap');
  if (source === 'heightMap' && !opts.heightMap) return material;
  if (source === 'aoMap' && !material.aoMap) return material;

  const scale = opts.scale ?? 0.018;
  const minSteps = Math.max(4, Math.min(32, Math.round(opts.minSteps ?? 12)));
  const maxSteps = Math.max(minSteps, Math.min(64, Math.round(opts.maxSteps ?? 64)));
  const shadowStrength = Math.max(0.0, Math.min(0.75, opts.shadowStrength ?? 0.36));
  const fadeStart = opts.fadeStart ?? 7.5;
  const fadeEnd = Math.max(fadeStart + 0.5, opts.fadeEnd ?? 16.5);
  const clampUv = Boolean(opts.clampUv);
  const maxOffset = opts.maxOffset ?? Math.max(scale * 2.4, 0.012);
  const aoLow = opts.aoLow ?? 0.58;
  const aoHigh = opts.aoHigh ?? 1.0;

  const sourceCode = source === 'heightMap' ? 0 : source === 'aoMap' ? 1 : 2;
  // Share ONE compiled WebGL program per height source (scale/maxSteps/clampUv are uniforms!)
  const cacheKey = `pom_v2_s${sourceCode}`;

  material.userData.pom = {
    source,
    scale,
    maxSteps,
    shadowStrength,
    clampUv,
  };

  material.customProgramCacheKey = () => cacheKey;

  material.onBeforeCompile = (shader) => {
    shader.uniforms.uPomEnabled = _SHARED_UNIFORMS.uPomEnabled;
    shader.uniforms.uPomQuality = _SHARED_UNIFORMS.uPomQuality;
    shader.uniforms.uPomScale = { value: scale };
    shader.uniforms.uPomMinSteps = { value: minSteps };
    shader.uniforms.uPomMaxSteps = { value: maxSteps };
    shader.uniforms.uPomShadowStrength = { value: shadowStrength };
    shader.uniforms.uPomFadeStart = { value: fadeStart };
    shader.uniforms.uPomFadeEnd = { value: fadeEnd };
    shader.uniforms.uPomMaxOffset = { value: maxOffset };
    shader.uniforms.uPomClampUv = { value: clampUv ? 1.0 : 0.0 };
    shader.uniforms.uPomAoRange = { value: new THREE.Vector2(aoLow, Math.max(0.05, aoHigh - aoLow)) };
    if (source === 'heightMap') {
      shader.uniforms.uPomHeightMap = { value: opts.heightMap };
    }

    const sampleExpr =
      source === 'heightMap'
        ? 'textureGrad( uPomHeightMap, uv, dUdx, dUdy ).r'
        : source === 'aoMap'
          ? 'clamp( ( textureGrad( aoMap, uv, dUdx, dUdy ).r - uPomAoRange.x ) / uPomAoRange.y, 0.0, 1.0 )'
          : 'dot( textureGrad( map, uv, dUdx, dUdy ).rgb, vec3( 0.299, 0.587, 0.114 ) )';

    const pomHeader = /* glsl */ `
uniform float uPomEnabled;
uniform float uPomQuality;
uniform float uPomScale;
uniform float uPomMinSteps;
uniform float uPomMaxSteps;
uniform float uPomShadowStrength;
uniform float uPomFadeStart;
uniform float uPomFadeEnd;
uniform float uPomMaxOffset;
uniform float uPomClampUv;
uniform vec2 uPomAoRange;
${source === 'heightMap' ? 'uniform sampler2D uPomHeightMap;' : ''}

float pomSampleHeight( vec2 uv, vec2 dUdx, vec2 dUdy ) {
  if ( uPomClampUv > 0.5 ) {
    uv = clamp( uv, vec2( 0.002 ), vec2( 0.998 ) );
  }
  return ${sampleExpr};
}

mat3 pomTangentFrame( vec3 eyePos, vec3 surfNorm, vec2 uv ) {
  // Pre-scale screen-space derivatives so det stays near O(1) from 5cm macro close-ups to 30m walls
  vec3 q0 = dFdx( eyePos ) * 1024.0;
  vec3 q1 = dFdy( eyePos ) * 1024.0;
  vec2 st0 = dFdx( uv ) * 1024.0;
  vec2 st1 = dFdy( uv ) * 1024.0;
  vec3 N = normalize( surfNorm );
  vec3 q1perp = cross( q1, N );
  vec3 q0perp = cross( N, q0 );
  vec3 T = q1perp * st0.x + q0perp * st1.x;
  vec3 B = q1perp * st0.y + q0perp * st1.y;
  float det = max( dot( T, T ), dot( B, B ) );
  float invDet = ( det < 1e-14 ) ? 0.0 : inversesqrt( det );
  return mat3( T * invDet, B * invDet, N );
}

void computeParallaxOcclusion(
  vec2 baseUv,
  vec3 viewPos,
  vec3 geomNormal,
  out vec2 outDeltaUv,
  out float outSelfShadow
) {
  outDeltaUv = vec2( 0.0 );
  outSelfShadow = 1.0;

  if ( uPomEnabled < 0.5 || uPomQuality < 0.05 ) return;

  float dist = length( viewPos );
  float distFade = 1.0 - smoothstep( uPomFadeStart, uPomFadeEnd, dist );
  if ( distFade <= 0.005 ) return;

  vec2 dUdx = dFdx( baseUv );
  vec2 dUdy = dFdy( baseUv );

  mat3 pomTbn = pomTangentFrame( -viewPos, geomNormal, baseUv );
  if ( dot( pomTbn[0], pomTbn[0] ) < 1e-4 && dot( pomTbn[1], pomTbn[1] ) < 1e-4 ) return;

  vec3 V = normalize( viewPos );
  vec3 vTs = vec3( dot( V, pomTbn[0] ), dot( V, pomTbn[1] ), dot( V, pomTbn[2] ) );
  if ( vTs.z <= 0.04 ) return;

  float effScale = uPomScale * distFade;
  float minL = max( 4.0, uPomMinSteps * uPomQuality );
  float maxL = max( minL, uPomMaxSteps * uPomQuality );
  // Increase ray-march layers smoothly as viewing angle becomes more oblique
  float numLayers = floor( mix( maxL, minL, clamp( vTs.z, 0.0, 1.0 ) ) + 0.5 );
  float layerDepth = 1.0 / numLayers;

  // Cap grazing denominator so ultra-shallow silhouettes never streak
  vec2 P = ( vTs.xy / max( vTs.z, 0.26 ) ) * effScale;
  float pLen = length( P );
  if ( pLen > uPomMaxOffset ) {
    P *= ( uPomMaxOffset / pLen );
  }
  // Direction-aware smooth border taper for clamped plaques/wall-art: prevents rays from
  // exiting [0, 1] while keeping d(finalUv)/d(baseUv) > 0.35 (zero border texel smearing!)
  if ( uPomClampUv > 0.5 ) {
    float edgeDistX = ( P.x < 0.0 ) ? ( 1.0 - baseUv.x ) : baseUv.x;
    float edgeDistY = ( P.y < 0.0 ) ? ( 1.0 - baseUv.y ) : baseUv.y;
    float marginX = abs( P.x ) * 2.5 + 0.008;
    float marginY = abs( P.y ) * 2.5 + 0.008;
    float fx = ( abs( P.x ) > 1e-5 ) ? smoothstep( 0.0, marginX, edgeDistX ) : 1.0;
    float fy = ( abs( P.y ) > 1e-5 ) ? smoothstep( 0.0, marginY, edgeDistY ) : 1.0;
    P *= min( fx, fy );
    if ( dot( P, P ) < 1e-10 ) return;
  }
  vec2 deltaStep = P / numLayers;

  vec2 curUv = baseUv;
  float curLayerDepth = 0.0;
  float curHeight = pomSampleHeight( curUv, dUdx, dUdy );
  float curMapDepth = 1.0 - curHeight;

  vec2 prevUv = curUv;
  float prevMapDepth = curMapDepth;
  float prevLayerDepth = 0.0;

  for ( int i = 0; i < 64; i++ ) {
    if ( float( i ) >= numLayers || curLayerDepth >= curMapDepth ) break;
    prevUv = curUv;
    prevMapDepth = curMapDepth;
    prevLayerDepth = curLayerDepth;
    curUv -= deltaStep;
    curLayerDepth += layerDepth;
    curMapDepth = 1.0 - pomSampleHeight( curUv, dUdx, dUdy );
  }

  // 3-step binary-search refinement + exact secant interpolation (64 * 2^3 = 512 effective depth layers!)
  vec2 loUv = prevUv;
  vec2 hiUv = curUv;
  float loLayer = prevLayerDepth;
  float hiLayer = curLayerDepth;
  float loMapD = prevMapDepth;
  float hiMapD = curMapDepth;
  if ( hiLayer > loLayer ) {
    for ( int b = 0; b < 3; b++ ) {
      vec2 midUv = 0.5 * ( loUv + hiUv );
      float midLayer = 0.5 * ( loLayer + hiLayer );
      float midMapD = 1.0 - pomSampleHeight( midUv, dUdx, dUdy );
      if ( midLayer >= midMapD ) {
        hiUv = midUv;
        hiLayer = midLayer;
        hiMapD = midMapD;
      } else {
        loUv = midUv;
        loLayer = midLayer;
        loMapD = midMapD;
      }
    }
  }
  float afterDiff = hiMapD - hiLayer;
  float beforeDiff = loMapD - loLayer;
  float denom = afterDiff - beforeDiff;
  float weight = ( abs( denom ) > 1e-5 ) ? clamp( afterDiff / denom, 0.0, 1.0 ) : 0.5;
  vec2 finalUv = mix( hiUv, loUv, weight );
  float finalDepth = mix( hiLayer, loLayer, weight );
  if ( uPomClampUv > 0.5 ) {
    finalUv = clamp( finalUv, vec2( 0.002 ), vec2( 0.998 ) );
  }
  outDeltaUv = finalUv - baseUv;

  // Soft horizon self-shadowing from overhead gallery track lights (consistent on all 4 walls + floors)
  if ( uPomShadowStrength > 0.01 && uPomQuality >= 0.45 && finalDepth > 0.06 ) {
    vec3 upView = normalize( ( viewMatrix * vec4( 0.0, 1.0, 0.0, 0.0 ) ).xyz );
    vec3 trackBias = normalize( ( viewMatrix * vec4( 0.24, 0.92, 0.30, 0.0 ) ).xyz );
    vec3 wallAware = normalize( upView * 0.78 + geomNormal * 0.62 );
    vec3 lView = normalize( mix( trackBias, wallAware, 0.58 ) );
    vec3 lTs = vec3( dot( lView, pomTbn[0] ), dot( lView, pomTbn[1] ), dot( lView, pomTbn[2] ) );
    if ( lTs.z > 0.10 ) {
      float shadowSteps = ( uPomQuality >= 0.85 ) ? 12.0 : 6.0;
      float sLayerStep = finalDepth / shadowSteps;
      vec2 lStepUv = ( lTs.xy / max( lTs.z, 0.35 ) ) * effScale * ( finalDepth / shadowSteps );
      vec2 sUv = finalUv;
      float sLayer = finalDepth;
      float shadowAcc = 0.0;
      for ( int j = 1; j <= 12; j++ ) {
        if ( float( j ) > shadowSteps ) break;
        sUv += lStepUv;
        sLayer -= sLayerStep;
        float sampleDepth = 1.0 - pomSampleHeight( sUv, dUdx, dUdy );
        float diff = sLayer - sampleDepth;
        if ( diff > 0.0 ) {
          float penumbra = diff * ( 1.0 - float( j ) / ( shadowSteps + 1.0 ) ) * 2.2;
          shadowAcc = max( shadowAcc, penumbra );
        }
      }
      outSelfShadow = 1.0 - clamp( shadowAcc, 0.0, 1.0 ) * uPomShadowStrength * distFade;
    }
  }
}
`;

    shader.fragmentShader = shader.fragmentShader.replace(
      'void main() {',
      `${pomHeader}\nvoid main() {`
    );

    // Compute POM offset & self-shadow right before #include <map_fragment>
    const pomInvoke = /* glsl */ `
vec2 pomDeltaUv = vec2( 0.0 );
float pomSelfShadow = 1.0;
#ifdef USE_MAP
{
  #ifdef FLAT_SHADED
    vec3 pomGeomN = normalize( cross( dFdx( vViewPosition ), dFdy( vViewPosition ) ) );
  #else
    vec3 pomGeomN = normalize( vNormal );
    #ifdef DOUBLE_SIDED
      pomGeomN *= ( gl_FrontFacing ? 1.0 : -1.0 );
    #endif
  #endif
  computeParallaxOcclusion( vMapUv, vViewPosition, pomGeomN, pomDeltaUv, pomSelfShadow );
}
#endif
`;

    // Replace texture-sampling chunks with POM-shifted UVs (read-only varyings untouched!)
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <map_fragment>',
      `${pomInvoke}
#ifdef USE_MAP
  vec4 sampledDiffuseColor = texture2D( map, vMapUv + pomDeltaUv );
  #ifdef DECODE_VIDEO_TEXTURE
    sampledDiffuseColor = sRGBTransferEOTF( sampledDiffuseColor );
  #endif
  diffuseColor *= sampledDiffuseColor;
#endif`
    );

    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <roughnessmap_fragment>',
      `float roughnessFactor = roughness;
#ifdef USE_ROUGHNESSMAP
  vec4 texelRoughness = texture2D( roughnessMap, vRoughnessMapUv + pomDeltaUv );
  roughnessFactor *= texelRoughness.g;
#endif`
    );

    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <metalnessmap_fragment>',
      `float metalnessFactor = metalness;
#ifdef USE_METALNESSMAP
  vec4 texelMetalness = texture2D( metalnessMap, vMetalnessMapUv + pomDeltaUv );
  metalnessFactor *= texelMetalness.b;
#endif`
    );

    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <normal_fragment_maps>',
      `#ifdef USE_NORMALMAP_OBJECTSPACE
  normal = texture2D( normalMap, vNormalMapUv + pomDeltaUv ).xyz * 2.0 - 1.0;
  #ifdef FLIP_SIDED
    normal = - normal;
  #endif
  #ifdef DOUBLE_SIDED
    normal = normal * faceDirection;
  #endif
  normal = normalize( normalMatrix * normal );
#elif defined( USE_NORMALMAP_TANGENTSPACE )
  vec3 mapN = texture2D( normalMap, vNormalMapUv + pomDeltaUv ).xyz * 2.0 - 1.0;
  mapN.xy *= normalScale;
  normal = normalize( tbn * mapN );
#elif defined( USE_BUMPMAP )
  normal = perturbNormalArb( - vViewPosition, normal, dHdxy_fwd(), faceDirection );
#endif`
    );

    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <aomap_fragment>',
      `#ifdef USE_AOMAP
  float ambientOcclusion = ( texture2D( aoMap, vAoMapUv + pomDeltaUv ).r - 1.0 ) * aoMapIntensity + 1.0;
  reflectedLight.indirectDiffuse *= ambientOcclusion;
  #if defined( USE_CLEARCOAT )
    clearcoatSpecularIndirect *= ambientOcclusion;
  #endif
  #if defined( USE_SHEEN )
    sheenSpecularIndirect *= ambientOcclusion;
  #endif
  #if defined( USE_ENVMAP ) && defined( STANDARD )
    float dotNV = saturate( dot( geometryNormal, geometryViewDir ) );
    reflectedLight.indirectSpecular *= computeSpecularOcclusion( dotNV, ambientOcclusion, material.roughness );
  #endif
#endif
reflectedLight.directDiffuse *= pomSelfShadow;
reflectedLight.directSpecular *= mix( 1.0, pomSelfShadow, 0.72 );
reflectedLight.indirectDiffuse *= mix( 1.0, pomSelfShadow, 0.32 );`
    );
  };

  material.needsUpdate = true;
  return material;
}
