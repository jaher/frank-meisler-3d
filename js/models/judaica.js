/**
 * Procedural Three.js Sculptures for JUDAICA Rooms:
 * - Mezuzahs
 * - Candlesticks & Menorahs
 * - Jewish Artifacts (Kiddush Cups, Torah, Ketubah, Dreidel, Plaques, Hamsa)
 * - Jewish Figures (King David, Moses, Fiddler on the Roof, Hasidic Dancers, Kindertransport)
 * - Klezmers (Full Orchestra with bespoke instruments)
 */

import * as THREE from 'three';
import {
  makeRand,
  getSculptureMaterials,
  buildGraniteBlockBase,
  fitGroupToDimensions,
  buildStarOfDavid,
} from './common.js?v=20261208-04';
import { buildCitySphereGlobe } from './jerusalem.js?v=20261208-04';

/* ============================================================================
   1. MEZUZAHS & KLAF SCROLL
   ============================================================================ */
export function buildMezuzahModel(product) {
  const rand = makeRand(product.id || 1);
  const mats = getSculptureMaterials(product);
  const name = (product.name || '').toLowerCase();
  const root = new THREE.Group();

  // Parchment / Klaf rolled scroll
  if (name.includes('klaf') || name.includes('parchment') || name.includes('свиток') || name.includes('клаф')) {
    const parchmentMat = new THREE.MeshStandardMaterial({ color: 0xe8dcc2, roughness: 0.78, metalness: 0.02 });
    const roll = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.12, 16), parchmentMat);
    roll.position.y = 0.06;
    roll.castShadow = true;
    root.add(roll);
    const band = new THREE.Mesh(new THREE.CylinderGeometry(0.0118, 0.0118, 0.016, 16), mats.gold);
    band.position.y = 0.06;
    root.add(band);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Stand-mounted Bar Mitzvah Mezuzah or tilted architectural doorpost Mezuzah on subtle display cradle
  const onBase = name.includes('base') || name.includes('подставк');
  let baseTop = 0;
  if (onBase) {
    baseTop = buildGraniteBlockBase(root, 0.072, 0.024, 0.052, mats, false);
  }

  const caseH = 0.135;
  const caseW = 0.044;
  const caseD = 0.022;
  const caseGrp = new THREE.Group();
  caseGrp.position.y = baseTop + caseH * 0.5;
  if (!onBase) {
    // Subtle dark museum easel stand behind freestanding mezuzah case
    const easel = new THREE.Mesh(new THREE.BoxGeometry(caseW * 0.7, 0.012, caseD * 1.4), mats.granite);
    easel.position.set(0, -caseH * 0.5 + 0.006, 0);
    caseGrp.add(easel);
  }

  // Main silver/bronze architectural case housing
  const body = new THREE.Mesh(new THREE.BoxGeometry(caseW, caseH * 0.84, caseD * 0.78), mats.primary);
  body.castShadow = true;
  caseGrp.add(body);

  // Arched Moorish / Jerusalem top crown
  const crown = new THREE.Mesh(new THREE.CylinderGeometry(caseW * 0.48, caseW * 0.48, caseD * 0.80, 18), mats.primary);
  crown.rotation.x = Math.PI / 2;
  crown.position.y = caseH * 0.40;
  caseGrp.add(crown);

  // Decorative gold architectural frame pillars
  for (const dir of [-1, 1]) {
    const col = new THREE.Mesh(new THREE.CylinderGeometry(0.0032, 0.0036, caseH * 0.78, 8), mats.secondary);
    col.position.set(dir * caseW * 0.42, 0, caseD * 0.34);
    caseGrp.add(col);
  }

  // Variant motif relief on front face
  if (name.includes('twelve') || name.includes('двенадцат')) {
    // 12 Tribes jeweled grid
    const gemCols = [0x1c4587, 0x992028, 0x206e44, 0xc89a2c];
    for (let r = 0; r < 4; r++) {
      for (let c = 0; c < 3; c++) {
        const gem = new THREE.Mesh(
          new THREE.BoxGeometry(0.007, 0.009, 0.006),
          new THREE.MeshStandardMaterial({ color: gemCols[(r * 3 + c) % 4], metalness: 0.25, roughness: 0.2 })
        );
        gem.position.set((c - 1) * 0.010, (1.5 - r) * 0.018, caseD * 0.44);
        caseGrp.add(gem);
      }
    }
  } else if (name.includes('menorah') || name.includes('менор')) {
    const stem = new THREE.Mesh(new THREE.BoxGeometry(0.004, 0.045, 0.005), mats.gold);
    stem.position.set(0, 0.005, caseD * 0.44);
    caseGrp.add(stem);
    for (let b = 1; b <= 3; b++) {
      const arc = new THREE.Mesh(new THREE.TorusGeometry(0.005 * b, 0.0014, 6, 14, Math.PI), mats.gold);
      arc.rotation.z = Math.PI;
      arc.position.set(0, 0.016, caseD * 0.44);
      caseGrp.add(arc);
    }
  } else if (name.includes('magen') || name.includes('давид')) {
    const star = buildStarOfDavid(0.013, 0.004, mats.gold);
    star.position.set(0, 0.012, caseD * 0.46);
    caseGrp.add(star);
  } else {
    // Toledo / Jerusalem / Gate / Shalom: gold Shin + lapis cabochon + tiny relief domes
    const lapis = new THREE.Mesh(new THREE.SphereGeometry(0.0065, 12, 10), mats.lapis);
    lapis.scale.set(1, 1.15, 0.5);
    lapis.position.set(0, caseH * 0.26, caseD * 0.44);
    caseGrp.add(lapis);

    // Sculpted gold Shin emblem
    for (const sx of [-0.007, 0, 0.007]) {
      const prong = new THREE.Mesh(new THREE.BoxGeometry(0.0028, 0.016, 0.004), mats.gold);
      prong.position.set(sx, -0.005, caseD * 0.44);
      caseGrp.add(prong);
    }
    const sBase = new THREE.Mesh(new THREE.BoxGeometry(0.017, 0.003, 0.004), mats.gold);
    sBase.position.set(0, -0.013, caseD * 0.44);
    caseGrp.add(sBase);

    // Lower Jerusalem mini domes
    for (let i = -1; i <= 1; i++) {
      const bldg = new THREE.Mesh(new THREE.BoxGeometry(0.009, 0.014, 0.006), mats.secondary);
      bldg.position.set(i * 0.010, -caseH * 0.25, caseD * 0.42);
      caseGrp.add(bldg);
      const dome = new THREE.Mesh(new THREE.SphereGeometry(0.0045, 8, 6), mats.gold);
      dome.position.set(i * 0.010, -caseH * 0.19, caseD * 0.42);
      caseGrp.add(dome);
    }
  }

  root.add(caseGrp);
  return fitGroupToDimensions(root, product.dimensions_cm);
}

