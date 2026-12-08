/**
 * True-Scale 3D Museum Gallery Architecture & Curated Room Builder (1 unit = 1 meter)
 *
 * Builds the luxury black, white & gold Frank Meisler gallery room:
 * - Reflective obsidian floor with custom GLSL blurred reflections
 * - Museum-white plaster walls, obsidian baseboards, inlaid brushed-gold dado & cornice rails
 * - Coffered ceiling with matte-black museum spotlight track & aimed light fixtures
 * - True-scale 2.20 m double doorway + 1.72 m human visitor silhouette for immediate scale reading
 * - Curated obsidian & gold museum plinths with warm spotlight pools, volumetric cones & nameplates
 * - Eye-level wall mounts for wall panels & prints
 */

import * as THREE from 'three';
import {
  MAX_FLOOR_SPOTS,
  createGalleryFloorMaterial,
  createSpotlightPoolMaterial,
  createLightConeMaterial,
  createGoldDustSystem,
} from './shaders.js?v=20261208-13';
import { formatPrice, formatDims } from './catalog.js?v=20261208-13';

const CEILING_H = 4.20;
const DOOR_W = 1.60;
const DOOR_H = 2.20;
const VISITOR_H = 1.72;

// Shared architectural materials (created once, reused across rooms)
let ARCH_MATS = null;
function getArchMaterials() {
  if (ARCH_MATS) return ARCH_MATS;

  ARCH_MATS = {
    wall: new THREE.MeshStandardMaterial({
      color: 0xf1eee8,
      metalness: 0.02,
      roughness: 0.86,
      envMapIntensity: 0.35,
    }),
    wallAccent: new THREE.MeshStandardMaterial({
      color: 0xe6e1d7,
      metalness: 0.03,
      roughness: 0.82,
      envMapIntensity: 0.38,
    }),
    ceiling: new THREE.MeshStandardMaterial({
      color: 0x161619,
      metalness: 0.08,
      roughness: 0.78,
      envMapIntensity: 0.4,
    }),
    obsidian: new THREE.MeshStandardMaterial({
      color: 0x111114,
      metalness: 0.16,
      roughness: 0.34,
      envMapIntensity: 0.9,
    }),
    plinthBody: new THREE.MeshStandardMaterial({
      color: 0x121215,
      metalness: 0.14,
      roughness: 0.38,
      envMapIntensity: 0.85,
    }),
    plinthTop: new THREE.MeshStandardMaterial({
      color: 0x18181c,
      metalness: 0.22,
      roughness: 0.22,
      envMapIntensity: 1.1,
    }),
    goldTrim: new THREE.MeshStandardMaterial({
      color: 0xc5a664,
      metalness: 0.92,
      roughness: 0.24,
      envMapIntensity: 1.45,
    }),
    doorPanel: new THREE.MeshStandardMaterial({
      color: 0x19181b,
      metalness: 0.2,
      roughness: 0.42,
      envMapIntensity: 0.85,
    }),
    trackBlack: new THREE.MeshStandardMaterial({
      color: 0x0c0c0e,
      metalness: 0.45,
      roughness: 0.42,
    }),
    bulbGlow: new THREE.MeshBasicMaterial({
      color: 0xfff0cc,
    }),
    visitor: new THREE.MeshStandardMaterial({
      color: 0x262422,
      metalness: 0.42,
      roughness: 0.48,
      envMapIntensity: 0.95,
    }),
    contactShadow: createContactShadowMat(),
    plinthPool: createSpotlightPoolMaterial(0xffe7b8, 0.34),
    lightCone: createLightConeMaterial(0xf5d79b, 0.052),
  };
  return ARCH_MATS;
}

function createContactShadowMat() {
  const size = 128;
  const c = document.createElement('canvas');
  c.width = size;
  c.height = size;
  const ctx = c.getContext('2d');
  const r = size / 2;
  const g = ctx.createRadialGradient(r, r, 0, r, r, r);
  g.addColorStop(0.0, 'rgba(0, 0, 0, 0.65)');
  g.addColorStop(0.5, 'rgba(0, 0, 0, 0.30)');
  g.addColorStop(1.0, 'rgba(0, 0, 0, 0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return new THREE.MeshBasicMaterial({
    map: tex,
    transparent: true,
    depthWrite: false,
  });
}

