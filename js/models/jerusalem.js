/**
 * Procedural Three.js Sculptures for the JERUSALEM Room
 *
 * Faithfully captures the silhouettes & metalwork language of frank-meisler.com:
 * - Revolving Jerusalem Spheres (Mini, Medium, Thatcher, Large; Bronze & Silver/Gold)
 * - Jerusalem Trophies (A & B) with sloped granite plinth & helical golden ribbon
 * - Jerusalem Hamsa with 3 golden-domed towers, lapis eye & Chai motif
 * - Small Jerusalem Medallion with fleur-de-lis crest & layered Old City relief
 * - Jerusalem Plaque with rising gold sun, triple arch & Judean hills
 * - Monumental Jerusalem Wall Panel with arched obsidian backboard & Lion's Gate
 * - Concrete Jerusalem Sphere architectural metallic print
 */

import * as THREE from 'three';
import {
  makeRand,
  getSculptureMaterials,
  buildSteppedHexBase,
  buildGraniteBlockBase,
  addSignaturePlaque,
  fitGroupToDimensions,
  buildStarOfDavid,
} from './common.js?v=20261208-02';

/**
 * Build the iconic architectural Jerusalem Sphere globe (revolving upper sculpture).
 * Lower hemisphere: fortified Old City walls, bastions, gates & crenellations.
 * Upper hemisphere: 4 concentric terraced rings of arches, towers, minarets & golden domes.
 */
