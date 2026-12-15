/**
 * Authentic Old Jaffa Frank Meisler Boutique Gallery Builder (100% PBR, True Scale 1:1)
 *
 * Modeled directly on the historic Frank Meisler Old Jaffa store (Mazal Aryeh / Kikar Kdumim):
 * - Intimate groin-vaulted whitewashed Mediterranean lime-plaster boutique rooms (3.95 m vault crown)
 * - Exposed honey-ochre rough-hewn Kurkar sandstone storefront archways with carved rosette keystones
 *   looking out onto a sun-dappled Old Jaffa stone alleyway
 * - Warm sand-cream ceramic / Jerusalem-limestone tiled floor (45x45 cm)
 * - Deep recessed mirror-backed arched wall alcoves with floating tempered-glass display shelves
 * - Signature clustered perimeter parade of cream-white classical round columns, tapered square pedestals,
 *   and 3-drawer boutique cabinets topped with polished black granite & veined Carrara marble slabs
 * - Wall-mounted cream floating corbel shelves, central showcase islands, and satin-chrome glass console tables
 * - Wall-mounted satin-chrome gallery track spotlights casting warm overlapping light cones
 * - Full price-range filter integration: hiding models above max price cleanly hides individual stands,
 *   empty shelves/tables/islands, price cards, shadows, raycasting, and floor colliders.
 */

import * as THREE from 'three';
import { formatPrice, formatDims } from './catalog.js?v=20261215-01';
import {
  getPhotoPBRTextures,
  areArchPbrTexturesLoaded,
  getCreamLacquerTextures,
  getBrushedChromeTextures,
  getJaffaAlleyBackdropTexture,
  getHangingGallerySignTexture,
  createAtelierFrameTexture,
  getHonedBasaltTextures,
  getBrushedBrassTextures,
  getPatinatedBronzeTextures,
  getTextureAnisotropy,
} from './pbr-textures.js?v=20261215-01';
import { applyParallaxOcclusionMapping } from './pom-shader.js?v=20261215-01';

export { areArchPbrTexturesLoaded };

export const CEILING_H = 3.95;
export const MEZZ_Y = 2.48; // Elevated boutique vault overlook height
export const WALL_THICK = 0.22; // Shared Old Jaffa stone masonry wall thickness between adjoining rooms
const WALL_SPRING_H = 2.62;
const DOOR_W = 1.24;
const DOOR_H = 2.20;
const DOOR_SPRING_Y = DOOR_H - DOOR_W * 0.5;

// Shared photorealistic 1024px/512px WebP + calibrated PBR boutique materials (compiled ONCE, shared cleanly across all 18 rooms!)
let ARCH_MATS = null;
function getArchMaterials(assetVersion = '', onTextureReady = null) {
  if (ARCH_MATS) {
    if (onTextureReady && !areArchPbrTexturesLoaded()) {
      getPhotoPBRTextures('jaffa_plaster', assetVersion, { onLoaded: onTextureReady });
    }
    return ARCH_MATS;
  }

  const plaster = getPhotoPBRTextures('jaffa_plaster', assetVersion, { onLoaded: onTextureReady });
  const floorTile = getPhotoPBRTextures('jaffa_floor_tile', assetVersion, { onLoaded: onTextureReady });
  const kurkar = getPhotoPBRTextures('jaffa_kurkar', assetVersion, { onLoaded: onTextureReady });
  const carrara = getPhotoPBRTextures('carrara_marble', assetVersion, { onLoaded: onTextureReady });
  const granite = getPhotoPBRTextures('nero_granite', assetVersion, { onLoaded: onTextureReady });
  const rosette = getPhotoPBRTextures('jaffa_rosette', assetVersion, { clamp: true, onLoaded: onTextureReady });

  const cream = getCreamLacquerTextures(1.2, 1.4);
  const chrome = getBrushedChromeTextures(2.0, 2.0);
  const brass = getBrushedBrassTextures(2.0, 2.0);
  const bronze = getPatinatedBronzeTextures(1.8, 1.8);
  const basalt = getHonedBasaltTextures(1.2, 1.2);

  ARCH_MATS = {
    // 1. Hand-Troweled Old Jaffa Whitewashed Lime Plaster (1024px photographic PBR + velvety lime sheen!)
    jaffaPlaster: new THREE.MeshPhysicalMaterial({
      map: plaster.map,
      normalMap: plaster.normalMap,
      normalScale: new THREE.Vector2(0.92, 0.92),
      roughnessMap: plaster.ormMap,
      aoMap: plaster.ormMap,
      aoMapIntensity: 0.78,
      color: 0xfaf7f2,
      metalness: 0.0,
      roughness: 1.0,
      sheen: 0.22,
      sheenRoughness: 0.86,
      sheenColor: new THREE.Color(0xfff8ec),
      envMapIntensity: 0.44,
      side: THREE.FrontSide,
    }),
    // Same photographic lime plaster with vertex-color corner/cove ambient occlusion for the groin-vaulted ceiling!
    jaffaPlasterVault: new THREE.MeshPhysicalMaterial({
      map: plaster.map,
      normalMap: plaster.normalMap,
      normalScale: new THREE.Vector2(0.92, 0.92),
      roughnessMap: plaster.ormMap,
      aoMap: plaster.ormMap,
      aoMapIntensity: 0.80,
      color: 0xfaf7f2,
      metalness: 0.0,
      roughness: 1.0,
      sheen: 0.22,
      sheenRoughness: 0.86,
      sheenColor: new THREE.Color(0xfff8ec),
      envMapIntensity: 0.44,
      vertexColors: true,
      side: THREE.FrontSide,
    }),
    // Monolithic recessed arch soffits, cheeks & vault ribs matching the photographic whitewashed lime plaster
    creamTrim: new THREE.MeshStandardMaterial({
      map: plaster.map,
      normalMap: plaster.normalMap,
      normalScale: new THREE.Vector2(0.82, 0.82),
      roughnessMap: plaster.ormMap,
      aoMap: plaster.ormMap,
      aoMapIntensity: 0.76,
      color: 0xf5f1e8,
      metalness: 0.0,
      roughness: 1.0,
      envMapIntensity: 0.40,
    }),
    // 2. Honed/Satin-Glazed Cream Travertine-Ceramic Floor Tiles (1024px 2x2 photographic PBR + glossy tile / dead-matte grout!)
    floorTile: new THREE.MeshPhysicalMaterial({
      map: floorTile.map,
      normalMap: floorTile.normalMap,
      normalScale: new THREE.Vector2(1.22, 1.22),
      roughnessMap: floorTile.ormMap,
      aoMap: floorTile.ormMap,
      aoMapIntensity: 0.96,
      color: 0xf7eee0,
      metalness: 0.0,
      roughness: 1.0,
      ior: 1.54,
      clearcoat: 0.58,
      clearcoatRoughness: 0.95,
      clearcoatRoughnessMap: floorTile.ormMap, // G=0.21 on glazed tile face (satin sheen), G=0.93 in cement grout (dead matte!)
      envMapIntensity: 0.54,
    }),
    // 3. Satin-Lacquered Warm-White Classical Boutique Columns & Drawer Counters (ref1.jpg & ref2.jpg!)
    creamLacquer: new THREE.MeshPhysicalMaterial({
      map: cream.map,
      normalMap: cream.normalMap,
      normalScale: new THREE.Vector2(0.26, 0.26),
      roughnessMap: cream.roughnessMap,
      aoMap: cream.aoMap,
      aoMapIntensity: 0.62,
      color: 0xf5f1e9,
      metalness: 0.0,
      roughness: 0.92, // cream.roughnessMap sits in 0.28..0.40 -> authentic satin gallery lacquer!
      ior: 1.48,
      clearcoat: 0.52,
      clearcoatRoughness: 0.16,
      envMapIntensity: 0.52,
    }),
    // Slightly warmer satin-lacquered moldings, column bases, cabinet kicks & baseboards
    creamMolding: new THREE.MeshPhysicalMaterial({
      map: cream.map,
      normalMap: cream.normalMap,
      normalScale: new THREE.Vector2(0.24, 0.24),
      roughnessMap: cream.roughnessMap,
      aoMap: cream.aoMap,
      aoMapIntensity: 0.66,
      color: 0xede7dc,
      metalness: 0.0,
      roughness: 0.96,
      ior: 1.48,
      clearcoat: 0.36,
      clearcoatRoughness: 0.22,
      envMapIntensity: 0.44,
    }),
    // 4. Mirror-Polished Italian Bianco Carrara Marble Slabs (1024px photographic PBR + physical clearcoat!)
    carraraTop: new THREE.MeshPhysicalMaterial({
      map: carrara.map,
      normalMap: carrara.normalMap,
      normalScale: new THREE.Vector2(0.48, 0.48),
      roughnessMap: carrara.ormMap,
      aoMap: carrara.ormMap,
      aoMapIntensity: 0.62,
      color: 0xfbfaf7,
      metalness: 0.0,
      roughness: 1.0,
      ior: 1.56,
      clearcoat: 0.92,
      clearcoatRoughness: 0.85,
      clearcoatRoughnessMap: carrara.ormMap,
      envMapIntensity: 0.62,
    }),
    // 5. Mirror-Polished Nero Assoluto Black Granite Slabs (deep jet-black igneous granite + crisp specular sheen!)
    blackGraniteTop: new THREE.MeshPhysicalMaterial({
      map: granite.map,
      normalMap: granite.normalMap,
      normalScale: new THREE.Vector2(0.45, 0.45),
      roughnessMap: granite.ormMap,
      aoMap: granite.ormMap,
      aoMapIntensity: 0.72,
      color: 0x3a3e46,
      metalness: 0.04,
      roughness: 0.88,
      ior: 1.50,
      clearcoat: 0.78,
      clearcoatRoughness: 0.05,
      envMapIntensity: 0.34,
    }),
    // 6. Exposed Honey-Ochre Old Jaffa Fossiliferous Kurkar Sandstone (1024px photographic PBR + deep pore AO!)
    kurkarStone: new THREE.MeshStandardMaterial({
      map: kurkar.map,
      normalMap: kurkar.normalMap,
      normalScale: new THREE.Vector2(1.55, 1.55),
      roughnessMap: kurkar.ormMap,
      aoMap: kurkar.ormMap,
      aoMapIntensity: 0.96,
      color: 0xffffff,
      metalness: 0.0,
      roughness: 1.0,
      envMapIntensity: 0.36,
    }),
    kurkarAlleyWall: new THREE.MeshStandardMaterial({
      map: kurkar.map,
      normalMap: kurkar.normalMap,
      normalScale: new THREE.Vector2(1.40, 1.40),
      roughnessMap: kurkar.ormMap,
      aoMap: kurkar.ormMap,
      aoMapIntensity: 0.90,
      color: 0xf4e8d2,
      emissive: new THREE.Color(0x9a845e),
      emissiveMap: kurkar.map,
      emissiveIntensity: 0.50,
      metalness: 0.0,
      roughness: 1.0,
      envMapIntensity: 0.30,
    }),
    // 7. Carved Old Jaffa 8-Pointed Geometric Star Limestone Keystone Medallion (ref2.jpg!)
    jaffaRosette: new THREE.MeshStandardMaterial({
      map: rosette.map,
      normalMap: rosette.normalMap,
      normalScale: new THREE.Vector2(1.65, 1.65),
      roughnessMap: rosette.ormMap,
      aoMap: rosette.ormMap,
      aoMapIntensity: 0.92,
      color: 0xffffff,
      metalness: 0.0,
      roughness: 1.0,
      envMapIntensity: 0.38,
    }),
    brushedChrome: new THREE.MeshStandardMaterial({
      map: chrome.map,
      normalMap: chrome.normalMap,
      normalScale: new THREE.Vector2(0.38, 0.38),
      roughnessMap: chrome.roughnessMap,
      aoMap: chrome.aoMap,
      aoMapIntensity: 0.50,
      color: 0xd0d6dd,
      metalness: 0.94,
      roughness: 0.92,
      envMapIntensity: 1.25,
    }),
    brushedBrass: new THREE.MeshStandardMaterial({
      map: brass.map,
      normalMap: brass.normalMap,
      normalScale: new THREE.Vector2(0.45, 0.45),
      roughnessMap: brass.roughnessMap,
      aoMap: brass.aoMap,
      aoMapIntensity: 0.55,
      metalness: 0.94,
      roughness: 0.90,
      envMapIntensity: 1.42,
    }),
    patinatedBronze: new THREE.MeshStandardMaterial({
      map: bronze.map,
      normalMap: bronze.normalMap,
      normalScale: new THREE.Vector2(0.65, 0.65),
      roughnessMap: bronze.roughnessMap,
      aoMap: bronze.aoMap,
      aoMapIntensity: 0.72,
      metalness: 0.82,
      roughness: 0.92,
      envMapIntensity: 1.05,
    }),
    honedBasalt: new THREE.MeshStandardMaterial({
      map: basalt.map,
      normalMap: basalt.normalMap,
      normalScale: new THREE.Vector2(0.48, 0.48),
      roughnessMap: basalt.roughnessMap,
      aoMap: basalt.aoMap,
      aoMapIntensity: 0.65,
      metalness: 0.08,
      roughness: 1.0,
      envMapIntensity: 0.88,
    }),
    // High-reflectance curved chrome glass for the corner convex boutique mirror (NO POM!)
    alcoveMirror: new THREE.MeshPhysicalMaterial({
      color: 0xd8e0dc,
      metalness: 0.96,
      roughness: 0.04,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      reflectivity: 1.0,
      envMapIntensity: 1.30,
    }),
    // Clear tempered glass display shelves & console tabletops (NO POM!)
    shelfGlass: new THREE.MeshPhysicalMaterial({
      color: 0xd2efe8,
      metalness: 0.02,
      roughness: 0.03,
      transparent: true,
      opacity: 0.30,
      depthWrite: false,
      ior: 1.52,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      reflectivity: 0.96,
      envMapIntensity: 1.65,
    }),
    // Clear storefront window pane (NO POM! Subtle realistic glass sheen over exterior vista)
    windowGlass: new THREE.MeshPhysicalMaterial({
      color: 0xeaf4f2,
      metalness: 0.02,
      roughness: 0.04,
      transparent: true,
      opacity: 0.11,
      depthWrite: false,
      ior: 1.50,
      clearcoat: 1.0,
      clearcoatRoughness: 0.025,
      envMapIntensity: 1.25,
    }),
    // Warm halogen gallery bulb core
    bulbEmitter: new THREE.MeshStandardMaterial({
      color: 0x302416,
      emissive: new THREE.Color(0xffe7b8),
      emissiveIntensity: 3.6,
      metalness: 0.1,
      roughness: 0.22,
      envMapIntensity: 0.5,
    }),
    // Oil-rubbed dark architectural bronze storefront window mullion frames (ref2.jpg!)
    windowFrame: new THREE.MeshPhysicalMaterial({
      map: bronze.map,
      normalMap: bronze.normalMap,
      normalScale: new THREE.Vector2(0.42, 0.42),
      roughnessMap: bronze.roughnessMap,
      aoMap: bronze.aoMap,
      aoMapIntensity: 0.55,
      color: 0x221b15,
      metalness: 0.82,
      roughness: 0.42,
      clearcoat: 0.22,
      clearcoatRoughness: 0.24,
      envMapIntensity: 1.05,
    }),
    // Alley exterior sunlit diorama (PBR Matte stone facade outside storefront windows)
    alleyBackdrop: new THREE.MeshStandardMaterial({
      map: getJaffaAlleyBackdropTexture(),
      roughness: 0.92,
      metalness: 0.0,
      emissive: new THREE.Color(0xfff4dc),
      emissiveMap: getJaffaAlleyBackdropTexture(),
      emissiveIntensity: 0.55,
      envMapIntensity: 0.35,
    }),
    drawerSeam: new THREE.MeshStandardMaterial({
      color: 0x8d8476,
      metalness: 0.04,
      roughness: 0.82,
      envMapIntensity: 0.35,
    }),
    hangingSign: new THREE.MeshStandardMaterial({
      map: getHangingGallerySignTexture(),
      emissive: new THREE.Color(0xfff5e0),
      emissiveMap: getHangingGallerySignTexture(),
      emissiveIntensity: 0.35,
      roughness: 0.32,
      metalness: 0.05,
      envMapIntensity: 0.7,
    }),
    wroughtIron: new THREE.MeshStandardMaterial({
      normalMap: bronze.normalMap,
      normalScale: new THREE.Vector2(0.45, 0.45),
      roughnessMap: bronze.roughnessMap,
      color: 0x1b1d20,
      metalness: 0.86,
      roughness: 0.46,
      envMapIntensity: 0.95,
    }),
    alleyGateGreen: new THREE.MeshStandardMaterial({
      normalMap: bronze.normalMap,
      normalScale: new THREE.Vector2(0.35, 0.35),
      color: 0x3b6e58,
      metalness: 0.62,
      roughness: 0.46,
      envMapIntensity: 0.85,
    }),
    climberBronze: new THREE.MeshStandardMaterial({
      map: bronze.map,
      normalMap: bronze.normalMap,
      normalScale: new THREE.Vector2(0.65, 0.65),
      roughnessMap: bronze.roughnessMap,
      aoMap: bronze.aoMap,
      aoMapIntensity: 0.65,
      color: 0x261d14,
      metalness: 0.80,
      roughness: 0.42,
      envMapIntensity: 0.48,
    }),
    globeLamp: new THREE.MeshStandardMaterial({
      color: 0xfff8e8,
      emissive: new THREE.Color(0xffe7b8),
      emissiveIntensity: 1.35,
      roughness: 0.22,
      metalness: 0.02,
      envMapIntensity: 0.9,
    }),
    medSky: new THREE.MeshStandardMaterial({
      color: 0x92c4e8,
      emissive: new THREE.Color(0x88bde6),
      emissiveIntensity: 0.78,
      roughness: 1.0,
      metalness: 0.0,
      envMapIntensity: 0.2,
    }),
  };

  return ARCH_MATS;
}

function makeTiledPBRMat(texSet, opts, ownedTextures, ownedMaterials) {
  for (const k of ['map', 'normalMap', 'roughnessMap', 'aoMap', 'heightMap']) {
    if (texSet[k]) ownedTextures.push(texSet[k]);
  }
  const Ctor = opts.physical ? THREE.MeshPhysicalMaterial : THREE.MeshStandardMaterial;
  const params = {
    map: texSet.map,
    normalMap: texSet.normalMap,
    normalScale: new THREE.Vector2(opts.normalScale ?? 0.85, opts.normalScale ?? 0.85),
    roughnessMap: texSet.roughnessMap,
    aoMap: texSet.aoMap,
    aoMapIntensity: opts.aoMapIntensity ?? 0.8,
    metalness: opts.metalness ?? 0.02,
    roughness: opts.roughness ?? 1.0,
    envMapIntensity: opts.envMapIntensity ?? 0.7,
    side: opts.side ?? THREE.FrontSide,
  };
  if (opts.color !== undefined) params.color = opts.color;
  if (opts.physical) {
    params.clearcoat = opts.clearcoat ?? 0.25;
    params.clearcoatRoughness = opts.clearcoatRoughness ?? 0.22;
    params.reflectivity = opts.reflectivity ?? 0.75;
  }
  const mat = new Ctor(params);
  if (opts.pom && texSet.heightMap) {
    applyParallaxOcclusionMapping(mat, {
      heightMap: texSet.heightMap,
      source: 'heightMap',
      ...opts.pom,
    });
  }
  ownedMaterials.push(mat);
  return mat;
}

/** Boutique brushed-obsidian & gold room plaque (mounted cleanly above the passage door). */
function makeWallSignTexture(title, subtitle) {
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');

  const grad = ctx.createLinearGradient(0, 0, 1024, 256);
  grad.addColorStop(0, '#18171a');
  grad.addColorStop(0.5, '#111114');
  grad.addColorStop(1, '#1b191c');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 1024, 256);

  ctx.strokeStyle = '#c5a664';
  ctx.lineWidth = 4;
  ctx.strokeRect(14, 14, 996, 228);
  ctx.strokeStyle = 'rgba(197, 166, 100, 0.45)';
  ctx.lineWidth = 1.5;
  ctx.strokeRect(24, 24, 976, 208);

  ctx.fillStyle = '#ffffff';
  ctx.font = '400 68px Oranienbaum, Georgia, serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(title.toUpperCase().split('').join(' '), 512, 104, 930);

  ctx.fillStyle = '#ae8a3c';
  ctx.fillRect(422, 150, 180, 2);

  ctx.fillStyle = '#c5a664';
  ctx.font = '300 24px Lato, sans-serif';
  ctx.fillText((subtitle || 'OLD JAFFA BOUTIQUE').toUpperCase(), 512, 192);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = getTextureAnisotropy();
  return tex;
}

