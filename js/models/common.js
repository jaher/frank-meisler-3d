/**
 * Shared Sculpture Materials, Granite Bases, Exact-Dimension Fitting & Procedural Helpers
 *
 * Every sculpture is scaled via Box3 so its world dimensions (1 unit = 1 meter)
 * match data/catalog.json dimensions_cm {height, width, length} accurately and
 * rests flush at y = 0 on its plinth.
 */

import * as THREE from 'three';
import { createGalleryMetalMaterial } from '../shaders.js?v=20261208-08';

/** Deterministic seeded PRNG (Mulberry32) so every product id builds reproducibly. */
export function makeRand(seed) {
  let a = (seed >>> 0) || 1;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Shared non-metallic materials (granite, lapis, marble, obsidian backing)
const SHARED_STATIC_MATS = {
  granite: new THREE.MeshStandardMaterial({
    color: 0x16171a,
    metalness: 0.14,
    roughness: 0.16,
    envMapIntensity: 1.15,
  }),
  graniteGrey: new THREE.MeshStandardMaterial({
    color: 0x35373b,
    metalness: 0.1,
    roughness: 0.24,
    envMapIntensity: 1.0,
  }),
  obsidianBack: new THREE.MeshStandardMaterial({
    color: 0x0f1013,
    metalness: 0.18,
    roughness: 0.22,
    envMapIntensity: 0.9,
  }),
  jerusalemStone: new THREE.MeshStandardMaterial({
    color: 0xd8cbb0,
    metalness: 0.04,
    roughness: 0.72,
    envMapIntensity: 0.6,
  }),
  lapis: new THREE.MeshStandardMaterial({
    color: 0x173a8a,
    metalness: 0.12,
    roughness: 0.14,
    envMapIntensity: 1.3,
  }),
  wood: new THREE.MeshStandardMaterial({
    color: 0x5c3a21,
    metalness: 0.06,
    roughness: 0.45,
  }),
  concrete: new THREE.MeshStandardMaterial({
    color: 0xa7a39b,
    metalness: 0.25,
    roughness: 0.68,
    envMapIntensity: 0.75,
  }),
  frameBlack: new THREE.MeshStandardMaterial({
    color: 0x121214,
    metalness: 0.3,
    roughness: 0.32,
  }),
};

// Pool of 6 patina-seed variants per metal family so pieces have individual patina
// variation while sharing GPU shader programs and minimizing unique materials.
const METAL_POOLS = {};

function getPooledMetal(family, variantIdx) {
  const key = `${family}_${variantIdx % 6}`;
  if (METAL_POOLS[key]) return METAL_POOLS[key];

  const seed = 1.0 + (variantIdx % 6) * 2.37;
  const presets = {
    silver: {
      color: 0xdddfe5,
      metalness: 0.94,
      roughness: 0.21,
      patinaColor: 0x4b4e57,
      patinaStrength: 0.22,
      anisoStrength: 0.36,
      brushScale: 72.0,
      envMapIntensity: 1.45,
    },
    silverSatin: {
      color: 0xc9ccd2,
      metalness: 0.88,
      roughness: 0.34,
      patinaColor: 0x3b3d44,
      patinaStrength: 0.28,
      anisoStrength: 0.28,
      brushScale: 58.0,
      envMapIntensity: 1.3,
    },
    gold: {
      color: 0xd9b35c,
      metalness: 0.95,
      roughness: 0.19,
      patinaColor: 0x6b4b19,
      patinaStrength: 0.20,
      anisoStrength: 0.40,
      brushScale: 68.0,
      envMapIntensity: 1.5,
    },
    goldAntique: {
      color: 0xb99142,
      metalness: 0.90,
      roughness: 0.29,
      patinaColor: 0x4c3412,
      patinaStrength: 0.34,
      anisoStrength: 0.30,
      brushScale: 56.0,
      envMapIntensity: 1.35,
    },
    bronze: {
      color: 0x9c7244,
      metalness: 0.89,
      roughness: 0.30,
      patinaColor: 0x312012,
      patinaStrength: 0.42,
      anisoStrength: 0.34,
      brushScale: 60.0,
      envMapIntensity: 1.35,
    },
    bronzeDark: {
      color: 0x6d4e31,
      metalness: 0.84,
      roughness: 0.36,
      patinaColor: 0x1e140c,
      patinaStrength: 0.48,
      anisoStrength: 0.26,
      brushScale: 52.0,
      envMapIntensity: 1.2,
    },
    copper: {
      color: 0xc2774c,
      metalness: 0.91,
      roughness: 0.26,
      patinaColor: 0x452214,
      patinaStrength: 0.32,
      anisoStrength: 0.34,
      brushScale: 64.0,
      envMapIntensity: 1.38,
    },
    pewter: {
      color: 0x8d919a,
      metalness: 0.86,
      roughness: 0.34,
      patinaColor: 0x2c2f36,
      patinaStrength: 0.34,
      anisoStrength: 0.26,
      brushScale: 54.0,
      envMapIntensity: 1.25,
    },
  };

  const cfg = presets[family] || presets.bronze;
  METAL_POOLS[key] = createGalleryMetalMaterial({ ...cfg, patinaSeed: seed });
  return METAL_POOLS[key];
}

/**
 * Determine the authentic Frank Meisler material palette for a product based on its
 * title, description, and ID patina seed.
 */
export function getSculptureMaterials(product) {
  const idx = Math.abs(product.id || 1) % 6;
  const text = `${product.name || ''} ${product.description || ''}`.toLowerCase();
  const isBronze = text.includes('bronze') || text.includes('бронз');
  const isGoldPrimary = text.includes('(g)') || text.includes('gold plated') || text.includes('позолот') || text.includes('золот');
  const isColor = (product.categories || []).some((c) => /color|цвете/i.test(c)) || text.includes('in color');

  const silver = getPooledMetal('silver', idx);
  const silverSatin = getPooledMetal('silverSatin', idx);
  const gold = getPooledMetal('gold', idx);
  const goldAntique = getPooledMetal('goldAntique', idx);
  const bronze = getPooledMetal('bronze', idx);
  const bronzeDark = getPooledMetal('bronzeDark', idx);
  const copper = getPooledMetal('copper', idx);
  const pewter = getPooledMetal('pewter', idx);

  let primary = silver;
  let secondary = gold;
  let accent = goldAntique;

  if (isBronze) {
    primary = bronze;
    secondary = goldAntique;
    accent = bronzeDark;
  } else if (isGoldPrimary && !text.includes('silver') && !text.includes('серебр')) {
    primary = gold;
    secondary = silver;
    accent = goldAntique;
  } else if (text.includes('brass') || text.includes('латун')) {
    primary = goldAntique;
    secondary = bronze;
    accent = gold;
  }

  return {
    primary,
    secondary,
    accent,
    silver,
    silverSatin,
    gold,
    goldAntique,
    bronze,
    bronzeDark,
    copper,
    pewter,
    isBronze,
    isColor,
    ...SHARED_STATIC_MATS,
  };
}

/** Create a subtle metallic color enamel material for Meisler in Color pieces. */
const COLOR_MAT_CACHE = new Map();
export function getEnamelMaterial(hex) {
  if (!COLOR_MAT_CACHE.has(hex)) {
    COLOR_MAT_CACHE.set(
      hex,
      new THREE.MeshStandardMaterial({
        color: hex,
        metalness: 0.35,
        roughness: 0.24,
        envMapIntensity: 1.25,
      })
    );
  }
  return COLOR_MAT_CACHE.get(hex);
}

/** Add a tiny gold Frank Meisler signature bar to the front of a granite base. */
export function addSignaturePlaque(parent, y, z, width, goldMat) {
  const plaque = new THREE.Mesh(
    new THREE.BoxGeometry(width, Math.max(width * 0.22, 0.004), Math.max(width * 0.06, 0.002)),
    goldMat
  );
  plaque.position.set(0, y, z);
  parent.add(plaque);
  return plaque;
}

/**
 * Stepped hexagonal black granite pedestal base (signature Frank Meisler sphere base).
 * Returns total height of the base + collar.
 */
export function buildSteppedHexBase(group, radius, totalH, tiers, mats) {
  const tierCount = Math.max(2, Math.min(4, tiers));
  const stepH = (totalH * 0.72) / tierCount;
  let y = 0;

  for (let i = 0; i < tierCount; i++) {
    const t = i / tierCount;
    const r = radius * (1.0 - t * 0.38);
    const h = i === tierCount - 1 ? stepH * 1.15 : stepH;
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.985, r, h, 6), mats.granite);
    mesh.position.y = y + h * 0.5;
    mesh.rotation.y = Math.PI / 6;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    group.add(mesh);

    if (i === 0) {
      addSignaturePlaque(group, h * 0.5, r * 0.87, r * 0.44, mats.gold);
    }
    y += h;
  }

  // Upper narrow hexagonal plinth block
  const neckBlockH = totalH * 0.19;
  const neckBlockR = radius * 0.34;
  const block = new THREE.Mesh(
    new THREE.CylinderGeometry(neckBlockR, neckBlockR, neckBlockH, 6),
    mats.granite
  );
  block.position.y = y + neckBlockH * 0.5;
  block.rotation.y = Math.PI / 6;
  block.castShadow = true;
  group.add(block);
  y += neckBlockH;

  // Turned brass/gold revolving collar ring
  const collarH = totalH * 0.10;
  const collar = new THREE.Mesh(
    new THREE.CylinderGeometry(neckBlockR * 0.72, neckBlockR * 0.84, collarH, 16),
    mats.goldAntique
  );
  collar.position.y = y + collarH * 0.5;
  group.add(collar);
  y += collarH;

  return y;
}