/* ============================================================================
   2. CANDLESTICKS & HANUKKAH MENORAHS
   ============================================================================ */
export function buildCandlestickModel(product) {
  const rand = makeRand(product.id || 1);
  const mats = getSculptureMaterials(product);
  const name = (product.name || '').toLowerCase();
  const root = new THREE.Group();

  // Glass insert set
  if (name.includes('glass insert')) {
    const glassMat = new THREE.MeshPhysicalMaterial({
      color: 0xeef4ff,
      roughness: 0.08,
      metalness: 0.05,
      transmission: 0.72,
      transparent: true,
      opacity: 0.78,
    });
    for (const dx of [-0.018, 0.018]) {
      const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.010, 0.045, 16, 1, true), glassMat);
      cup.position.set(dx, 0.024, 0);
      root.add(cup);
      const rim = new THREE.Mesh(new THREE.TorusGeometry(0.012, 0.0018, 8, 16), mats.gold);
      rim.rotation.x = Math.PI / 2;
      rim.position.set(dx, 0.046, 0);
      root.add(rim);
    }
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  const isMenorah =
    name.includes('menorah') ||
    name.includes('chanuk') ||
    name.includes('hanuk') ||
    name.includes('менор') ||
    name.includes('ханукальн') ||
    name.includes('insert');

  if (isMenorah) {
    const isInsertOnly = name.includes('insert');
    const topY = isInsertOnly ? 0.01 : buildGraniteBlockBase(root, 0.22, 0.036, 0.11, mats, false);

    // Central sculptural pedestal: Jerusalem sphere or twin Lions or classic column
    if (name.includes('jerusalem') || name.includes('иерусалим')) {
      const sphere = buildCitySphereGlobe(0.068, mats, rand, 0.75);
      sphere.position.y = topY + 0.075;
      root.add(sphere);
    } else if (name.includes('lion') || name.includes('льв')) {
      for (const dir of [-1, 1]) {
        const lion = new THREE.Mesh(new THREE.CapsuleGeometry(0.022, 0.075, 6, 10), mats.goldAntique);
        lion.position.set(dir * 0.062, topY + 0.065, 0);
        lion.rotation.z = dir * 0.25;
        lion.castShadow = true;
        root.add(lion);
        const mane = new THREE.Mesh(new THREE.SphereGeometry(0.026, 10, 8), mats.gold);
        mane.position.set(dir * 0.052, topY + 0.112, 0);
        root.add(mane);
      }
    }

    // Main horizontal menorah candle bar with 8 cups + elevated center Shamash
    const barY = isInsertOnly ? 0.055 : topY + 0.145;
    const span = 0.24;
    if (!isInsertOnly) {
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.018, barY - topY, 14), mats.primary);
      stem.position.y = topY + (barY - topY) * 0.5;
      root.add(stem);
    }

    // Graceful sweeping curved arms (4 pairs)
    for (let k = 1; k <= 4; k++) {
      const r = (k / 4) * (span * 0.48);
      const arm = new THREE.Mesh(
        new THREE.TorusGeometry(r, 0.0055, 8, 22, Math.PI),
        k % 2 === 0 ? mats.primary : mats.secondary
      );
      arm.rotation.z = Math.PI;
      arm.position.y = barY;
      root.add(arm);

      for (const dir of [-1, 1]) {
        const cx = dir * r;
        const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.007, 0.022, 12), mats.gold);
        cup.position.set(cx, barY + 0.011, 0);
        cup.castShadow = true;
        root.add(cup);
      }
    }

    // Elevated Shamash cup at center
    const shamashStem = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.009, 0.044, 10), mats.primary);
    shamashStem.position.set(0, barY + 0.016, 0.012);
    root.add(shamashStem);
    const shamashCup = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.008, 0.024, 12), mats.gold);
    shamashCup.position.set(0, barY + 0.044, 0.012);
    root.add(shamashCup);

    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Pair of Sculpted Shabbat Candlesticks on Granite Base
  const topY = buildGraniteBlockBase(root, 0.18, 0.028, 0.10, mats, false);
  for (const dir of [-1, 1]) {
    const cx = dir * 0.052;
    const holder = new THREE.Group();
    holder.position.set(cx, topY, 0);

    // Sculpted silver & gold tapered stem (Tree of Life / Jerusalem / Grape / Flower)
    const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.028, 0.028, 14), mats.primary);
    foot.position.y = 0.014;
    holder.add(foot);

    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.017, 0.115, 14), mats.primary);
    stem.position.y = 0.085;
    stem.castShadow = true;
    holder.add(stem);

    // Ornate golden mid-knop relief band
    const knop = new THREE.Mesh(new THREE.SphereGeometry(0.020, 12, 10), mats.gold);
    knop.scale.set(1, 0.72, 1);
    knop.position.y = 0.088;
    holder.add(knop);

    // Drip pan & candle bobeche cup
    const pan = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.013, 0.014, 16), mats.gold);
    pan.position.y = 0.148;
    holder.add(pan);
    const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.012, 0.028, 14), mats.primary);
    cup.position.y = 0.168;
    holder.add(cup);

    root.add(holder);
  }

  return fitGroupToDimensions(root, product.dimensions_cm);
}