/** Crisp 1.5x supersampled (768x240) boutique counter/shelf price card (deduplicated per SKU). */
function makePlinthLabelTexture(product) {
  const canvas = document.createElement('canvas');
  canvas.width = 768;
  canvas.height = 240;
  const ctx = canvas.getContext('2d');
  ctx.scale(1.5, 1.5);

  ctx.fillStyle = '#131317';
  ctx.fillRect(0, 0, 512, 160);
  ctx.strokeStyle = '#c5a664';
  ctx.lineWidth = 3.5;
  ctx.strokeRect(6, 6, 500, 148);

  const title = (product.name || '').toUpperCase();
  const shortTitle = title.length > 34 ? `${title.slice(0, 32)}…` : title;
  ctx.fillStyle = '#ffffff';
  ctx.font = '400 24px Oranienbaum, Georgia, serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(shortTitle, 256, 50, 464);

  ctx.fillStyle = '#dfc68a';
  ctx.font = '700 22px Lato, sans-serif';
  ctx.fillText(formatPrice(product.price_usd), 256, 94, 464);

  ctx.fillStyle = '#b4ada2';
  ctx.font = '300 16px Lato, sans-serif';
  ctx.fillText(formatDims(product.dimensions_cm), 256, 129, 464);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = getTextureAnisotropy();
  return tex;
}

// Room-scoped plaque material cache for zero-wait room entry (pre-baked during idle time,
// and strictly disposed whenever a room is no longer active or portal-adjacent!)
const _roomLabelCaches = new Map(); // roomId -> Map<key, { mat, tex }>
let _labelPrewarmEpoch = 0;

function labelCacheKey(product) {
  return `${product.name || ''}|${product.price_usd || ''}|${formatDims(product.dimensions_cm)}`;
}

function getOrCreateRoomLabelMaterial(roomId, product) {
  let roomMap = _roomLabelCaches.get(roomId);
  if (!roomMap) {
    roomMap = new Map();
    _roomLabelCaches.set(roomId, roomMap);
  }
  const key = labelCacheKey(product);
  let rec = roomMap.get(key);
  if (!rec) {
    const tex = makePlinthLabelTexture(product);
    const granNrm = ARCH_MATS?.blackGraniteTop?.normalMap || null;
    const granOrm = ARCH_MATS?.blackGraniteTop?.roughnessMap || null;
    const mat = new THREE.MeshPhysicalMaterial({
      map: tex,
      normalMap: granNrm,
      normalScale: new THREE.Vector2(0.16, 0.16),
      roughnessMap: granOrm,
      roughness: granOrm ? 1.0 : 0.28,
      metalness: 0.24,
      clearcoat: 0.36,
      clearcoatRoughness: 0.18,
      envMapIntensity: 0.58,
    });
    rec = { mat, tex };
    roomMap.set(key, rec);
  }
  return rec.mat;
}

/**
 * Pre-bake boutique plaque CanvasTextures for an adjacent room in small idle slices
 * so entering that room spends ~0 ms rasterizing plaques!
 */
export function prewarmRoomLabelMaterials(roomId, products) {
  if (!roomId || !products?.length) return Promise.resolve(0);
  const myEpoch = _labelPrewarmEpoch;
  const unique = [];
  const seen = new Set();
  for (const p of products) {
    const k = labelCacheKey(p);
    if (seen.has(k)) continue;
    seen.add(k);
    unique.push(p);
  }
  return new Promise((resolve) => {
    let idx = 0;
    const step = () => {
      if (myEpoch !== _labelPrewarmEpoch) {
        resolve(idx);
        return;
      }
      const end = Math.min(idx + 5, unique.length);
      for (; idx < end; idx++) {
        getOrCreateRoomLabelMaterial(roomId, unique[idx]);
      }
      if (idx >= unique.length) {
        resolve(idx);
      } else if (typeof requestIdleCallback === 'function') {
        requestIdleCallback(step, { timeout: 60 });
      } else {
        setTimeout(step, 8);
      }
    };
    if (typeof requestIdleCallback === 'function') {
      requestIdleCallback(step, { timeout: 60 });
    } else {
      setTimeout(step, 8);
    }
  });
}

/**
 * Immediately dispose plaque textures & materials for EVERY room not in `allowedRoomIds`.
 */
export function disposeLabelMaterialsExcept(allowedRoomIds) {
  _labelPrewarmEpoch++;
  const allowed = allowedRoomIds instanceof Set ? allowedRoomIds : new Set(allowedRoomIds || []);
  for (const [rid, roomMap] of Array.from(_roomLabelCaches.entries())) {
    if (allowed.has(rid)) continue;
    for (const rec of roomMap.values()) {
      try { rec.tex.dispose(); } catch (_) {}
      try { rec.mat.dispose(); } catch (_) {}
    }
    roomMap.clear();
    _roomLabelCaches.delete(rid);
  }
}

// Cached feathered warm Mediterranean daylight-spill decal material projected onto the floor inside each West arch
let _daylightSpillMat = null;
function getWindowDaylightSpillMaterial() {
  if (_daylightSpillMat) return _daylightSpillMat;
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext('2d');
  // Soft trapezoid/arched warm sunlight wash fading smoothly from window base into the cream floor tiles
  const g = ctx.createRadialGradient(128, 38, 14, 128, 120, 128);
  g.addColorStop(0.0, 'rgba(255, 243, 214, 0.72)');
  g.addColorStop(0.42, 'rgba(255, 232, 186, 0.36)');
  g.addColorStop(0.78, 'rgba(255, 224, 170, 0.10)');
  g.addColorStop(1.0, 'rgba(255, 220, 165, 0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 256, 256);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  _daylightSpillMat = new THREE.MeshStandardMaterial({
    color: 0xfff3d8,
    map: tex,
    emissive: new THREE.Color(0xffe4b0),
    emissiveMap: tex,
    emissiveIntensity: 0.28,
    transparent: true,
    opacity: 0.24,
    depthWrite: false,
    roughness: 0.92,
    metalness: 0.0,
    envMapIntensity: 0.1,
  });
  return _daylightSpillMat;
}

/** Build a true radial trapezoidal stone voussoir block with crisp mortar separation & unique per-stone triplanar Kurkar UVs! */
function buildTaperedVoussoirGeometry(rInner, rOuter, ang0, ang1, depth, uvSeed = 0) {
  const shape = new THREE.Shape();
  shape.moveTo(Math.cos(ang0) * rInner, Math.sin(ang0) * rInner);
  shape.lineTo(Math.cos(ang0) * rOuter, Math.sin(ang0) * rOuter);
  shape.lineTo(Math.cos(ang1) * rOuter, Math.sin(ang1) * rOuter);
  shape.lineTo(Math.cos(ang1) * rInner, Math.sin(ang1) * rInner);
  shape.closePath();
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: false,
  });
  geo.computeVertexNormals();
  const pos = geo.attributes.position;
  const norm = geo.attributes.normal;
  const uv = geo.attributes.uv;
  const uOff = ((uvSeed * 0.37) % 1);
  const vOff = ((uvSeed * 0.61) % 1);
  const uvScale = 1.25;
  if (pos && norm && uv) {
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const y = pos.getY(i);
      const z = pos.getZ(i);
      const nx = Math.abs(norm.getX(i));
      const ny = Math.abs(norm.getY(i));
      const nz = Math.abs(norm.getZ(i));
      if (nz >= nx && nz >= ny) {
        uv.setXY(i, x * uvScale + uOff, y * uvScale + vOff);
      } else if (nx >= ny) {
        uv.setXY(i, z * uvScale + uOff, y * uvScale + vOff);
      } else {
        uv.setXY(i, x * uvScale + uOff, z * uvScale + vOff);
      }
    }
    uv.needsUpdate = true;
  }
  return geo;
}

/**
 * Build an unobstructed OPEN Old Jaffa Sandstone-Framed Boutique Archway Portal
 * leading visually into a portal-culled adjoining boutique room!
 */
function buildBoutiquePortalArchway(mats, roomTitle, roomSubtitle, ownedTextures, ownedMaterials) {
  const grp = new THREE.Group();
  grp.name = 'boutique-portal-archway';

  const r = DOOR_W * 0.5;
  const springY = DOOR_SPRING_Y; // Exact semicircular stone passage arch matching perforated plaster opening!
  const jambT = 0.14;
  // Exact half of WALL_THICK so adjoining rooms' mirrored sandstone throats meet flush at the stone mid-plane with ZERO overlap or gap!
  const jambD = WALL_THICK * 0.5 - 0.002;

  // Exposed Kurkar sandstone jamb blocks flanking the open passage (proud of wall face z = +0.003..+0.101)
  const nCourses = 5;
  const cH = springY / nCourses;
  for (const dir of [-1, 1]) {
    for (let c = 0; c < nCourses; c++) {
      const bw = c % 2 === 0 ? jambT + 0.04 : jambT;
      const blk = new THREE.Mesh(new THREE.BoxGeometry(bw, cH - 0.012, 0.098), mats.kurkarStone);
      blk.position.set(dir * (r + 0.003 + bw * 0.5), (c + 0.5) * cH, 0.052);
      blk.receiveShadow = true;
      grp.add(blk);
    }
  }
  // True radial tapered sandstone arch voussoirs (crisp mortar gaps, zero stone-to-stone or soffit Z-fighting!)
  const nV = 9;
  const doorGapAng = 0.012;
  for (let k = 0; k < nV; k++) {
    const ang0 = (Math.PI * k) / nV + doorGapAng;
    const ang1 = (Math.PI * (k + 1)) / nV - doorGapAng;
    const isKey = k === Math.floor(nV / 2);
    const rOut = r + jambT + (isKey ? 0.028 : 0.012);
    const vDepth = isKey ? 0.106 : (k % 2 === 0 ? 0.096 : 0.088);
    const vMesh = new THREE.Mesh(
      buildTaperedVoussoirGeometry(r + 0.004, rOut, ang0, ang1, vDepth, k + 21),
      mats.kurkarStone
    );
    vMesh.position.set(0, springY, 0.004);
    vMesh.receiveShadow = true;
    grp.add(vMesh);
  }
  // Solid sandstone curved inner soffit lining the doorway arch thickness (strictly behind wall face z = -0.002..-jambD)
  const archSoffit = buildArchSoffitMesh(r, springY, jambD, mats.kurkarStone, 32);
  archSoffit.position.z = -0.002;
  grp.add(archSoffit);
  // Inner sandstone jamb reveal liners matching soffit depth
  for (const dir of [-1, 1]) {
    const reveal = new THREE.Mesh(new THREE.BoxGeometry(0.024, springY, jambD), mats.kurkarStone);
    reveal.position.set(dir * (r + 0.012), springY * 0.5, -0.002 - jambD * 0.5);
    grp.add(reveal);
  }
  // Flush Carrara marble half-threshold sill (meets adjoining room's mirrored half-sill with a crisp 2 mm masonry joint at mid-wall!)
  const sillDepth = WALL_THICK * 0.5 + 0.03;
  const sill = new THREE.Mesh(new THREE.BoxGeometry(DOOR_W + 0.18, 0.012, sillDepth), mats.carraraTop);
  sill.position.set(0, 0.006, 0.031 - sillDepth * 0.5);
  sill.receiveShadow = true;
  grp.add(sill);

  // Boutique PBR black-and-gold room nameplate with real 3D brushed-brass metallic bezel (clear of track rail at y = 2.63!)
  const signTex = makeWallSignTexture(roomTitle, roomSubtitle);
  const signMat = new THREE.MeshPhysicalMaterial({
    map: signTex,
    normalMap: mats.blackGraniteTop.normalMap,
    normalScale: new THREE.Vector2(0.18, 0.18),
    roughnessMap: mats.blackGraniteTop.roughnessMap,
    roughness: 1.0,
    metalness: 0.26,
    clearcoat: 0.40,
    clearcoatRoughness: 0.16,
    envMapIntensity: 0.62,
  });
  ownedTextures.push(signTex);
  ownedMaterials.push(signMat);
  const signBezel = new THREE.Mesh(new THREE.BoxGeometry(1.396, 0.276, 0.022), mats.brushedBrass);
  signBezel.position.set(0, DOOR_H + 0.24, 0.086);
  grp.add(signBezel);
  const sign = new THREE.Mesh(new THREE.BoxGeometry(1.36, 0.24, 0.032), signMat);
  sign.position.set(0, DOOR_H + 0.24, 0.095);
  grp.add(sign);

  return grp;
}

/**
 * Lightweight sunlit lime-plaster vestibule cap shown ONLY behind an unmounted 2-hop doorway
 * (automatically hidden whenever the real adjoining gallery room is mounted behind that archway!).
 * Uses 0 extra textures — purely reuses shared ARCH_MATS floorTile & jaffaPlaster so far 2-hop
 * sightlines never expose dark background void.
 */
function buildFarArchwayVestibuleCap(mats, floorMat, plasterMat) {
  const grp = new THREE.Group();
  grp.name = 'far-archway-vestibule-cap';

  const pw = 2.4;
  const pd = 1.8;
  const ph = WALL_SPRING_H + 0.35;
  const zOff = -WALL_THICK * 0.5;

  const scalePlaneUvs = (geo, sx, sy) => {
    const u = geo.attributes.uv;
    for (let i = 0; i < u.count; i++) u.setXY(i, u.getX(i) * sx, u.getY(i) * sy);
    u.needsUpdate = true;
    return geo;
  };

  const fl = new THREE.Mesh(scalePlaneUvs(new THREE.PlaneGeometry(pw, pd), pw / 1.24, pd / 1.24), floorMat);
  fl.rotation.x = -Math.PI / 2;
  fl.position.set(0, 0.001, zOff - pd * 0.5);
  grp.add(fl);

  const backWall = new THREE.Mesh(scalePlaneUvs(new THREE.PlaneGeometry(pw, ph), pw / 1.65, ph / 1.65), plasterMat);
  backWall.position.set(0, ph * 0.5, zOff - pd);
  grp.add(backWall);

  const leftWall = new THREE.Mesh(scalePlaneUvs(new THREE.PlaneGeometry(pd, ph), pd / 1.65, ph / 1.65), plasterMat);
  leftWall.rotation.y = Math.PI / 2;
  leftWall.position.set(-pw * 0.5, ph * 0.5, zOff - pd * 0.5);
  grp.add(leftWall);

  const rightWall = new THREE.Mesh(scalePlaneUvs(new THREE.PlaneGeometry(pd, ph), pd / 1.65, ph / 1.65), plasterMat);
  rightWall.rotation.y = -Math.PI / 2;
  rightWall.position.set(pw * 0.5, ph * 0.5, zOff - pd * 0.5);
  grp.add(rightWall);

  const ceil = buildArchSoffitMesh(pw * 0.5, WALL_SPRING_H - 0.12, pd, plasterMat, 12);
  ceil.position.z = zOff;
  grp.add(ceil);

  return grp;
}

// Shared module-level PBR materials for the 3 photorealistic Old Jaffa outside window views (zero per-room VRAM leak!)
const WINDOW_VISTA_URLS = [
  'assets/textures/jaffa_view_alley.webp',     // 0: Simtat Mazal Arie hanging sign, green gate & bronze climbers
  'assets/textures/jaffa_view_courtyard.webp', // 1: Sunlit Old Jaffa artists' lane, stone bridge & bougainvillea
  'assets/textures/jaffa_view_sea.webp',       // 2: Stepped Old Jaffa stone alley opening to Mediterranean Sea
];
const SEA_VIEW_ROOMS = new Set(['animals-marine', 'animals-birds', 'gulf', 'modern', 'color', 'special']);
const _windowVistaMatCache = new Map();
const _windowVistaLoadListeners = new Set();

function getWindowVistaMaterial(variantIdx, assetVersion, onLoaded = null) {
  const idx = ((variantIdx % WINDOW_VISTA_URLS.length) + WINDOW_VISTA_URLS.length) % WINDOW_VISTA_URLS.length;
  const cached = _windowVistaMatCache.get(idx);
  if (cached) {
    if (!cached.loaded && onLoaded) _windowVistaLoadListeners.add(onLoaded);
    return cached.mat;
  }
  const url = `${WINDOW_VISTA_URLS[idx]}${assetVersion ? `?v=${assetVersion}` : ''}`;
  const mat = new THREE.MeshStandardMaterial({
    color: 0xfffdf8,
    emissive: new THREE.Color(0xfff9ee),
    emissiveIntensity: 0.92,
    roughness: 0.96,
    metalness: 0.0,
    envMapIntensity: 0.08,
  });
  const entry = { mat, loaded: false };
  _windowVistaMatCache.set(idx, entry);
  if (onLoaded) _windowVistaLoadListeners.add(onLoaded);

  const loader = new THREE.TextureLoader();
  loader.load(url, (tex) => {
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = getTextureAnisotropy();
    tex.wrapS = THREE.ClampToEdgeWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
    tex.needsUpdate = true;
    mat.map = tex;
    mat.emissiveMap = tex;
    mat.needsUpdate = true;
    entry.loaded = true;
    for (const cb of Array.from(_windowVistaLoadListeners)) {
      try { cb(); } catch (_) {}
    }
    _windowVistaLoadListeners.clear();
  });

  return mat;
}

function chooseWindowVistaVariant(roomId, winIndex, totalWindows) {
  if (totalWindows === 1) {
    if (roomId === 'color') return 1;
    return SEA_VIEW_ROOMS.has(roomId) ? 2 : 0;
  }
  if (SEA_VIEW_ROOMS.has(roomId)) {
    return winIndex === 0 ? 2 : 0;
  }
  if (roomId === 'jewellery') {
    return winIndex === 0 ? 0 : 2;
  }
  return winIndex === 0 ? 0 : 1;
}

/**
 * Build a Portal-Culled Multi-Layered 3D Parallax Old Jaffa Exterior Vista outside a West Storefront Arch.
 * Three physical depth planes produce genuine parallax as the visitor walks or turns:
 *   Layer 1 (z = -0.44..-0.76 m): Thick exterior rough-hewn Kurkar sandstone reveal cheeks, overhanging
 *                                  weathered stone drip sill & dark wrought-iron Old Jaffa exterior guard bar.
 *   Layer 2 (z = -0.44..-2.00 m): Sunlit Old Jaffa cobblestone alleyway ground strip outside the wall.
 *   Layer 3 (z = -2.20 m):         Seamless curved 4:3 photorealistic Old Jaffa alleyway / courtyard / sea vista
 *                                  (100% PBR MeshStandardMaterial, zero box seams, calibrated outdoor daylight).
 */
