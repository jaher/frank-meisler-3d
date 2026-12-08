/**
 * Procedural Three.js Sculptures for:
 * - PROFESSIONS & HOBBIES (Chess, Sports, Medical, Legal, Fishing, Cycling, Executive)
 * - UNIVERSAL SCULPTURES (Picasso, Van Gogh, Dali, Rembrandt, Freud, Einstein, City Spheres, Concerto, Columbus)
 * - NEW COLLECTIONS: MODERN, GULF, MEISLER IN COLOR (wall art reliefs, Concrete Spheres, Sheikh Zayed, Emirates Sphere)
 * - SPECIAL PROJECTS (Kazakhstan Sphere, Dedication Plaque, Monumental Commissions)
 */

import * as THREE from 'three';
import {
  makeRand,
  getSculptureMaterials,
  getEnamelMaterial,
  buildSteppedHexBase,
  buildGraniteBlockBase,
  fitGroupToDimensions,
} from './common.js?v=20261208-03';
import { buildCitySphereGlobe } from './jerusalem.js?v=20261208-03';
import { buildStylizedPerson } from './judaica.js?v=20261208-03';
import { buildAnimalModel } from './animals.js?v=20261208-03';

/** Build any City Sphere (Moscow, Samara, Kazakhstan, Emirates, Concrete) */
function buildWorldCitySphere(product, mats, rand) {
  const root = new THREE.Group();
  const name = (product.name || '').toLowerCase();
  const isConcrete = name.includes('concrete') || name.includes('бетон');
  const isBlack = name.includes('black') || name.includes('черн');

  const h = (product.dimensions_cm?.height || 36) / 100;
  const w = (product.dimensions_cm?.width || 28) / 100;
  const topY = buildSteppedHexBase(root, w * 0.48, h * 0.30, 3, mats);
  const sphereR = (h - topY) * 0.49;

  const sphereMats = isConcrete
    ? {
        ...mats,
        primary: isBlack ? mats.graniteGrey : mats.concrete,
        secondary: isBlack ? mats.goldAntique : mats.silverSatin,
        accent: mats.pewter,
      }
    : mats;

  const globe = buildCitySphereGlobe(sphereR, sphereMats, rand, 1.05);
  globe.position.y = topY + sphereR * 0.90;

  // Spire accent for Gulf / Emirates (tall tapering minaret/Burj spire) or Moscow onion dome
  if (name.includes('emirates') || name.includes('эмират') || name.includes('kazakh') || name.includes('казах')) {
    const spire = new THREE.Mesh(new THREE.ConeGeometry(sphereR * 0.08, sphereR * 0.45, 8), mats.gold);
    spire.position.y = sphereR * 1.18;
    globe.add(spire);
  }

  root.add(globe);
  root.userData.revolveTarget = globe;
  return root;
}

/** Framed Wall Art Reliefs (Metal Horse on Metal, Metal Lioness on Metal, Columbus Panel, Herzl Plaque) */
function buildWallReliefArt(product, mats, rand) {
  const root = new THREE.Group();
  const pw = 0.55;
  const ph = 0.55;
  const bar = 0.022;

  // Matte-black shadowbox frame
  const top = new THREE.Mesh(new THREE.BoxGeometry(pw, bar, 0.036), mats.frameBlack);
  top.position.y = ph * 0.5 - bar * 0.5;
  const bot = new THREE.Mesh(new THREE.BoxGeometry(pw, bar, 0.036), mats.frameBlack);
  bot.position.y = -ph * 0.5 + bar * 0.5;
  const left = new THREE.Mesh(new THREE.BoxGeometry(bar, ph - bar * 2, 0.036), mats.frameBlack);
  left.position.x = -pw * 0.5 + bar * 0.5;
  const right = new THREE.Mesh(new THREE.BoxGeometry(bar, ph - bar * 2, 0.036), mats.frameBlack);
  right.position.x = pw * 0.5 - bar * 0.5;
  root.add(top, bot, left, right);

  // Brushed metallic wall plate
  const plate = new THREE.Mesh(new THREE.BoxGeometry(pw - bar * 2, ph - bar * 2, 0.012), mats.silverSatin);
  plate.position.z = -0.004;
  root.add(plate);

  // High-relief sculptural gold & bronze silhouette centered on plate
  const name = (product.name || '').toLowerCase();
  if (/horse|lion|конь|львиц/i.test(name)) {
    const relief = new THREE.Mesh(new THREE.CapsuleGeometry(0.085, 0.14, 8, 14), mats.gold);
    relief.rotation.z = Math.PI / 2 - 0.18;
    relief.scale.set(1, 1, 0.25);
    relief.position.set(0, 0.02, 0.015);
    root.add(relief);
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.055, 12, 10), mats.goldAntique);
    head.scale.set(1.2, 1, 0.35);
    head.position.set(0.11, 0.09, 0.020);
    root.add(head);
  } else {
    // Monumental historical relief (Columbus Santa Maria / Herzl / Wall Art)
    for (let i = 0; i < 7; i++) {
      const rx = ((i - 3) / 3) * 0.16;
      const rh = 0.09 + rand() * 0.12;
      const block = new THREE.Mesh(
        new THREE.BoxGeometry(0.055, rh, 0.025 + rand() * 0.02),
        i % 2 === 0 ? mats.gold : mats.bronze
      );
      block.position.set(rx, -0.06 + rh * 0.5, 0.015);
      root.add(block);
    }
    const sail = new THREE.Mesh(new THREE.SphereGeometry(0.12, 14, 10, 0, Math.PI, 0, Math.PI), mats.gold);
    sail.scale.set(1.1, 1.2, 0.22);
    sail.position.set(0, 0.05, 0.022);
    root.add(sail);
  }

  return root;
}