/** Render a crisp luxury black-and-gold museum frieze plaque texture. */
function makeWallSignTexture(title, subtitle) {
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');

  ctx.fillStyle = '#111114';
  ctx.fillRect(0, 0, 1024, 256);

  // Double hairline gold frame
  ctx.strokeStyle = '#c5a664';
  ctx.lineWidth = 4;
  ctx.strokeRect(14, 14, 996, 228);
  ctx.strokeStyle = 'rgba(197, 166, 100, 0.42)';
  ctx.lineWidth = 1.5;
  ctx.strokeRect(24, 24, 976, 208);

  // Title
  ctx.fillStyle = '#ffffff';
  ctx.font = '400 72px Oranienbaum, Georgia, serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(title.toUpperCase().split('').join(' '), 512, 106);

  // Subtle gold divider
  ctx.fillStyle = '#ae8a3c';
  ctx.fillRect(422, 152, 180, 2);

  // Subtitle
  ctx.fillStyle = '#c5a664';
  ctx.font = '300 24px Lato, sans-serif';
  ctx.fillText((subtitle || 'FRANK MEISLER GALLERY').toUpperCase(), 512, 192);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

/** Render a small museum plinth label plaque (title + price + dimensions). */
function makePlinthLabelTexture(product) {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 160;
  const ctx = canvas.getContext('2d');

  ctx.fillStyle = '#111114';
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
  return tex;
}

/**
 * Build a refined 1.72 m tall human gallery visitor silhouette for unmistakable true-scale reading.
 */
function buildHumanScaleSilhouette(mats) {
  const grp = new THREE.Group();
  grp.name = 'scale-human-silhouette';

  // Sculpted museum visitor figure (exact height = 1.72 m from y=0 to crown of head)
  const mat = mats.visitor;

  // Floor reference brass ring (diameter 0.64 m)
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.30, 0.32, 36), mats.goldTrim);
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.003;
  grp.add(ring);

  // Legs (natural gallery viewing stance)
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

  // Pelvis & tailored gallery coat / torso
  const coat = new THREE.Mesh(new THREE.CylinderGeometry(0.145, 0.195, 0.56, 16), mat);
  coat.scale.set(1.15, 1, 0.68);
  coat.position.set(0, 1.04, 0);
  coat.castShadow = true;
  grp.add(coat);

  // Shoulders & upper chest
  const shoulders = new THREE.Mesh(new THREE.CapsuleGeometry(0.095, 0.25, 6, 12), mat);
  shoulders.rotation.z = Math.PI / 2;
  shoulders.scale.set(1, 1, 0.66);
  shoulders.position.set(0, 1.35, 0);
  shoulders.castShadow = true;
  grp.add(shoulders);

  // Relaxed arms (one slightly folded behind back like a museum visitor admiring sculpture)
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

  // Neck & head (top of head reaches exact y = 1.72 m)
  const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.046, 0.054, 0.09, 12), mat);
  neck.position.set(0, 1.46, 0);
  grp.add(neck);

  const head = new THREE.Mesh(new THREE.SphereGeometry(0.102, 16, 14), mat);
  head.scale.set(0.88, 1.12, 0.96);
  head.position.set(0, 1.605, 0.008);
  head.castShadow = true;
  grp.add(head);

  // Subtle floating 1.72 m height tick bar beside figure
  const tickMat = mats.goldTrim;
  const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.0025, 0.0025, VISITOR_H, 6), tickMat);
  rod.position.set(0.36, VISITOR_H * 0.5, 0);
  grp.add(rod);
  for (const ty of [0.005, 1.0, VISITOR_H]) {
    const tick = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.004, 0.004), tickMat);
    tick.position.set(0.36, ty, 0);
    grp.add(tick);
  }

  return grp;
}

/**
 * Build a true-scale 2.20 m × 1.60 m luxury double gallery doorway with brushed-gold frame & handles.
 */
