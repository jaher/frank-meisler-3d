/**
 * True-Scale 100% PBR Museum Gallery Architecture, Detailed Mezzanine & Room Builder (1 unit = 1 meter)
 *
 * Every single material in the live scene is physically based (MeshStandardMaterial or
 * MeshPhysicalMaterial) with paired multi-map PBR textures (albedo, tangent-space normal,
 * physical roughness, and ambient occlusion) and HDR PMREM environment reflections:
 * - Nero Marquina honed black marble floor tiles (MeshPhysicalMaterial clearcoat + veining)
 * - Old Jaffa Venetian lime-plaster gallery walls, honed basalt plinths & sparkling granite tops
 * - Double-height (6.40 m) atrium with walkable L-shaped Mezzanine Overlook (y = 3.12 m):
 *   * Smoked-walnut herringbone parquet floor & carved Jerusalem limestone curb
 *   * Fluted smoked-oak wainscoting + carved travertine ashlar upper walls + glowing alabaster sconces
 *   * Brushed-brass handrail, patinated-bronze stanchions, brass spider clamps & physical tempered glass balustrade
 *   * Deep coffered acoustic-plaster & smoked-oak beam ceiling with recessed PBR COB + Fresnel lens track spotlights
 *   * Walkable floating basalt-and-walnut staircase with brass nosings & glass railing
 *   * Ebonized-walnut & pebbled Morocco leather museum bench + 3D PBR Illuminated Folio Lecterns
 */

import * as THREE from 'three';
import { formatPrice, formatDims } from './catalog.js?v=20261212-01';
import {
  getNeroMarbleTextures,
  getMezzanineParquetTextures,
  getJaffaPlasterTextures,
  getMezzanineStoneTextures,
  getFlutedOakTextures,
  getAcousticCeilingTextures,
  getHonedBasaltTextures,
  getGraniteTopTextures,
  getBrushedBrassTextures,
  getPatinatedBronzeTextures,
  getEbonizedWalnutTextures,
  getMoroccoLeatherTextures,
  getAlabasterTextures,
  createFolioBookSpreadTextures,
  getTextureAnisotropy,
} from './pbr-textures.js?v=20261212-01';
import { applyParallaxOcclusionMapping } from './pom-shader.js?v=20261212-01';

export const CEILING_H = 6.40;
export const MEZZ_Y = 3.12;
const MEZZ_SLAB_T = 0.26;
const SOUTH_MEZZ_D = 2.65;
const EAST_MEZZ_W = 1.85;
const STAIR_W = 1.24;
const STAIR_RUN = 4.35;
const DOOR_W = 1.60;
const DOOR_H = 2.20;
const VISITOR_H = 1.72;

// Shared PBR architectural materials (created once, reused across rooms)
let ARCH_MATS = null;
function getArchMaterials() {
  if (ARCH_MATS) return ARCH_MATS;

  const basalt = getHonedBasaltTextures(1.2, 1.2);
  const plinthBasalt = getHonedBasaltTextures(0.85, 1.45);
  const granite = getGraniteTopTextures(1.4, 1.4);
  const brass = getBrushedBrassTextures(2.0, 2.0);
  const brassRail = getBrushedBrassTextures(8.0, 1.0);
  const bronze = getPatinatedBronzeTextures(1.8, 1.8);
  const walnut = getEbonizedWalnutTextures(1.5, 2.2);
  const leather = getMoroccoLeatherTextures(3.0, 3.0);
  const alabaster = getAlabasterTextures(1.0, 1.0);
  const stoneTrim = getMezzanineStoneTextures(2.5, 0.45);
  const flutedTrim = getFlutedOakTextures(2.5, 1.0);

  ARCH_MATS = {
    honedBasalt: new THREE.MeshStandardMaterial({
      map: basalt.map,
      normalMap: basalt.normalMap,
      normalScale: new THREE.Vector2(0.55, 0.55),
      roughnessMap: basalt.roughnessMap,
      aoMap: basalt.aoMap,
      aoMapIntensity: 0.7,
      metalness: 0.08,
      roughness: 1.0,
      envMapIntensity: 0.9,
    }),
    plinthBody: new THREE.MeshStandardMaterial({
      map: plinthBasalt.map,
      normalMap: plinthBasalt.normalMap,
      normalScale: new THREE.Vector2(0.62, 0.62),
      roughnessMap: plinthBasalt.roughnessMap,
      aoMap: plinthBasalt.aoMap,
      aoMapIntensity: 0.72,
      metalness: 0.10,
      roughness: 1.0,
      envMapIntensity: 0.92,
    }),
    plinthTop: new THREE.MeshPhysicalMaterial({
      map: granite.map,
      normalMap: granite.normalMap,
      normalScale: new THREE.Vector2(0.32, 0.32),
      roughnessMap: granite.roughnessMap,
      aoMap: granite.aoMap,
      aoMapIntensity: 0.5,
      metalness: 0.06,
      roughness: 0.85,
      clearcoat: 0.52,
      clearcoatRoughness: 0.12,
      reflectivity: 0.9,
      envMapIntensity: 1.28,
    }),
    brushedBrass: new THREE.MeshStandardMaterial({
      map: brass.map,
      normalMap: brass.normalMap,
      normalScale: new THREE.Vector2(0.55, 0.55),
      roughnessMap: brass.roughnessMap,
      aoMap: brass.aoMap,
      aoMapIntensity: 0.6,
      metalness: 0.94,
      roughness: 0.92,
      envMapIntensity: 1.48,
    }),
    handrailBrass: new THREE.MeshStandardMaterial({
      map: brassRail.map,
      normalMap: brassRail.normalMap,
      normalScale: new THREE.Vector2(0.52, 0.52),
      roughnessMap: brassRail.roughnessMap,
      aoMap: brassRail.aoMap,
      aoMapIntensity: 0.5,
      metalness: 0.95,
      roughness: 0.88,
      envMapIntensity: 1.55,
    }),
    patinatedBronze: new THREE.MeshStandardMaterial({
      map: bronze.map,
      normalMap: bronze.normalMap,
      normalScale: new THREE.Vector2(0.75, 0.75),
      roughnessMap: bronze.roughnessMap,
      aoMap: bronze.aoMap,
      aoMapIntensity: 0.75,
      metalness: 0.86,
      roughness: 0.96,
      envMapIntensity: 1.15,
    }),
    ebonizedWalnut: new THREE.MeshPhysicalMaterial({
      map: walnut.map,
      normalMap: walnut.normalMap,
      normalScale: new THREE.Vector2(0.75, 0.75),
      roughnessMap: walnut.roughnessMap,
      aoMap: walnut.aoMap,
      aoMapIntensity: 0.75,
      metalness: 0.02,
      roughness: 0.95,
      clearcoat: 0.28,
      clearcoatRoughness: 0.24,
      envMapIntensity: 0.95,
    }),
    moroccoLeather: new THREE.MeshStandardMaterial({
      map: leather.map,
      normalMap: leather.normalMap,
      normalScale: new THREE.Vector2(0.95, 0.95),
      roughnessMap: leather.roughnessMap,
      aoMap: leather.aoMap,
      aoMapIntensity: 0.85,
      metalness: 0.03,
      roughness: 0.98,
      envMapIntensity: 0.85,
    }),
    stoneCurb: new THREE.MeshStandardMaterial({
      map: stoneTrim.map,
      normalMap: stoneTrim.normalMap,
      normalScale: new THREE.Vector2(0.95, 0.95),
      roughnessMap: stoneTrim.roughnessMap,
      aoMap: stoneTrim.aoMap,
      aoMapIntensity: 0.82,
      metalness: 0.02,
      roughness: 1.0,
      envMapIntensity: 0.58,
    }),
    oakBeam: new THREE.MeshStandardMaterial({
      map: flutedTrim.map,
      normalMap: flutedTrim.normalMap,
      normalScale: new THREE.Vector2(0.85, 0.85),
      roughnessMap: flutedTrim.roughnessMap,
      aoMap: flutedTrim.aoMap,
      aoMapIntensity: 0.8,
      metalness: 0.02,
      roughness: 0.96,
      envMapIntensity: 0.75,
    }),
    // True physically based tempered low-iron architectural glass balustrade
    // (clearcoat physical glass without full-scene transmission FBO pass -> 2x FPS & zero extra VRAM!)
    temperedGlass: new THREE.MeshPhysicalMaterial({
      color: 0xdff2ec,
      metalness: 0.04,
      roughness: 0.045,
      transparent: true,
      opacity: 0.24,
      depthWrite: false,
      ior: 1.52,
      clearcoat: 1.0,
      clearcoatRoughness: 0.03,
      reflectivity: 0.94,
      envMapIntensity: 1.45,
    }),
    // Physically based optical Fresnel glass lens on track spotlights (no transmission FBO pass!)
    opticalLens: new THREE.MeshPhysicalMaterial({
      color: 0xfff8ea,
      metalness: 0.02,
      roughness: 0.06,
      transparent: true,
      opacity: 0.36,
      depthWrite: false,
      ior: 1.50,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      envMapIntensity: 1.45,
    }),
    // Physically based warm LED COB emitter core inside recessed spotlight baffle
    bulbEmitter: new THREE.MeshStandardMaterial({
      color: 0x261d12,
      emissive: new THREE.Color(0xffe4ad),
      emissiveIntensity: 3.4,
      metalness: 0.12,
      roughness: 0.24,
      envMapIntensity: 0.5,
    }),
    // Translucent fluted alabaster wall sconce diffuser (PBR with warm internal glow)
    alabasterSconce: new THREE.MeshPhysicalMaterial({
      map: alabaster.map,
      normalMap: alabaster.normalMap,
      normalScale: new THREE.Vector2(0.85, 0.85),
      roughnessMap: alabaster.roughnessMap,
      aoMap: alabaster.aoMap,
      aoMapIntensity: 0.5,
      emissive: new THREE.Color(0xffcf88),
      emissiveMap: alabaster.map,
      emissiveIntensity: 1.15,
      metalness: 0.0,
      roughness: 0.82,
      clearcoat: 0.3,
      clearcoatRoughness: 0.28,
      envMapIntensity: 0.85,
    }),
    // Cast bronze gallery visitor scale sculpture
    visitor: new THREE.MeshStandardMaterial({
      map: bronze.map,
      normalMap: bronze.normalMap,
      normalScale: new THREE.Vector2(0.7, 0.7),
      roughnessMap: bronze.roughnessMap,
      aoMap: bronze.aoMap,
      aoMapIntensity: 0.7,
      color: 0x9b8c7c,
      metalness: 0.82,
      roughness: 0.92,
      envMapIntensity: 1.12,
    }),
    // Book page block edges (gilded ivory parchment stack)
    bookPagesEdge: new THREE.MeshStandardMaterial({
      color: 0xe6dac4,
      metalness: 0.15,
      roughness: 0.65,
      envMapIntensity: 0.7,
    }),
  };

  // Ray-marched Parallax Occlusion Mapping (POM) on shared sculpted architectural surfaces
  applyParallaxOcclusionMapping(ARCH_MATS.honedBasalt, {
    heightMap: basalt.heightMap,
    source: 'heightMap',
    scale: 0.008,
    minSteps: 10,
    maxSteps: 36,
    shadowStrength: 0.22,
    fadeStart: 5.0,
    fadeEnd: 12.0,
  });
  applyParallaxOcclusionMapping(ARCH_MATS.plinthBody, {
    heightMap: plinthBasalt.heightMap,
    source: 'heightMap',
    scale: 0.010,
    minSteps: 10,
    maxSteps: 40,
    shadowStrength: 0.26,
    fadeStart: 4.5,
    fadeEnd: 11.0,
  });
  applyParallaxOcclusionMapping(ARCH_MATS.plinthTop, {
    heightMap: granite.heightMap,
    source: 'heightMap',
    scale: 0.004,
    minSteps: 8,
    maxSteps: 24,
    shadowStrength: 0.14,
    fadeStart: 3.5,
    fadeEnd: 8.5,
  });
  applyParallaxOcclusionMapping(ARCH_MATS.moroccoLeather, {
    heightMap: leather.heightMap,
    source: 'heightMap',
    scale: 0.009,
    minSteps: 10,
    maxSteps: 36,
    shadowStrength: 0.24,
    fadeStart: 4.0,
    fadeEnd: 9.5,
  });
  applyParallaxOcclusionMapping(ARCH_MATS.stoneCurb, {
    heightMap: stoneTrim.heightMap,
    source: 'heightMap',
    scale: 0.022,
    minSteps: 14,
    maxSteps: 64,
    shadowStrength: 0.42,
    fadeStart: 8.5,
    fadeEnd: 19.0,
  });
  applyParallaxOcclusionMapping(ARCH_MATS.oakBeam, {
    heightMap: flutedTrim.heightMap,
    source: 'heightMap',
    scale: 0.020,
    minSteps: 14,
    maxSteps: 64,
    shadowStrength: 0.40,
    fadeStart: 8.0,
    fadeEnd: 18.0,
  });

  return ARCH_MATS;
}