export function buildCitySphereGlobe(radius, mats, rand, density = 1.0) {
  const globe = new THREE.Group();

  // Inner sculptural core sphere (slightly recessed so towers/arches project boldly)
  const core = new THREE.Mesh(
    new THREE.SphereGeometry(radius * 0.86, 28, 22),
    mats.isBronze ? mats.bronzeDark : mats.silverSatin
  );
  core.castShadow = true;
  core.receiveShadow = true;
  globe.add(core);

  // Lower sculpted relief bowl with organic rocky Judean hillside buttresses & ribs
  const bowlGeo = new THREE.SphereGeometry(radius * 0.90, 24, 14, 0, Math.PI * 2, Math.PI * 0.50, Math.PI * 0.50);
  const bowl = new THREE.Mesh(bowlGeo, mats.primary);
  bowl.castShadow = true;
  globe.add(bowl);

  const ribCount = Math.round(14 * density);
  for (let i = 0; i < ribCount; i++) {
    const ang = (i / ribCount) * Math.PI * 2 + 0.15;
    const rib = new THREE.Mesh(
      new THREE.BoxGeometry(radius * 0.16, radius * 0.42, radius * 0.11),
      i % 2 === 0 ? mats.primary : mats.secondary
    );
    rib.position.set(Math.sin(ang) * radius * 0.72, -radius * 0.44, Math.cos(ang) * radius * 0.72);
    rib.rotation.y = ang;
    rib.rotation.x = 0.52;
    globe.add(rib);
  }

  // Equatorial fortified Old City wall & crenellated battlements + Lion's Gate bastions
  const wallSegs = Math.round(18 * density);
  for (let i = 0; i < wallSegs; i++) {
    const ang = (i / wallSegs) * Math.PI * 2;
    const isBastion = i % 3 === 0;
    const segW = ((Math.PI * 2 * radius) / wallSegs) * (isBastion ? 0.98 : 0.88);
    const segH = radius * (isBastion ? 0.44 : 0.34);
    const segD = radius * (isBastion ? 0.16 : 0.11);

    const wall = new THREE.Mesh(
      new THREE.BoxGeometry(segW, segH, segD),
      i % 6 === 0 && !mats.isBronze ? mats.secondary : mats.primary
    );
    const rWall = radius * (isBastion ? 0.93 : 0.89);
    wall.position.set(Math.sin(ang) * rWall, -radius * 0.10, Math.cos(ang) * rWall);
    wall.rotation.y = ang;
    wall.castShadow = true;
    globe.add(wall);

    // Battlement merlons along the Old City parapet
    const merlons = isBastion ? 3 : 2;
    for (let m = 0; m < merlons; m++) {
      const off = ((m + 0.5) / merlons - 0.5) * segW * 0.78;
      const merlon = new THREE.Mesh(
        new THREE.BoxGeometry(segW * 0.22, radius * 0.085, segD * 0.78),
        mats.secondary
      );
      merlon.position.set(off, segH * 0.5 + radius * 0.04, 0);
      wall.add(merlon);
    }

    // Arched city gate recess on primary bastions
    if (i % 6 === 0) {
      const gateFrame = new THREE.Mesh(
        new THREE.CylinderGeometry(segW * 0.24, segW * 0.24, segD * 1.15, 10),
        mats.secondary
      );
      gateFrame.rotation.x = Math.PI / 2;
      gateFrame.position.set(0, -segH * 0.12, segD * 0.12);
      wall.add(gateFrame);
    }
  }

  // Concentric terraced rings of Old City architecture climbing toward the crown dome
  const tiers = [
    { lat: 0.24, count: Math.round(18 * density), scale: 1.0 },
    { lat: 0.54, count: Math.round(14 * density), scale: 0.90 },
    { lat: 0.86, count: Math.round(10 * density), scale: 0.78 },
    { lat: 1.16, count: Math.round(6 * density), scale: 0.68 },
  ];

  for (let tIdx = 0; tIdx < tiers.length; tIdx++) {
    const tier = tiers[tIdx];
    const yBase = Math.sin(tier.lat) * radius * 0.87;
    const ringR = Math.cos(tier.lat) * radius * 0.89;

    for (let i = 0; i < tier.count; i++) {
      const ang = (i / tier.count) * Math.PI * 2 + tIdx * 0.35 + (rand() - 0.5) * 0.12;
      const bw = radius * (0.14 + rand() * 0.07) * tier.scale;
      const bh = radius * (0.18 + rand() * 0.14) * tier.scale;
      const bd = radius * (0.12 + rand() * 0.06) * tier.scale;

      const bldgMat = rand() < 0.26 ? mats.secondary : mats.primary;
      const bldg = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, bd), bldgMat);
      bldg.position.set(Math.sin(ang) * ringR, yBase + bh * 0.32, Math.cos(ang) * ringR);
      bldg.rotation.y = ang;
      bldg.castShadow = true;
      globe.add(bldg);

      // Architectural crown detail: dome, minaret spire, or arched roof
      const style = rand();
      if (style < 0.42) {
        const domeR = bw * 0.44;
        const dome = new THREE.Mesh(
          new THREE.SphereGeometry(domeR, 10, 8, 0, Math.PI * 2, 0, Math.PI * 0.58),
          mats.secondary
        );
        dome.position.y = bh * 0.48;
        bldg.add(dome);
      } else if (style < 0.62) {
        const towerH = bh * 0.78;
        const tower = new THREE.Mesh(
          new THREE.CylinderGeometry(bw * 0.20, bw * 0.26, towerH, 8),
          mats.primary
        );
        tower.position.y = bh * 0.5 + towerH * 0.42;
        bldg.add(tower);
        const cap = new THREE.Mesh(new THREE.ConeGeometry(bw * 0.23, bw * 0.32, 8), mats.secondary);
        cap.position.y = towerH * 0.5 + bw * 0.14;
        tower.add(cap);
      } else {
        // Arched clerestory facade
        const arch = new THREE.Mesh(
          new THREE.CylinderGeometry(bw * 0.36, bw * 0.36, bd * 0.85, 8, 1, false, 0, Math.PI),
          mats.accent
        );
        arch.rotation.z = Math.PI / 2;
        arch.rotation.y = Math.PI / 2;
        arch.position.y = bh * 0.48;
        bldg.add(arch);
      }
    }
  }

  // Iconic Crown Platform & Central Golden Dome of Jerusalem at North Pole
  const crownBase = new THREE.Mesh(
    new THREE.CylinderGeometry(radius * 0.26, radius * 0.32, radius * 0.12, 8),
    mats.primary
  );
  crownBase.position.y = radius * 0.88;
  globe.add(crownBase);

  const mainDome = new THREE.Mesh(
    new THREE.SphereGeometry(radius * 0.19, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.62),
    mats.secondary
  );
  mainDome.position.y = radius * 0.94;
  mainDome.castShadow = true;
  globe.add(mainDome);

  const finial = new THREE.Mesh(
    new THREE.SphereGeometry(radius * 0.042, 8, 8),
    mats.gold
  );
  finial.position.y = radius * 1.13;
  globe.add(finial);

  return globe;
}

/**
 * 1. Jerusalem Sphere (Mini, Medium, Large, Bronze, Thatcher)
 */