/* ============================================================================
   3. JEWISH ARTIFACTS (Kiddush Cups, Torah, Ketubah, Dreidel, Ark, Plaques)
   ============================================================================ */
export function buildJewishArtifactModel(product) {
  const rand = makeRand(product.id || 1);
  const mats = getSculptureMaterials(product);
  const name = (product.name || '').toLowerCase();
  const root = new THREE.Group();

  // Kiddush Cup (Dove or Rimon Pomegranate)
  if (name.includes('kiddush') || name.includes('кидуш')) {
    const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.032, 0.025, 20), mats.primary);
    foot.position.y = 0.0125;
    root.add(foot);
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.011, 0.055, 16), mats.gold);
    stem.position.y = 0.052;
    root.add(stem);
    const bowl = new THREE.Mesh(new THREE.SphereGeometry(0.036, 20, 16), mats.primary);
    bowl.scale.set(1, 1.15, 1);
    bowl.position.y = 0.112;
    bowl.castShadow = true;
    root.add(bowl);
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.033, 0.004, 8, 22), mats.gold);
    rim.rotation.x = Math.PI / 2;
    rim.position.y = 0.148;
    root.add(rim);
    // Finial: Dove or Pomegranate crown
    const finial = new THREE.Mesh(new THREE.SphereGeometry(0.013, 12, 10), mats.gold);
    finial.scale.set(1.4, 0.9, 0.8);
    finial.position.y = 0.165;
    root.add(finial);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Dreidel
  if (name.includes('dradle') || name.includes('dreidel') || name.includes('дрейдл') || name.includes('волчок')) {
    const topY = buildGraniteBlockBase(root, 0.068, 0.022, 0.068, mats, false);
    const tip = new THREE.Mesh(new THREE.ConeGeometry(0.028, 0.032, 4), mats.gold);
    tip.rotation.x = Math.PI;
    tip.rotation.y = Math.PI / 4;
    tip.position.y = topY + 0.016;
    root.add(tip);
    const cube = new THREE.Mesh(new THREE.BoxGeometry(0.042, 0.046, 0.042), mats.primary);
    cube.position.y = topY + 0.055;
    cube.castShadow = true;
    root.add(cube);
    const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.0055, 0.007, 0.034, 12), mats.gold);
    handle.position.y = topY + 0.095;
    root.add(handle);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Sefer Torah / Torah Shrine / Pentateuch
  if (name.includes('torah') || name.includes('тора') || name.includes('pentateuch') || name.includes('пятикниж') || name.includes('sefer')) {
    const topY = buildGraniteBlockBase(root, 0.18, 0.036, 0.13, mats, false);
    for (const dir of [-1, 1]) {
      const roller = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.024, 0.19, 18), mats.primary);
      roller.position.set(dir * 0.036, topY + 0.115, 0);
      roller.castShadow = true;
      root.add(roller);
      // Atzei Chaim wooden/gold handles & silver Rimonim finials
      const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.25, 10), mats.gold);
      handle.position.set(dir * 0.036, topY + 0.125, 0);
      root.add(handle);
      const finial = new THREE.Mesh(new THREE.SphereGeometry(0.014, 12, 10), mats.gold);
      finial.position.set(dir * 0.036, topY + 0.252, 0);
      root.add(finial);
    }
    // Breastplate & 5 golden Pentateuch bands
    const shield = new THREE.Mesh(new THREE.BoxGeometry(0.064, 0.088, 0.012), mats.gold);
    shield.position.set(0, topY + 0.125, 0.024);
    root.add(shield);
    const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.026, 0.032, 12), mats.gold);
    crown.position.set(0, topY + 0.228, 0);
    root.add(crown);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Noah's Ark
  if (name.includes('ark') || name.includes('ковчег')) {
    const topY = buildGraniteBlockBase(root, 0.22, 0.032, 0.11, mats, false);
    const hull = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.055, 0.068, 16), mats.bronze);
    hull.scale.set(1.25, 1, 0.55);
    hull.position.y = topY + 0.038;
    hull.castShadow = true;
    root.add(hull);
    const cabin = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.072, 0.062), mats.primary);
    cabin.position.y = topY + 0.105;
    cabin.castShadow = true;
    root.add(cabin);
    const roof = new THREE.Mesh(new THREE.ConeGeometry(0.105, 0.048, 4), mats.gold);
    roof.rotation.y = Math.PI / 4;
    roof.scale.set(1.2, 1, 0.65);
    roof.position.y = topY + 0.165;
    root.add(roof);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Ketubah / Relief Plaque / Hamsa / General Judaica Shrine
  const topY = buildGraniteBlockBase(root, 0.15, 0.034, 0.09, mats, true);
  const tablet = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.21, 0.028), mats.primary);
  tablet.position.y = topY + 0.105;
  tablet.castShadow = true;
  root.add(tablet);

  const arch = new THREE.Mesh(new THREE.TorusGeometry(0.062, 0.008, 8, 22, Math.PI), mats.gold);
  arch.position.set(0, topY + 0.155, 0.015);
  root.add(arch);

  const star = buildStarOfDavid(0.022, 0.006, mats.gold);
  star.position.set(0, topY + 0.165, 0.018);
  root.add(star);

  // Decorative relief cityscape / motifs across lower half
  for (let i = -2; i <= 2; i++) {
    const h = 0.035 + rand() * 0.025;
    const b = new THREE.Mesh(new THREE.BoxGeometry(0.024, h, 0.014), i % 2 === 0 ? mats.goldAntique : mats.secondary);
    b.position.set(i * 0.027, topY + 0.045 + h * 0.5, 0.016);
    root.add(b);
  }

  return fitGroupToDimensions(root, product.dimensions_cm);
}