/** Helper to create a tiled PBR MeshStandardMaterial / MeshPhysicalMaterial with exact texel density. */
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
    envMapIntensity: opts.envMapIntensity ?? 0.8,
  };
  if (opts.physical) {
    params.clearcoat = opts.clearcoat ?? 0.35;
    params.clearcoatRoughness = opts.clearcoatRoughness ?? 0.18;
    params.reflectivity = opts.reflectivity ?? 0.88;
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

/** Render a crisp luxury black-and-gold museum frieze plaque texture. */
function makeWallSignTexture(title, subtitle) {
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');

  // Subtle brushed dark basalt plaque background
  const grad = ctx.createLinearGradient(0, 0, 1024, 256);
  grad.addColorStop(0, '#16161a');
  grad.addColorStop(0.5, '#101013');
  grad.addColorStop(1, '#18171b');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 1024, 256);

  ctx.strokeStyle = '#c5a664';
  ctx.lineWidth = 4;
  ctx.strokeRect(14, 14, 996, 228);
  ctx.strokeStyle = 'rgba(197, 166, 100, 0.45)';
  ctx.lineWidth = 1.5;
  ctx.strokeRect(24, 24, 976, 208);

  ctx.fillStyle = '#ffffff';
  ctx.font = '400 70px Oranienbaum, Georgia, serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(title.toUpperCase().split('').join(' '), 512, 106, 930);

  ctx.fillStyle = '#ae8a3c';
  ctx.fillRect(422, 152, 180, 2);

  ctx.fillStyle = '#c5a664';
  ctx.font = '300 24px Lato, sans-serif';
  ctx.fillText((subtitle || 'FRANK MEISLER GALLERY').toUpperCase(), 512, 192);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = getTextureAnisotropy();
  return tex;
}

/** Render an archival mezzanine curatorial plaque (mounted on the mezzanine limestone walls). */
function makeMezzaninePlaqueTexture(heading, subheading, lines) {
  const c = document.createElement('canvas');
  c.width = 768;
  c.height = 512;
  const ctx = c.getContext('2d');

  const g = ctx.createLinearGradient(0, 0, 768, 512);
  g.addColorStop(0, '#17161a');
  g.addColorStop(0.5, '#111114');
  g.addColorStop(1, '#191714');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 768, 512);

  ctx.strokeStyle = '#c5a664';
  ctx.lineWidth = 5;
  ctx.strokeRect(18, 18, 732, 476);
  ctx.strokeStyle = 'rgba(197, 166, 100, 0.38)';
  ctx.lineWidth = 1.5;
  ctx.strokeRect(30, 30, 708, 452);

  ctx.fillStyle = '#c5a664';
  ctx.font = '400 18px Lato, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText(subheading.toUpperCase(), 384, 82);

  ctx.fillStyle = '#ffffff';
  ctx.font = '400 42px Oranienbaum, Georgia, serif';
  ctx.fillText(heading.toUpperCase(), 384, 142);

  ctx.fillStyle = '#ae8a3c';
  ctx.fillRect(294, 174, 180, 2);

  ctx.fillStyle = '#ded7cb';
  ctx.font = '300 22px Georgia, serif';
  let y = 232;
  for (const ln of lines) {
    ctx.fillText(ln, 384, y);
    y += 38;
  }

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = getTextureAnisotropy();
  return tex;
}

/** Render a crisp 1.5x supersampled (768x240) museum plinth label plaque with max hardware anisotropy; deduplicated per SKU. */
function makePlinthLabelTexture(product) {
  const canvas = document.createElement('canvas');
  canvas.width = 768;
  canvas.height = 240;
  const ctx = canvas.getContext('2d');
  ctx.scale(1.5, 1.5);

  ctx.fillStyle = '#121216';
  ctx.fillRect(0, 0, 512, 160);
  ctx.strokeStyle = '#ae8a3c';
  ctx.lineWidth = 3;
  ctx.strokeRect(6, 6, 500, 148);

  const title = (product.name || '').toUpperCase();
  const shortTitle = title.length > 34 ? `${title.slice(0, 32)}…` : title;
  ctx.fillStyle = '#ffffff';
  ctx.font = '400 24px Oranienbaum, Georgia, serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(shortTitle, 256, 52, 464);

  ctx.fillStyle = '#c5a664';
  ctx.font = '400 21px Lato, sans-serif';
  ctx.fillText(formatPrice(product.price_usd), 256, 94, 464);

  ctx.fillStyle = '#a8a298';
  ctx.font = '300 16px Lato, sans-serif';
  ctx.fillText(formatDims(product.dimensions_cm), 256, 128, 464);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = getTextureAnisotropy();
  return tex;
}

/**
 * Build a refined 1.72 m tall cast-bronze human gallery visitor silhouette for true-scale reading.
 */
function buildHumanScaleSilhouette(mats) {
  const grp = new THREE.Group();
  grp.name = 'scale-human-silhouette';
  const mat = mats.visitor;

  const ring = new THREE.Mesh(new THREE.RingGeometry(0.30, 0.325, 40), mats.brushedBrass);
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.003;
  grp.add(ring);

  for (const [lx, lz, rx] of [[-0.085, 0.02, -0.04], [0.085, -0.02, 0.04]]) {
    const leg = new THREE.Mesh(new THREE.CapsuleGeometry(0.056, 0.72, 6, 12), mat);
    leg.position.set(lx, 0.42, lz);
    leg.rotation.x = rx;
    leg.castShadow = true;
    grp.add(leg);

    const shoe = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.05, 0.22), mat);
    shoe.position.set(lx, 0.025, lz + 0.04);
    grp.add(shoe);
  }

  const coat = new THREE.Mesh(new THREE.CylinderGeometry(0.145, 0.195, 0.56, 16), mat);
  coat.scale.set(1.15, 1, 0.68);
  coat.position.set(0, 1.04, 0);
  coat.castShadow = true;
  grp.add(coat);

  const shoulders = new THREE.Mesh(new THREE.CapsuleGeometry(0.095, 0.25, 6, 12), mat);
  shoulders.rotation.z = Math.PI / 2;
  shoulders.scale.set(1, 1, 0.66);
  shoulders.position.set(0, 1.35, 0);
  shoulders.castShadow = true;
  grp.add(shoulders);

  const leftArm = new THREE.Mesh(new THREE.CapsuleGeometry(0.040, 0.48, 6, 10), mat);
  leftArm.position.set(-0.21, 1.10, 0.02);
  leftArm.rotation.z = 0.08;
  leftArm.castShadow = true;
  grp.add(leftArm);

  const rightArm = new THREE.Mesh(new THREE.CapsuleGeometry(0.040, 0.48, 6, 10), mat);
  rightArm.position.set(0.21, 1.10, -0.03);
  rightArm.rotation.z = -0.10;
  rightArm.rotation.x = 0.15;
  rightArm.castShadow = true;
  grp.add(rightArm);

  const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.046, 0.054, 0.09, 12), mat);
  neck.position.set(0, 1.46, 0);
  grp.add(neck);

  const head = new THREE.Mesh(new THREE.SphereGeometry(0.102, 16, 14), mat);
  head.scale.set(0.88, 1.12, 0.96);
  head.position.set(0, 1.605, 0.008);
  head.castShadow = true;
  grp.add(head);

  const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.0025, 0.0025, VISITOR_H, 6), mats.brushedBrass);
  rod.position.set(0.36, VISITOR_H * 0.5, 0);
  grp.add(rod);
  for (const ty of [0.005, 1.0, VISITOR_H]) {
    const tick = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.004, 0.004), mats.brushedBrass);
    tick.position.set(0.36, ty, 0);
    grp.add(tick);
  }

  return grp;
}

/**
 * Build a true-scale 2.20 m × 1.60 m luxury double gallery doorway with basalt jambs,
 * ebonized-walnut doors, brushed-brass inlays & architectural handles.
 */
function buildGalleryDoorway(mats, roomTitle, roomSubtitle, ownedTextures, ownedMaterials) {
  const grp = new THREE.Group();
  grp.name = 'scale-gallery-doorway';

  const frameT = 0.11;
  const frameD = 0.18;

  const leftJamb = new THREE.Mesh(new THREE.BoxGeometry(frameT, DOOR_H + frameT, frameD), mats.honedBasalt);
  leftJamb.position.set(-DOOR_W * 0.5 - frameT * 0.5, (DOOR_H + frameT) * 0.5, 0);
  const rightJamb = new THREE.Mesh(new THREE.BoxGeometry(frameT, DOOR_H + frameT, frameD), mats.honedBasalt);
  rightJamb.position.set(DOOR_W * 0.5 + frameT * 0.5, (DOOR_H + frameT) * 0.5, 0);
  const lintel = new THREE.Mesh(new THREE.BoxGeometry(DOOR_W + frameT * 2, frameT, frameD), mats.honedBasalt);
  lintel.position.set(0, DOOR_H + frameT * 0.5, 0);
  grp.add(leftJamb, rightJamb, lintel);

  const goldStripL = new THREE.Mesh(new THREE.BoxGeometry(0.015, DOOR_H, frameD + 0.012), mats.brushedBrass);
  goldStripL.position.set(-DOOR_W * 0.5, DOOR_H * 0.5, 0);
  const goldStripR = new THREE.Mesh(new THREE.BoxGeometry(0.015, DOOR_H, frameD + 0.012), mats.brushedBrass);
  goldStripR.position.set(DOOR_W * 0.5, DOOR_H * 0.5, 0);
  const goldStripT = new THREE.Mesh(new THREE.BoxGeometry(DOOR_W + 0.03, 0.016, frameD + 0.012), mats.brushedBrass);
  goldStripT.position.set(0, DOOR_H, 0);
  const threshold = new THREE.Mesh(new THREE.BoxGeometry(DOOR_W + 0.18, 0.010, frameD + 0.08), mats.brushedBrass);
  threshold.position.set(0, 0.005, 0);
  grp.add(goldStripL, goldStripR, goldStripT, threshold);

  const leafW = DOOR_W * 0.492;
  for (const dir of [-1, 1]) {
    const leaf = new THREE.Mesh(new THREE.BoxGeometry(leafW, DOOR_H - 0.01, 0.06), mats.ebonizedWalnut);
    leaf.position.set(dir * (leafW * 0.5 + 0.004), DOOR_H * 0.5, 0);
    leaf.receiveShadow = true;
    grp.add(leaf);

    const inlay = new THREE.Mesh(new THREE.BoxGeometry(leafW * 0.72, DOOR_H * 0.78, 0.064), mats.brushedBrass);
    inlay.position.set(dir * (leafW * 0.5 + 0.004), DOOR_H * 0.5, 0);
    grp.add(inlay);
    const innerPanel = new THREE.Mesh(new THREE.BoxGeometry(leafW * 0.69, DOOR_H * 0.755, 0.068), mats.ebonizedWalnut);
    innerPanel.position.set(dir * (leafW * 0.5 + 0.004), DOOR_H * 0.5, 0);
    grp.add(innerPanel);

    const handleBar = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.44, 12), mats.brushedBrass);
    handleBar.position.set(dir * 0.085, 1.00, 0.070);
    grp.add(handleBar);
    for (const dy of [-0.15, 0.15]) {
      const standoff = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.007, 0.044, 8), mats.brushedBrass);
      standoff.rotation.x = Math.PI / 2;
      standoff.position.set(dir * 0.085, 1.00 + dy, 0.048);
      grp.add(standoff);
    }
  }

  const signTex = makeWallSignTexture(roomTitle, roomSubtitle);
  const signMat = new THREE.MeshStandardMaterial({
    map: signTex,
    roughness: 0.38,
    metalness: 0.28,
    envMapIntensity: 0.9,
  });
  ownedTextures.push(signTex);
  ownedMaterials.push(signMat);
  const sign = new THREE.Mesh(new THREE.BoxGeometry(1.76, 0.44, 0.03), signMat);
  sign.position.set(0, DOOR_H + 0.36, 0.07);
  grp.add(sign);

  return grp;
}

/**
 * Build a 100% PBR architectural wall sconce (brushed brass mount + fluted glowing alabaster shade).
 */
function buildWallSconce(mats) {
  const g = new THREE.Group();
  const backplate = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.34, 0.022), mats.brushedBrass);
  backplate.position.set(0, 0, 0.011);
  g.add(backplate);

  // Brass top & bottom collars framing the fluted alabaster shade
  for (const cy of [-0.145, 0.145]) {
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.056, 0.056, 0.018, 16, 1, false, -Math.PI * 0.5, Math.PI), mats.brushedBrass);
    cap.position.set(0, cy, 0.026);
    g.add(cap);
  }
  const shade = new THREE.Mesh(
    new THREE.CylinderGeometry(0.052, 0.052, 0.28, 18, 1, false, -Math.PI * 0.5, Math.PI),
    mats.alabasterSconce
  );
  shade.position.set(0, 0, 0.026);
  g.add(shade);

  // Fine vertical brass decorative ribs hugging the alabaster
  for (const ang of [-0.62, 0, 0.62]) {
    const rib = new THREE.Mesh(new THREE.CylinderGeometry(0.0035, 0.0035, 0.29, 6), mats.brushedBrass);
    rib.position.set(Math.sin(ang) * 0.055, 0, 0.026 + Math.cos(ang) * 0.055);
    g.add(rib);
  }
  return g;
}

/**
 * Build a 100% PBR sculpted track-light canister (patinated bronze barrel + brass ring + warm PBR COB + optical Fresnel lens).
 */
function buildTrackSpotlightMesh(mats, geos) {
  const g = new THREE.Group();
  const stem = new THREE.Mesh(geos.stem, mats.patinatedBronze);
  stem.position.y = 0.085;
  g.add(stem);

  const can = new THREE.Mesh(geos.can, mats.patinatedBronze);
  g.add(can);

  const bezel = new THREE.Mesh(geos.bezel, mats.brushedBrass);
  bezel.position.y = -0.082;
  g.add(bezel);

  const cob = new THREE.Mesh(geos.cob, mats.bulbEmitter);
  cob.rotation.x = Math.PI / 2;
  cob.position.y = -0.068;
  g.add(cob);

  const lens = new THREE.Mesh(geos.lens, mats.opticalLens);
  lens.position.y = -0.084;
  g.add(lens);
  return g;
}