function buildJerusalemSphere(product, mats, rand) {
  const root = new THREE.Group();
  const h = (product.dimensions_cm?.height || 22) / 100;
  const w = (product.dimensions_cm?.width || 14) / 100;
  const isLarge = h >= 0.38;
  const isMed = h >= 0.28 && h < 0.38;
  const tiers = isLarge ? 4 : isMed ? 3 : 2;
  const density = isLarge ? 1.25 : isMed ? 1.05 : 0.88;

  const baseH = h * (isLarge ? 0.30 : 0.34);
  const baseR = w * 0.48;
  const topY = buildSteppedHexBase(root, baseR, baseH, tiers, mats);

  const sphereR = (h - topY) * 0.49;
  const globe = buildCitySphereGlobe(sphereR, mats, rand, density);
  globe.position.y = topY + sphereR * 0.90;
  root.add(globe);

  // Subtle slow revolution on hover/select like the real Frank Meisler spheres!
  root.userData.revolveTarget = globe;
  return root;
}

/**
 * 2. Jerusalem Trophy (A & B) — Sloped granite pedestal on 4 brass feet + tall column + ribboned sphere
 */
function buildJerusalemTrophy(product, mats, rand) {
  const root = new THREE.Group();
  const isB = /\(b\)/i.test(product.name || '');

  // 4 turned brass feet
  const footOffsets = [
    [-0.038, -0.045],
    [0.038, -0.045],
    [-0.038, 0.045],
    [0.038, 0.045],
  ];
  for (const [fx, fz] of footOffsets) {
    const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.008, 0.012, 12), mats.gold);
    foot.position.set(fx, 0.006, fz);
    root.add(foot);
  }

  // Sloped-front black granite lower plinth
  const plinthShape = new THREE.Shape();
  plinthShape.moveTo(-0.062, 0);
  plinthShape.lineTo(0.062, 0);
  plinthShape.lineTo(0.062, 0.028);
  plinthShape.lineTo(-0.032, 0.028);
  plinthShape.lineTo(-0.062, 0.004);
  plinthShape.closePath();

  const plinthGeo = new THREE.ExtrudeGeometry(plinthShape, { depth: 0.095, bevelEnabled: false });
  plinthGeo.rotateY(Math.PI / 2);
  plinthGeo.translate(-0.0475, 0.012, 0);
  const plinth = new THREE.Mesh(plinthGeo, mats.graniteGrey);
  plinth.castShadow = true;
  plinth.receiveShadow = true;
  root.add(plinth);

  // Angled gold nameplate on beveled front
  const plate = new THREE.Mesh(new THREE.BoxGeometry(0.056, 0.003, 0.024), mats.gold);
  plate.position.set(0, 0.026, 0.049);
  plate.rotation.x = 0.65;
  root.add(plate);

  // Tall vertical granite column
  const colH = isB ? 0.088 : 0.096;
  const col = new THREE.Mesh(new THREE.BoxGeometry(0.052, colH, 0.052), mats.graniteGrey);
  col.position.set(0, 0.040 + colH * 0.5, -0.008);
  col.castShadow = true;
  root.add(col);

  // Brass collar + miniature revolving Jerusalem sphere
  const collarY = 0.040 + colH;
  const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.018, 0.010, 14), mats.gold);
  collar.position.set(0, collarY + 0.005, -0.008);
  root.add(collar);

  const sphereR = 0.044;
  const globe = buildCitySphereGlobe(sphereR, mats, rand, 0.78);
  globe.position.set(0, collarY + 0.010 + sphereR * 0.92, -0.008);
  root.add(globe);

  // Helical golden "YERUSHALAYIM" ribbon wrapping the sphere
  const ribbonPts = [];
  for (let i = 0; i <= 48; i++) {
    const t = i / 48;
    const ang = t * Math.PI * 3.1;
    const rr = sphereR * (0.72 + 0.42 * Math.sin(t * Math.PI));
    const yy = (t - 0.52) * sphereR * 1.25;
    ribbonPts.push(new THREE.Vector3(Math.cos(ang) * rr, yy, Math.sin(ang) * rr));
  }
  const curve = new THREE.CatmullRomCurve3(ribbonPts);
  const ribbonGeo = new THREE.TubeGeometry(curve, 52, 0.0055, 6, false);
  const ribbon = new THREE.Mesh(ribbonGeo, mats.gold);
  ribbon.scale.set(1, 0.6, 1);
  globe.add(ribbon);

  root.userData.revolveTarget = globe;
  return root;
}