/* ============================================================================
   4. STYLIZED FRANK MEISLER HUMAN FIGURES (Jewish Figures & Klezmer Musicians)
   ============================================================================ */
export function buildStylizedPerson(mats, opts = {}) {
  const {
    hasHat = true,
    hasCrown = false,
    tilt = 0,
    coatMat = mats.primary,
    accentMat = mats.gold,
    armPose = 'normal',
  } = opts;

  const fig = new THREE.Group();

  // Boots / stance
  for (const dir of [-1, 1]) {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.016, 0.095, 10), mats.obsidianBack);
    leg.position.set(dir * 0.022, 0.048, 0);
    fig.add(leg);
  }

  // Flowing Frank Meisler sculpted coat / kaftan (faceted conical cylinder)
  const coat = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.052, 0.145, 12), coatMat);
  coat.position.y = 0.145;
  coat.castShadow = true;
  fig.add(coat);

  // Golden sash / collar waistcoat detail
  const sash = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.041, 0.022, 12), accentMat);
  sash.position.y = 0.135;
  fig.add(sash);

  // Sculpted shoulders & head
  const shoulders = new THREE.Mesh(new THREE.CapsuleGeometry(0.018, 0.056, 6, 10), coatMat);
  shoulders.rotation.z = Math.PI / 2;
  shoulders.position.y = 0.215;
  fig.add(shoulders);

  const head = new THREE.Mesh(new THREE.SphereGeometry(0.026, 14, 12), mats.secondary);
  head.scale.set(0.92, 1.08, 0.95);
  head.position.set(0, 0.256, 0.004);
  head.castShadow = true;
  fig.add(head);

  if (hasCrown) {
    const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.021, 0.022, 8), mats.gold);
    crown.position.set(0, 0.285, 0.004);
    fig.add(crown);
  } else if (hasHat) {
    // Classic wide-brimmed Hasidic / Klezmer hat
    const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.046, 0.046, 0.005, 16), mats.obsidianBack);
    brim.position.set(0, 0.275, 0.002);
    fig.add(brim);
    const hatTop = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.028, 0.026, 14), mats.obsidianBack);
    hatTop.position.set(0, 0.290, 0.002);
    fig.add(hatTop);
  }

  // Arms positioned for expressive pose
  const leftArm = new THREE.Mesh(new THREE.CapsuleGeometry(0.011, 0.068, 6, 8), coatMat);
  const rightArm = new THREE.Mesh(new THREE.CapsuleGeometry(0.011, 0.068, 6, 8), coatMat);
  if (armPose === 'raised') {
    leftArm.position.set(-0.046, 0.232, 0.018);
    leftArm.rotation.z = 0.72;
    rightArm.position.set(0.046, 0.232, 0.018);
    rightArm.rotation.z = -0.72;
  } else if (armPose === 'instrument') {
    leftArm.position.set(-0.042, 0.195, 0.032);
    leftArm.rotation.x = -0.75;
    leftArm.rotation.z = 0.22;
    rightArm.position.set(0.042, 0.195, 0.032);
    rightArm.rotation.x = -0.68;
    rightArm.rotation.z = -0.22;
  } else {
    leftArm.position.set(-0.048, 0.175, 0.008);
    leftArm.rotation.z = 0.18;
    rightArm.position.set(0.048, 0.175, 0.012);
    rightArm.rotation.z = -0.25;
    rightArm.rotation.x = -0.35;
  }
  fig.add(leftArm, rightArm);

  fig.rotation.z = tilt;
  return fig;
}