/**
 * Build a 100% PBR Architectural Glass & Brushed-Brass Mezzanine Balustrade Run from (x0, z0) to (x1, z1) at deck y.
 * Includes carved limestone floor curb, dark bronze machined stanchions with stepped flanges & brass spider clamps,
 * thick tempered MeshPhysicalMaterial glass panels, lower brass kick rail, and continuous brushed-brass handrail.
 */
function buildBalustradeRun(mats, x0, z0, x1, z1, y, { includeEndPosts = [true, true], isStair = false, yEnd = null } = {}) {
  const grp = new THREE.Group();
  const dx = x1 - x0;
  const dz = z1 - z0;
  const runLen = Math.hypot(dx, dz);
  if (runLen < 0.15) return grp;

  const y1 = yEnd !== null ? yEnd : y;
  const dy = y1 - y;
  const slopeLen = Math.hypot(runLen, dy);
  const angleY = Math.atan2(dx, dz); // local +Z runs from p0 -> p1
  const slopePitch = Math.atan2(dy, runLen);

  grp.position.set(x0, y, z0);
  grp.rotation.y = angleY;

  const railH = 1.04;
  const glassBot = 0.12;
  const glassTop = 0.94;
  const glassH = glassTop - glassBot;

  // 1. Carved limestone curb & brushed-brass glazing base shoe along horizontal deck runs
  if (!isStair) {
    const curb = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.075, runLen + 0.04), mats.stoneCurb);
    curb.position.set(0, 0.0375, runLen * 0.5);
    curb.receiveShadow = true;
    curb.castShadow = true;
    grp.add(curb);

    const shoe = new THREE.Mesh(new THREE.BoxGeometry(0.056, 0.046, runLen + 0.02), mats.patinatedBronze);
    shoe.position.set(0, 0.098, runLen * 0.5);
    grp.add(shoe);

    const shoeTrim = new THREE.Mesh(new THREE.BoxGeometry(0.062, 0.012, runLen + 0.02), mats.brushedBrass);
    shoeTrim.position.set(0, 0.122, runLen * 0.5);
    grp.add(shoeTrim);
  }

  // 2. Continuous brushed-brass top handrail (and secondary slim mid-rail)
  const handrail = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, slopeLen + 0.04, 16), mats.handrailBrass);
  handrail.rotation.x = Math.PI / 2 - slopePitch;
  handrail.position.set(0, railH + dy * 0.5, runLen * 0.5);
  handrail.castShadow = true;
  grp.add(handrail);

  const subRail = new THREE.Mesh(new THREE.BoxGeometry(0.026, 0.018, slopeLen), mats.patinatedBronze);
  subRail.rotation.x = -slopePitch;
  subRail.position.set(0, glassTop + 0.012 + dy * 0.5, runLen * 0.5);
  grp.add(subRail);

  // 3. Rhythmic machined dark-bronze stanchions with brass base collars, saddles & spider glass clamps
  const bayCount = Math.max(1, Math.round(runLen / 1.32));
  const bayLen = runLen / bayCount;

  for (let i = 0; i <= bayCount; i++) {
    if (i === 0 && !includeEndPosts[0]) continue;
    if (i === bayCount && !includeEndPosts[1]) continue;
    const t = i / bayCount;
    const pz = t * runLen;
    const py = t * dy;

    const post = new THREE.Mesh(new THREE.BoxGeometry(0.044, railH - 0.04, 0.044), mats.patinatedBronze);
    post.position.set(0, py + (railH - 0.04) * 0.5, pz);
    post.castShadow = true;
    grp.add(post);

    // Stepped bronze base plate + brass collar
    const baseFlange = new THREE.Mesh(new THREE.BoxGeometry(0.095, 0.026, 0.095), mats.patinatedBronze);
    baseFlange.position.set(0, py + (isStair ? 0.013 : 0.088), pz);
    grp.add(baseFlange);

    const brassCollar = new THREE.Mesh(new THREE.BoxGeometry(0.056, 0.024, 0.056), mats.brushedBrass);
    brassCollar.position.set(0, py + railH - 0.075, pz);
    grp.add(brassCollar);

    // Machined saddle stem lifting the brass handrail
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.014, 0.055, 10), mats.brushedBrass);
    neck.position.set(0, py + railH - 0.025, pz);
    grp.add(neck);

    // Pair of machined brushed-brass spider glass-clamp medallions on each stanchion
    for (const ch of [0.28, 0.78]) {
      const clamp = new THREE.Mesh(new THREE.BoxGeometry(0.058, 0.044, 0.082), mats.brushedBrass);
      clamp.position.set(0, py + ch, pz);
      grp.add(clamp);
    }
  }

  // 4. Individual physical tempered low-iron glass balustrade panels between stanchions
  for (let i = 0; i < bayCount; i++) {
    const t0 = i / bayCount;
    const t1 = (i + 1) / bayCount;
    const zMid = (t0 + t1) * 0.5 * runLen;
    const yMid = (t0 + t1) * 0.5 * dy;
    const panelLen = Math.max(0.10, bayLen - 0.065);

    if (!isStair) {
      const glass = new THREE.Mesh(new THREE.BoxGeometry(0.016, glassH, panelLen), mats.temperedGlass);
      glass.position.set(0, glassBot + glassH * 0.5, zMid);
      grp.add(glass);

      // Subtle brushed-brass decorative vertical mullion bar at panel center
      const hairline = new THREE.Mesh(new THREE.BoxGeometry(0.020, glassH * 0.96, 0.008), mats.brushedBrass);
      hairline.position.set(0, glassBot + glassH * 0.5, zMid);
      grp.add(hairline);
    } else {
      // Sloped parallelogram approximated cleanly by tilted thick tempered glass bay
      const baySlope = Math.hypot(panelLen, dy / bayCount);
      const glass = new THREE.Mesh(new THREE.BoxGeometry(0.016, glassH * 0.90, baySlope), mats.temperedGlass);
      glass.rotation.x = -slopePitch;
      glass.position.set(0, yMid + glassBot + glassH * 0.46, zMid);
      grp.add(glass);
    }
  }

  return grp;
}

/**
 * Build a 100% PBR Sculptural Mezzanine Gallery Bench (ebonized walnut frame + tufted Morocco leather + brass accents).
 */
function buildMezzanineBench(mats) {
  const grp = new THREE.Group();
  grp.name = 'mezzanine-museum-bench';

  const benchW = 1.92;
  const benchD = 0.62;
  const seatY = 0.44;

  // Patinated bronze architectural sled legs + brass stretcher rail
  for (const lx of [-benchW * 0.42, benchW * 0.42]) {
    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.055, seatY - 0.08, benchD - 0.06), mats.patinatedBronze);
    leg.position.set(lx, (seatY - 0.08) * 0.5, 0);
    leg.castShadow = true;
    grp.add(leg);

    const footBrass = new THREE.Mesh(new THREE.BoxGeometry(0.064, 0.016, benchD - 0.04), mats.brushedBrass);
    footBrass.position.set(lx, 0.008, 0);
    grp.add(footBrass);
  }
  const stretcher = new THREE.Mesh(new THREE.BoxGeometry(benchW * 0.84, 0.028, 0.042), mats.brushedBrass);
  stretcher.position.set(0, 0.14, 0);
  grp.add(stretcher);

  // Thick ebonized-walnut architectural plinth deck with brass inlay trim
  const deck = new THREE.Mesh(new THREE.BoxGeometry(benchW, 0.065, benchD), mats.ebonizedWalnut);
  deck.position.set(0, seatY - 0.045, 0);
  deck.castShadow = true;
  deck.receiveShadow = true;
  grp.add(deck);

  const deckRim = new THREE.Mesh(new THREE.BoxGeometry(benchW + 0.01, 0.012, benchD + 0.01), mats.brushedBrass);
  deckRim.position.set(0, seatY - 0.012, 0);
  grp.add(deckRim);

  // Three tailored pebbled-Morocco-leather tufted seat cushions
  const padW = (benchW - 0.14) / 3;
  for (let i = 0; i < 3; i++) {
    const px = -benchW * 0.5 + 0.07 + padW * (i + 0.5);
    const pad = new THREE.Mesh(new THREE.BoxGeometry(padW - 0.022, 0.075, benchD - 0.08), mats.moroccoLeather);
    pad.position.set(px, seatY + 0.036, 0);
    pad.castShadow = true;
    pad.receiveShadow = true;
    grp.add(pad);

    // Subtle brass tuft buttons on each cushion
    for (const bx of [-0.14, 0.14]) {
      const btn = new THREE.Mesh(new THREE.CylinderGeometry(0.010, 0.010, 0.008, 10), mats.brushedBrass);
      btn.position.set(px + bx, seatY + 0.075, 0);
      grp.add(btn);
    }
  }

  return grp;
}

/**
 * Build a 100% PBR 3D Illuminated Gallery Folio Lectern (honed basalt + brass pedestal holding an open
 * leather-bound Frank Meisler Monograph with textured cotton-rag parchment pages & articulated brass reading lamp).
 * Returns { group, hitMesh } so clicking it opens the Illuminated Product Folio!
 */
function buildFolioLectern(mats, roomMeta, pieceCount, invisibleHitMat, ownedTextures, ownedMaterials) {
  const grp = new THREE.Group();
  grp.name = 'pbr-folio-lectern';

  // Stepped honed basalt + brushed brass museum lectern base
  const basePlate = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.045, 0.48), mats.honedBasalt);
  basePlate.position.y = 0.0225;
  basePlate.castShadow = true;
  basePlate.receiveShadow = true;
  grp.add(basePlate);

  const baseBrass = new THREE.Mesh(new THREE.BoxGeometry(0.57, 0.012, 0.49), mats.patinatedBronze);
  baseBrass.position.y = 0.048;
  grp.add(baseBrass);

  const pedestal = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.92, 0.28), mats.plinthBody);
  pedestal.position.y = 0.054 + 0.46;
  pedestal.castShadow = true;
  pedestal.receiveShadow = true;
  grp.add(pedestal);

  // Brass vertical fluting bars accenting the lectern shaft
  for (const sx of [-0.162, 0.162]) {
    const bar = new THREE.Mesh(new THREE.BoxGeometry(0.010, 0.86, 0.018), mats.brushedBrass);
    bar.position.set(sx, 0.514, 0.135);
    grp.add(bar);
  }

  const neckBrass = new THREE.Mesh(new THREE.BoxGeometry(0.35, 0.018, 0.31), mats.brushedBrass);
  neckBrass.position.y = 0.985;
  grp.add(neckBrass);

  // Angled ebonized-walnut lectern desk tilted ergonomically toward visitor (22 deg)
  const cradle = new THREE.Group();
  cradle.position.set(0, 1.03, 0.02);
  cradle.rotation.x = 0.36;
  grp.add(cradle);

  const desk = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.026, 0.46), mats.ebonizedWalnut);
  desk.castShadow = true;
  desk.receiveShadow = true;
  cradle.add(desk);

  const lip = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.036, 0.022), mats.brushedBrass);
  lip.position.set(0, 0.018, 0.222);
  cradle.add(lip);

  // Open 3D Tooled Morocco Leather Monograph Binding
  const cover = new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.014, 0.38), mats.moroccoLeather);
  cover.position.set(0, 0.020, 0);
  cover.castShadow = true;
  cradle.add(cover);

  // Brass corner protectors on the leather binding
  for (const cx of [-0.282, 0.282]) {
    for (const cz of [-0.182, 0.182]) {
      const corner = new THREE.Mesh(new THREE.BoxGeometry(0.028, 0.018, 0.028), mats.brushedBrass);
      corner.position.set(cx, 0.022, cz);
      cradle.add(corner);
    }
  }

  // Thick stacked gilded ivory parchment page blocks (left & right halves rising subtly toward spine)
  const spreadTex = createFolioBookSpreadTextures(roomMeta.label, roomMeta.subtitle, pieceCount);
  ownedTextures.push(spreadTex.map);
  const spreadMat = new THREE.MeshStandardMaterial({
    map: spreadTex.map,
    normalMap: spreadTex.normalMap,
    normalScale: new THREE.Vector2(0.55, 0.55),
    roughnessMap: spreadTex.roughnessMap,
    metalness: 0.02,
    roughness: 0.96,
    envMapIntensity: 0.32,
  });
  ownedMaterials.push(spreadMat);

  const pageStack = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.024, 0.35), mats.bookPagesEdge);
  pageStack.position.set(0, 0.038, 0);
  cradle.add(pageStack);

  // Textured open monograph top spread sheet (100% PBR!)
  const pageSheet = new THREE.Mesh(new THREE.PlaneGeometry(0.535, 0.345), spreadMat);
  pageSheet.rotation.x = -Math.PI / 2;
  pageSheet.position.set(0, 0.051, 0);
  pageSheet.receiveShadow = true;
  cradle.add(pageSheet);

  // Gold ribbon bookmark resting down the center gutter
  const ribbon = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.003, 0.38), mats.brushedBrass);
  ribbon.position.set(0, 0.0525, 0.015);
  cradle.add(ribbon);

  // Articulated brushed-brass museum reading lamp arcing over the open monograph
  const lampPost = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.009, 0.24, 10), mats.brushedBrass);
  lampPost.position.set(0, 0.13, -0.205);
  cradle.add(lampPost);
  const lampArm = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.14, 10), mats.brushedBrass);
  lampArm.rotation.x = Math.PI / 2 - 0.35;
  lampArm.position.set(0, 0.24, -0.145);
  cradle.add(lampArm);
  const lampHood = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.020, 0.26, 12), mats.brushedBrass);
  lampHood.rotation.z = Math.PI / 2;
  lampHood.position.set(0, 0.255, -0.085);
  cradle.add(lampHood);
  const lampEmitter = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.006, 0.016), mats.bulbEmitter);
  lampEmitter.position.set(0, 0.240, -0.085);
  cradle.add(lampEmitter);

  // Invisible PBR click hitbox so clicking the lectern opens the Illuminated Folio
  const hitMesh = new THREE.Mesh(new THREE.BoxGeometry(0.74, 1.32, 0.62), invisibleHitMat);
  hitMesh.position.set(0, 0.68, 0);
  hitMesh.userData.isFolioLectern = true;
  grp.add(hitMesh);

  return { group: grp, hitMesh };
}