/**
 * 3. Jerusalem Hamsa — Black granite base + silver Hamsa hand + 3 gold-domed towers + lapis eye + gold Chai
 */
function buildJerusalemHamsa(product, mats, rand) {
  const root = new THREE.Group();
  const topY = buildGraniteBlockBase(root, 0.072, 0.034, 0.056, mats, true);

  // Three downward rounded central fingers
  const fingerSpecs = [
    { x: 0, h: 0.056, r: 0.0115 },
    { x: -0.019, h: 0.048, r: 0.010 },
    { x: 0.019, h: 0.048, r: 0.010 },
  ];
  for (const f of fingerSpecs) {
    const cyl = new THREE.Mesh(new THREE.CapsuleGeometry(f.r, f.h - f.r * 2, 6, 12), mats.silver);
    cyl.position.set(f.x, topY + f.h * 0.5 + (f.x === 0 ? 0.0 : 0.006), 0);
    cyl.scale.set(1, 1, 0.72);
    cyl.castShadow = true;
    root.add(cyl);
  }

  // Two outward-flaring symmetrical side thumbs
  for (const dir of [-1, 1]) {
    const thumb = new THREE.Mesh(new THREE.CapsuleGeometry(0.0085, 0.022, 6, 10), mats.silver);
    thumb.position.set(dir * 0.036, topY + 0.052, 0);
    thumb.rotation.z = dir * -0.92;
    thumb.scale.set(1, 1, 0.68);
    root.add(thumb);
  }

  // Arched silver palm body
  const palm = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.022, 18), mats.silver);
  palm.rotation.x = Math.PI / 2;
  palm.position.set(0, topY + 0.072, 0);
  palm.castShadow = true;
  root.add(palm);

  const palmLower = new THREE.Mesh(new THREE.BoxGeometry(0.062, 0.030, 0.022), mats.silver);
  palmLower.position.set(0, topY + 0.056, 0);
  root.add(palmLower);

  // Raised gold Chai emblem relief on front of palm
  const chaiGroup = new THREE.Group();
  const cBar = new THREE.Mesh(new THREE.BoxGeometry(0.024, 0.004, 0.005), mats.gold);
  cBar.position.y = 0.008;
  const cLeg1 = new THREE.Mesh(new THREE.BoxGeometry(0.004, 0.020, 0.005), mats.gold);
  cLeg1.position.set(-0.008, -0.002, 0);
  const cLeg2 = new THREE.Mesh(new THREE.BoxGeometry(0.004, 0.020, 0.005), mats.gold);
  cLeg2.position.set(0.008, -0.002, 0);
  const cYud = new THREE.Mesh(new THREE.BoxGeometry(0.005, 0.011, 0.005), mats.gold);
  cYud.position.set(-0.015, 0.005, 0);
  chaiGroup.add(cBar, cLeg1, cLeg2, cYud);
  chaiGroup.position.set(0, topY + 0.068, 0.012);
  root.add(chaiGroup);

  // Central golden Jerusalem crown gate + cobalt lapis lazuli cabochon eye
  const centerTower = new THREE.Mesh(new THREE.BoxGeometry(0.028, 0.032, 0.024), mats.goldAntique);
  centerTower.position.set(0, topY + 0.106, 0.001);
  centerTower.castShadow = true;
  root.add(centerTower);

  const topDome = new THREE.Mesh(
    new THREE.SphereGeometry(0.013, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.62),
    mats.gold
  );
  topDome.position.set(0, topY + 0.121, 0.001);
  root.add(topDome);

  // Cobalt lapis eye cabochon in gold almond bezel
  const lapisEye = new THREE.Mesh(new THREE.SphereGeometry(0.0075, 14, 12), mats.lapis);
  lapisEye.scale.set(1.15, 0.9, 0.55);
  lapisEye.position.set(0, topY + 0.108, 0.013);
  root.add(lapisEye);

  // Flanking silver & gold domed Jerusalem turrets
  for (const dir of [-1, 1]) {
    const t1 = new THREE.Mesh(new THREE.BoxGeometry(0.014, 0.026, 0.018), mats.silver);
    t1.position.set(dir * 0.022, topY + 0.098, 0);
    root.add(t1);
    const d1 = new THREE.Mesh(new THREE.SphereGeometry(0.0065, 10, 8), mats.gold);
    d1.position.set(dir * 0.022, topY + 0.112, 0);
    root.add(d1);

    const t2 = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.019, 0.016), mats.silver);
    t2.position.set(dir * 0.033, topY + 0.091, 0);
    root.add(t2);
    const d2 = new THREE.Mesh(new THREE.SphereGeometry(0.0055, 10, 8), mats.gold);
    d2.position.set(dir * 0.033, topY + 0.101, 0);
    root.add(d2);
  }

  return root;
}