function buildGalleryDoorway(mats, roomTitle, roomSubtitle) {
  const grp = new THREE.Group();
  grp.name = 'scale-gallery-doorway';

  const frameT = 0.11;
  const frameD = 0.18;

  // Outer obsidian-bronze jambs & lintel
  const leftJamb = new THREE.Mesh(new THREE.BoxGeometry(frameT, DOOR_H + frameT, frameD), mats.obsidian);
  leftJamb.position.set(-DOOR_W * 0.5 - frameT * 0.5, (DOOR_H + frameT) * 0.5, 0);
  const rightJamb = new THREE.Mesh(new THREE.BoxGeometry(frameT, DOOR_H + frameT, frameD), mats.obsidian);
  rightJamb.position.set(DOOR_W * 0.5 + frameT * 0.5, (DOOR_H + frameT) * 0.5, 0);
  const lintel = new THREE.Mesh(new THREE.BoxGeometry(DOOR_W + frameT * 2, frameT, frameD), mats.obsidian);
  lintel.position.set(0, DOOR_H + frameT * 0.5, 0);
  grp.add(leftJamb, rightJamb, lintel);

  // Inner brushed-gold architectural reveal trim
  const goldStripL = new THREE.Mesh(new THREE.BoxGeometry(0.014, DOOR_H, frameD + 0.01), mats.goldTrim);
  goldStripL.position.set(-DOOR_W * 0.5, DOOR_H * 0.5, 0);
  const goldStripR = new THREE.Mesh(new THREE.BoxGeometry(0.014, DOOR_H, frameD + 0.01), mats.goldTrim);
  goldStripR.position.set(DOOR_W * 0.5, DOOR_H * 0.5, 0);
  const goldStripT = new THREE.Mesh(new THREE.BoxGeometry(DOOR_W + 0.028, 0.016, frameD + 0.01), mats.goldTrim);
  goldStripT.position.set(0, DOOR_H, 0);
  const threshold = new THREE.Mesh(new THREE.BoxGeometry(DOOR_W + 0.16, 0.008, frameD + 0.06), mats.goldTrim);
  threshold.position.set(0, 0.004, 0);
  grp.add(goldStripL, goldStripR, goldStripT, threshold);

  // Double dark lacquer gallery doors
  const leafW = DOOR_W * 0.492;
  for (const dir of [-1, 1]) {
    const leaf = new THREE.Mesh(new THREE.BoxGeometry(leafW, DOOR_H - 0.01, 0.06), mats.doorPanel);
    leaf.position.set(dir * (leafW * 0.5 + 0.004), DOOR_H * 0.5, 0);
    leaf.receiveShadow = true;
    grp.add(leaf);

    // Recessed gold inlay rectangle on each door leaf
    const inlay = new THREE.Mesh(new THREE.BoxGeometry(leafW * 0.72, DOOR_H * 0.78, 0.064), mats.goldTrim);
    inlay.position.set(dir * (leafW * 0.5 + 0.004), DOOR_H * 0.5, 0);
    grp.add(inlay);
    const innerPanel = new THREE.Mesh(new THREE.BoxGeometry(leafW * 0.69, DOOR_H * 0.755, 0.067), mats.doorPanel);
    innerPanel.position.set(dir * (leafW * 0.5 + 0.004), DOOR_H * 0.5, 0);
    grp.add(innerPanel);

    // Vertical brushed-gold pull handles at exact ergonomic height (1.00 m center)
    const handleBar = new THREE.Mesh(new THREE.CylinderGeometry(0.010, 0.010, 0.42, 12), mats.goldTrim);
    handleBar.position.set(dir * 0.085, 1.00, 0.068);
    grp.add(handleBar);
    for (const dy of [-0.15, 0.15]) {
      const standoff = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.007, 0.04, 8), mats.goldTrim);
      standoff.rotation.x = Math.PI / 2;
      standoff.position.set(dir * 0.085, 1.00 + dy, 0.048);
      grp.add(standoff);
    }
  }

  // Room title gallery frieze plaque above the doorway
  const signTex = makeWallSignTexture(roomTitle, roomSubtitle);
  const signMat = new THREE.MeshStandardMaterial({
    map: signTex,
    roughness: 0.42,
    metalness: 0.25,
  });
  const sign = new THREE.Mesh(new THREE.BoxGeometry(1.76, 0.44, 0.03), signMat);
  sign.position.set(0, DOOR_H + 0.48, 0.07);
  grp.add(sign);

  return grp;
}

/**
 * Compute curated gallery layout for any number of plinth & wall products.
 * Returns { width, depth, plinthPlacements, wallPlacements, overviewCam }.
 */