/**
 * Compute curated gallery layout for any number of plinth & wall products.
 * Ensures generous perimeter aisles for the grand L-shaped mezzanine & West staircase.
 */
function computeRoomLayout(products) {
  const wallProducts = products.filter((p) => p._isWall);
  const plinthProducts = products.filter((p) => !p._isWall);

  const nPlinth = plinthProducts.length;
  const maxCols = nPlinth > 90 ? 11 : nPlinth > 45 ? 9 : 7;
  const cols = Math.max(2, Math.min(maxCols, Math.ceil(Math.sqrt(nPlinth * 1.4))));
  const rows = Math.max(1, Math.ceil(nPlinth / cols));

  const spacingX = nPlinth <= 28 ? 1.95 : nPlinth <= 60 ? 1.58 : 1.38;
  const spacingZ = nPlinth <= 28 ? 2.05 : nPlinth <= 60 ? 1.65 : 1.46;

  const minWidthForWalls = Math.max(12.8, wallProducts.length * 1.65 + 4.2);
  const roomW = Math.max(minWidthForWalls, cols * spacingX + 5.0);
  const roomD = Math.max(12.4, rows * spacingZ + 6.0);

  const plinthPlacements = [];
  const startZ = -roomD * 0.5 + 2.45;

  for (let i = 0; i < nPlinth; i++) {
    const p = plinthProducts[i];
    const row = Math.floor(i / cols);
    const col = i % cols;
    const itemsInRow = row === rows - 1 ? nPlinth - row * cols : cols;
    const rowSpan = (itemsInRow - 1) * spacingX;
    const x = -rowSpan * 0.5 + col * spacingX;
    const z = startZ + row * spacingZ;

    const yaw = row === 0 ? 0 : Math.atan2(-x * 0.25, 4.0);
    const hM = (p.dimensions_cm?.height || 18) / 100;
    const wM = (p.dimensions_cm?.width || 14) / 100;
    const lM = (p.dimensions_cm?.length || 12) / 100;
    const maxFoot = Math.max(wM, lM);

    const plinthH = hM >= 0.42 ? 0.86 : hM >= 0.28 ? 0.96 : hM >= 0.16 ? 1.06 : 1.12;
    const plinthW = Math.max(0.36, Math.min(0.76, maxFoot + 0.16));

    plinthPlacements.push({
      product: p,
      x,
      z,
      yaw,
      plinthH,
      plinthW,
      isHero: hM >= 0.26 || i < 4,
    });
  }

  // Wall placements cleanly avoiding the East doorway and West staircase flight!
  const wallPlacements = [];
  const stairNorthZ = roomD * 0.5 - SOUTH_MEZZ_D - STAIR_RUN - 0.85;
  const westUsableMin = -roomD * 0.5 + 1.4;
  const westUsableMax = Math.max(westUsableMin + 1.0, stairNorthZ);
  const eastUsableMin = -roomD * 0.5 + 3.4;
  const eastUsableMax = roomD * 0.5 - SOUTH_MEZZ_D - 0.9;

  const walls = [
    {
      name: 'north',
      len: roomW - 2.8,
      pos: (t) => [t, 1.56, -roomD * 0.5 + 0.04],
      yaw: 0,
    },
    {
      name: 'east',
      len: Math.max(1.2, eastUsableMax - eastUsableMin),
      pos: (t) => [roomW * 0.5 - 0.04, 1.52, (eastUsableMin + eastUsableMax) * 0.5 + t],
      yaw: -Math.PI / 2,
    },
    {
      name: 'west',
      len: Math.max(1.2, westUsableMax - westUsableMin),
      pos: (t) => [-roomW * 0.5 + 0.04, 1.52, (westUsableMin + westUsableMax) * 0.5 + t],
      yaw: Math.PI / 2,
    },
  ];

  let wIdx = 0;
  for (let wi = 0; wi < walls.length && wIdx < wallProducts.length; wi++) {
    const wall = walls[wi];
    const remaining = wallProducts.length - wIdx;
    const remainingWalls = walls.length - wi;
    const countHere = wi === 0
      ? Math.min(remaining, Math.max(2, Math.floor(wall.len / 1.8)))
      : Math.ceil(remaining / remainingWalls);
    const take = Math.min(remaining, countHere);

    for (let k = 0; k < take; k++) {
      const p = wallProducts[wIdx++];
      const span = Math.min(wall.len - 0.8, (take - 1) * 2.0);
      const t = take === 1 ? 0 : -span * 0.5 + (k / (take - 1)) * span;
      const [x, y, z] = wall.pos(t);
      wallPlacements.push({ product: p, x, y, z, yaw: wall.yaw });
    }
  }

  return {
    width: roomW,
    depth: roomD,
    plinthPlacements,
    wallPlacements,
    entranceSpawn: {
      pos: new THREE.Vector3(0, 1.64, roomD * 0.5 - 1.15),
      target: new THREE.Vector3(0, 1.55, -roomD * 0.25),
    },
    mezzanineSpawn: {
      pos: new THREE.Vector3(-0.35, MEZZ_Y + 1.64, roomD * 0.5 - 1.18),
      target: new THREE.Vector3(1.15, MEZZ_Y - 0.55, -roomD * 0.22),
    },
    mezzanineDetailPose: {
      pos: new THREE.Vector3(roomW * 0.5 - 1.05, MEZZ_Y + 1.56, roomD * 0.5 - 1.25),
      target: new THREE.Vector3(roomW * 0.5 - 1.78, MEZZ_Y + 0.82, roomD * 0.5 - 5.2),
    },
    overviewCam: {
      pos: new THREE.Vector3(0, 1.64, roomD * 0.5 - 1.15),
      target: new THREE.Vector3(0, 1.55, -roomD * 0.25),
    },
  };
}

/**
 * Build a complete 100% PBR interactive Three.js gallery room with detailed walkable mezzanine.
 */