/**
 * 4. Small Jerusalem Medallion — Oval silver/gold relief medallion with fleur-de-lis crest & Star of David
 */
function buildJerusalemMedallion(product, mats, rand) {
  const root = new THREE.Group();
  const topY = buildGraniteBlockBase(root, 0.068, 0.028, 0.048, mats, true);

  const medH = 0.096;
  const medW = 0.072;
  const cy = topY + medH * 0.50;

  // Oval silver medallion disc + raised silver outer rim
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.5, 0.012, 32), mats.silver);
  disc.rotation.x = Math.PI / 2;
  disc.scale.set(medW, 1, medH);
  disc.position.y = cy;
  disc.castShadow = true;
  root.add(disc);

  const rim = new THREE.Mesh(new THREE.TorusGeometry(0.5, 0.036, 10, 36), mats.silver);
  rim.scale.set(medW, medH, 0.25);
  rim.position.set(0, cy, 0.004);
  root.add(rim);

  // Gold fleur-de-lis crown crest at top
  const crest = new THREE.Mesh(new THREE.ConeGeometry(0.009, 0.020, 6), mats.gold);
  crest.position.set(0, cy + medH * 0.52, 0.005);
  root.add(crest);
  for (const dir of [-1, 1]) {
    const leaf = new THREE.Mesh(new THREE.SphereGeometry(0.007, 8, 8), mats.gold);
    leaf.scale.set(1.6, 0.6, 0.6);
    leaf.position.set(dir * 0.011, cy + medH * 0.46, 0.005);
    leaf.rotation.z = dir * -0.4;
    root.add(leaf);
  }

  // Foreground gold crenellated Old City wall & central gate
  const gateWall = new THREE.Mesh(new THREE.BoxGeometry(medW * 0.72, medH * 0.30, 0.010), mats.goldAntique);
  gateWall.position.set(0, cy - medH * 0.16, 0.008);
  root.add(gateWall);

  const gateArch = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.012, 12), mats.silver);
  gateArch.rotation.x = Math.PI / 2;
  gateArch.position.set(0, cy - medH * 0.22, 0.009);
  root.add(gateArch);

  // Star of David medallion above central gate
  const star = buildStarOfDavid(0.0085, 0.004, mats.gold);
  star.position.set(0, cy - medH * 0.02, 0.014);
  root.add(star);

  // Layered silver & gold buildings + domes rising behind the walls
  for (let i = 0; i < 11; i++) {
    const rx = ((i % 5) - 2) * 0.011 + (rand() - 0.5) * 0.003;
    const row = Math.floor(i / 5);
    const ry = cy + row * 0.014 + 0.004;
    const bh = 0.014 + rand() * 0.008;
    const b = new THREE.Mesh(
      new THREE.BoxGeometry(0.0095, bh, 0.008),
      i % 3 === 0 ? mats.gold : mats.silver
    );
    b.position.set(rx, ry, 0.007 - row * 0.001);
    root.add(b);

    const d = new THREE.Mesh(new THREE.SphereGeometry(0.0048, 8, 6), mats.gold);
    d.position.set(rx, ry + bh * 0.52, 0.007);
    root.add(d);
  }

  return root;
}

/**
 * 5. Jerusalem Plaque — Arched silver & gold architectural tablet on granite base with lapis sun crest
 */
