/**
 * High-Detail Procedural Multi-Map PBR Texture Suite for the Frank Meisler Gallery
 *
 * Generates seamless, deterministic PBR texture sets (albedo `map`, tangent-space
 * `normalMap`, physical `roughnessMap`, and crevice `aoMap`) for every architectural
 * surface across the main exhibition hall, mezzanine overlook, staircase, plinths,
 * track lighting, and the 3D Illuminated Folio Lectern.
 *
 * Zero external image dependencies; textures are cached once per session and shared
 * across all 14 gallery rooms with anisotropic filtering.
 */

import * as THREE from 'three';

const _CACHE = new Map();
const _PHOTO_PBR_CACHE = new Map();
const _PHOTO_PBR_LISTENERS = new Set();
let _photoTexturesPending = 0;
let _photoTexturesTotal = 0;

const ARCH_TEX_SIZE = 512;
let _maxAniso = 8;

export function setTextureAnisotropy(maxAniso) {
  const n = Math.max(1, Math.min(16, Number(maxAniso) || 8));
  _maxAniso = n;
  for (const bundle of _CACHE.values()) {
    if (!bundle) continue;
    for (const tex of Object.values(bundle)) {
      if (tex && tex.isTexture) {
        tex.anisotropy = _maxAniso;
        tex.needsUpdate = true;
      }
    }
  }
  for (const bundle of _PHOTO_PBR_CACHE.values()) {
    if (!bundle) continue;
    for (const k of ['map', 'normalMap', 'ormMap']) {
      const tex = bundle[k];
      if (tex && tex.isTexture) {
        tex.anisotropy = _maxAniso;
        tex.needsUpdate = true;
      }
    }
  }
}

export function areArchPbrTexturesLoaded() {
  return _photoTexturesTotal > 0 && _photoTexturesPending === 0;
}

/**
 * Load & cache a shared photorealistic WebP PBR texture set from assets/textures/pbr/:
 *   - {baseName}_albedo.webp (sRGB albedo map)
 *   - {baseName}_normal.webp (linear tangent-space normal map)
 *   - {baseName}_orm.webp    (linear glTF ORM: R=AO, G=Roughness, B=Height, channel=0!)
 * Shared once across all 18 rooms -> zero per-room texture clones or GPU leaks.
 */
export function getPhotoPBRTextures(baseName, assetVersion = '', { clamp = false, onLoaded = null } = {}) {
  if (onLoaded) _PHOTO_PBR_LISTENERS.add(onLoaded);
  const key = `${baseName}:${clamp ? 'clamp' : 'rep'}`;
  if (_PHOTO_PBR_CACHE.has(key)) {
    const existing = _PHOTO_PBR_CACHE.get(key);
    if (existing.pending === 0 && onLoaded) {
      queueMicrotask(() => onLoaded());
    }
    return existing;
  }

  const loader = new THREE.TextureLoader();
  const q = assetVersion ? `?v=${assetVersion}` : '';
  const wrap = clamp ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping;

  const entry = {
    map: null,
    normalMap: null,
    ormMap: null,
    roughnessMap: null,
    aoMap: null,
    pending: 3,
    shared: true,
  };
  _photoTexturesTotal += 3;
  _photoTexturesPending += 3;

  const onTexDone = (tex) => {
    tex.anisotropy = _maxAniso;
    tex.needsUpdate = true;
    entry.pending = Math.max(0, entry.pending - 1);
    _photoTexturesPending = Math.max(0, _photoTexturesPending - 1);
    for (const cb of _PHOTO_PBR_LISTENERS) {
      try { cb(); } catch { /* ignore */ }
    }
  };

  const prep = (url, isColor, isOrm = false) => {
    const tex = loader.load(
      url,
      (loaded) => onTexDone(loaded),
      undefined,
      () => onTexDone(tex)
    );
    tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    tex.wrapS = wrap;
    tex.wrapT = wrap;
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.anisotropy = _maxAniso;
    if (isOrm) tex.channel = 0; // Explicitly sample UV0 for aoMap (Three.js r170 defaults aoMap to uv1!)
    return tex;
  };

  entry.map = prep(`assets/textures/pbr/${baseName}_albedo.webp${q}`, true, false);
  entry.normalMap = prep(`assets/textures/pbr/${baseName}_normal.webp${q}`, false, false);
  entry.ormMap = prep(`assets/textures/pbr/${baseName}_orm.webp${q}`, false, true);
  entry.roughnessMap = entry.ormMap;
  entry.aoMap = entry.ormMap;

  _PHOTO_PBR_CACHE.set(key, entry);
  return entry;
}

export function getTextureAnisotropy() {
  return _maxAniso;
}

// Fast deterministic toroidal hash & multi-octave seamless value noise
function hash2(ix, iy, p, seed) {
  const x = ((ix % p) + p) % p;
  const y = ((iy % p) + p) % p;
  let h = (x * 374761393 + y * 668265263 + seed * 1442695041) | 0;
  h = ((h ^ (h >>> 13)) * 1274126177) | 0;
  return ((h ^ (h >>> 16)) >>> 0) / 4294967295;
}

function periodicNoise(u, v, period, seed) {
  const x = u * period;
  const y = v * period;
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = x - ix;
  const fy = y - iy;
  const sx = fx * fx * (3 - 2 * fx);
  const sy = fy * fy * (3 - 2 * fy);

  const a = hash2(ix, iy, period, seed);
  const b = hash2(ix + 1, iy, period, seed);
  const c = hash2(ix, iy + 1, period, seed);
  const d = hash2(ix + 1, iy + 1, period, seed);
  return (a * (1 - sx) + b * sx) * (1 - sy) + (c * (1 - sx) + d * sx) * sy;
}

function fbmPeriodic(u, v, basePeriod, octaves, seed) {
  let sum = 0;
  let amp = 0.5;
  let norm = 0;
  let per = basePeriod;
  for (let o = 0; o < octaves; o++) {
    sum += amp * periodicNoise(u, v, per, seed + o * 37);
    norm += amp;
    amp *= 0.5;
    per *= 2;
  }
  return sum / norm;
}

function clamp01(v) {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function smoothstep(e0, e1, x) {
  const t = clamp01((x - e0) / (e1 - e0));
  return t * t * (3 - 2 * t);
}

/**
 * Convert a Float32Array heightfield [0..1] into a seamless tangent-space RGB normal DataTexture
 * using a 3x3 Sobel kernel.
 */
function buildNormalDataTexture(height, size, strength = 2.0) {
  const data = new Uint8Array(size * size * 4);
  const at = (x, y) => height[((y + size) % size) * size + ((x + size) % size)];

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const tl = at(x - 1, y - 1);
      const t = at(x, y - 1);
      const tr = at(x + 1, y - 1);
      const l = at(x - 1, y);
      const r = at(x + 1, y);
      const bl = at(x - 1, y + 1);
      const b = at(x, y + 1);
      const br = at(x + 1, y + 1);

      const dx = (tr + 2 * r + br - (tl + 2 * l + bl)) * strength;
      const dy = (bl + 2 * b + br - (tl + 2 * t + tr)) * strength;

      let nx = -dx;
      let ny = -dy;
      let nz = 1.0;
      const invLen = 1.0 / Math.sqrt(nx * nx + ny * ny + nz * nz);
      nx *= invLen;
      ny *= invLen;
      nz *= invLen;

      const idx = (y * size + x) * 4;
      data[idx] = Math.round((nx * 0.5 + 0.5) * 255);
      data[idx + 1] = Math.round((ny * 0.5 + 0.5) * 255);
      data[idx + 2] = Math.round((nz * 0.5 + 0.5) * 255);
      data[idx + 3] = 255;
    }
  }

  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.colorSpace = THREE.NoColorSpace;
  tex.channel = 0; // Ensure aoMap samples UV0 cleanly on built-in geometries without uv1!
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = _maxAniso;
  tex.needsUpdate = true;
  return tex;
}