function computeRoomLayout(products) {
  const wallProducts = products.filter((p) => p._isWall);
  const plinthProducts = products.filter((p) => !p._isWall);

  // Separate hero large sculptures for prime display and keep mega-rooms comfortable to browse
  const nPlinth = plinthProducts.length;
  const maxCols = nPlinth > 90 ? 11 : nPlinth > 45 ? 9 : 7;
  const cols = Math.max(2, Math.min(maxCols, Math.ceil(Math.sqrt(nPlinth * 1.4))));
  const rows = Math.max(1, Math.ceil(nPlinth / cols));

  // Generous museum aisle spacing tailored to room density
  const spacingX = nPlinth <= 28 ? 1.95 : nPlinth <= 60 ? 1.58 : 1.38;
  const spacingZ = nPlinth <= 28 ? 2.05 : nPlinth <= 60 ? 1.65 : 1.46;

  const minWidthForWalls = Math.max(11.6, wallProducts.length * 1.65 + 3.4);
  const roomW = Math.max(minWidthForWalls, cols * spacingX + 3.8);
  const roomD = Math.max(10.8, rows * spacingZ + 4.8);

  const plinthPlacements = [];
  const startZ = -roomD * 0.5 + 2.35;

  for (let i = 0; i < nPlinth; i++) {
    const p = plinthProducts[i];
    const row = Math.floor(i / cols);
    const col = i % cols;
    const itemsInRow = row === rows - 1 ? nPlinth - row * cols : cols;
    const rowSpan = (itemsInRow - 1) * spacingX;
    const x = -rowSpan * 0.5 + col * spacingX;
    const z = startZ + row * spacingZ;

    // Face pieces smoothly toward the center aisle / south visitor entrance
    const yaw = row === 0 ? 0 : Math.atan2(-x * 0.25, 4.0);
    const hM = (p.dimensions_cm?.height || 18) / 100;
    const wM = (p.dimensions_cm?.width || 14) / 100;
    const lM = (p.dimensions_cm?.length || 12) / 100;
    const maxFoot = Math.max(wM, lM);

    // True museum plinth proportions: larger sculptures sit slightly lower for eye-level viewing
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

  // Wall placements distributed cleanly along North (back), West, and East gallery walls
  const wallPlacements = [];
  const walls = [
    { name: 'north', len: roomW - 2.4, pos: (t) => [t, 1.56, -roomD * 0.5 + 0.04], yaw: 0 },
    { name: 'west', len: roomD - 3.6, pos: (t) => [-roomW * 0.5 + 0.04, 1.56, t], yaw: Math.PI / 2 },
    { name: 'east', len: roomD - 3.6, pos: (t) => [roomW * 0.5 - 0.04, 1.56, t], yaw: -Math.PI / 2 },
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
      const span = Math.min(wall.len - 1.2, (take - 1) * 2.1);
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
      pos: new THREE.Vector3(0, 1.64, roomD * 0.5 - 1.05),
      target: new THREE.Vector3(0, 1.32, -roomD * 0.25),
    },
    overviewCam: {
      pos: new THREE.Vector3(0, 1.64, roomD * 0.5 - 1.05),
      target: new THREE.Vector3(0, 1.32, -roomD * 0.25),
    },
  };
}

/**
 * Build a complete interactive Three.js gallery room for a given category room & product list.
 */