function buildJerusalemPlaque(product, mats, rand) {
  const root = new THREE.Group();
  const topY = buildGraniteBlockBase(root, 0.11, 0.036, 0.072, mats, false);

  // Twin brass ball feet supporting the plaque
  for (const dir of [-1, 1]) {
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.009, 12, 10), mats.gold);
    ball.position.set(dir * 0.032, topY + 0.006, 0);
    root.add(ball);
  }

  const py = topY + 0.012;
  const pw = 0.138;
  const ph = 0.145;

  // Main silver tablet body
  const tablet = new THREE.Mesh(new THREE.BoxGeometry(pw, ph * 0.78, 0.018), mats.silver);
  tablet.position.set(0, py + ph * 0.39, 0);
  tablet.castShadow = true;
  root.add(tablet);

  // Rising golden sun disc crest behind top arch
  const sun = new THREE.Mesh(new THREE.CylinderGeometry(pw * 0.36, pw * 0.36, 0.014, 24), mats.gold);
  sun.rotation.x = Math.PI / 2;
  sun.position.set(0, py + ph * 0.72, -0.002);
  root.add(sun);

  // Triple gold decorative arches across the upper relief
  const mainArch = new THREE.Mesh(new THREE.TorusGeometry(pw * 0.25, 0.0055, 8, 20, Math.PI), mats.gold);
  mainArch.position.set(0, py + ph * 0.62, 0.010);
  root.add(mainArch);

  for (const dir of [-1, 1]) {
    const sideArch = new THREE.Mesh(new THREE.TorusGeometry(pw * 0.16, 0.0045, 8, 16, Math.PI), mats.gold);
    sideArch.position.set(dir * pw * 0.31, py + ph * 0.56, 0.010);
    root.add(sideArch);
  }

  // Dark lapis cabochon jewel at top center
  const jewel = new THREE.Mesh(new THREE.SphereGeometry(0.010, 12, 10), mats.lapis);
  jewel.scale.set(1, 1, 0.55);
  jewel.position.set(0, py + ph * 0.90, 0.011);
  root.add(jewel);

  // Foreground gold fortified Old City walls + central arched gate
  const frontWall = new THREE.Mesh(new THREE.BoxGeometry(pw * 0.88, ph * 0.30, 0.014), mats.goldAntique);
  frontWall.position.set(0, py + ph * 0.20, 0.012);
  root.add(frontWall);

  const centralTower = new THREE.Mesh(new THREE.BoxGeometry(pw * 0.28, ph * 0.38, 0.020), mats.gold);
  centralTower.position.set(0, py + ph * 0.22, 0.016);
  root.add(centralTower);

  const star = buildStarOfDavid(0.009, 0.004, mats.gold);
  star.position.set(0, py + ph * 0.37, 0.027);
  root.add(star);

  // Tiered silver & gold Old City houses + domes rising in relief
  for (let row = 0; row < 3; row++) {
    const count = 6 - row;
    for (let i = 0; i < count; i++) {
      const bx = ((i + 0.5) / count - 0.5) * pw * (0.82 - row * 0.14);
      const by = py + ph * (0.38 + row * 0.10);
      const bh = 0.016 + rand() * 0.010;
      const bw = 0.015 + rand() * 0.006;
      const house = new THREE.Mesh(
        new THREE.BoxGeometry(bw, bh, 0.012),
        (i + row) % 2 === 0 ? mats.silver : mats.goldAntique
      );
      house.position.set(bx, by, 0.012 - row * 0.0015);
      root.add(house);

      const dome = new THREE.Mesh(new THREE.SphereGeometry(bw * 0.42, 8, 6), mats.gold);
      dome.position.set(bx, by + bh * 0.52, 0.012 - row * 0.0015);
      root.add(dome);
    }
  }

  return root;
}

/**
 * 6. Monumental Jerusalem Wall Panel (H49 × W64.5 × L25 cm)
 * Arch-topped black obsidian backboard, curved gold Hebrew banner, golden Judean hills,
 * dense multi-tier silver & gold Jerusalem skyline relief, monumental projecting central Gate!
 */