export function buildJewishFigureModel(product) {
  const rand = makeRand(product.id || 1);
  const mats = getSculptureMaterials(product);
  const name = (product.name || '').toLowerCase();
  const root = new THREE.Group();

  const topY = buildGraniteBlockBase(root, 0.14, 0.034, 0.12, mats, false);

  // Kindertransport / Trains to Life (Berlin, London, Hamburg) — group of children with suitcases + train tracks
  if (name.includes('train') || name.includes('arrival') || name.includes('parting') || name.includes('поезд') || name.includes('расставан')) {
    // Metal rail tracks across granite plinth
    for (const rz of [-0.025, 0.025]) {
      const rail = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.006, 0.006), mats.goldAntique);
      rail.position.set(0, topY + 0.003, rz);
      root.add(rail);
    }
    const poses = [[-0.06, 0.85], [-0.015, 0.96], [0.035, 0.78], [0.075, 0.68]];
    for (const [px, sc] of poses) {
      const child = buildStylizedPerson(mats, { hasHat: sc > 0.82, coatMat: mats.primary });
      child.scale.setScalar(sc * 0.72);
      child.position.set(px, topY, (rand() - 0.5) * 0.02);
      root.add(child);
    }
    const suitcase = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.026, 0.014), mats.gold);
    suitcase.position.set(0.01, topY + 0.013, 0.038);
    root.add(suitcase);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Fiddler on the Roof — pitched roof gable beneath violinist!
  if (name.includes('fiddler') || name.includes('скрипач')) {
    const roof = new THREE.Mesh(new THREE.ConeGeometry(0.085, 0.068, 4), mats.bronzeDark);
    roof.rotation.y = Math.PI / 4;
    roof.position.y = topY + 0.034;
    root.add(roof);
    const fig = buildStylizedPerson(mats, { hasHat: true, armPose: 'instrument', tilt: 0.06 });
    fig.position.y = topY + 0.062;
    root.add(fig);
    const violin = new THREE.Mesh(new THREE.CapsuleGeometry(0.014, 0.042, 6, 10), mats.gold);
    violin.position.set(-0.028, topY + 0.278, 0.036);
    violin.rotation.z = 0.55;
    root.add(violin);
    const bow = new THREE.Mesh(new THREE.CylinderGeometry(0.002, 0.002, 0.095, 6), mats.silver);
    bow.position.set(0.01, topY + 0.278, 0.046);
    bow.rotation.z = -0.65;
    root.add(bow);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // King David with golden harp
  if (name.includes('david') || name.includes('давид')) {
    const fig = buildStylizedPerson(mats, { hasHat: false, hasCrown: true, armPose: 'instrument' });
    fig.position.y = topY;
    root.add(fig);
    const harpArc = new THREE.Mesh(new THREE.TorusGeometry(0.045, 0.006, 8, 18, Math.PI * 1.25), mats.gold);
    harpArc.position.set(0.038, topY + 0.185, 0.035);
    root.add(harpArc);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Moses with Twin Tablets of the Law
  if (name.includes('moses') || name.includes('моисей')) {
    const fig = buildStylizedPerson(mats, { hasHat: false, armPose: 'raised' });
    fig.position.y = topY;
    root.add(fig);
    for (const dir of [-1, 1]) {
      const tab = new THREE.Mesh(new THREE.BoxGeometry(0.028, 0.056, 0.009), mats.gold);
      tab.position.set(dir * 0.017, topY + 0.255, 0.034);
      root.add(tab);
    }
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Dual figure scenes (Adam & Eve, Simchat Torah Celebration, Matchmaker)
  if (name.includes('adam') || name.includes('simchat') || name.includes('симхат') || name.includes('адам')) {
    const f1 = buildStylizedPerson(mats, { hasHat: !name.includes('adam'), armPose: 'raised', tilt: 0.08 });
    f1.position.set(-0.036, topY, 0);
    const f2 = buildStylizedPerson(mats, { hasHat: false, coatMat: mats.secondary, armPose: 'raised', tilt: -0.08 });
    f2.scale.setScalar(0.88);
    f2.position.set(0.038, topY, 0.01);
    root.add(f1, f2);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Single iconic Jewish Figure (Hasidic Dancer, Ben Gurion, Matchmaker, etc.)
  const isDancer = name.includes('danc') || name.includes('танц') || name.includes('action');
  const fig = buildStylizedPerson(mats, {
    hasHat: !name.includes('ben gurion') && !name.includes('бен-гурион'),
    armPose: isDancer ? 'raised' : 'normal',
    tilt: isDancer ? 0.14 : 0,
  });
  fig.position.y = topY;
  root.add(fig);
  return fitGroupToDimensions(root, product.dimensions_cm);
}

/* ============================================================================
   5. KLEZMER & PHILHARMONIC ORCHESTRA MUSICIANS
   ============================================================================ */
export function buildKlezmerModel(product) {
  const mats = getSculptureMaterials(product);
  const name = (product.name || '').toLowerCase();
  const root = new THREE.Group();

  const topY = buildGraniteBlockBase(root, 0.095, 0.026, 0.085, mats, false);
  const isPhilharmonic = name.includes('philharmonic') || name.includes('филармони');
  const fig = buildStylizedPerson(mats, {
    hasHat: !isPhilharmonic,
    coatMat: isPhilharmonic ? mats.obsidianBack : mats.primary,
    armPose: 'instrument',
    tilt: 0.05,
  });
  fig.position.y = topY;
  root.add(fig);

  // Bespoke Musical Instrument in gleaming gold/silver
  if (name.includes('contrabass') || name.includes('контрабас')) {
    const bass = new THREE.Mesh(new THREE.CapsuleGeometry(0.030, 0.11, 8, 12), mats.gold);
    bass.scale.set(1.15, 1, 0.55);
    bass.position.set(0.036, topY + 0.135, 0.038);
    bass.rotation.z = -0.18;
    root.add(bass);
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.005, 0.006, 0.12, 8), mats.goldAntique);
    neck.position.set(0.022, topY + 0.24, 0.038);
    neck.rotation.z = -0.18;
    root.add(neck);
  } else if (name.includes('sax') || name.includes('саксофон')) {
    const tube = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.009, 0.095, 10), mats.gold);
    tube.position.set(0.015, topY + 0.175, 0.042);
    tube.rotation.x = 0.25;
    root.add(tube);
    const bell = new THREE.Mesh(new THREE.ConeGeometry(0.020, 0.035, 12), mats.gold);
    bell.position.set(0.022, topY + 0.145, 0.056);
    bell.rotation.x = -0.6;
    root.add(bell);
  } else if (name.includes('tromb') || name.includes('тромбон')) {
    const slide = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.15, 8), mats.gold);
    slide.rotation.x = Math.PI / 2 - 0.18;
    slide.position.set(0.012, topY + 0.228, 0.072);
    root.add(slide);
    const bell = new THREE.Mesh(new THREE.ConeGeometry(0.022, 0.036, 12), mats.gold);
    bell.rotation.x = -Math.PI / 2;
    bell.position.set(-0.008, topY + 0.236, 0.068);
    root.add(bell);
  } else if (name.includes('trumpet') || name.includes('труб') || name.includes('clarinet') || name.includes('кларнет') || name.includes('flut') || name.includes('флейт')) {
    const isFlute = name.includes('flut') || name.includes('флейт');
    const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.0045, 0.007, 0.11, 10), mats.gold);
    if (isFlute) {
      pipe.rotation.z = Math.PI / 2 - 0.12;
      pipe.position.set(0.035, topY + 0.242, 0.036);
    } else {
      pipe.rotation.x = Math.PI / 2 - 0.25;
      pipe.position.set(0, topY + 0.225, 0.062);
    }
    root.add(pipe);
  } else if (name.includes('drum') || name.includes('барабан') || name.includes('percussion')) {
    const drum = new THREE.Mesh(new THREE.CylinderGeometry(0.044, 0.044, 0.046, 18), mats.gold);
    drum.rotation.x = Math.PI / 2;
    drum.position.set(0, topY + 0.125, 0.055);
    root.add(drum);
  } else if (name.includes('accordion') || name.includes('аккордеон')) {
    const bellows = new THREE.Mesh(new THREE.BoxGeometry(0.072, 0.056, 0.036), mats.gold);
    bellows.position.set(0, topY + 0.182, 0.042);
    root.add(bellows);
  } else if (name.includes('pian') || name.includes('пиан')) {
    const piano = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.09, 0.065), mats.obsidianBack);
    piano.position.set(0, topY + 0.09, 0.065);
    root.add(piano);
    const keys = new THREE.Mesh(new THREE.BoxGeometry(0.088, 0.008, 0.024), mats.silver);
    keys.position.set(0, topY + 0.138, 0.045);
    root.add(keys);
  } else if (name.includes('sousa') || name.includes('сузафон') || name.includes('tuba')) {
    const coil = new THREE.Mesh(new THREE.TorusGeometry(0.042, 0.011, 10, 20), mats.gold);
    coil.position.set(0, topY + 0.195, 0.025);
    root.add(coil);
    const bell = new THREE.Mesh(new THREE.ConeGeometry(0.034, 0.042, 14), mats.gold);
    bell.position.set(-0.022, topY + 0.275, 0.028);
    bell.rotation.x = 0.5;
    root.add(bell);
  } else if (name.includes('guitar') || name.includes('гитар') || name.includes('balalaika') || name.includes('балалайк')) {
    const isBala = name.includes('balalaika') || name.includes('балалайк');
    const body = isBala
      ? new THREE.Mesh(new THREE.ConeGeometry(0.036, 0.062, 3), mats.gold)
      : new THREE.Mesh(new THREE.CapsuleGeometry(0.022, 0.044, 6, 10), mats.gold);
    body.position.set(0.008, topY + 0.165, 0.042);
    body.rotation.z = -0.55;
    root.add(body);
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.0045, 0.085, 8), mats.silver);
    neck.position.set(-0.028, topY + 0.215, 0.042);
    neck.rotation.z = 0.85;
    root.add(neck);
  } else {
    // Fiddler / Violinist (signature Frank Meisler Klezmer!)
    const violin = new THREE.Mesh(new THREE.CapsuleGeometry(0.015, 0.044, 6, 10), mats.gold);
    violin.position.set(-0.024, topY + 0.218, 0.038);
    violin.rotation.z = 0.52;
    root.add(violin);
    const bow = new THREE.Mesh(new THREE.CylinderGeometry(0.002, 0.002, 0.095, 6), mats.silver);
    bow.position.set(0.014, topY + 0.215, 0.048);
    bow.rotation.z = -0.68;
    root.add(bow);
  }

  return fitGroupToDimensions(root, product.dimensions_cm);
}