export function buildGalleryRoom({ roomMeta, nextRoomMeta, products, buildModelFn }) {
  const mats = getArchMaterials();
  const layout = computeRoomLayout(products);
  const { width, depth, plinthPlacements, wallPlacements, entranceSpawn, overviewCam } = layout;

  const root = new THREE.Group();
  root.name = `room-${roomMeta.id}`;

  const floorMat = createGalleryFloorMaterial(width, depth);
  const interactables = [];
  const colliders = []; // solid AABBs { minX, maxX, minZ, maxZ, label } for first-person collision
  const spotlightPoolCoords = [];
  const ownedTextures = [];
  const ownedMaterials = [floorMat];
  const modelPromises = [];
  const isMegaRoom = plinthPlacements.length > 60;

  // 1. Reflective Dark Obsidian Floor (Custom GLSL)
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(width, depth), floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  floor.name = 'gallery-floor';
  root.add(floor);

  // 2. Museum-White Gallery Walls + Obsidian Baseboards + Brushed Gold Architectural Trim
  const addWall = (w, pos, rotY, hasPilasters = true) => {
    const wg = new THREE.Group();
    wg.position.set(pos[0], 0, pos[2]);
    wg.rotation.y = rotY;

    const wallMesh = new THREE.Mesh(new THREE.PlaneGeometry(w, CEILING_H), mats.wall);
    wallMesh.position.y = CEILING_H * 0.5;
    wallMesh.receiveShadow = true;
    wg.add(wallMesh);

    // Matte-obsidian architectural baseboard (0.18 m high)
    const base = new THREE.Mesh(new THREE.BoxGeometry(w, 0.18, 0.04), mats.obsidian);
    base.position.set(0, 0.09, 0.02);
    wg.add(base);

    // Thin brushed-gold dado hairline above baseboard & at museum frieze height
    const goldBase = new THREE.Mesh(new THREE.BoxGeometry(w, 0.014, 0.044), mats.goldTrim);
    goldBase.position.set(0, 0.188, 0.022);
    wg.add(goldBase);

    const goldCornice = new THREE.Mesh(new THREE.BoxGeometry(w, 0.024, 0.055), mats.goldTrim);
    goldCornice.position.set(0, CEILING_H - 0.36, 0.028);
    wg.add(goldCornice);

    // Dark upper shadow frieze band between gold cornice and ceiling
    const frieze = new THREE.Mesh(new THREE.BoxGeometry(w, 0.34, 0.03), mats.obsidian);
    frieze.position.set(0, CEILING_H - 0.17, 0.015);
    wg.add(frieze);

    // Subtle gallery pilasters framing symmetrical bays (never splitting center x=0 frieze!)
    if (hasPilasters) {
      let bays = Math.max(3, Math.round(w / 3.8));
      if (bays % 2 === 0) bays += 1; // odd bays keep center bay wide open for frieze & feature art
      for (let i = 1; i < bays; i++) {
        const px = -w * 0.5 + (i / bays) * w;
        const pil = new THREE.Mesh(new THREE.BoxGeometry(0.16, CEILING_H - 0.36, 0.055), mats.wallAccent);
        pil.position.set(px, (CEILING_H - 0.36) * 0.5, 0.025);
        wg.add(pil);
      }
    }

    root.add(wg);
  };

  addWall(width, [0, 0, -depth * 0.5], 0, true);           // North (feature wall)
  addWall(width, [0, 0, depth * 0.5], Math.PI, false);     // South (entrance wall with doorway)
  addWall(depth, [-width * 0.5, 0, 0], Math.PI / 2, true); // West wall
  addWall(depth, [width * 0.5, 0, 0], -Math.PI / 2, true); // East wall

  // Feature wall gallery title frieze on North wall (proud of wall plane, zero Z-fighting)
  const northSignTex = makeWallSignTexture(roomMeta.label, roomMeta.subtitle);
  const northSignMat = new THREE.MeshStandardMaterial({ map: northSignTex, roughness: 0.4, metalness: 0.28 });
  ownedTextures.push(northSignTex);
  ownedMaterials.push(northSignMat);
  const northSign = new THREE.Mesh(new THREE.BoxGeometry(2.35, 0.58, 0.042), northSignMat);
  northSign.position.set(0, 3.16, -depth * 0.5 + 0.055);
  root.add(northSign);

  // 3. Coffered Dark Museum Ceiling + Linear Track-Light Rails
  const ceiling = new THREE.Mesh(new THREE.PlaneGeometry(width, depth), mats.ceiling);
  ceiling.rotation.x = Math.PI / 2;
  ceiling.position.y = CEILING_H;
  root.add(ceiling);

  // Recessed central ceiling coffer gold accent frame
  const cofW = width - 1.8;
  const cofD = depth - 1.8;
  const railBar1 = new THREE.Mesh(new THREE.BoxGeometry(cofW, 0.04, 0.06), mats.trackBlack);
  railBar1.position.set(0, CEILING_H - 0.08, -cofD * 0.32);
  const railBar2 = new THREE.Mesh(new THREE.BoxGeometry(cofW, 0.04, 0.06), mats.trackBlack);
  railBar2.position.set(0, CEILING_H - 0.08, cofD * 0.32);
  const railBar3 = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.04, cofD), mats.trackBlack);
  railBar3.position.set(-cofW * 0.34, CEILING_H - 0.08, 0);
  const railBar4 = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.04, cofD), mats.trackBlack);
  railBar4.position.set(cofW * 0.34, CEILING_H - 0.08, 0);
  root.add(railBar1, railBar2, railBar3, railBar4);

  // 4. True-Scale Scale Reference Group: 2.20 m Gallery Doorway + 1.72 m Human Silhouette
  const scaleGroup = new THREE.Group();
  scaleGroup.name = 'scale-reference-group';

  // Doorway mounted on the East-North-adjacent or South-West entrance wall where it's clearly visible!
  // Let's put the main entrance doorway on the South wall AND a matching adjoining-room doorway
  // on the East wall near the front so it's immediately visible in the default overview shot!
  const nextLabel = nextRoomMeta ? nextRoomMeta.label : roomMeta.wingLabel;
  const sideDoor = buildGalleryDoorway(mats, nextLabel, nextRoomMeta ? 'CLICK TO ENTER NEXT ROOM · 2.20 M' : 'ADJOINING GALLERY · 2.20 M');
  sideDoor.position.set(width * 0.5 - 0.05, 0, -depth * 0.5 + 1.65);
  sideDoor.rotation.y = -Math.PI / 2;
  scaleGroup.add(sideDoor);

  // Invisible click hitbox on the adjoining-room doorway to walk between rooms!
  let doorPortalMesh = null;
  if (nextRoomMeta) {
    doorPortalMesh = new THREE.Mesh(
      new THREE.BoxGeometry(DOOR_W + 0.2, DOOR_H + 0.2, 0.35),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    doorPortalMesh.position.set(width * 0.5 - 0.12, DOOR_H * 0.5, -depth * 0.5 + 1.65);
    doorPortalMesh.rotation.y = -Math.PI / 2;
    doorPortalMesh.userData.doorTargetRoom = nextRoomMeta;
    root.add(doorPortalMesh);
  }

  const entranceDoor = buildGalleryDoorway(mats, roomMeta.label, roomMeta.subtitle);
  entranceDoor.position.set(0, 0, depth * 0.5 - 0.05);
  entranceDoor.rotation.y = Math.PI;
  scaleGroup.add(entranceDoor);

  // 1.72 m Human visitor standing near the right-front gallery aisle admiring the masterpieces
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
    label: 'visitor',
  });

  root.add(scaleGroup);

  // 5. Place Every Plinth-Mounted Sculpture at True Scale
  // Shared geometries across all plinths (instanced/reused for blazing speed even in 150-piece rooms!)
  const unitBoxGeo = new THREE.BoxGeometry(1, 1, 1);
  const unitPlaneGeo = new THREE.PlaneGeometry(1, 1);
  const invisibleHitMat = new THREE.MeshBasicMaterial({ visible: false });
  ownedMaterials.push(invisibleHitMat);
  const fixtureBodyGeo = new THREE.CylinderGeometry(0.042, 0.052, 0.16, 12);
  const fixtureLensGeo = new THREE.CircleGeometry(0.040, 12);
  const coneGeo = new THREE.CylinderGeometry(0.06, 0.56, 2.75, 18, 1, true);

  for (let i = 0; i < plinthPlacements.length; i++) {
    const pl = plinthPlacements[i];
    const { product, x, z, yaw, plinthH, plinthW, isHero } = pl;

    const plinthGroup = new THREE.Group();
    plinthGroup.position.set(x, 0, z);
    plinthGroup.rotation.y = yaw;

    // Recessed obsidian kick-base shadow plinth
    const kick = new THREE.Mesh(unitBoxGeo, mats.obsidian);
    kick.scale.set(plinthW - 0.04, 0.06, plinthW - 0.04);
    kick.position.y = 0.03;
    plinthGroup.add(kick);

    // Main matte-obsidian museum pedestal shaft
    const shaft = new THREE.Mesh(unitBoxGeo, mats.plinthBody);
    shaft.scale.set(plinthW, plinthH - 0.08, plinthW);
    shaft.position.y = 0.06 + (plinthH - 0.08) * 0.5;
    shaft.castShadow = !isMegaRoom || i % 2 === 0;
    shaft.receiveShadow = true;
    plinthGroup.add(shaft);

    // Thin inlaid brushed-gold collar reveal just below the top cap
    const goldCollar = new THREE.Mesh(unitBoxGeo, mats.goldTrim);
    goldCollar.scale.set(plinthW + 0.008, 0.014, plinthW + 0.008);
    goldCollar.position.y = plinthH - 0.022;
    plinthGroup.add(goldCollar);

    // Polished obsidian plinth tabletop
    const cap = new THREE.Mesh(unitBoxGeo, mats.plinthTop);
    cap.scale.set(plinthW + 0.004, 0.016, plinthW + 0.004);
    cap.position.y = plinthH - 0.008;
    cap.receiveShadow = true;
    plinthGroup.add(cap);

    // Warm GLSL spotlight pool decal on plinth top
    const poolMesh = new THREE.Mesh(unitPlaneGeo, mats.plinthPool);
    poolMesh.scale.set(plinthW * 0.94, plinthW * 0.94, 1);
    poolMesh.rotation.x = -Math.PI / 2;
    poolMesh.position.y = plinthH + 0.0012;
    plinthGroup.add(poolMesh);

    // Museum plaque angled on front upper edge of the plinth
    const labelTex = makePlinthLabelTexture(product);
    const labelMat = new THREE.MeshStandardMaterial({ map: labelTex, roughness: 0.36, metalness: 0.22 });
    ownedTextures.push(labelTex);
    ownedMaterials.push(labelMat);
    const labelMesh = new THREE.Mesh(unitPlaneGeo, labelMat);
    labelMesh.scale.set(Math.min(plinthW * 0.72, 0.25), 0.078, 1);
    labelMesh.position.set(0, plinthH - 0.10, plinthW * 0.5 + 0.006);
    labelMesh.rotation.x = -0.14;
    plinthGroup.add(labelMesh);

    // Build true-scale sculpture (real Blender .glb for verified rooms) resting flush at y = plinthH
    const sculpture = buildModelFn(product);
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

    // Soft radial contact shadow decal beneath sculpture footprint
    const footW = Math.max((product.dimensions_cm?.width || 12) / 100, 0.08);
    const footL = Math.max((product.dimensions_cm?.length || 10) / 100, 0.08);
    const cShadow = new THREE.Mesh(unitPlaneGeo, mats.contactShadow);
    cShadow.scale.set(Math.min(plinthW * 0.9, footW * 1.45), Math.min(plinthW * 0.9, footL * 1.45), 1);
    cShadow.rotation.x = -Math.PI / 2;
    cShadow.position.y = plinthH + 0.0018;
    plinthGroup.add(cShadow);

    // Invisible generous click/hover hitbox covering sculpture + upper plinth cap
    const hM = Math.max((product.dimensions_cm?.height || 15) / 100, 0.14);
    const hitW = Math.max(plinthW * 0.92, footW * 1.25);
    const hitD = Math.max(plinthW * 0.92, footL * 1.25);
    const hitH = Math.max(hM + 0.10, 0.26);
    const hitMesh = new THREE.Mesh(unitBoxGeo, invisibleHitMat);
    hitMesh.scale.set(hitW, hitH, hitD);
    hitMesh.position.y = plinthH + hitH * 0.5 - 0.04;
    plinthGroup.add(hitMesh);

    // Overhead museum track spotlight fixture + volumetric light cone on hero pieces
    if ((!isMegaRoom && (isHero || plinthPlacements.length <= 28)) || (isMegaRoom && i % 4 === 0)) {
      const fix = new THREE.Group();
      fix.position.set(x, CEILING_H - 0.16, z);
      const can = new THREE.Mesh(fixtureBodyGeo, mats.trackBlack);
      fix.add(can);
      const lens = new THREE.Mesh(fixtureLensGeo, mats.bulbGlow);
      lens.rotation.x = Math.PI / 2;
      lens.position.y = -0.081;
      fix.add(lens);
      root.add(fix);

      if (isHero && spotlightPoolCoords.length < 14) {
        const cone = new THREE.Mesh(coneGeo, mats.lightCone);
        cone.position.set(x, CEILING_H - 1.56, z);
        root.add(cone);
      }
    }

    if (spotlightPoolCoords.length < MAX_FLOOR_SPOTS && (!isMegaRoom || i % Math.ceil(plinthPlacements.length / MAX_FLOOR_SPOTS) === 0)) {
      spotlightPoolCoords.push(new THREE.Vector4(x, z, isHero ? 1.05 : 0.78, isHero ? 1.15 : 0.72));
    }

    root.add(plinthGroup);

    // Solid AABB collider matching the plinth footprint so the visitor cannot walk through exhibits
    const halfP = plinthW * 0.5 + 0.03;
    colliders.push({
      minX: x - halfP,
      maxX: x + halfP,
      minZ: z - halfP,
      maxZ: z + halfP,
      label: product.name,
      productId: product.id,
    });

    // Ideal first-person walk-up viewing pose (clean stand-off outside plinth collider)
    const viewDist = Math.max(plinthW * 0.5 + 0.56, Math.min(1.58, Math.max(hM, footW) * 2.35 + 0.38));
    const fwd = new THREE.Vector3(Math.sin(yaw), 0, Math.cos(yaw));
    const right = new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw));
    const focusTarget = new THREE.Vector3(x, plinthH + hM * 0.48, z);
    const focusPos = new THREE.Vector3(x, Math.min(1.64, Math.max(1.26, plinthH + hM * 0.62 + 0.18)), z)
      .addScaledVector(fwd, viewDist)
      .addScaledVector(right, viewDist * 0.14);

    const entry = {
      hitMesh,
      product,
      sculpture,
      plinthGroup,
      revolveTarget: sculpture.userData?.revolveTarget || null,
      focusPos,
      focusTarget,
      goldCollar,
    };
    hitMesh.userData.interactable = entry;
    interactables.push(entry);
  }

  // 6. Place Wall-Mounted Sculptures / Prints at Eye Level (1.56 m)
  for (const wp of wallPlacements) {
    const { product, x, y, z, yaw } = wp;
    const hM = Math.max((product.dimensions_cm?.height || 35) / 100, 0.12);
    const wM = Math.max((product.dimensions_cm?.width || 35) / 100, 0.12);
    const lM = Math.max((product.dimensions_cm?.length || 4) / 100, 0.02);

    const mountGroup = new THREE.Group();
    mountGroup.position.set(x, y, z);
    mountGroup.rotation.y = yaw;

    // Build sculpture centered vertically on wall eye level
    const sculpture = buildModelFn(product);
    sculpture.position.set(0, -hM * 0.5, lM * 0.5 + 0.01);
    if (sculpture.userData?.readyPromise) {
      modelPromises.push(sculpture.userData.readyPromise);
    }
    mountGroup.add(sculpture);

    // Brass picture light bar above wall work
    const picBar = new THREE.Mesh(new THREE.CylinderGeometry(0.010, 0.010, Math.min(wM * 0.72, 0.42), 10), mats.goldTrim);
    picBar.rotation.z = Math.PI / 2;
    picBar.position.set(0, hM * 0.5 + 0.14, 0.16);
    mountGroup.add(picBar);
    const picArm = new THREE.Mesh(new THREE.BoxGeometry(0.016, 0.016, 0.16), mats.goldTrim);
    picArm.position.set(0, hM * 0.5 + 0.14, 0.08);
    mountGroup.add(picArm);

    // Wall museum label plaque below right of artwork
    const labelTex = makePlinthLabelTexture(product);
    const labelMat = new THREE.MeshStandardMaterial({ map: labelTex, roughness: 0.36, metalness: 0.22 });
    ownedTextures.push(labelTex);
    ownedMaterials.push(labelMat);
    const labelMesh = new THREE.Mesh(unitPlaneGeo, labelMat);
    labelMesh.scale.set(0.24, 0.075, 1);
    labelMesh.position.set(0, -hM * 0.5 - 0.14, 0.015);
    mountGroup.add(labelMesh);

    const hitMesh = new THREE.Mesh(unitBoxGeo, invisibleHitMat);
    hitMesh.scale.set(Math.max(wM + 0.12, 0.30), Math.max(hM + 0.16, 0.30), Math.max(lM + 0.12, 0.14));
    hitMesh.position.set(0, 0, lM * 0.5 + 0.02);
    mountGroup.add(hitMesh);

    root.add(mountGroup);

    // Floor reflection pool in front of illuminated wall art
    const normal = new THREE.Vector3(Math.sin(yaw), 0, Math.cos(yaw));
    if (spotlightPoolCoords.length < MAX_FLOOR_SPOTS) {
      spotlightPoolCoords.push(new THREE.Vector4(x + normal.x * 0.55, z + normal.z * 0.55, 1.15, 0.95));
    }

    const viewDist = Math.max(0.72, Math.max(wM, hM) * 1.65 + 0.28);
    const focusTarget = new THREE.Vector3(x, y, z).addScaledVector(normal, lM * 0.5);
    const focusPos = focusTarget.clone().addScaledVector(normal, viewDist).add(new THREE.Vector3(0, 0.04, 0));

    const entry = {
      hitMesh,
      product,
      sculpture,
      plinthGroup: mountGroup,
      revolveTarget: null,
      focusPos,
      focusTarget,
      goldCollar: picBar,
    };
    hitMesh.userData.interactable = entry;
    interactables.push(entry);
  }

  // Upload spotlight reflection pools to the custom GLSL obsidian floor shader
  floorMat.uniforms.uSpotCount.value = spotlightPoolCoords.length;
  for (let i = 0; i < spotlightPoolCoords.length; i++) {
    floorMat.uniforms.uSpots.value[i].copy(spotlightPoolCoords[i]);
  }

  // 7. Warm Museum Lighting Rig (Hemisphere + Shadow-Casting Key + Warm Gallery Spots)
  const hemi = new THREE.HemisphereLight(0xfff5e4, 0x26201a, 0.72);
  root.add(hemi);

  const keyLight = new THREE.DirectionalLight(0xfff0d4, 1.45);
  keyLight.position.set(width * 0.22, CEILING_H + 1.8, depth * 0.26);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  const shSpan = Math.max(width, depth) * 0.62;
  keyLight.shadow.camera.left = -shSpan;
  keyLight.shadow.camera.right = shSpan;
  keyLight.shadow.camera.top = shSpan;
  keyLight.shadow.camera.bottom = -shSpan;
  keyLight.shadow.camera.near = 0.5;
  keyLight.shadow.camera.far = 20;
  keyLight.shadow.bias = -0.0005;
  keyLight.shadow.normalBias = 0.02;
  root.add(keyLight);

  // Warm museum gallery fill & rim point lights (no shadow overhead, gorgeous metal glints)
  const lightPositions = [
    [-width * 0.26, CEILING_H - 0.55, -depth * 0.22, 0xffdfb0, 12.0],
    [width * 0.26, CEILING_H - 0.55, -depth * 0.22, 0xffe4bc, 12.0],
    [-width * 0.24, CEILING_H - 0.55, depth * 0.22, 0xf8e3c4, 10.5],
    [width * 0.24, CEILING_H - 0.55, depth * 0.22, 0xffe0b2, 10.5],
    [0, CEILING_H - 0.45, 0, 0xfff3de, 11.0],
  ];
  for (const [lx, ly, lz, hex, intensity] of lightPositions) {
    const pt = new THREE.PointLight(hex, intensity, Math.max(width, depth) * 1.4, 1.65);
    pt.position.set(lx, ly, lz);
    root.add(pt);
  }

  // 8. Faint Floating Gold Shimmer in the Air (Custom GLSL Points)
  const goldDust = createGoldDustSystem(width, CEILING_H, depth, 260);
  root.add(goldDust);

  // Room interior containment bounds so camera never clips outside the walls
  const bounds = {
    minX: -width * 0.5 + 0.42,
    maxX: width * 0.5 - 0.42,
    minY: 0.28,
    maxY: CEILING_H - 0.35,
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
    entranceSpawn,
    overviewCam,
    interactables,
    doorPortalMesh,
    scaleGroup,
    floorMat,
    goldDust,
    lightConeMat: mats.lightCone,
    readyPromise,
    dispose() {
      const disposedGeos = new Set();
      root.traverse((obj) => {
        if (obj.userData?.sharedAsset) return;
        if (obj.geometry && !disposedGeos.has(obj.geometry)) {
          disposedGeos.add(obj.geometry);
          obj.geometry.dispose();
        }
      });
      for (const tex of ownedTextures) tex.dispose();
      for (const mat of ownedMaterials) mat.dispose();
    },
  };
}