function buildGrayDataTexture(arr, size) {
  const data = new Uint8Array(size * size * 4);
  for (let i = 0; i < size * size; i++) {
    const v = Math.round(clamp01(arr[i]) * 255);
    const o = i * 4;
    data[o] = v;
    data[o + 1] = v;
    data[o + 2] = v;
    data[o + 3] = 255;
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.colorSpace = THREE.NoColorSpace;
  tex.channel = 0; // Ensure aoMap samples UV0 cleanly on built-in geometries without uv1!
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = _maxAniso;
  tex.needsUpdate = true;
  return tex;
}

function buildSRGBDataTexture(rgba, size) {
  const tex = new THREE.DataTexture(rgba, size, size, THREE.RGBAFormat);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = _maxAniso;
  tex.needsUpdate = true;
  return tex;
}

function makeRepeatClone(texSet, repX, repY) {
  const cloneTex = (t) => {
    if (!t) return null;
    const c = t.clone();
    c.repeat.set(repX, repY);
    c.needsUpdate = true;
    return c;
  };
  return {
    map: cloneTex(texSet.map),
    normalMap: cloneTex(texSet.normalMap),
    roughnessMap: cloneTex(texSet.roughnessMap),
    aoMap: cloneTex(texSet.aoMap),
    heightMap: cloneTex(texSet.heightMap),
  };
}

function getOrBuild(key, builder) {
  if (!_CACHE.has(key)) {
    _CACHE.set(key, builder());
  }
  return _CACHE.get(key);
}

/**
 * 1. Nero Marquina Honed Black Marble Floor (large-format beveled tiles with white & gold calcite veins)
 */
export function getNeroMarbleTextures(repX = 1, repY = 1) {
  const base = getOrBuild('neroMarble', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    const tiles = 2;
    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const tu = (u * tiles) % 1;
        const tv = (v * tiles) % 1;
        const tidX = Math.floor(u * tiles);
        const tidY = Math.floor(v * tiles);
        const tileHash = hash2(tidX, tidY, 16, 401);

        // Subtle beveled ashlar grout seam (crisp, dark, architectural)
        const edgeX = Math.min(tu, 1 - tu);
        const edgeY = Math.min(tv, 1 - tv);
        const edge = Math.min(edgeX, edgeY);
        const grout = smoothstep(0.003, 0.011, edge);
        const bevel = smoothstep(0.010, 0.022, edge);

        // Offset marble domain per tile so adjacent slabs look naturally bookmatched
        const mu = (u + tileHash * 0.37) % 1;
        const mv = (v + tileHash * 0.61) % 1;
        const n1 = fbmPeriodic(mu, mv, 4, 4, 11);
        const n2 = fbmPeriodic(mu, mv, 8, 4, 53);
        const micro = periodicNoise(u, v, 64, 97);

        // Sharp organic white calcite & warm champagne veins on deep jet Nero Marquina stone
        const warp = n1 * 2.1 + n2 * 0.85;
        const v1 = Math.exp(-Math.abs(Math.sin((mu * 2.0 + mv * 1.0) * Math.PI * 2 + warp * 3.4)) * 26.0);
        const v2 = Math.exp(-Math.abs(Math.sin((mu * 1.0 - mv * 3.0) * Math.PI * 2 + n2 * 4.8)) * 36.0) * 0.65;
        const cloud = smoothstep(0.45, 0.80, n1) * 0.18;

        const tone = 0.86 + 0.28 * tileHash;
        let r = (10 + 11 * n1 + 9 * cloud) * tone;
        let g = (11 + 11 * n1 + 9 * cloud) * tone;
        let b = (14 + 12 * n1 + 8 * cloud) * tone;

        // Delicate calcite & warm gold micro-veins
        r = lerp(r, 176, v1 * 0.48);
        g = lerp(g, 170, v1 * 0.46);
        b = lerp(b, 158, v1 * 0.42);

        r = lerp(r, 168, v2 * 0.42);
        g = lerp(g, 134, v2 * 0.36);
        b = lerp(b, 82, v2 * 0.26);

        // Darkened matte grout line
        r = lerp(5, r, grout);
        g = lerp(5, g, grout);
        b = lerp(6, b, grout);

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        height[idx] = lerp(0.18, 0.82 + 0.08 * n2 + 0.04 * micro - v1 * 0.04, bevel) * lerp(0.55, 1.0, grout);
        rough[idx] = lerp(0.84, clamp01(0.16 + 0.16 * n2 + 0.08 * v1 + 0.04 * micro), grout);
        ao[idx] = lerp(0.32, 0.94 + 0.06 * n1, grout);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 2.3),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 2. Smoked-Walnut Herringbone Parquet Flooring (Mezzanine Deck — rich plank-by-plank grain, V-bevels & satin patina)
 */
export function getMezzanineParquetTextures(repX = 1, repY = 1) {
  const base = getOrBuild('mezzanineParquet', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    // Classic European herringbone lattice: 4x4 herringbone macro cells (each cell has 4x1 planks)
    const cells = 4;
    const aspect = 4; // plank length = 4 * plank width
    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        // Rotate 45 deg in periodic integer grid (u+v, u-v) for classic chevron/herringbone weave!
        const gx = u * cells * aspect;
        const gy = v * cells * aspect;
        const ix = Math.floor(gx);
        const iy = Math.floor(gy);
        const fx = gx - ix;
        const fy = gy - iy;

        // Herringbone parity groups consecutive cells into horizontal or vertical 4:1 planks
        const diag = ((ix + iy) % (aspect * 2) + aspect * 2) % (aspect * 2);
        let isHoriz;
        let plankIdX;
        let plankIdY;
        let pu; // 0..1 across plank length
        let pv; // 0..1 across plank width
        if (diag < aspect) {
          isHoriz = true;
          const runStart = ix - diag;
          plankIdX = runStart;
          plankIdY = iy;
          pu = (diag + fx) / aspect;
          pv = fy;
        } else {
          isHoriz = false;
          const step = diag - aspect;
          const runStart = iy - step;
          plankIdX = ix;
          plankIdY = runStart;
          pu = (step + fy) / aspect;
          pv = fx;
        }

        const pHash = hash2(plankIdX, plankIdY, 64, 709);
        const pHash2 = hash2(plankIdX + 19, plankIdY + 31, 64, 733);

        // Plank bevel groove along long and short edges
        const edgeLong = Math.min(pv, 1 - pv);
        const edgeEnd = Math.min(pu, 1 - pu) * aspect;
        const edgeDist = Math.min(edgeLong, edgeEnd);
        const seam = smoothstep(0.022, 0.062, edgeDist);
        const bevel = smoothstep(0.055, 0.115, edgeDist);

        // Rich wood grain coordinates aligned along each individual plank's long axis!
        const grainU = (pu * 0.45 + pHash * 1.7) % 1;
        const grainV = (pv * 3.2 + pHash2 * 2.3) % 1;
        const cathedral = fbmPeriodic(grainU, grainV, 4, 4, 211);
        const fineFiber = periodicNoise((pu * 2.0 + pHash) % 1, (pv * 12.0 + pHash2) % 1, 16, 229);
        const pores = periodicNoise((pu * 3.0 + pHash) % 1, (pv * 24.0 + pHash2) % 1, 32, 241);

        const rings = 0.5 + 0.5 * Math.sin((grainV * 6.0 + cathedral * 4.6) * Math.PI * 2);
        const ringBand = Math.pow(rings, 0.72);
        const poreDip = smoothstep(0.76, 0.94, pores);

        // Rich smoked walnut / warm European oak plank palette with deep natural warmth
        const warmth = 0.72 + 0.48 * pHash;
        const darkStreak = 0.68 + 0.32 * ringBand;
        let r = (82 * warmth * darkStreak + 12 * fineFiber - 20 * poreDip);
        let g = (52 * warmth * darkStreak + 8 * fineFiber - 15 * poreDip);
        let b = (30 * warmth * darkStreak + 5 * fineFiber - 10 * poreDip);

        // Deep shadowed bevel V-groove between herringbone planks
        r = lerp(14, r, seam);
        g = lerp(9, g, seam);
        b = lerp(6, b, seam);

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        // Heightfield captures plank V-grooves, subtle plank height step, grain ridges & wood pores
        const plankHeightStep = 0.92 + 0.08 * pHash2;
        height[idx] = lerp(0.10, plankHeightStep * (0.76 + 0.14 * ringBand + 0.08 * fineFiber - 0.14 * poreDip), bevel)
          * lerp(0.35, 1.0, seam);
        // Satin oil-rubbed walnut on wood fibers, matte in pores & V-grooves
        rough[idx] = lerp(0.88, clamp01(0.32 + 0.20 * (1 - ringBand) + 0.16 * poreDip + 0.08 * (1 - pHash)), seam);
        ao[idx] = lerp(0.28, clamp01(0.92 + 0.08 * ringBand - 0.16 * poreDip), seam);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 3.2),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 3. Old Jaffa Venetian Lime-Plaster Gallery Walls (tactile trowel sweeps, limestone mineral warmth & subtle panel joints)
 */
export function getJaffaPlasterTextures(repX = 1, repY = 1) {
  const base = getOrBuild('jaffaPlaster', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const broad = fbmPeriodic(u, v, 4, 4, 307);
        const trowel = fbmPeriodic((u + broad * 0.12) % 1, (v * 0.65 + broad * 0.08) % 1, 8, 4, 313);
        const grit = periodicNoise(u, v, 64, 331);
        const speck = periodicNoise(u, v, 128, 349);

        // Subtle architectural recessed plaster reveal grid (2x2 gallery plaster bays)
        const sx = Math.min((u * 2) % 1, 1 - ((u * 2) % 1));
        const sy = Math.min((v * 2) % 1, 1 - ((v * 2) % 1));
        const reveal = smoothstep(0.003, 0.010, Math.min(sx, sy));

        const limeTone = 0.90 + 0.10 * broad + 0.06 * (trowel - 0.5);
        const mineralDark = speck > 0.86 ? 0.91 : 1.0;

        let r = 236 * limeTone * mineralDark;
        let g = 229 * limeTone * mineralDark;
        let b = 217 * limeTone * mineralDark;

        r = lerp(188, r, reveal);
        g = lerp(180, g, reveal);
        b = lerp(168, b, reveal);

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        height[idx] = lerp(0.32, 0.65 + 0.22 * trowel + 0.08 * grit - (speck > 0.88 ? 0.10 : 0), reveal);
        rough[idx] = clamp01(0.64 + 0.24 * (1 - trowel) + 0.08 * grit);
        ao[idx] = lerp(0.68, 0.92 + 0.08 * broad, reveal);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 2.2),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 4. Carved Jerusalem Limestone / Roman Travertine Ashlar Wall (Mezzanine Upper Walls & Balustrade Curbs)
 */
export function getMezzanineStoneTextures(repX = 1, repY = 1) {
  const base = getOrBuild('mezzanineStone', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    const rows = 6;
    const cols = 3;
    for (let y = 0; y < size; y++) {
      const v = y / size;
      const row = Math.floor(v * rows);
      const rv = (v * rows) % 1;
      const rowOffset = (row % 2) * 0.5;

      for (let x = 0; x < size; x++) {
        const u = x / size;
        const shiftedU = (u * cols + rowOffset) % cols;
        const col = Math.floor(shiftedU);
        const ru = shiftedU % 1;

        const blockSeed = hash2(col, row, 32, 503);
        const blockTone = 0.87 + 0.22 * blockSeed;

        // Mortar joint + hand-chiseled arris chamfer
        const edgeX = Math.min(ru, 1 - ru) * 2.0;
        const edgeY = Math.min(rv, 1 - rv);
        const mortarEdge = Math.min(edgeX, edgeY);
        const mortar = smoothstep(0.018, 0.052, mortarEdge);
        const chamfer = smoothstep(0.045, 0.11, mortarEdge);

        // Horizontal travertine bedding strata + natural limestone pores/fossils
        const su = (u + blockSeed * 0.43) % 1;
        const sv = (v + blockSeed * 0.29) % 1;
        const strata = fbmPeriodic(su, (sv * 3.0) % 1, 6, 4, 521);
        const band = 0.5 + 0.5 * Math.sin((sv * 10.0 + strata * 2.6) * Math.PI * 2);
        const pitNoise = fbmPeriodic(su, sv, 16, 3, 541);
        const pit = smoothstep(0.73, 0.88, pitNoise);
        const grain = periodicNoise(u, v, 64, 563);

        // Warm Old Jaffa Jerusalem golden-cream limestone palette
        let r = (214 * blockTone) * (0.89 + 0.14 * band) - 26 * pit + 8 * (grain - 0.5);
        let g = (198 * blockTone) * (0.89 + 0.14 * band) - 24 * pit + 7 * (grain - 0.5);
        let b = (172 * blockTone) * (0.88 + 0.15 * band) - 20 * pit + 6 * (grain - 0.5);

        // Recessed warm-taupe lime mortar joint
        r = lerp(136, r, mortar);
        g = lerp(124, g, mortar);
        b = lerp(108, b, mortar);

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        const blockRelief = 0.88 + 0.12 * blockSeed;
        height[idx] = lerp(0.14, blockRelief * (0.74 + 0.14 * band + 0.08 * grain - 0.24 * pit), chamfer)
          * lerp(0.45, 1.0, mortar);
        rough[idx] = lerp(0.92, clamp01(0.56 + 0.18 * (1 - band) + 0.22 * pit + 0.08 * grain), mortar);
        ao[idx] = lerp(0.44, clamp01(0.94 - 0.22 * pit + 0.06 * band), mortar);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 3.4),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 5. Fluted Smoked-Oak Architectural Wainscot & Acoustic Ceiling Slats (Mezzanine walls, fascia soffits & ceiling)
 */
export function getFlutedOakTextures(repX = 1, repY = 1) {
  const base = getOrBuild('flutedOak', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    const slats = 16; // 16 crisp vertical architectural wood battens per tile
    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const sx = u * slats;
        const slatId = Math.floor(sx);
        const sf = sx - slatId; // 0..1 across one batten + acoustic shadow gap
        const sHash = hash2(slatId, 3, 32, 811);

        // Slat occupies [0.14 .. 0.86], dark felt acoustic gap occupies [0..0.14] & [0.86..1]
        const distFromCenter = Math.abs(sf - 0.5) * 2.0; // 0 at slat crown, 1 at gap center
        const isSlat = 1.0 - smoothstep(0.64, 0.78, distFromCenter);
        const slatCrown = 1.0 - smoothstep(0.52, 0.74, distFromCenter);

        // Vertical walnut/oak grain along each batten
        const grain = fbmPeriodic((sf * 0.5 + sHash) % 1, (v * 1.0 + sHash * 0.6) % 1, 8, 4, 823);
        const streak = 0.5 + 0.5 * Math.sin((sf * 3.0 + grain * 3.2) * Math.PI * 2);
        const feltNoise = periodicNoise(u, v, 96, 839);

        const tone = 0.82 + 0.34 * sHash;
        const woodR = (110 * tone) * (0.82 + 0.24 * streak);
        const woodG = (76 * tone) * (0.82 + 0.24 * streak);
        const woodB = (48 * tone) * (0.80 + 0.24 * streak);

        const feltR = 16 + 10 * feltNoise;
        const feltG = 15 + 9 * feltNoise;
        const feltB = 17 + 10 * feltNoise;

        const r = lerp(feltR, woodR, isSlat);
        const g = lerp(feltG, woodG, isSlat);
        const b = lerp(feltB, woodB, isSlat);

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        height[idx] = lerp(0.08 + 0.04 * feltNoise, 0.84 + 0.12 * slatCrown + 0.04 * streak, isSlat);
        rough[idx] = lerp(0.95, clamp01(0.30 + 0.16 * (1 - streak)), isSlat);
        ao[idx] = lerp(0.22, 0.88 + 0.12 * slatCrown, isSlat);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 4.0),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 6. Coffered Charcoal Acoustic-Plaster Museum Ceiling
 */
export function getAcousticCeilingTextures(repX = 1, repY = 1) {
  const base = getOrBuild('acousticCeiling', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const cloud = fbmPeriodic(u, v, 6, 4, 601);
        const stipple = fbmPeriodic(u, v, 32, 3, 617);
        const fine = periodicNoise(u, v, 128, 631);

        // Architectural acoustic panel grid seams (2x2 panels per tile)
        const gx = Math.min((u * 2) % 1, 1 - ((u * 2) % 1));
        const gy = Math.min((v * 2) % 1, 1 - ((v * 2) % 1));
        const seam = smoothstep(0.004, 0.015, Math.min(gx, gy));

        const baseV = 34 + 18 * cloud + 12 * (stipple - 0.5) + 7 * (fine - 0.5);
        const r = lerp(16, baseV * 1.02, seam);
        const g = lerp(16, baseV * 1.00, seam);
        const b = lerp(19, baseV * 1.06, seam);

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        height[idx] = lerp(0.18, 0.56 + 0.24 * stipple + 0.16 * fine, seam);
        rough[idx] = clamp01(0.74 + 0.18 * (1 - cloud) + 0.06 * fine);
        ao[idx] = lerp(0.42, 0.88 + 0.12 * cloud, seam);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 2.8),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 7. Honed Basalt Slate (Plinth shafts, baseboards, door jambs, stair risers & folio lectern body)
 */
export function getHonedBasaltTextures(repX = 1, repY = 1) {
  const base = getOrBuild('honedBasalt', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const strat = fbmPeriodic(u, (v * 2.0) % 1, 6, 4, 907);
        const hone = fbmPeriodic((u * 2.0) % 1, v, 16, 3, 919);
        const crystal = periodicNoise(u, v, 96, 941);
        const glint = smoothstep(0.84, 0.96, crystal);

        const baseLum = 24 + 16 * strat + 7 * (hone - 0.5) + 26 * glint;
        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(baseLum * 0.98)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(baseLum * 1.00)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(baseLum * 1.08)));
        rgba[o + 3] = 255;

        height[idx] = 0.55 + 0.25 * strat + 0.14 * hone + 0.08 * glint;
        rough[idx] = clamp01(0.32 + 0.22 * (1 - strat) - 0.18 * glint + 0.06 * hone);
        ao[idx] = 0.84 + 0.16 * strat;
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 2.0),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 8. Sparkling Polished Black Granite (Plinth tabletops & stair tread inlays)
 */
export function getGraniteTopTextures(repX = 1, repY = 1) {
  const base = getOrBuild('graniteTop', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const n1 = fbmPeriodic(u, v, 8, 4, 1009);
        const speck1 = periodicNoise(u, v, 64, 1013);
        const speck2 = periodicNoise(u, v, 128, 1021);
        const quartz = smoothstep(0.76, 0.93, speck1);
        const mica = smoothstep(0.84, 0.97, speck2);

        const lum = 20 + 12 * n1 + 48 * quartz + 68 * mica;
        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(lum * 0.97)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(lum * 1.00)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(lum * 1.07)));
        rgba[o + 3] = 255;

        height[idx] = 0.62 + 0.14 * n1 + 0.12 * quartz + 0.10 * mica;
        rough[idx] = clamp01(0.18 + 0.12 * (1 - n1) - 0.11 * mica + 0.06 * (1 - quartz));
        ao[idx] = 0.88 + 0.12 * n1;
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 1.5),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 9. Brushed Satin Architectural Brass / Gold Trim (Mezzanine handrails, fascia, stair nosing, clamps & moldings)
 */
export function getBrushedBrassTextures(repX = 1, repY = 1) {
  const base = getOrBuild('brushedBrass', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        // Fine directional wire-brushed hairlines along U + subtle antique tarnish clouds
        const brushFine = periodicNoise(u, v, 16, 1103) * 0.35 + periodicNoise((u * 0.25) % 1, v, 128, 1117) * 0.65;
        const patina = fbmPeriodic(u, v, 6, 4, 1129);
        const micro = periodicNoise(u, v, 64, 1151);

        const patMix = smoothstep(0.45, 0.85, patina) * 0.32;
        const brushMod = 0.90 + 0.20 * brushFine;

        const r = lerp(212, 148, patMix) * brushMod;
        const g = lerp(176, 112, patMix) * brushMod;
        const b = lerp(102, 54, patMix) * brushMod;

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        height[idx] = 0.50 + 0.30 * brushFine + 0.12 * patina + 0.08 * micro;
        rough[idx] = clamp01(0.16 + 0.16 * patMix + 0.12 * (1 - brushFine));
        ao[idx] = 0.86 + 0.14 * (1 - patMix);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 1.9),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 10. Dark Hand-Patinated Architectural Bronze (Mezzanine structural beams, balustrade stanchions, track rails & visitor figure)
 */
export function getPatinatedBronzeTextures(repX = 1, repY = 1) {
  const base = getOrBuild('patinatedBronze', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const cast = fbmPeriodic(u, v, 8, 4, 1201);
        const rub = fbmPeriodic(u, v, 4, 3, 1217);
        const micro = periodicNoise(u, v, 96, 1231);

        const rubHi = smoothstep(0.58, 0.88, rub);
        const r = lerp(42, 92, rubHi) * (0.85 + 0.30 * cast);
        const g = lerp(33, 68, rubHi) * (0.85 + 0.30 * cast);
        const b = lerp(26, 44, rubHi) * (0.85 + 0.30 * cast);

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        height[idx] = 0.48 + 0.32 * cast + 0.16 * micro;
        rough[idx] = clamp01(0.28 + 0.24 * (1 - rubHi) + 0.10 * (1 - cast));
        ao[idx] = 0.80 + 0.20 * cast;
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 2.3),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 11. Ebonized Walnut Wood (Gallery doors & mezzanine bench timber)
 */
export function getEbonizedWalnutTextures(repX = 1, repY = 1) {
  const base = getOrBuild('ebonizedWalnut', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const w1 = fbmPeriodic((u * 2.0) % 1, v, 4, 4, 1301);
        const pore = periodicNoise((u * 4.0) % 1, v, 64, 1321);
        const rings = 0.5 + 0.5 * Math.sin((u * 10.0 + w1 * 4.2) * Math.PI * 2);
        const dip = smoothstep(0.76, 0.94, pore);

        const r = 42 + 22 * rings - 14 * dip;
        const g = 33 + 16 * rings - 11 * dip;
        const b = 27 + 12 * rings - 9 * dip;

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        height[idx] = 0.60 + 0.24 * rings - 0.22 * dip;
        rough[idx] = clamp01(0.28 + 0.20 * (1 - rings) + 0.22 * dip);
        ao[idx] = clamp01(0.88 + 0.12 * rings - 0.20 * dip);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 2.2),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 12. Pebbled Morocco Leather (Mezzanine gallery bench cushion & 3D Folio Lectern binding)
 */
export function getMoroccoLeatherTextures(repX = 1, repY = 1) {
  const base = getOrBuild('moroccoLeather', () => {
    const size = 256;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const pebble = fbmPeriodic(u, v, 24, 3, 1409);
        const crease = fbmPeriodic(u, v, 6, 3, 1423);
        const dome = smoothstep(0.25, 0.78, pebble);

        const lum = 24 + 16 * dome + 8 * crease;
        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(lum * 1.12)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(lum * 0.94)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(lum * 0.82)));
        rgba[o + 3] = 255;

        height[idx] = 0.28 + 0.56 * dome + 0.14 * crease;
        rough[idx] = clamp01(0.34 + 0.30 * (1 - dome));
        ao[idx] = 0.70 + 0.30 * dome;
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 2.8),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 13. Translucent Fluted Alabaster Stone (Mezzanine architectural wall sconce shades)
 */
export function getAlabasterTextures(repX = 1, repY = 1) {
  const base = getOrBuild('alabaster', () => {
    const size = 256;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const vein = fbmPeriodic(u, v, 5, 4, 1511);
        const flute = 0.5 + 0.5 * Math.cos(u * 14 * Math.PI * 2);

        const r = 248 - 18 * vein;
        const g = 236 - 24 * vein;
        const b = 212 - 32 * vein;

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.round(r);
        rgba[o + 1] = Math.round(g);
        rgba[o + 2] = Math.round(b);
        rgba[o + 3] = 255;

        height[idx] = 0.35 + 0.50 * flute + 0.12 * vein;
        rough[idx] = clamp01(0.28 + 0.22 * vein);
        ao[idx] = 0.82 + 0.18 * flute;
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 2.2),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 14. Illuminated Monograph Open Folio Spread (Canvas PBR map + rag-paper normal & roughness for the 3D Folio Lectern!)
 */
export function createFolioBookSpreadTextures(roomTitle, roomSubtitle, pieceCount) {
  const w = 1024;
  const h = 640;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');

  // Warm handmade cotton-rag parchment background with rich antique warmth & gutter shadow
  const bg = ctx.createLinearGradient(0, 0, w, 0);
  bg.addColorStop(0.0, '#d8ccb4');
  bg.addColorStop(0.45, '#ebe2ce');
  bg.addColorStop(0.50, '#b5a58a');
  bg.addColorStop(0.55, '#ebe2ce');
  bg.addColorStop(1.0, '#d8ccb4');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);

  // Subtle cotton paper grain dots
  ctx.fillStyle = 'rgba(130, 112, 84, 0.06)';
  for (let i = 0; i < 2400; i++) {
    const px = ((i * 7919) % w);
    const py = ((i * 6271) % h);
    ctx.fillRect(px, py, 2, 2);
  }

  // Double gilt border on both left and right folio pages
  const drawFrame = (ox) => {
    ctx.strokeStyle = '#ae8a3c';
    ctx.lineWidth = 4;
    ctx.strokeRect(ox + 28, 30, 448, h - 60);
    ctx.strokeStyle = 'rgba(174, 138, 60, 0.45)';
    ctx.lineWidth = 1.5;
    ctx.strokeRect(ox + 38, 40, 428, h - 80);
  };
  drawFrame(0);
  drawFrame(512);

  // Left page: Illuminated gold-framed sculptural crest plate
  ctx.fillStyle = '#18171a';
  ctx.fillRect(72, 86, 360, 356);
  ctx.strokeStyle = '#c5a664';
  ctx.lineWidth = 3;
  ctx.strokeRect(72, 86, 360, 356);

  // Sculptural golden sphere motif inside left plate
  const grd = ctx.createRadialGradient(252, 238, 12, 252, 248, 132);
  grd.addColorStop(0, '#f3d78c');
  grd.addColorStop(0.45, '#b88d3a');
  grd.addColorStop(0.85, '#4c3518');
  grd.addColorStop(1, '#18171a');
  ctx.fillStyle = grd;
  ctx.beginPath();
  ctx.arc(252, 248, 118, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = '#e4c274';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(252, 248, 126, 0, Math.PI * 2);
  ctx.stroke();

  ctx.fillStyle = '#6f541f';
  ctx.font = '400 18px Lato, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('CATALOGUE RAISONNÉ · PLATE I', 252, 488);
  ctx.fillStyle = '#443d32';
  ctx.font = 'italic 20px Georgia, serif';
  ctx.fillText('Old Jaffa Atelier · Cast Bronze, Silver & 24K Gold', 252, 526);

  // Right page: Monograph title, ornament & curatorial text
  ctx.fillStyle = '#8b6824';
  ctx.font = '700 16px Lato, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('FRANK MEISLER GALLERY MONOGRAPH', 768, 98);

  ctx.fillStyle = '#161412';
  ctx.font = '400 44px Oranienbaum, Georgia, serif';
  ctx.fillText((roomTitle || 'JERUSALEM').toUpperCase(), 768, 168);

  ctx.fillStyle = '#ae8a3c';
  ctx.fillRect(676, 198, 184, 2);
  ctx.font = '20px Georgia, serif';
  ctx.fillText('✦', 768, 224);

  ctx.fillStyle = '#5a4e3e';
  ctx.font = '400 19px Lato, sans-serif';
  ctx.fillText((roomSubtitle || 'FINE ART METAL SCULPTURES').toUpperCase(), 768, 266);

  ctx.fillStyle = '#2d2924';
  ctx.font = '300 20px Georgia, serif';
  const lines = [
    `${pieceCount || 25} Authenticated Masterworks`,
    'Hand-cast in Old Jaffa using lost-wax',
    'bronze, sterling silver, and 24K gold',
    'accents on honed granite & marble.',
    '',
    'Click this Monograph or any sculpture',
    'in the hall to inspect full folio plates,',
    'exact dimensions, and provenance.',
  ];
  let ly = 326;
  for (const ln of lines) {
    ctx.fillText(ln, 768, ly);
    ly += 30;
  }

  const map = new THREE.CanvasTexture(c);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = _maxAniso;

  // Paired cotton-rag paper micro-fiber normal & roughness maps
  const paperBase = getOrBuild('ragPaperPbr', () => {
    const size = 256;
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const fiber = fbmPeriodic(u, v, 16, 4, 1601);
        const fine = periodicNoise(u, v, 96, 1619);
        const idx = y * size + x;
        height[idx] = 0.45 + 0.35 * fiber + 0.20 * fine;
        rough[idx] = clamp01(0.76 + 0.18 * (1 - fiber));
      }
    }
    return {
      normalMap: buildNormalDataTexture(height, size, 1.5),
      roughnessMap: buildGrayDataTexture(rough, size),
    };
  });

  return {
    map,
    normalMap: paperBase.normalMap,
    roughnessMap: paperBase.roughnessMap,
  };
}

/**
 * 15. Old Jaffa Warm Cream-Sandstone Ceramic Floor Tiles (ref1.jpg — 45x45 cm warm sand tiles & clean recessed grout)
 */
export function getJaffaTileFloorTextures(repX = 1, repY = 1) {
  const base = getOrBuild('jaffaTileFloor', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    const tiles = 4;
    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const tu = (u * tiles) % 1;
        const tv = (v * tiles) % 1;
        const tidX = Math.floor(u * tiles);
        const tidY = Math.floor(v * tiles);
        const th = hash2(tidX, tidY, 16, 1709);
        const th2 = hash2(tidX + 7, tidY + 13, 16, 1723);

        const edge = Math.min(Math.min(tu, 1 - tu), Math.min(tv, 1 - tv));
        const grout = smoothstep(0.008, 0.020, edge);
        const bevel = smoothstep(0.018, 0.036, edge);

        const mu = (u + th * 0.43) % 1;
        const mv = (v + th2 * 0.59) % 1;
        const cloud = fbmPeriodic(mu, mv, 4, 4, 1741);
        const fine = fbmPeriodic(mu, mv, 12, 3, 1759);
        const micro = periodicNoise(u, v, 64, 1777);

        // Warm sunlit Mediterranean sand-cream ceramic / honed Jerusalem limestone tile
        const warmth = 0.93 + 0.12 * th;
        let r = (192 + 16 * cloud + 8 * (fine - 0.5) + 4 * (micro - 0.5)) * warmth;
        let g = (172 + 14 * cloud + 7 * (fine - 0.5) + 4 * (micro - 0.5)) * warmth;
        let b = (142 + 12 * cloud + 6 * (fine - 0.5) + 3 * (micro - 0.5)) * warmth;

        // Subtle warm taupe grout seams
        r = lerp(108, r, grout);
        g = lerp(95, g, grout);
        b = lerp(78, b, grout);

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        height[idx] = lerp(0.16, 0.84 + 0.06 * fine + 0.03 * micro, bevel) * lerp(0.48, 1.0, grout);
        rough[idx] = lerp(0.88, clamp01(0.34 + 0.16 * (1 - cloud) + 0.06 * micro), grout);
        ao[idx] = lerp(0.56, 0.94 + 0.06 * cloud, grout);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 2.0),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 16. Old Jaffa Hand-Troweled Whitewashed Lime Plaster (ref1.jpg & ref2.jpg — organic Mediterranean plaster over masonry, NO boxy grid!)
 */
export function getJaffaWhitewashPlasterTextures(repX = 1, repY = 1) {
  const base = getOrBuild('jaffaWhitewashPlaster', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        // Organic gentle masonry undulation beneath hand-troweled lime wash
        const swell = fbmPeriodic(u, v, 3, 4, 1801);
        const trowel = fbmPeriodic((u + swell * 0.16) % 1, (v * 0.8 + swell * 0.11) % 1, 8, 4, 1823);
        const sandGrit = periodicNoise(u, v, 48, 1847);
        const pore = periodicNoise(u, v, 112, 1867);

        const tone = 0.90 + 0.09 * swell + 0.06 * (trowel - 0.5) - (pore > 0.87 ? 0.055 : 0);
        const r = Math.min(255, Math.round(228 * tone));
        const g = Math.min(218, Math.round(216 * tone));
        const b = Math.min(202, Math.round(196 * tone));

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = r;
        rgba[o + 1] = g;
        rgba[o + 2] = b;
        rgba[o + 3] = 255;

        height[idx] = clamp01(0.48 + 0.24 * swell + 0.20 * trowel + 0.06 * sandGrit - (pore > 0.88 ? 0.14 : 0));
        rough[idx] = clamp01(0.74 + 0.18 * (1 - trowel) + 0.06 * sandGrit);
        ao[idx] = clamp01(0.88 + 0.12 * swell - (pore > 0.88 ? 0.12 : 0));
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 2.8),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 17. Old Jaffa Exposed Honey-Ochre Kurkar Sandstone Blocks (ref1.jpg left arch & ref2.jpg iconic stone voussoirs!)
 */
export function getKurkarSandstoneTextures(repX = 1, repY = 1) {
  const base = getOrBuild('kurkarSandstone', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    const rows = 4;
    const cols = 2;
    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const ry = v * rows;
        const rowId = Math.floor(ry);
        const fv = ry - rowId;
        const shift = (rowId % 2) * 0.5;
        const rx = ((u + shift) % 1) * cols;
        const colId = Math.floor(rx);
        const fu = rx - colId;

        const bh = hash2(colId, rowId, 16, 1901);
        const bh2 = hash2(colId + 5, rowId + 11, 16, 1931);

        // Weathered organic stone block joints
        const jitter = (fbmPeriodic(u, v, 12, 3, 1949) - 0.5) * 0.03;
        const edgeV = Math.min(fv, 1 - fv) + jitter * 0.6;
        const edgeU = Math.min(fu, 1 - fu) + jitter * 0.5;
        const mortar = smoothstep(0.020, 0.055, Math.min(edgeU * 1.4, edgeV));
        const chisel = smoothstep(0.050, 0.140, Math.min(edgeU * 1.4, edgeV));

        // Porous coastal Kurkar sandstone fossils, honey ochre pockets & sandy grain
        const grain = fbmPeriodic(u, v, 8, 4, 1973);
        const pits = fbmPeriodic(u, v, 24, 3, 1993);
        const grit = periodicNoise(u, v, 96, 2003);
        const pitMask = smoothstep(0.68, 0.88, pits);

        const tone = 0.80 + 0.30 * bh;
        const ochre = 0.92 + 0.16 * bh2;
        let r = (182 * ochre + 20 * grain - 38 * pitMask + 10 * (grit - 0.5)) * tone;
        let g = (162 * ochre + 18 * grain - 34 * pitMask + 9 * (grit - 0.5)) * tone;
        let b = (126 * ochre + 14 * grain - 26 * pitMask + 7 * (grit - 0.5)) * tone;

        // Warm weathered sandy-ash lime mortar in recessed joints (authentic Old Jaffa limestone from ref1/ref2!)
        r = lerp(200, r, mortar);
        g = lerp(190, g, mortar);
        b = lerp(170, b, mortar);

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        const blockH = 0.72 + 0.16 * grain - 0.24 * pitMask + 0.08 * grit;
        height[idx] = lerp(0.14, lerp(0.55, blockH, chisel), mortar);
        rough[idx] = clamp01(0.84 + 0.14 * pitMask + 0.06 * (1 - mortar));
        ao[idx] = lerp(0.45, clamp01(0.88 - 0.28 * pitMask + 0.10 * grain), mortar);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 3.6),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 18. Warm Cream-Ivory Satin Lacquered Boutique Columns & Cabinets (ref1.jpg & ref2.jpg)
 */
export function getCreamLacquerTextures(repX = 1, repY = 1) {
  const base = getOrBuild('creamLacquer', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const brush = fbmPeriodic(u, v * 0.25, 16, 3, 2111);
        const micro = periodicNoise(u, v, 64, 2131);
        const subtle = fbmPeriodic(u, v, 4, 3, 2143);

        const tone = 0.945 + 0.055 * subtle + 0.025 * (brush - 0.5);
        const r = Math.min(255, Math.round(228 * tone));
        const g = Math.min(255, Math.round(219 * tone));
        const b = Math.min(255, Math.round(200 * tone));

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = r;
        rgba[o + 1] = g;
        rgba[o + 2] = b;
        rgba[o + 3] = 255;

        height[idx] = 0.5 + 0.08 * brush + 0.04 * micro;
        rough[idx] = clamp01(0.28 + 0.10 * (1 - brush) + 0.04 * micro);
        ao[idx] = clamp01(0.95 + 0.05 * subtle);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 0.8),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 19. Polished White Carrara Veined Marble Slabs (ref2.jpg round column & center plinth top)
 */
export function getCarraraMarbleSlabTextures(repX = 1, repY = 1) {
  const base = getOrBuild('carraraMarbleSlab', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const n1 = fbmPeriodic(u, v, 4, 4, 2203);
        const n2 = fbmPeriodic(u, v, 9, 4, 2221);
        const warp = n1 * 2.2 + n2 * 0.9;
        const vein1 = Math.exp(-Math.abs(Math.sin((u * 1.5 + v * 1.0) * Math.PI * 2 + warp * 3.1)) * 18.0);
        const vein2 = Math.exp(-Math.abs(Math.sin((u * 2.0 - v * 1.5) * Math.PI * 2 + n2 * 4.5)) * 28.0) * 0.55;
        const vMix = clamp01(vein1 * 0.65 + vein2 * 0.45);

        let r = lerp(236 - 10 * n1, 152, vMix);
        let g = lerp(235 - 10 * n1, 156, vMix);
        let b = lerp(230 - 9 * n1, 162, vMix);

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.max(0, Math.round(r)));
        rgba[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
        rgba[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
        rgba[o + 3] = 255;

        height[idx] = 0.78 - 0.08 * vMix + 0.04 * n2;
        rough[idx] = clamp01(0.14 + 0.12 * vMix + 0.06 * n2);
        ao[idx] = clamp01(0.94 - 0.06 * vMix);
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 1.0),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 20. Mirror-Polished Nero Assoluto Black Granite Counter Slabs (ref1.jpg right columns & ref2.jpg right column)
 */
export function getPolishedBlackGraniteTextures(repX = 1, repY = 1) {
  const base = getOrBuild('polishedBlackGranite', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const cloud = fbmPeriodic(u, v, 6, 3, 2309);
        const fleck = periodicNoise(u, v, 64, 2333);
        const mica = periodicNoise(u, v, 128, 2351);
        const glint = mica > 0.89 ? 28 : 0;

        const r = 14 + 10 * cloud + 8 * fleck + glint;
        const g = 15 + 10 * cloud + 8 * fleck + glint;
        const b = 18 + 11 * cloud + 9 * fleck + glint;

        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = Math.min(255, Math.round(r));
        rgba[o + 1] = Math.min(255, Math.round(g));
        rgba[o + 2] = Math.min(255, Math.round(b));
        rgba[o + 3] = 255;

        height[idx] = 0.72 + 0.06 * fleck + (glint ? 0.04 : 0);
        rough[idx] = clamp01(0.08 + 0.08 * (1 - cloud) + (glint ? -0.04 : 0.03 * fleck));
        ao[idx] = 0.96 + 0.04 * cloud;
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 0.8),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 21. Satin Brushed Chrome / Anodized Aluminum (ref1.jpg spotlight rails, drawer knobs & glass table frames)
 */
export function getBrushedChromeTextures(repX = 1, repY = 1) {
  const base = getOrBuild('brushedChrome', () => {
    const size = ARCH_TEX_SIZE;
    const rgba = new Uint8Array(size * size * 4);
    const height = new Float32Array(size * size);
    const rough = new Float32Array(size * size);
    const ao = new Float32Array(size * size);

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const streak = fbmPeriodic(u * 0.25, v, 32, 3, 2411);
        const micro = periodicNoise(u, v, 96, 2437);

        const c = Math.min(255, Math.round(202 + 22 * streak + 8 * (micro - 0.5)));
        const idx = y * size + x;
        const o = idx * 4;
        rgba[o] = c;
        rgba[o + 1] = Math.min(255, c + 2);
        rgba[o + 2] = Math.min(255, c + 5);
        rgba[o + 3] = 255;

        height[idx] = 0.5 + 0.14 * streak + 0.04 * micro;
        rough[idx] = clamp01(0.22 + 0.12 * (1 - streak) + 0.04 * micro);
        ao[idx] = 0.94 + 0.06 * streak;
      }
    }
    return {
      map: buildSRGBDataTexture(rgba, size),
      normalMap: buildNormalDataTexture(height, size, 1.1),
      roughnessMap: buildGrayDataTexture(rough, size),
      aoMap: buildGrayDataTexture(ao, size),
      heightMap: buildGrayDataTexture(height, size),
    };
  });
  return repX === 1 && repY === 1 ? base : makeRepeatClone(base, repX, repY);
}

/**
 * 22. Sun-Dappled Old Jaffa Sandstone Alleyway Exterior Backdrop (seen through the arched storefront windows — ref2.jpg!)
 */
export function getJaffaAlleyBackdropTexture() {
  return getOrBuild('jaffaAlleyBackdrop', () => {
    const w = 512;
    const h = 512;
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const ctx = c.getContext('2d');

    // Warm Mediterranean sky slice at very top
    const sky = ctx.createLinearGradient(0, 0, 0, 120);
    sky.addColorStop(0, '#96c4df');
    sky.addColorStop(1, '#d8e6ec');
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, w, 120);

    // Opposite Old Jaffa sandstone building facade in warm sunlit ochre
    const wallG = ctx.createLinearGradient(0, 55, w, 390);
    wallG.addColorStop(0, '#c8b08a');
    wallG.addColorStop(0.5, '#b69c74');
    wallG.addColorStop(1, '#9d825c');
    ctx.fillStyle = wallG;
    ctx.fillRect(0, 55, w, 335);

    // Chiseled ashlar sandstone courses across the alley facade
    for (let row = 0; row < 12; row++) {
      const y = 62 + row * 28;
      const shift = (row % 2) * 34;
      for (let col = -1; col < 8; col++) {
        const x = col * 72 + shift;
        const shade = ((row * 17 + col * 31) % 24) - 12;
        ctx.fillStyle = `rgb(${182 + shade}, ${156 + shade}, ${118 + shade})`;
        ctx.fillRect(x + 2, y + 2, 68, 24);
        ctx.strokeStyle = 'rgba(92, 74, 48, 0.38)';
        ctx.lineWidth = 1.5;
        ctx.strokeRect(x + 2, y + 2, 68, 24);
      }
    }

    // Neighboring arched alley doorway & dark iron grille in perspective
    ctx.fillStyle = '#4c4134';
    ctx.beginPath();
    ctx.arc(104, 245, 42, Math.PI, 0);
    ctx.lineTo(146, 390);
    ctx.lineTo(62, 390);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = '#d9c6a3';
    ctx.lineWidth = 5;
    ctx.stroke();

    // Neighboring sunlit gallery display box on opposite stone wall (like ref2.jpg!)
    ctx.fillStyle = '#e8e2d8';
    ctx.fillRect(298, 178, 76, 108);
    ctx.fillStyle = '#1f2329';
    ctx.fillRect(306, 186, 60, 92);
    ctx.strokeStyle = '#c5a664';
    ctx.lineWidth = 2;
    ctx.strokeRect(312, 192, 48, 80);

    // Sunlit cobblestone Mazal Aryeh alleyway pavement
    const roadG = ctx.createLinearGradient(0, 388, 0, h);
    roadG.addColorStop(0, '#a8967c');
    roadG.addColorStop(1, '#7d6e5a');
    ctx.fillStyle = roadG;
    ctx.fillRect(0, 388, w, h - 388);
    for (let r = 0; r < 8; r++) {
      const ry = 394 + r * 15;
      for (let k = 0; k < 14; k++) {
        const rx = k * 40 + (r % 2) * 18;
        ctx.fillStyle = `rgba(225, 212, 190, ${0.14 + ((r + k) % 3) * 0.06})`;
        ctx.fillRect(rx, ry, 32, 10);
      }
    }

    // Soft Mediterranean sunlight haze across the alley
    const haze = ctx.createRadialGradient(256, 160, 30, 256, 220, 320);
    haze.addColorStop(0, 'rgba(255, 246, 224, 0.22)');
    haze.addColorStop(1, 'rgba(38, 30, 20, 0.22)');
    ctx.fillStyle = haze;
    ctx.fillRect(0, 0, w, h);

    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = _maxAniso;
    return tex;
  });
}

/**
 * 23. Curated Monochrome Atelier Wall Frame Texture (ref1.jpg framed B&W heritage plates between arches)
 */
export function createAtelierFrameTexture(variant = 0) {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 340;
  const ctx = c.getContext('2d');

  // Crisp gallery mat board
  ctx.fillStyle = '#f2efe8';
  ctx.fillRect(0, 0, 256, 340);

  // Inner archival monochrome photograph plate
  const g = ctx.createLinearGradient(28, 30, 228, 286);
  g.addColorStop(0, '#2a2927');
  g.addColorStop(0.5, '#1b1a18');
  g.addColorStop(1, '#32302d');
  ctx.fillStyle = g;
  ctx.fillRect(28, 30, 200, 246);

  ctx.strokeStyle = 'rgba(220, 214, 202, 0.72)';
  ctx.lineWidth = 2;
  if (variant % 3 === 0) {
    // Old Jaffa sandstone arch silhouette study
    ctx.beginPath();
    ctx.arc(128, 152, 62, Math.PI, 0);
    ctx.lineTo(190, 244);
    ctx.lineTo(66, 244);
    ctx.closePath();
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(128, 152, 46, Math.PI, 0);
    ctx.lineTo(174, 244);
    ctx.lineTo(82, 244);
    ctx.closePath();
    ctx.stroke();
    ctx.fillStyle = 'rgba(232, 226, 214, 0.22)';
    ctx.beginPath();
    ctx.arc(128, 168, 28, 0, Math.PI * 2);
    ctx.fill();
  } else if (variant % 3 === 1) {
    // Kinetic sphere blueprint drafting elevation
    ctx.beginPath();
    ctx.arc(128, 140, 56, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(128, 140, 56, 20, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(128, 140, 24, 56, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.strokeRect(94, 204, 68, 28);
  } else {
    // Old Jaffa compass / zodiac rosette stone relief study (ref2.jpg keystone motif)
    ctx.beginPath();
    ctx.arc(128, 152, 58, 0, Math.PI * 2);
    ctx.stroke();
    for (let k = 0; k < 8; k++) {
      const a = (k / 8) * Math.PI * 2;
      ctx.beginPath();
      ctx.moveTo(128 + Math.cos(a) * 18, 152 + Math.sin(a) * 18);
      ctx.lineTo(128 + Math.cos(a) * 56, 152 + Math.sin(a) * 56);
      ctx.stroke();
    }
    ctx.beginPath();
    ctx.arc(128, 152, 18, 0, Math.PI * 2);
    ctx.stroke();
  }

  ctx.fillStyle = '#4e4940';
  ctx.font = '400 11px Lato, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('OLD JAFFA ATELIER · EST. 1966', 128, 308);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = _maxAniso;
  return tex;
}

/**
 * 24. Iconic Hanging "Frank Meisler GALLERY" Alley Sign Texture (ref3-alley.jpg & ref5-climbing.jpg)
 */
export function getHangingGallerySignTexture() {
  return getOrBuild('hangingGallerySign', () => {
    const c = document.createElement('canvas');
    c.width = 512;
    c.height = 256;
    const ctx = c.getContext('2d');

    // Warm cream backlit lightbox face with slim dark border (exact ref3-alley.jpg look!)
    const bg = ctx.createLinearGradient(0, 0, 0, 256);
    bg.addColorStop(0, '#f3efe5');
    bg.addColorStop(1, '#e4dccb');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, 512, 256);

    ctx.strokeStyle = '#24211d';
    ctx.lineWidth = 10;
    ctx.strokeRect(5, 5, 502, 246);

    ctx.fillStyle = '#151412';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = '700 66px Lato, Arial, sans-serif';
    ctx.fillText('Frank Meisler', 256, 98, 460);
    ctx.font = '700 58px Lato, Arial, sans-serif';
    ctx.fillText('GALLERY', 256, 174, 420);

    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = _maxAniso;
    return tex;
  });
}