/**
 * Clean rectangular black granite block base with subtle chamfered top edge and gold signature bar.
 */
export function buildGraniteBlockBase(group, w, h, d, mats, withBrassFoot = true) {
  const base = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mats.granite);
  base.position.y = h * 0.5;
  base.castShadow = true;
  base.receiveShadow = true;
  group.add(base);

  // Subtle beveled top cap
  const capH = h * 0.08;
  const cap = new THREE.Mesh(new THREE.BoxGeometry(w * 0.96, capH, d * 0.96), mats.granite);
  cap.position.y = h + capH * 0.5;
  group.add(cap);

  addSignaturePlaque(group, h * 0.5, d * 0.505, w * 0.38, mats.gold);

  let topY = h + capH;
  if (withBrassFoot) {
    const footH = Math.max(h * 0.24, 0.008);
    const footR = Math.min(w, d) * 0.2;
    const foot = new THREE.Mesh(
      new THREE.CylinderGeometry(footR * 0.75, footR * 1.12, footH, 16),
      mats.gold
    );
    foot.position.y = topY + footH * 0.5;
    group.add(foot);
    topY += footH;
  }
  return topY;
}

/**
 * Scale and ground a procedural sculpture group so its bounding box matches
 * the exact catalog dimensions (in meters: width = X, height = Y, length = Z)
 * with its lowest vertex resting flush at y = 0.
 */