export function buildGalleryRoom({ roomMeta, nextRoomMeta, products, buildModelFn }) {
  const mats = getArchMaterials();
  const layout = computeRoomLayout(products);
  const {
    width,
    depth,
    plinthPlacements,
    wallPlacements,
    entranceSpawn,
    mezzanineSpawn,
    mezzanineDetailPose,
    overviewCam,
  } = layout;

  const root = new THREE.Group();
  root.name = `room-${roomMeta.id}`;

  const interactables = [];
  const colliders = []; // AABBs { minX, maxX, minZ, maxZ, minY, maxY, label }
  const lecternHitMeshes = [];
  const ownedTextures = [];
  const ownedMaterials = [];
  const modelPromises = [];
  const isMegaRoom = plinthPlacements.length > 60;

  // Strictly PBR invisible hitbox material (MeshStandardMaterial — zero non-PBR materials in scene!)
  const invisibleHitMat = new THREE.MeshStandardMaterial({ visible: false });
  ownedMaterials.push(invisibleHitMat);

  // 1. 100% PBR Nero Marquina Honed Black Marble Floor (MeshPhysicalMaterial + POM bevel grooves)
  const floorMat = makeTiledPBRMat(
    getNeroMarbleTextures(width / 2.2, depth / 2.2),
    {
      physical: true,
      normalScale: 0.42,
      aoMapIntensity: 0.88,
      metalness: 0.02,
      roughness: 0.96,
      clearcoat: 0.24,
      clearcoatRoughness: 0.22,
      reflectivity: 0.62,
      envMapIntensity: 0.62,
      pom: {
        scale: 0.010,
        minSteps: 12,
        maxSteps: 48,
        shadowStrength: 0.26,
        fadeStart: 6.5,
        fadeEnd: 15.0,
      },
    },
    ownedTextures,
    ownedMaterials
  );
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(width, depth), floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  floor.name = 'gallery-floor-pbr';
  root.add(floor);

  // Subtle inlaid brushed-brass museum perimeter runner strip in the marble floor
  const runnerW = width - 1.1;
  const runnerD = depth - 1.1;
  for (const [rw, rd, rx, rz] of [
    [runnerW, 0.026, 0, -runnerD * 0.5],
    [runnerW, 0.026, 0, runnerD * 0.5],
    [0.026, runnerD, -runnerW * 0.5, 0],
    [0.026, runnerD, runnerW * 0.5, 0],
  ]) {
    const strip = new THREE.Mesh(new THREE.BoxGeometry(rw, 0.004, rd), mats.brushedBrass);
    strip.position.set(rx, 0.002, rz);
    strip.receiveShadow = true;
    root.add(strip);
  }

  // 2. Old Jaffa Venetian Lime-Plaster Perimeter Walls + Basalt Baseboards + Brass Moldings + Limestone Pilasters
  const addWall = (w, pos, rotY, hasPilasters = true) => {
    const wg = new THREE.Group();
    wg.position.set(pos[0], 0, pos[2]);
    wg.rotation.y = rotY;

    const wallMat = makeTiledPBRMat(
      getJaffaPlasterTextures(w / 2.8, CEILING_H / 2.8),
      {
        normalScale: 0.65,
        aoMapIntensity: 0.65,
        metalness: 0.02,
        roughness: 0.98,
        envMapIntensity: 0.45,
        pom: {
          scale: 0.012,
          minSteps: 12,
          maxSteps: 48,
          shadowStrength: 0.28,
          fadeStart: 8.0,
          fadeEnd: 18.0,
        },
      },
      ownedTextures,
      ownedMaterials
    );

    const wallMesh = new THREE.Mesh(new THREE.PlaneGeometry(w, CEILING_H), wallMat);
    wallMesh.position.y = CEILING_H * 0.5;
    wallMesh.receiveShadow = true;
    wg.add(wallMesh);

    // Honed basalt baseboard (0.20 m) + brushed brass reveal
    const base = new THREE.Mesh(new THREE.BoxGeometry(w, 0.20, 0.045), mats.honedBasalt);
    base.position.set(0, 0.10, 0.0225);
    base.receiveShadow = true;
    wg.add(base);

    const goldBase = new THREE.Mesh(new THREE.BoxGeometry(w, 0.016, 0.052), mats.brushedBrass);
    goldBase.position.set(0, 0.208, 0.026);
    wg.add(goldBase);

    // Mid-level architectural brushed-brass string course aligning with mezzanine fascia height
    const midCourse = new THREE.Mesh(new THREE.BoxGeometry(w, 0.022, 0.048), mats.brushedBrass);
    midCourse.position.set(0, MEZZ_Y, 0.024);
    wg.add(midCourse);

    // Upper cornice brass molding & dark basalt shadow frieze below ceiling
    const goldCornice = new THREE.Mesh(new THREE.BoxGeometry(w, 0.028, 0.068), mats.brushedBrass);
    goldCornice.position.set(0, CEILING_H - 0.36, 0.034);
    wg.add(goldCornice);

    const frieze = new THREE.Mesh(new THREE.BoxGeometry(w, 0.34, 0.04), mats.honedBasalt);
    frieze.position.set(0, CEILING_H - 0.17, 0.02);
    wg.add(frieze);

    if (hasPilasters) {
      let bays = Math.max(3, Math.round(w / 3.8));
      if (bays % 2 === 0) bays += 1;
      for (let i = 1; i < bays; i++) {
        const px = -w * 0.5 + (i / bays) * w;
        const pil = new THREE.Mesh(new THREE.BoxGeometry(0.18, CEILING_H - 0.36, 0.068), mats.stoneCurb);
        pil.position.set(px, (CEILING_H - 0.36) * 0.5, 0.034);
        pil.castShadow = true;
        pil.receiveShadow = true;
        wg.add(pil);

        // Recessed brass reveal strips flanking each limestone pilaster
        for (const side of [-0.095, 0.095]) {
          const trim = new THREE.Mesh(new THREE.BoxGeometry(0.012, CEILING_H - 0.56, 0.072), mats.brushedBrass);
          trim.position.set(px + side, (CEILING_H - 0.36) * 0.5 + 0.08, 0.036);
          wg.add(trim);
        }
      }
    }

    root.add(wg);
  };

  addWall(width, [0, 0, -depth * 0.5], 0, true);           // North feature wall
  addWall(width, [0, 0, depth * 0.5], Math.PI, false);     // South wall (entrance + mezzanine rear)
  addWall(depth, [-width * 0.5, 0, 0], Math.PI / 2, true); // West wall (stairwell gallery)
  addWall(depth, [width * 0.5, 0, 0], -Math.PI / 2, true); // East wall (mezzanine overlook wing)

  // Feature North wall upper carved-limestone ashlar register (so looking from the mezzanine sees rich stone detail!)
  const northUpperStoneMat = makeTiledPBRMat(
    getMezzanineStoneTextures(width / 2.2, (CEILING_H - MEZZ_Y - 0.36) / 1.9),
    {
      normalScale: 1.05,
      aoMapIntensity: 0.88,
      metalness: 0.02,
      roughness: 1.0,
      envMapIntensity: 0.55,
      pom: {
        scale: 0.026,
        minSteps: 16,
        maxSteps: 64,
        shadowStrength: 0.44,
        fadeStart: 9.0,
        fadeEnd: 20.0,
      },
    },
    ownedTextures,
    ownedMaterials
  );
  const northUpper = new THREE.Mesh(new THREE.PlaneGeometry(width - 0.04, CEILING_H - MEZZ_Y - 0.38), northUpperStoneMat);
  northUpper.position.set(0, MEZZ_Y + (CEILING_H - MEZZ_Y - 0.38) * 0.5, -depth * 0.5 + 0.015);
  northUpper.receiveShadow = true;
  root.add(northUpper);

  // Monumental North wall gallery frieze plaque (positioned grandly in the upper atrium, visible from ground & mezzanine)
  const northSignTex = makeWallSignTexture(roomMeta.label, roomMeta.subtitle);
  const northSignMat = new THREE.MeshStandardMaterial({
    map: northSignTex,
    roughness: 0.36,
    metalness: 0.30,
    envMapIntensity: 0.95,
  });
  ownedTextures.push(northSignTex);
  ownedMaterials.push(northSignMat);
  const northSign = new THREE.Mesh(new THREE.BoxGeometry(2.85, 0.70, 0.052), northSignMat);
  northSign.position.set(0, 3.92, -depth * 0.5 + 0.065);
  northSign.castShadow = true;
  root.add(northSign);

  // Architectural brass-framed sconce pair flanking the North frieze
  for (const sx of [-1.95, 1.95]) {
    const sc = buildWallSconce(mats);
    sc.position.set(sx, 3.92, -depth * 0.5 + 0.02);
    root.add(sc);
  }

  // 3. GRAND ARCHITECTURAL MEZZANINE (y = 3.12 m) — Rich Multi-Map PBR Textures Everywhere!
  const mezzGroup = new THREE.Group();
  mezzGroup.name = 'gallery-mezzanine-pbr';

  const southEdgeZ = depth * 0.5 - SOUTH_MEZZ_D;
  const eastEdgeX = width * 0.5 - EAST_MEZZ_W;
  const eastNorthZ = -depth * 0.5 + 2.65;
  const eastWingLen = southEdgeZ - eastNorthZ;
  const stairX0 = -width * 0.5 + 0.08;
  const stairX1 = stairX0 + STAIR_W;
  const stairStartZ = southEdgeZ - STAIR_RUN;

  // 3a. Smoked-Walnut Herringbone Parquet Floors (South Main Deck + East Overlook Wing)
  const parquetPom = {
    scale: 0.012,
    minSteps: 12,
    maxSteps: 48,
    shadowStrength: 0.30,
    fadeStart: 7.0,
    fadeEnd: 16.0,
  };
  const southFloorMat = makeTiledPBRMat(
    getMezzanineParquetTextures(width / 1.55, SOUTH_MEZZ_D / 1.55),
    {
      physical: true,
      normalScale: 1.25,
      aoMapIntensity: 0.95,
      metalness: 0.02,
      roughness: 0.98,
      clearcoat: 0.20,
      clearcoatRoughness: 0.30,
      reflectivity: 0.65,
      envMapIntensity: 0.72,
      pom: parquetPom,
    },
    ownedTextures,
    ownedMaterials
  );
  const southDeckTop = new THREE.Mesh(new THREE.PlaneGeometry(width, SOUTH_MEZZ_D), southFloorMat);
  southDeckTop.rotation.x = -Math.PI / 2;
  southDeckTop.position.set(0, MEZZ_Y, southEdgeZ + SOUTH_MEZZ_D * 0.5);
  southDeckTop.receiveShadow = true;
  southDeckTop.name = 'mezzanine-south-parquet';
  mezzGroup.add(southDeckTop);

  const eastFloorMat = makeTiledPBRMat(
    getMezzanineParquetTextures(EAST_MEZZ_W / 1.55, eastWingLen / 1.55),
    {
      physical: true,
      normalScale: 1.25,
      aoMapIntensity: 0.95,
      metalness: 0.02,
      roughness: 0.98,
      clearcoat: 0.20,
      clearcoatRoughness: 0.30,
      reflectivity: 0.65,
      envMapIntensity: 0.72,
      pom: parquetPom,
    },
    ownedTextures,
    ownedMaterials
  );
  const eastDeckTop = new THREE.Mesh(new THREE.PlaneGeometry(EAST_MEZZ_W, eastWingLen), eastFloorMat);
  eastDeckTop.rotation.x = -Math.PI / 2;
  eastDeckTop.position.set(eastEdgeX + EAST_MEZZ_W * 0.5, MEZZ_Y, eastNorthZ + eastWingLen * 0.5);
  eastDeckTop.receiveShadow = true;
  eastDeckTop.name = 'mezzanine-east-parquet';
  mezzGroup.add(eastDeckTop);

  // Inlaid brushed-brass floor threshold & border trim on the herringbone parquet
  const southFloorTrim = new THREE.Mesh(new THREE.BoxGeometry(width - 0.35, 0.004, 0.036), mats.brushedBrass);
  southFloorTrim.position.set(0, MEZZ_Y + 0.002, southEdgeZ + 0.22);
  mezzGroup.add(southFloorTrim);
  const eastFloorTrim = new THREE.Mesh(new THREE.BoxGeometry(0.036, 0.004, eastWingLen - 0.25), mats.brushedBrass);
  eastFloorTrim.position.set(eastEdgeX + 0.22, MEZZ_Y + 0.002, eastNorthZ + eastWingLen * 0.5);
  mezzGroup.add(eastFloorTrim);

  // 3b. Structural Mezzanine Slab Core, Patinated Bronze Fascia Beams, Twin Brass Reveals & Fluted Oak Acoustic Soffit
  const addDeckStructure = (cx, cz, sx, sz) => {
    // Structural dark bronze fascia core
    const core = new THREE.Mesh(new THREE.BoxGeometry(sx, MEZZ_SLAB_T - 0.01, sz), mats.patinatedBronze);
    core.position.set(cx, MEZZ_Y - MEZZ_SLAB_T * 0.5 - 0.005, cz);
    core.castShadow = true;
    core.receiveShadow = true;
    mezzGroup.add(core);

    // Rich Fluted Smoked-Oak Acoustic Soffit on the underside (visible from ground gallery!)
    const soffitMat = makeTiledPBRMat(
      getFlutedOakTextures(sx / 1.1, sz / 1.8),
      {
        normalScale: 1.35,
        aoMapIntensity: 0.95,
        metalness: 0.02,
        roughness: 0.96,
        envMapIntensity: 0.72,
        pom: {
          scale: 0.022,
          minSteps: 14,
          maxSteps: 64,
          shadowStrength: 0.34,
          fadeStart: 7.5,
          fadeEnd: 17.0,
        },
      },
      ownedTextures,
      ownedMaterials
    );
    const soffit = new THREE.Mesh(new THREE.PlaneGeometry(sx - 0.06, sz - 0.06), soffitMat);
    soffit.rotation.x = Math.PI / 2;
    soffit.position.set(cx, MEZZ_Y - MEZZ_SLAB_T - 0.002, cz);
    soffit.receiveShadow = true;
    mezzGroup.add(soffit);
  };

  addDeckStructure(0, southEdgeZ + SOUTH_MEZZ_D * 0.5, width, SOUTH_MEZZ_D);
  addDeckStructure(eastEdgeX + EAST_MEZZ_W * 0.5, eastNorthZ + eastWingLen * 0.5, EAST_MEZZ_W, eastWingLen);

  // Crisp brushed-brass twin architectural fascia bands wrapping the exposed mezzanine deck edges
  const addFasciaBand = (len, cx, cz, rotY) => {
    const g = new THREE.Group();
    g.position.set(cx, MEZZ_Y - MEZZ_SLAB_T * 0.5, cz);
    g.rotation.y = rotY;
    for (const fy of [-MEZZ_SLAB_T * 0.42, 0, MEZZ_SLAB_T * 0.42]) {
      const strip = new THREE.Mesh(new THREE.BoxGeometry(len + 0.03, fy === 0 ? 0.022 : 0.016, 0.026), mats.brushedBrass);
      strip.position.set(0, fy, 0.012);
      g.add(strip);
    }
    mezzGroup.add(g);
  };
  // South fascia facing North (-Z) from West wall to East inner corner
  addFasciaBand(eastEdgeX - (-width * 0.5), (-width * 0.5 + eastEdgeX) * 0.5, southEdgeZ, Math.PI);
  // East wing inner fascia facing West (-X)
  addFasciaBand(eastWingLen, eastEdgeX, eastNorthZ + eastWingLen * 0.5, -Math.PI / 2);
  // East wing North end fascia facing North (-Z)
  addFasciaBand(EAST_MEZZ_W, eastEdgeX + EAST_MEZZ_W * 0.5, eastNorthZ, Math.PI);

  // Architectural tapered patinated-bronze & brass support columns beneath mezzanine corners (clear of all plinths!)
  const columnSpots = [
    [eastEdgeX + 0.14, eastNorthZ + 0.16],
    [eastEdgeX + 0.14, southEdgeZ + 0.16],
    [-width * 0.5 + STAIR_W + 0.28, southEdgeZ + 0.16],
  ];
  for (const [colX, colZ] of columnSpots) {
    const colH = MEZZ_Y - MEZZ_SLAB_T;
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.088, 0.105, colH, 18), mats.patinatedBronze);
    shaft.position.set(colX, colH * 0.5, colZ);
    shaft.castShadow = true;
    shaft.receiveShadow = true;
    mezzGroup.add(shaft);

    const plinthCol = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.165, 0.16, 18), mats.honedBasalt);
    plinthCol.position.set(colX, 0.08, colZ);
    mezzGroup.add(plinthCol);

    for (const ry of [0.168, colH - 0.04]) {
      const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.125, 0.125, 0.032, 18), mats.brushedBrass);
      collar.position.set(colX, ry, colZ);
      mezzGroup.add(collar);
    }

    colliders.push({
      minX: colX - 0.18,
      maxX: colX + 0.18,
      minZ: colZ - 0.18,
      maxZ: colZ + 0.18,
      minY: 0,
      maxY: MEZZ_Y,
      label: 'mezzanine-column',
    });
  }

  // Recessed PBR warm soffit downlights under the South & East mezzanine decks
  const soffitRingGeo = new THREE.TorusGeometry(0.062, 0.008, 8, 18);
  const soffitCobGeo = new THREE.CircleGeometry(0.048, 16);
  for (let i = 0; i < 5; i++) {
    const lx = -width * 0.36 + (i / 4) * (width * 0.72);
    const dl = new THREE.Group();
    dl.position.set(lx, MEZZ_Y - MEZZ_SLAB_T - 0.005, southEdgeZ + SOUTH_MEZZ_D * 0.5);
    const ring = new THREE.Mesh(soffitRingGeo, mats.brushedBrass);
    ring.rotation.x = Math.PI / 2;
    dl.add(ring);
    const emitter = new THREE.Mesh(soffitCobGeo, mats.bulbEmitter);
    emitter.rotation.x = Math.PI / 2;
    dl.add(emitter);
    mezzGroup.add(dl);
  }
  const eastDownlights = Math.max(3, Math.round(eastWingLen / 2.2));
  for (let i = 0; i < eastDownlights; i++) {
    const lz = eastNorthZ + 0.9 + (i / Math.max(1, eastDownlights - 1)) * (eastWingLen - 1.8);
    const dl = new THREE.Group();
    dl.position.set(eastEdgeX + EAST_MEZZ_W * 0.5, MEZZ_Y - MEZZ_SLAB_T - 0.005, lz);
    const ring = new THREE.Mesh(soffitRingGeo, mats.brushedBrass);
    ring.rotation.x = Math.PI / 2;
    dl.add(ring);
    const emitter = new THREE.Mesh(soffitCobGeo, mats.bulbEmitter);
    emitter.rotation.x = Math.PI / 2;
    dl.add(emitter);
    mezzGroup.add(dl);
  }

  // 3c. HIGH-DETAIL MEZZANINE WALL CLADDING: Fluted Smoked-Oak Wainscot + Carved Jerusalem Travertine Ashlar + Wall Sconces!
  const addMezzWallCladding = (len, pos, rotY, addSconces = true) => {
    const g = new THREE.Group();
    g.position.set(pos[0], MEZZ_Y, pos[2]);
    g.rotation.y = rotY;

    const wainscotH = 1.12;
    const upperH = CEILING_H - MEZZ_Y - wainscotH - 0.38;

    // Dark honed basalt mezzanine baseboard (0.14 m) + brass hairline
    const mBase = new THREE.Mesh(new THREE.BoxGeometry(len, 0.14, 0.048), mats.honedBasalt);
    mBase.position.set(0, 0.07, 0.024);
    g.add(mBase);
    const mBaseBrass = new THREE.Mesh(new THREE.BoxGeometry(len, 0.014, 0.054), mats.brushedBrass);
    mBaseBrass.position.set(0, 0.146, 0.027);
    g.add(mBaseBrass);

    // Lower Fluted Smoked-Oak Acoustic Wainscoting
    const flutedMat = makeTiledPBRMat(
      getFlutedOakTextures(len / 0.95, wainscotH / 1.25),
      {
        normalScale: 1.45,
        aoMapIntensity: 1.0,
        metalness: 0.02,
        roughness: 0.95,
        envMapIntensity: 0.78,
        pom: {
          scale: 0.026,
          minSteps: 16,
          maxSteps: 64,
          shadowStrength: 0.46,
          fadeStart: 8.0,
          fadeEnd: 18.0,
        },
      },
      ownedTextures,
      ownedMaterials
    );
    const wainscot = new THREE.Mesh(new THREE.BoxGeometry(len, wainscotH - 0.15, 0.036), flutedMat);
    wainscot.position.set(0, 0.15 + (wainscotH - 0.15) * 0.5, 0.022);
    wainscot.receiveShadow = true;
    g.add(wainscot);

    // Carved Jerusalem Limestone Dado Chair Rail + Brushed-Brass Reveal
    const chairRail = new THREE.Mesh(new THREE.BoxGeometry(len, 0.068, 0.072), mats.stoneCurb);
    chairRail.position.set(0, wainscotH + 0.024, 0.036);
    chairRail.castShadow = true;
    chairRail.receiveShadow = true;
    g.add(chairRail);
    const chairBrass = new THREE.Mesh(new THREE.BoxGeometry(len, 0.016, 0.078), mats.brushedBrass);
    chairBrass.position.set(0, wainscotH + 0.064, 0.039);
    g.add(chairBrass);

    // Upper Carved Jerusalem Limestone / Roman Travertine Ashlar Stone Wall
    const stoneMat = makeTiledPBRMat(
      getMezzanineStoneTextures(len / 2.1, upperH / 1.85),
      {
        normalScale: 1.18,
        aoMapIntensity: 0.92,
        metalness: 0.02,
        roughness: 1.0,
        envMapIntensity: 0.58,
        pom: {
          scale: 0.026,
          minSteps: 16,
          maxSteps: 64,
          shadowStrength: 0.44,
          fadeStart: 9.0,
          fadeEnd: 20.0,
        },
      },
      ownedTextures,
      ownedMaterials
    );
    const upperWall = new THREE.Mesh(new THREE.PlaneGeometry(len, upperH), stoneMat);
    upperWall.position.set(0, wainscotH + 0.07 + upperH * 0.5, 0.018);
    upperWall.receiveShadow = true;
    g.add(upperWall);

    // Rhythmic dark patinated-bronze architectural pilasters + warm fluted alabaster wall sconces
    const bays = Math.max(2, Math.round(len / 2.9));
    for (let i = 1; i < bays; i++) {
      const px = -len * 0.5 + (i / bays) * len;
      const pil = new THREE.Mesh(new THREE.BoxGeometry(0.11, upperH + wainscotH, 0.065), mats.patinatedBronze);
      pil.position.set(px, (upperH + wainscotH) * 0.5, 0.036);
      pil.castShadow = true;
      g.add(pil);

      const pilBrass = new THREE.Mesh(new THREE.BoxGeometry(0.018, upperH + wainscotH - 0.14, 0.072), mats.brushedBrass);
      pilBrass.position.set(px, (upperH + wainscotH) * 0.5, 0.039);
      g.add(pilBrass);
    }

    if (addSconces) {
      for (let i = 0; i < bays; i++) {
        const sx = -len * 0.5 + ((i + 0.5) / bays) * len;
        const sconce = buildWallSconce(mats);
        sconce.position.set(sx, 1.82, 0.022);
        g.add(sconce);
      }
    }

    mezzGroup.add(g);
  };

  // Apply rich mezzanine cladding on South rear wall, full East upper wall, and full West upper wall!
  addMezzWallCladding(width - 0.04, [0, 0, depth * 0.5 - 0.012], Math.PI, true);
  addMezzWallCladding(depth - 0.04, [width * 0.5 - 0.012, 0, 0], -Math.PI / 2, true);
  addMezzWallCladding(depth - 0.04, [-width * 0.5 + 0.012, 0, 0], Math.PI / 2, true);

  // Archival Frank Meisler Atelier plaques mounted along the East Mezzanine Travertine Wall
  const mezzPlaques = [
    {
      z: eastNorthZ + eastWingLen * 0.28,
      heading: 'OLD JAFFA ATELIER',
      sub: 'MEZZANINE OVERLOOK · EST. 1966',
      lines: [
        'Each Frank Meisler sculpture is hand-cast',
        'in brass, sterling silver, and 24K gold',
        'at the historic Old Jaffa foundry.',
        'Kinetic spheres, hidden doors, and engraved',
        'details invite unhurried close inspection.',
      ],
    },
    {
      z: eastNorthZ + eastWingLen * 0.72,
      heading: roomMeta.label,
      sub: `${roomMeta.wingLabel} COLLECTION`,
      lines: [
        `${products.length} curated pieces displayed below`,
        'at exact 1:1 physical catalog dimensions.',
        'Inspect the monograph lectern on this deck',
        'or click any sculpture below for provenance,',
        'measurements, and archival photography.',
      ],
    },
  ];
  for (const mp of mezzPlaques) {
    const pTex = makeMezzaninePlaqueTexture(mp.heading, mp.sub, mp.lines);
    ownedTextures.push(pTex);
    const pMat = new THREE.MeshStandardMaterial({
      map: pTex,
      roughness: 0.62,
      metalness: 0.14,
      envMapIntensity: 0.42,
    });
    ownedMaterials.push(pMat);
    const frame = new THREE.Mesh(new THREE.BoxGeometry(0.036, 0.74, 1.06), mats.brushedBrass);
    frame.position.set(width * 0.5 - 0.04, MEZZ_Y + 1.72, mp.z);
    mezzGroup.add(frame);
    const panel = new THREE.Mesh(new THREE.BoxGeometry(0.044, 0.69, 1.01), pMat);
    panel.position.set(width * 0.5 - 0.042, MEZZ_Y + 1.72, mp.z);
    mezzGroup.add(panel);
  }

  // 3d. Detailed Tempered-Glass & Brushed-Brass Mezzanine Balustrade (leaving stairhead open!)
  const southRailStartX = stairX1 + 0.04;
  // South overlook edge from stairhead across to East wing inner corner
  mezzGroup.add(buildBalustradeRun(mats, southRailStartX, southEdgeZ + 0.08, eastEdgeX + 0.08, southEdgeZ + 0.08, MEZZ_Y, {
    includeEndPosts: [true, true],
  }));
  // East overlook edge running North along the gallery hall
  mezzGroup.add(buildBalustradeRun(mats, eastEdgeX + 0.08, southEdgeZ + 0.08, eastEdgeX + 0.08, eastNorthZ + 0.08, MEZZ_Y, {
    includeEndPosts: [false, true],
  }));
  // East wing North end cap railing
  mezzGroup.add(buildBalustradeRun(mats, eastEdgeX + 0.08, eastNorthZ + 0.08, width * 0.5 - 0.06, eastNorthZ + 0.08, MEZZ_Y, {
    includeEndPosts: [false, true],
  }));

  // Mezzanine safety railing colliders (active when visitor is on the mezzanine, y >= 2.4 m!)
  colliders.push(
    // South overlook railing barrier (from stair opening to East inner corner)
    { minX: southRailStartX - 0.05, maxX: eastEdgeX + 0.14, minZ: southEdgeZ - 0.25, maxZ: southEdgeZ + 0.18, minY: 2.35, maxY: CEILING_H, label: 'mezz-rail-south' },
    // East wing West edge railing barrier
    { minX: eastEdgeX - 0.25, maxX: eastEdgeX + 0.18, minZ: eastNorthZ - 0.15, maxZ: southEdgeZ + 0.14, minY: 2.35, maxY: CEILING_H, label: 'mezz-rail-east' },
    // East wing North end railing barrier
    { minX: eastEdgeX - 0.15, maxX: width * 0.5, minZ: eastNorthZ - 0.25, maxZ: eastNorthZ + 0.18, minY: 2.35, maxY: CEILING_H, label: 'mezz-rail-east-north' }
  );

  // 3e. Sculptural Mezzanine Museum Bench (ebonized walnut & tufted Morocco leather)
  const mezzBench = buildMezzanineBench(mats);
  const benchX = Math.min(2.45, eastEdgeX - 1.35);
  const benchZ = depth * 0.5 - 0.72;
  mezzBench.position.set(benchX, MEZZ_Y, benchZ);
  mezzGroup.add(mezzBench);
  colliders.push({
    minX: benchX - 1.02,
    maxX: benchX + 1.02,
    minZ: benchZ - 0.38,
    maxZ: benchZ + 0.38,
    minY: 2.35,
    maxY: CEILING_H,
    label: 'mezzanine-bench',
  });

  // 3f. Monumental Walkable Floating Staircase (West wall, ascending from ground z = stairStartZ up to South Mezzanine z = southEdgeZ!)
  const stairGroup = new THREE.Group();
  stairGroup.name = 'mezzanine-staircase-pbr';
  const stepCount = 16;
  const stepRise = MEZZ_Y / stepCount;
  const stepDepth = STAIR_RUN / stepCount;
  const stairCx = (stairX0 + stairX1) * 0.5;

  // Twin dark patinated-bronze structural diagonal stringers
  const stringerLen = Math.hypot(STAIR_RUN, MEZZ_Y);
  const stringerAngle = Math.atan2(MEZZ_Y, STAIR_RUN);
  for (const sx of [stairX0 + 0.08, stairX1 - 0.08]) {
    const stringer = new THREE.Mesh(new THREE.BoxGeometry(0.068, 0.24, stringerLen + 0.12), mats.patinatedBronze);
    stringer.position.set(sx, MEZZ_Y * 0.5 - 0.12, stairStartZ + STAIR_RUN * 0.5);
    stringer.rotation.x = -stringerAngle;
    stringer.castShadow = true;
    stringer.receiveShadow = true;
    stairGroup.add(stringer);
  }

  // 16 thick honed-basalt & walnut treads with brushed-brass anti-slip nosing strips
  for (let s = 0; s < stepCount; s++) {
    const sy = (s + 1) * stepRise;
    const sz = stairStartZ + (s + 0.5) * stepDepth;

    const treadBase = new THREE.Mesh(new THREE.BoxGeometry(STAIR_W, 0.052, stepDepth + 0.04), mats.honedBasalt);
    treadBase.position.set(stairCx, sy - 0.036, sz);
    treadBase.castShadow = true;
    treadBase.receiveShadow = true;
    stairGroup.add(treadBase);

    const treadTop = new THREE.Mesh(new THREE.BoxGeometry(STAIR_W - 0.06, 0.016, stepDepth + 0.02), mats.ebonizedWalnut);
    treadTop.position.set(stairCx, sy - 0.006, sz);
    treadTop.receiveShadow = true;
    stairGroup.add(treadTop);

    // Brushed-brass anti-slip front edge nosing
    const nosing = new THREE.Mesh(new THREE.BoxGeometry(STAIR_W - 0.02, 0.014, 0.022), mats.brushedBrass);
    nosing.position.set(stairCx, sy - 0.004, sz - stepDepth * 0.5 - 0.01);
    stairGroup.add(nosing);
  }

  // Sloped glass & brushed-brass stair balustrade along the open gallery side of the staircase
  stairGroup.add(buildBalustradeRun(
    mats,
    stairX1 + 0.04,
    stairStartZ,
    stairX1 + 0.04,
    southEdgeZ + 0.08,
    0.04,
    { includeEndPosts: [true, false], isStair: true, yEnd: MEZZ_Y }
  ));
  // Matching wall-mounted brushed-brass handrail along the West wall beside the stairs
  const wallHandrail = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.024, stringerLen + 0.1, 14), mats.handrailBrass);
  wallHandrail.rotation.x = Math.PI / 2 - stringerAngle;
  wallHandrail.position.set(-width * 0.5 + 0.085, MEZZ_Y * 0.5 + 0.96, stairStartZ + STAIR_RUN * 0.5);
  stairGroup.add(wallHandrail);

  mezzGroup.add(stairGroup);
  root.add(mezzGroup);

  // Stair side guard collider so visitor walks onto stairs from the North foot (not clipping through the side stringer!)
  colliders.push({
    minX: stairX1 - 0.04,
    maxX: stairX1 + 0.14,
    minZ: stairStartZ + 0.05,
    maxZ: southEdgeZ + 0.05,
    minY: 0,
    maxY: CEILING_H,
    label: 'stair-side-rail',
  });

  // 4. COFFERED ACOUSTIC-PLASTER & SMOKED-OAK BEAM CEILING (y = 6.40 m) + PBR Track-Light Rails
  const ceilMat = makeTiledPBRMat(
    getAcousticCeilingTextures(width / 2.4, depth / 2.4),
    {
      normalScale: 0.85,
      aoMapIntensity: 0.88,
      metalness: 0.04,
      roughness: 0.98,
      envMapIntensity: 0.45,
      pom: {
        scale: 0.010,
        minSteps: 8,
        maxSteps: 32,
        shadowStrength: 0.18,
        fadeStart: 8.0,
        fadeEnd: 16.0,
      },
    },
    ownedTextures,
    ownedMaterials
  );
  const ceiling = new THREE.Mesh(new THREE.PlaneGeometry(width, depth), ceilMat);
  ceiling.rotation.x = Math.PI / 2;
  ceiling.position.y = CEILING_H;
  ceiling.receiveShadow = true;
  ceiling.name = 'gallery-ceiling-pbr';
  root.add(ceiling);

  // Recessed Smoked-Oak Acoustic Slat Paneling inside the mezzanine ceiling coffers (extra detail looking up from mezzanine!)
  const mezzCeilMat = makeTiledPBRMat(
    getFlutedOakTextures(width / 1.2, SOUTH_MEZZ_D / 1.4),
    {
      normalScale: 1.35,
      aoMapIntensity: 0.95,
      metalness: 0.02,
      roughness: 0.95,
      envMapIntensity: 0.65,
      pom: {
        scale: 0.020,
        minSteps: 14,
        maxSteps: 48,
        shadowStrength: 0.30,
        fadeStart: 8.0,
        fadeEnd: 18.0,
      },
    },
    ownedTextures,
    ownedMaterials
  );
  const southCeilBay = new THREE.Mesh(new THREE.PlaneGeometry(width - 0.8, SOUTH_MEZZ_D - 0.4), mezzCeilMat);
  southCeilBay.rotation.x = Math.PI / 2;
  southCeilBay.position.set(0, CEILING_H - 0.025, southEdgeZ + SOUTH_MEZZ_D * 0.5);
  root.add(southCeilBay);

  const eastCeilBay = new THREE.Mesh(new THREE.PlaneGeometry(EAST_MEZZ_W - 0.3, eastWingLen - 0.5), mezzCeilMat);
  eastCeilBay.rotation.x = Math.PI / 2;
  eastCeilBay.position.set(eastEdgeX + EAST_MEZZ_W * 0.5, CEILING_H - 0.025, eastNorthZ + eastWingLen * 0.5);
  root.add(eastCeilBay);

  // Deep 3D architectural coffer grid beams (smoked-oak beams + patinated bronze caps + brushed brass cove trim)
  const beamY = CEILING_H - 0.16;
  const xBeams = [-width * 0.5 + 0.25, -width * 0.22, width * 0.22, eastEdgeX, width * 0.5 - 0.25];
  for (const bx of xBeams) {
    const beam = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.30, depth - 0.12), mats.oakBeam);
    beam.position.set(bx, beamY, 0);
    root.add(beam);
    const bTrim = new THREE.Mesh(new THREE.BoxGeometry(0.25, 0.018, depth - 0.12), mats.brushedBrass);
    bTrim.position.set(bx, beamY - 0.152, 0);
    root.add(bTrim);
  }
  const zBeams = [-depth * 0.5 + 0.25, -depth * 0.16, depth * 0.14, southEdgeZ, depth * 0.5 - 0.25];
  for (const bz of zBeams) {
    const beam = new THREE.Mesh(new THREE.BoxGeometry(width - 0.12, 0.30, 0.24), mats.oakBeam);
    beam.position.set(0, beamY, bz);
    root.add(beam);
    const bTrim = new THREE.Mesh(new THREE.BoxGeometry(width - 0.12, 0.018, 0.25), mats.brushedBrass);
    bTrim.position.set(0, beamY - 0.152, bz);
    root.add(bTrim);
  }

  // Suspended patinated-bronze linear track-light rails
  const cofW = width - 2.2;
  const cofD = depth - 2.2;
  const trackY = CEILING_H - 0.42;
  for (const [rw, rd, rx, rz] of [
    [cofW, 0.06, 0, -cofD * 0.30],
    [cofW, 0.06, 0, cofD * 0.28],
    [0.06, cofD, -cofW * 0.32, 0],
    [0.06, cofD, cofW * 0.32, 0],
  ]) {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(rw, 0.045, rd), mats.patinatedBronze);
    rail.position.set(rx, trackY, rz);
    root.add(rail);
  }

  // 5. True-Scale Reference Group: 2.20 m Luxury Double Doorways + 1.72 m Cast-Bronze Visitor
  const scaleGroup = new THREE.Group();
  scaleGroup.name = 'scale-reference-group';

  const nextLabel = nextRoomMeta ? nextRoomMeta.label : roomMeta.wingLabel;
  const sideDoor = buildGalleryDoorway(
    mats,
    nextLabel,
    nextRoomMeta ? 'CLICK TO ENTER NEXT ROOM · 2.20 M' : 'ADJOINING GALLERY · 2.20 M',
    ownedTextures,
    ownedMaterials
  );
  sideDoor.position.set(width * 0.5 - 0.05, 0, -depth * 0.5 + 1.65);
  sideDoor.rotation.y = -Math.PI / 2;
  scaleGroup.add(sideDoor);

  let doorPortalMesh = null;
  if (nextRoomMeta) {
    doorPortalMesh = new THREE.Mesh(
      new THREE.BoxGeometry(DOOR_W + 0.2, DOOR_H + 0.2, 0.35),
      invisibleHitMat
    );
    doorPortalMesh.position.set(width * 0.5 - 0.12, DOOR_H * 0.5, -depth * 0.5 + 1.65);
    doorPortalMesh.rotation.y = -Math.PI / 2;
    doorPortalMesh.userData.doorTargetRoom = nextRoomMeta;
    root.add(doorPortalMesh);
  }

  const entranceDoor = buildGalleryDoorway(mats, roomMeta.label, roomMeta.subtitle, ownedTextures, ownedMaterials);
  entranceDoor.position.set(0, 0, depth * 0.5 - 0.05);
  entranceDoor.rotation.y = Math.PI;
  scaleGroup.add(entranceDoor);

  const visitor = buildHumanScaleSilhouette(mats);
  const visX = width * 0.5 - 1.35;
  const visZ = -depth * 0.5 + 2.55;
  visitor.position.set(visX, 0, visZ);
  visitor.rotation.y = -Math.PI * 0.62;
  scaleGroup.add(visitor);
  colliders.push({
    minX: visX - 0.30,
    maxX: visX + 0.30,
    minZ: visZ - 0.30,
    maxZ: visZ + 0.30,
    minY: 0,
    maxY: 2.2,
    label: 'visitor',
  });
  root.add(scaleGroup);

  // 6. Two Physical 3D PBR Illuminated Folio Lecterns (one in entrance promenade, one on Mezzanine!)
  const groundLectern = buildFolioLectern(mats, roomMeta, products.length, invisibleHitMat, ownedTextures, ownedMaterials);
  const glX = Math.min(2.35, eastEdgeX - 0.85);
  const glZ = depth * 0.5 - 1.68;
  groundLectern.group.position.set(glX, 0, glZ);
  groundLectern.group.rotation.y = -0.45;
  root.add(groundLectern.group);
  lecternHitMeshes.push(groundLectern.hitMesh);
  colliders.push({
    minX: glX - 0.36,
    maxX: glX + 0.36,
    minZ: glZ - 0.34,
    maxZ: glZ + 0.34,
    minY: 0,
    maxY: 2.2,
    label: 'ground-folio-lectern',
  });

  const mezzLectern = buildFolioLectern(mats, roomMeta, products.length, invisibleHitMat, ownedTextures, ownedMaterials);
  const mlX = -1.65;
  const mlZ = southEdgeZ + 0.72;
  mezzLectern.group.position.set(mlX, MEZZ_Y, mlZ);
  mezzLectern.group.rotation.y = 0.25;
  root.add(mezzLectern.group);
  lecternHitMeshes.push(mezzLectern.hitMesh);
  colliders.push({
    minX: mlX - 0.36,
    maxX: mlX + 0.36,
    minZ: mlZ - 0.34,
    maxZ: mlZ + 0.34,
    minY: 2.35,
    maxY: CEILING_H,
    label: 'mezzanine-folio-lectern',
  });

  // 7. Place Every Plinth-Mounted Sculpture at Exact True Scale (100% PBR Instanced Plinths & Spotlights!)
  const isLowMem = (typeof navigator !== 'undefined' && (/Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || '') || (Number(navigator.deviceMemory || 0) > 0 && Number(navigator.deviceMemory) <= 4))) || (typeof window !== 'undefined' && window.innerWidth < 768);
  const unitBoxGeo = new THREE.BoxGeometry(1, 1, 1);
  const unitPlaneGeo = new THREE.PlaneGeometry(1, 1);
  const spotGeos = {
    stem: new THREE.CylinderGeometry(0.010, 0.010, 0.14, 8),
    can: new THREE.CylinderGeometry(0.044, 0.056, 0.17, 14),
    bezel: new THREE.TorusGeometry(0.052, 0.006, 8, 16),
    cob: new THREE.CircleGeometry(0.038, 14),
    lens: new THREE.SphereGeometry(0.044, 14, 8, 0, Math.PI * 2, 0, Math.PI * 0.45),
  };

  // Deduplicate identical museum plaque CanvasTextures across duplicate SKUs (saves ~50% placard VRAM!)
  const labelMatCache = new Map();
  const getSharedLabelMaterial = (product) => {
    const key = `${product.name || ''}|${product.price_usd || ''}|${formatDims(product.dimensions_cm)}`;
    let m = labelMatCache.get(key);
    if (!m) {
      const tex = makePlinthLabelTexture(product);
      m = new THREE.MeshStandardMaterial({
        map: tex,
        roughness: 0.34,
        metalness: 0.24,
        envMapIntensity: 0.85,
      });
      ownedTextures.push(tex);
      ownedMaterials.push(m);
      labelMatCache.set(key, m);
    }
    return m;
  };

  // Pre-allocate 5 InstancedMeshes for all museum pedestals (collapses 150*5 = 750 draw calls -> 5 draw calls!)
  const nPlinths = plinthPlacements.length;
  const instKick = nPlinths > 0 ? new THREE.InstancedMesh(unitBoxGeo, mats.honedBasalt, nPlinths) : null;
  const instFloorCollar = nPlinths > 0 ? new THREE.InstancedMesh(unitBoxGeo, mats.brushedBrass, nPlinths) : null;
  const instShaft = nPlinths > 0 ? new THREE.InstancedMesh(unitBoxGeo, mats.plinthBody, nPlinths) : null;
  const instGoldCollar = nPlinths > 0 ? new THREE.InstancedMesh(unitBoxGeo, mats.brushedBrass, nPlinths) : null;
  const instCap = nPlinths > 0 ? new THREE.InstancedMesh(unitBoxGeo, mats.plinthTop, nPlinths) : null;
  if (instShaft) {
    instShaft.castShadow = !isMegaRoom;
    instShaft.receiveShadow = true;
  }
  if (instCap) {
    instCap.receiveShadow = true;
  }
  const plinthInstBatches = [instKick, instFloorCollar, instShaft, instGoldCollar, instCap];
  const instancedMeshes = plinthInstBatches.filter(Boolean);
  for (const im of instancedMeshes) {
    im.frustumCulled = false; // Room-wide instanced batch stays visible from any corner
    root.add(im);
  }

  const plinthSavedMatrices = [];
  const hiddenInstMatrix = new THREE.Matrix4().compose(
    new THREE.Vector3(0, -200, 0),
    new THREE.Quaternion(),
    new THREE.Vector3(0, 0, 0)
  );

  const spotPositions = [];
  const tmpMat = new THREE.Matrix4();
  const tmpPos = new THREE.Vector3();
  const tmpQuat = new THREE.Quaternion();
  const tmpScale = new THREE.Vector3();
  const yAxis = new THREE.Vector3(0, 1, 0);

  for (let i = 0; i < plinthPlacements.length; i++) {
    const pl = plinthPlacements[i];
    const { product, x, z, yaw, plinthH, plinthW, isHero } = pl;

    // Populate instanced pedestal matrices (exact world transform matching original plinths 1:1)
    tmpQuat.setFromAxisAngle(yAxis, yaw);
    const savedMats = [];
    const setInst = (im, py, sx, sy, sz) => {
      tmpPos.set(x, py, z);
      tmpScale.set(sx, sy, sz);
      tmpMat.compose(tmpPos, tmpQuat, tmpScale);
      im.setMatrixAt(i, tmpMat);
      savedMats.push(tmpMat.clone());
    };
    setInst(instKick, 0.03, plinthW - 0.04, 0.06, plinthW - 0.04);
    setInst(instFloorCollar, 0.062, plinthW - 0.032, 0.008, plinthW - 0.032);
    setInst(instShaft, 0.065 + (plinthH - 0.085) * 0.5, plinthW, plinthH - 0.085, plinthW);
    setInst(instGoldCollar, plinthH - 0.026, plinthW + 0.010, 0.016, plinthW + 0.010);
    setInst(instCap, plinthH - 0.009, plinthW + 0.006, 0.018, plinthW + 0.006);
    plinthSavedMatrices.push(savedMats);

    const plinthGroup = new THREE.Group();
    plinthGroup.position.set(x, 0, z);
    plinthGroup.rotation.y = yaw;

    // Zero-draw-call invisible PBR pedestal occluder for exact raycast switching & occlusion!
    const plinthOccluder = new THREE.Mesh(unitBoxGeo, invisibleHitMat);
    plinthOccluder.scale.set(plinthW + 0.01, plinthH, plinthW + 0.01);
    plinthOccluder.position.y = plinthH * 0.5;
    plinthGroup.add(plinthOccluder);

    // Museum plaque angled cleanly on front upper face of plinth (shared deduplicated texture!)
    const labelMat = getSharedLabelMaterial(product);
    const labelMesh = new THREE.Mesh(unitPlaneGeo, labelMat);
    labelMesh.scale.set(Math.min(plinthW * 0.72, 0.25), 0.078, 1);
    labelMesh.position.set(0, plinthH - 0.105, plinthW * 0.5 + 0.007);
    labelMesh.rotation.x = -0.14;
    plinthGroup.add(labelMesh);

    // Real Blender-built .glb sculpture resting flush at y = plinthH (closest to entrance loads first!)
    const distFromEntrance = Math.hypot(x - entranceSpawn.pos.x, z - entranceSpawn.pos.z);
    const sculpture = buildModelFn(product, { priority: Math.round(distFromEntrance * 10) + (isHero ? 0 : 15) });
    sculpture.position.y = plinthH;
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

    // Invisible PBR click/hover fallback hitbox tightly covering sculpture
    const footW = Math.max((product.dimensions_cm?.width || 12) / 100, 0.08);
    const footL = Math.max((product.dimensions_cm?.length || 10) / 100, 0.08);
    const hM = Math.max((product.dimensions_cm?.height || 15) / 100, 0.14);
    const hitW = Math.max(footW * 1.12, Math.min(plinthW * 0.86, 0.24));
    const hitD = Math.max(footL * 1.12, Math.min(plinthW * 0.86, 0.24));
    const hitH = Math.max(hM + 0.05, 0.20);
    const hitMesh = new THREE.Mesh(unitBoxGeo, invisibleHitMat);
    hitMesh.scale.set(hitW, hitH, hitD);
    hitMesh.position.y = plinthH + hitH * 0.5 - 0.02;
    plinthGroup.add(hitMesh);

    // Collect overhead track spotlight coordinates for a single instanced batch (5 draw calls total!)
    if ((!isMegaRoom && (isHero || plinthPlacements.length <= 28)) || (isMegaRoom && i % 4 === 0)) {
      spotPositions.push([x, trackY - 0.12, z]);
    }

    root.add(plinthGroup);

    const halfP = plinthW * 0.5 + 0.03;
    const plinthCollider = {
      minX: x - halfP,
      maxX: x + halfP,
      minZ: z - halfP,
      maxZ: z + halfP,
      minY: 0,
      maxY: 2.3,
      label: product.name,
      productId: product.id,
      disabled: false,
    };
    colliders.push(plinthCollider);

    const viewDist = Math.max(plinthW * 0.5 + 0.56, Math.min(1.58, Math.max(hM, footW) * 2.35 + 0.38));
    const fwd = new THREE.Vector3(Math.sin(yaw), 0, Math.cos(yaw));
    const right = new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw));
    const focusTarget = new THREE.Vector3(x, plinthH + hM * 0.48, z);
    const focusPos = new THREE.Vector3(x, Math.min(1.64, Math.max(1.26, plinthH + hM * 0.62 + 0.18)), z)
      .addScaledVector(fwd, viewDist)
      .addScaledVector(right, viewDist * 0.14);

    const entry = {
      hitMesh,
      labelMesh,
      plinthPickMeshes: [plinthOccluder, labelMesh],
      isWallMounted: false,
      plinthIndex: i,
      collider: plinthCollider,
      priceHidden: false,
      product,
      sculpture,
      plinthGroup,
      revolveTarget: sculpture.userData?.revolveTarget || null,
      focusPos,
      focusTarget,
      goldCollar: null,
    };
    sculpture.userData.entryRef = entry;
    hitMesh.userData.interactable = entry;
    interactables.push(entry);
  }

  for (const im of instancedMeshes) {
    im.instanceMatrix.needsUpdate = true;
  }

  // Instance all overhead track spotlight canisters into 5 GPU draw calls (down from up to 190!)
  if (spotPositions.length > 0) {
    const nS = spotPositions.length;
    const spotBatches = [
      [spotGeos.stem, mats.patinatedBronze, 0.085, 0],
      [spotGeos.can, mats.patinatedBronze, 0.0, 0],
      [spotGeos.bezel, mats.brushedBrass, -0.082, 0],
      [spotGeos.cob, mats.bulbEmitter, -0.068, Math.PI / 2],
      [spotGeos.lens, mats.opticalLens, -0.084, 0],
    ];
    const xAxis = new THREE.Vector3(1, 0, 0);
    for (const [geo, mat, dy, rx] of spotBatches) {
      const im = new THREE.InstancedMesh(geo, mat, nS);
      im.frustumCulled = false;
      tmpQuat.setFromAxisAngle(xAxis, rx);
      tmpScale.set(1, 1, 1);
      for (let s = 0; s < nS; s++) {
        const [sx, sy, sz] = spotPositions[s];
        tmpPos.set(sx, sy + dy, sz);
        tmpMat.compose(tmpPos, tmpQuat, tmpScale);
        im.setMatrixAt(s, tmpMat);
      }
      im.instanceMatrix.needsUpdate = true;
      instancedMeshes.push(im);
      root.add(im);
    }
  }

  // 8. Place Wall-Mounted Sculptures / Prints at Eye Level (1.52–1.56 m)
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

    // Brushed-brass picture light bar + PBR emissive light strip above wall work
    const barW = Math.min(wM * 0.74, 0.44);
    const picBar = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, barW, 12), mats.brushedBrass);
    picBar.rotation.z = Math.PI / 2;
    picBar.position.set(0, hM * 0.5 + 0.14, 0.16);
    mountGroup.add(picBar);
    const picBulb = new THREE.Mesh(new THREE.BoxGeometry(barW * 0.85, 0.005, 0.008), mats.bulbEmitter);
    picBulb.position.set(0, hM * 0.5 + 0.129, 0.155);
    mountGroup.add(picBulb);
    const picArm = new THREE.Mesh(new THREE.BoxGeometry(0.016, 0.016, 0.16), mats.brushedBrass);
    picArm.position.set(0, hM * 0.5 + 0.14, 0.08);
    mountGroup.add(picArm);

    const labelMat = getSharedLabelMaterial(product);
    const labelMesh = new THREE.Mesh(unitPlaneGeo, labelMat);
    labelMesh.scale.set(0.24, 0.075, 1);
    labelMesh.position.set(0, -hM * 0.5 - 0.14, 0.015);
    mountGroup.add(labelMesh);

    const hitMesh = new THREE.Mesh(unitBoxGeo, invisibleHitMat);
    hitMesh.scale.set(Math.max(wM + 0.12, 0.30), Math.max(hM + 0.16, 0.30), Math.max(lM + 0.12, 0.14));
    hitMesh.position.set(0, 0, lM * 0.5 + 0.02);
    mountGroup.add(hitMesh);

    root.add(mountGroup);

    const normal = new THREE.Vector3(Math.sin(yaw), 0, Math.cos(yaw));
    const viewDist = Math.max(0.72, Math.max(wM, hM) * 1.65 + 0.28);
    const focusTarget = new THREE.Vector3(x, y, z).addScaledVector(normal, lM * 0.5);
    const focusPos = focusTarget.clone().addScaledVector(normal, viewDist).add(new THREE.Vector3(0, 0.04, 0));

    const entry = {
      hitMesh,
      labelMesh,
      plinthPickMeshes: [labelMesh, picBar, picArm],
      isWallMounted: true,
      plinthIndex: -1,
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

  // 9. Physically Based Warm Museum Lighting Rig (Hemisphere + Shadow Key + Real Gallery SpotLights + Mezzanine Sconce Fill)
  const hemi = new THREE.HemisphereLight(0xfff4e0, 0x2a231c, 0.62);
  root.add(hemi);

  const keyLight = new THREE.DirectionalLight(0xfff1d6, 1.55);
  keyLight.position.set(width * 0.20, CEILING_H + 2.4, depth * 0.24);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  const shSpan = Math.max(width, depth) * 0.65;
  keyLight.shadow.camera.left = -shSpan;
  keyLight.shadow.camera.right = shSpan;
  keyLight.shadow.camera.top = shSpan;
  keyLight.shadow.camera.bottom = -shSpan;
  keyLight.shadow.camera.near = 0.5;
  keyLight.shadow.camera.far = 26;
  keyLight.shadow.bias = -0.0004;
  keyLight.shadow.normalBias = 0.02;
  root.add(keyLight);

  // Two real warm overhead museum SpotLights creating physical light pools on sculptures & marble floor!
  const spotTargets = [
    [-width * 0.14, 0.8, -depth * 0.12],
    [width * 0.14, 0.8, depth * 0.06],
  ];
  for (const [tx, ty, tz] of spotTargets) {
    const sp = new THREE.SpotLight(0xffe4b5, 36.0, 16.0, 0.66, 0.72, 1.6);
    sp.position.set(tx, CEILING_H - 0.55, tz + 0.6);
    sp.target.position.set(tx, ty, tz);
    root.add(sp);
    root.add(sp.target);
  }

  // Warm museum fill & mezzanine architectural point lights (illuminates parquet, travertine walls, fluted oak & glass!)
  const lightPositions = [
    [-width * 0.24, CEILING_H - 0.85, -depth * 0.20, 0xffe2b5, 16.0],
    [width * 0.24, CEILING_H - 0.85, -depth * 0.20, 0xffe6c0, 16.0],
    // Mezzanine South deck warm lighting (balanced so walnut parquet & parchment stay rich)
    [-width * 0.24, MEZZ_Y + 2.35, southEdgeZ + SOUTH_MEZZ_D * 0.52, 0xffdca8, 9.5],
    [width * 0.22, MEZZ_Y + 2.35, southEdgeZ + SOUTH_MEZZ_D * 0.52, 0xffdca8, 9.5],
    // Mezzanine East wing warm sconce lighting
    [eastEdgeX + EAST_MEZZ_W * 0.52, MEZZ_Y + 2.25, eastNorthZ + eastWingLen * 0.48, 0xffdfb0, 9.0],
  ];
  for (const [lx, ly, lz, hex, intensity] of lightPositions) {
    const pt = new THREE.PointLight(hex, intensity, Math.max(width, depth) * 1.35, 1.65);
    pt.position.set(lx, ly, lz);
    root.add(pt);
  }

  // Optional Nano Banana 3 single-plane POM relief pilot showcase (active ONLY when ?pomTest=1)
  if (new URLSearchParams(window.location.search).get('pomTest') === '1') {
    const texLoader = new THREE.TextureLoader();
    const baseDir = ['meisler', 'nanobanana'].join('-');
    const nbAlbedo = texLoader.load(`${baseDir}/test-albedo.png`);
    nbAlbedo.colorSpace = THREE.SRGBColorSpace;
    nbAlbedo.anisotropy = 8;
    const nbNormal = texLoader.load(`${baseDir}/test-normal.png`);
    nbNormal.colorSpace = THREE.NoColorSpace;
    nbNormal.anisotropy = 8;
    const nbHeight = texLoader.load(`${baseDir}/test-height.png`);
    nbHeight.colorSpace = THREE.NoColorSpace;
    nbHeight.anisotropy = 8;
    ownedTextures.push(nbAlbedo, nbNormal, nbHeight);

    const nbMat = new THREE.MeshStandardMaterial({
      name: 'NanoBanana3_POM_TestPlane',
      map: nbAlbedo,
      normalMap: nbNormal,
      // Verified quantitatively against test-height.png gradients: test-normal.png uses (-X, +Y, +Z)
      normalScale: new THREE.Vector2(-1.15, 1.15),
      metalness: 0.84,
      roughness: 0.34,
      envMapIntensity: 1.32,
    });
    applyParallaxOcclusionMapping(nbMat, {
      heightMap: nbHeight,
      source: 'heightMap',
      scale: 0.036,
      minSteps: 20,
      maxSteps: 64,
      shadowStrength: 0.50,
      clampUv: true,
      maxOffset: 0.058,
      fadeStart: 6.0,
      fadeEnd: 14.0,
    });
    ownedMaterials.push(nbMat);

    // Strictly a 1-face (2-triangle) flat plane mounted on a brass museum easel frame
    const testGrp = new THREE.Group();
    testGrp.name = 'nanobanana-pom-test-panel';
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(0.95, 0.95), nbMat);
    plane.position.set(0, 1.52, 0.025);
    plane.castShadow = true;
    plane.receiveShadow = true;
    testGrp.add(plane);
    const frame = new THREE.Mesh(new THREE.BoxGeometry(1.01, 1.01, 0.04), mats.brushedBrass);
    frame.position.set(0, 1.52, 0);
    testGrp.add(frame);
    testGrp.position.set(0, 0, depth * 0.5 - SOUTH_MEZZ_D - 1.35);
    root.add(testGrp);
  }

  // Walkable floor elevation function for ground floor, floating West stairs & L-shaped Mezzanine deck!
  function getFloorY(x, z, currentFloorY = 0) {
    const onSouthMezz = z >= southEdgeZ - 0.06;
    const onEastMezz = x >= eastEdgeX - 0.06 && z >= eastNorthZ - 0.06 && z <= southEdgeZ + 0.15;
    const inStairX = x >= stairX0 - 0.12 && x <= stairX1 + 0.12;
    const inStairZ = z >= stairStartZ - 0.20 && z <= southEdgeZ + 0.25;

    if (inStairX && inStairZ) {
      const t = Math.max(0, Math.min(1, (z - stairStartZ) / STAIR_RUN));
      return t * MEZZ_Y;
    }
    if (currentFloorY > 1.8 && (onSouthMezz || onEastMezz)) {
      return MEZZ_Y;
    }
    return 0;
  }

  const bounds = {
    minX: -width * 0.5 + 0.42,
    maxX: width * 0.5 - 0.42,
    minY: 0.28,
    maxY: CEILING_H - 0.45,
    minZ: -depth * 0.5 + 0.42,
    maxZ: depth * 0.5 - 0.42,
  };

  const readyPromise = Promise.all(modelPromises);

  return {
    root,
    width,
    depth,
    bounds,
    colliders,
    getFloorY,
    entranceSpawn,
    mezzanineSpawn,
    mezzanineDetailPose,
    overviewCam,
    interactables,
    doorPortalMesh,
    lecternHitMeshes,
    scaleGroup,
    keyLight,
    readyPromise,
    applyPriceVisibility(isVisibleFn) {
      let visibleCount = 0;
      let plinthMatrixDirty = false;
      for (let idx = 0; idx < interactables.length; idx++) {
        const entry = interactables[idx];
        const vis = Boolean(isVisibleFn(entry.product, entry));
        if (vis) visibleCount++;
        const prevHidden = Boolean(entry.priceHidden);
        entry.priceHidden = !vis;
        if (entry.plinthGroup) entry.plinthGroup.visible = vis;
        if (entry.collider) entry.collider.disabled = !vis;
        if (!entry.isWallMounted && entry.plinthIndex >= 0 && prevHidden === vis) {
          const saved = plinthSavedMatrices[entry.plinthIndex];
          for (let b = 0; b < plinthInstBatches.length; b++) {
            const im = plinthInstBatches[b];
            if (im && saved?.[b]) {
              im.setMatrixAt(entry.plinthIndex, vis ? saved[b] : hiddenInstMatrix);
            }
          }
          plinthMatrixDirty = true;
        }
      }
      if (plinthMatrixDirty) {
        for (const im of plinthInstBatches) {
          if (im) im.instanceMatrix.needsUpdate = true;
        }
      }
      return { visibleCount, totalCount: interactables.length };
    },
    dispose() {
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
      if (keyLight.shadow?.map) {
        keyLight.shadow.map.dispose();
        keyLight.shadow.map = null;
      }
      for (const tex of ownedTextures) tex.dispose();
      for (const mat of ownedMaterials) mat.dispose();
      labelMatCache.clear();
    },
  };
}
