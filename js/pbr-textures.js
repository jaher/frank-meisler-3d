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