/** Professions & Hobbies Sculptures */
export function buildProfessionModel(product) {
  const mats = getSculptureMaterials(product);
  const name = (product.name || '').toLowerCase();
  const root = new THREE.Group();

  const topY = buildGraniteBlockBase(root, 0.17, 0.032, 0.13, mats, false);

  // Chess Players (twin seated figures flanking a gold & obsidian chess board)
  if (name.includes('chess') || name.includes('шахмат')) {
    const board = new THREE.Mesh(new THREE.BoxGeometry(0.088, 0.012, 0.088), mats.gold);
    board.position.set(0, topY + 0.085, 0);
    root.add(board);
    const ped = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.026, 0.085, 12), mats.granite);
    ped.position.y = topY + 0.042;
    root.add(ped);
    for (const dir of [-1, 1]) {
      const player = buildStylizedPerson(mats, { hasHat: false, coatMat: dir < 0 ? mats.primary : mats.secondary });
      player.scale.setScalar(0.75);
      player.position.set(dir * 0.068, topY, 0);
      player.rotation.y = dir * -Math.PI * 0.5;
      root.add(player);
    }
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Cyclist (stylized bicycle wheels + frame + rider)
  if (name.includes('cycl') || name.includes('велосипед')) {
    for (const wx of [-0.065, 0.065]) {
      const wheel = new THREE.Mesh(new THREE.TorusGeometry(0.045, 0.0055, 8, 22), mats.gold);
      wheel.position.set(wx, topY + 0.048, 0);
      root.add(wheel);
    }
    const frame = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.010, 0.010), mats.silver);
    frame.position.set(0, topY + 0.088, 0);
    root.add(frame);
    const rider = buildStylizedPerson(mats, { hasHat: false, tilt: -0.22 });
    rider.scale.setScalar(0.82);
    rider.position.set(-0.01, topY + 0.062, 0);
    root.add(rider);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Two-player sports (Football, Basketball, Tennis, Balancing Act)
  if (name.includes('players') || name.includes('футбол') || name.includes('баскетбол')) {
    for (const dir of [-1, 1]) {
      const p = buildStylizedPerson(mats, { hasHat: false, coatMat: dir < 0 ? mats.primary : mats.secondary, armPose: 'raised', tilt: dir * 0.14 });
      p.scale.setScalar(0.84);
      p.position.set(dir * 0.048, topY, 0);
      root.add(p);
    }
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.022, 12, 10), mats.gold);
    ball.position.set(0, topY + (name.includes('basketball') ? 0.25 : 0.026), 0.02);
    root.add(ball);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // Single Profession / Hobby figure + bespoke prop (Golf, Hockey, Tennis, Fishing, Legal, Medical, Ski)
  const fig = buildStylizedPerson(mats, {
    hasHat: name.includes('fisher') || name.includes('рыбак') || name.includes('hunter') || name.includes('охот'),
    armPose: name.includes('legal') || name.includes('адвокат') ? 'raised' : 'instrument',
    tilt: name.includes('ski') || name.includes('лыж') || name.includes('move') ? 0.14 : 0.03,
  });
  fig.position.y = topY;
  root.add(fig);

  if (name.includes('legal') || name.includes('адвокат') || name.includes('justice')) {
    const col = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.018, 0.18, 12), mats.gold);
    col.position.set(0.056, topY + 0.09, 0);
    root.add(col);
  } else if (name.includes('hockey') || name.includes('golf') || name.includes('tennis') || name.includes('fisher') || name.includes('рыбак')) {
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.003, 0.003, 0.19, 8), mats.gold);
    shaft.position.set(0.052, topY + 0.135, 0.032);
    shaft.rotation.z = -0.35;
    root.add(shaft);
  } else if (name.includes('ski') || name.includes('лыж')) {
    for (const dir of [-1, 1]) {
      const ski = new THREE.Mesh(new THREE.BoxGeometry(0.014, 0.005, 0.18), mats.gold);
      ski.position.set(dir * 0.022, topY + 0.004, 0.01);
      root.add(ski);
    }
  } else if (name.includes('doctor') || name.includes('доктор') || name.includes('dent') || name.includes('pharm') || name.includes('executive') || name.includes('руковод')) {
    const desk = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.078, 0.056), mats.goldAntique);
    desk.position.set(0, topY + 0.039, 0.048);
    root.add(desk);
  }

  return fitGroupToDimensions(root, product.dimensions_cm);
}