function buildJaffaAlleyExteriorPortal(mats, vistaMat, variantIdx = 0, archW = 1.54, sillY = 0.86, springY = 1.62) {
  const grp = new THREE.Group();
  grp.name = 'portal-jaffa-alley-exterior';

  const r = archW * 0.5;

  // Layer 1 (Near-exterior architectural depth, z = -0.42..-0.74 m):
  // Thick outer Kurkar sandstone jamb cheeks, curved stone exterior arch soffit, overhanging exterior drip sill,
  // and slim black wrought-iron Old Jaffa exterior window guard rod!
  const extD = 0.30;
  const cheekH = springY - sillY;
  for (const dir of [-1, 1]) {
    const extCheek = new THREE.Mesh(new THREE.BoxGeometry(0.12, cheekH + 0.06, extD), mats.kurkarStone);
    extCheek.position.set(dir * (r + 0.055), sillY + cheekH * 0.5, -0.42 - extD * 0.5);
    grp.add(extCheek);
  }
  const extSoffit = buildArchSoffitMesh(r + 0.012, springY, extD, mats.kurkarStone, 20);
  extSoffit.position.z = -0.42;
  grp.add(extSoffit);
  const extDripSill = new THREE.Mesh(new THREE.BoxGeometry(archW + 0.24, 0.065, extD + 0.12), mats.kurkarStone);
  extDripSill.position.set(0, sillY - 0.032, -0.42 - extD * 0.5 - 0.04);
  grp.add(extDripSill);
  // Slim wrought-iron Old Jaffa exterior sill guard rod (real 3D near-field parallax cue just outside the glass!)
  const guardBar = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, archW - 0.06, 8), mats.wroughtIron);
  guardBar.rotation.z = Math.PI / 2;
  guardBar.position.set(0, sillY + 0.085, -0.50);
  grp.add(guardBar);
  for (const gx of [-r + 0.14, r - 0.14]) {
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.007, 0.10, 6), mats.wroughtIron);
    post.position.set(gx, sillY + 0.045, -0.50);
    grp.add(post);
  }

  // Layer 2 (Mid-near exterior ground, z = -0.42..-2.05 m): Sunlit Old Jaffa cobblestone alleyway apron
  const cobbleApron = new THREE.Mesh(new THREE.PlaneGeometry(3.8, 1.75), mats.kurkarAlleyWall);
  cobbleApron.rotation.x = -Math.PI / 2;
  cobbleApron.position.set(0, 0.03, -1.28);
  grp.add(cobbleApron);

  // Layer 3 (Far exterior vista, z = -2.20 m): Curved 4:3 photorealistic Old Jaffa panorama
  // For variant 0 (Mazal Aryeh alley), center the curved arc slightly so the hanging "Frank Meisler GALLERY" sign,
  // globe lantern, green arched iron gate, receding sunlit alley/sky, AND 3 bronze climbers ALL frame cleanly together!
  const isMainAlley = variantIdx === 0;
  const radius = 2.65;
  const centerZ = 0.45;
  const maxTheta = isMainAlley ? 0.68 : 0.82;
  const thetaOffset = isMainAlley ? 0.11 : 0.0;
  const y0 = isMainAlley ? -0.04 : 0.04;
  const y1 = isMainAlley ? 2.68 : 3.30;
  const segs = 28;

  const geo = new THREE.BufferGeometry();
  const pos = [];
  const uv = [];
  const idx = [];
  for (let i = 0; i <= segs; i++) {
    const t = i / segs; // 0 (left -X) -> 1 (right +X)
    const theta = -maxTheta + t * (maxTheta * 2) + thetaOffset;
    const x = Math.sin(theta) * radius;
    const z = centerZ - Math.cos(theta) * radius;
    pos.push(x, y0, z);
    uv.push(t, 0);
    pos.push(x, y1, z);
    uv.push(t, 1);
  }
  for (let i = 0; i < segs; i++) {
    const b0 = i * 2;
    const t0 = b0 + 1;
    const b1 = b0 + 2;
    const t1 = b0 + 3;
    // Inward-facing winding toward +Z (into shop): (b1-b0) x (t0-b0) = (+X) x (+Y) = +Z!
    idx.push(b0, b1, t0, b1, t1, t0);
  }
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx);
  geo.computeVertexNormals();

  const vistaMesh = new THREE.Mesh(geo, vistaMat);
  vistaMesh.name = 'jaffa-exterior-vista';
  grp.add(vistaMesh);

  // Sunlit Old Jaffa Kurkar sandstone side-wing enclosures tucked strictly within each window's own bay
  // (|localX| <= 1.14 m) so oblique angles never glimpse dark void AND neighboring windows never overlap!
  for (const dir of [-1, 1]) {
    const wing = new THREE.Mesh(new THREE.PlaneGeometry(1.75, 3.6), mats.kurkarAlleyWall);
    wing.rotation.y = dir === -1 ? Math.PI * 0.48 : -Math.PI * 0.48;
    wing.position.set(dir * 1.12, 1.75, -1.28);
    grp.add(wing);
  }
  const topSky = new THREE.Mesh(new THREE.PlaneGeometry(2.24, 2.4), mats.medSky);
  topSky.rotation.x = Math.PI / 2;
  topSky.position.set(0, 3.32, -1.45);
  grp.add(topSky);

  return grp;
}

/** Build a mathematically exact top-semicircle arched recess soffit (normals facing inward into the opening). */
function buildArchSoffitMesh(radius, springY, depth, mat, segs = 24) {
  const geo = new THREE.BufferGeometry();
  const pos = [];
  const uv = [];
  const idx = [];
  for (let i = 0; i <= segs; i++) {
    const t = i / segs;
    const ang = Math.PI * t; // 0 (+X) -> PI (-X) across top semicircle (+Y)
    const x = Math.cos(ang) * radius;
    const y = springY + Math.sin(ang) * radius;
    pos.push(x, y, 0);
    uv.push(t, 0);
    pos.push(x, y, -depth);
    uv.push(t, 1);
  }
  for (let i = 0; i < segs; i++) {
    const a = i * 2;
    const b = a + 1;
    const c = a + 2;
    const d = a + 3;
    // Winding (a, c, b) faces inward into the arched opening!
    idx.push(a, c, b, b, c, d);
  }
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  const mesh = new THREE.Mesh(geo, mat);
  mesh.receiveShadow = true;
  return mesh;
}

/**
 * Build an iconic Old Jaffa Honey-Sandstone Arched Storefront Window (ref1.jpg left & ref2.jpg!).
 * Local coordinates: centered at x=0, y=0 (floor), z=0 (wall face, facing +Z into shop).
 * Returns { group, sillY, upperShelfY, upperShelfGroup } so sculptures sit right in the arched window!
 */
function buildSandstoneStorefrontArch(mats, archW = 1.54, sillY = 0.86, springY = 1.62) {
  const grp = new THREE.Group();
  grp.name = 'jaffa-sandstone-storefront-arch';

  const r = archW * 0.5; // 0.77 m arch radius -> crown at 2.39 m!
  const recessD = 0.42;

  // 1. Dark bronze curved storefront window frame & single off-center vertical mullion (zero coplanar/protruding Z-fighting!)
  const frameZ = -recessD + 0.064;
  const archFrameR = r - 0.020; // outer radius r - 0.002 -> cleanly 2mm inside curved plaster soffit (r)!
  const archFrame = new THREE.Mesh(new THREE.TorusGeometry(archFrameR, 0.018, 10, 32, Math.PI), mats.windowFrame);
  archFrame.position.set(0, springY, frameZ);
  grp.add(archFrame);

  // Exact arch chord height at mullionX so mullion terminates cleanly inside archFrame without poking through soffit!
  const mullionX = -0.24;
  const mullionTopY = springY + Math.sqrt(Math.max(0.01, archFrameR * archFrameR - mullionX * mullionX));
  const mullionH = mullionTopY - sillY;
  const midMullion = new THREE.Mesh(new THREE.BoxGeometry(0.038, mullionH, 0.028), mats.windowFrame);
  midMullion.position.set(mullionX, sillY + mullionH * 0.5, frameZ);
  grp.add(midMullion);

  for (const dir of [-1, 1]) {
    const sideFrameH = springY - sillY - 0.002;
    const sideFrame = new THREE.Mesh(new THREE.BoxGeometry(0.036, sideFrameH, 0.030), mats.windowFrame);
    sideFrame.position.set(dir * archFrameR, sillY + sideFrameH * 0.5, frameZ);
    grp.add(sideFrame);
  }

  // Tempered glass window pane (strictly 16mm behind bronze frame so zero Z-fighting!)
  const paneR = r - 0.006;
  const paneShape = new THREE.Shape();
  paneShape.moveTo(-paneR, sillY);
  paneShape.lineTo(paneR, sillY);
  paneShape.lineTo(paneR, springY);
  paneShape.absarc(0, springY, paneR, 0, Math.PI, false);
  paneShape.lineTo(-paneR, sillY);
  const pane = new THREE.Mesh(new THREE.ShapeGeometry(paneShape, 32), mats.windowGlass);
  pane.position.z = -recessD + 0.030;
  grp.add(pane);

  // 3. Whitewashed deep window reveal cheek walls & curved soffit liner (32 segs matching wall cutout, inset 2mm behind z = 0!)
  const cheekH = springY - sillY;
  for (const dir of [-1, 1]) {
    const cheek = new THREE.Mesh(new THREE.BoxGeometry(0.06, cheekH, recessD - 0.002), mats.creamTrim);
    cheek.position.set(dir * (r + 0.03), sillY + cheekH * 0.5, -0.002 - (recessD - 0.002) * 0.5);
    grp.add(cheek);
  }
  const soffit = buildArchSoffitMesh(r, springY, recessD - 0.002, mats.creamTrim, 32);
  soffit.position.z = -0.002;
  grp.add(soffit);

  // 4. Exposed Honey-Ochre Kurkar Sandstone Tapered Voussoir Arch Blocks & Side Quoins (zero stone-to-stone or wall Z-fighting!)
  const stoneThick = 0.17;
  const nVoussoirs = 13;
  const gapAng = 0.010;
  let keystoneFrontZ = 0.128;
  for (let k = 0; k < nVoussoirs; k++) {
    const ang0 = (Math.PI * k) / nVoussoirs + gapAng;
    const ang1 = (Math.PI * (k + 1)) / nVoussoirs - gapAng;
    const isKeystone = k === Math.floor(nVoussoirs / 2);
    const rOut = r + stoneThick + (isKeystone ? 0.028 : 0);
    const vDepth = isKeystone ? 0.118 : (k % 2 === 0 ? 0.098 : 0.090);
    if (isKeystone) keystoneFrontZ = 0.004 + vDepth;
    const vMesh = new THREE.Mesh(
      buildTaperedVoussoirGeometry(r + 0.002, rOut, ang0, ang1, vDepth, k + 5),
      mats.kurkarStone
    );
    vMesh.position.set(0, springY, 0.004);
    vMesh.castShadow = true;
    vMesh.receiveShadow = true;
    grp.add(vMesh);
  }

  // Carved Old Jaffa 8-Pointed Geometric Star Limestone Rosette Medallion (ref2.jpg! 2mm cleanly proud of disc -> zero Z-fighting!)
  const rosetteY = springY + r + stoneThick * 0.56;
  const rosette = new THREE.Mesh(new THREE.CylinderGeometry(0.088, 0.094, 0.026, 28), mats.kurkarStone);
  rosette.rotation.x = Math.PI / 2;
  rosette.position.set(0, rosetteY, keystoneFrontZ + 0.011);
  grp.add(rosette);
  const rosetteFace = new THREE.Mesh(new THREE.CircleGeometry(0.087, 32), mats.jaffaRosette);
  rosetteFace.position.set(0, rosetteY, keystoneFrontZ + 0.026);
  grp.add(rosetteFace);

  // Alternating rough-hewn sandstone side jamb quoin blocks flanking the window down to floor (proud of z = +0.003!)
  const jambCourses = 7;
  const jambCourseH = (springY - 0.12) / jambCourses;
  for (const dir of [-1, 1]) {
    for (let c = 0; c < jambCourses; c++) {
      const bw = c % 2 === 0 ? 0.19 : 0.15;
      const qDepth = c % 2 === 0 ? 0.098 : 0.090;
      const qBlock = new THREE.Mesh(new THREE.BoxGeometry(bw, jambCourseH - 0.012, qDepth), mats.kurkarStone);
      qBlock.position.set(dir * (r + 0.003 + bw * 0.5), 0.12 + (c + 0.5) * jambCourseH, 0.004 + qDepth * 0.5);
      qBlock.castShadow = true;
      qBlock.receiveShadow = true;
      grp.add(qBlock);
    }
  }

  // 5. Lower Carrara Marble Window Display Plinth & Sill (y = sillY, ref2.jpg!)
  const sillTop = new THREE.Mesh(new THREE.BoxGeometry(archW + 0.10, 0.042, recessD + 0.14), mats.carraraTop);
  sillTop.position.set(0, sillY - 0.021, -recessD * 0.5 + 0.06);
  sillTop.receiveShadow = true;
  grp.add(sillTop);

  // Cream plastered lower window apron down to floor
  const apron = new THREE.Mesh(new THREE.BoxGeometry(archW + 0.04, sillY - 0.042, recessD + 0.08), mats.creamLacquer);
  apron.position.set(0, (sillY - 0.042) * 0.5, -recessD * 0.5 + 0.03);
  apron.receiveShadow = true;
  grp.add(apron);

  // 6. Upper Floating Tempered-Glass Window Display Shelf (ref1.jpg left window!)
  const upperShelfY = 1.54;
  const upperShelfGroup = new THREE.Group();
  const glassShelf = new THREE.Mesh(new THREE.BoxGeometry(archW - 0.04, 0.014, 0.28), mats.shelfGlass);
  glassShelf.position.set(0, upperShelfY - 0.007, -0.14);
  upperShelfGroup.add(glassShelf);
  for (const sx of [-r + 0.04, r - 0.04]) {
    const clip = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.026, 0.24), mats.brushedChrome);
    clip.position.set(sx, upperShelfY - 0.014, -0.14);
    upperShelfGroup.add(clip);
  }
  grp.add(upperShelfGroup);

  // Small satin-chrome spotlight tucked cleanly under the arch crown (just like ref2.jpg!)
  const archSpot = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.040, 0.095, 12), mats.brushedChrome);
  archSpot.position.set(0, springY + r - 0.075, -0.10);
  archSpot.rotation.x = 0.22;
  grp.add(archSpot);
  const archBulb = new THREE.Mesh(new THREE.CircleGeometry(0.028, 12), mats.bulbEmitter);
  archBulb.position.set(0, springY + r - 0.122, -0.09);
  archBulb.rotation.x = Math.PI / 2 + 0.22;
  grp.add(archBulb);

  // Warm Mediterranean daylight spill washing softly across the interior cream floor tiles in front of the arch
  const spill = new THREE.Mesh(new THREE.PlaneGeometry(archW + 0.95, 1.85), getWindowDaylightSpillMaterial());
  spill.rotation.x = -Math.PI / 2;
  spill.position.set(0, 0.004, 0.94);
  spill.name = 'window-daylight-spill';
  grp.add(spill);

  return { group: grp, sillY, upperShelfY, upperShelfGroup };
}

/**
 * Build a Deep Recessed Mirror-Backed Arched Wall Alcove with Floating Glass Shelves (ref1.jpg right wall!).
 * Local coordinates: x=0 center, y=0 floor, z=0 wall face (facing +Z into shop).
 * Note: the reflective glass back plane at z = -depth + 0.01 is rendered by the room's single coplanar
 * real-time planar mirror mesh (createCoplanarAlcoveMirror) so all right-wall alcoves share 1 reflection pass.
 */
function buildMirroredArchedAlcove(mats, alcoveW = 1.24, sillY = 1.18, springY = 1.84, shelfYs = [1.62]) {
  const grp = new THREE.Group();
  grp.name = 'jaffa-mirrored-alcove';

  const r = alcoveW * 0.5; // 0.62 m radius -> crown at 2.46 m
  const depth = 0.36;

  // 1. Whitewashed plaster recessed side cheeks & curved inner arch soffit (32 segs matching wall cutout, inset 2mm behind z = 0!)
  const sideH = springY - sillY;
  for (const dir of [-1, 1]) {
    const cheek = new THREE.Mesh(new THREE.BoxGeometry(0.045, sideH, depth - 0.002), mats.creamTrim);
    cheek.position.set(dir * (r + 0.0225), sillY + sideH * 0.5, -0.002 - (depth - 0.002) * 0.5);
    cheek.receiveShadow = true;
    grp.add(cheek);
  }
  const soffit = buildArchSoffitMesh(r, springY, depth - 0.002, mats.creamTrim, 32);
  soffit.position.z = -0.002;
  grp.add(soffit);

  // 2. Lower Carrara marble alcove sill ledge (protrudes slightly for crisp boutique edge)
  const sill = new THREE.Mesh(new THREE.BoxGeometry(alcoveW + 0.10, 0.032, depth + 0.08), mats.carraraTop);
  sill.position.set(0, sillY - 0.016, -depth * 0.5 + 0.04);
  sill.receiveShadow = true;
  grp.add(sill);

  // 3. Floating Tempered-Glass Shelf Tier(s) inside the arched alcove (auto-hides if empty under price filter!)
  const glassShelfGroups = [];
  for (const sy of shelfYs) {
    const sg = new THREE.Group();
    const spanRatio = sy > springY ? Math.sqrt(Math.max(0.25, 1 - ((sy - springY) / r) ** 2)) : 1.0;
    const sw = alcoveW * spanRatio - 0.04;
    const glass = new THREE.Mesh(new THREE.BoxGeometry(sw, 0.012, depth - 0.04), mats.shelfGlass);
    glass.position.set(0, sy - 0.006, -depth * 0.5 + 0.01);
    sg.add(glass);
    for (const sx of [-sw * 0.46, sw * 0.46]) {
      const clip = new THREE.Mesh(new THREE.BoxGeometry(0.026, 0.022, 0.18), mats.brushedChrome);
      clip.position.set(sx, sy - 0.014, -depth * 0.5 + 0.01);
      sg.add(clip);
    }
    grp.add(sg);
    glassShelfGroups.push(sg);
  }

  // 4. Crisp slim brushed-silver beveled mirror perimeter frame hugging the arched recess (strictly inside soffit/cheeks, zero Z-fighting!)
  const trimZ = -depth + 0.016;
  const jambH = springY - sillY - 0.002;
  for (const dir of [-1, 1]) {
    const jambTrim = new THREE.Mesh(new THREE.BoxGeometry(0.009, jambH, 0.007), mats.brushedChrome);
    jambTrim.position.set(dir * (r - 0.008), sillY + jambH * 0.5, trimZ);
    grp.add(jambTrim);
  }
  const sillTrim = new THREE.Mesh(new THREE.BoxGeometry(alcoveW - 0.016, 0.009, 0.007), mats.brushedChrome);
  sillTrim.position.set(0, sillY + 0.005, trimZ);
  grp.add(sillTrim);
  const archTrim = new THREE.Mesh(new THREE.TorusGeometry(r - 0.008, 0.005, 6, 32, Math.PI), mats.brushedChrome);
  archTrim.position.set(0, springY, trimZ);
  grp.add(archTrim);

  // 5. Warm recessed alcove crown downlight dot
  const downLight = new THREE.Mesh(new THREE.CircleGeometry(0.026, 12), mats.bulbEmitter);
  downLight.rotation.x = Math.PI / 2;
  downLight.position.set(0, springY + r - 0.015, -depth * 0.5);
  grp.add(downLight);

  return { group: grp, glassShelfGroups };
}

/**
 * Merge all coplanar East arched alcove mirror outlines into ONE indexed BufferGeometry.
 * Local coordinates (for mirror mesh placed at (planeX, 0, 0) with rotation.y = -PI/2):
 *   local +X = +worldZ, local +Y = +worldY, local +Z = -worldX (normal facing into shop).
 */
function buildCoplanarAlcoveMirrorGeometry(eastAlcoves) {
  const positions = [];
  const normals = [];
  const indices = [];
  let vertexOffset = 0;

  for (const alc of eastAlcoves) {
    const r = alc.alcoveW * 0.5;
    const y0 = alc.sillY - 0.004; // tuck 4mm into Carrara marble sill for zero bottom light gap
    const shape = new THREE.Shape();
    shape.moveTo(alc.z - r, y0);
    shape.lineTo(alc.z + r, y0);
    shape.lineTo(alc.z + r, alc.springY);
    shape.absarc(alc.z, alc.springY, r, 0, Math.PI, false);
    shape.lineTo(alc.z - r, y0);

    const g = new THREE.ShapeGeometry(shape, 32);
    const posAttr = g.attributes.position;
    for (let i = 0; i < posAttr.count; i++) {
      positions.push(posAttr.getX(i), posAttr.getY(i), posAttr.getZ(i));
      normals.push(0, 0, 1);
    }
    const idxAttr = g.getIndex();
    if (idxAttr) {
      for (let i = 0; i < idxAttr.count; i++) {
        indices.push(idxAttr.getX(i) + vertexOffset);
      }
    } else {
      for (let i = 0; i < posAttr.count; i++) {
        indices.push(i + vertexOffset);
      }
    }
    vertexOffset += posAttr.count;
    g.dispose();
  }

  const merged = new THREE.BufferGeometry();
  merged.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  merged.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  merged.setIndex(indices);
  merged.computeBoundingBox();
  merged.computeBoundingSphere();
  return merged;
}

/**
 * Create a single real-time, optically accurate coplanar planar mirror covering ALL East arched alcoves.
 * - Uses Lengyel oblique near-plane clipping (exact planar reflection, zero Z-clipping on alcove statues)
 * - Runs ONLY 1 reflection render pass per frame when East mirrors are inside the camera frustum (0 passes facing West!)
 * - Renders directly into a linear HDR HalfFloatType 4x MSAA WebGLRenderTarget matching EffectComposer
 * - Updates room portals for the reflected virtualCamera BEFORE rendering so opposite West sunlit windows
 *   (Old Jaffa alley/courtyard/sea) and open archway portals reflect accurately inside the right-side mirrors!
 */
