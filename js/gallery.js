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
import { formatPrice, formatDims } from './catalog.js?v=20261226-08';
import {
  getPhotoPBRTextures,
  areArchPbrTexturesLoaded,
  getBrushedChromeTextures,
  getJaffaAlleyBackdropTexture,
  getHangingGallerySignTexture,
  createAtelierFrameTexture,
  getHonedBasaltTextures,
  getPatinatedBronzeTextures,
  getEbonizedWalnutTextures,
  getTextureAnisotropy,
} from './pbr-textures.js?v=20261226-08';
import { applyParallaxOcclusionMapping } from './pom-shader.js?v=20261226-08';

export { areArchPbrTexturesLoaded };

export const CEILING_H = 3.95;
export const MEZZ_Y = 2.48; // Elevated boutique vault overlook height
export const WALL_THICK = 0.22; // Shared Old Jaffa stone masonry wall thickness between adjoining rooms
const WALL_SPRING_H = 2.62;
const DOOR_W = 1.24;
const DOOR_H = 2.20;
const DOOR_SPRING_Y = DOOR_H - DOOR_W * 0.5;

/** Generate a soft feathered warm parabolic spotlight wall-wash scallop texture (128x128). */
function createWallWashScallopTexture() {
  const size = 128;
  const c = document.createElement('canvas');
  c.width = size;
  c.height = size;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, size, size);

  const img = ctx.createImageData(size, size);
  const d = img.data;
  for (let y = 0; y < size; y++) {
    const v = y / (size - 1); // 0 = top near spotlight, 1 = bottom
    for (let x = 0; x < size; x++) {
      const u = (x / (size - 1)) * 2 - 1; // -1..+1 horizontally
      // Smooth parabolic cone expanding downward from spotlight focus
      const coneHalfW = 0.24 + 0.62 * Math.pow(v, 0.72);
      const radial = Math.abs(u) / coneHalfW;
      const horiz = Math.max(0, 1 - radial * radial);
      const topFade = Math.min(1, v / 0.14);
      const botFade = Math.max(0, 1 - Math.pow(Math.max(0, (v - 0.16) / 0.84), 1.45));
      const hotCore = Math.exp(-((u * u) / 0.10 + ((v - 0.24) * (v - 0.24)) / 0.08)) * 0.35;
      const a = Math.max(0, Math.min(1, horiz * horiz * topFade * botFade * 0.82 + hotCore * topFade * botFade));
      const val = Math.round(a * 255);
      const o = (y * size + x) * 4;
      d[o] = val;
      d[o + 1] = val;
      d[o + 2] = val;
      d[o + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.NoColorSpace;
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.needsUpdate = true;
  return tex;
}

/** Generate a soft radial or rounded-rectangle ambient-occlusion contact shadow alpha texture (128x128). */
function createContactShadowAlphaTexture(isCircle = true) {
  const size = 128;
  const c = document.createElement('canvas');
  c.width = size;
  c.height = size;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, size, size);

  if (isCircle) {
    const g = ctx.createRadialGradient(size * 0.5, size * 0.5, size * 0.16, size * 0.5, size * 0.5, size * 0.5);
    g.addColorStop(0.0, 'rgba(255,255,255,0.92)');
    g.addColorStop(0.55, 'rgba(255,255,255,0.62)');
    g.addColorStop(0.80, 'rgba(255,255,255,0.22)');
    g.addColorStop(1.0, 'rgba(255,255,255,0.0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
  } else {
    const img = ctx.createImageData(size, size);
    const d = img.data;
    for (let y = 0; y < size; y++) {
      const ny = Math.abs((y + 0.5) / size * 2 - 1);
      for (let x = 0; x < size; x++) {
        const nx = Math.abs((x + 0.5) / size * 2 - 1);
        // Rounded-square SDF falloff
        const qx = Math.max(0, nx - 0.62);
        const qy = Math.max(0, ny - 0.62);
        const dist = Math.hypot(qx, qy) / 0.38;
        const t = Math.max(0, Math.min(1, 1 - dist));
        const val = Math.round(t * t * (3 - 2 * t) * 235);
        const o = (y * size + x) * 4;
        d[o] = val;
        d[o + 1] = val;
        d[o + 2] = val;
        d[o + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.NoColorSpace;
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.needsUpdate = true;
  return tex;
}

/** Apply clean triplanar box-projected UVs in meters so PBR stone/wood/brass textures never stretch on bevels. */
function applyBoxUVs(geo, uvScale = 1.6) {
  const g = geo.index ? geo.toNonIndexed() : geo;
  if (!g.attributes.normal) g.computeVertexNormals();
  const pos = g.attributes.position;
  const norm = g.attributes.normal;
  const uvs = new Float32Array(pos.count * 2);
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    const ax = Math.abs(norm.getX(i));
    const ay = Math.abs(norm.getY(i));
    const az = Math.abs(norm.getZ(i));
    if (ay >= ax && ay >= az) {
      uvs[i * 2] = (x + 0.5) * uvScale;
      uvs[i * 2 + 1] = (z + 0.5) * uvScale;
    } else if (ax >= ay && ax >= az) {
      uvs[i * 2] = (z + 0.5) * uvScale;
      uvs[i * 2 + 1] = (y + 0.5) * uvScale;
    } else {
      uvs[i * 2] = (x + 0.5) * uvScale;
      uvs[i * 2 + 1] = (y + 0.5) * uvScale;
    }
  }
  g.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  if (g !== geo) geo.dispose();
  return g;
}

/** Merge an array of BufferGeometries (preserving RGB vertex colors) into one clean non-indexed BufferGeometry. */
function mergeNormalizedVertexColorGeos(geos) {
  const parts = [];
  let totalVerts = 0;
  for (const raw of geos) {
    const g = raw.index ? raw.toNonIndexed() : raw;
    if (!g.attributes.normal) g.computeVertexNormals();
    const count = g.attributes.position.count;
    if (!g.attributes.uv) {
      g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(count * 2), 2));
    }
    if (!g.attributes.color) {
      const ones = new Float32Array(count * 3);
      ones.fill(1.0);
      g.setAttribute('color', new THREE.BufferAttribute(ones, 3));
    }
    parts.push(g);
    totalVerts += count;
    if (g !== raw) raw.dispose();
  }
  const pos = new Float32Array(totalVerts * 3);
  const norm = new Float32Array(totalVerts * 3);
  const uv = new Float32Array(totalVerts * 2);
  const col = new Float32Array(totalVerts * 3);
  let off = 0;
  for (const g of parts) {
    const c = g.attributes.position.count;
    pos.set(g.attributes.position.array, off * 3);
    norm.set(g.attributes.normal.array, off * 3);
    uv.set(g.attributes.uv.array, off * 2);
    col.set(g.attributes.color.array, off * 3);
    off += c;
    g.dispose();
  }
  const merged = new THREE.BufferGeometry();
  merged.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  merged.setAttribute('normal', new THREE.BufferAttribute(norm, 3));
  merged.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  merged.setAttribute('color', new THREE.BufferAttribute(col, 3));
  return merged;
}

/** Merge an array of BufferGeometries into a single clean non-indexed BufferGeometry (disposes inputs). */
function mergeNormalizedGeos(geos) {
  const parts = [];
  let totalVerts = 0;
  for (const raw of geos) {
    const g = raw.index ? raw.toNonIndexed() : raw;
    if (!g.attributes.normal) g.computeVertexNormals();
    if (!g.attributes.uv) {
      g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
    }
    parts.push(g);
    totalVerts += g.attributes.position.count;
    if (g !== raw) raw.dispose();
  }
  const pos = new Float32Array(totalVerts * 3);
  const norm = new Float32Array(totalVerts * 3);
  const uv = new Float32Array(totalVerts * 2);
  let off = 0;
  for (const g of parts) {
    const c = g.attributes.position.count;
    pos.set(g.attributes.position.array, off * 3);
    norm.set(g.attributes.normal.array, off * 3);
    uv.set(g.attributes.uv.array, off * 2);
    off += c;
    g.dispose();
  }
  const merged = new THREE.BufferGeometry();
  merged.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  merged.setAttribute('normal', new THREE.BufferAttribute(norm, 3));
  merged.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  return merged;
}

/** Build a precision chamfered/beveled box centered at (0,0,0) with exact outer dimensions (w, h, d) and clean UVs. */
export function createBeveledBoxGeometry(w, h, d, bevel = 0.004, segs = 2, uvScale = 1.6) {
  const b = Math.min(bevel, w * 0.22, h * 0.32, d * 0.22);
  const iw = Math.max(0.0005, w - 2 * b);
  const id = Math.max(0.0005, d - 2 * b);
  const depth = Math.max(0.0005, h - 2 * b);
  const hw = iw * 0.5;
  const hd = id * 0.5;
  const shape = new THREE.Shape();
  shape.moveTo(-hw, -hd);
  shape.lineTo(hw, -hd);
  shape.lineTo(hw, hd);
  shape.lineTo(-hw, hd);
  shape.closePath();
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: b > 0.0002,
    bevelThickness: b,
    bevelSize: b,
    bevelSegments: segs,
    curveSegments: 1,
  });
  geo.center();
  geo.rotateX(-Math.PI / 2);
  return applyBoxUVs(geo, uvScale);
}

/** Build classical architectural lathe geometries for round cream boutique columns (normalized y in [-0.5..+0.5]). */
export function createClassicalRoundColumnGeos() {
  // 1. Stepped classical double-torus + scotia base plinth (rMax = 0.50)
  const basePts = [
    new THREE.Vector2(0.001, -0.50),
    new THREE.Vector2(0.50, -0.50),
    new THREE.Vector2(0.50, -0.24),
    new THREE.Vector2(0.478, -0.18),
    new THREE.Vector2(0.462, -0.14),
    new THREE.Vector2(0.486, -0.05),
    new THREE.Vector2(0.486, 0.05),
    new THREE.Vector2(0.448, 0.14),
    new THREE.Vector2(0.415, 0.23),
    new THREE.Vector2(0.436, 0.33),
    new THREE.Vector2(0.422, 0.41),
    new THREE.Vector2(0.388, 0.46),
    new THREE.Vector2(0.380, 0.50),
    new THREE.Vector2(0.001, 0.50),
  ];
  const baseGeo = new THREE.LatheGeometry(basePts, 32);

  // 2. Smooth classical turned shaft with subtle top/bottom astragal necking rings (r = 0.485)
  const shaftPts = [
    new THREE.Vector2(0.488, -0.50),
    new THREE.Vector2(0.500, -0.485),
    new THREE.Vector2(0.500, -0.468),
    new THREE.Vector2(0.480, -0.455),
    new THREE.Vector2(0.478, 0.455),
    new THREE.Vector2(0.500, 0.468),
    new THREE.Vector2(0.500, 0.485),
    new THREE.Vector2(0.488, 0.50),
  ];
  const shaftGeo = new THREE.LatheGeometry(shaftPts, 32);

  // 3. Classical flared scotia/echinus + stepped abacus capital (rMax = 0.50)
  const capPts = [
    new THREE.Vector2(0.001, -0.50),
    new THREE.Vector2(0.382, -0.50),
    new THREE.Vector2(0.405, -0.45),
    new THREE.Vector2(0.392, -0.37),
    new THREE.Vector2(0.428, -0.22),
    new THREE.Vector2(0.468, -0.04),
    new THREE.Vector2(0.488, 0.10),
    new THREE.Vector2(0.476, 0.15),
    new THREE.Vector2(0.500, 0.21),
    new THREE.Vector2(0.500, 0.43),
    new THREE.Vector2(0.482, 0.50),
    new THREE.Vector2(0.001, 0.50),
  ];
  const capGeo = new THREE.LatheGeometry(capPts, 32);

  // 4. Recessed beveled brushed-brass necking collar ring
  const brassPts = [
    new THREE.Vector2(0.470, -0.50),
    new THREE.Vector2(0.500, -0.32),
    new THREE.Vector2(0.500, 0.32),
    new THREE.Vector2(0.470, 0.50),
  ];
  const brassCollarGeo = new THREE.LatheGeometry(brassPts, 32);

  // 5. Beveled circular marble/granite top slab with crisp 45-degree chamfered upper & lower rim
  const topPts = [
    new THREE.Vector2(0.001, -0.50),
    new THREE.Vector2(0.478, -0.50),
    new THREE.Vector2(0.500, -0.34),
    new THREE.Vector2(0.500, 0.30),
    new THREE.Vector2(0.476, 0.50),
    new THREE.Vector2(0.001, 0.50),
  ];
  const topGeo = applyBoxUVs(new THREE.LatheGeometry(topPts, 36), 1.6);

  const shadowGeo = new THREE.CircleGeometry(0.5, 24);
  shadowGeo.rotateX(-Math.PI / 2);

  return { baseGeo, shaftGeo, capGeo, brassCollarGeo, topGeo, shadowGeo };
}

/** Build classical architectural square pedestal geometries with recessed panel shaft & stepped moldings. */
function createClassicalSquarePedestalGeos() {
  // 1. 3-tier stepped chamfered classical plinth base (y in [-0.5..+0.5])
  const b1 = createBeveledBoxGeometry(1.00, 0.44, 1.00, 0.024, 2, 1.4);
  b1.translate(0, -0.28, 0);
  const b2 = createBeveledBoxGeometry(0.89, 0.30, 0.89, 0.022, 2, 1.4);
  b2.translate(0, 0.09, 0);
  const b3 = createBeveledBoxGeometry(0.79, 0.26, 0.79, 0.020, 2, 1.4);
  b3.translate(0, 0.37, 0);
  const baseGeo = mergeNormalizedGeos([b1, b2, b3]);

  // 2. Architectural recessed-panel shaft (core + 4 proud beveled corner stiles + top/bottom molding rails)
  const shaftParts = [];
  shaftParts.push(createBeveledBoxGeometry(0.92, 1.00, 0.92, 0.012, 1, 1.6));
  const stileW = 0.14;
  const stileOff = 0.50 - stileW * 0.5;
  for (const sx of [-stileOff, stileOff]) {
    for (const sz of [-stileOff, stileOff]) {
      const st = createBeveledBoxGeometry(stileW, 1.00, stileW, 0.014, 1, 1.6);
      st.translate(sx, 0, sz);
      shaftParts.push(st);
    }
  }
  for (const sy of [-0.46, 0.46]) {
    const railX = createBeveledBoxGeometry(0.99, 0.075, 0.99, 0.014, 1, 1.6);
    railX.translate(0, sy, 0);
    shaftParts.push(railX);
  }
  const shaftGeo = mergeNormalizedGeos(shaftParts);

  // 3. 3-tier flared classical capital (astragal + cove step + beveled abacus crown)
  const c1 = createBeveledBoxGeometry(0.80, 0.22, 0.80, 0.020, 2, 1.4);
  c1.translate(0, -0.39, 0);
  const c2 = createBeveledBoxGeometry(0.91, 0.34, 0.91, 0.022, 2, 1.4);
  c2.translate(0, -0.11, 0);
  const c3 = createBeveledBoxGeometry(1.00, 0.44, 1.00, 0.024, 2, 1.4);
  c3.translate(0, 0.28, 0);
  const capGeo = mergeNormalizedGeos([c1, c2, c3]);

  // 4. Recessed brushed-brass inlay reveal collar
  const brassCollarGeo = createBeveledBoxGeometry(1.0, 1.0, 1.0, 0.05, 1, 2.0);

  // 5. Beveled overhanging marble/granite top slab
  const topGeo = createBeveledBoxGeometry(1.0, 1.0, 1.0, 0.06, 2, 1.6);

  const shadowGeo = new THREE.PlaneGeometry(1, 1);
  shadowGeo.rotateX(-Math.PI / 2);

  return { baseGeo, shaftGeo, capGeo, brassCollarGeo, topGeo, shadowGeo };
}

// Shared photorealistic 1024px/512px WebP + calibrated PBR boutique materials (compiled ONCE, shared cleanly across all 18 rooms!)
let ARCH_MATS = null;
export function getArchMaterials(assetVersion = '', onTextureReady = null) {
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
  const creamWood = getPhotoPBRTextures('cream_cabinet_wood', assetVersion, { onLoaded: onTextureReady });
  const antiqueBrass = getPhotoPBRTextures('antique_brass', assetVersion, { onLoaded: onTextureReady });

  const chrome = getBrushedChromeTextures(2.0, 2.0);
  const bronze = getPatinatedBronzeTextures(1.8, 1.8);
  const basalt = getHonedBasaltTextures(1.2, 1.2);
  const ebonized = getEbonizedWalnutTextures(1.5, 1.5);
  const shadowCircleAlpha = createContactShadowAlphaTexture(true);
  const shadowRectAlpha = createContactShadowAlphaTexture(false);
  const wallWashAlpha = createWallWashScallopTexture();

  ARCH_MATS = {
    // 1. Hand-Troweled Old Jaffa Whitewashed Lime Plaster (1024px photographic PBR + velvety lime sheen!)
    jaffaPlaster: new THREE.MeshPhysicalMaterial({
      map: plaster.map,
      normalMap: plaster.normalMap,
      normalScale: new THREE.Vector2(0.92, 0.92),
      roughnessMap: plaster.ormMap,
      aoMap: plaster.ormMap,
      aoMapIntensity: 0.74,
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
      aoMapIntensity: 0.74,
      color: 0xfaf7f2,
      metalness: 0.0,
      roughness: 1.0,
      sheen: 0.22,
      sheenRoughness: 0.86,
      sheenColor: new THREE.Color(0xfff8ec),
      envMapIntensity: 0.46,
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
      aoMapIntensity: 0.72,
      color: 0xf6f2ea,
      metalness: 0.0,
      roughness: 1.0,
      envMapIntensity: 0.42,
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
    // 3. Satin-Lacquered Warm-Ivory Fine-Grained Cabinetry Wood & Classical Columns (1024px photographic PBR!)
    creamLacquer: new THREE.MeshPhysicalMaterial({
      map: creamWood.map,
      normalMap: creamWood.normalMap,
      normalScale: new THREE.Vector2(0.68, 0.68),
      roughnessMap: creamWood.ormMap,
      aoMap: creamWood.ormMap,
      aoMapIntensity: 0.74,
      color: 0xf8f3ea,
      metalness: 0.0,
      roughness: 1.0,
      ior: 1.48,
      clearcoat: 0.42,
      clearcoatRoughness: 0.24,
      envMapIntensity: 0.56,
    }),
    // Slightly warmer satin-lacquered moldings, column bases, cabinet stiles & shelf brackets (photographic PBR wood!)
    creamMolding: new THREE.MeshPhysicalMaterial({
      map: creamWood.map,
      normalMap: creamWood.normalMap,
      normalScale: new THREE.Vector2(0.62, 0.62),
      roughnessMap: creamWood.ormMap,
      aoMap: creamWood.ormMap,
      aoMapIntensity: 0.80,
      color: 0xeee6d8,
      metalness: 0.0,
      roughness: 1.0,
      ior: 1.48,
      clearcoat: 0.34,
      clearcoatRoughness: 0.28,
      envMapIntensity: 0.48,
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
    // Honed presentation backing for silver openwork. Same stone as
    // the risers, without the polished top's mirror finish.
    jewelleryBacking: new THREE.MeshStandardMaterial({
      map: granite.map,
      normalMap: granite.normalMap,
      normalScale: new THREE.Vector2(0.32, 0.32),
      color: 0x818789,
      metalness: 0,
      roughness: 0.8,
    }),
    blackGraniteTop: new THREE.MeshPhysicalMaterial({
      map: granite.map,
      normalMap: granite.normalMap,
      normalScale: new THREE.Vector2(0.23, 0.23),
      roughnessMap: granite.ormMap,
      aoMap: granite.ormMap,
      aoMapIntensity: 0.72,
      color: 0x393c42,
      metalness: 0,
      roughness: 1.0,
      ior: 1.50,
      clearcoat: 0.29,
      clearcoatRoughness: 0.28,
      envMapIntensity: 0.23,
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
    // 6b. Hand-Dressed Multi-Toned Old Jaffa Kurkar Doorway Masonry (per-block mineral variation + joint grime vertexColors!)
    kurkarMasonry: new THREE.MeshStandardMaterial({
      map: kurkar.map,
      normalMap: kurkar.normalMap,
      normalScale: new THREE.Vector2(1.85, 1.85),
      roughnessMap: kurkar.ormMap,
      aoMap: kurkar.ormMap,
      aoMapIntensity: 0.98,
      color: 0xffffff,
      metalness: 0.0,
      roughness: 1.0,
      envMapIntensity: 0.34,
      vertexColors: true,
    }),
    // 6c. Recessed Gritty Weathered Old Jaffa Lime-Sand Mortar Bed (zero hollow gaps between masonry blocks!)
    jaffaLimeMortar: new THREE.MeshStandardMaterial({
      map: plaster.map,
      normalMap: kurkar.normalMap,
      normalScale: new THREE.Vector2(1.40, 1.40),
      roughnessMap: kurkar.ormMap,
      aoMap: kurkar.ormMap,
      aoMapIntensity: 0.96,
      color: 0xb7a78d,
      metalness: 0.0,
      roughness: 1.0,
      envMapIntensity: 0.16,
      vertexColors: true,
    }),
    // 6d. Dressed Foot-Worn Honed Jerusalem Limestone Doorway Threshold Sill (beveled walkable masonry step!)
    limestoneThreshold: new THREE.MeshPhysicalMaterial({
      map: kurkar.map,
      normalMap: kurkar.normalMap,
      normalScale: new THREE.Vector2(0.58, 0.58),
      roughnessMap: kurkar.ormMap,
      aoMap: kurkar.ormMap,
      aoMapIntensity: 0.80,
      color: 0xe6dac4,
      metalness: 0.0,
      roughness: 0.78,
      ior: 1.52,
      clearcoat: 0.18,
      clearcoatRoughness: 0.42,
      envMapIntensity: 0.42,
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
      map: antiqueBrass.map,
      normalMap: antiqueBrass.normalMap,
      normalScale: new THREE.Vector2(0.68, 0.68),
      roughnessMap: antiqueBrass.ormMap,
      aoMap: antiqueBrass.ormMap,
      aoMapIntensity: 0.68,
      color: 0xf4e3b8,
      metalness: 0.94,
      roughness: 1.0,
      envMapIntensity: 1.55,
    }),
    antiqueGoldTrim: new THREE.MeshPhysicalMaterial({
      map: antiqueBrass.map,
      normalMap: antiqueBrass.normalMap,
      normalScale: new THREE.Vector2(0.55, 0.55),
      roughnessMap: antiqueBrass.ormMap,
      aoMap: antiqueBrass.ormMap,
      aoMapIntensity: 0.60,
      color: 0xf7e1a4,
      metalness: 0.96,
      roughness: 0.78,
      clearcoat: 0.32,
      clearcoatRoughness: 0.14,
      envMapIntensity: 1.70,
    }),
    darkPlinthBase: new THREE.MeshPhysicalMaterial({
      map: granite.map,
      normalMap: granite.normalMap,
      normalScale: new THREE.Vector2(0.45, 0.45),
      roughnessMap: granite.ormMap,
      aoMap: granite.ormMap,
      aoMapIntensity: 0.78,
      color: 0x22252b,
      metalness: 0.08,
      roughness: 0.85,
      ior: 1.50,
      clearcoat: 0.34,
      clearcoatRoughness: 0.16,
      envMapIntensity: 0.42,
    }),
    glassEdge: new THREE.MeshPhysicalMaterial({
      color: 0x82bfb0,
      metalness: 0.04,
      roughness: 0.05,
      transparent: true,
      opacity: 0.58,
      ior: 1.52,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      reflectivity: 0.98,
      envMapIntensity: 1.85,
    }),
    contactShadowCircle: new THREE.MeshStandardMaterial({
      color: 0x18130d,
      alphaMap: shadowCircleAlpha,
      roughness: 1.0,
      metalness: 0.0,
      transparent: true,
      opacity: 0.36,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      envMapIntensity: 0.0,
    }),
    contactShadowRect: new THREE.MeshStandardMaterial({
      color: 0x18130d,
      alphaMap: shadowRectAlpha,
      roughness: 1.0,
      metalness: 0.0,
      transparent: true,
      opacity: 0.34,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      envMapIntensity: 0.0,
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
      color: 0xfff2d2,
      emissive: new THREE.Color(0xffe19c),
      emissiveIntensity: 4.2,
      metalness: 0.08,
      roughness: 0.14,
      envMapIntensity: 0.8,
    }),
    // High-polish satin-chrome / nickel architectural lighting bodies, arms & parabolic reflectors (PBR brushed metal!)
    polishedChromeLight: new THREE.MeshPhysicalMaterial({
      map: chrome.map,
      normalMap: chrome.normalMap,
      normalScale: new THREE.Vector2(0.28, 0.28),
      roughnessMap: chrome.roughnessMap,
      aoMap: chrome.aoMap,
      aoMapIntensity: 0.45,
      color: 0xe8edf2,
      metalness: 0.96,
      roughness: 0.56,
      clearcoat: 0.85,
      clearcoatRoughness: 0.08,
      envMapIntensity: 1.75,
    }),
    // Dark anodized architectural bronze/charcoal for track conductor channel, heatsink cooling fins & anti-glare snoot baffles
    satinBronzeHardware: new THREE.MeshPhysicalMaterial({
      map: bronze.map,
      normalMap: bronze.normalMap,
      normalScale: new THREE.Vector2(0.42, 0.42),
      roughnessMap: bronze.roughnessMap,
      aoMap: bronze.aoMap,
      aoMapIntensity: 0.65,
      color: 0x241f1a,
      metalness: 0.84,
      roughness: 0.48,
      clearcoat: 0.28,
      clearcoatRoughness: 0.22,
      envMapIntensity: 1.05,
    }),
    // Clear/frosted beveled optical glass spotlight lenses & picture-light diffusers
    opticLensGlass: new THREE.MeshPhysicalMaterial({
      color: 0xfff5dd,
      emissive: new THREE.Color(0xffe3a6),
      emissiveIntensity: 0.48,
      metalness: 0.04,
      roughness: 0.07,
      transparent: true,
      opacity: 0.46,
      depthWrite: false,
      ior: 1.52,
      clearcoat: 1.0,
      clearcoatRoughness: 0.03,
      envMapIntensity: 2.0,
    }),
    // Soft warm golden parabolic wall-wash light scallop on lime-plaster walls (100% PBR!)
    wallWashScallop: new THREE.MeshStandardMaterial({
      color: 0xfff3d4,
      emissive: new THREE.Color(0xffd990),
      emissiveIntensity: 0.82,
      alphaMap: wallWashAlpha,
      roughness: 1.0,
      metalness: 0.0,
      transparent: true,
      opacity: 0.28,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      envMapIntensity: 0.0,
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
      map: ebonized.map,
      normalMap: ebonized.normalMap,
      normalScale: new THREE.Vector2(0.18, 0.18),
      roughnessMap: ebonized.roughnessMap,
      aoMap: ebonized.aoMap,
      aoMapIntensity: 0.90,
      color: 0x1e1915,
      metalness: 0.0,
      roughness: 1.0,
      envMapIntensity: 0.06,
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

/** Authentic Old Jaffa Kurkar sandstone mineral shade palette (varied hand-quarried limestone blocks). */
const JAFFA_STONE_PALETTE = [
  [1.04, 0.99, 0.91], // Sun-warmed pale honey limestone
  [0.94, 0.86, 0.73], // Classic Old Jaffa golden ochre
  [0.86, 0.83, 0.78], // Weathered coastal gray-buff stone
  [0.98, 0.91, 0.79], // Warm toasted sandstone
  [0.88, 0.79, 0.66], // Aged amber-umber Kurkar
  [0.93, 0.89, 0.82], // Pale calcareous ashlar
  [0.82, 0.75, 0.63], // Deep weathered ochre block
  [1.01, 0.95, 0.86], // Bright dressed Jaffa limestone
];

function hashStone(seed) {
  const s = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
}

/**
 * Build a monolithic hand-chiseled Kurkar sandstone jamb/plinth/impost block extending continuously
 * from the mid-wall joint (zBack) through the doorway reveal out to the proud room face (zFront),
 * with chamfered bevels, organic chisel relief, unstretched meter-calibrated UVs, and baked joint grime AO.
 */
function createChiseledAshlarBlock({
  xInner,
  xOuter,
  y0,
  y1,
  zBack,
  zFront,
  bevel = 0.011,
  seed = 1,
  isPlinth = false,
  isImpost = false,
}) {
  const dir = xOuter >= xInner ? 1 : -1;
  const xMin = Math.min(xInner, xOuter);
  const xMax = Math.max(xInner, xOuter);
  const w = xMax - xMin;
  const h = y1 - y0;
  const b = Math.min(bevel, w * 0.14, h * 0.16, (zFront - zBack) * 0.14);
  const depth = Math.max(0.02, (zFront - zBack) - 2 * b);

  // Extrude 2D rectangle in XY along +Z with real chamfered arris bevels
  const shape = new THREE.Shape();
  shape.moveTo(xMin + b, y0 + b);
  shape.lineTo(xMax - b, y0 + b);
  shape.lineTo(xMax - b, y1 - b);
  shape.lineTo(xMin + b, y1 - b);
  shape.closePath();

  const rawGeo = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: b,
    bevelSize: b,
    bevelSegments: 2,
    curveSegments: 1,
  });
  rawGeo.translate(0, 0, zBack + b);
  const geo = rawGeo.index ? rawGeo.toNonIndexed() : rawGeo;
  if (geo !== rawGeo) rawGeo.dispose();

  const pos = geo.attributes.position;
  const count = pos.count;
  const uOff = hashStone(seed * 1.7 + 3.1);
  const vOff = hashStone(seed * 2.3 + 7.9);
  const tone = JAFFA_STONE_PALETTE[Math.abs(Math.floor(seed)) % JAFFA_STONE_PALETTE.length];
  const toneJitter = 0.96 + 0.08 * hashStone(seed * 4.1);

  // Subtle hand-hewn chisel displacement ONLY on exposed room/outer faces (strictly preserving zBack, y=0, and doorway opening clearance!)
  for (let i = 0; i < count; i++) {
    let x = pos.getX(i);
    let y = pos.getY(i);
    let z = pos.getZ(i);

    // Keep rear mid-wall masonry joint strictly flush at zBack & plinth bottom strictly flush on floor y = 0
    if (z <= zBack + b * 0.65) {
      z = zBack;
    }
    if (isPlinth && y <= b * 0.85) {
      y = 0;
    }
    // Slight architectural drip-slope chamfer on the top outer lip of plinth base blocks & bottom neck of imposts
    const outerDist = dir > 0 ? (xMax - x) : (x - xMin);
    if (isPlinth && y > y1 - 0.026 && z > 0.03) {
      const tTop = Math.max(0, (y - (y1 - 0.026)) / 0.026);
      z -= tTop * 0.012;
      x -= dir * tTop * 0.010;
    }
    if (isImpost && y < y0 + 0.028 && z > 0.02) {
      const tBot = Math.max(0, ((y0 + 0.028) - y) / 0.028);
      z -= tBot * 0.014;
      x -= dir * tBot * 0.012;
    }

    // Organic hand-chiseled micro-undulation on front face & outer face (never narrowing doorway clearance |x| < |xInner|!)
    const n1 = Math.sin(x * 31.0 + y * 23.0 + seed * 5.1) * Math.cos(y * 17.0 - z * 29.0 + seed * 2.7);
    const n2 = Math.sin(x * 57.0 - y * 43.0 + seed * 9.3) * 0.45;
    const chisel = (n1 + n2) * 0.0022;
    if (z > zFront - b * 1.45) {
      z += chisel;
    }
    if (outerDist < b * 1.45 && z > zBack + 0.02) {
      x += dir * chisel * 0.85;
    }
    // Keep inner doorway clearance strictly >= |xInner|
    if (dir > 0 && x < xInner) x = xInner;
    if (dir < 0 && x > xInner) x = xInner;

    pos.setXYZ(i, x, y, z);
  }
  geo.computeVertexNormals();

  // World-space meter-calibrated triplanar UVs + baked crevice/joint grime & rising floor weathering vertex colors
  const norm = geo.attributes.normal;
  const uvs = new Float32Array(count * 2);
  const cols = new Float32Array(count * 3);
  const uvScale = 0.74;

  for (let i = 0; i < count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    const ax = Math.abs(norm.getX(i));
    const ay = Math.abs(norm.getY(i));
    const az = Math.abs(norm.getZ(i));
    if (az >= ax && az >= ay) {
      uvs[i * 2] = x * uvScale + uOff;
      uvs[i * 2 + 1] = y * uvScale + vOff;
    } else if (ax >= ay) {
      uvs[i * 2] = z * uvScale + uOff;
      uvs[i * 2 + 1] = y * uvScale + vOff;
    } else {
      uvs[i * 2] = x * uvScale + uOff;
      uvs[i * 2 + 1] = z * uvScale + vOff;
    }

    // Distance to top/bottom horizontal mortar beds & wall-contact back edge
    const edgeY = Math.min(y - y0, y1 - y);
    const jointMask = Math.min(1, Math.max(0, edgeY / 0.028));
    const jointAo = 0.66 + 0.34 * (jointMask * (2 - jointMask));

    // Wall-plaster junction AO right behind z = 0..0.028
    const wallMask = z >= 0 ? Math.min(1, z / 0.032) : 1.0;
    const wallAo = 0.78 + 0.22 * wallMask;

    // Gentle doorway throat interior shading (realistic depth inside passage!)
    const throatAo = z < 0 ? (0.86 + 0.14 * Math.max(0, 1 + z / 0.12)) : 1.0;

    // Subtle chiseled limestone brightness on front worn arris bevels
    const arrisLift = (z > zFront - b * 1.5 && edgeY < 0.020) ? 1.05 : 1.0;

    // Rising floor-damp patina near floor tiles (y = 0..0.34 m)
    const floorPatina = y < 0.34 ? (0.83 + 0.17 * (y / 0.34)) : 1.0;

    // Warm umber grime shift inside recessed mortar joints
    const grime = 1.0 - jointMask;
    const lum = toneJitter * jointAo * wallAo * throatAo * arrisLift * floorPatina;
    cols[i * 3] = Math.min(1.12, tone[0] * lum * (1.0 - 0.04 * grime));
    cols[i * 3 + 1] = Math.min(1.12, tone[1] * lum * (1.0 - 0.08 * grime));
    cols[i * 3 + 2] = Math.min(1.12, tone[2] * lum * (1.0 - 0.14 * grime));
  }
  geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  geo.setAttribute('color', new THREE.BufferAttribute(cols, 3));
  return geo;
}

/**
 * Build a monolithic hand-chiseled radial Kurkar sandstone arch voussoir extending continuously
 * from the mid-wall joint (zBack) through the curved arch soffit out to the proud room face (zFront),
 * with curved intrados, beveled arris edges, unstretched triplanar UVs, and baked radial joint grime AO.
 */
function createChiseledVoussoirBlock({
  rInner,
  rOuter,
  ang0,
  ang1,
  springY,
  zBack,
  zFront,
  bevel = 0.010,
  seed = 10,
  isKeystone = false,
}) {
  const b = Math.min(bevel, (rOuter - rInner) * 0.14, (zFront - zBack) * 0.14);
  const depth = Math.max(0.02, (zFront - zBack) - 2 * b);
  const rInShape = rInner + b;
  const rOutShape = rOuter - b;
  const angPadIn = b / Math.max(0.2, rInner);
  const angPadOut = b / Math.max(0.2, rOuter);
  const a0In = ang0 + angPadIn;
  const a1In = ang1 - angPadIn;
  const a0Out = ang0 + angPadOut;
  const a1Out = ang1 - angPadOut;

  const shape = new THREE.Shape();
  const arcSegs = 4;
  for (let s = 0; s <= arcSegs; s++) {
    const a = a0In + (a1In - a0In) * (s / arcSegs);
    const px = Math.cos(a) * rInShape;
    const py = Math.sin(a) * rInShape;
    if (s === 0) shape.moveTo(px, py);
    else shape.lineTo(px, py);
  }
  for (let s = arcSegs; s >= 0; s--) {
    const a = a0Out + (a1Out - a0Out) * (s / arcSegs);
    shape.lineTo(Math.cos(a) * rOutShape, Math.sin(a) * rOutShape);
  }
  shape.closePath();

  const rawGeo = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: b,
    bevelSize: b,
    bevelSegments: 2,
    curveSegments: 1,
  });
  rawGeo.translate(0, springY, zBack + b);
  const geo = rawGeo.index ? rawGeo.toNonIndexed() : rawGeo;
  if (geo !== rawGeo) rawGeo.dispose();

  const pos = geo.attributes.position;
  const count = pos.count;
  const uOff = hashStone(seed * 1.9 + 5.3);
  const vOff = hashStone(seed * 3.1 + 1.7);
  const tone = isKeystone
    ? [1.03, 0.96, 0.85]
    : JAFFA_STONE_PALETTE[Math.abs(Math.floor(seed)) % JAFFA_STONE_PALETTE.length];
  const toneJitter = 0.96 + 0.08 * hashStone(seed * 5.7);

  for (let i = 0; i < count; i++) {
    let x = pos.getX(i);
    let y = pos.getY(i);
    let z = pos.getZ(i);
    const dy = y - springY;
    const rad = Math.hypot(x, dy);

    if (z <= zBack + b * 0.65) {
      z = zBack;
    }
    const n1 = Math.sin(x * 29.0 + y * 25.0 + seed * 6.3) * Math.cos(y * 19.0 - z * 27.0 + seed * 3.1);
    const chisel = n1 * 0.0022;
    if (z > zFront - b * 1.45) {
      z += chisel;
    }
    // Strictly preserve semicircular arch intrados clearance >= rInner
    if (rad > 0.01 && rad < rInner) {
      const fix = rInner / rad;
      x *= fix;
      y = springY + dy * fix;
    }
    pos.setXYZ(i, x, y, z);
  }
  geo.computeVertexNormals();

  const norm = geo.attributes.normal;
  const uvs = new Float32Array(count * 2);
  const cols = new Float32Array(count * 3);
  const uvScale = 0.74;
  const angSpan = Math.max(0.05, ang1 - ang0);

  for (let i = 0; i < count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    const dy = y - springY;
    const rad = Math.hypot(x, dy);
    const ang = Math.atan2(dy, x);

    const ax = Math.abs(norm.getX(i));
    const ay = Math.abs(norm.getY(i));
    const az = Math.abs(norm.getZ(i));
    if (az >= ax && az >= ay) {
      uvs[i * 2] = x * uvScale + uOff;
      uvs[i * 2 + 1] = y * uvScale + vOff;
    } else {
      // Unstretched meter-scale curved soffit & radial joint mapping!
      uvs[i * 2] = (ang * rInner) * uvScale + uOff;
      uvs[i * 2 + 1] = z * uvScale + vOff;
    }

    // Darkened grime AO inside radial mortar joints (near ang0 / ang1)
    const angEdge = Math.min(Math.abs(ang - ang0), Math.abs(ang1 - ang)) / (angSpan * 0.5);
    const jointMask = Math.min(1, Math.max(0, angEdge / 0.24));
    const jointAo = 0.65 + 0.35 * (jointMask * (2 - jointMask));

    // Outer extrados wall-contact shadow & inner throat depth shading
    const wallMask = z >= 0 ? Math.min(1, z / 0.032) : 1.0;
    const wallAo = 0.76 + 0.24 * wallMask;
    const throatAo = z < 0 ? (0.85 + 0.15 * Math.max(0, 1 + z / 0.12)) : 1.0;
    const soffitSubtle = rad < rInner + 0.015 ? 0.94 : 1.0;
    const arrisLift = (z > zFront - b * 1.5 && angEdge < 0.18) ? 1.05 : 1.0;

    const grime = 1.0 - jointMask;
    const lum = toneJitter * jointAo * wallAo * throatAo * soffitSubtle * arrisLift;
    cols[i * 3] = Math.min(1.12, tone[0] * lum * (1.0 - 0.04 * grime));
    cols[i * 3 + 1] = Math.min(1.12, tone[1] * lum * (1.0 - 0.08 * grime));
    cols[i * 3 + 2] = Math.min(1.12, tone[2] * lum * (1.0 - 0.14 * grime));
  }
  geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  geo.setAttribute('color', new THREE.BufferAttribute(cols, 3));
  return geo;
}

/**
 * Build an authentic, richly detailed OPEN Old Jaffa Kurkar-Sandstone Masonry Archway Portal
 * (monolithic chiseled blocks wrapping cleanly through the doorway throat, recessed weathered
 * lime-mortar joints, plinth bases, varied quoin courses, impost capstones, 11 radial voussoirs,
 * proud carved keystone rosette, honed limestone threshold sill, and plaster/floor contact AO!).
 */
function buildBoutiquePortalArchway(mats, roomTitle, roomSubtitle, ownedTextures, ownedMaterials) {
  const grp = new THREE.Group();
  grp.name = 'boutique-portal-archway';

  const r = DOOR_W * 0.5; // 0.62 m
  const springY = DOOR_SPRING_Y; // 1.58 m
  const zBack = -WALL_THICK * 0.5 + 0.002; // -0.108 m (exact mid-wall seam with adjoining room!)
  const mortarJoint = 0.012; // 12 mm authentic hand-troweled Mediterranean mortar joint

  // Deterministic per-archway seed so North/South doorways across rooms have authentic organic variety
  let titleSeed = 17;
  for (let i = 0; i < (roomTitle || '').length; i++) {
    titleSeed = (titleSeed * 31 + roomTitle.charCodeAt(i)) % 997;
  }

  const stoneGeos = [];
  const mortarGeos = [];

  // Helper to append a darkened weathered recessed mortar block with clean meter UVs & grime vertex shading
  const addMortarBlock = (geo, grimeDepth = 0.64) => {
    const g = applyBoxUVs(geo, 1.15);
    const count = g.attributes.position.count;
    const pos = g.attributes.position;
    const cols = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const z = pos.getZ(i);
      const y = pos.getY(i);
      // Darker deep inside mortar channel and near floor rising patina
      const zShade = z > 0.02 ? (grimeDepth + 0.16 * Math.min(1, z / 0.08)) : grimeDepth * 0.90;
      const yShade = y < 0.35 ? (0.86 + 0.14 * (y / 0.35)) : 1.0;
      const m = zShade * yShade;
      cols[i * 3] = m * 1.02;
      cols[i * 3 + 1] = m * 0.98;
      cols[i * 3 + 2] = m * 0.91;
    }
    g.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    mortarGeos.push(g);
  };

  // 1. Jamb Plinth Base Blocks + 5 Varied Alternating Quoin Courses + Molded Springer/Impost Capstones (Left & Right)
  const plinthH = 0.30;
  const impostH = 0.13;
  const courseHeightsL = [0.25, 0.20, 0.26, 0.19, 0.25]; // Sum = 1.15 m -> 0.30 + 1.15 + 0.13 = 1.58 m exact!
  const courseHeightsR = [0.22, 0.26, 0.19, 0.25, 0.23]; // Asymmetric right jamb for authentic hand-built stonework!
  const courseWidthsL = [0.225, 0.155, 0.215, 0.162, 0.205];
  const courseWidthsR = [0.160, 0.220, 0.158, 0.212, 0.168];

  for (const dir of [-1, 1]) {
    const sideIdx = dir < 0 ? 0 : 1;
    const heights = dir < 0 ? courseHeightsL : courseHeightsR;
    const widths = dir < 0 ? courseWidthsL : courseWidthsR;

    // 1a. Grounded Dressed Plinth Base Block (y = 0 .. 0.30 m)
    const plinthW = 0.215;
    stoneGeos.push(createChiseledAshlarBlock({
      xInner: dir * r,
      xOuter: dir * (r + plinthW),
      y0: 0,
      y1: plinthH - mortarJoint * 0.5,
      zBack,
      zFront: 0.112,
      bevel: 0.011,
      seed: titleSeed + sideIdx * 19 + 1,
      isPlinth: true,
    }));

    // 1b. Varied Alternating Header/Stretcher Quoin Courses (y = 0.30 .. 1.45 m)
    let curY = plinthH;
    for (let c = 0; c < heights.length; c++) {
      const ch = heights[c];
      const cw = widths[c];
      const relief = 0.088 + 0.018 * hashStone(titleSeed + sideIdx * 37 + c * 7);
      stoneGeos.push(createChiseledAshlarBlock({
        xInner: dir * r,
        xOuter: dir * (r + cw),
        y0: curY + mortarJoint * 0.5,
        y1: curY + ch - mortarJoint * 0.5,
        zBack,
        zFront: relief,
        bevel: 0.010,
        seed: titleSeed + sideIdx * 41 + c * 11 + 3,
      }));
      curY += ch;
    }

    // 1c. Projecting Architectural Springer / Impost Capstone (y = 1.45 .. 1.58 m = springY)
    const impostW = 0.225;
    stoneGeos.push(createChiseledAshlarBlock({
      xInner: dir * r,
      xOuter: dir * (r + impostW),
      y0: springY - impostH + mortarJoint * 0.5,
      y1: springY - mortarJoint * 0.35,
      zBack,
      zFront: 0.114,
      bevel: 0.011,
      seed: titleSeed + sideIdx * 53 + 9,
      isImpost: true,
    }));

    // 1d. Continuous Recessed Weathered Lime-Mortar Bed filling every horizontal jamb joint & inner throat mortar seam!
    const mW = 0.146;
    const mD = (0.072 - zBack);
    const mGeo = new THREE.BoxGeometry(mW, springY - 0.014, mD);
    mGeo.translate(dir * (r + 0.005 + mW * 0.5), springY * 0.5, zBack + mD * 0.5);
    addMortarBlock(mGeo, 0.64);
  }

  // 2. 11 True Radial Hand-Chiseled Tapered Arch Voussoirs + Proud Carved Keystone (ang 0..PI around springY!)
  const nV = 11;
  const doorGapAng = 0.012; // ~7.5 mm radial mortar channel at intrados, widening gently outward
  let keystoneFrontZ = 0.124;
  let keystoneOuterR = r + 0.214;
  for (let k = 0; k < nV; k++) {
    const ang0 = (Math.PI * k) / nV + (k === 0 ? 0.006 : doorGapAng * 0.5);
    const ang1 = (Math.PI * (k + 1)) / nV - (k === nV - 1 ? 0.006 : doorGapAng * 0.5);
    const isKey = k === Math.floor(nV / 2);
    const extradosStep = isKey ? 0.214 : (k % 2 === 0 ? 0.186 : 0.162) + 0.010 * (hashStone(titleSeed + k * 13) - 0.5);
    const rOut = r + extradosStep;
    const vFront = isKey ? 0.124 : (0.092 + 0.018 * hashStone(titleSeed + k * 23 + 5));
    if (isKey) {
      keystoneFrontZ = vFront;
      keystoneOuterR = rOut;
    }
    stoneGeos.push(createChiseledVoussoirBlock({
      rInner: r,
      rOuter: rOut,
      ang0,
      ang1,
      springY,
      zBack,
      zFront: vFront,
      bevel: isKey ? 0.011 : 0.0095,
      seed: titleSeed + k * 17 + 71,
      isKeystone: isKey,
    }));
  }

  // 2b. Continuous Recessed Arched Lime-Mortar Ring filling EVERY radial voussoir joint & soffit mortar seam!
  const mortarRingShape = new THREE.Shape();
  const mrIn = r + 0.005;
  const mrOut = r + 0.150;
  const ringSegs = 28;
  for (let s = 0; s <= ringSegs; s++) {
    const a = (Math.PI * s) / ringSegs;
    const px = Math.cos(a) * mrIn;
    const py = Math.sin(a) * mrIn;
    if (s === 0) mortarRingShape.moveTo(px, py);
    else mortarRingShape.lineTo(px, py);
  }
  for (let s = ringSegs; s >= 0; s--) {
    const a = (Math.PI * s) / ringSegs;
    mortarRingShape.lineTo(Math.cos(a) * mrOut, Math.sin(a) * mrOut);
  }
  mortarRingShape.closePath();
  const mortarRingGeo = new THREE.ExtrudeGeometry(mortarRingShape, {
    depth: 0.074 - zBack,
    bevelEnabled: false,
  });
  mortarRingGeo.translate(0, springY, zBack);
  addMortarBlock(mortarRingGeo, 0.62);

  // Recessed mortar seam strip right at mid-wall between the two adjoining limestone half-thresholds
  const sillMidMortarGeo = new THREE.BoxGeometry(DOOR_W + 0.004, 0.013, 0.006);
  sillMidMortarGeo.translate(0, 0.0065, zBack + 0.001);
  addMortarBlock(sillMidMortarGeo, 0.56);

  // Merge all chiseled stone blocks into ONE draw call & all recessed lime mortar into ONE draw call!
  const stoneMesh = new THREE.Mesh(mergeNormalizedVertexColorGeos(stoneGeos), mats.kurkarMasonry);
  stoneMesh.castShadow = true;
  stoneMesh.receiveShadow = true;
  stoneMesh.name = 'portal-kurkar-masonry';
  grp.add(stoneMesh);

  const mortarMesh = new THREE.Mesh(mergeNormalizedVertexColorGeos(mortarGeos), mats.jaffaLimeMortar);
  mortarMesh.receiveShadow = true;
  mortarMesh.name = 'portal-lime-mortar-bed';
  grp.add(mortarMesh);

  // 2c. Subtle Carved Old Jaffa 8-Pointed Limestone Medallion Boss set cleanly into the proud Keystone crown!
  const keyCenterY = springY + (r + keystoneOuterR) * 0.5 + 0.002;
  const keyBoss = new THREE.Mesh(new THREE.CylinderGeometry(0.052, 0.058, 0.016, 24), mats.kurkarStone);
  keyBoss.rotation.x = Math.PI / 2;
  keyBoss.position.set(0, keyCenterY, keystoneFrontZ + 0.004);
  grp.add(keyBoss);
  const keyRosette = new THREE.Mesh(new THREE.CircleGeometry(0.050, 28), mats.jaffaRosette);
  keyRosette.position.set(0, keyCenterY, keystoneFrontZ + 0.013);
  grp.add(keyRosette);

  // 3. Dressed Foot-Worn Beveled Jerusalem-Limestone Half-Threshold Sill (fits cleanly between jamb plinths!)
  const sillDepth = WALL_THICK * 0.5 + 0.042;
  const sill = new THREE.Mesh(
    createBeveledBoxGeometry(DOOR_W + 0.012, 0.016, sillDepth, 0.005, 2, 1.35),
    mats.limestoneThreshold
  );
  sill.position.set(0, 0.008, 0.042 - sillDepth * 0.5);
  sill.receiveShadow = true;
  grp.add(sill);

  // 4. Soft Architectural Contact Shadows / AO where the projecting Stone Frame meets Plaster Wall & Floor!
  for (const dir of [-1, 1]) {
    // Wall-plaster crevice AO halo tucked 2 mm proud of plaster wall strictly outside the doorway opening (x >= r + 0.035!)
    const wallAo = new THREE.Mesh(new THREE.PlaneGeometry(0.26, springY + 0.02), mats.contactShadowRect);
    wallAo.position.set(dir * (r + 0.165), springY * 0.5, 0.0022);
    grp.add(wallAo);

    // Floor contact AO shadow grounding each dressed stone plinth base onto the cream travertine tiles
    const floorPlinthAo = new THREE.Mesh(new THREE.PlaneGeometry(0.32, 0.24), mats.contactShadowRect);
    floorPlinthAo.rotation.x = -Math.PI / 2;
    floorPlinthAo.position.set(dir * (r + 0.115), 0.0022, 0.055);
    grp.add(floorPlinthAo);
  }
  // Subtle floor contact shadow along the front walkable lip of the beveled limestone threshold
  const thresholdAo = new THREE.Mesh(new THREE.PlaneGeometry(DOOR_W + 0.06, 0.11), mats.contactShadowRect);
  thresholdAo.rotation.x = -Math.PI / 2;
  thresholdAo.position.set(0, 0.0020, 0.050);
  grp.add(thresholdAo);

  // 5. Boutique PBR black-and-gold room nameplate with beveled 3D brushed-brass bezel (strictly between keystone 2.414 m & track rail 2.617 m!)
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
  const signY = 2.518; // Bottom 2.423 m (> keystone crown 2.414 m), top 2.613 m (< track rail bottom 2.617 m)!
  const signBezel = new THREE.Mesh(
    createBeveledBoxGeometry(1.36, 0.190, 0.024, 0.005, 2, 2.0),
    mats.brushedBrass
  );
  signBezel.position.set(0, signY, 0.082);
  grp.add(signBezel);
  const sign = new THREE.Mesh(new THREE.BoxGeometry(1.32, 0.162, 0.022), signMat);
  sign.position.set(0, signY, 0.088);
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

  // 5. Lower Beveled Carrara Marble Window Display Plinth & Sill (y = sillY, ref2.jpg!)
  const sillTop = new THREE.Mesh(
    createBeveledBoxGeometry(archW + 0.12, 0.042, recessD + 0.15, 0.006, 2, 1.4),
    mats.carraraTop
  );
  sillTop.position.set(0, sillY - 0.021, -recessD * 0.5 + 0.065);
  sillTop.castShadow = true;
  sillTop.receiveShadow = true;
  grp.add(sillTop);

  // Slim recessed brushed-brass accent & beveled cream cove molding tucked cleanly under the marble sill
  const sillBrass = new THREE.Mesh(
    new THREE.BoxGeometry(archW + 0.06, 0.007, recessD + 0.10),
    mats.antiqueGoldTrim
  );
  sillBrass.position.set(0, sillY - 0.0455, -recessD * 0.5 + 0.042);
  grp.add(sillBrass);

  const sillCove = new THREE.Mesh(
    createBeveledBoxGeometry(archW + 0.08, 0.022, recessD + 0.11, 0.004, 2, 1.5),
    mats.creamMolding
  );
  sillCove.position.set(0, sillY - 0.060, -recessD * 0.5 + 0.046);
  sillCove.receiveShadow = true;
  grp.add(sillCove);

  // Cream painted-wood lower window apron down to floor with recessed twin shaker wainscot panels & baseboard
  const apronH = sillY - 0.071;
  const apronD = recessD + 0.08;
  const apronZ = -recessD * 0.5 + 0.03;
  const apron = new THREE.Mesh(new THREE.BoxGeometry(archW + 0.04, apronH, apronD), mats.creamLacquer);
  apron.position.set(0, apronH * 0.5, apronZ);
  apron.receiveShadow = true;
  grp.add(apron);

  const apronFrontZ = apronZ + apronD * 0.5;
  const apronBase = new THREE.Mesh(
    createBeveledBoxGeometry(archW + 0.06, 0.085, 0.018, 0.003, 1, 1.5),
    mats.creamMolding
  );
  apronBase.position.set(0, 0.0425, apronFrontZ + 0.006);
  apronBase.receiveShadow = true;
  grp.add(apronBase);

  // Twin molded wainscot panel frames on the window apron front face
  const panelTopY = apronH - 0.055;
  const panelBotY = 0.125;
  const panelH = Math.max(0.24, panelTopY - panelBotY);
  const panelMidY = (panelTopY + panelBotY) * 0.5;
  const panelSpanW = (archW - 0.18) * 0.5;
  for (const dir of [-1, 1]) {
    const px = dir * (panelSpanW * 0.5 + 0.045);
    const frameW = panelSpanW;
    const railT = 0.026;
    const frameD = 0.010;
    const topR = new THREE.Mesh(createBeveledBoxGeometry(frameW, railT, frameD, 0.002, 1, 1.6), mats.creamMolding);
    topR.position.set(px, panelTopY - railT * 0.5, apronFrontZ + frameD * 0.5);
    const botR = new THREE.Mesh(createBeveledBoxGeometry(frameW, railT, frameD, 0.002, 1, 1.6), mats.creamMolding);
    botR.position.set(px, panelBotY + railT * 0.5, apronFrontZ + frameD * 0.5);
    const leftR = new THREE.Mesh(createBeveledBoxGeometry(railT, panelH - railT * 2, frameD, 0.002, 1, 1.6), mats.creamMolding);
    leftR.position.set(px - frameW * 0.5 + railT * 0.5, panelMidY, apronFrontZ + frameD * 0.5);
    const rightR = new THREE.Mesh(createBeveledBoxGeometry(railT, panelH - railT * 2, frameD, 0.002, 1, 1.6), mats.creamMolding);
    rightR.position.set(px + frameW * 0.5 - railT * 0.5, panelMidY, apronFrontZ + frameD * 0.5);
    grp.add(topR, botR, leftR, rightR);
  }

  // 6. Upper Floating Tempered-Glass Window Display Shelf with Emerald Beveled Rim & Brushed-Brass Clamps
  const upperShelfY = 1.54;
  const upperShelfGroup = new THREE.Group();
  const glassW = archW - 0.03;
  const glassShelf = new THREE.Mesh(new THREE.BoxGeometry(glassW, 0.012, 0.28), mats.shelfGlass);
  glassShelf.position.set(0, upperShelfY - 0.006, -0.14);
  upperShelfGroup.add(glassShelf);
  const glassFrontEdge = new THREE.Mesh(new THREE.BoxGeometry(glassW, 0.012, 0.005), mats.glassEdge);
  glassFrontEdge.position.set(0, upperShelfY - 0.006, 0.0015);
  upperShelfGroup.add(glassFrontEdge);
  for (const dir of [-1, 1]) {
    const sx = dir * (r - 0.014);
    for (const cz of [-0.055, -0.225]) {
      const clampBody = new THREE.Mesh(createBeveledBoxGeometry(0.028, 0.028, 0.044, 0.003, 1, 2.5), mats.brushedBrass);
      clampBody.position.set(sx, upperShelfY - 0.006, cz);
      const clampJaw = new THREE.Mesh(createBeveledBoxGeometry(0.036, 0.006, 0.040, 0.0015, 1, 2.5), mats.antiqueGoldTrim);
      clampJaw.position.set(sx - dir * 0.012, upperShelfY - 0.016, cz);
      const setScrew = new THREE.Mesh(new THREE.CylinderGeometry(0.005, 0.005, 0.009, 10), mats.antiqueGoldTrim);
      setScrew.position.set(sx - dir * 0.012, upperShelfY - 0.022, cz);
      upperShelfGroup.add(clampBody, clampJaw, setScrew);
    }
  }
  grp.add(upperShelfGroup);

  // 7. Architectural Arch-Crown Spotlight (canopy rosette, swivel yoke, open hollow chrome barrel, brass bezel, recessed COB & glass lens!)
  const archSpotGrp = new THREE.Group();
  archSpotGrp.position.set(0, springY + r - 0.006, -0.10);
  const archCanopy = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.036, 0.014, 18), mats.antiqueGoldTrim);
  archCanopy.position.y = -0.007;
  archSpotGrp.add(archCanopy);
  const archStem = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.032, 10), mats.polishedChromeLight);
  archStem.position.y = -0.026;
  archSpotGrp.add(archStem);
  const archHead = new THREE.Group();
  archHead.position.set(0, -0.068, 0.0);
  archHead.rotation.x = 0.24;
  const archBarrelPts = [
    new THREE.Vector2(0.001, 0.044),
    new THREE.Vector2(0.026, 0.044),
    new THREE.Vector2(0.030, 0.034),
    new THREE.Vector2(0.036, -0.028),
    new THREE.Vector2(0.038, -0.044),
    new THREE.Vector2(0.033, -0.044),
    new THREE.Vector2(0.029, -0.018),
    new THREE.Vector2(0.018, 0.012),
    new THREE.Vector2(0.001, 0.016),
  ];
  archHead.add(new THREE.Mesh(new THREE.LatheGeometry(archBarrelPts, 24), mats.polishedChromeLight));
  const archBezelRing = new THREE.Mesh(new THREE.TorusGeometry(0.0365, 0.0038, 10, 24), mats.antiqueGoldTrim);
  archBezelRing.rotation.x = Math.PI / 2;
  archBezelRing.position.y = -0.044;
  archHead.add(archBezelRing);
  const archBulbDome = new THREE.Mesh(new THREE.SphereGeometry(0.017, 14, 10, 0, Math.PI * 2, Math.PI * 0.4, Math.PI * 0.6), mats.bulbEmitter);
  archBulbDome.position.y = -0.004;
  archHead.add(archBulbDome);
  const archLens = new THREE.Mesh(new THREE.CircleGeometry(0.033, 20), mats.opticLensGlass);
  archLens.rotation.x = Math.PI / 2;
  archLens.position.y = -0.040;
  archHead.add(archLens);
  archSpotGrp.add(archHead);
  grp.add(archSpotGrp);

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

  // 2. Lower Beveled Carrara Marble Alcove Sill Ledge + Brass Reveal & Cove Trim
  const sill = new THREE.Mesh(
    createBeveledBoxGeometry(alcoveW + 0.12, 0.034, depth + 0.09, 0.005, 2, 1.5),
    mats.carraraTop
  );
  sill.position.set(0, sillY - 0.017, -depth * 0.5 + 0.045);
  sill.castShadow = true;
  sill.receiveShadow = true;
  grp.add(sill);

  const sillTrimBrass = new THREE.Mesh(
    new THREE.BoxGeometry(alcoveW + 0.06, 0.006, depth + 0.055),
    mats.antiqueGoldTrim
  );
  sillTrimBrass.position.set(0, sillY - 0.037, -depth * 0.5 + 0.028);
  grp.add(sillTrimBrass);

  const sillApron = new THREE.Mesh(
    createBeveledBoxGeometry(alcoveW + 0.08, 0.020, depth + 0.062, 0.003, 1, 1.6),
    mats.creamMolding
  );
  sillApron.position.set(0, sillY - 0.050, -depth * 0.5 + 0.031);
  sillApron.receiveShadow = true;
  grp.add(sillApron);

  // 3. Floating Tempered-Glass Shelf Tier(s) inside the arched alcove with Emerald Beveled Rim & Brushed-Brass Clamps
  const glassShelfGroups = [];
  for (const sy of shelfYs) {
    const sg = new THREE.Group();
    const spanRatio = sy > springY ? Math.sqrt(Math.max(0.25, 1 - ((sy - springY) / r) ** 2)) : 1.0;
    const sw = alcoveW * spanRatio - 0.03;
    const sd = depth - 0.04;
    const szCenter = -depth * 0.5 + 0.01;
    const glass = new THREE.Mesh(new THREE.BoxGeometry(sw, 0.011, sd), mats.shelfGlass);
    glass.position.set(0, sy - 0.0055, szCenter);
    sg.add(glass);
    const frontRim = new THREE.Mesh(new THREE.BoxGeometry(sw, 0.011, 0.0045), mats.glassEdge);
    frontRim.position.set(0, sy - 0.0055, szCenter + sd * 0.5 + 0.0015);
    sg.add(frontRim);
    for (const dir of [-1, 1]) {
      const sx = dir * (sw * 0.5 - 0.008);
      for (const cz of [szCenter + sd * 0.28, szCenter - sd * 0.28]) {
        const clamp = new THREE.Mesh(createBeveledBoxGeometry(0.024, 0.024, 0.038, 0.0025, 1, 2.5), mats.brushedBrass);
        clamp.position.set(sx, sy - 0.006, cz);
        const jaw = new THREE.Mesh(createBeveledBoxGeometry(0.030, 0.005, 0.034, 0.0015, 1, 2.5), mats.antiqueGoldTrim);
        jaw.position.set(sx - dir * 0.010, sy - 0.014, cz);
        const screw = new THREE.Mesh(new THREE.CylinderGeometry(0.0045, 0.0045, 0.008, 8), mats.antiqueGoldTrim);
        screw.position.set(sx - dir * 0.010, sy - 0.0195, cz);
        sg.add(clamp, jaw, screw);
      }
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

  // 5. Recessed Antique-Brass & Frosted-Glass Alcove Crown Downlight Fixture
  const dlY = springY + r - 0.008;
  const dlZ = -depth * 0.5;
  const dlBezel = new THREE.Mesh(new THREE.TorusGeometry(0.034, 0.0055, 10, 24), mats.antiqueGoldTrim);
  dlBezel.rotation.x = Math.PI / 2;
  dlBezel.position.set(0, dlY - 0.004, dlZ);
  grp.add(dlBezel);
  const dlBaffle = new THREE.Mesh(new THREE.CylinderGeometry(0.029, 0.026, 0.012, 20, 1, true), mats.satinBronzeHardware);
  dlBaffle.position.set(0, dlY, dlZ);
  grp.add(dlBaffle);
  const downLight = new THREE.Mesh(new THREE.CircleGeometry(0.025, 18), mats.bulbEmitter);
  downLight.rotation.x = Math.PI / 2;
  downLight.position.set(0, dlY - 0.002, dlZ);
  grp.add(downLight);
  const dlGlass = new THREE.Mesh(new THREE.CircleGeometry(0.030, 18), mats.opticLensGlass);
  dlGlass.rotation.x = Math.PI / 2;
  dlGlass.position.set(0, dlY - 0.008, dlZ);
  grp.add(dlGlass);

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
    // A pending shadow update belongs to this model pose, including its
    // reflected view. Re-request it below for the normal portal visibility.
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

/** Build a Wall-Mounted Cream Floating Boutique Shelf with Molded Edge, Brass Inlay & Carved Beveled S-Scroll Corbels (ref1/ref2!). */
function buildCorbelWallShelf(mats, shelfW, shelfD) {
  const grp = new THREE.Group();

  // 1. Upper beveled painted-wood shelf plank (top strictly at y = 0, wall at z = 0)
  const topBoard = new THREE.Mesh(
    createBeveledBoxGeometry(shelfW, 0.026, shelfD, 0.004, 2, 1.8),
    mats.creamLacquer
  );
  topBoard.position.set(0, -0.013, shelfD * 0.5);
  topBoard.castShadow = true;
  topBoard.receiveShadow = true;
  grp.add(topBoard);

  // 2. Stepped lower cove molding apron underneath for classic gallery millwork profile
  const lowerStep = new THREE.Mesh(
    createBeveledBoxGeometry(shelfW - 0.024, 0.014, Math.max(0.08, shelfD - 0.018), 0.003, 2, 1.8),
    mats.creamMolding
  );
  lowerStep.position.set(0, -0.033, Math.max(0.08, shelfD - 0.018) * 0.5);
  lowerStep.castShadow = true;
  lowerStep.receiveShadow = true;
  grp.add(lowerStep);

  // 3. Subtle brushed-brass inlay hairline along the front edge of the shelf
  const brassTrim = new THREE.Mesh(
    new THREE.BoxGeometry(shelfW - 0.014, 0.004, 0.0025),
    mats.antiqueGoldTrim
  );
  brassTrim.position.set(0, -0.013, shelfD + 0.0005);
  grp.add(brassTrim);

  // 4. Twin sculpted beveled S-scroll (cyma reversa) corbel brackets strictly in front of wall (z >= 0.013)
  //    and strictly below lowerStep underside (y <= -0.040) -> mathematically zero wall/board poke-through!
  const corbelOff = Math.max(0.10, shelfW * 0.34);
  const corbelShape = new THREE.Shape();
  corbelShape.moveTo(0.016, -0.040);
  corbelShape.lineTo(shelfD * 0.78, -0.040);
  corbelShape.lineTo(shelfD * 0.78, -0.056);
  corbelShape.bezierCurveTo(
    shelfD * 0.56, -0.058,
    shelfD * 0.42, -0.105,
    shelfD * 0.28, -0.140
  );
  corbelShape.bezierCurveTo(
    shelfD * 0.19, -0.162,
    shelfD * 0.14, -0.196,
    0.016, -0.202
  );
  corbelShape.closePath();
  const corbelGeo = applyBoxUVs(
    new THREE.ExtrudeGeometry(corbelShape, {
      depth: 0.024,
      bevelEnabled: true,
      bevelThickness: 0.003,
      bevelSize: 0.003,
      bevelSegments: 2,
      curveSegments: 14,
    }),
    2.2
  );
  // Shape X (depth) -> +Z out from the wall; extrusion depth -> -X across width.
  corbelGeo.rotateY(-Math.PI / 2);

  for (const cx of [-corbelOff, corbelOff]) {
    // Beveled vertical wall backplate with twin brushed-brass mounting pin rosettes
    const backPlate = new THREE.Mesh(
      createBeveledBoxGeometry(0.044, 0.168, 0.016, 0.003, 1, 2.0),
      mats.creamMolding
    );
    backPlate.position.set(cx, -0.124, 0.008);
    backPlate.castShadow = true;
    backPlate.receiveShadow = true;
    grp.add(backPlate);

    for (const py of [-0.056, -0.190]) {
      const pin = new THREE.Mesh(new THREE.CylinderGeometry(0.0055, 0.0065, 0.006, 12), mats.antiqueGoldTrim);
      pin.rotation.x = Math.PI / 2;
      pin.position.set(cx, py, 0.017);
      grp.add(pin);
    }

    const corbel = new THREE.Mesh(corbelGeo, mats.creamLacquer);
    corbel.position.set(cx + 0.012, 0, 0);
    corbel.castShadow = true;
    corbel.receiveShadow = true;
    grp.add(corbel);
  }
  return grp;
}

/** Build a Sculpted Turned Antique-Brass Drawer Pull (Stepped Rosette Backplate + Turned Knob). */
function createTurnedBrassKnobGeo() {
  const pts = [
    new THREE.Vector2(0.0001, 0.000),
    new THREE.Vector2(0.0065, 0.000),
    new THREE.Vector2(0.0052, 0.006),
    new THREE.Vector2(0.0046, 0.011),
    new THREE.Vector2(0.0115, 0.016),
    new THREE.Vector2(0.0155, 0.021),
    new THREE.Vector2(0.0148, 0.026),
    new THREE.Vector2(0.0095, 0.029),
    new THREE.Vector2(0.0035, 0.0305),
    new THREE.Vector2(0.0001, 0.031),
  ];
  const g = new THREE.LatheGeometry(pts, 18);
  g.rotateX(Math.PI / 2); // stem points along +Z
  return g;
}

/** Build a Crafted Cream Lacquered 3-Drawer Boutique Showcase Counter (ref1.jpg center & back-left!). */
function buildDrawerShowcaseCounter(mats, w, h, d, useCarrara = false) {
  const grp = new THREE.Group();
  const topH = 0.034;
  const revealH = 0.008;
  const bodyH = h - topH - revealH;
  const baseH = 0.074;

  // 1. Soft floor contact shadow grounded beneath cabinet
  const floorShadow = new THREE.Mesh(new THREE.PlaneGeometry(w + 0.14, d + 0.14), mats.contactShadowRect);
  floorShadow.rotation.x = -Math.PI / 2;
  floorShadow.position.set(0, 0.0025, 0);
  grp.add(floorShadow);

  // 2. Architectural recessed obsidian-granite toe-kick & 4 sculpted cream corner bracket feet (ref1.jpg!)
  const toeKick = new THREE.Mesh(
    new THREE.BoxGeometry(Math.max(0.12, w - 0.072), baseH - 0.006, Math.max(0.12, d - 0.072)),
    mats.darkPlinthBase
  );
  toeKick.position.set(0, (baseH - 0.006) * 0.5, 0);
  toeKick.castShadow = true;
  toeKick.receiveShadow = true;
  grp.add(toeKick);

  const footGeo = createBeveledBoxGeometry(0.056, baseH, 0.056, 0.004, 1, 1.8);
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      const foot = new THREE.Mesh(footGeo, mats.creamMolding);
      foot.position.set(sx * (w * 0.5 - 0.028), baseH * 0.5, sz * (d * 0.5 - 0.028));
      foot.castShadow = true;
      foot.receiveShadow = true;
      grp.add(foot);
    }
  }

  // Beveled stepped base molding collar bridging feet to main cabinet body
  const baseCollar = new THREE.Mesh(
    createBeveledBoxGeometry(w + 0.012, 0.022, d + 0.012, 0.004, 2, 1.6),
    mats.creamMolding
  );
  baseCollar.position.set(0, baseH + 0.006, 0);
  baseCollar.castShadow = true;
  baseCollar.receiveShadow = true;
  grp.add(baseCollar);

  // 3. Main cabinet carcass: dark ebonized wood shadow backing core + 4 proud beveled corner pilasters
  const carcassY0 = baseH + 0.016;
  const carcassH = Math.max(0.16, bodyH - carcassY0);
  const carcassMidY = carcassY0 + carcassH * 0.5;

  // Recessed dark ebonized shadow backing gives authentic physical shadow depth between drawer fronts (receiveShadow=false prevents crevice shadow acne!)
  const darkCore = new THREE.Mesh(
    new THREE.BoxGeometry(w - 0.022, carcassH, d - 0.018),
    mats.drawerSeam
  );
  darkCore.position.set(0, carcassMidY, 0);
  darkCore.castShadow = true;
  darkCore.receiveShadow = false;
  grp.add(darkCore);

  // Solid cream lacquered side wall slabs inset inside the corner pilasters
  const sidePanelW = Math.max(0.10, d - 0.072);
  const sideCoreGeo = new THREE.BoxGeometry(0.016, carcassH, sidePanelW);
  for (const sx of [-1, 1]) {
    const sideWall = new THREE.Mesh(sideCoreGeo, mats.creamLacquer);
    sideWall.position.set(sx * (w * 0.5 - 0.012), carcassMidY, 0);
    sideWall.receiveShadow = true;
    grp.add(sideWall);
  }

  // 4 proud beveled vertical corner pilasters framing drawer fronts & end panels
  const pilW = 0.036;
  const pilGeo = createBeveledBoxGeometry(pilW, carcassH + 0.004, pilW, 0.0035, 1, 1.8);
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      const pil = new THREE.Mesh(pilGeo, mats.creamMolding);
      pil.position.set(sx * (w * 0.5 - pilW * 0.5), carcassMidY, sz * (d * 0.5 - pilW * 0.5));
      pil.castShadow = true;
      pil.receiveShadow = true;
      grp.add(pil);
    }
  }

  // Upper molded crown rail framing top of drawer bank
  const topRail = new THREE.Mesh(
    createBeveledBoxGeometry(w + 0.006, 0.018, d + 0.006, 0.003, 1, 1.6),
    mats.creamMolding
  );
  topRail.position.set(0, bodyH - 0.009, 0);
  topRail.receiveShadow = true;
  grp.add(topRail);

  // 4. 3 Crafted Shaker-Beveled Drawer Fronts (Front +Z & Back -Z) with Turned Brass Pulls & Top Keyhole Escutcheon
  const drawerCount = 3;
  const drawerZoneY0 = carcassY0 + 0.006;
  const drawerZoneH = Math.max(0.12, (bodyH - 0.020) - drawerZoneY0);
  const stepH = drawerZoneH / drawerCount;
  const drawerW = Math.max(0.14, w - pilW * 2 - 0.010);
  const drawerH = Math.max(0.04, stepH - 0.006);
  const borderT = Math.min(0.024, drawerH * 0.20, drawerW * 0.10);

  // Shared drawer sub-geometries for this counter (cleanly disposed via root.traverse)
  const innerPanelGeo = createBeveledBoxGeometry(
    Math.max(0.04, drawerW - borderT * 1.6),
    Math.max(0.02, drawerH - borderT * 1.6),
    0.010,
    0.002,
    1,
    1.8
  );
  const hRailGeo = createBeveledBoxGeometry(drawerW, borderT, 0.017, 0.0025, 1, 1.8);
  const vStileGeo = createBeveledBoxGeometry(borderT, Math.max(0.02, drawerH - borderT * 2 + 0.002), 0.017, 0.0025, 1, 1.8);
  const rosetteOuterGeo = new THREE.CylinderGeometry(0.0175, 0.0195, 0.005, 18);
  rosetteOuterGeo.rotateX(Math.PI / 2);
  const rosetteInnerGeo = new THREE.CylinderGeometry(0.0115, 0.0135, 0.007, 16);
  rosetteInnerGeo.rotateX(Math.PI / 2);
  const knobGeo = createTurnedBrassKnobGeo();
  const keyholePlateGeo = createBeveledBoxGeometry(0.015, 0.032, 0.004, 0.0015, 1, 3.0);
  const keyholePinGeo = new THREE.CylinderGeometry(0.0028, 0.0028, 0.005, 10);
  keyholePinGeo.rotateX(Math.PI / 2);
  const keyholeSlotGeo = new THREE.BoxGeometry(0.0026, 0.010, 0.005);

  const useTwinPulls = w >= 0.78;
  const pullXs = useTwinPulls ? [-drawerW * 0.28, drawerW * 0.28] : [0];

  for (let k = 0; k < drawerCount; k++) {
    const dy = drawerZoneY0 + (k + 0.5) * stepH;
    const isTopDrawer = k === drawerCount - 1;
    for (const dir of [1, -1]) {
      const faceZ = dir * (d * 0.5 - 0.007);
      const dg = new THREE.Group();
      dg.position.set(0, dy, faceZ);
      if (dir < 0) dg.rotation.y = Math.PI;

      // Recessed inner wood panel
      const inner = new THREE.Mesh(innerPanelGeo, mats.creamLacquer);
      inner.position.set(0, 0, -0.002);
      inner.receiveShadow = true;
      dg.add(inner);

      // Proud beveled 4-sided shaker frame rails
      const topR = new THREE.Mesh(hRailGeo, mats.creamLacquer);
      topR.position.set(0, drawerH * 0.5 - borderT * 0.5, 0.0015);
      const botR = new THREE.Mesh(hRailGeo, mats.creamLacquer);
      botR.position.set(0, -drawerH * 0.5 + borderT * 0.5, 0.0015);
      const leftS = new THREE.Mesh(vStileGeo, mats.creamLacquer);
      leftS.position.set(-drawerW * 0.5 + borderT * 0.5, 0, 0.0015);
      const rightS = new THREE.Mesh(vStileGeo, mats.creamLacquer);
      rightS.position.set(drawerW * 0.5 - borderT * 0.5, 0, 0.0015);
      dg.add(topR, botR, leftS, rightS);

      // Sculpted antique-brass rosette backplates + turned knobs
      for (const px of pullXs) {
        const ros1 = new THREE.Mesh(rosetteOuterGeo, mats.brushedBrass);
        ros1.position.set(px, 0, 0.0055);
        const ros2 = new THREE.Mesh(rosetteInnerGeo, mats.antiqueGoldTrim);
        ros2.position.set(px, 0, 0.007);
        const knob = new THREE.Mesh(knobGeo, mats.antiqueGoldTrim);
        knob.position.set(px, 0, 0.007);
        dg.add(ros1, ros2, knob);
      }

      // Authentic antique-brass keyhole escutcheon plate with recessed dark keyhole on the top drawer
      if (isTopDrawer) {
        const keyY = useTwinPulls ? 0 : Math.min(drawerH * 0.28, 0.036);
        const khPlate = new THREE.Mesh(keyholePlateGeo, mats.brushedBrass);
        khPlate.position.set(0, keyY, 0.005);
        const khHole = new THREE.Mesh(keyholePinGeo, mats.drawerSeam);
        khHole.position.set(0, keyY + 0.0045, 0.0058);
        const khSlot = new THREE.Mesh(keyholeSlotGeo, mats.drawerSeam);
        khSlot.position.set(0, keyY - 0.0025, 0.0058);
        dg.add(khPlate, khHole, khSlot);
      }

      grp.add(dg);
    }
  }

  // 5. Recessed Side Shaker Panels & Ornate Antique-Brass Side Bail Handles (ref1.jpg center cabinet!)
  const sideFrameH = Math.max(0.14, carcassH - 0.044);
  const sideFrameW = Math.max(0.14, d - pilW * 2 - 0.024);
  const sRailT = 0.026;
  const sideHRailGeo = createBeveledBoxGeometry(sideFrameW, sRailT, 0.012, 0.002, 1, 1.8);
  const sideVStileGeo = createBeveledBoxGeometry(sRailT, Math.max(0.06, sideFrameH - sRailT * 2), 0.012, 0.002, 1, 1.8);
  const bailPlateGeo = createBeveledBoxGeometry(0.092, 0.034, 0.005, 0.002, 1, 2.5);
  const bailLugGeo = new THREE.CylinderGeometry(0.006, 0.007, 0.012, 10);
  bailLugGeo.rotateX(Math.PI / 2);
  const bailLoopGeo = new THREE.TorusGeometry(0.026, 0.0048, 10, 20, Math.PI);

  for (const sx of [-1, 1]) {
    const sg = new THREE.Group();
    sg.position.set(sx * (w * 0.5 - 0.004), carcassMidY, 0);
    sg.rotation.y = sx > 0 ? Math.PI / 2 : -Math.PI / 2;

    const st = new THREE.Mesh(sideHRailGeo, mats.creamMolding);
    st.position.set(0, sideFrameH * 0.5 - sRailT * 0.5, 0.002);
    const sb = new THREE.Mesh(sideHRailGeo, mats.creamMolding);
    sb.position.set(0, -sideFrameH * 0.5 + sRailT * 0.5, 0.002);
    const sl = new THREE.Mesh(sideVStileGeo, mats.creamMolding);
    sl.position.set(-sideFrameW * 0.5 + sRailT * 0.5, 0, 0.002);
    const sr = new THREE.Mesh(sideVStileGeo, mats.creamMolding);
    sr.position.set(sideFrameW * 0.5 - sRailT * 0.5, 0, 0.002);
    sg.add(st, sb, sl, sr);

    // Antique-brass drop bail handle centered in upper third of side panel
    const bailY = sideFrameH * 0.16;
    const bPlate = new THREE.Mesh(bailPlateGeo, mats.brushedBrass);
    bPlate.position.set(0, bailY, 0.004);
    sg.add(bPlate);
    for (const lx of [-0.026, 0.026]) {
      const lug = new THREE.Mesh(bailLugGeo, mats.antiqueGoldTrim);
      lug.position.set(lx, bailY, 0.009);
      sg.add(lug);
    }
    const loop = new THREE.Mesh(bailLoopGeo, mats.antiqueGoldTrim);
    loop.position.set(0, bailY, 0.013);
    loop.rotation.z = Math.PI; // hangs cleanly downward
    loop.rotation.x = 0.24; // slight realistic rest angle proud of plate
    sg.add(loop);

    grp.add(sg);
  }

  // 6. Recessed Brushed-Brass Reveal Band right beneath the overhanging stone countertop
  const brassReveal = new THREE.Mesh(
    new THREE.BoxGeometry(w - 0.012, revealH + 0.002, d - 0.012),
    mats.antiqueGoldTrim
  );
  brassReveal.position.set(0, bodyH + revealH * 0.5, 0);
  grp.add(brassReveal);

  // 7. Mirror-Polished Beveled Jet-Black Granite OR Bianco Carrara Marble Countertop Slab (exact top at y = h!)
  const topSlab = new THREE.Mesh(
    createBeveledBoxGeometry(w + 0.036, topH, d + 0.036, 0.006, 2, 1.4),
    useCarrara ? mats.carraraTop : mats.blackGraniteTop
  );
  topSlab.position.set(0, h - topH * 0.5, 0);
  topSlab.castShadow = true;
  topSlab.receiveShadow = true;
  grp.add(topSlab);

  return grp;
}

/**
 * Build an extruded Wall-Mounted Gallery Track-Light Rail with wall standoff arms,
 * beveled antique-brass wall rosettes, contact shadows, dark recessed conductor channel & end-caps.
 */
function buildWallTrackRail(mats, wallLen, y = 2.615, railZ = 0.092) {
  const grp = new THREE.Group();
  const trackLen = Math.max(1.0, wallLen - 0.44);

  // Main extruded beveled satin-chrome gallery track housing
  const trackBody = new THREE.Mesh(
    createBeveledBoxGeometry(trackLen, 0.026, 0.030, 0.003, 1, 1.4),
    mats.polishedChromeLight
  );
  trackBody.position.set(0, y, railZ);
  grp.add(trackBody);

  // Dark anodized live conductor busbar channel recessed into the underside of the track
  const channel = new THREE.Mesh(
    new THREE.BoxGeometry(trackLen - 0.016, 0.006, 0.013),
    mats.satinBronzeHardware
  );
  channel.position.set(0, y - 0.012, railZ);
  grp.add(channel);

  // Subtle brushed-brass accent bead along the front edge of the track rail
  const brassLine = new THREE.Mesh(
    new THREE.BoxGeometry(trackLen - 0.012, 0.0035, 0.0025),
    mats.antiqueGoldTrim
  );
  brassLine.position.set(0, y, railZ + 0.0155);
  grp.add(brassLine);

  // Molded dark-bronze & antique-brass end-caps sealing both ends of the track rail
  const capGeo = createBeveledBoxGeometry(0.012, 0.030, 0.034, 0.0025, 1, 2.0);
  for (const dir of [-1, 1]) {
    const endCap = new THREE.Mesh(capGeo, mats.satinBronzeHardware);
    endCap.position.set(dir * (trackLen * 0.5 + 0.004), y, railZ);
    grp.add(endCap);
  }

  // Real wall standoff mounting brackets + beveled brass wall rosettes + soft wall contact shadows!
  const nBrackets = Math.max(3, Math.round(trackLen / 1.35) + 1);
  const rosetteGeo = new THREE.CylinderGeometry(0.020, 0.024, 0.008, 18);
  rosetteGeo.rotateX(Math.PI / 2);
  const stemLen = Math.max(0.03, railZ - 0.018);
  const stemGeo = new THREE.CylinderGeometry(0.0065, 0.0075, stemLen, 12);
  stemGeo.rotateX(Math.PI / 2);
  const collarGeo = new THREE.CylinderGeometry(0.011, 0.011, 0.010, 14);
  collarGeo.rotateX(Math.PI / 2);
  const wallAoGeo = new THREE.CircleGeometry(0.038, 16);

  for (let i = 0; i < nBrackets; i++) {
    const bx = -trackLen * 0.45 + (i / Math.max(1, nBrackets - 1)) * (trackLen * 0.90);
    const ao = new THREE.Mesh(wallAoGeo, mats.contactShadowCircle);
    ao.position.set(bx, y, 0.0020);
    const ros = new THREE.Mesh(rosetteGeo, mats.antiqueGoldTrim);
    ros.position.set(bx, y, 0.004);
    const stem = new THREE.Mesh(stemGeo, mats.polishedChromeLight);
    stem.position.set(bx, y, 0.007 + stemLen * 0.5);
    const nut = new THREE.Mesh(collarGeo, mats.brushedBrass);
    nut.position.set(bx, y, railZ - 0.016);
    grp.add(ao, ros, stem, nut);
  }

  return grp;
}

/**
 * Build aligned multi-material local-space geometries for an articulated Museum Track Spotlight:
 * Local origin (0, 0, 0) = exact track underside attachment point; local +Z faces into the room;
 * head aims smoothly downward & into the room so adapter, stem, U-yoke, hollow open-mouthed canister,
 * rear cooling fins, brass bezel, recessed parabolic reflector, glowing COB dome & glass lens lock together!
 */
function createGalleryTrackSpotlightGeos() {
  const darkParts = [];
  const chromeParts = [];
  const brassParts = [];

  // 1. Track Power Adapter Cartridge snapped cleanly onto underside of track rail (y = -0.014..+0.008)
  const adapter = createBeveledBoxGeometry(0.056, 0.022, 0.032, 0.003, 1, 2.2);
  adapter.translate(0, -0.004, 0);
  darkParts.push(adapter);

  // Brass rotary lock collar & chrome swivel drop stem
  const lockRing = new THREE.CylinderGeometry(0.013, 0.015, 0.010, 16);
  lockRing.translate(0, -0.018, 0);
  brassParts.push(lockRing);

  const dropStem = new THREE.CylinderGeometry(0.0065, 0.0065, 0.036, 14);
  dropStem.translate(0, -0.038, 0);
  chromeParts.push(dropStem);

  // 2. Articulated U-Shaped Swivel Yoke straddling the spotlight canister cleanly around pivot (0, -0.098, 0.008)
  const pivotY = -0.098;
  const pivotZ = 0.008;
  const yokeHalfW = 0.044;

  const yokeCross = createBeveledBoxGeometry(yokeHalfW * 2 + 0.010, 0.010, 0.014, 0.002, 1, 2.5);
  yokeCross.translate(0, -0.056, pivotZ * 0.5);
  chromeParts.push(yokeCross);

  for (const dir of [-1, 1]) {
    const arm = createBeveledBoxGeometry(0.007, 0.048, 0.013, 0.0018, 1, 2.5);
    arm.translate(dir * yokeHalfW, -0.078, pivotZ);
    chromeParts.push(arm);

    // Knurled antique-brass tension pivot thumb-screws clamping the canister!
    const knob = new THREE.CylinderGeometry(0.0095, 0.0095, 0.010, 14);
    knob.rotateZ(Math.PI / 2);
    knob.translate(dir * (yokeHalfW + 0.006), pivotY, pivotZ);
    brassParts.push(knob);
  }

  // 3. Pitched Spotlight Head (aimed forward +Z into room and downward -Y at 0.58 rad!)
  const headMat = new THREE.Matrix4().compose(
    new THREE.Vector3(0, pivotY, pivotZ),
    new THREE.Quaternion().setFromEuler(new THREE.Euler(-0.56, 0, 0)),
    new THREE.Vector3(1, 1, 1)
  );

  // 3a. Open-mouthed sculpted hollow lathe spotlight barrel + curved inner parabolic reflector (chrome!)
  const barrelPts = [
    new THREE.Vector2(0.025, 0.036),
    new THREE.Vector2(0.033, 0.034),
    new THREE.Vector2(0.036, 0.020),
    new THREE.Vector2(0.038, -0.026),
    new THREE.Vector2(0.042, -0.046),
    new THREE.Vector2(0.042, -0.060),
    new THREE.Vector2(0.0365, -0.060),
    // Recessed hollow parabolic reflector interior curving up around the COB bulb!
    new THREE.Vector2(0.033, -0.042),
    new THREE.Vector2(0.024, -0.012),
    new THREE.Vector2(0.014, 0.014),
    new THREE.Vector2(0.001, 0.018),
  ];
  const barrelGeo = new THREE.LatheGeometry(barrelPts, 28);
  barrelGeo.applyMatrix4(headMat);
  chromeParts.push(barrelGeo);

  // 3b. Rear machined dark-bronze heatsink cooling fin cap + internal anti-glare snoot baffle ring
  const finPts = [
    new THREE.Vector2(0.001, 0.064),
    new THREE.Vector2(0.024, 0.064),
    new THREE.Vector2(0.028, 0.059),
    new THREE.Vector2(0.023, 0.055),
    new THREE.Vector2(0.030, 0.051),
    new THREE.Vector2(0.024, 0.047),
    new THREE.Vector2(0.031, 0.043),
    new THREE.Vector2(0.025, 0.039),
    new THREE.Vector2(0.032, 0.035),
    new THREE.Vector2(0.001, 0.035),
  ];
  const heatsinkGeo = new THREE.LatheGeometry(finPts, 24);
  heatsinkGeo.applyMatrix4(headMat);
  darkParts.push(heatsinkGeo);

  const baffleGeo = new THREE.CylinderGeometry(0.0355, 0.0365, 0.016, 24, 1, true);
  baffleGeo.translate(0, -0.051, 0);
  baffleGeo.applyMatrix4(headMat);
  darkParts.push(baffleGeo);

  // 3c. Gleaming stepped antique-brass front bezel collar + mid-barrel accent ring
  const frontBezel = new THREE.TorusGeometry(0.0405, 0.0042, 10, 28);
  frontBezel.rotateX(Math.PI / 2);
  frontBezel.translate(0, -0.060, 0);
  frontBezel.applyMatrix4(headMat);
  brassParts.push(frontBezel);

  const waistRing = new THREE.TorusGeometry(0.0385, 0.0026, 8, 28);
  waistRing.rotateX(Math.PI / 2);
  waistRing.translate(0, 0.020, 0);
  waistRing.applyMatrix4(headMat);
  brassParts.push(waistRing);

  // 3d. Recessed glowing warm tungsten-halogen COB dome tucked inside the parabolic reflector
  const bulbGeo = new THREE.SphereGeometry(0.017, 16, 12, 0, Math.PI * 2, Math.PI * 0.35, Math.PI * 0.65);
  bulbGeo.translate(0, -0.002, 0);
  bulbGeo.applyMatrix4(headMat);

  // 3e. Beveled optical glass lens disc seated cleanly inside the front brass bezel
  const lensGeo = new THREE.CircleGeometry(0.036, 24);
  lensGeo.rotateX(Math.PI / 2);
  lensGeo.translate(0, -0.056, 0);
  lensGeo.applyMatrix4(headMat);

  return {
    darkGeo: mergeNormalizedGeos(darkParts),
    chromeGeo: mergeNormalizedGeos(chromeParts),
    brassGeo: mergeNormalizedGeos(brassParts),
    bulbGeo,
    lensGeo,
  };
}

/**
 * Build a Luxury Wall-Mounted Gallery Picture Light Sconce (beveled antique-brass backplate with
 * contact shadow, twin graceful swan-neck chrome arms with brass knuckles, sculpted brass/chrome
 * reflector shade hood, recessed halogen emitter behind frosted optical glass & warm wall wash!).
 */
function buildGalleryPictureLight(mats, barW) {
  const grp = new THREE.Group();
  const shadeW = Math.max(0.24, Math.min(0.44, barW));
  const armSpan = Math.min(shadeW * 0.34, 0.12);

  // 1. Soft wall contact shadow + beveled antique-brass mounting backplate with twin rosette pins
  const bpShadow = new THREE.Mesh(new THREE.PlaneGeometry(0.145, 0.078), mats.contactShadowRect);
  bpShadow.position.set(0, 0, 0.0018);
  grp.add(bpShadow);

  const backplate = new THREE.Mesh(
    createBeveledBoxGeometry(0.116, 0.048, 0.016, 0.004, 2, 2.4),
    mats.antiqueGoldTrim
  );
  backplate.position.set(0, 0, 0.008);
  grp.add(backplate);

  const bpInlay = new THREE.Mesh(
    createBeveledBoxGeometry(0.098, 0.032, 0.006, 0.0015, 1, 2.4),
    mats.satinBronzeHardware
  );
  bpInlay.position.set(0, 0, 0.016);
  grp.add(bpInlay);

  for (const dir of [-1, 1]) {
    const screw = new THREE.Mesh(new THREE.CylinderGeometry(0.0045, 0.0052, 0.006, 12), mats.antiqueGoldTrim);
    screw.rotation.x = Math.PI / 2;
    screw.position.set(dir * 0.042, 0, 0.019);
    grp.add(screw);
  }

  // 2. Twin graceful curved swan-neck tubular chrome arms + antique-brass ferrule collars & hood knuckles
  const shadeY = 0.012;
  const shadeZ = 0.165;
  for (const dir of [-1, 1]) {
    const xBase = dir * Math.min(0.028, armSpan * 0.55);
    const xTip = dir * armSpan;
    const curve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(xBase, 0.0, 0.016),
      new THREE.Vector3(xBase * 1.15, 0.022, 0.056),
      new THREE.Vector3((xBase + xTip) * 0.55, 0.042, 0.112),
      new THREE.Vector3(xTip, shadeY + 0.018, shadeZ - 0.012),
    ]);
    const armMesh = new THREE.Mesh(new THREE.TubeGeometry(curve, 16, 0.0055, 10, false), mats.polishedChromeLight);
    grp.add(armMesh);

    const wallFerrule = new THREE.Mesh(new THREE.CylinderGeometry(0.009, 0.010, 0.012, 12), mats.antiqueGoldTrim);
    wallFerrule.rotation.x = Math.PI / 2;
    wallFerrule.position.set(xBase, 0, 0.021);
    grp.add(wallFerrule);

    const knuckle = new THREE.Mesh(new THREE.CylinderGeometry(0.0095, 0.0095, 0.016, 12), mats.antiqueGoldTrim);
    knuckle.rotation.z = Math.PI / 2;
    knuckle.position.set(xTip, shadeY + 0.016, shadeZ - 0.010);
    grp.add(knuckle);
  }

  // 3. Sculpted solid-walled arched gallery reflector shade hood (antique brass exterior + gleaming inner reflector & chrome end-caps!)
  const hoodGrp = new THREE.Group();
  hoodGrp.position.set(0, shadeY, shadeZ);
  hoodGrp.rotation.x = 0.34; // Angles light beam cleanly back (-Z) onto the wall sculpture!

  // Extruded thick C-crescent hood in YZ plane so BOTH exterior & interior have true outward FrontSide normals!
  const hoodShape = new THREE.Shape();
  const rOutH = 0.021;
  const rInH = 0.0175;
  const aStart = -Math.PI * 0.16;
  const aEnd = Math.PI * 1.16;
  const hSegs = 20;
  for (let s = 0; s <= hSegs; s++) {
    const a = aStart + (aEnd - aStart) * (s / hSegs);
    const px = Math.cos(a) * rOutH;
    const py = Math.sin(a) * rOutH;
    if (s === 0) hoodShape.moveTo(px, py);
    else hoodShape.lineTo(px, py);
  }
  for (let s = hSegs; s >= 0; s--) {
    const a = aStart + (aEnd - aStart) * (s / hSegs);
    hoodShape.lineTo(Math.cos(a) * rInH, Math.sin(a) * rInH);
  }
  hoodShape.closePath();
  const hoodGeo = applyBoxUVs(
    new THREE.ExtrudeGeometry(hoodShape, {
      depth: shadeW,
      bevelEnabled: true,
      bevelThickness: 0.0018,
      bevelSize: 0.0015,
      bevelSegments: 1,
      curveSegments: 1,
    }),
    2.5
  );
  hoodGeo.center();
  hoodGeo.rotateY(Math.PI / 2); // Extrusion along X (width), C-arch opening cleanly downward (-Y)!
  const hoodShell = new THREE.Mesh(hoodGeo, mats.antiqueGoldTrim);
  hoodGrp.add(hoodShell);

  // Turned stepped chrome & brass end-caps sealing both ends of the reflector hood
  for (const dir of [-1, 1]) {
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.0215, 0.0215, 0.008, 18), mats.polishedChromeLight);
    cap.rotation.z = Math.PI / 2;
    cap.position.set(dir * (shadeW * 0.5 + 0.003), 0.001, 0);
    const finial = new THREE.Mesh(new THREE.SphereGeometry(0.007, 12, 10), mats.antiqueGoldTrim);
    finial.position.set(dir * (shadeW * 0.5 + 0.010), 0.001, 0);
    hoodGrp.add(cap, finial);
  }

  // Warm recessed linear halogen emitter tucked inside the hood behind a frosted optical glass diffuser
  const emitter = new THREE.Mesh(new THREE.CylinderGeometry(0.0055, 0.0055, shadeW - 0.026, 12), mats.bulbEmitter);
  emitter.rotation.z = Math.PI / 2;
  emitter.position.set(0, -0.002, 0);
  hoodGrp.add(emitter);

  const diffuser = new THREE.Mesh(new THREE.BoxGeometry(shadeW - 0.018, 0.004, 0.030), mats.opticLensGlass);
  diffuser.position.set(0, -0.014, 0);
  hoodGrp.add(diffuser);
  grp.add(hoodGrp);

  // 4. Soft warm wall-wash scallop glow illuminating the lime-plaster wall just below the picture light
  const wash = new THREE.Mesh(new THREE.PlaneGeometry(shadeW + 0.34, 0.62), mats.wallWashScallop);
  wash.position.set(0, -0.28, 0.0024);
  grp.add(wash);

  return { group: grp, pickMeshes: [backplate, hoodShell] };
}