function buildJerusalemWallPanel(product, mats, rand) {
  const root = new THREE.Group();
  const pw = 0.645;
  const ph = 0.490;

  // Arch-topped black obsidian backboard
  const shape = new THREE.Shape();
  shape.moveTo(-pw * 0.5, 0);
  shape.lineTo(pw * 0.5, 0);
  shape.lineTo(pw * 0.5, ph * 0.78);
  shape.quadraticCurveTo(0, ph * 1.12, -pw * 0.5, ph * 0.78);
  shape.closePath();

  const backGeo = new THREE.ExtrudeGeometry(shape, { depth: 0.028, bevelEnabled: true, bevelThickness: 0.004, bevelSize: 0.004 });
  const back = new THREE.Mesh(backGeo, mats.obsidianBack);
  back.castShadow = true;
  back.receiveShadow = true;
  root.add(back);

  // Lower black plinth lip
  const ledge = new THREE.Mesh(new THREE.BoxGeometry(pw * 1.02, 0.022, 0.14), mats.granite);
  ledge.position.set(0, 0.011, 0.07);
  root.add(ledge);

  // Curved golden top inscription ribbon banner
  const ribbonCurve = new THREE.QuadraticBezierCurve3(
    new THREE.Vector3(-pw * 0.28, ph * 0.88, 0.036),
    new THREE.Vector3(0, ph * 0.96, 0.038),
    new THREE.Vector3(pw * 0.28, ph * 0.88, 0.036)
  );
  const banner = new THREE.Mesh(new THREE.TubeGeometry(ribbonCurve, 24, 0.011, 8, false), mats.gold);
  banner.scale.set(1, 0.85, 0.4);
  root.add(banner);

  // Rolling golden Judean hills behind the city
  const hillSpecs = [
    { x: -0.20, y: 0.31, rx: 0.12, ry: 0.055 },
    { x: -0.08, y: 0.35, rx: 0.11, ry: 0.072 },
    { x: 0.03, y: 0.365, rx: 0.13, ry: 0.080 },
    { x: 0.16, y: 0.32, rx: 0.12, ry: 0.060 },
  ];
  for (const hs of hillSpecs) {
    const hill = new THREE.Mesh(new THREE.SphereGeometry(1, 16, 12), mats.gold);
    hill.scale.set(hs.rx, hs.ry, 0.035);
    hill.position.set(hs.x, hs.y, 0.038);
    root.add(hill);
  }

  // Dense multi-tiered silver & gold Jerusalem skyline relief
  for (let row = 0; row < 4; row++) {
    const cols = 12 - row;
    const span = pw * (0.94 - row * 0.07);
    const baseY = 0.155 + row * 0.044;
    const baseZ = 0.095 - row * 0.016;

    for (let i = 0; i < cols; i++) {
      const bx = ((i + 0.5) / cols - 0.5) * span;
      const bw = 0.032 + rand() * 0.022;
      const bh = 0.038 + rand() * 0.028;
      const bd = 0.036 + rand() * 0.024;
      const b = new THREE.Mesh(
        new THREE.BoxGeometry(bw, bh, bd),
        rand() < 0.22 ? mats.goldAntique : mats.silver
      );
      b.position.set(bx, baseY + bh * 0.35, baseZ);
      b.castShadow = true;
      root.add(b);

      if (rand() < 0.65) {
        const dome = new THREE.Mesh(
          new THREE.SphereGeometry(bw * 0.38, 10, 8, 0, Math.PI * 2, 0, Math.PI * 0.6),
          rand() < 0.72 ? mats.gold : mats.silver
        );
        dome.position.set(bx, baseY + bh * 0.82, baseZ + 0.004);
        root.add(dome);
      }
    }
  }

  // Fortified flanking rampart walls in high silver relief
  for (const dir of [-1, 1]) {
    const flank = new THREE.Mesh(new THREE.BoxGeometry(pw * 0.30, 0.18, 0.08), mats.silver);
    flank.position.set(dir * pw * 0.31, 0.14, 0.095);
    flank.castShadow = true;
    root.add(flank);

    for (let m = 0; m < 6; m++) {
      const merlon = new THREE.Mesh(new THREE.BoxGeometry(0.018, 0.018, 0.022), m % 2 === 0 ? mats.gold : mats.silver);
      merlon.position.set(dir * pw * 0.31 + (m - 2.5) * 0.030, 0.24, 0.125);
      root.add(merlon);
    }
  }

  // Projecting Monumental Central Old City Gate with twin fluted gold columns & golden dome
  const gateBody = new THREE.Mesh(new THREE.BoxGeometry(0.165, 0.215, 0.145), mats.silver);
  gateBody.position.set(0, 0.128, 0.145);
  gateBody.castShadow = true;
  root.add(gateBody);

  // Golden dome crowning the central gate
  const gateDome = new THREE.Mesh(
    new THREE.SphereGeometry(0.068, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.58),
    mats.gold
  );
  gateDome.position.set(0, 0.232, 0.135);
  root.add(gateDome);

  // Twin gold columns flanking arched gateway
  for (const dir of [-1, 1]) {
    for (const off of [0.042, 0.056]) {
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.0065, 0.007, 0.088, 10), mats.gold);
      col.position.set(dir * off, 0.072, 0.220);
      root.add(col);
    }
    // Lion emblem plaques flanking upper gate
    const lionPlaque = new THREE.Mesh(new THREE.BoxGeometry(0.028, 0.034, 0.008), mats.obsidianBack);
    lionPlaque.position.set(dir * 0.048, 0.185, 0.220);
    root.add(lionPlaque);
    const lionGold = new THREE.Mesh(new THREE.BoxGeometry(0.016, 0.022, 0.008), mats.gold);
    lionGold.position.set(dir * 0.048, 0.185, 0.224);
    root.add(lionGold);
  }

  const arch = new THREE.Mesh(new THREE.TorusGeometry(0.042, 0.007, 8, 18, Math.PI), mats.goldAntique);
  arch.position.set(0, 0.095, 0.222);
  root.add(arch);

  const door = new THREE.Mesh(new THREE.BoxGeometry(0.048, 0.080, 0.010), mats.silverSatin);
  door.position.set(0, 0.066, 0.219);
  root.add(door);

  return root;
}