export function fitGroupToDimensions(group, dimsCm) {
  const targetH = Math.max((dimsCm?.height || 15) / 100, 0.01);
  const targetW = Math.max((dimsCm?.width || 12) / 100, 0.01);
  const targetL = Math.max((dimsCm?.length || 10) / 100, 0.008);

  group.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(group);
  const size = new THREE.Vector3();
  const center = new THREE.Vector3();
  box.getSize(size);
  box.getCenter(center);

  if (size.x < 1e-5 || size.y < 1e-5 || size.z < 1e-5) return group;

  const sx = targetW / size.x;
  const sy = targetH / size.y;
  const sz = targetL / size.z;

  // Wrap in a normalized container so internal animations (like revolving spheres)
  // keep clean local coordinates while outer world scale is exact!
  const wrapper = new THREE.Group();
  wrapper.userData = { ...group.userData };
  group.position.set(-center.x, -box.min.y, -center.z);

  const scaler = new THREE.Group();
  scaler.scale.set(sx, sy, sz);
  scaler.add(group);
  wrapper.add(scaler);

  wrapper.updateMatrixWorld(true);
  return wrapper;
}

/**
 * Helper to create a 6-pointed Star of David mesh (two interlocked thin triangles).
 */
export function buildStarOfDavid(radius, depth, mat) {
  const grp = new THREE.Group();
  for (let k = 0; k < 2; k++) {
    const shape = new THREE.Shape();
    const rotOffset = k === 0 ? Math.PI / 2 : -Math.PI / 2;
    for (let i = 0; i < 3; i++) {
      const a = rotOffset + (i * Math.PI * 2) / 3;
      const x = Math.cos(a) * radius;
      const y = Math.sin(a) * radius;
      if (i === 0) shape.moveTo(x, y);
      else shape.lineTo(x, y);
    }
    shape.closePath();

    const hole = new THREE.Path();
    const ir = radius * 0.56;
    for (let i = 0; i < 3; i++) {
      const a = rotOffset + (i * Math.PI * 2) / 3;
      const x = Math.cos(a) * ir;
      const y = Math.sin(a) * ir;
      if (i === 0) hole.moveTo(x, y);
      else hole.lineTo(x, y);
    }
    hole.closePath();
    shape.holes.push(hole);

    const geo = new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: false });
    geo.translate(0, 0, -depth * 0.5);
    const m = new THREE.Mesh(geo, mat);
    grp.add(m);
  }
  return grp;
}

/** Temporary legacy city-sphere placeholder for unbuilt Special/Artifact rooms only (deleted once rebuilt). */
export function buildCitySphereGlobe(radius, mats, rand, density = 1.0) {
  const globe = new THREE.Group();
  const core = new THREE.Mesh(
    new THREE.SphereGeometry(radius * 0.9, 20, 16),
    mats.isBronze ? mats.bronzeDark : mats.silverSatin
  );
  core.castShadow = true;
  globe.add(core);
  const dome = new THREE.Mesh(
    new THREE.SphereGeometry(radius * 0.22, 12, 10, 0, Math.PI * 2, 0, Math.PI * 0.6),
    mats.secondary
  );
  dome.position.y = radius * 0.92;
  globe.add(dome);
  return globe;
}