/** Build a Round / Oval Satin-Chrome, Antique-Brass & Beveled Tempered-Glass Boutique Display Table (ref1.jpg!). */
function buildGlassConsoleTable(mats, w, h, d) {
  const grp = new THREE.Group();
  const topT = 0.016;
  const rx = w * 0.5;
  const rz = d * 0.5;

  // 1. Curved oval/round clear tempered-glass tabletop + polished emerald-tinted beveled glass rim
  const topGlass = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, topT - 0.002, 36), mats.shelfGlass);
  topGlass.scale.set(rx, 1, rz);
  topGlass.position.set(0, h - topT * 0.5, 0);
  grp.add(topGlass);

  const glassRim = new THREE.Mesh(new THREE.TorusGeometry(1, 0.0075, 10, 40), mats.glassEdge);
  glassRim.rotation.x = Math.PI / 2;
  glassRim.scale.set(rx - 0.004, rz - 0.004, 1.0);
  glassRim.position.set(0, h - topT * 0.5, 0);
  grp.add(glassRim);

  // 2. Sculpted satin-chrome upper apron ring passing cleanly through all 4 leg centers
  const apronY = h - topT - 0.022;
  const ringFrac = 0.82;
  const rim = new THREE.Mesh(new THREE.TorusGeometry(1, 0.012, 12, 36), mats.brushedChrome);
  rim.rotation.x = Math.PI / 2;
  rim.scale.set(rx * ringFrac, rz * ringFrac, 1);
  rim.position.set(0, apronY, 0);
  grp.add(rim);

  // 3. 4 Tapered tubular legs with brushed-brass glass standoffs, joint collars, floor ferrules & contact shadows
  const legH = apronY - 0.036;
  const legGeo = new THREE.CylinderGeometry(0.0145, 0.0105, legH, 14);
  const standoffGeo = new THREE.CylinderGeometry(0.017, 0.015, 0.018, 16);
  const collarGeo = new THREE.CylinderGeometry(0.018, 0.018, 0.020, 14);
  const ferruleGeo = new THREE.CylinderGeometry(0.012, 0.017, 0.038, 16);
  const footShadowGeo = new THREE.CircleGeometry(0.048, 16);
  footShadowGeo.rotateX(-Math.PI / 2);

  for (let i = 0; i < 4; i++) {
    const ang = (i / 4) * Math.PI * 2 + Math.PI / 4;
    const lx = Math.cos(ang) * rx * ringFrac;
    const lz = Math.sin(ang) * rz * ringFrac;

    const leg = new THREE.Mesh(legGeo, mats.brushedChrome);
    leg.position.set(lx, 0.036 + legH * 0.5, lz);
    leg.castShadow = true;
    grp.add(leg);

    // Brushed-brass glass standoff puck bridging apron ring cleanly up to tempered glass underside
    const puck = new THREE.Mesh(standoffGeo, mats.antiqueGoldTrim);
    puck.position.set(lx, h - topT - 0.009, lz);
    grp.add(puck);

    // Decorative brass collars at upper apron & lower stabilizer joints
    const upCollar = new THREE.Mesh(collarGeo, mats.brushedBrass);
    upCollar.position.set(lx, apronY, lz);
    const lowCollar = new THREE.Mesh(collarGeo, mats.brushedBrass);
    lowCollar.position.set(lx, 0.16, lz);
    grp.add(upCollar, lowCollar);

    // Flared brass floor foot ferrule resting cleanly on floor tile (y = 0)
    const ferrule = new THREE.Mesh(ferruleGeo, mats.antiqueGoldTrim);
    ferrule.position.set(lx, 0.019, lz);
    ferrule.castShadow = true;
    grp.add(ferrule);

    const fShadow = new THREE.Mesh(footShadowGeo, mats.contactShadowCircle);
    fShadow.position.set(lx, 0.0025, lz);
    grp.add(fShadow);
  }

  // 4. Lower stabilizer ring + exact leg-to-leg satin-chrome X-stretcher tie bars + central brass boss
  const lowRing = new THREE.Mesh(new THREE.TorusGeometry(1, 0.0085, 10, 36), mats.brushedChrome);
  lowRing.rotation.x = Math.PI / 2;
  lowRing.scale.set(rx * ringFrac, rz * ringFrac, 1);
  lowRing.position.set(0, 0.16, 0);
  grp.add(lowRing);

  const legX = Math.SQRT1_2 * rx * ringFrac;
  const legZ = Math.SQRT1_2 * rz * ringFrac;
  const diagSpan = Math.hypot(legX, legZ) * 2 - 0.012;
  const diagAng = Math.atan2(legZ, legX);
  for (const sgn of [-1, 1]) {
    const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, diagSpan, 8), mats.brushedChrome);
    bar.rotation.z = Math.PI / 2;
    bar.rotation.y = sgn * diagAng;
    bar.position.set(0, 0.16, 0);
    grp.add(bar);
  }
  const centerBoss = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.024, 0.018, 18), mats.antiqueGoldTrim);
  centerBoss.position.set(0, 0.16, 0);
  grp.add(centerBoss);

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
  //   { kind, x, y, z, yaw, maxH, maxW, standStyle, useCarrara, plinthW, fixtureKey, isHeroSlot, plaqueAnchor }
  const makePlaqueAnchor = (sx, sz, sYaw, edgeWorldX, edgeWorldZ, edgeWorldYaw, opts = {}) => {
    const dxW = edgeWorldX - sx;
    const dzW = edgeWorldZ - sz;
    const c = Math.cos(sYaw);
    const s = Math.sin(sYaw);
    return {
      lipLocalX: dxW * c - dzW * s,
      lipLocalZ: dxW * s + dzW * c,
      lipRelYaw: edgeWorldYaw - sYaw,
      isGlassEdge: Boolean(opts.isGlassEdge),
      isElevatedGlass: Boolean(opts.isElevatedGlass),
      glassThick: opts.glassThick || 0.012,
    };
  };

  const heroFloorSlots = [];   // Open-air center islands & prominent columns (tall/hero pieces!)
  const perimeterColSlots = []; // Signature ref1.jpg tight row of cream columns/pedestals along walls
  const windowSlots = [];       // Storefront sandstone arch window displays
  const alcoveSlots = [];       // Mirror-backed arched alcove tiers
  const corbelShelfSlots = [];  // Floating cream wall corbel shelves between arches & back wall

  // 1. Storefront Window Slots (West wall, facing +X into shop)
  westWindows.forEach((win, wi) => {
    // Lower Carrara marble sill (y = 0.86, generous headroom up to glass shelf at 1.54 -> maxH 0.58 m)
    // Exact marble sill front edge in world X: -width * 0.5 + (-0.42 * 0.5 + 0.065 + (0.42 + 0.15) * 0.5) = -width * 0.5 + 0.140
    const sillFrontX = -width * 0.5 + 0.140;
    const lowerSlots = isJewellery ? 4 : 2;
    for (let k = 0; k < lowerSlots; k++) {
      const span = win.archW - 0.42;
      const dz = lowerSlots === 1 ? 0 : -span * 0.5 + (k / (lowerSlots - 1)) * span;
      const sx = -width * 0.5 - 0.11;
      const sz = win.z + dz;
      const syaw = Math.PI / 2;
      windowSlots.push({
        kind: 'window-lower',
        x: sx,
        y: win.sillY,
        z: sz,
        yaw: syaw,
        maxH: 0.58,
        maxW: span / Math.max(1, lowerSlots - 0.1),
        fixtureKey: `win-${wi}-lower`,
        useCarrara: false,
        plaqueAnchor: makePlaqueAnchor(sx, sz, syaw, sillFrontX, sz, syaw),
      });
    }
    // Upper floating glass shelf (y = 1.54, headroom up to arch soffit ~2.18 -> maxH 0.34 m)
    // Exact emerald glass front rim in world X: -width * 0.5 + 0.004
    const upperGlassFrontX = -width * 0.5 + 0.004;
    const upperSlots = isJewellery ? 4 : 2;
    for (let k = 0; k < upperSlots; k++) {
      const span = win.archW - 0.48;
      const dz = upperSlots === 1 ? 0 : -span * 0.5 + (k / (upperSlots - 1)) * span;
      const sx = -width * 0.5 - 0.11;
      const sz = win.z + dz;
      const syaw = Math.PI / 2;
      windowSlots.push({
        kind: 'window-upper',
        x: sx,
        y: 1.54,
        z: sz,
        yaw: syaw,
        maxH: 0.34,
        maxW: 0.36,
        fixtureKey: `win-${wi}-upper`,
        useCarrara: false,
        plaqueAnchor: makePlaqueAnchor(sx, sz, syaw, upperGlassFrontX, sz, syaw, {
          isGlassEdge: true,
          isElevatedGlass: true,
          glassThick: 0.012,
        }),
      });
    }
  });

  // 2. Mirror-Backed Arched Wall Alcoves (East wall, facing -X into shop)
  eastAlcoves.forEach((alc, ai) => {
    const perTier = isJewellery ? 5 : 2;
    const span = alc.alcoveW - (isJewellery ? 0.24 : 0.44);
    // Lower marble sill (y = 1.18, headroom up to first glass shelf)
    // Exact alcove marble sill front edge in world X: width * 0.5 - (-0.18 + 0.045 + 0.225) = width * 0.5 - 0.090
    const alcSillFrontX = width * 0.5 - 0.090;
    const lowerClear = alc.shelfYs[0] - alc.sillY - 0.06;
    for (let k = 0; k < perTier; k++) {
      const dz = perTier === 1 ? 0 : -span * 0.5 + (k / (perTier - 1)) * span;
      const sx = width * 0.5 + 0.15;
      const sz = alc.z + dz;
      const syaw = -Math.PI / 2;
      alcoveSlots.push({
        kind: 'alcove-sill',
        x: sx,
        y: alc.sillY,
        z: sz,
        yaw: syaw,
        maxH: lowerClear,
        maxW: isJewellery ? 0.18 : 0.34,
        fixtureKey: `alc-${ai}-sill`,
        useCarrara: false,
        plaqueAnchor: makePlaqueAnchor(sx, sz, syaw, alcSillFrontX, sz, syaw),
      });
    }
    // Glass shelf tiers inside the arched niche
    // Exact emerald glass front rim in world X: width * 0.5 + 0.00625
    const alcGlassFrontX = width * 0.5 + 0.00625;
    alc.shelfYs.forEach((sy, si) => {
      const nextTop = si + 1 < alc.shelfYs.length ? alc.shelfYs[si + 1] - 0.04 : alc.springY + alc.alcoveW * 0.42;
      const tierClear = Math.max(0.22, nextTop - sy - 0.06);
      const tSpan = sy > alc.springY ? span * 0.78 : span;
      const tCount = sy > alc.springY && !isJewellery ? 2 : perTier;
      for (let k = 0; k < tCount; k++) {
        const dz = tCount === 1 ? 0 : -tSpan * 0.5 + (k / (tCount - 1)) * tSpan;
        const sx = width * 0.5 + (isJewellery ? 0.105 : 0.12);
        const sz = alc.z + dz;
        const syaw = -Math.PI / 2;
        alcoveSlots.push({
          kind: 'alcove-glass',
          x: sx,
          y: sy,
          z: sz,
          yaw: syaw,
          maxH: tierClear,
          maxW: isJewellery ? 0.16 : 0.32,
          fixtureKey: `alc-${ai}-glass-${si}`,
          useCarrara: false,
          plaqueAnchor: makePlaqueAnchor(sx, sz, syaw, alcGlassFrontX, sz, syaw, {
            isGlassEdge: true,
            isElevatedGlass: true,
            glassThick: 0.011,
          }),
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
      const shelfD = 0.31;
      const wallZ = -depth * 0.5;
      const sz = -depth * 0.5 + 0.17;
      corbelShelfSlots.push({
        kind: 'corbel-shelf',
        x,
        y: 1.56,
        z: sz,
        yaw: 0,
        maxH: 0.55,
        maxW: 0.42,
        shelfW: 0.52,
        shelfD,
        wallX: x,
        wallZ,
        fixtureKey: `shelf-north-${i}`,
        plaqueAnchor: makePlaqueAnchor(x, sz, 0, x, wallZ + shelfD + 0.002, 0),
      });
    }
  }

  // Floating corbel shelves tucked between East arched alcoves (just like ref1.jpg right wall!)
  for (let i = 0; i < eastAlcoves.length - 1; i++) {
    const midZ = (eastAlcoves[i].z + eastAlcoves[i + 1].z) * 0.5;
    const gap = eastAlcoves[i + 1].z - eastAlcoves[i].z - eastAlcoves[i].alcoveW;
    if (gap >= 0.58) {
      const shelfD = 0.29;
      const wallX = width * 0.5;
      const sx = width * 0.5 - 0.16;
      corbelShelfSlots.push({
        kind: 'corbel-shelf',
        x: sx,
        y: 1.52,
        z: midZ,
        yaw: -Math.PI / 2,
        maxH: 0.48,
        maxW: 0.36,
        shelfW: Math.min(0.48, gap - 0.14),
        shelfD,
        wallX,
        wallZ: midZ,
        fixtureKey: `shelf-east-${i}`,
        plaqueAnchor: makePlaqueAnchor(sx, midZ, -Math.PI / 2, wallX - shelfD - 0.002, midZ, -Math.PI / 2),
      });
    }
  }

  // West wall open bays (between/beside sandstone storefront windows) -> freestanding cream pedestals!
  const westPedCandidates = [];
  // Allow the north corner drawer and the first west plinth to coexist.
  // Their overhanging stone tops reach 26.4 and 23.4 cm respectively.
  const wStarts = [-depth * 0.5 + 0.94];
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
  const makeIslandPlaqueAnchor = (isl, sx, sz, syaw) => {
    const dirSign = Math.cos(syaw) >= 0 ? 1 : -1;
    if (isl.type === 'glass') {
      const rxOut = isl.w * 0.5 + 0.0035;
      const rzOut = isl.d * 0.5 + 0.0035;
      const dx = sx - isl.x;
      const u = Math.max(-0.88, Math.min(0.88, dx / rxOut));
      const zRim = rzOut * Math.sqrt(Math.max(0.16, 1 - u * u));
      const edgeWorldX = isl.x + dx;
      const edgeWorldZ = isl.z + dirSign * zRim;
      const nx = dx / (rxOut * rxOut);
      const nz = (dirSign * zRim) / (rzOut * rzOut);
      const edgeWorldYaw = Math.atan2(nx, nz);
      return makePlaqueAnchor(sx, sz, syaw, edgeWorldX, edgeWorldZ, edgeWorldYaw, {
        isGlassEdge: true,
        isElevatedGlass: false,
        glassThick: 0.016,
      });
    }
    const edgeWorldZ = isl.z + dirSign * (isl.d * 0.5 + 0.018);
    const edgeWorldYaw = dirSign > 0 ? 0 : Math.PI;
    return makePlaqueAnchor(sx, sz, syaw, sx, edgeWorldZ, edgeWorldYaw);
  };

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
      const isl = { key, type: isGlass ? 'glass' : 'drawer', x: -0.18, z: iz, w: iw, h: ih, d: id, useCarrara: i === 0, yaw: 0 };
      islands.push(isl);
      for (let row = 0; row < 2; row++) {
        for (let col = 0; col < 5; col++) {
          const sx = -0.18 - iw * 0.38 + (col / 4) * (iw * 0.76);
          const sz = iz + (row === 0 ? -0.17 : 0.17);
          const syaw = row === 0 ? Math.PI : 0;
          heroFloorSlots.push({
            kind: 'island-item',
            x: sx,
            y: ih,
            z: sz,
            yaw: syaw,
            maxH: 0.32,
            maxW: 0.24,
            fixtureKey: key,
            isHeroSlot: i === 1,
            plaqueAnchor: makeIslandPlaqueAnchor(isl, sx, sz, syaw),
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
        const isl = {
          key,
          type: isHeroDrawer ? 'drawer' : 'glass',
          x: ix,
          z: iz,
          w: iw,
          h: ih,
          d: id,
          useCarrara: i % 2 === 1,
          yaw: 0,
        };
        islands.push(isl);
        // Cap at 2 generously spaced hero sculptures per counter/table (eliminates wide-bronze collisions!)
        const itemsOnIsland = (nDisp <= 10 && iw < 1.05) ? 1 : 2;
        const spanX = hasWideHeroes ? Math.max(0.72, iw - 0.64) : (iw - 0.44);
        for (let k = 0; k < itemsOnIsland; k++) {
          const dx = itemsOnIsland === 1 ? 0 : -spanX * 0.5 + (k / (itemsOnIsland - 1)) * spanX;
          const sx = ix + dx;
          heroFloorSlots.push({
            kind: 'island-item',
            x: sx,
            y: ih,
            z: iz,
            yaw: 0,
            maxH: 1.45,
            maxW: hasWideHeroes ? 0.66 : 0.54,
            surfaceHalfD: id * 0.5,
            fixtureKey: key,
            isHeroSlot: isHeroDrawer,
            plaqueAnchor: makeIslandPlaqueAnchor(isl, sx, iz, 0),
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
          const isl = {
            key,
            type: isDrawer ? 'drawer' : 'glass',
            x: ix,
            z: iz,
            w: iw,
            h: ih,
            d: id,
            useCarrara: l === 1,
            yaw: 0,
          };
          islands.push(isl);
          const per = 2;
          for (let k = 0; k < per; k++) {
            const dx = -0.23 + k * 0.46;
            const sx = ix + dx;
            const syaw = l === 0 ? 0.14 : -0.14;
            heroFloorSlots.push({
              kind: 'island-item',
              x: sx,
              y: ih,
              z: iz,
              yaw: syaw,
              maxH: 1.45,
              maxW: 0.44,
              fixtureKey: key,
              isHeroSlot: r === rows - 1,
              plaqueAnchor: makeIslandPlaqueAnchor(isl, sx, iz, syaw),
            });
          }
        }
      }
    }
  }

  // Assign EVERY display product intelligently to the best matching boutique slot (ZERO products lost, ZERO height clipping!)
  // Process the catalog's curated order. Within 1.5 cm, a wider piece
  // has priority. That pairwise preference is not transitive, so native
  // sort can give different stands in different browsers. Use a fixed
  // sequence of comparisons and insert after ties, preserving existing
  // Chromium placements and the catalog's order for equal dimensions.
  const sortedProds = [];
  for (const product of displayProducts) {
    const size = product.dimensions_cm;
    const height = Number(size?.height) || 18;
    const width = Number(size?.width) || 12;
    let low = 0;
    let high = sortedProds.length;
    while (low < high) {
      const mid = Math.floor((low + high) / 2);
      const other = sortedProds[mid].dimensions_cm;
      const delta = height - (Number(other?.height) || 18);
      const before = Math.abs(delta) > 1.5 ? delta > 0 : width > (Number(other?.width) || 12);
      if (before) high = mid;
      else low = mid + 1;
    }
    sortedProds.splice(low, 0, product);
  }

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

  // A reflective glass shelf doubles the golfer and his club at eye
  // level. Use the available pier for a smaller Jaffa bracket shelf.
  if (roomId === 'professions' && eastAlcoves.length >= 2) {
    const golfer = displayPlacements.find(p => p.product.sku === 'A240' && p.kind === 'alcove-glass');
    const [left, right] = eastAlcoves.slice(0, 2);
    const z = (left.z + right.z) * 0.5;
    const gap = right.z - left.z - (right.alcoveW + left.alcoveW) * 0.5;
    const occupied = corbelShelfSlots.some(s => usedSlots.has(s) && Math.abs(s.z - z) < 0.4);
    if (golfer && gap >= 0.50 && !occupied) {
      const yaw = -Math.PI / 2;
      const wallX = width * 0.5;
      const x = wallX - 0.14;
      const shelfD = 0.24;
      const shelf = {
        kind: 'corbel-shelf', fixtureKey: 'shelf-east-golfer',
        x, y: 1.52, z, yaw, wallX, wallZ: z, shelfD,
        shelfW: Math.min(0.42, gap - 0.14),
        plaqueAnchor: makePlaqueAnchor(x, z, yaw, wallX - shelfD - 0.002, z, yaw),
      };
      corbelShelfSlots.push(shelf);
      usedSlots.add(shelf);
      Object.assign(golfer, shelf);
    }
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
      // Stop baseboard cleanly at the outer edge of the dressed limestone jamb plinth (+0.205 m) so zero skirting clips into stone!
      addSkirtSeg(curX, dop.cx - dop.w * 0.5 - 0.205);
      curX = dop.cx + dop.w * 0.5 + 0.205;
    }
    addSkirtSeg(curX, wallLen * 0.5);

    // Wall-mounted extruded gallery track-light rail with real wall standoff brackets & brass rosettes (ref1.jpg!)
    wg.add(buildWallTrackRail(mats, wallLen, 2.615, 0.092));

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
    const endAo = 0.92 + 0.08 * Math.min(1, endDist * 4.5);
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
      const springAo = 0.88 + 0.12 * Math.pow(archLift, 0.55);
      const bayAo = 0.95 + 0.05 * bayWave;
      const ao = springAo * bayAo * endAo;
      vCol.push(ao, ao * 0.993, ao * 0.982);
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

  // Sculpted transverse whitewashed plaster vault ribs dividing the ceiling into intimate Old Jaffa bays
  // Curve start/end points cleanly into the plaster walls above the 2.615 m track rail (zero rail clipping & zero cut tube ends!)
  for (let b = 1; b < nVaultBays; b++) {
    const rz = -depth * 0.5 + (b / nVaultBays) * depth;
    const ribPts = [new THREE.Vector3(-width * 0.5 - 0.04, WALL_SPRING_H + 0.14, 0)];
    for (let xi = 0; xi <= 20; xi++) {
      const ang = 0.14 + (Math.PI - 0.28) * (1 - xi / 20);
      ribPts.push(new THREE.Vector3(Math.cos(ang) * (width * 0.5 - 0.01), WALL_SPRING_H + Math.sin(ang) * (vaultRise - 0.04), 0));
    }
    ribPts.push(new THREE.Vector3(width * 0.5 + 0.04, WALL_SPRING_H + 0.14, 0));
    const curve = new THREE.CatmullRomCurve3(ribPts);
    const ribMesh = new THREE.Mesh(new THREE.TubeGeometry(curve, 26, 0.075, 10, false), mats.creamTrim);
    ribMesh.scale.set(1, 1, 1.38);
    ribMesh.position.z = rz;
    root.add(ribMesh);
  }

  // Ref 1 shows the plaster springing curving into the wall immediately
  // under the convex mirror. Leave space for both rails and the door trim.
  const spring = new THREE.Shape();
  spring.moveTo(.014,1.772);
  spring.bezierCurveTo(-.092,1.792,-.094,1.932,-.094,2.115);
  spring.lineTo(-.094,2.606);
  spring.lineTo(.014,2.606);
  spring.closePath();
  const corbelGeo = new THREE.ExtrudeGeometry(spring,{
    depth:.238,curveSegments:20,bevelThickness:.014,bevelSize:.014,bevelSegments:6,
  });
  const shoulder=new THREE.Mesh(applyBoxUVs(corbelGeo,1/1.65),sharedPlasterMat);
  shoulder.name='corner-plaster-spring';
  shoulder.receiveShadow=true;
  shoulder.position.set(width/2,0,-depth/2-.001);
  root.add(shoulder);

  // Follow the short painted conduit and wall box at left of the mirror
  // in ref1. Only visible hardware is represented.
  const service=new THREE.Group();
  service.position.set(width/2,0,-depth/2);
  const casing=(x,y,z,w,h,d,r,mat)=>{
    const part=new THREE.Mesh(createBeveledBoxGeometry(w,h,d,r,2,1.5),mat);
    part.position.set(x,y,z);
    service.add(part);
  };
  casing(-.346,2.345,.017,.046,.097,.035,.002,mats.creamLacquer);
  casing(-.346,2.359,.035,.037,.013,.002,.0007,mats.satinBronzeHardware);
  casing(-.346,2.320,.035,.039,.031,.003,.001,mats.creamMolding);
  casing(-.346,2.501,.006,.017,.221,.014,.001,mats.creamMolding);
  casing(-.233,2.610,.006,.252,.016,.014,.001,mats.creamMolding);
  casing(-.113,2.610,.082,.014,.016,.155,.001,mats.creamMolding);
  casing(-.113,2.577,.151,.014,.063,.016,.001,mats.creamMolding);
  root.add(service);

  // The Jaffa corner mirror (ref1) is a shallow convex disc with a dark
  // rolled rim. Sample the actual room, not the unrelated studio HDR.
  const mirrorGrp = new THREE.Group();
  mirrorGrp.name = 'corner-security-mirror';
  mirrorGrp.position.set(width / 2 - .262, 2.362, -depth / 2 + .274);
  mirrorGrp.lookAt(0,.47,.38);
  const aperture = .157;
  const radius = .256;
  const center = Math.sqrt(radius*radius - aperture*aperture);
  const dome = new THREE.SphereGeometry(radius,64,16,0,Math.PI*2,0,Math.asin(aperture/radius));
  dome.rotateX(Math.PI/2).translate(0,0,-center);
  const face = new THREE.Mesh(dome, mats.alcoveMirror);
  const rim = new THREE.Mesh(new THREE.TorusGeometry(aperture,.009,10,56), mats.wroughtIron);
  const back = new THREE.Mesh(new THREE.CylinderGeometry(aperture,aperture-.01,.016,56), mats.satinBronzeHardware);
  back.rotateX(Math.PI/2);
  back.position.z = -.009;
  mirrorGrp.add(face,rim,back);
  // Back stay and service cable seen under the small camera in ref1.
  const mount = new THREE.Group();
  const link=(start,end,r,mat)=>{
    const a=new THREE.Vector3(...start),b=new THREE.Vector3(...end);
    const p=new THREE.Mesh(new THREE.CylinderGeometry(r,r,a.distanceTo(b),r>.013 ? 32:12),mat);
    p.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),b.clone().sub(a).normalize());
    p.position.lerpVectors(a,b,.5);
    mount.add(p);
  };
  const seat = d => mirrorGrp.worldToLocal(new THREE.Vector3(width/2-.108-d,2.512,-depth/2+.151)).toArray();
  link(seat(0),seat(.016),.034,mats.satinBronzeHardware);
  link(seat(.015),[0,.095,-.135],.013,mats.satinBronzeHardware);
  link([0,.095,-.135],[0,0,-.01],.014,mats.satinBronzeHardware);
  link([0,0,-.036],[0,0,-.011],.034,mats.satinBronzeHardware);
  link([0,.095,-.135],[0,.245,-.104],.011,mats.creamLacquer);
  const cable=new THREE.CatmullRomCurve3([[0,.244,-.097],[-.05,.21,-.12],[-.038,.196,-.133],[.011,.185,-.151],[0,.175,-.14],seat(.011)].map(p=>new THREE.Vector3(...p)));
  mount.add(new THREE.Mesh(new THREE.TubeGeometry(cable,18,.003,8,false),mats.wroughtIron));
  link([0,.242,-.116],[0,.242,-.058],.04,mats.creamLacquer);
  const hood = new THREE.Mesh(new THREE.SphereGeometry(.04,32,12,0,Math.PI*2,0,1.29),mats.creamLacquer);
  hood.rotateX(Math.PI/2);
  hood.position.set(0,.242,-.068);
  mount.add(hood);
  link([0,.242,-.047],[0,.242,-.033],.026,mats.creamLacquer);
  link([0,.242,-.034],[0,.242,-.024],.018,mats.wroughtIron);
  const lens = new THREE.Mesh(new THREE.SphereGeometry(.013,24,12),mats.alcoveMirror);
  lens.position.set(0,.242,-.033);
  mount.add(lens);
  mirrorGrp.add(mount);
  root.add(mirrorGrp);

  const probeMat = new THREE.ShaderMaterial({
    name: 'JaffaConvexSilver',
    uniforms: {roomProbe:{value:null}},
    vertexShader: `
      varying vec3 worldPos;
      varying vec3 worldNormal;
      void main() {
        worldPos=(modelMatrix*vec4(position,1.)).xyz;
        worldNormal=mat3(modelMatrix)*normal;
        gl_Position=projectionMatrix*viewMatrix*vec4(worldPos,1.);
      }`,
    fragmentShader: `
      uniform highp samplerCube roomProbe;
      varying vec3 worldPos;
      varying vec3 worldNormal;
      void main() {
        vec3 n=normalize(worldNormal);
        vec3 incident=normalize(worldPos-cameraPosition);
        vec3 reflected=reflect(incident,n);
        vec3 reflectedRoom=textureCube(roomProbe,reflected).rgb;
        float grazing=pow(1.-clamp(dot(-incident,n),0.,1.),5.);
        gl_FragColor=vec4(reflectedRoom*mix(vec3(.90,.91,.88),vec3(.99),grazing),1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  ownedMaterials.push(probeMat);
  let roomProbe, probeDirty=true, captures=0, cost=0;
  let filterTimer=null, lastFilter=null;
  // On desktop only, retain the original all-visible capture while the
  // price slider hides items. The extra target is freed upon restoration.
  const canRetainFull = !isMobile && (!navigator.deviceMemory || navigator.deviceMemory>4);
  let fullProbe=null, restores=0;
  const discardFull = () => {
    fullProbe?.dispose();
    fullProbe=null;
  };
  const visibilityKey = entries => entries.map(e=>e.priceHidden?'0':'1').join('');
  const filterKey = () => [visibilityKey(interactables),
    ...portals.map(p=>visibilityKey(p.neighborRoom?.interactables || []))].join('/');
  const requestFilterCapture = () => {
    // Do not block every pointer event with six scene renders. The
    // gallery applies the filter synchronously to the active room, then
    // its neighbors. Check all three masks when the slider has settled.
    if(!roomProbe || !isActiveRoom)return;
    if(!onTextureReady){probeDirty=true;return;}
    clearTimeout(filterTimer);
    filterTimer=setTimeout(()=>{
      filterTimer=null;
      if(lastFilter!==filterKey()) {
        probeDirty=true;
        onTextureReady();
      }
    },120);
  };
  const releaseProbe = () => {
    clearTimeout(filterTimer);
    filterTimer=null;
    lastFilter=null;
    discardFull();
    face.material=mats.alcoveMirror;
    probeMat.uniforms.roomProbe.value=null;
    roomProbe?.dispose();
    roomProbe=null;
    probeDirty=true;
  };
  // The room is fixed in world space. Refresh the six faces when the room
  // is mounted and when filter visibility changes. Motion of the viewer
  // changes the reflected ray in the shader without another scene pass.
  const captureProbe = (renderer,scene,camera) => {
    if(!probeDirty || !isActiveRoom || !scene.environment || !areArchPbrTexturesLoaded())return;
    face.updateWorldMatrix(true,false);
    _pProj.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
    if(!_pFrustum.setFromProjectionMatrix(_pProj).intersectsObject(face))return;
    const mask = filterKey();
    if (canRetainFull && mask.includes('0') && lastFilter && !lastFilter.includes('0')) {
      fullProbe=roomProbe;
      roomProbe=null;
    } else if (fullProbe && !mask.includes('0')) {
      probeMat.uniforms.roomProbe.value=fullProbe.texture;
      roomProbe?.dispose();
      roomProbe=fullProbe;
      fullProbe=null;
      lastFilter=mask;
      probeDirty=false;
      cost=0;
      restores++;
      return;
    }
    roomProbe ??= new THREE.WebGLCubeRenderTarget(512,{
      type:isWebGL2 ? THREE.HalfFloatType : THREE.UnsignedByteType,
      minFilter:THREE.LinearMipmapLinearFilter,generateMipmaps:true,
    });
    const camera360=new THREE.CubeCamera(.025,22,roomProbe);
    camera360.position.set(0,0,(radius-center)*.5).applyMatrix4(face.matrixWorld);
    const hidden = new Map();
    const setVisible=(o,v)=>{if(o){hidden.set(o,o.visible);o.visible=v;}};
    const shadows=renderer.shadowMap.needsUpdate;
    const previousTarget=renderer.getRenderTarget();
    const activeFace=renderer.getActiveCubeFace();
    const mipLevel=renderer.getActiveMipmapLevel();
    const xr=renderer.xr.enabled;
    try {
      setVisible(mirrorGrp,false);
      setVisible(eastAlcoveMirror?.mesh,false);
      setVisible(alcoveFallbackMesh,true);
      for(const portal of portals){
        setVisible(portal.neighborRoom?.root || portal.previewGroup,true);
      }
      // A pending update belongs to the current room. Let the first
      // cube face build the shadow map, then restore the flag for the
      // main view, whose portal visibility can differ.
      const begin=performance.now();
      // In Three r170 the transmission prepass restores its framebuffer
      // without the face index. That redirects every face containing glass
      // to +X. Keep the explicit face from CubeCamera for those restores
      // only, while retaining the full refractive pass for each face.
      const bindTarget = renderer.setRenderTarget;
      const generateMipmaps = roomProbe.texture.generateMipmaps;
      let probeFace = 0;
      renderer.setRenderTarget = function (target, index, level) {
        if (target === roomProbe) {
          if (index === undefined) index = probeFace;
          else probeFace = index;
        }
        return bindTarget.call(this, target, index, level);
      };
      try {
        camera360.update(renderer,scene);
      } finally {
        renderer.setRenderTarget = bindTarget;
        roomProbe.texture.generateMipmaps = generateMipmaps;
      }
      cost=performance.now()-begin;
      probeMat.uniforms.roomProbe.value=roomProbe.texture;
      face.material=probeMat;
      lastFilter=mask;
      probeDirty=false;
      captures++;
    } finally {
      renderer.xr.enabled=xr;
      if (renderer.getRenderTarget() !== previousTarget ||
          renderer.getActiveCubeFace() !== activeFace ||
          renderer.getActiveMipmapLevel() !== mipLevel) {
        renderer.setRenderTarget(previousTarget,activeFace,mipLevel);
      }
      hidden.forEach((v,o)=>o.visible=v);
      renderer.shadowMap.needsUpdate=shadows;
    }
  };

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
  const unitPlaneGeo = new THREE.PlaneGeometry(1, 1);
  const bevelFrameGeo = createBeveledBoxGeometry(1, 1, 1, 0.08, 2, 2.5);
  const bevelPadGeo = isJewellery ? createBeveledBoxGeometry(1, 1, 1, 0.09, 2, 2.0) : null;
  const padShadowGeo = isJewellery ? new THREE.PlaneGeometry(1, 1) : null;
  if (padShadowGeo) padShadowGeo.rotateX(-Math.PI / 2);

  const roomScratchGeos = [unitBoxGeo, unitPlaneGeo, bevelFrameGeo];
  if (bevelPadGeo) roomScratchGeos.push(bevelPadGeo);
  if (padShadowGeo) roomScratchGeos.push(padShadowGeo);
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

  // Batch A: Architectural Classical Turned Cream Columns with Molded Base/Capital, Brass Necking & Beveled Stone Top (ref1/ref2!)
  if (roundCols.length > 0) {
    const n = roundCols.length;
    const rc = createClassicalRoundColumnGeos();
    const imBase = new THREE.InstancedMesh(rc.baseGeo, mats.creamMolding, n);
    const imShaft = new THREE.InstancedMesh(rc.shaftGeo, mats.creamLacquer, n);
    const imCap = new THREE.InstancedMesh(rc.capGeo, mats.creamMolding, n);
    const imBrass = new THREE.InstancedMesh(rc.brassCollarGeo, mats.antiqueGoldTrim, n);
    const imTopBlk = new THREE.InstancedMesh(rc.topGeo, mats.blackGraniteTop, n);
    const imTopCar = new THREE.InstancedMesh(rc.topGeo, mats.carraraTop, n);
    const imShadow = new THREE.InstancedMesh(rc.shadowGeo, mats.contactShadowCircle, n);
    imBase.castShadow = !isMegaRoom;
    imBase.receiveShadow = true;
    imShaft.castShadow = !isMegaRoom;
    imShaft.receiveShadow = true;
    imCap.castShadow = !isMegaRoom;
    imCap.receiveShadow = true;
    imTopBlk.castShadow = !isMegaRoom;
    imTopCar.castShadow = !isMegaRoom;
    imTopBlk.receiveShadow = true;
    imTopCar.receiveShadow = true;

    const grpBatches = [imBase, imShaft, imCap, imBrass, imTopBlk, imTopCar, imShadow];
    for (const im of grpBatches) {
      im.frustumCulled = false;
      instancedMeshes.push(im);
      root.add(im);
    }

    roundCols.forEach((pl, i) => {
      const { x, y: h, z, yaw, plinthW, useCarrara } = pl;
      const w = plinthW || 0.38;
      const baseH = 0.095;
      const topH = 0.028;
      const brassH = 0.009;
      const capH = 0.078;
      const shaftH = Math.max(0.08, h - baseH - capH - brassH - topH);
      tmpQuat.setFromAxisAngle(yAxis, yaw);
      const put = (im, py, sx, sy, sz) => {
        tmpPos.set(x, py, z);
        tmpScale.set(sx, sy, sz);
        tmpMat.compose(tmpPos, tmpQuat, tmpScale);
        im.setMatrixAt(i, tmpMat);
        addInstRecord(pl, im, i, tmpMat);
      };
      put(imShadow, 0.0025, w + 0.14, 1, w + 0.14);
      put(imBase, baseH * 0.5, w + 0.044, baseH, w + 0.044);
      put(imShaft, baseH + shaftH * 0.5, w - 0.082, shaftH, w - 0.082);
      put(imCap, h - topH - brassH - capH * 0.5, w + 0.028, capH, w + 0.028);
      put(imBrass, h - topH - brassH * 0.5, w - 0.006, brassH, w - 0.006);
      if (useCarrara) {
        put(imTopCar, h - topH * 0.5, w + 0.044, topH, w + 0.044);
        imTopBlk.setMatrixAt(i, hiddenInstMatrix);
      } else {
        put(imTopBlk, h - topH * 0.5, w + 0.044, topH, w + 0.044);
        imTopCar.setMatrixAt(i, hiddenInstMatrix);
      }
    });
    for (const im of grpBatches) im.instanceMatrix.needsUpdate = true;
  }

  // Batch B: Classical Square Paneled Cream Pedestals with Stepped Base/Capital, Brass Reveal & Beveled Stone Top (ref1/ref2!)
  if (squareCols.length > 0) {
    const n = squareCols.length;
    const sc = createClassicalSquarePedestalGeos();
    const imBase = new THREE.InstancedMesh(sc.baseGeo, mats.creamMolding, n);
    const imShaft = new THREE.InstancedMesh(sc.shaftGeo, mats.creamLacquer, n);
    const imCap = new THREE.InstancedMesh(sc.capGeo, mats.creamMolding, n);
    const imBrass = new THREE.InstancedMesh(sc.brassCollarGeo, mats.antiqueGoldTrim, n);
    const imTopBlk = new THREE.InstancedMesh(sc.topGeo, mats.blackGraniteTop, n);
    const imTopCar = new THREE.InstancedMesh(sc.topGeo, mats.carraraTop, n);
    const imShadow = new THREE.InstancedMesh(sc.shadowGeo, mats.contactShadowRect, n);
    imBase.castShadow = !isMegaRoom;
    imBase.receiveShadow = true;
    imShaft.castShadow = !isMegaRoom;
    imShaft.receiveShadow = true;
    imCap.castShadow = !isMegaRoom;
    imCap.receiveShadow = true;
    imTopBlk.castShadow = !isMegaRoom;
    imTopCar.castShadow = !isMegaRoom;
    imTopBlk.receiveShadow = true;
    imTopCar.receiveShadow = true;

    const grpBatches = [imBase, imShaft, imCap, imBrass, imTopBlk, imTopCar, imShadow];
    for (const im of grpBatches) {
      im.frustumCulled = false;
      instancedMeshes.push(im);
      root.add(im);
    }

    squareCols.forEach((pl, i) => {
      const { x, y: h, z, yaw, plinthW, useCarrara } = pl;
      const w = plinthW || 0.38;
      const baseH = 0.095;
      const topH = 0.028;
      const brassH = 0.009;
      const capH = 0.078;
      const shaftH = Math.max(0.08, h - baseH - capH - brassH - topH);
      tmpQuat.setFromAxisAngle(yAxis, yaw);
      const put = (im, py, sx, sy, sz) => {
        tmpPos.set(x, py, z);
        tmpScale.set(sx, sy, sz);
        tmpMat.compose(tmpPos, tmpQuat, tmpScale);
        im.setMatrixAt(i, tmpMat);
        addInstRecord(pl, im, i, tmpMat);
      };
      put(imShadow, 0.0025, w + 0.15, 1, w + 0.15);
      put(imBase, baseH * 0.5, w + 0.050, baseH, w + 0.050);
      put(imShaft, baseH + shaftH * 0.5, w - 0.068, shaftH, w - 0.068);
      put(imCap, h - topH - brassH - capH * 0.5, w + 0.032, capH, w + 0.032);
      put(imBrass, h - topH - brassH * 0.5, w - 0.008, brassH, w - 0.008);
      if (useCarrara) {
        put(imTopCar, h - topH * 0.5, w + 0.048, topH, w + 0.048);
        imTopBlk.setMatrixAt(i, hiddenInstMatrix);
      } else {
        put(imTopBlk, h - topH * 0.5, w + 0.048, topH, w + 0.048);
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

  // Build every display sculpture + its museum-grade price lectern + beveled jewelry riser + focus pose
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

    // Beveled Nero Assoluto granite & brushed-brass jewelry display riser pad (strictly for miniature jewellery on glass/islands)
    let ySurface = y;
    const blackNickel = ['C100A', 'C100B', 'C005A'].includes(product.sku);
    const chainBoard = product.sku === 'C100';
    const supportedPendant = blackNickel || chainBoard || product.sku === 'C021';
    let displayPad = null;
    const footW = Math.max((product.dimensions_cm?.width || 12) / 100, 0.07);
    const footL = Math.max((product.dimensions_cm?.length || 10) / 100, 0.07);
    const hM = Math.max((product.dimensions_cm?.height || 15) / 100, 0.12);
    if (isJewellery && (supportedPendant || kind === 'island-item' || kind === 'alcove-glass' || kind === 'window-upper')) {
      const padW = Math.min(0.14, Math.max(0.09, footW + 0.03));
      const padD = Math.min(0.13, Math.max(0.09, footL + 0.03));
      const padH = 0.014;
      displayPad = new THREE.Group();
      displayPad.position.set(0, y, 0);
      displayPad.scale.set(padW, 1, padD);

      const padShadow = new THREE.Mesh(padShadowGeo, mats.contactShadowRect);
      padShadow.scale.set(1.16, 1, 1.16);
      padShadow.position.y = 0.0008;
      displayPad.add(padShadow);

      const padBaseBrass = new THREE.Mesh(bevelPadGeo, mats.antiqueGoldTrim);
      padBaseBrass.scale.set(0.96, 0.0035, 0.96);
      padBaseBrass.position.y = 0.00175;
      displayPad.add(padBaseBrass);

      const padBody = new THREE.Mesh(bevelPadGeo, blackNickel && product.sku !== 'C005A' ? mats.carraraTop : mats.blackGraniteTop);
      padBody.scale.set(1.0, padH - 0.003, 1.0);
      padBody.position.y = 0.003 + (padH - 0.003) * 0.5;
      padBody.castShadow = true;
      padBody.receiveShadow = true;
      displayPad.add(padBody);

      plinthGroup.add(displayPad);
      ySurface = y + padH;
    }

    // The small pendants need a backing to separate the open silver
    // filigree from reflected shelves. Black nickel needs the lighter stone.
    // Carry the small black-nickel castings on the return of their
    // pale mounting board. Preserve the visible tips and depth of the bail.
    let jewelleryRest = null;
    const restHeight = supportedPendant ? 0.005 : 0;
    if (supportedPendant) {
      jewelleryRest = new THREE.Mesh(bevelPadGeo, blackNickel ? mats.carraraTop : mats.jewelleryBacking);
      jewelleryRest.receiveShadow = true;
      jewelleryRest.position.y = ySurface + restHeight * .5;
      jewelleryRest.visible = false;
      plinthGroup.add(jewelleryRest);
      ySurface += restHeight;
    }
    let jewelleryMount = null;
    if (isJewellery && (supportedPendant || ['alcove-glass', 'window-upper', 'alcove-sill'].includes(kind))) {
      jewelleryMount = new THREE.Mesh(bevelPadGeo, blackNickel ? mats.carraraTop : mats.jewelleryBacking);
      jewelleryMount.visible = false;
      jewelleryMount.receiveShadow = true;
      plinthGroup.add(jewelleryMount);
    }

    // The two chain ends rest on a pair of satin brass pins on the
    // display board. Both positions are taken from the model extents.
    const chainPins = [];
    if (chainBoard) {
      const pinGeo = new THREE.CylinderGeometry(.00072,.00072,1,24);
      pinGeo.rotateX(Math.PI / 2);
      roomScratchGeos.push(pinGeo);
      for (const side of [-1,1]) {
        const pin = new THREE.Mesh(pinGeo, mats.brushedBrass);
        pin.visible = false;
        plinthGroup.add(pin);
        chainPins.push({pin,side});
      }
    }

    // Stand hardware only. C100A and C100B have a transverse bore,
    // while the ring on C021 faces the viewer. Keep the posts behind
    // the front of the relief and locate them from the first fitted size.
    const transverseLoop = product.sku === 'C100A' || product.sku === 'C100B';
    const frontLoop = product.sku === 'C021';
    let displayHook;
    if (transverseLoop || frontLoop) {
      const path = new THREE.CurvePath();
      const at = (x,z) => new THREE.Vector3(x * .001, 0, z * .001);
      if (transverseLoop) {
        path.add(new THREE.LineCurve3(at(-3.6,-7.0), at(-3.6,-1.4)));
        path.add(new THREE.CubicBezierCurve3(at(-3.6,-1.4), at(-3.6,-.63), at(-2.97,0), at(-2.2,0)));
        path.add(new THREE.LineCurve3(at(-2.2,0), at(4,0)));
      } else {
        path.add(new THREE.LineCurve3(at(-.4,-6.2), at(-.4,2.1)));
      }
      const hookGeo = new THREE.TubeGeometry(path, 32, .00059, 16, false);
      roomScratchGeos.push(hookGeo);
      displayHook = new THREE.Mesh(hookGeo, mats.brushedBrass);
      const endGeo = new THREE.SphereGeometry(.00064, 20, 12);
      roomScratchGeos.push(endGeo);
      const endStop = new THREE.Mesh(endGeo, mats.brushedBrass);
      endStop.position.copy(path.getPoint(1));
      displayHook.add(endStop);
      displayHook.visible = false;
      plinthGroup.add(displayHook);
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

    // Museum-grade beveled brushed-brass & obsidian rail/fascia plaque mounted strictly BELOW the display surface y
    // so NO sign ever hides any part of any sculpture from entry, orbit, or zoomed product views!
    const labelMat = getSharedLabelMaterial(product);
    const labelGroup = new THREE.Group();
    const anchor = pl.plaqueAnchor || null;
    const isGlassEdge = Boolean(anchor?.isGlassEdge);
    const isElevatedGlass = Boolean(anchor?.isElevatedGlass);

    let cardW = 0.120;
    let cardH = 0.032;
    let padWBezel = 0.008;
    let padHBezel = 0.006;
    let plaqueTilt = -0.14;

    if (kind === 'column') {
      const pw = plinthW || 0.38;
      if (pl.standStyle === 'drawer') {
        // Slim stone-lip plaque matching drawer counters (fits strictly inside 42mm top slab + brass band -> leaves all 3 drawers & keyhole open!)
        cardW = 0.122;
        cardH = 0.034;
        padWBezel = 0.008;
        padHBezel = 0.006;
        plaqueTilt = -0.14;
      } else {
        cardW = Math.min(pw * 0.54, 0.195);
        cardH = 0.060;
        padWBezel = 0.010;
        padHBezel = 0.010;
        plaqueTilt = -0.14;
      }
    } else if (fixtureKey === 'shelf-east-golfer') {
      cardW = 0.086;
      cardH = 0.023;
      padWBezel = 0.006;
      padHBezel = 0.006;
      plaqueTilt = -0.08;
    } else if (isJewellery) {
      if (isGlassEdge) {
        cardW = 0.086;
        cardH = 0.023;
      } else {
        cardW = 0.092;
        cardH = 0.026;
      }
      padWBezel = 0.006;
      padHBezel = 0.006;
      plaqueTilt = isElevatedGlass ? -0.06 : -0.14;
    } else if (isGlassEdge) {
      cardW = 0.108;
      cardH = 0.027;
      padWBezel = 0.006;
      padHBezel = 0.006;
      plaqueTilt = isElevatedGlass ? -0.06 : -0.14;
    } else {
      cardW = 0.120;
      cardH = 0.032;
      padWBezel = 0.008;
      padHBezel = 0.006;
      plaqueTilt = kind === 'corbel-shelf' ? -0.08 : -0.14;
    }

    const frameW = cardW + padWBezel;
    const frameH = cardH + padHBezel;
    const cardPivot = new THREE.Group();

    const brassBezel = new THREE.Mesh(bevelFrameGeo, mats.brushedBrass);
    brassBezel.scale.set(frameW, frameH, 0.006);
    brassBezel.position.set(0, 0, -0.0028);
    brassBezel.castShadow = false;
    cardPivot.add(brassBezel);

    const obsidianMatStep = new THREE.Mesh(unitBoxGeo, mats.darkPlinthBase);
    obsidianMatStep.scale.set(cardW + 0.0025, cardH + 0.0025, 0.0014);
    obsidianMatStep.position.set(0, 0, 0.0005);
    cardPivot.add(obsidianMatStep);

    const labelMesh = new THREE.Mesh(unitPlaneGeo, labelMat);
    labelMesh.scale.set(cardW, cardH, 1);
    labelMesh.position.set(0, 0, 0.0015);
    cardPivot.add(labelMesh);
    labelGroup.add(cardPivot);

    const absTilt = Math.abs(plaqueTilt);
    const halfProjY = frameH * 0.5 * Math.cos(absTilt) + 0.0032 * Math.sin(absTilt);
    const backClearZ = 0.004 + frameH * 0.5 * Math.sin(absTilt) + 0.0022;
    const maxSurfaceHalfD = anchor
      ? Math.max(0.08, anchor.lipLocalZ)
      : (pl.surfaceHalfD || 0.24);

    if (kind === 'column') {
      const pw = plinthW || 0.38;
      if (pl.standStyle === 'drawer') {
        // Mount flush on the overhanging stone countertop slab lip strictly below y (0 occlusion & 0 drawer overlap!)
        const lipZ = (pw * 0.92) * 0.5 + 0.018;
        const yC = (y - 0.002) - halfProjY;
        labelGroup.position.set(0, yC, lipZ);
        cardPivot.position.set(0, 0, backClearZ);
      } else if (pl.standStyle === 'round') {
        // Mount cleanly on the upper turned shaft strictly below the flared classical capital (y - 0.115)
        labelGroup.position.set(0, y - 0.155, (pw - 0.082) * 0.5 + 0.015);
      } else {
        // Mount cleanly on the upper paneled square shaft strictly below the flared capital (y - 0.115)
        labelGroup.position.set(0, y - 0.155, (pw - 0.068) * 0.5 + 0.014);
      }
      cardPivot.rotation.x = plaqueTilt;
      // Twin brushed-brass rear mounting standoffs anchoring the plaque physically into the column/slab face
      const pinOff = cardW * 0.30;
      const pinLen = pl.standStyle === 'drawer' ? backClearZ + 0.010 : 0.024;
      for (const px of [-pinOff, pinOff]) {
        const peg = new THREE.Mesh(unitBoxGeo, mats.antiqueGoldTrim);
        peg.scale.set(0.0065, 0.0065, pinLen);
        peg.position.set(px, 0, -pinLen * 0.5 - 0.002);
        cardPivot.add(peg);
      }
    } else {
      // Front-fascia / under-glass-rim architectural plaque mount strictly BELOW top display surface y!
      const lipX = anchor ? anchor.lipLocalX : 0;
      const lipZ = anchor ? anchor.lipLocalZ : maxSurfaceHalfD;
      const lipYaw = anchor ? anchor.lipRelYaw : 0;
      const glassT = anchor?.glassThick || 0.012;
      const topCapY = isElevatedGlass ? (y - glassT - 0.0015) : (y - 0.0025);
      const yCenter = topCapY - halfProjY;

      labelGroup.position.set(lipX, yCenter, lipZ);
      labelGroup.rotation.y = lipYaw;
      cardPivot.position.set(0, 0, backClearZ);
      cardPivot.rotation.x = plaqueTilt;

      const pinOff = cardW * 0.30;
      if (isGlassEdge) {
        // Twin sleek brushed-brass under-glass bond plates + vertical drop tabs (100% below glass surface y!)
        const glassBotRelY = (y - glassT) - yCenter;
        for (const px of [-pinOff, pinOff]) {
          const underPad = new THREE.Mesh(unitBoxGeo, mats.antiqueGoldTrim);
          underPad.scale.set(0.011, 0.003, 0.018);
          underPad.position.set(px, glassBotRelY - 0.0015, -0.007);
          labelGroup.add(underPad);

          const tabTopY = glassBotRelY - 0.002;
          const tabBotY = Math.min(-frameH * 0.15, tabTopY - 0.006);
          const tabH = tabTopY - tabBotY;
          const dropTab = new THREE.Mesh(unitBoxGeo, mats.brushedBrass);
          dropTab.scale.set(0.007, tabH, 0.004);
          dropTab.position.set(px, tabBotY + tabH * 0.5, 0.001);
          labelGroup.add(dropTab);

          const pinBridge = new THREE.Mesh(unitBoxGeo, mats.antiqueGoldTrim);
          pinBridge.scale.set(0.006, 0.006, backClearZ + 0.002);
          pinBridge.position.set(px, 0, backClearZ * 0.5 - 0.001);
          labelGroup.add(pinBridge);
        }
      } else {
        // Twin brushed-brass horizontal standoff pins anchoring cleanly back into stone countertop / marble sill / corbel fascia
        const pinLen = backClearZ + 0.010;
        for (const px of [-pinOff, pinOff]) {
          const peg = new THREE.Mesh(unitBoxGeo, mats.antiqueGoldTrim);
          peg.scale.set(0.006, 0.006, pinLen);
          peg.position.set(px, 0, -pinLen * 0.5 - 0.002);
          cardPivot.add(peg);
        }
      }
    }
    plinthGroup.add(labelGroup);

    // Dynamic post-load fitter: once actual GLB bounds attach, resize jewelry pad safely without ever moving plaque above y!
    // The base touches a small area of the stand. Use the existing
    // contact texture aligned to that footprint, clear of the plaque.
    if (transverseLoop) {
      // Low shelf beneath the tip. Keep the front face of the pendant
      // unobstructed and the brass inside the return of the stone foot.
      const stop = new THREE.Mesh(bevelPadGeo, mats.brushedBrass);
      stop.scale.set(.019, .0028, .011);
      stop.position.set(0, ySurface + .0014, -.00035);
      stop.receiveShadow = true;
      plinthGroup.add(stop);
      ySurface += .0028;
    }
    // The open Shalom mezuzah has wall fixing points at both ends.
    // Present it on a separate dark gallery board as in the shop.
    // Measured rear tangent is 4.561 mm behind the body centre.
    const wallPiece = product.sku === 'F100-Silver';
    if (wallPiece) {
      const backing = new THREE.Mesh(bevelFrameGeo, mats.jewelleryBacking);
      backing.scale.set(.078, .154, .024);
      backing.position.set(0, ySurface + .077, -.004561 - .012);
      backing.castShadow = backing.receiveShadow = true;
      plinthGroup.add(backing);
    }
    const contact = supportedPendant || wallPiece || product.sku === 'F140'
      ? new THREE.Mesh(unitPlaneGeo, mats.contactShadowRect) : null;
    if (contact) {
      contact.rotation.x = -Math.PI / 2;
      contact.position.y = ySurface + .00014;
      contact.visible = false;
      plinthGroup.add(contact);
    }
    // Once installed, the fixture stays in room coordinates. Tiny
    // differences between the two compressed bounds used to move it.
    let mountSize;
    const fitPlaqueAndPadToActualBounds = (actualSize) => {
      if (!actualSize) return;
      mountSize ||= actualSize.clone();
      actualSize=mountSize;
      if (contact) {
        if (supportedPendant) contact.scale.set(.013, .010, 1);
        else if (wallPiece) {
          contact.scale.set(.098, .048, 1);
          contact.position.z = -.015;
        }
        else contact.scale.set(actualSize.x * 1.21, actualSize.z * .86, 1);
        contact.visible = true;
      }
      // The stand dimensions include minimum clearances. Center the lens
      // on the measured piece and its accessories, independent of those clearances.
      if (isJewellery || sculpture.userData.productSize || actualSize.y < 0.12) {
        focusTarget.y = ySurface + actualSize.y * 0.5;
        if (fixtureKey === 'shelf-east-golfer') focusTarget.y -= .014;
      }
      if (jewelleryMount) {
        const step = transverseLoop ? .0028 : 0;
        const mountH = actualSize.y + 0.013 + step;
        jewelleryMount.scale.set(Math.max(0.052, actualSize.x + (transverseLoop ? .063 : blackNickel ? .036 : .024)), mountH, 0.006);
        // C005A also bears on its board at the upper boss. The two rear
        // extrema measure 5.547 and 5.568 mm from the stand origin. Fit the
        // near casting and keep the board still across detail switches.
        const boardFace = product.sku === 'C005A' ? -.005547 : -actualSize.z * .5 - .0005;
        jewelleryMount.position.set(0, ySurface - step + mountH / 2, boardFace - .003);
        if (jewelleryRest) {
          // Rear face of the 6 mm board. Extend 4 mm beyond the front.
          const front = actualSize.z * .5 + .004;
          const back = boardFace - .006;
          jewelleryRest.scale.set(jewelleryMount.scale.x + .001, restHeight, front - back);
          jewelleryRest.position.z = (front + back) * .5;
          jewelleryRest.visible = true;
        }
        for (const {pin,side} of chainPins) {
          const length = actualSize.z / 2 + .00135;
          pin.position.set(side * (actualSize.x / 2 - .0004), ySurface + actualSize.y - .00035, .00085 - length / 2);
          pin.scale.z = length;
          pin.visible = true;
        }
        if (displayHook) {
          // The upper bore walls are 1.61 and 1.81 mm below the apex.
          displayHook.position.y = ySurface + actualSize.y - (transverseLoop ? .00220 : .00240);
          displayHook.visible = true;
        }
        jewelleryMount.visible = true;
      }
      if (displayPad) {
        const maxPadW = kind === 'island-item' ? 0.22 : 0.18;
        const maxPadD = Math.min(0.18, maxSurfaceHalfD * 1.65);
        displayPad.scale.x = Math.min(maxPadW, Math.max(displayPad.scale.x, actualSize.x + 0.020));
        displayPad.scale.z = Math.min(maxPadD, Math.max(displayPad.scale.z, actualSize.z + 0.020));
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
    const rawFocusY = Math.min(2.02, Math.max(1.16, ySurface + hM * 0.56 + 0.10));
    // Move off-axis when the first west plinth is in front of a
    // north-wall column. Preserve the camel and Toledo viewing angles.
    const cornerPlinth = kind === 'column' && yaw === 0 && displayPlacements.some(other =>
      other.kind === 'column' && other.z > z && other.z < z + 1 && Math.abs(other.x - x) < 0.35);
    const lateralView = cornerPlinth ? 0.58 : product.sku === 'D280' ? 0.55 : product.sku === 'F080-S' ? 0.45 : 0.10;
    // See the base clear of its reflection, including the two globes
    // on the Jerusalem sill. Look down over the west window rail.
    const offset = { K200: -0.83, M03B: 0.56, C021: -0.28, A260: -0.82 };
    const mirrorView = kind === 'alcove-sill' || kind === 'alcove-glass';
    const across = transverseLoop ? -.225 : mirrorView ? offset[product.sku] ?? lateralView : lateralView;
    const raised = product.sku === 'M03A' && kind === 'window-lower' ? 0.41 : mirrorView && product.sku === 'C021' ? 0.065 : 0;
    const focusPos = new THREE.Vector3(x, rawFocusY + raised, z)
      .addScaledVector(fwd, viewDist)
      .addScaledVector(right, viewDist * across);
    // Keep focusPos cleanly inside the cozy boutique room walls
    focusPos.x = Math.max(-width * 0.5 + 0.52, Math.min(width * 0.5 - 0.52, focusPos.x));
    focusPos.z = Math.max(-depth * 0.5 + 0.52, Math.min(depth * 0.5 - 0.52, focusPos.z));

    const entry = {
      hitMesh,
      labelMesh,
      labelGroup,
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

    // Sculpted gallery brass & chrome swan-neck picture light sconce above wall work
    const barW = Math.min(wM * 0.72, 0.42);
    const builtPicLight = buildGalleryPictureLight(mats, barW);
    builtPicLight.group.position.set(0, hM * 0.5 + 0.11, 0);
    mountGroup.add(builtPicLight.group);
    const picBar = builtPicLight.pickMeshes[1];
    const picArm = builtPicLight.pickMeshes[0];

    const labelMat = getSharedLabelMaterial(product);
    const wallLabelGroup = new THREE.Group();
    wallLabelGroup.position.set(0, -hM * 0.5 - 0.11, 0.018);
    const wallBrassBezel = new THREE.Mesh(bevelFrameGeo, mats.brushedBrass);
    wallBrassBezel.scale.set(0.214, 0.074, 0.007);
    wallBrassBezel.position.set(0, 0, -0.0032);
    wallLabelGroup.add(wallBrassBezel);
    const wallObsidianStep = new THREE.Mesh(unitBoxGeo, mats.darkPlinthBase);
    wallObsidianStep.scale.set(0.204, 0.066, 0.0015);
    wallObsidianStep.position.set(0, 0, 0.0005);
    wallLabelGroup.add(wallObsidianStep);
    const labelMesh = new THREE.Mesh(unitPlaneGeo, labelMat);
    labelMesh.scale.set(0.20, 0.062, 1);
    labelMesh.position.set(0, 0, 0.0016);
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

    // The XL Owl's bracket is shown in profile in the reference. Rotate
    // the whole piece so the bracket meets the wall.
    const bracketMount = product.sku === 'D350';
    if (bracketMount) {
      sculpture.rotation.y = -Math.PI / 3;
      focusPos.x -= viewDist * 0.8;
    }
    const fitWallPlaqueToBounds = (actualSize) => {
      if (!actualSize) return;
      // Use the actual back plane. Catalog depth may differ from the mesh.
      if (bracketMount) {
        sculpture.updateWorldMatrix(true, true);
        const b = new THREE.Box3().setFromObject(sculpture, true);
        const center = mountGroup.worldToLocal(b.getCenter(new THREE.Vector3()));
        sculpture.position.x -= center.x;
        // The mount's origin is 30 mm in front of the plaster.
        sculpture.position.z += (b.max.z - b.min.z) * 0.5 - center.z - 0.03;
      } else {
        sculpture.position.z = actualSize.z * 0.5 + 0.01;
      }
      const topY = -hM * 0.5 + actualSize.y;
      builtPicLight.group.position.y = Math.max(hM * 0.5, topY) + 0.11;
      wallLabelGroup.position.y = -hM * 0.5 - 0.11;
    };

    const entry = {
      hitMesh,
      labelMesh,
      labelGroup: wallLabelGroup,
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
      onModelBoundsReady: fitWallPlaqueToBounds,
    };
    sculpture.userData.entryRef = entry;
    if (sculpture.userData?.actualSize) {
      fitWallPlaqueToBounds(sculpture.userData.actualSize);
    }
    hitMesh.userData.interactable = entry;
    interactables.push(entry);
  }

  // 11. Instanced Articulated Museum Track Spotlights along the Perimeter Track Rails + Warm Plaster Wall-Wash Scallops (ref1.jpg!)
  const spotDefs = []; // { x, y, z, yaw, washPos: [wx, wy, wz] | null }
  const railY = 2.602; // Exact underside of wall track rail (y=2.615 - 0.013)
  const railOff = 0.092; // Exact railZ standoff from wall -> 100% locked onto track channel!
  const wallSpotsZ = Math.max(4, Math.round(depth / 1.35));
  for (let i = 0; i < wallSpotsZ; i++) {
    const sz = -depth * 0.5 + 0.8 + (i / Math.max(1, wallSpotsZ - 1)) * (depth - 1.6);
    // West wall (yaw = +PI/2, local +Z -> +X into room): keep clear of sandstone arch keystones!
    if (westWindows.every((w) => Math.abs(sz - w.z) > 0.48)) {
      const clearForWash = westWindows.every((w) => Math.abs(sz - w.z) > w.archW * 0.5 + 0.36);
      spotDefs.push({
        x: -width * 0.5 + railOff,
        y: railY,
        z: sz,
        yaw: Math.PI / 2,
        washPos: clearForWash ? [-width * 0.5 + 0.0028, 1.98, sz] : null,
      });
    }
    // East wall (yaw = -PI/2, local +Z -> -X into room): check alcove arch cutouts before placing wall-wash scallop!
    const clearEastWash = eastAlcoves.every((a) => Math.abs(sz - a.z) > a.alcoveW * 0.5 + 0.28);
    spotDefs.push({
      x: width * 0.5 - railOff,
      y: railY,
      z: sz,
      yaw: -Math.PI / 2,
      washPos: clearEastWash ? [width * 0.5 - 0.0028, 1.98, sz] : null,
    });
  }
  const wallSpotsX = Math.max(3, Math.round(width / 1.45));
  for (let i = 0; i < wallSpotsX; i++) {
    const sx = -width * 0.5 + 0.85 + (i / Math.max(1, wallSpotsX - 1)) * (width - 1.7);
    // Keep North-wall spotlights cleanly clear of the North doorway room nameplate so text is never obstructed!
    if (nextRoomMeta && Math.abs(sx - doorCenterX) <= 0.80) continue;
    const clearNorthWash = !nextRoomMeta || Math.abs(sx - doorCenterX) > DOOR_W * 0.5 + 0.44;
    spotDefs.push({
      x: sx,
      y: railY,
      z: -depth * 0.5 + railOff,
      yaw: 0,
      washPos: clearNorthWash ? [sx, 1.98, -depth * 0.5 + 0.0028] : null,
    });
  }
  if (spotDefs.length > 0) {
    const sg = createGalleryTrackSpotlightGeos();
    const n = spotDefs.length;
    const imDark = new THREE.InstancedMesh(sg.darkGeo, mats.satinBronzeHardware, n);
    const imChrome = new THREE.InstancedMesh(sg.chromeGeo, mats.polishedChromeLight, n);
    const imBrass = new THREE.InstancedMesh(sg.brassGeo, mats.antiqueGoldTrim, n);
    const imBulb = new THREE.InstancedMesh(sg.bulbGeo, mats.bulbEmitter, n);
    const imLens = new THREE.InstancedMesh(sg.lensGeo, mats.opticLensGlass, n);
    const spotBatches = [imDark, imChrome, imBrass, imBulb, imLens];
    for (const im of spotBatches) {
      im.frustumCulled = false;
      instancedMeshes.push(im);
      root.add(im);
    }

    const sOne = new THREE.Vector3(1, 1, 1);
    const washList = [];
    spotDefs.forEach((sp, idx) => {
      tmpQuat.setFromAxisAngle(yAxis, sp.yaw);
      tmpPos.set(sp.x, sp.y, sp.z);
      tmpMat.compose(tmpPos, tmpQuat, sOne);
      for (const im of spotBatches) im.setMatrixAt(idx, tmpMat);
      if (sp.washPos) washList.push({ pos: sp.washPos, yaw: sp.yaw });
    });
    for (const im of spotBatches) im.instanceMatrix.needsUpdate = true;

    // Warm parabolic light-cone wall-wash scallops on solid lime-plaster wall bays (exact ref1.jpg feel!)
    if (washList.length > 0) {
      const washGeo = new THREE.PlaneGeometry(0.92, 1.24);
      const imWash = new THREE.InstancedMesh(washGeo, mats.wallWashScallop, washList.length);
      imWash.frustumCulled = false;
      washList.forEach((wItem, idx) => {
        tmpQuat.setFromAxisAngle(yAxis, wItem.yaw);
        tmpPos.set(wItem.pos[0], wItem.pos[1], wItem.pos[2]);
        tmpMat.compose(tmpPos, tmpQuat, sOne);
        imWash.setMatrixAt(idx, tmpMat);
      });
      imWash.instanceMatrix.needsUpdate = true;
      instancedMeshes.push(imWash);
      root.add(imWash);
    }
  }

  // 12. Room Lighting Layout Descriptor (driven by constant-count scene-level lightRig in main.js -> ZERO shader recompiles & seamless threshold lighting!)
  const lightLayout = {
    keyPos: [-width * 0.38, CEILING_H + 1.8, depth * 0.22],
    shSpan: Math.max(width, depth) * 0.65,
    spotDefs: [
      // East alcove, mirror niche & column parade warm gallery track-light cone
      [width * 0.5 - 0.55, 2.58, -depth * 0.08, width * 0.5, 1.22, -depth * 0.14, 24.0, 0.78],
      // Center showcase islands, West sandstone storefront arch & foreground sculptures
      [-width * 0.10, 2.66, depth * 0.14, -width * 0.26, 1.02, -depth * 0.04, 26.0, 0.82],
    ],
    washPoints: [
      // Balanced interior room-fill wash points (offset ~0.74 m off plaster walls to avoid wall-burn hotspots while bathing vault, alcoves & products evenly!)
      [width * 0.5 - 0.72, 2.50, depth * 0.22, 0xffe2b0, 10.5],
      [-width * 0.20, 2.50, -depth * 0.5 + 0.76, 0xffe6bc, 10.5],
    ],
  };

  // When looking up through glass, even a plaque under a shelf can
  // obscure the piece above. Project conservative bounds for each camera,
  // including the mirror. Cache room-local bounds across frames and refresh
  // when a new LOD attaches. Hidden plaques must also stop intercepting taps.
  const plaques = interactables.map(entry => {
    const group = entry.labelGroup;
    group.updateWorldMatrix(true, true);
    const picks = entry.plinthPickMeshes;
    const bare = picks.filter(m => m.parent !== entry.labelMesh.parent);
    return {
      entry, group, picks, bare,
      label: new THREE.Box3().setFromObject(group),
      model: new THREE.Box3(),
      screen: new THREE.Box3(),
    };
  });
  const labelScreen = new THREE.Box3();
  const inverseOffset = new THREE.Vector3();
  const projectBounds = (local, screen, offset, camera) => {
    screen.copy(local).translate(offset).applyMatrix4(_pProj);
    // Perspective division flips bounds that straddle the camera. Clip a
    // conservative camera-space box in that case before projecting again.
    if (screen.max.z >= 1 && screen.min.z < 1) {
      screen.copy(local).translate(offset).applyMatrix4(camera.matrixWorldInverse);
      screen.max.z = -camera.near;
      if (screen.isEmpty()) screen.makeEmpty();
      else screen.applyMatrix4(camera.projectionMatrix);
    }
  };
  const updatePlaques = (camera, offset) => {
    const localEyeY = camera.position.y - offset.y;
    inverseOffset.copy(offset).negate();
    for (const p of plaques) {
      const s = p.entry.sculpture;
      if (p.entry.priceHidden || !s.children.length) {
        p.screen.makeEmpty();
        continue;
      }
      if (p.cloneId !== s.children[0].id) {
        p.cloneId = s.children[0].id;
        s.updateWorldMatrix(true, true);
        p.model.setFromObject(s).translate(inverseOffset);
      }
      projectBounds(p.model, p.screen, offset, camera);
    }
    for (const p of plaques) {
      if (p.entry.priceHidden) continue;
      projectBounds(p.label, labelScreen, offset, camera);
      let show = true;
      if (labelScreen.min.z < 1 && labelScreen.max.z > -1 &&
          labelScreen.min.x < 1 && labelScreen.max.x > -1 &&
          labelScreen.min.y < 1 && labelScreen.max.y > -1) {
        for (const q of plaques) {
          // The sightline must cross the plaque's height. This also
          // rules out a piece's own label when approached from above.
          if (Math.min(localEyeY, q.model.min.y) >= p.label.max.y ||
              Math.max(localEyeY, q.model.max.y) <= p.label.min.y) continue;
          const b = q.screen;
          if (labelScreen.min.z <= b.max.z && b.max.z < 1 &&
              labelScreen.max.x >= b.min.x && labelScreen.min.x <= b.max.x &&
              labelScreen.max.y >= b.min.y && labelScreen.min.y <= b.max.y) {
            show = false;
            break;
          }
        }
      }
      p.group.visible = show;
      p.entry.plinthPickMeshes = show ? p.picks : p.bare;
    }
  };

  // Cull portals after projecting plaques for this camera.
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
    updatePlaques(camera, off);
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
    discardFull();
    lastFilter=null;
    probeDirty=true;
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
    if (!isActiveRoom) releaseProbe();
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
    renderMirrors(renderer,scene,camera) {
      // Neighbor promotion replaces readyPromise. Use the current load
      // state so an early crossing cannot capture empty plinths.
      if (this.modelsLoaded) captureProbe(renderer,scene,camera);
      return eastAlcoveMirror ? eastAlcoveMirror.render(renderer,scene,camera) : false;
    },
    getProbeStats() { return {probeReady:!!this.modelsLoaded,probeDirty,captures,cost,restores,saved:!!fullProbe}; },
    // A sculpture behind the camera can still be visible through one of
    // the mirrored arch openings. Test the virtual image, then the ray's
    // intersection with the actual aperture, before discarding detail.
    reflectedInView(camera,frustum,sphere) {
      if (!eastAlcoveMirror) return false;
      const x=width*.5+.35;
      const eye=camera.position, c=sphere.center;
      const denom=2*x-c.x-eye.x;
      if(eye.x>=x || denom<=0) return false;
      const r=sphere.radius;
      const t=(x-eye.x)/denom;
      const z=eye.z+(c.z-eye.z)*t;
      const y=eye.y+(c.y-eye.y)*t;
      if (!eastAlcoves.some(a=>Math.abs(z-a.z)<=.5*a.alcoveW+r &&
          y>=a.sillY-r && y<=a.springY+.5*a.alcoveW+r)) return false;
      const original=c.x;
      c.x=2*x-original;
      const inside=frustum.intersectsSphere(sphere);
      c.x=original;
      return inside;
    },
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
      requestFilterCapture();
      return { visibleCount, totalCount: interactables.length };
    },
    dispose() {
      releaseProbe();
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
      for (const g of roomScratchGeos) {
        if (g && !disposedGeos.has(g)) {
          disposedGeos.add(g);
          g.dispose();
        }
      }
      for (const im of instancedMeshes) {
        if (typeof im.dispose === 'function') im.dispose();
      }
      for (const tex of ownedTextures) tex.dispose();
      for (const mat of ownedMaterials) mat.dispose();
      fixtureMap.clear();
    },
  };
}