/** Universal Sculptures, Modern, Gulf & Special Projects */
export function buildUniversalOrSpecialModel(product) {
  const rand = makeRand(product.id || 1);
  const mats = getSculptureMaterials(product);
  const name = (product.name || '').toLowerCase();

  // 1. World City Spheres (Moscow, Samara, Kazakhstan, Emirates, Concrete Sphere)
  if (name.includes('sphere') || name.includes('шар')) {
    return fitGroupToDimensions(buildWorldCitySphere(product, mats, rand), product.dimensions_cm);
  }

  // 2. Wall Art / Framed Relief Panels (Columbus, Metal Horse/Lioness on Metal, Wall Art)
  if (product._isWall || name.includes('colombus') || name.includes('колумб') || name.includes('on metal')) {
    return fitGroupToDimensions(buildWallReliefArt(product, mats, rand), product.dimensions_cm);
  }

  // 3. Animal-themed pieces in Modern / Color rooms (Jolly Frog, Dripping Dog, Pondering Dog, Royal Lion, Bull, Proud Horse)
  if (/frog|dog|lion|bull|horse|собак|лягуш|лев|львиц|бык|конь/i.test(name)) {
    return buildAnimalModel(product);
  }

  const root = new THREE.Group();

  // 4. Dedication Brass Plaque
  if (name.includes('dedication plaque')) {
    const plaque = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.04, 0.008), mats.gold);
    plaque.position.y = 0.02;
    plaque.rotation.x = -0.22;
    root.add(plaque);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // 5. Einstein Award (atomic electron orbital rings around central sphere)
  if (name.includes('einstein') || name.includes('эйнштейн')) {
    const topY = buildGraniteBlockBase(root, 0.16, 0.042, 0.12, mats, true);
    const core = new THREE.Mesh(new THREE.SphereGeometry(0.042, 18, 16), mats.gold);
    core.position.y = topY + 0.115;
    root.add(core);
    for (let i = 0; i < 3; i++) {
      const orbit = new THREE.Mesh(new THREE.TorusGeometry(0.088, 0.0055, 8, 32), i === 0 ? mats.gold : mats.silver);
      orbit.position.y = topY + 0.115;
      orbit.rotation.set(0.55 + i * 0.7, i * 1.05, 0.3);
      root.add(orbit);
    }
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // 6. The Concerto (sweeping sculptural musical cellist / grand cello waves — including Burgundy Red Color edition!)
  if (name.includes('concerto') || name.includes('концерт')) {
    const bodyMat = name.includes('burgundy') || name.includes('red') ? getEnamelMaterial(0x8a1c2b) : mats.primary;
    const topY = buildGraniteBlockBase(root, 0.18, 0.036, 0.12, mats, false);
    const cello = new THREE.Mesh(new THREE.CapsuleGeometry(0.048, 0.15, 8, 16), bodyMat);
    cello.scale.set(1.15, 1, 0.45);
    cello.position.set(-0.01, topY + 0.145, 0);
    cello.rotation.z = 0.14;
    cello.castShadow = true;
    root.add(cello);
    const scroll = new THREE.Mesh(new THREE.TorusGeometry(0.016, 0.005, 8, 14), mats.gold);
    scroll.position.set(-0.036, topY + 0.305, 0);
    root.add(scroll);
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.009, 0.12, 8), mats.gold);
    neck.position.set(-0.026, topY + 0.255, 0);
    neck.rotation.z = 0.14;
    root.add(neck);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // 7. City Train / Metro
  if (name.includes('train') || name.includes('метро')) {
    const topY = buildGraniteBlockBase(root, 0.22, 0.030, 0.11, mats, false);
    const loco = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.038, 0.16, 16), mats.primary);
    loco.rotation.z = Math.PI / 2;
    loco.position.set(0, topY + 0.056, 0);
    loco.castShadow = true;
    root.add(loco);
    const cab = new THREE.Mesh(new THREE.BoxGeometry(0.068, 0.088, 0.072), mats.gold);
    cab.position.set(-0.055, topY + 0.065, 0);
    root.add(cab);
    const stack = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.009, 0.038, 10), mats.gold);
    stack.position.set(0.052, topY + 0.105, 0);
    root.add(stack);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // 8. Sheikh Zayed with a Falcon (Gulf Collection)
  if (name.includes('sheikh') || name.includes('шейх')) {
    const topY = buildGraniteBlockBase(root, 0.22, 0.036, 0.16, mats, false);
    const sheikh = buildStylizedPerson(mats, { hasHat: false, coatMat: mats.silver, accentMat: mats.gold, armPose: 'instrument' });
    sheikh.position.set(-0.02, topY, 0);
    root.add(sheikh);
    // Gold Agal headring
    const agal = new THREE.Mesh(new THREE.TorusGeometry(0.025, 0.0045, 8, 16), mats.gold);
    agal.rotation.x = Math.PI / 2;
    agal.position.set(-0.02, topY + 0.276, 0.004);
    root.add(agal);
    // Golden Falcon perched on outstretched arm
    const falcon = new THREE.Mesh(new THREE.CapsuleGeometry(0.016, 0.042, 6, 10), mats.gold);
    falcon.position.set(0.058, topY + 0.225, 0.046);
    falcon.rotation.z = -0.25;
    root.add(falcon);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // 9. Modern Geometric Sculptures (Concrete Quarter-Head, Golden Quarter-Mold, Twins, Flower Girl)
  if (name.includes('quarter') || name.includes('mold')) {
    const isGold = name.includes('gold');
    const topY = buildGraniteBlockBase(root, 0.14, 0.030, 0.12, mats, false);
    const head = new THREE.Mesh(
      new THREE.SphereGeometry(0.085, 18, 14, 0, Math.PI * 1.15),
      isGold ? mats.gold : mats.concrete
    );
    head.scale.set(0.88, 1.25, 0.95);
    head.position.y = topY + 0.115;
    head.castShadow = true;
    root.add(head);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  // 10. Iconic Masters & Figures (Picasso, Van Gogh, Salvador Dali, Rembrandt, Freud, Chagall, Mother & Child, Executive)
  const topY = buildGraniteBlockBase(root, 0.18, 0.036, 0.14, mats, false);
  const fig = buildStylizedPerson(mats, {
    hasHat: name.includes('rembrandt') || name.includes('рембрандт') || name.includes('chagall') || name.includes('шагал'),
    coatMat: mats.primary,
    accentMat: mats.gold,
    armPose: /picasso|gogh|dali|rembrandt|пикассо|ван гог|дали|рембрандт/i.test(name) ? 'instrument' : 'normal',
  });
  fig.position.y = topY;
  root.add(fig);

  // Artist easel / golden palette for master painters
  if (/picasso|gogh|dali|rembrandt|chagall|пикассо|ван гог|дали|рембрандт|шагал/i.test(name)) {
    const canvasFrame = new THREE.Mesh(new THREE.BoxGeometry(0.072, 0.088, 0.008), mats.gold);
    canvasFrame.position.set(0.068, topY + 0.165, 0.025);
    canvasFrame.rotation.y = -0.35;
    root.add(canvasFrame);
    const easelLeg = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.005, 0.17, 6), mats.bronze);
    easelLeg.position.set(0.068, topY + 0.085, 0.020);
    root.add(easelLeg);
  }

  return fitGroupToDimensions(root, product.dimensions_cm);
}