/**
 * 7. Concrete Jerusalem Sphere - Print (FL) — Framed square metallic wall art print
 */
function buildConcreteJerusalemPrint(product, mats, rand) {
  const root = new THREE.Group();
  const s = 0.47;

  // Matte-black shadowbox frame + inner gold fillet
  const frameDepth = 0.034;
  const bar = 0.018;
  const top = new THREE.Mesh(new THREE.BoxGeometry(s, bar, frameDepth), mats.frameBlack);
  top.position.set(0, s * 0.5 - bar * 0.5, 0);
  const bot = new THREE.Mesh(new THREE.BoxGeometry(s, bar, frameDepth), mats.frameBlack);
  bot.position.set(0, -s * 0.5 + bar * 0.5, 0);
  const left = new THREE.Mesh(new THREE.BoxGeometry(bar, s - bar * 2, frameDepth), mats.frameBlack);
  left.position.set(-s * 0.5 + bar * 0.5, 0, 0);
  const right = new THREE.Mesh(new THREE.BoxGeometry(bar, s - bar * 2, frameDepth), mats.frameBlack);
  right.position.set(s * 0.5 - bar * 0.5, 0, 0);
  root.add(top, bot, left, right);

  // Brushed metallic backing sheet
  const backing = new THREE.Mesh(new THREE.BoxGeometry(s - bar * 2, s - bar * 2, 0.010), mats.silverSatin);
  backing.position.z = -0.004;
  root.add(backing);

  // Shallow sculptural relief of the Concrete Jerusalem Sphere centered on the metallic print
  const reliefGlobe = buildCitySphereGlobe(s * 0.34, { ...mats, primary: mats.concrete, secondary: mats.silverSatin, accent: mats.pewter, isBronze: false }, rand, 0.85);
  reliefGlobe.scale.set(1, 1, 0.12);
  reliefGlobe.position.z = 0.006;
  root.add(reliefGlobe);

  return root;
}

/**
 * Dispatch builder for any product in the Jerusalem room.
 * Guaranteed exact catalog dimensions via fitGroupToDimensions.
 */
export function buildJerusalemModel(product) {
  const rand = makeRand(product.id || 1);
  const mats = getSculptureMaterials(product);
  const name = (product.name || '').toLowerCase();

  let raw;
  if (name.includes('print') || name.includes('принт')) {
    raw = buildConcreteJerusalemPrint(product, mats, rand);
  } else if (name.includes('wall panel') || name.includes('иерусалимская стена')) {
    raw = buildJerusalemWallPanel(product, mats, rand);
  } else if (name.includes('trophy') || name.includes('памятный подарок')) {
    raw = buildJerusalemTrophy(product, mats, rand);
  } else if (name.includes('hamsa') || name.includes('хамса')) {
    raw = buildJerusalemHamsa(product, mats, rand);
  } else if (name.includes('medallion') || name.includes('медальон')) {
    raw = buildJerusalemMedallion(product, mats, rand);
  } else if (name.includes('plaque') || name.includes('панель')) {
    raw = buildJerusalemPlaque(product, mats, rand);
  } else {
    raw = buildJerusalemSphere(product, mats, rand);
  }

  return fitGroupToDimensions(raw, product.dimensions_cm);
}