function createCoplanarAlcoveMirror({
  eastAlcoves,
  planeX,
  isMobile = false,
  isWebGL2 = true,
  msaaSamples = 4,
  getUpdatePortals = null,
}) {
  const geo = buildCoplanarAlcoveMirrorGeometry(eastAlcoves);
  const texSize = isMobile ? 512 : 1024;
  const rtSamples = isWebGL2 ? Math.min(Math.max(0, msaaSamples), 4) : 0;

  const renderTarget = new THREE.WebGLRenderTarget(texSize, texSize, {
    type: isWebGL2 ? THREE.HalfFloatType : THREE.UnsignedByteType,
    samples: rtSamples,
    minFilter: THREE.LinearFilter,
    magFilter: THREE.LinearFilter,
    depthBuffer: true,
    stencilBuffer: false,
  });
  renderTarget.texture.generateMipmaps = false;

  const textureMatrix = new THREE.Matrix4();
  const mirrorMat = new THREE.ShaderMaterial({
    name: 'EastAlcovePlanarMirrorShader',
    uniforms: {
      mirrorTint: { value: new THREE.Color(0.87, 0.915, 0.91) },
      tDiffuse: { value: renderTarget.texture },
      textureMatrix: { value: textureMatrix },
    },
    vertexShader: /* glsl */`
      uniform mat4 textureMatrix;
      varying vec4 vUv;
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;

      void main() {
        vUv = textureMatrix * vec4( position, 1.0 );
        vec4 worldPosition = modelMatrix * vec4( position, 1.0 );
        vWorldPos = worldPosition.xyz;
        vWorldNormal = normalize( mat3( modelMatrix ) * normal );
        gl_Position = projectionMatrix * viewMatrix * worldPosition;
      }
    `,
    fragmentShader: /* glsl */`
      uniform vec3 mirrorTint;
      uniform sampler2D tDiffuse;
      varying vec4 vUv;
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;

      void main() {
        vec4 base = texture2DProj( tDiffuse, vUv );
        vec3 viewDir = normalize( cameraPosition - vWorldPos );
        float ndv = clamp( dot( normalize( vWorldNormal ), viewDir ), 0.0, 1.0 );
        float fresnel = pow( 1.0 - ndv, 4.0 );
        vec3 tint = mix( mirrorTint, vec3( 0.97, 0.985, 0.98 ), fresnel * 0.50 );
        gl_FragColor = vec4( base.rgb * tint, 1.0 );
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
  mirrorMat.userData.isPlanarMirror = true;

  const mesh = new THREE.Mesh(geo, mirrorMat);
  mesh.name = 'east-alcove-planar-mirrors';
  mesh.position.set(planeX, 0, 0);
  mesh.rotation.y = -Math.PI / 2;
  mesh.frustumCulled = true;

  const clipBias = 0.002;
  const reflectorPlane = new THREE.Plane();
  const normal = new THREE.Vector3();
  const reflectorWorldPosition = new THREE.Vector3();
  const cameraWorldPosition = new THREE.Vector3();
  const rotationMatrix = new THREE.Matrix4();
  const lookAtPosition = new THREE.Vector3(0, 0, -1);
  const clipPlane = new THREE.Vector4();
  const view = new THREE.Vector3();
  const target = new THREE.Vector3();
  const q = new THREE.Vector4();
  const virtualCamera = new THREE.PerspectiveCamera();
  const _cullFrustum = new THREE.Frustum();
  const _cullProj = new THREE.Matrix4();
  const _worldBox = new THREE.Box3();

  let isRenderingMirror = false;
  let disposed = false;
  let renderCount = 0;
  let skippedCullCount = 0;

  // Pre-pass planar reflection rendered BEFORE EffectComposer binds its main MSAA buffer
  // (avoids mid-pass FBO switches & redundant full-screen MSAA resolves on desktop & mobile tile GPUs!)
  const render = (renderer, scene, camera) => {
    if (isRenderingMirror || disposed || !renderer || !scene || !camera) return false;

    mesh.updateMatrixWorld();
    camera.updateMatrixWorld();

    // Tight world-space AABB frustum cull: skip completely when East mirrors are outside view (e.g. facing West!)
    _cullProj.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    _cullFrustum.setFromProjectionMatrix(_cullProj);
    _worldBox.copy(geo.boundingBox).applyMatrix4(mesh.matrixWorld);
    if (!_cullFrustum.intersectsBox(_worldBox)) {
      skippedCullCount++;
      return false;
    }

    reflectorWorldPosition.setFromMatrixPosition(mesh.matrixWorld);
    cameraWorldPosition.setFromMatrixPosition(camera.matrixWorld);
    rotationMatrix.extractRotation(mesh.matrixWorld);
    normal.set(0, 0, 1).applyMatrix4(rotationMatrix);

    view.subVectors(reflectorWorldPosition, cameraWorldPosition);
    if (view.dot(normal) > 0) {
      skippedCullCount++;
      return false;
    }

    view.reflect(normal).negate();
    view.add(reflectorWorldPosition);

    rotationMatrix.extractRotation(camera.matrixWorld);
    lookAtPosition.set(0, 0, -1).applyMatrix4(rotationMatrix);
    lookAtPosition.add(cameraWorldPosition);

    target.subVectors(reflectorWorldPosition, lookAtPosition);
    target.reflect(normal).negate();
    target.add(reflectorWorldPosition);

    virtualCamera.position.copy(view);
    virtualCamera.up.set(0, 1, 0).applyMatrix4(rotationMatrix).reflect(normal);
    virtualCamera.lookAt(target);
    virtualCamera.far = camera.far;
    virtualCamera.near = camera.near;
    virtualCamera.updateMatrixWorld();
    virtualCamera.projectionMatrix.copy(camera.projectionMatrix);

    // Projective texture matrix mapping mirror surface points into virtualCamera UV space
    textureMatrix.set(
      0.5, 0.0, 0.0, 0.5,
      0.0, 0.5, 0.0, 0.5,
      0.0, 0.0, 0.5, 0.5,
      0.0, 0.0, 0.0, 1.0
    );
    textureMatrix.multiply(virtualCamera.projectionMatrix);
    textureMatrix.multiply(virtualCamera.matrixWorldInverse);
    textureMatrix.multiply(mesh.matrixWorld);

    // Lengyel oblique near-plane clipping aligned with the mirror plane (exact, zero behind-mirror artifacts)
    reflectorPlane.setFromNormalAndCoplanarPoint(normal, reflectorWorldPosition);
    reflectorPlane.applyMatrix4(virtualCamera.matrixWorldInverse);
    clipPlane.set(
      reflectorPlane.normal.x,
      reflectorPlane.normal.y,
      reflectorPlane.normal.z,
      reflectorPlane.constant
    );

    const projectionMatrix = virtualCamera.projectionMatrix;
    q.x = (Math.sign(clipPlane.x) + projectionMatrix.elements[8]) / projectionMatrix.elements[0];
    q.y = (Math.sign(clipPlane.y) + projectionMatrix.elements[9]) / projectionMatrix.elements[5];
    q.z = -1.0;
    q.w = (1.0 + projectionMatrix.elements[10]) / projectionMatrix.elements[14];

    const denom = clipPlane.dot(q);
    if (Math.abs(denom) > 1e-6) {
      clipPlane.multiplyScalar(2.0 / denom);
      projectionMatrix.elements[2] = clipPlane.x;
      projectionMatrix.elements[6] = clipPlane.y;
      projectionMatrix.elements[10] = clipPlane.z + 1.0 - clipBias;
      projectionMatrix.elements[14] = clipPlane.w;
    }

    isRenderingMirror = true;
    mesh.visible = false;

    const currentRenderTarget = renderer.getRenderTarget();
    const currentXrEnabled = renderer.xr.enabled;
    const currentShadowAutoUpdate = renderer.shadowMap.autoUpdate;
    const currentShadowNeedsUpdate = renderer.shadowMap.needsUpdate;

    // Enable opposite West windows & portals visible inside the reflected frustum!
    const updPortals = typeof getUpdatePortals === 'function' ? getUpdatePortals() : null;
    if (updPortals) updPortals(virtualCamera);

    renderer.xr.enabled = false;
    renderer.shadowMap.autoUpdate = false;
    renderer.shadowMap.needsUpdate = false;
    renderer.setRenderTarget(renderTarget);
    renderer.state.buffers.depth.setMask(true);
    if (renderer.autoClear === false) renderer.clear();
    renderer.render(scene, virtualCamera);
    renderCount++;

    renderer.xr.enabled = currentXrEnabled;
    renderer.shadowMap.autoUpdate = currentShadowAutoUpdate;
    renderer.shadowMap.needsUpdate = currentShadowNeedsUpdate;
    renderer.setRenderTarget(currentRenderTarget);

    // Restore main-camera portal culling state immediately after reflection capture
    if (updPortals) updPortals(camera);

    mesh.visible = true;
    isRenderingMirror = false;
    return true;
  };

  return {
    mesh,
    render,
    getStats: () => ({
      hasPlanarMirror: true,
      alcoveCount: eastAlcoves.length,
      resolution: texSize,
      msaaSamples: rtSamples,
      renderCount,
      skippedCullCount,
    }),
    dispose: () => {
      if (disposed) return;
      disposed = true;
      renderTarget.dispose();
      mirrorMat.dispose();
      geo.dispose();
    },
  };
}

/** Build a Wall-Mounted Cream Floating Boutique Shelf with Carved Corbel Brackets (ref1.jpg & ref2.jpg!). */
function buildCorbelWallShelf(mats, shelfW, shelfD) {
  const grp = new THREE.Group();
  const board = new THREE.Mesh(new THREE.BoxGeometry(shelfW, 0.036, shelfD), mats.creamLacquer);
  board.position.set(0, -0.018, shelfD * 0.5);
  board.castShadow = true;
  board.receiveShadow = true;
  grp.add(board);

  // Twin triangular corbel brackets underneath. The profile is drawn in
  // the (depth, height) plane and extruded thin across the shelf width, so
  // every point stays in front of the wall (z >= 0.012) and below the board
  // underside (y <= -0.036): the old rotated brace box poked its corners
  // through both the wall and the board.
  const corbelOff = Math.max(0.10, shelfW * 0.34);
  const corbelShape = new THREE.Shape();
  corbelShape.moveTo(0.012, -0.036);
  corbelShape.lineTo(shelfD * 0.74, -0.036);
  corbelShape.quadraticCurveTo(shelfD * 0.30, -0.085, 0.012, -0.20);
  corbelShape.closePath();
  const corbelGeo = new THREE.ExtrudeGeometry(corbelShape, {
    depth: 0.028, bevelEnabled: false,
  });
  // Shape X (depth) -> +Z out from the wall; extrusion -> -X across width.
  corbelGeo.rotateY(-Math.PI / 2);
  for (const cx of [-corbelOff, corbelOff]) {
    const backBar = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.14, 0.026), mats.creamLacquer);
    backBar.position.set(cx, -0.105, 0.013);
    grp.add(backBar);
    const corbel = new THREE.Mesh(corbelGeo, mats.creamLacquer);
    corbel.position.set(cx + 0.014, 0, 0);
    corbel.castShadow = true;
    grp.add(corbel);
  }
  return grp;
}

/** Build a Cream Lacquered 3-Drawer Boutique Showcase Counter (ref1.jpg center foreground & back-left!). */
function buildDrawerShowcaseCounter(mats, w, h, d, useCarrara = false) {
  const grp = new THREE.Group();
  const topH = 0.032;
  const bodyH = h - topH;

  // Recessed cream kick base
  const kick = new THREE.Mesh(new THREE.BoxGeometry(w - 0.04, 0.07, d - 0.04), mats.creamMolding);
  kick.position.set(0, 0.035, 0);
  kick.castShadow = true;
  kick.receiveShadow = true;
  grp.add(kick);

  // Main lacquered cream cabinet body
  const body = new THREE.Mesh(new THREE.BoxGeometry(w, bodyH - 0.07, d), mats.creamLacquer);
  body.position.set(0, 0.07 + (bodyH - 0.07) * 0.5, 0);
  body.castShadow = true;
  body.receiveShadow = true;
  grp.add(body);

  // 3 clean horizontal boutique drawer reveals + satin-chrome knobs on front & back faces (ref1.jpg!)
  const drawerCount = 3;
  const drawerZoneH = bodyH - 0.12;
  const stepH = drawerZoneH / drawerCount;
  for (let k = 0; k < drawerCount; k++) {
    const dy = 0.09 + (k + 0.5) * stepH;
    // Recessed shadow seam line between drawers
    if (k > 0) {
      const seamY = 0.09 + k * stepH;
      const seam = new THREE.Mesh(new THREE.BoxGeometry(w + 0.004, 0.006, d + 0.004), mats.drawerSeam);
      seam.position.set(0, seamY, 0);
      grp.add(seam);
    }
    // Polished chrome boutique drawer knobs (front + back)
    for (const faceZ of [d * 0.5 + 0.014, -d * 0.5 - 0.014]) {
      const knob = new THREE.Mesh(new THREE.SphereGeometry(0.015, 10, 8), mats.brushedChrome);
      knob.position.set(0, dy, faceZ);
      grp.add(knob);
    }
  }

  // Polished jet-black granite OR white Carrara marble countertop slab
  const topSlab = new THREE.Mesh(
    new THREE.BoxGeometry(w + 0.024, topH, d + 0.024),
    useCarrara ? mats.carraraTop : mats.blackGraniteTop
  );
  topSlab.position.set(0, h - topH * 0.5, 0);
  topSlab.castShadow = true;
  topSlab.receiveShadow = true;
  grp.add(topSlab);

  return grp;
}

/** Build a Round / Oval Satin-Chrome & Tempered-Glass Boutique Display Table (ref1.jpg bottom-right!). */
function buildGlassConsoleTable(mats, w, h, d) {
  const grp = new THREE.Group();
  const topT = 0.016;
  const rx = w * 0.5;
  const rz = d * 0.5;

  // Curved oval/round clear tempered-glass tabletop (matching ref1.jpg curved glass boutique counter!)
  const topGlass = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, topT, 28), mats.shelfGlass);
  topGlass.scale.set(rx, 1, rz);
  topGlass.position.set(0, h - topT * 0.5, 0);
  grp.add(topGlass);

  // Brushed-chrome perimeter rim band under the curved glass edge
  const rim = new THREE.Mesh(new THREE.TorusGeometry(1, 0.011, 8, 28), mats.brushedChrome);
  rim.rotation.x = Math.PI / 2;
  rim.scale.set(rx * 0.94, rz * 0.94, 1);
  rim.position.set(0, h - topT - 0.012, 0);
  grp.add(rim);

  // 4 graceful slim satin-chrome tubular legs arranged around the oval/circle + lower stabilizer ring
  for (let i = 0; i < 4; i++) {
    const ang = (i / 4) * Math.PI * 2 + Math.PI / 4;
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, h - topT, 10), mats.brushedChrome);
    leg.position.set(Math.cos(ang) * rx * 0.80, (h - topT) * 0.5, Math.sin(ang) * rz * 0.80);
    leg.castShadow = true;
    grp.add(leg);
  }
  const lowRing = new THREE.Mesh(new THREE.TorusGeometry(1, 0.008, 8, 28), mats.brushedChrome);
  lowRing.rotation.x = Math.PI / 2;
  lowRing.scale.set(rx * 0.78, rz * 0.78, 1);
  lowRing.position.set(0, 0.16, 0);
  grp.add(lowRing);

  return grp;
}

/**
 * Compute intimate Old Jaffa Boutique layout for any room (4 to 108 pieces):
 * Assigns every product cleanly to real store fixtures:
 *   - Storefront sandstone arched window displays (lower marble sill + upper glass shelf)
 *   - Mirror-backed arched wall alcoves (lower marble sill + 1-2 glass shelf tiers)
 *   - Wall-mounted floating cream corbel shelves
 *   - Clustered perimeter parade of cream classical columns, tapered pedestals & drawer cabinets
 *   - Intimate central boutique showcase drawer islands & brushed-chrome glass console tables
 *   - Dedicated open whitewashed plaster bays for flat wall reliefs/prints
 */
function computeBoutiqueLayout(roomId, products) {
  const isJewellery = roomId === 'jewellery';
  const wallProducts = products.filter((p) => p._isWall);
  const displayProducts = products.filter((p) => !p._isWall);
  const nDisp = displayProducts.length;

  // Compact boutique dimensions sized organically to the collection (NO cavernous warehouse!)
  let width;
  let depth;
  let nWestWindows;
  let nEastAlcoves;

  if (isJewellery) {
    width = 6.4;
    depth = 7.6;
    nWestWindows = 2;
    nEastAlcoves = 3;
  } else if (nDisp <= 8) {
    width = 5.4;
    depth = 5.8;
    nWestWindows = 1;
    nEastAlcoves = 2;
  } else if (nDisp <= 16) {
    width = 5.8;
    depth = 6.8;
    nWestWindows = 2;
    nEastAlcoves = 3;
  } else if (nDisp <= 28) {
    width = 6.2;
    depth = 7.4;
    nWestWindows = 2;
    nEastAlcoves = 3;
  } else {
    width = 6.8;
    depth = 8.6;
    nWestWindows = 2;
    nEastAlcoves = 4;
  }
  if (wallProducts.length >= 4) {
    width = Math.max(width, 6.2);
    depth = Math.max(depth, 6.6);
  }

  // Architectural window & alcove coordinates
  const westWindows = [];
  const winUsableZ0 = -depth * 0.5 + 1.45;
  const winUsableZ1 = depth * 0.5 - 1.65;
  for (let i = 0; i < nWestWindows; i++) {
    const z = nWestWindows === 1
      ? (winUsableZ0 + winUsableZ1) * 0.5 - 0.15
      : winUsableZ0 + 0.65 + (i / (nWestWindows - 1)) * (winUsableZ1 - winUsableZ0 - 1.3);
    westWindows.push({ z, archW: 1.54, sillY: 0.86, springY: 1.62 });
  }

  const eastAlcoves = [];
  const alcZ0 = -depth * 0.5 + 1.15;
  const alcZ1 = depth * 0.5 - 1.25;
  const alcW = depth <= 7.0 ? 1.14 : 1.24;
  const alcShelfYs = isJewellery ? [1.54, 1.88] : [1.62];
  for (let i = 0; i < nEastAlcoves; i++) {
    const z = nEastAlcoves === 1
      ? 0
      : alcZ0 + 0.52 + (i / (nEastAlcoves - 1)) * (alcZ1 - alcZ0 - 1.04);
    eastAlcoves.push({ z, alcoveW: alcW, sillY: 1.18, springY: 1.84, shelfYs: alcShelfYs });
  }

  // Build candidate boutique slots categorized by headroom & prominence
  // Slot schema:
  //   { kind, x, y, z, yaw, maxH, maxW, standStyle, useCarrara, plinthW, fixtureKey, isHeroSlot, aisleSign }
  const heroFloorSlots = [];   // Open-air center islands & prominent columns (tall/hero pieces!)
  const perimeterColSlots = []; // Signature ref1.jpg tight row of cream columns/pedestals along walls
  const windowSlots = [];       // Storefront sandstone arch window displays
  const alcoveSlots = [];       // Mirror-backed arched alcove tiers
  const corbelShelfSlots = [];  // Floating cream wall corbel shelves between arches & back wall

  // 1. Storefront Window Slots (West wall, facing +X into shop)
  westWindows.forEach((win, wi) => {
    // Lower Carrara marble sill (y = 0.86, generous headroom up to glass shelf at 1.54 -> maxH 0.58 m)
    const lowerSlots = isJewellery ? 4 : 2;
    for (let k = 0; k < lowerSlots; k++) {
      const span = win.archW - 0.42;
      const dz = lowerSlots === 1 ? 0 : -span * 0.5 + (k / (lowerSlots - 1)) * span;
      windowSlots.push({
        kind: 'window-lower',
        x: -width * 0.5 - 0.11,
        y: win.sillY,
        z: win.z + dz,
        yaw: Math.PI / 2,
        maxH: 0.58,
        maxW: span / Math.max(1, lowerSlots - 0.1),
        fixtureKey: `win-${wi}-lower`,
        useCarrara: false,
      });
    }
    // Upper floating glass shelf (y = 1.54, headroom up to arch soffit ~2.18 -> maxH 0.34 m)
    const upperSlots = isJewellery ? 4 : 2;
    for (let k = 0; k < upperSlots; k++) {
      const span = win.archW - 0.48;
      const dz = upperSlots === 1 ? 0 : -span * 0.5 + (k / (upperSlots - 1)) * span;
      windowSlots.push({
        kind: 'window-upper',
        x: -width * 0.5 - 0.13,
        y: 1.54,
        z: win.z + dz,
        yaw: Math.PI / 2,
        maxH: 0.34,
        maxW: 0.36,
        fixtureKey: `win-${wi}-upper`,
        useCarrara: false,
      });
    }
  });

  // 2. Mirror-Backed Arched Wall Alcoves (East wall, facing -X into shop)
  eastAlcoves.forEach((alc, ai) => {
    const perTier = isJewellery ? 5 : 2;
    const span = alc.alcoveW - (isJewellery ? 0.24 : 0.44);
    // Lower marble sill (y = 1.18, headroom up to first glass shelf)
    const lowerClear = alc.shelfYs[0] - alc.sillY - 0.06;
    for (let k = 0; k < perTier; k++) {
      const dz = perTier === 1 ? 0 : -span * 0.5 + (k / (perTier - 1)) * span;
      alcoveSlots.push({
        kind: 'alcove-sill',
        x: width * 0.5 + 0.15,
        y: alc.sillY,
        z: alc.z + dz,
        yaw: -Math.PI / 2,
        maxH: lowerClear,
        maxW: isJewellery ? 0.18 : 0.34,
        fixtureKey: `alc-${ai}-sill`,
        useCarrara: false,
      });
    }
    // Glass shelf tiers inside the arched niche
    alc.shelfYs.forEach((sy, si) => {
      const nextTop = si + 1 < alc.shelfYs.length ? alc.shelfYs[si + 1] - 0.04 : alc.springY + alc.alcoveW * 0.42;
      const tierClear = Math.max(0.22, nextTop - sy - 0.06);
      const tSpan = sy > alc.springY ? span * 0.78 : span;
      const tCount = sy > alc.springY && !isJewellery ? 2 : perTier;
      for (let k = 0; k < tCount; k++) {
        const dz = tCount === 1 ? 0 : -tSpan * 0.5 + (k / (tCount - 1)) * tSpan;
        alcoveSlots.push({
          kind: 'alcove-glass',
          x: width * 0.5 + 0.15,
          y: sy,
          z: alc.z + dz,
          yaw: -Math.PI / 2,
          maxH: tierClear,
          maxW: isJewellery ? 0.16 : 0.32,
          fixtureKey: `alc-${ai}-glass-${si}`,
          useCarrara: false,
        });
      }
    });
  });

  // 3. Signature Perimeter Parade of Clustered Cream Classical Columns & Pedestals along East Wall (ref1.jpg right wall!)
  // Placed flush right below the arched alcoves (y = 0.86-0.96 m -> tops sit right below alcoves at y=1.18 m!)
  const eastColStartZ = -depth * 0.5 + 0.92;
  const eastColEndZ = depth * 0.5 - 1.12;
  const eastColSpacing = isJewellery ? 0.62 : 0.62;
  const nEastCols = Math.max(4, Math.floor((eastColEndZ - eastColStartZ) / eastColSpacing) + 1);
  for (let i = 0; i < nEastCols; i++) {
    const z = eastColStartZ + (i / Math.max(1, nEastCols - 1)) * (eastColEndZ - eastColStartZ);
    // Keep slightly shorter under alcoves so tall pieces never clip the alcove sill at y=1.18 m,
    // or tall-open between alcoves!
    const underAlcove = eastAlcoves.some((a) => Math.abs(z - a.z) < a.alcoveW * 0.52);
    const standStyle = i % 3 === 0 ? 'square' : 'round';
    const useCarrara = i % 4 === 1;
    perimeterColSlots.push({
      kind: 'column',
      x: underAlcove ? width * 0.5 - 0.38 : width * 0.5 - 0.33,
      y: underAlcove ? 0.84 : 0.94,
      z,
      yaw: -Math.PI / 2,
      maxH: underAlcove ? 0.31 : 0.85,
      maxW: 0.44,
      standStyle,
      useCarrara,
      plinthW: 0.38,
      fixtureKey: null,
    });
  }

  // 4. Perimeter Columns & Corbel Shelves on North Wall (left & center, clear of North-Right boutique passage door!)
  const doorCenterX = width * 0.5 - 1.08;
  const northRightBound = doorCenterX - DOOR_W * 0.5 - 0.46;
  const northLeftBound = -width * 0.5 + 0.56;
  const northSpan = Math.max(1.2, northRightBound - northLeftBound);
  const nNorthCols = Math.max(2, Math.floor(northSpan / 0.68) + 1);
  for (let i = 0; i < nNorthCols; i++) {
    const x = nNorthCols === 1
      ? (northLeftBound + northRightBound) * 0.5
      : northLeftBound + (i / (nNorthCols - 1)) * northSpan;
    const isCornerDrawer = i === 0;
    perimeterColSlots.push({
      kind: 'column',
      x,
      y: wallProducts.length > 0 ? 0.84 : (isCornerDrawer ? 0.88 : 0.96),
      z: -depth * 0.5 + 0.36,
      yaw: 0,
      maxH: wallProducts.length > 0 ? 0.36 : 0.95,
      maxW: 0.46,
      standStyle: isCornerDrawer ? 'drawer' : (i % 2 === 0 ? 'square' : 'round'),
      useCarrara: i % 2 === 1,
      plinthW: isCornerDrawer ? 0.48 : 0.40,
      fixtureKey: null,
    });
  }

  // Wall-mounted floating cream corbel shelves on North wall (when no flat wall art occupies North) + between East alcoves!
  if (wallProducts.length === 0) {
    const nNorthShelves = Math.max(1, Math.min(3, Math.floor(northSpan / 1.1)));
    for (let i = 0; i < nNorthShelves; i++) {
      const x = nNorthShelves === 1
        ? (northLeftBound + northRightBound) * 0.5
        : northLeftBound + 0.38 + (i / (nNorthShelves - 1)) * Math.max(0.4, northSpan - 0.76);
      corbelShelfSlots.push({
        kind: 'corbel-shelf',
        x,
        y: 1.56,
        z: -depth * 0.5 + 0.17,
        yaw: 0,
        maxH: 0.55,
        maxW: 0.42,
        shelfW: 0.52,
        shelfD: 0.30,
        wallX: x,
        wallZ: -depth * 0.5 + 0.01,
        fixtureKey: `shelf-north-${i}`,
      });
    }
  }

  // Floating corbel shelves tucked between East arched alcoves (just like ref1.jpg right wall!)
  for (let i = 0; i < eastAlcoves.length - 1; i++) {
    const midZ = (eastAlcoves[i].z + eastAlcoves[i + 1].z) * 0.5;
    const gap = eastAlcoves[i + 1].z - eastAlcoves[i].z - eastAlcoves[i].alcoveW;
    if (gap >= 0.58) {
      corbelShelfSlots.push({
        kind: 'corbel-shelf',
        x: width * 0.5 - 0.16,
        y: 1.52,
        z: midZ,
        yaw: -Math.PI / 2,
        maxH: 0.48,
        maxW: 0.36,
        shelfW: Math.min(0.48, gap - 0.14),
        shelfD: 0.28,
        wallX: width * 0.5 - 0.01,
        wallZ: midZ,
        fixtureKey: `shelf-east-${i}`,
      });
    }
  }

  // West wall open bays (between/beside sandstone storefront windows) -> freestanding cream pedestals!
  const westPedCandidates = [];
  const wStarts = [-depth * 0.5 + 0.82];
  for (let i = 0; i < westWindows.length - 1; i++) {
    wStarts.push((westWindows[i].z + westWindows[i + 1].z) * 0.5);
  }
  wStarts.push(depth * 0.5 - 1.18);
  wStarts.forEach((wz, wi) => {
    const clearOfWindows = westWindows.every((w) => Math.abs(wz - w.z) >= w.archW * 0.5 + 0.36);
    if (clearOfWindows && wz > -depth * 0.5 + 0.45 && wz < depth * 0.5 - 0.85) {
      westPedCandidates.push(wz);
      perimeterColSlots.push({
        kind: 'column',
        x: -width * 0.5 + 0.36,
        y: 0.94,
        z: wz,
        yaw: Math.PI / 2,
        maxH: 1.15,
        maxW: 0.48,
        standStyle: wi % 2 === 0 ? 'square' : 'round',
        useCarrara: wi % 2 === 1,
        plinthW: 0.42,
        fixtureKey: null,
      });
    }
  });

  // 5. Central Boutique Showcase Islands & Glass Console Tables (ref1.jpg center foreground!)
  // Leaves generous 1.25-1.50 m walkable boutique aisles on both sides!
  const islands = []; // { key, type: 'drawer'|'glass', x, z, w, h, d, useCarrara, yaw }
  const centerZMin = -depth * 0.5 + 1.95;
  const centerZMax = depth * 0.5 - 2.05;
  const centerLen = Math.max(1.2, centerZMax - centerZMin);

  if (isJewellery) {
    // 2 sleek cream-and-glass boutique jewelry showcase counters along center spine (holds 20 miniatures + alcoves/windows hold the rest!)
    const nIslands = 2;
    for (let i = 0; i < nIslands; i++) {
      const iz = centerZMin + 0.45 + (i / Math.max(1, nIslands - 1)) * Math.max(0.6, centerLen - 0.90);
      const key = `island-${i}`;
      const isGlass = i === 1;
      const iw = 1.44;
      const id = 0.70;
      const ih = 0.94;
      islands.push({ key, type: isGlass ? 'glass' : 'drawer', x: -0.18, z: iz, w: iw, h: ih, d: id, useCarrara: i === 0, yaw: 0 });
      for (let row = 0; row < 2; row++) {
        for (let col = 0; col < 5; col++) {
          const sx = -0.18 - iw * 0.38 + (col / 4) * (iw * 0.76);
          const sz = iz + (row === 0 ? -0.17 : 0.17);
          heroFloorSlots.push({
            kind: 'island-item',
            x: sx,
            y: ih,
            z: sz,
            yaw: row === 0 ? Math.PI : 0,
            maxH: 0.32,
            maxW: 0.24,
            fixtureKey: key,
            isHeroSlot: i === 1,
          });
        }
      }
    }
  } else {
    // Sculptural boutique center islands sized organically to the deduplicated unique collection!
    const nIslands = nDisp <= 8 ? 1 : nDisp <= 21 ? 2 : 3;
    const dualLane = nDisp >= 40;
    const hasWideHeroes = displayProducts.some(
      (p) => Math.max(p.dimensions_cm?.width || 0, p.dimensions_cm?.length || 0) >= 34
    );

    if (!dualLane) {
      // Offset boutique islands slightly left-of-center so right-side walking aisle runs wide & clear from entrance to North-Right portal (exact ref1.jpg layout!)
      for (let i = 0; i < nIslands; i++) {
        const iz = nIslands === 1
          ? 0.05
          : centerZMin + 0.25 + (i / (nIslands - 1)) * (centerLen - 0.50);
        const isHeroDrawer = i === nIslands - 1 || i === 0 || hasWideHeroes;
        const key = `island-${i}`;
        const iw = hasWideHeroes
          ? (nDisp <= 10 ? 1.12 : 1.38)
          : (isHeroDrawer ? (nDisp <= 10 ? 0.94 : 1.12) : 1.24);
        const id = hasWideHeroes ? 0.68 : 0.62;
        const ih = isHeroDrawer ? 0.88 : 0.90;
        const ix = hasWideHeroes ? -0.44 : -0.52;
        islands.push({
          key,
          type: isHeroDrawer ? 'drawer' : 'glass',
          x: ix,
          z: iz,
          w: iw,
          h: ih,
          d: id,
          useCarrara: i % 2 === 1,
          yaw: 0,
        });
        // Cap at 2 generously spaced hero sculptures per counter/table (eliminates wide-bronze collisions!)
        const itemsOnIsland = (nDisp <= 10 && iw < 1.05) ? 1 : 2;
        const spanX = hasWideHeroes ? Math.max(0.72, iw - 0.64) : (iw - 0.44);
        for (let k = 0; k < itemsOnIsland; k++) {
          const dx = itemsOnIsland === 1 ? 0 : -spanX * 0.5 + (k / (itemsOnIsland - 1)) * spanX;
          heroFloorSlots.push({
            kind: 'island-item',
            x: ix + dx,
            y: ih,
            z: iz,
            yaw: 0,
            maxH: 1.45,
            maxW: hasWideHeroes ? 0.66 : 0.54,
            surfaceHalfD: id * 0.5,
            fixtureKey: key,
            isHeroSlot: isHeroDrawer,
          });
        }
      }
    } else {
      // Heavy boutique collections (40-55 sculptures): 2 balanced lanes with wide 1.56 m central walking aisle at x = 0!
      const rows = 3;
      const laneXs = [-1.26, 1.26];
      let idx = 0;
      for (let r = 0; r < rows; r++) {
        const iz = centerZMin + 0.30 + (r / (rows - 1)) * (centerLen - 0.60);
        for (let l = 0; l < 2; l++) {
          const ix = laneXs[l];
          const key = `island-${idx++}`;
          const isDrawer = (r + l) % 2 === 0;
          const iw = 0.96;
          const id = 0.60;
          const ih = isDrawer ? 0.88 : 0.90;
          islands.push({
            key,
            type: isDrawer ? 'drawer' : 'glass',
            x: ix,
            z: iz,
            w: iw,
            h: ih,
            d: id,
            useCarrara: l === 1,
            yaw: 0,
          });
          const per = 2;
          for (let k = 0; k < per; k++) {
            const dx = -0.23 + k * 0.46;
            heroFloorSlots.push({
              kind: 'island-item',
              x: ix + dx,
              y: ih,
              z: iz,
              yaw: l === 0 ? 0.14 : -0.14,
              maxH: 1.45,
              maxW: 0.44,
              fixtureKey: key,
              isHeroSlot: r === rows - 1,
            });
          }
        }
      }
    }
  }

  // Assign EVERY display product intelligently to the best matching boutique slot (ZERO products lost, ZERO height clipping!)
  // Sort products by physical height descending so tallest centerpieces claim open-air hero counters & columns FIRST!
  const sortedProds = [...displayProducts].sort((a, b) => {
    const ha = (a.dimensions_cm?.height || 18);
    const hb = (b.dimensions_cm?.height || 18);
    if (Math.abs(hb - ha) > 1.5) return hb - ha;
    return (b.dimensions_cm?.width || 12) - (a.dimensions_cm?.width || 12);
  });

  // Interleave perimeter columns, mirrored alcoves, storefront windows & corbel shelves so EVERY room displays
  // both the iconic ref1.jpg tight row of black-topped cream columns AND rich arched alcove/window vignettes!
  const interleavedCompact = [];
  const streams = isJewellery
    ? [alcoveSlots, windowSlots, heroFloorSlots, perimeterColSlots, corbelShelfSlots]
    : [perimeterColSlots, alcoveSlots, windowSlots, corbelShelfSlots, heroFloorSlots];
  const maxStreamLen = Math.max(...streams.map((s) => s.length));
  for (let k = 0; k < maxStreamLen; k++) {
    for (const st of streams) {
      if (k < st.length) interleavedCompact.push(st[k]);
    }
  }

  // Order candidate pools so tall pieces get hero counters / open columns, medium/small fill perimeter parade + alcoves/windows evenly!
  const poolTall = [
    ...heroFloorSlots,
    ...perimeterColSlots.filter((s) => s.maxH >= 0.60),
    ...windowSlots.filter((s) => s.kind === 'window-lower'),
    ...corbelShelfSlots,
    ...alcoveSlots,
    ...perimeterColSlots.filter((s) => s.maxH < 0.60),
    ...windowSlots.filter((s) => s.kind === 'window-upper'),
  ];
  const poolCompact = interleavedCompact;

  // Reserve a few centerpiece slots for the top heroes, then populate windows/alcoves/columns/islands evenly so the store looks richly curated even for small 4-10 piece rooms!
  const usedSlots = new Set();
  const displayPlacements = [];

  const pickSlot = (prod, preferCompact) => {
    const hM = (prod.dimensions_cm?.height || 18) / 100;
    const wM = (prod.dimensions_cm?.width || 14) / 100;
    const lM = (prod.dimensions_cm?.length || 12) / 100;
    const footM = Math.max(wM, lM);
    const pools = preferCompact ? poolCompact : poolTall;

    // Pass 1: exact physical fit (height + footprint)
    for (const slot of pools) {
      if (usedSlots.has(slot)) continue;
      if (hM <= slot.maxH && footM <= slot.maxW + 0.08) {
        usedSlots.add(slot);
        return slot;
      }
    }
    // Pass 2: height fit relaxed footprint
    for (const slot of pools) {
      if (usedSlots.has(slot)) continue;
      if (hM <= slot.maxH + 0.06) {
        usedSlots.add(slot);
        return slot;
      }
    }
    // Pass 3: any unused slot (fallback)
    for (const slot of pools) {
      if (!usedSlots.has(slot)) {
        usedSlots.add(slot);
        return slot;
      }
    }
    return null;
  };

  // Curated allocation:
  // 1) Top 2-4 tallest hero pieces claim the foreground hero island counters & storefront window centerpiece!
  // 2) Remaining pieces fill alcoves, windows, perimeter cream columns, corbel shelves, and islands cleanly!
  const heroQuota = Math.min(isJewellery ? 0 : (nDisp <= 10 ? 1 : 3), sortedProds.length);
  for (let i = 0; i < sortedProds.length; i++) {
    const p = sortedProds[i];
    const hM = (p.dimensions_cm?.height || 18) / 100;
    const preferCompact = !isJewellery ? (i >= heroQuota && hM <= 0.30) : true;
    let slot = pickSlot(p, preferCompact);

    // Safety fallback for unusually large collections: add an extra cream perimeter column neatly in the aisle margin
    if (!slot) {
      const extraIdx = displayPlacements.length;
      const ex = -width * 0.5 + 0.95 + (extraIdx % 4) * 0.62;
      const ez = depth * 0.5 - 1.55 - Math.floor(extraIdx / 4) * 0.65;
      slot = {
        kind: 'column',
        x: ex,
        y: 0.92,
        z: ez,
        yaw: 0,
        maxH: 1.4,
        maxW: 0.5,
        standStyle: 'round',
        useCarrara: extraIdx % 2 === 0,
        plinthW: 0.38,
        fixtureKey: null,
      };
    }

    displayPlacements.push({
      product: p,
      ...slot,
      isHero: i < 4 || hM >= 0.28,
    });
  }

  // Keep only islands that actually received >= 1 sculpture!
  const usedIslandKeys = new Set(displayPlacements.map((d) => d.fixtureKey).filter(Boolean));
  const activeIslands = islands.filter((isl) => usedIslandKeys.has(isl.key));

  // Keep only corbel shelves that received >= 1 sculpture!
  const activeCorbelShelves = corbelShelfSlots.filter((s) => usedSlots.has(s));

  // Wall-mounted flat reliefs / prints placed cleanly on North wall (above columns) & South wall RIGHT of South-Left portal!
  const wallPlacements = [];
  if (wallProducts.length > 0) {
    const wSpan = Math.max(1.2, northRightBound - northLeftBound - 0.32);
    const northTake = Math.min(wallProducts.length, Math.max(2, Math.floor(wSpan / 0.96) + 1));
    const overflowCount = Math.max(0, wallProducts.length - northTake);
    const prevDoorX = -width * 0.5 + 1.08;
    const southLeftBound = prevDoorX + DOOR_W * 0.5 + 0.58;
    const southRightBound = width * 0.5 - 0.58;
    const southSpan = Math.max(1.0, southRightBound - southLeftBound);
    for (let i = 0; i < wallProducts.length; i++) {
      const p = wallProducts[i];
      if (i < northTake) {
        const wx = northTake === 1
          ? (northLeftBound + northRightBound) * 0.5
          : northLeftBound + 0.22 + (i / (northTake - 1)) * wSpan;
        wallPlacements.push({ product: p, x: wx, y: 1.82, z: -depth * 0.5 + 0.03, yaw: 0 });
      } else {
        // Place overflow wall panels strictly clear of the South-Left open doorway portal!
        const k = i - northTake;
        const sx = overflowCount === 1
          ? (southLeftBound + southRightBound) * 0.5
          : southLeftBound + (k / (overflowCount - 1)) * southSpan;
        wallPlacements.push({ product: p, x: sx, y: 1.80, z: depth * 0.5 - 0.03, yaw: Math.PI });
      }
    }
  }

  const isDualLaneRoom = !isJewellery && nDisp >= 40;
  const spawnX = isDualLaneRoom ? 0.0 : (isJewellery ? 1.15 : 0.78);
  const lookX = isDualLaneRoom ? 0.0 : (isJewellery ? 0.20 : 0.18);

  return {
    width,
    depth,
    isJewellery,
    doorCenterX,
    westWindows,
    eastAlcoves,
    activeIslands,
    activeCorbelShelves,
    displayPlacements,
    wallPlacements,
    entranceSpawn: {
      pos: new THREE.Vector3(spawnX, 1.60, depth * 0.5 - 0.88),
      target: new THREE.Vector3(lookX, 1.32, -depth * 0.30),
    },
    // Elevated Vault Overlook pose (compatible with ?view=mezzanine & Overlook button!)
    mezzanineSpawn: {
      pos: new THREE.Vector3(-width * 0.34, MEZZ_Y, depth * 0.5 - 0.85),
      target: new THREE.Vector3(0.32, 1.12, -depth * 0.22),
    },
    mezzanineDetailPose: {
      pos: new THREE.Vector3(width * 0.32, MEZZ_Y, depth * 0.5 - 0.95),
      target: new THREE.Vector3(-0.25, 1.15, -depth * 0.22),
    },
    overviewCam: {
      pos: new THREE.Vector3(spawnX, 1.60, depth * 0.5 - 0.88),
      target: new THREE.Vector3(lookX, 1.32, -depth * 0.30),
    },
  };
}

/**
 * Build a complete 100% PBR interactive Old Jaffa Frank Meisler Boutique Room.
 */
export function buildGalleryRoom({
  roomMeta,
  nextRoomMeta,
  prevRoomMeta = null,
  products,
  buildModelFn,
  assetVersion = '',
  onTextureReady = null,
  isMobile = false,
  isWebGL2 = true,
  msaaSamples = 4,
  isNeighbor = false,
}) {
  const mats = getArchMaterials(assetVersion, onTextureReady);
  const layout = computeBoutiqueLayout(roomMeta.id, products);
  const {
    width,
    depth,
    isJewellery,
    doorCenterX,
    westWindows,
    eastAlcoves,
    activeIslands,
    activeCorbelShelves,
    displayPlacements,
    wallPlacements,
    entranceSpawn,
    mezzanineSpawn,
    mezzanineDetailPose,
    overviewCam,
  } = layout;

  const root = new THREE.Group();
  root.name = `boutique-${roomMeta.id}`;

  const interactables = [];
  const colliders = [];
  const doorPortalMeshes = [];
  const portals = []; // Portal-culling registry: { id, targetRoomMeta, centerWorld, normalWorld, portalBox, previewGroup, triggerBox, visible }
  const ownedTextures = [];
  const ownedMaterials = [];
  const modelPromises = [];
  const isMegaRoom = displayPlacements.length > 60;

  // Map fixtureKey -> { group, collider, entries: [] } for automatic empty-fixture hiding on price filter!
  const fixtureMap = new Map();
  const registerFixture = (key, group, collider = null) => {
    fixtureMap.set(key, { group, collider, entries: [] });
  };

  const invisibleHitMat = new THREE.MeshStandardMaterial({ visible: false });
  ownedMaterials.push(invisibleHitMat);

  // 1. Warm Cream-Travertine Honed/Satin-Glazed Old Jaffa Floor Tiles (shared 1024px photographic PBR — 62cm tiles!)
  const floorMat = mats.floorTile;
  const floorGeo = new THREE.PlaneGeometry(width, depth);
  const floorUv = floorGeo.attributes.uv;
  const tileRepX = width / 1.24;
  const tileRepY = depth / 1.24;
  for (let i = 0; i < floorUv.count; i++) {
    floorUv.setXY(i, floorUv.getX(i) * tileRepX, floorUv.getY(i) * tileRepY);
  }
  floorUv.needsUpdate = true;
  const floor = new THREE.Mesh(floorGeo, floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  floor.name = 'boutique-jaffa-tile-floor';
  root.add(floor);

  // 2. Shared Hand-Troweled Whitewashed Old Jaffa Lime-Plaster Material (1024px photographic PBR + velvety lime sheen!)
  const sharedPlasterMat = mats.jaffaPlaster;

  // Build perforated wall geometry (real physical cutouts for arched windows, alcoves & open doorway portals!)
  const addPerforatedWall = (wallLen, pos, rotY, openings = []) => {
    const wg = new THREE.Group();
    wg.position.set(pos[0], 0, pos[2]);
    wg.rotation.y = rotY;

    const wallH = WALL_SPRING_H + 0.16;
    const shape = new THREE.Shape();
    shape.moveTo(-wallLen * 0.5, 0);
    shape.lineTo(wallLen * 0.5, 0);
    shape.lineTo(wallLen * 0.5, wallH);
    shape.lineTo(-wallLen * 0.5, wallH);
    shape.closePath();

    for (const op of openings) {
      const r = op.w * 0.5;
      const hole = new THREE.Path();
      const sY = Math.max(0.004, op.sillY);
      hole.moveTo(op.cx - r, sY);
      hole.lineTo(op.cx + r, sY);
      hole.lineTo(op.cx + r, op.springY);
      hole.absarc(op.cx, op.springY, r, 0, Math.PI, false);
      hole.lineTo(op.cx - r, sY);
      shape.holes.push(hole);
    }

    const geo = new THREE.ShapeGeometry(shape, 32);
    const uvAttr = geo.attributes.uv;
    for (let i = 0; i < uvAttr.count; i++) {
      uvAttr.setXY(i, (uvAttr.getX(i) + wallLen * 0.5) / 1.65, uvAttr.getY(i) / 1.65);
    }
    uvAttr.needsUpdate = true;

    const mesh = new THREE.Mesh(geo, sharedPlasterMat);
    mesh.receiveShadow = true;
    wg.add(mesh);

    // Subtle warm satin ceramic baseboard skirting broken cleanly at floor-level doorways
    const doorOpenings = openings.filter((o) => o.sillY <= 0.05).sort((a, b) => a.cx - b.cx);
    let curX = -wallLen * 0.5;
    const addSkirtSeg = (x0, x1) => {
      const segW = x1 - x0;
      if (segW < 0.08) return;
      const sk = new THREE.Mesh(new THREE.BoxGeometry(segW, 0.10, 0.024), mats.creamMolding);
      sk.position.set((x0 + x1) * 0.5, 0.05, 0.012);
      sk.receiveShadow = true;
      wg.add(sk);
    };
    for (const dop of doorOpenings) {
      addSkirtSeg(curX, dop.cx - dop.w * 0.5);
      curX = dop.cx + dop.w * 0.5;
    }
    addSkirtSeg(curX, wallLen * 0.5);

    // Wall-mounted satin-chrome gallery track-light rail cleanly above every sandstone arch & keystone (ref1.jpg!)
    const rail = new THREE.Mesh(new THREE.BoxGeometry(wallLen - 0.5, 0.026, 0.032), mats.brushedChrome);
    rail.position.set(0, 2.63, 0.065);
    wg.add(rail);

    root.add(wg);
  };

  const prevDoorCenterX = -width * 0.5 + 1.08;
  const northDoorSpringY = DOOR_SPRING_Y;
  // North wall (real open arched doorway cutout for nextRoomMeta portal!)
  addPerforatedWall(
    width,
    [0, 0, -depth * 0.5],
    0,
    nextRoomMeta ? [{ cx: doorCenterX, w: DOOR_W, sillY: 0, springY: northDoorSpringY }] : []
  );
  // South wall (real open arched doorway cutout for prevRoomMeta portal on South-Left; local +X = -worldX when rotY=PI!)
  addPerforatedWall(
    width,
    [0, 0, depth * 0.5],
    Math.PI,
    prevRoomMeta ? [{ cx: -prevDoorCenterX, w: DOOR_W, sillY: 0, springY: northDoorSpringY }] : []
  );
  // West wall (carved openings for exposed sandstone storefront windows! local +X = -worldZ when rotY=+PI/2)
  addPerforatedWall(
    depth,
    [-width * 0.5, 0, 0],
    Math.PI / 2,
    westWindows.map((w) => ({ cx: -w.z, w: w.archW, sillY: w.sillY, springY: w.springY }))
  );
  // East wall (carved openings for mirror-backed arched alcoves! local +X = +worldZ when rotY=-PI/2)
  addPerforatedWall(
    depth,
    [width * 0.5, 0, 0],
    -Math.PI / 2,
    eastAlcoves.map((a) => ({ cx: a.z, w: a.alcoveW, sillY: a.sillY, springY: a.springY }))
  );

  // Clean continuous whitewashed Mediterranean corners (matching ref1.jpg — no distracting corner wooden-looking posts!)

  // 3. Whitewashed Groin-Vaulted / Barrel-Vaulted Old Jaffa Stone Ceiling with Smooth Architectural Cove AO (ref1.jpg!)
  const vaultRise = CEILING_H - WALL_SPRING_H;
  const vaultSegs = 20;
  const vaultMat = mats.jaffaPlasterVault;

  // Build smooth longitudinal vaulted barrel ceiling mesh spanning X = [-width/2, +width/2] across full depth Z
  const vGeo = new THREE.BufferGeometry();
  const vPos = [];
  const vUv = [];
  const vCol = [];
  const vIdx = [];
  const zSlices = Math.max(6, Math.round(depth / 1.4));
  const nVaultBays = Math.max(2, Math.round(depth / 3.1));
  for (let zi = 0; zi <= zSlices; zi++) {
    const tz = zi / zSlices;
    const z = -depth * 0.5 + tz * depth;
    const endDist = Math.min(tz, 1 - tz); // subtle end-gable wall corner AO
    const endAo = 0.90 + 0.10 * Math.min(1, endDist * 4.5);
    for (let xi = 0; xi <= vaultSegs; xi++) {
      const tx = xi / vaultSegs;
      const ang = Math.PI * (1 - tx); // PI (-X wall) -> 0 (+X wall)
      const x = Math.cos(ang) * (width * 0.5);
      const archLift = Math.sin(ang);
      const bayWave = Math.abs(Math.sin(tz * Math.PI * nVaultBays));
      const y = WALL_SPRING_H + archLift * vaultRise * (0.94 + 0.06 * bayWave);
      vPos.push(x, y, z);
      vUv.push(tx * (width / 1.65), tz * (depth / 1.65));
      // Soft realistic architectural cove & transverse-bay ambient occlusion (subtle warm shadow in spring crease!)
      const springAo = 0.85 + 0.15 * Math.pow(archLift, 0.55);
      const bayAo = 0.94 + 0.06 * bayWave;
      const ao = springAo * bayAo * endAo;
      vCol.push(ao, ao * 0.992, ao * 0.978);
    }
  }
  const stride = vaultSegs + 1;
  for (let zi = 0; zi < zSlices; zi++) {
    for (let xi = 0; xi < vaultSegs; xi++) {
      const a = zi * stride + xi;
      const b = a + 1;
      const c = (zi + 1) * stride + xi;
      const d = c + 1;
      vIdx.push(a, b, c, b, d, c);
    }
  }
  vGeo.setAttribute('position', new THREE.Float32BufferAttribute(vPos, 3));
  vGeo.setAttribute('uv', new THREE.Float32BufferAttribute(vUv, 2));
  vGeo.setAttribute('color', new THREE.Float32BufferAttribute(vCol, 3));
  vGeo.setIndex(vIdx);
  vGeo.computeVertexNormals();
  const vaultMesh = new THREE.Mesh(vGeo, vaultMat);
  vaultMesh.receiveShadow = true;
  vaultMesh.name = 'boutique-jaffa-vault-ceiling';
  root.add(vaultMesh);

  // Closed arched tympanum lunettes sealing the North & South gable ends of the vault cleanly!
  const tympShape = new THREE.Shape();
  tympShape.moveTo(-width * 0.5, WALL_SPRING_H);
  for (let xi = 0; xi <= vaultSegs; xi++) {
    const ang = Math.PI * (1 - xi / vaultSegs);
    tympShape.lineTo(Math.cos(ang) * (width * 0.5), WALL_SPRING_H + Math.sin(ang) * vaultRise);
  }
  tympShape.closePath();
  const tympGeo = new THREE.ShapeGeometry(tympShape, 20);
  const tympUv = tympGeo.attributes.uv;
  for (let i = 0; i < tympUv.count; i++) {
    tympUv.setXY(i, (tympUv.getX(i) + width * 0.5) / 1.65, (tympUv.getY(i) - WALL_SPRING_H) / 1.65);
  }
  tympUv.needsUpdate = true;
  const northTymp = new THREE.Mesh(tympGeo, sharedPlasterMat);
  northTymp.position.z = -depth * 0.5;
  root.add(northTymp);
  const southTymp = new THREE.Mesh(tympGeo, sharedPlasterMat);
  southTymp.position.z = depth * 0.5;
  southTymp.rotation.y = Math.PI;
  root.add(southTymp);

  // Sculpted transverse whitewashed plaster vault ribs dividing the ceiling into intimate Old Jaffa bays (ref1.jpg!)
  for (let b = 1; b < nVaultBays; b++) {
    const rz = -depth * 0.5 + (b / nVaultBays) * depth;
    const ribPts = [];
    for (let xi = 0; xi <= 20; xi++) {
      const ang = Math.PI * (1 - xi / 20);
      ribPts.push(new THREE.Vector3(Math.cos(ang) * (width * 0.5 - 0.02), WALL_SPRING_H + Math.sin(ang) * (vaultRise - 0.05), 0));
    }
    const curve = new THREE.CatmullRomCurve3(ribPts);
    const ribMesh = new THREE.Mesh(new THREE.TubeGeometry(curve, 24, 0.085, 8, false), mats.creamTrim);
    ribMesh.scale.set(1, 1, 1.45);
    ribMesh.position.z = rz;
    root.add(ribMesh);
  }

  // Charming convex boutique corner mirror tucked high in the North-East vault corner (ref1.jpg upper center, clear of doorway sign!)
  const mirrorGrp = new THREE.Group();
  mirrorGrp.position.set(width * 0.5 - 0.30, 2.74, -depth * 0.5 + 0.30);
  mirrorGrp.lookAt(0, 1.35, 0);
  const convexMirror = new THREE.Mesh(
    new THREE.SphereGeometry(0.19, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.36),
    mats.alcoveMirror
  );
  convexMirror.rotateX(Math.PI / 2);
  mirrorGrp.add(convexMirror);
  const mirrorRim = new THREE.Mesh(new THREE.TorusGeometry(0.172, 0.011, 8, 24), mats.wroughtIron);
  mirrorRim.position.z = 0.075;
  mirrorGrp.add(mirrorRim);
  root.add(mirrorGrp);

  // 4. Mount Iconic Honey-Sandstone Storefront Window Arches + Portal-Culled Photorealistic Old Jaffa Outside Views!
  westWindows.forEach((win, wi) => {
    const built = buildSandstoneStorefrontArch(mats, win.archW, win.sillY, win.springY);
    built.group.position.set(-width * 0.5, 0, win.z);
    built.group.rotation.y = Math.PI / 2;
    root.add(built.group);
    registerFixture(`win-${wi}-upper`, built.upperShelfGroup, null);

    // Photorealistic multi-layered 3D parallax Old Jaffa alleyway / sea-overlook exterior vista (portal-culled!)
    const vistaVariant = chooseWindowVistaVariant(roomMeta.id, wi, westWindows.length);
    const vistaMat = getWindowVistaMaterial(vistaVariant, assetVersion, onTextureReady);
    const alleyGrp = buildJaffaAlleyExteriorPortal(mats, vistaMat, vistaVariant, win.archW, win.sillY, win.springY);
    alleyGrp.position.set(-width * 0.5, 0, win.z);
    alleyGrp.rotation.y = Math.PI / 2;
    root.add(alleyGrp);
    const halfW = win.archW * 0.55;
    portals.push({
      id: `jaffa-alley-${wi}`,
      kind: 'window',
      targetRoomMeta: null,
      centerLocal: new THREE.Vector3(-width * 0.5, (win.sillY + win.springY + win.archW * 0.5) * 0.5, win.z),
      normalWorld: new THREE.Vector3(1, 0, 0),
      portalBoxLocal: new THREE.Box3(
        new THREE.Vector3(-width * 0.5 - 0.5, win.sillY, win.z - halfW),
        new THREE.Vector3(-width * 0.5 + 0.15, win.springY + win.archW * 0.55, win.z + halfW)
      ),
      previewGroup: alleyGrp,
      neighborRoom: null,
      triggerBox: null,
      visible: true,
    });
  });

  // 5. Mount Deep Mirror-Backed Arched Wall Alcoves on East Wall (ref1.jpg right wall!)
  let portalUpdateFnRef = null;
  eastAlcoves.forEach((alc, ai) => {
    const built = buildMirroredArchedAlcove(mats, alc.alcoveW, alc.sillY, alc.springY, alc.shelfYs);
    built.group.position.set(width * 0.5, 0, alc.z);
    built.group.rotation.y = -Math.PI / 2;
    root.add(built.group);
    built.glassShelfGroups.forEach((sg, si) => {
      registerFixture(`alc-${ai}-glass-${si}`, sg, null);
    });
  });

  // Lightweight reflective mirror glass fallback shown ONLY while room is an adjacent neighbor (0 extra FBO VRAM!)
  let alcoveFallbackMesh = null;
  if (eastAlcoves.length > 0) {
    const fbGeo = buildCoplanarAlcoveMirrorGeometry(eastAlcoves);
    alcoveFallbackMesh = new THREE.Mesh(fbGeo, mats.alcoveMirror);
    alcoveFallbackMesh.name = 'east-alcove-mirror-fallback';
    alcoveFallbackMesh.position.set(width * 0.5 + 0.351, 0, 0);
    alcoveFallbackMesh.rotation.y = -Math.PI / 2;
    alcoveFallbackMesh.visible = Boolean(isNeighbor);
    root.add(alcoveFallbackMesh);
  }

  // Real-time coplanar planar mirror allocated ONLY while room is active (immediately disposed when demoted to neighbor!)
  let eastAlcoveMirror = null;
  const ensurePlanarMirror = (active) => {
    if (eastAlcoves.length === 0) return;
    if (active) {
      if (!eastAlcoveMirror) {
        eastAlcoveMirror = createCoplanarAlcoveMirror({
          eastAlcoves,
          planeX: width * 0.5 + 0.35,
          isMobile,
          isWebGL2,
          msaaSamples,
          getUpdatePortals: () => portalUpdateFnRef,
        });
        root.add(eastAlcoveMirror.mesh);
      }
      eastAlcoveMirror.mesh.visible = true;
      if (alcoveFallbackMesh) alcoveFallbackMesh.visible = false;
    } else {
      if (eastAlcoveMirror) {
        root.remove(eastAlcoveMirror.mesh);
        eastAlcoveMirror.dispose();
        eastAlcoveMirror = null;
      }
      if (alcoveFallbackMesh) alcoveFallbackMesh.visible = true;
    }
  };
  if (!isNeighbor) {
    ensurePlanarMirror(true);
  }

  // Curated monochrome framed atelier photographs tucked on the East plaster wall between alcoves (ref1.jpg!)
  for (let i = 0; i < eastAlcoves.length - 1; i++) {
    const midZ = (eastAlcoves[i].z + eastAlcoves[i + 1].z) * 0.5;
    const fTex = createAtelierFrameTexture(i);
    ownedTextures.push(fTex);
    const fMat = new THREE.MeshPhysicalMaterial({
      map: fTex,
      roughness: 0.42,
      metalness: 0.04,
      clearcoat: 0.85,
      clearcoatRoughness: 0.06,
      envMapIntensity: 0.72,
    });
    ownedMaterials.push(fMat);
    const frameGrp = new THREE.Group();
    frameGrp.position.set(width * 0.5 - 0.025, 2.02, midZ);
    frameGrp.rotation.y = -Math.PI / 2;
    const border = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.42, 0.022), mats.honedBasalt);
    frameGrp.add(border);
    const brassFillet = new THREE.Mesh(new THREE.BoxGeometry(0.294, 0.394, 0.004), mats.brushedBrass);
    brassFillet.position.z = 0.013;
    frameGrp.add(brassFillet);
    const art = new THREE.Mesh(new THREE.PlaneGeometry(0.278, 0.378), fMat);
    art.position.z = 0.017;
    frameGrp.add(art);
    root.add(frameGrp);
  }

  // 6. Wall-Mounted Floating Cream Corbel Shelves (auto-hide when empty under price filter!)
  for (const sh of activeCorbelShelves) {
    const sg = buildCorbelWallShelf(mats, sh.shelfW, sh.shelfD);
    sg.position.set(sh.wallX, sh.y, sh.wallZ);
    sg.rotation.y = sh.yaw;
    root.add(sg);
    registerFixture(sh.fixtureKey, sg, null);
  }

  // 7. Central Boutique Showcase Drawer Counters & Brushed-Chrome Glass Console Tables (ref1.jpg foreground!)
  for (const isl of activeIslands) {
    const grp = isl.type === 'glass'
      ? buildGlassConsoleTable(mats, isl.w, isl.h, isl.d)
      : buildDrawerShowcaseCounter(mats, isl.w, isl.h, isl.d, isl.useCarrara);
    grp.position.set(isl.x, 0, isl.z);
    grp.rotation.y = isl.yaw;
    root.add(grp);

    const col = {
      minX: isl.x - isl.w * 0.5 - 0.04,
      maxX: isl.x + isl.w * 0.5 + 0.04,
      minZ: isl.z - isl.d * 0.5 - 0.04,
      maxZ: isl.z + isl.d * 0.5 + 0.04,
      minY: 0,
      maxY: 2.2,
      label: `island-${isl.key}`,
      disabled: false,
    };
    colliders.push(col);
    registerFixture(isl.key, grp, col);
  }

  // 8. Open Old Jaffa Stone Archway Portals (North-Right -> nextRoom, South-Left -> prevRoom) connecting REAL adjacent rooms!
  let doorPortalMesh = null;
  let northPortal = null;
  let southPortal = null;
  let northFarCap = null;
  let southFarCap = null;
  if (nextRoomMeta) {
    const nextArch = buildBoutiquePortalArchway(
      mats,
      nextRoomMeta.label,
      `${nextRoomMeta.wingLabel} · WALK OR CLICK THROUGH`,
      ownedTextures,
      ownedMaterials
    );
    nextArch.position.set(doorCenterX, 0, -depth * 0.5);
    root.add(nextArch);

    northFarCap = buildFarArchwayVestibuleCap(mats, floorMat, sharedPlasterMat);
    northFarCap.position.set(doorCenterX, 0, -depth * 0.5);
    root.add(northFarCap);

    doorPortalMesh = new THREE.Mesh(new THREE.BoxGeometry(DOOR_W + 0.14, DOOR_H + 0.12, 0.24), invisibleHitMat);
    doorPortalMesh.position.set(doorCenterX, DOOR_H * 0.5, -depth * 0.5 + 0.08);
    doorPortalMesh.userData.doorTargetRoom = nextRoomMeta;
    doorPortalMesh.userData.doorSide = 'north';
    root.add(doorPortalMesh);
    doorPortalMeshes.push(doorPortalMesh);

    northPortal = {
      id: `portal-next-${nextRoomMeta.id}`,
      kind: 'doorway',
      side: 'north',
      targetRoomMeta: nextRoomMeta,
      centerLocal: new THREE.Vector3(doorCenterX, DOOR_H * 0.5, -depth * 0.5),
      normalWorld: new THREE.Vector3(0, 0, 1),
      portalBoxLocal: new THREE.Box3(
        new THREE.Vector3(doorCenterX - DOOR_W * 0.58, 0, -depth * 0.5 - 0.35),
        new THREE.Vector3(doorCenterX + DOOR_W * 0.58, DOOR_H + 0.15, -depth * 0.5 + 0.25)
      ),
      previewGroup: northFarCap,
      farCap: northFarCap,
      neighborRoom: null,
      thresholdZ: -depth * 0.5 - WALL_THICK * 0.5,
      doorCenterX,
      visible: true,
    };
    portals.push(northPortal);
  }

  if (prevRoomMeta) {
    const prevArch = buildBoutiquePortalArchway(
      mats,
      prevRoomMeta.label,
      `${prevRoomMeta.wingLabel} · WALK OR CLICK THROUGH`,
      ownedTextures,
      ownedMaterials
    );
    prevArch.position.set(prevDoorCenterX, 0, depth * 0.5);
    prevArch.rotation.y = Math.PI;
    root.add(prevArch);

    southFarCap = buildFarArchwayVestibuleCap(mats, floorMat, sharedPlasterMat);
    southFarCap.position.set(prevDoorCenterX, 0, depth * 0.5);
    southFarCap.rotation.y = Math.PI;
    root.add(southFarCap);

    const prevHit = new THREE.Mesh(new THREE.BoxGeometry(DOOR_W + 0.14, DOOR_H + 0.12, 0.24), invisibleHitMat);
    prevHit.position.set(prevDoorCenterX, DOOR_H * 0.5, depth * 0.5 - 0.08);
    prevHit.userData.doorTargetRoom = prevRoomMeta;
    prevHit.userData.doorSide = 'south';
    root.add(prevHit);
    doorPortalMeshes.push(prevHit);

    southPortal = {
      id: `portal-prev-${prevRoomMeta.id}`,
      kind: 'doorway',
      side: 'south',
      targetRoomMeta: prevRoomMeta,
      centerLocal: new THREE.Vector3(prevDoorCenterX, DOOR_H * 0.5, depth * 0.5),
      normalWorld: new THREE.Vector3(0, 0, -1),
      portalBoxLocal: new THREE.Box3(
        new THREE.Vector3(prevDoorCenterX - DOOR_W * 0.58, 0, depth * 0.5 - 0.25),
        new THREE.Vector3(prevDoorCenterX + DOOR_W * 0.58, DOOR_H + 0.15, depth * 0.5 + 0.35)
      ),
      previewGroup: southFarCap,
      farCap: southFarCap,
      neighborRoom: null,
      thresholdZ: depth * 0.5 + WALL_THICK * 0.5,
      doorCenterX: prevDoorCenterX,
      visible: true,
    };
    portals.push(southPortal);
  }

  // 9. Place Every Sculpture on Its Curated Boutique Fixture (Batched Instanced Columns/Pedestals/Risers!)
  const unitBoxGeo = new THREE.BoxGeometry(1, 1, 1);
  const unitCylGeo = new THREE.CylinderGeometry(0.5, 0.5, 1, 20);
  const unitPlaneGeo = new THREE.PlaneGeometry(1, 1);

  // Use room-scoped cached plaque materials (pre-baked during idle time -> ~0 ms plaque cost on room click!)
  const getSharedLabelMaterial = (product) => getOrCreateRoomLabelMaterial(roomMeta.id, product);

  // Separate freestanding column placements for ultra-fast InstancedMesh batching (identical price-filter hiding!)
  const roundCols = [];
  const squareCols = [];
  const drawerCols = [];
  for (const pl of displayPlacements) {
    if (pl.kind === 'column') {
      if (pl.standStyle === 'round') roundCols.push(pl);
      else if (pl.standStyle === 'drawer') drawerCols.push(pl);
      else squareCols.push(pl);
    }
  }

  const instancedMeshes = [];
  const hiddenInstMatrix = new THREE.Matrix4().compose(
    new THREE.Vector3(0, -200, 0),
    new THREE.Quaternion(),
    new THREE.Vector3(0, 0, 0)
  );

  // Per-entry instanced stand record: entry.instStand = [{ im, index, savedMat }, ...]
  const entryInstRecords = new Map();
  const addInstRecord = (pl, im, index, mat) => {
    if (!entryInstRecords.has(pl)) entryInstRecords.set(pl, []);
    entryInstRecords.get(pl).push({ im, index, savedMat: mat.clone() });
  };

  const tmpMat = new THREE.Matrix4();
  const tmpPos = new THREE.Vector3();
  const tmpQuat = new THREE.Quaternion();
  const tmpScale = new THREE.Vector3();
  const yAxis = new THREE.Vector3(0, 1, 0);

  // Batch A: Round Classical Cream-White Columns (ref1.jpg right wall & ref2.jpg left!)
  if (roundCols.length > 0) {
    const n = roundCols.length;
    const imBase = new THREE.InstancedMesh(unitCylGeo, mats.creamMolding, n);
    const imBaseRing = new THREE.InstancedMesh(unitCylGeo, mats.creamLacquer, n);
    const imShaft = new THREE.InstancedMesh(unitCylGeo, mats.creamLacquer, n);
    const imCapMold = new THREE.InstancedMesh(unitCylGeo, mats.creamMolding, n);
    const imTopBlk = new THREE.InstancedMesh(unitCylGeo, mats.blackGraniteTop, n);
    const imTopCar = new THREE.InstancedMesh(unitCylGeo, mats.carraraTop, n);
    imBase.castShadow = !isMegaRoom;
    imBase.receiveShadow = true;
    imShaft.castShadow = !isMegaRoom;
    imShaft.receiveShadow = true;
    imCapMold.castShadow = !isMegaRoom;
    imTopBlk.castShadow = !isMegaRoom;
    imTopCar.castShadow = !isMegaRoom;
    imTopBlk.receiveShadow = true;
    imTopCar.receiveShadow = true;

    const grpBatches = [imBase, imBaseRing, imShaft, imCapMold, imTopBlk, imTopCar];
    for (const im of grpBatches) {
      im.frustumCulled = false;
      instancedMeshes.push(im);
      root.add(im);
    }

    roundCols.forEach((pl, i) => {
      const { x, y: h, z, yaw, plinthW, useCarrara } = pl;
      const w = plinthW || 0.38;
      tmpQuat.setFromAxisAngle(yAxis, yaw);
      const put = (im, py, sx, sy, sz) => {
        tmpPos.set(x, py, z);
        tmpScale.set(sx, sy, sz);
        tmpMat.compose(tmpPos, tmpQuat, tmpScale);
        im.setMatrixAt(i, tmpMat);
        addInstRecord(pl, im, i, tmpMat);
      };
      put(imBase, 0.03, w + 0.03, 0.06, w + 0.03);
      put(imBaseRing, 0.075, w - 0.02, 0.03, w - 0.02);
      put(imShaft, 0.09 + (h - 0.16) * 0.5, w - 0.09, h - 0.16, w - 0.09);
      put(imCapMold, h - 0.048, w + 0.01, 0.044, w + 0.01);
      if (useCarrara) {
        put(imTopCar, h - 0.013, w + 0.03, 0.026, w + 0.03);
        imTopBlk.setMatrixAt(i, hiddenInstMatrix);
      } else {
        put(imTopBlk, h - 0.013, w + 0.03, 0.026, w + 0.03);
        imTopCar.setMatrixAt(i, hiddenInstMatrix);
      }
    });
    for (const im of grpBatches) im.instanceMatrix.needsUpdate = true;
  }

  // Batch B: Tapered Square Cream Boutique Pedestals (ref1.jpg mid-left & ref2.jpg right!)
  if (squareCols.length > 0) {
    const n = squareCols.length;
    const imBase = new THREE.InstancedMesh(unitBoxGeo, mats.creamMolding, n);
    const imStep = new THREE.InstancedMesh(unitBoxGeo, mats.creamLacquer, n);
    const imShaft = new THREE.InstancedMesh(unitBoxGeo, mats.creamLacquer, n);
    const imCrown = new THREE.InstancedMesh(unitBoxGeo, mats.creamMolding, n);
    const imTopBlk = new THREE.InstancedMesh(unitBoxGeo, mats.blackGraniteTop, n);
    const imTopCar = new THREE.InstancedMesh(unitBoxGeo, mats.carraraTop, n);
    imBase.castShadow = !isMegaRoom;
    imBase.receiveShadow = true;
    imShaft.castShadow = !isMegaRoom;
    imShaft.receiveShadow = true;
    imCrown.castShadow = !isMegaRoom;
    imTopBlk.castShadow = !isMegaRoom;
    imTopCar.castShadow = !isMegaRoom;
    imTopBlk.receiveShadow = true;
    imTopCar.receiveShadow = true;

    const grpBatches = [imBase, imStep, imShaft, imCrown, imTopBlk, imTopCar];
    for (const im of grpBatches) {
      im.frustumCulled = false;
      instancedMeshes.push(im);
      root.add(im);
    }

    squareCols.forEach((pl, i) => {
      const { x, y: h, z, yaw, plinthW, useCarrara } = pl;
      const w = plinthW || 0.38;
      tmpQuat.setFromAxisAngle(yAxis, yaw);
      const put = (im, py, sx, sy, sz) => {
        tmpPos.set(x, py, z);
        tmpScale.set(sx, sy, sz);
        tmpMat.compose(tmpPos, tmpQuat, tmpScale);
        im.setMatrixAt(i, tmpMat);
        addInstRecord(pl, im, i, tmpMat);
      };
      put(imBase, 0.028, w + 0.04, 0.056, w + 0.04);
      put(imStep, 0.072, w - 0.01, 0.034, w - 0.01);
      put(imShaft, 0.09 + (h - 0.17) * 0.5, w - 0.06, h - 0.17, w - 0.06);
      put(imCrown, h - 0.052, w + 0.02, 0.052, w + 0.02);
      if (useCarrara) {
        put(imTopCar, h - 0.013, w + 0.045, 0.026, w + 0.045);
        imTopBlk.setMatrixAt(i, hiddenInstMatrix);
      } else {
        put(imTopBlk, h - 0.013, w + 0.045, 0.026, w + 0.045);
        imTopCar.setMatrixAt(i, hiddenInstMatrix);
      }
    });
    for (const im of grpBatches) im.instanceMatrix.needsUpdate = true;
  }

  // Batch C: Individual Corner Cream Drawer Plinths (1-to-1 per piece, hides cleanly!)
  const drawerPlinthGroups = new Map();
  for (const pl of drawerCols) {
    const w = pl.plinthW || 0.48;
    const dg = buildDrawerShowcaseCounter(mats, w, pl.y, w * 0.92, pl.useCarrara);
    dg.position.set(pl.x, 0, pl.z);
    dg.rotation.y = pl.yaw;
    root.add(dg);
    drawerPlinthGroups.set(pl, dg);
  }

  // Build every display sculpture + its boutique price card + individual display riser + focus pose
  for (let i = 0; i < displayPlacements.length; i++) {
    const pl = displayPlacements[i];
    const { product, x, y, z, yaw, kind, plinthW, isHero, fixtureKey } = pl;

    const plinthGroup = new THREE.Group();
    plinthGroup.position.set(x, 0, z);
    plinthGroup.rotation.y = yaw;

    // For individual drawer columns, parent the drawer cabinet directly into plinthGroup (disappears automatically!)
    const ownDrawer = drawerPlinthGroups.get(pl);
    if (ownDrawer) {
      root.remove(ownDrawer);
      ownDrawer.position.set(0, 0, 0);
      ownDrawer.rotation.y = 0;
      plinthGroup.add(ownDrawer);
    }

    // Sleek black-granite jewelry display pad strictly for miniature jewellery pieces on glass
    // (sculptures already have their own Frank Meisler bases and sit directly on granite/marble/glass surfaces!)
    let ySurface = y;
    let displayPad = null;
    const footW = Math.max((product.dimensions_cm?.width || 12) / 100, 0.07);
    const footL = Math.max((product.dimensions_cm?.length || 10) / 100, 0.07);
    const hM = Math.max((product.dimensions_cm?.height || 15) / 100, 0.12);
    if (isJewellery && (kind === 'island-item' || kind === 'alcove-glass' || kind === 'window-upper')) {
      const padW = Math.min(0.14, Math.max(0.09, footW + 0.03));
      const padD = Math.min(0.13, Math.max(0.09, footL + 0.03));
      const padH = 0.012;
      displayPad = new THREE.Mesh(unitBoxGeo, mats.blackGraniteTop);
      displayPad.scale.set(padW, padH, padD);
      displayPad.position.set(0, y + padH * 0.5, 0);
      displayPad.receiveShadow = true;
      plinthGroup.add(displayPad);
      ySurface = y + padH;
    }

    // Invisible pedestal occluder for column stands
    let plinthOccluder = null;
    if (kind === 'column') {
      const pw = plinthW || 0.38;
      plinthOccluder = new THREE.Mesh(unitBoxGeo, invisibleHitMat);
      plinthOccluder.scale.set(pw + 0.02, y, pw + 0.02);
      plinthOccluder.position.y = y * 0.5;
      plinthGroup.add(plinthOccluder);
    }

    // Crisp PBR boutique price card with metallic brushed-brass backing bezel (hides cleanly with price filter!)
    const labelMat = getSharedLabelMaterial(product);
    const labelGroup = new THREE.Group();
    let cardW = 0.155;
    let cardH = 0.048;
    const defaultTilt = kind === 'column' ? -0.14 : (isJewellery ? -0.45 : -0.42);
    const maxSurfaceHalfD = pl.surfaceHalfD
      || (kind === 'island-item' ? 0.31 : kind === 'window-lower' ? 0.24 : kind === 'alcove-sill' ? 0.175 : kind === 'alcove-glass' ? 0.155 : kind === 'corbel-shelf' ? 0.145 : 0.14);
    const baseCardZ = kind === 'island-item'
      ? Math.min(maxSurfaceHalfD - 0.025, footL * 0.5 + 0.065)
      : Math.min(maxSurfaceHalfD - 0.015, footL * 0.5 + 0.05);
    if (kind === 'column') {
      const pw = plinthW || 0.38;
      cardW = Math.min(pw * 0.56, 0.20);
      cardH = 0.062;
      labelGroup.position.set(0, y - 0.105, pw * 0.5 + 0.011);
      labelGroup.rotation.x = defaultTilt;
    } else if (isJewellery) {
      cardW = 0.095;
      cardH = 0.030;
      labelGroup.position.set(0, y + 0.016, 0.072);
      labelGroup.rotation.x = defaultTilt;
    } else {
      cardW = 0.155;
      cardH = 0.048;
      labelGroup.position.set(0, y + 0.022, baseCardZ);
      labelGroup.rotation.x = defaultTilt;
    }
    const brassBezel = new THREE.Mesh(unitBoxGeo, mats.brushedBrass);
    brassBezel.scale.set(cardW + 0.008, cardH + 0.008, 0.004);
    brassBezel.position.set(0, 0, -0.003);
    labelGroup.add(brassBezel);
    const labelMesh = new THREE.Mesh(unitPlaneGeo, labelMat);
    labelMesh.scale.set(cardW, cardH, 1);
    labelMesh.position.set(0, 0, 0.0005);
    labelGroup.add(labelMesh);
    plinthGroup.add(labelGroup);

    // Dynamic post-load fitter: once actual GLB bounds attach, ensure zero plaque-to-sculpture clipping & zero jewelry-pad overhang!
    const fitPlaqueAndPadToActualBounds = (actualSize) => {
      if (!actualSize) return;
      if (displayPad) {
        const maxPadW = kind === 'island-item' ? 0.24 : 0.22;
        const maxPadD = Math.min(0.22, maxSurfaceHalfD * 1.65);
        displayPad.scale.x = Math.min(maxPadW, Math.max(displayPad.scale.x, actualSize.x + 0.022));
        displayPad.scale.z = Math.min(maxPadD, Math.max(displayPad.scale.z, actualSize.z + 0.022));
      }
      if (kind !== 'column') {
        const frontZ = Math.max(actualSize.z * 0.5, displayPad ? displayPad.scale.z * 0.5 : 0);
        const plaqueBackClear = (cardH + 0.008) * 0.5 * Math.sin(Math.abs(defaultTilt)) + 0.012;
        const desiredZ = frontZ + plaqueBackClear + (isJewellery ? 0.010 : 0.018);
        const maxTopLipZ = maxSurfaceHalfD - (isJewellery ? 0.010 : 0.020);
        if (desiredZ <= maxTopLipZ) {
          labelGroup.position.set(0, y + (isJewellery ? 0.016 : 0.022), Math.max(baseCardZ, desiredZ));
          labelGroup.rotation.x = defaultTilt;
        } else {
          // Deep sculpture near shelf/counter front edge: mount plaque cleanly on the front lip rail strictly below ySurface -> 0 clipping!
          const railZ = Math.max(maxSurfaceHalfD + 0.012, frontZ + 0.014);
          labelGroup.position.set(0, y - (cardH * 0.5 + 0.006), Math.min(railZ, maxSurfaceHalfD + 0.024));
          labelGroup.rotation.x = -0.16;
        }
      }
    };

    // Real Blender-built .glb sculpture sitting flush on ySurface!
    const distFromEntrance = Math.hypot(x - entranceSpawn.pos.x, z - entranceSpawn.pos.z);
    const sculpture = buildModelFn(product, { priority: Math.round(distFromEntrance * 10) + (isHero ? 0 : 15) });
    sculpture.position.y = ySurface;
    sculpture.userData.castShadow = !isMegaRoom || isHero;
    if (isMegaRoom) {
      sculpture.traverse((o) => {
        if (o.isMesh) o.castShadow = isHero;
      });
    }
    if (sculpture.userData?.readyPromise) {
      modelPromises.push(sculpture.userData.readyPromise);
    }
    plinthGroup.add(sculpture);

    // Tight invisible click/hover fallback hitbox covering the sculpture
    const hitW = Math.max(footW * 1.15, isJewellery ? 0.11 : 0.18);
    const hitD = Math.max(footL * 1.15, isJewellery ? 0.11 : 0.18);
    const hitH = Math.max(hM + 0.04, isJewellery ? 0.12 : 0.18);
    const hitMesh = new THREE.Mesh(unitBoxGeo, invisibleHitMat);
    hitMesh.scale.set(hitW, hitH, hitD);
    hitMesh.position.y = ySurface + hitH * 0.5 - 0.01;
    plinthGroup.add(hitMesh);

    root.add(plinthGroup);

    // Individual floor collider ONLY for freestanding floor columns/drawers (islands have their own shared collider!)
    let plinthCollider = null;
    if (kind === 'column') {
      const halfP = (plinthW || 0.38) * 0.5 + 0.02;
      plinthCollider = {
        minX: x - halfP,
        maxX: x + halfP,
        minZ: z - halfP,
        maxZ: z + halfP,
        minY: 0,
        maxY: 2.2,
        label: product.name,
        productId: product.id,
        disabled: false,
      };
      colliders.push(plinthCollider);
    }

    // Ergonomic boutique close-up focus pose (right in front of sculpture in open shop aisle!)
    const viewDist = Math.max(
      isJewellery ? 0.36 : 0.56,
      Math.min(1.38, Math.max(hM, footW) * 2.25 + 0.34)
    );
    const fwd = new THREE.Vector3(Math.sin(yaw), 0, Math.cos(yaw));
    const right = new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw));
    const focusTarget = new THREE.Vector3(x, ySurface + hM * 0.48, z);
    const rawFocusY = Math.min(1.86, Math.max(1.16, ySurface + hM * 0.56 + 0.10));
    const focusPos = new THREE.Vector3(x, rawFocusY, z)
      .addScaledVector(fwd, viewDist)
      .addScaledVector(right, viewDist * 0.10);
    // Keep focusPos cleanly inside the cozy boutique room walls
    focusPos.x = Math.max(-width * 0.5 + 0.52, Math.min(width * 0.5 - 0.52, focusPos.x));
    focusPos.z = Math.max(-depth * 0.5 + 0.52, Math.min(depth * 0.5 - 0.52, focusPos.z));

    const entry = {
      hitMesh,
      labelMesh,
      plinthPickMeshes: plinthOccluder ? [plinthOccluder, labelMesh, brassBezel] : [labelMesh, brassBezel],
      isWallMounted: false,
      instStandRecords: entryInstRecords.get(pl) || null,
      collider: plinthCollider,
      priceHidden: false,
      product,
      sculpture,
      plinthGroup,
      revolveTarget: sculpture.userData?.revolveTarget || null,
      focusPos,
      focusTarget,
      goldCollar: null,
      onModelBoundsReady: fitPlaqueAndPadToActualBounds,
    };
    sculpture.userData.entryRef = entry;
    if (sculpture.userData?.actualSize) {
      fitPlaqueAndPadToActualBounds(sculpture.userData.actualSize);
    }
    hitMesh.userData.interactable = entry;
    interactables.push(entry);

    if (fixtureKey && fixtureMap.has(fixtureKey)) {
      fixtureMap.get(fixtureKey).entries.push(entry);
    }
  }

  // 10. Place Wall-Mounted Sculptures / Relief Panels on Dedicated Plaster Bays
  for (const wp of wallPlacements) {
    const { product, x, y, z, yaw } = wp;
    const hM = Math.max((product.dimensions_cm?.height || 35) / 100, 0.12);
    const wM = Math.max((product.dimensions_cm?.width || 35) / 100, 0.12);
    const lM = Math.max((product.dimensions_cm?.length || 4) / 100, 0.02);

    const mountGroup = new THREE.Group();
    mountGroup.position.set(x, y, z);
    mountGroup.rotation.y = yaw;

    const distFromEntrance = Math.hypot(x - entranceSpawn.pos.x, z - entranceSpawn.pos.z);
    const sculpture = buildModelFn(product, { priority: Math.round(distFromEntrance * 10) + 10 });
    sculpture.position.set(0, -hM * 0.5, lM * 0.5 + 0.01);
    if (sculpture.userData?.readyPromise) {
      modelPromises.push(sculpture.userData.readyPromise);
    }
    mountGroup.add(sculpture);

    // Slim satin-chrome boutique picture light bar above wall work
    const barW = Math.min(wM * 0.72, 0.40);
    const picBar = new THREE.Mesh(new THREE.CylinderGeometry(0.010, 0.010, barW, 12), mats.brushedChrome);
    picBar.rotation.z = Math.PI / 2;
    picBar.position.set(0, hM * 0.5 + 0.12, 0.14);
    mountGroup.add(picBar);
    const picBulb = new THREE.Mesh(new THREE.BoxGeometry(barW * 0.84, 0.005, 0.008), mats.bulbEmitter);
    picBulb.position.set(0, hM * 0.5 + 0.110, 0.135);
    mountGroup.add(picBulb);
    const picArm = new THREE.Mesh(new THREE.BoxGeometry(0.014, 0.014, 0.14), mats.brushedChrome);
    picArm.position.set(0, hM * 0.5 + 0.12, 0.07);
    mountGroup.add(picArm);

    const labelMat = getSharedLabelMaterial(product);
    const wallLabelGroup = new THREE.Group();
    wallLabelGroup.position.set(0, -hM * 0.5 - 0.11, 0.018);
    const wallBrassBezel = new THREE.Mesh(unitBoxGeo, mats.brushedBrass);
    wallBrassBezel.scale.set(0.210, 0.072, 0.005);
    wallBrassBezel.position.set(0, 0, -0.0035);
    wallLabelGroup.add(wallBrassBezel);
    const labelMesh = new THREE.Mesh(unitPlaneGeo, labelMat);
    labelMesh.scale.set(0.20, 0.062, 1);
    labelMesh.position.set(0, 0, 0.0005);
    wallLabelGroup.add(labelMesh);
    mountGroup.add(wallLabelGroup);

    const hitMesh = new THREE.Mesh(unitBoxGeo, invisibleHitMat);
    hitMesh.scale.set(Math.max(wM + 0.10, 0.28), Math.max(hM + 0.14, 0.28), Math.max(lM + 0.12, 0.14));
    hitMesh.position.set(0, 0, lM * 0.5 + 0.02);
    mountGroup.add(hitMesh);

    root.add(mountGroup);

    const normal = new THREE.Vector3(Math.sin(yaw), 0, Math.cos(yaw));
    const viewDist = Math.max(0.68, Math.max(wM, hM) * 1.60 + 0.25);
    const focusTarget = new THREE.Vector3(x, y, z).addScaledVector(normal, lM * 0.5);
    const focusPos = focusTarget.clone().addScaledVector(normal, viewDist).add(new THREE.Vector3(0, 0.02, 0));

    const entry = {
      hitMesh,
      labelMesh,
      plinthPickMeshes: [labelMesh, wallBrassBezel, picBar, picArm],
      isWallMounted: true,
      instStandRecords: null,
      collider: null,
      priceHidden: false,
      product,
      sculpture,
      plinthGroup: mountGroup,
      revolveTarget: null,
      focusPos,
      focusTarget,
      goldCollar: picBar,
    };
    sculpture.userData.entryRef = entry;
    hitMesh.userData.interactable = entry;
    interactables.push(entry);
  }

  // 11. Instanced Satin-Chrome Gallery Track Spotlights along the Perimeter Track Rails (ref1.jpg!)
  const spotCoords = [];
  const wallSpotsZ = Math.max(4, Math.round(depth / 1.35));
  for (let i = 0; i < wallSpotsZ; i++) {
    const sz = -depth * 0.5 + 0.8 + (i / Math.max(1, wallSpotsZ - 1)) * (depth - 1.6);
    // Keep West spotlights clear of sandstone storefront arch keystones so carved stone rosettes stay 100% visible!
    if (westWindows.every((w) => Math.abs(sz - w.z) > 0.42)) {
      spotCoords.push([-width * 0.5 + 0.14, 2.61, sz, 0.55, 0]);
    }
    spotCoords.push([width * 0.5 - 0.14, 2.61, sz, -0.55, 0]);
  }
  const wallSpotsX = Math.max(3, Math.round(width / 1.45));
  for (let i = 0; i < wallSpotsX; i++) {
    const sx = -width * 0.5 + 0.85 + (i / Math.max(1, wallSpotsX - 1)) * (width - 1.7);
    spotCoords.push([sx, 2.61, -depth * 0.5 + 0.14, 0, -0.50]);
  }
  if (spotCoords.length > 0) {
    const canGeo = new THREE.CylinderGeometry(0.032, 0.044, 0.11, 12);
    const cobGeo = new THREE.CircleGeometry(0.032, 12);
    const imCan = new THREE.InstancedMesh(canGeo, mats.brushedChrome, spotCoords.length);
    const imCob = new THREE.InstancedMesh(cobGeo, mats.bulbEmitter, spotCoords.length);
    imCan.frustumCulled = false;
    imCob.frustumCulled = false;
    const euler = new THREE.Euler();
    const sOne = new THREE.Vector3(1, 1, 1);
    spotCoords.forEach(([sx, sy, sz, rz, rx], idx) => {
      euler.set(rx, 0, rz);
      tmpQuat.setFromEuler(euler);
      tmpPos.set(sx, sy - 0.06, sz);
      tmpMat.compose(tmpPos, tmpQuat, sOne);
      imCan.setMatrixAt(idx, tmpMat);

      euler.set(rx + Math.PI / 2, 0, rz);
      tmpQuat.setFromEuler(euler);
      tmpPos.set(sx - Math.sin(rz) * 0.056, sy - 0.112, sz + Math.sin(rx) * 0.056);
      tmpMat.compose(tmpPos, tmpQuat, sOne);
      imCob.setMatrixAt(idx, tmpMat);
    });
    imCan.instanceMatrix.needsUpdate = true;
    imCob.instanceMatrix.needsUpdate = true;
    instancedMeshes.push(imCan, imCob);
    root.add(imCan, imCob);
  }

  // 12. Room Lighting Layout Descriptor (driven by constant-count scene-level lightRig in main.js -> ZERO shader recompiles & seamless threshold lighting!)
  const lightLayout = {
    keyPos: [-width * 0.38, CEILING_H + 1.8, depth * 0.22],
    shSpan: Math.max(width, depth) * 0.65,
    spotDefs: [
      // East alcove & column parade warm light cone
      [width * 0.5 - 0.55, 2.58, -depth * 0.08, width * 0.5, 1.22, -depth * 0.14, 22.0, 0.74],
      // Center foreground showcase island & West sandstone storefront arch
      [-width * 0.10, 2.66, depth * 0.12, -width * 0.28, 1.02, -depth * 0.04, 24.0, 0.78],
    ],
    washPoints: [
      [width * 0.5 - 0.38, 2.48, depth * 0.16, 0xffdea4, 11.5],
      [-width * 0.16, 2.48, -depth * 0.5 + 0.42, 0xffe2ae, 11.5],
    ],
  };

  // Real-time World-Offset-Aware Frustum + Front-Face Portal Culling Engine
  // (renders ONLY windows & real adjoining rooms visible through open archways!)
  const _pFrustum = new THREE.Frustum();
  const _pProj = new THREE.Matrix4();
  const _pToCam = new THREE.Vector3();
  const _pCenterW = new THREE.Vector3();
  const _pBoxW = new THREE.Box3();
  const updatePortals = (camera) => {
    if (!camera || !portals.length) return false;
    camera.updateMatrixWorld();
    _pProj.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    _pFrustum.setFromProjectionMatrix(_pProj);

    const off = root.position;
    let changed = false;
    for (let i = 0; i < portals.length; i++) {
      const p = portals[i];
      _pCenterW.copy(p.centerLocal).add(off);
      _pBoxW.copy(p.portalBoxLocal).translate(off);
      _pToCam.subVectors(camera.position, _pCenterW);
      const isDoor = p.kind === 'doorway';
      // Keep doorway neighbor visible while crossing right inside the stone throat too!
      const nearDoor = isDoor && _pToCam.lengthSq() < 1.96;
      const frontSide = nearDoor || _pToCam.dot(p.normalWorld) > (isDoor ? -0.55 : -0.35);
      const inFrustum = nearDoor || (frontSide && _pFrustum.intersectsBox(_pBoxW));
      if (p.visible !== inFrustum) {
        p.visible = inFrustum;
        changed = true;
      }
      if (p.neighborRoom) {
        if (p.farCap) p.farCap.visible = false;
        if (p.neighborRoom.root.visible !== inFrustum) {
          p.neighborRoom.root.visible = inFrustum;
          changed = true;
        }
        if (inFrustum && p.neighborRoom.updatePortals) {
          p.neighborRoom.updatePortals(camera);
        }
      } else if (p.previewGroup) {
        const capVis = inFrustum && !p.sharedWallMounted;
        if (p.previewGroup.visible !== capVis) {
          p.previewGroup.visible = capVis;
          changed = true;
        }
      }
    }
    return changed;
  };
  portalUpdateFnRef = updatePortals;

  const attachNeighborPortal = (side, neighborRoom) => {
    const p = side === 'north' ? northPortal : southPortal;
    if (!p) return;
    p.neighborRoom = neighborRoom || null;
    p.sharedWallMounted = Boolean(neighborRoom);
    if (p.farCap) p.farCap.visible = !neighborRoom;
  };

  const setDoorwaySharedMounted = (side, mounted) => {
    const p = side === 'north' ? northPortal : southPortal;
    if (!p) return;
    p.sharedWallMounted = Boolean(mounted);
    if (p.farCap) p.farCap.visible = !mounted && !p.neighborRoom;
  };

  const getPortalStats = () => {
    let visiblePortals = 0;
    const list = portals.map((p) => {
      if (p.visible) visiblePortals++;
      return {
        id: p.id,
        kind: p.kind,
        visible: p.visible,
        realNeighborMounted: Boolean(p.neighborRoom),
        targetRoom: p.targetRoomMeta?.id || 'exterior-alley',
      };
    });
    return {
      totalPortals: portals.length,
      visiblePortals,
      culledPortals: portals.length - visiblePortals,
      portals: list,
    };
  };

  function getFloorY() {
    return 0;
  }

  const doorInfo = {
    wallThick: WALL_THICK,
    north: nextRoomMeta
      ? { centerX: doorCenterX, z: -depth * 0.5, width: DOOR_W, height: DOOR_H, targetRoomMeta: nextRoomMeta }
      : null,
    south: prevRoomMeta
      ? { centerX: prevDoorCenterX, z: depth * 0.5, width: DOOR_W, height: DOOR_H, targetRoomMeta: prevRoomMeta }
      : null,
  };

  const bounds = {
    minX: -width * 0.5 + 0.42,
    maxX: width * 0.5 - 0.42,
    minY: 0.28,
    maxY: CEILING_H - 0.45,
    minZ: -depth * 0.5 + 0.42,
    maxZ: depth * 0.5 - 0.42,
    doorways: [
      nextRoomMeta ? { side: 'north', centerX: doorCenterX, halfW: DOOR_W * 0.5 - 0.24, wallZ: -depth * 0.5 } : null,
      prevRoomMeta ? { side: 'south', centerX: prevDoorCenterX, halfW: DOOR_W * 0.5 - 0.24, wallZ: depth * 0.5 } : null,
    ].filter(Boolean),
  };

  const readyPromise = Promise.all(modelPromises);

  let isActiveRoom = !isNeighbor;
  const setActiveMode = (active) => {
    isActiveRoom = Boolean(active);
    ensurePlanarMirror(isActiveRoom);
    // Active room casts clean shadows from columns/counters; neighbor rooms skip shadow-casting to save shadow pass cost
    const allowColShadow = isActiveRoom && !isMegaRoom;
    for (const im of instancedMeshes) {
      if (im.material === mats.creamMolding || im.material === mats.creamLacquer || im.material === mats.blackGraniteTop || im.material === mats.carraraTop) {
        im.castShadow = allowColShadow;
      }
    }
    if (!isActiveRoom) {
      // Clear neighbor attachments so a demoted room never holds stale pointers
      if (northPortal) northPortal.neighborRoom = null;
      if (southPortal) southPortal.neighborRoom = null;
    }
  };

  return {
    roomId: roomMeta.id,
    roomMeta,
    nextRoomMeta,
    prevRoomMeta,
    root,
    width,
    depth,
    isMegaRoom,
    bounds,
    doorInfo,
    colliders,
    getFloorY,
    entranceSpawn,
    mezzanineSpawn,
    mezzanineDetailPose,
    overviewCam,
    interactables,
    doorPortalMesh,
    doorPortalMeshes,
    portals,
    lightLayout,
    updatePortals,
    attachNeighborPortal,
    setDoorwaySharedMounted,
    setActiveMode,
    get isActiveRoom() { return isActiveRoom; },
    getPortalStats,
    renderMirrors: (renderer, scene, camera) => (eastAlcoveMirror ? eastAlcoveMirror.render(renderer, scene, camera) : false),
    getMirrorStats: () => (eastAlcoveMirror ? eastAlcoveMirror.getStats() : null),
    readyPromise,
    applyPriceVisibility(isVisibleFn) {
      let visibleCount = 0;
      const dirtyInstMeshes = new Set();
      for (let idx = 0; idx < interactables.length; idx++) {
        const entry = interactables[idx];
        const vis = Boolean(isVisibleFn(entry.product, entry));
        if (vis) visibleCount++;
        const prevHidden = Boolean(entry.priceHidden);
        entry.priceHidden = !vis;
        if (entry.plinthGroup) entry.plinthGroup.visible = vis;
        if (entry.collider) entry.collider.disabled = !vis;
        if (entry.instStandRecords && prevHidden === vis) {
          for (let r = 0; r < entry.instStandRecords.length; r++) {
            const rec = entry.instStandRecords[r];
            rec.im.setMatrixAt(rec.index, vis ? rec.savedMat : hiddenInstMatrix);
            dirtyInstMeshes.add(rec.im);
          }
        }
      }
      for (const im of dirtyInstMeshes) {
        im.instanceMatrix.needsUpdate = true;
      }
      // Hide any shared multi-piece fixture (shelf, glass table, drawer island) & its collider when ALL its models are hidden!
      for (const fx of fixtureMap.values()) {
        const anyVisible = fx.entries.some((e) => !e.priceHidden);
        if (fx.group) fx.group.visible = anyVisible;
        if (fx.collider) fx.collider.disabled = !anyVisible;
      }
      return { visibleCount, totalCount: interactables.length };
    },
    dispose() {
      if (northPortal) northPortal.neighborRoom = null;
      if (southPortal) southPortal.neighborRoom = null;
      if (eastAlcoveMirror) {
        eastAlcoveMirror.dispose();
        eastAlcoveMirror = null;
      }
      const disposedGeos = new Set();
      root.traverse((obj) => {
        if (obj.userData?.sharedAsset) return;
        if (obj.geometry && !disposedGeos.has(obj.geometry)) {
          disposedGeos.add(obj.geometry);
          obj.geometry.dispose();
        }
      });
      for (const im of instancedMeshes) {
        if (typeof im.dispose === 'function') im.dispose();
      }
      for (const tex of ownedTextures) tex.dispose();
      for (const mat of ownedMaterials) mat.dispose();
      fixtureMap.clear();
    },
  };
}
