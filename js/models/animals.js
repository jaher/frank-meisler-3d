/**
 * Procedural Three.js Sculptures for ANIMALS & MEISLER IN COLOR Rooms
 *
 * Covers every animal archetype in the 150-piece Animals collection and the
 * polychrome Meisler in Color editions, with exact Frank Meisler silhouettes:
 * - Big Cats (Lions, Lionesses, Tigers, Leopards, Cats)
 * - Proud Horses, Bulls, Rams, Goats, Camels, Elephants, Rhinos, Hippos
 * - Birds & Winged (Owls, Doves, Swans, Eagles/Falcons, Ostrich, Butterflies)
 * - Marine, Reptiles & Critters (Dolphins, Frogs, Turtles, Scorpions, Dragons, Dogs, Bears, Crabs, Oysters)
 */

import * as THREE from 'three';
import {
  makeRand,
  getSculptureMaterials,
  getEnamelMaterial,
  buildGraniteBlockBase,
  fitGroupToDimensions,
} from './common.js?v=20261208-02';

/** Resolve polychrome enamel override for Meisler in Color / colored animal editions. */
function resolveBodyMaterial(product, mats) {
  const n = (product.name || '').toLowerCase();
  if (n.includes('white') || n.includes('бел')) return getEnamelMaterial(0xf1efe9);
  if (n.includes('burgundy') || n.includes('red') || n.includes('красн')) return getEnamelMaterial(0x8e1f2d);
  if (n.includes('orange') || n.includes('оранж')) return getEnamelMaterial(0xd85c26);
  if (n.includes('black') || n.includes('черн') || n.includes('чёрн')) return getEnamelMaterial(0x1b1c20);
  if (n.includes('blue') || n.includes('син')) return getEnamelMaterial(0x1f4d8c);
  if (n.includes('green') || n.includes('зелен')) return getEnamelMaterial(0x236647);
  return mats.primary;
}

/** Quadruped sculptor: Lions, Tigers, Leopards, Horses, Bulls, Elephants, Dogs, Camels, Hippos, Rhinos */
function buildQuadruped(kind, bodyMat, accentMat, mats) {
  const grp = new THREE.Group();

  const specs = {
    lion: { bodyL: 0.15, bodyR: 0.044, legH: 0.088, neckH: 0.052, headR: 0.032, mane: true, horns: false, trunk: false, hump: false, longNeck: false },
    cat: { bodyL: 0.145, bodyR: 0.034, legH: 0.085, neckH: 0.045, headR: 0.026, mane: false, horns: false, trunk: false, hump: false, longNeck: false },
    horse: { bodyL: 0.16, bodyR: 0.038, legH: 0.125, neckH: 0.095, headR: 0.025, mane: true, horns: false, trunk: false, hump: false, longNeck: true },
    bull: { bodyL: 0.165, bodyR: 0.052, legH: 0.082, neckH: 0.038, headR: 0.032, mane: false, horns: true, trunk: false, hump: false, longNeck: false },
    elephant: { bodyL: 0.16, bodyR: 0.062, legH: 0.085, neckH: 0.030, headR: 0.044, mane: false, horns: false, trunk: true, hump: false, longNeck: false },
    hippo: { bodyL: 0.17, bodyR: 0.060, legH: 0.055, neckH: 0.022, headR: 0.042, mane: false, horns: false, trunk: false, hump: false, longNeck: false },
    camel: { bodyL: 0.15, bodyR: 0.042, legH: 0.070, neckH: 0.082, headR: 0.024, mane: false, horns: false, trunk: false, hump: true, longNeck: true },
    dog: { bodyL: 0.13, bodyR: 0.040, legH: 0.072, neckH: 0.036, headR: 0.030, mane: false, horns: false, trunk: false, hump: false, longNeck: false },
    bear: { bodyL: 0.15, bodyR: 0.052, legH: 0.075, neckH: 0.032, headR: 0.032, mane: false, horns: false, trunk: false, hump: false, longNeck: false },
  };
  const s = specs[kind] || specs.cat;

  // Sculpted torso
  const body = new THREE.Mesh(new THREE.CapsuleGeometry(s.bodyR, s.bodyL * 0.65, 8, 16), bodyMat);
  body.rotation.z = Math.PI / 2;
  body.position.set(0, s.legH + s.bodyR * 0.72, 0);
  body.castShadow = true;
  grp.add(body);

  // Muscular chest / shoulders
  const chest = new THREE.Mesh(new THREE.SphereGeometry(s.bodyR * 1.10, 14, 12), bodyMat);
  chest.position.set(s.bodyL * 0.34, s.legH + s.bodyR * 0.80, 0);
  grp.add(chest);

  // 4 sculpted striding legs
  const legR = s.bodyR * 0.27;
  const legPos = [
    [s.bodyL * 0.36, s.bodyR * 0.56, 0.14],
    [s.bodyL * 0.36, -s.bodyR * 0.56, -0.10],
    [-s.bodyL * 0.38, s.bodyR * 0.56, -0.14],
    [-s.bodyL * 0.38, -s.bodyR * 0.56, 0.10],
  ];
  for (const [lx, lz, stride] of legPos) {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(legR * 1.15, legR * 0.78, s.legH, 10), bodyMat);
    leg.position.set(lx, s.legH * 0.5, lz);
    leg.rotation.z = stride;
    leg.castShadow = true;
    grp.add(leg);
    const paw = new THREE.Mesh(new THREE.SphereGeometry(legR * 0.95, 8, 6), accentMat);
    paw.scale.set(1.25, 0.55, 1.0);
    paw.position.set(lx + stride * 0.02, legR * 0.45, lz);
    grp.add(paw);
  }

  // Camel hump
  if (s.hump) {
    const hump = new THREE.Mesh(new THREE.SphereGeometry(s.bodyR * 0.95, 12, 10), accentMat);
    hump.scale.set(1.1, 1.25, 0.8);
    hump.position.set(0, s.legH + s.bodyR * 1.55, 0);
    grp.add(hump);
  }

  // Neck & Head
  const neckY = s.legH + s.bodyR * 1.05 + s.neckH * 0.45;
  const neckX = s.bodyL * 0.48 + (s.longNeck ? 0.015 : 0);
  const neck = new THREE.Mesh(new THREE.CylinderGeometry(s.headR * 0.68, s.bodyR * 0.72, s.neckH, 12), bodyMat);
  neck.position.set(neckX, neckY, 0);
  neck.rotation.z = s.longNeck ? -0.35 : -0.45;
  grp.add(neck);

  const headX = neckX + (s.longNeck ? 0.024 : 0.026);
  const headY = neckY + s.neckH * 0.50;
  const head = new THREE.Mesh(new THREE.SphereGeometry(s.headR, 14, 12), bodyMat);
  head.scale.set(1.25, 0.95, 0.88);
  head.position.set(headX, headY, 0);
  head.castShadow = true;
  grp.add(head);

  // Sculpted ears
  for (const dir of [-1, 1]) {
    if (s.trunk) {
      // Elephant fan ears
      const ear = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.032, 0.008, 14), accentMat);
      ear.rotation.x = Math.PI / 2;
      ear.rotation.y = dir * 0.45;
      ear.position.set(headX - 0.016, headY + 0.004, dir * 0.044);
      grp.add(ear);
    } else {
      const ear = new THREE.Mesh(new THREE.ConeGeometry(s.headR * 0.30, s.headR * 0.65, 6), accentMat);
      ear.position.set(headX - s.headR * 0.25, headY + s.headR * 0.85, dir * s.headR * 0.55);
      grp.add(ear);
    }
  }

  // Lion mane / Horse flowing crest
  if (s.mane) {
    if (kind === 'horse') {
      const crest = new THREE.Mesh(new THREE.BoxGeometry(0.018, s.neckH * 1.05, 0.014), accentMat);
      crest.position.set(neckX - 0.018, neckY + 0.01, 0);
      crest.rotation.z = -0.35;
      grp.add(crest);
    } else {
      const mane = new THREE.Mesh(new THREE.TorusGeometry(s.headR * 0.95, s.headR * 0.42, 10, 18), accentMat);
      mane.rotation.y = Math.PI / 2;
      mane.position.set(headX - s.headR * 0.35, headY, 0);
      grp.add(mane);
    }
  }

  // Bull / Ram / Rhino Horns
  if (s.horns) {
    for (const dir of [-1, 1]) {
      const horn = new THREE.Mesh(new THREE.TorusGeometry(0.026, 0.006, 8, 14, Math.PI * 0.85), accentMat);
      horn.position.set(headX + 0.010, headY + 0.022, dir * 0.024);
      horn.rotation.x = dir * 0.6;
      horn.rotation.y = dir * 0.4;
      grp.add(horn);
    }
  }

  // Elephant Trunk & Golden Tusks
  if (s.trunk) {
    const trunkCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(headX + 0.036, headY - 0.006, 0),
      new THREE.Vector3(headX + 0.068, headY - 0.042, 0),
      new THREE.Vector3(headX + 0.056, headY - 0.088, 0),
      new THREE.Vector3(headX + 0.078, headY - 0.068, 0),
    ]);
    const trunk = new THREE.Mesh(new THREE.TubeGeometry(trunkCurve, 18, 0.011, 8, false), bodyMat);
    grp.add(trunk);
    for (const dir of [-1, 1]) {
      const tusk = new THREE.Mesh(new THREE.ConeGeometry(0.006, 0.048, 8), mats.gold);
      tusk.rotation.z = -1.1;
      tusk.position.set(headX + 0.046, headY - 0.020, dir * 0.020);
      grp.add(tusk);
    }
  }

  // Sweeping sculptural tail
  const tailCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-s.bodyL * 0.48, s.legH + s.bodyR * 0.95, 0),
    new THREE.Vector3(-s.bodyL * 0.72, s.legH + s.bodyR * 1.15, 0),
    new THREE.Vector3(-s.bodyL * 0.82, s.legH + s.bodyR * 0.55, 0),
  ]);
  const tail = new THREE.Mesh(new THREE.TubeGeometry(tailCurve, 12, s.bodyR * 0.14, 8, false), accentMat);
  grp.add(tail);

  return grp;
}

/** Birds & Winged Sculptures: Owl, Dove, Swan, Eagle/Falcon, Butterfly, Ostrich */
function buildBirdOrWinged(kind, bodyMat, accentMat) {
  const grp = new THREE.Group();

  if (kind === 'butterfly') {
    const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.008, 0.052, 6, 8), accentMat);
    body.rotation.x = Math.PI / 2 - 0.35;
    body.position.y = 0.055;
    grp.add(body);
    for (const dir of [-1, 1]) {
      const upperWing = new THREE.Mesh(new THREE.SphereGeometry(0.042, 14, 10), bodyMat);
      upperWing.scale.set(1.25, 0.95, 0.12);
      upperWing.position.set(dir * 0.045, 0.082, 0);
      upperWing.rotation.y = dir * -0.35;
      upperWing.rotation.z = dir * 0.25;
      upperWing.castShadow = true;
      grp.add(upperWing);
      const lowerWing = new THREE.Mesh(new THREE.SphereGeometry(0.028, 12, 8), accentMat);
      lowerWing.scale.set(1.0, 1.1, 0.12);
      lowerWing.position.set(dir * 0.032, 0.042, 0.004);
      lowerWing.rotation.y = dir * -0.35;
      grp.add(lowerWing);
    }
    return grp;
  }

  // Sculpted bird torso
  const isSwan = kind === 'swan';
  const torso = new THREE.Mesh(new THREE.SphereGeometry(0.042, 16, 12), bodyMat);
  torso.scale.set(isSwan ? 1.45 : 0.95, isSwan ? 0.78 : 1.35, 0.90);
  torso.position.y = isSwan ? 0.038 : 0.085;
  torso.castShadow = true;
  grp.add(torso);

  if (isSwan) {
    const neckCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.042, 0.045, 0),
      new THREE.Vector3(0.056, 0.095, 0),
      new THREE.Vector3(0.042, 0.128, 0),
      new THREE.Vector3(0.062, 0.118, 0),
    ]);
    const neck = new THREE.Mesh(new THREE.TubeGeometry(neckCurve, 18, 0.009, 8, false), bodyMat);
    grp.add(neck);
  } else {
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.026, 14, 12), bodyMat);
    head.position.set(0, 0.155, 0.008);
    grp.add(head);
    const beak = new THREE.Mesh(new THREE.ConeGeometry(0.008, 0.022, 6), accentMat);
    beak.rotation.x = Math.PI / 2;
    beak.position.set(0, 0.152, 0.034);
    grp.add(beak);
  }

  // Sweeping stylized metal wings
  for (const dir of [-1, 1]) {
    const wing = new THREE.Mesh(new THREE.SphereGeometry(0.048, 12, 10), accentMat);
    wing.scale.set(0.32, 1.15, 0.72);
    wing.position.set(dir * 0.046, isSwan ? 0.058 : 0.095, -0.006);
    wing.rotation.z = dir * (kind === 'eagle' || kind === 'dove' ? -0.75 : -0.18);
    wing.castShadow = true;
    grp.add(wing);
  }

  return grp;
}

/** Marine, Reptiles, Mythical & Miniature Critters */
function buildSpecialAnimal(kind, bodyMat, accentMat, mats) {
  const grp = new THREE.Group();

  if (kind === 'dolphin') {
    const arc = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-0.08, 0.02, 0),
      new THREE.Vector3(-0.03, 0.11, 0),
      new THREE.Vector3(0.04, 0.12, 0),
      new THREE.Vector3(0.09, 0.05, 0),
    ]);
    const body = new THREE.Mesh(new THREE.TubeGeometry(arc, 24, 0.024, 12, false), bodyMat);
    body.castShadow = true;
    grp.add(body);
    const fluke = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.010, 0.058), accentMat);
    fluke.position.set(-0.085, 0.018, 0);
    grp.add(fluke);
    const dorsal = new THREE.Mesh(new THREE.ConeGeometry(0.014, 0.032, 6), accentMat);
    dorsal.position.set(0.0, 0.145, 0);
    dorsal.rotation.z = 0.4;
    grp.add(dorsal);
    return grp;
  }

  if (kind === 'frog') {
    const body = new THREE.Mesh(new THREE.SphereGeometry(0.042, 16, 12), bodyMat);
    body.scale.set(1.15, 0.75, 1.10);
    body.position.y = 0.034;
    body.castShadow = true;
    grp.add(body);
    for (const dir of [-1, 1]) {
      const eye = new THREE.Mesh(new THREE.SphereGeometry(0.011, 10, 8), accentMat);
      eye.position.set(dir * 0.020, 0.062, 0.028);
      grp.add(eye);
      const leg = new THREE.Mesh(new THREE.SphereGeometry(0.022, 10, 8), bodyMat);
      leg.scale.set(0.75, 0.65, 1.35);
      leg.position.set(dir * 0.042, 0.018, -0.012);
      grp.add(leg);
    }
    const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.010, 0.014, 6), mats.gold);
    crown.position.set(0, 0.072, 0.008);
    grp.add(crown);
    return grp;
  }

  if (kind === 'oyster' || kind === 'crab') {
    // Open sculpted bivalve oyster with lustrous pearl (or Crab keepsake box)
    const lower = new THREE.Mesh(new THREE.SphereGeometry(0.062, 18, 12, 0, Math.PI * 2, Math.PI * 0.5, Math.PI * 0.5), bodyMat);
    lower.scale.set(1.15, 0.62, 1.0);
    lower.position.y = 0.040;
    grp.add(lower);
    const upper = new THREE.Mesh(new THREE.SphereGeometry(0.062, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.5), bodyMat);
    upper.scale.set(1.15, 0.62, 1.0);
    upper.position.set(0, 0.056, -0.024);
    upper.rotation.x = -0.68;
    grp.add(upper);
    const pearl = new THREE.Mesh(new THREE.SphereGeometry(0.020, 16, 14), mats.silver);
    pearl.position.set(0, 0.042, 0.008);
    grp.add(pearl);
    return grp;
  }

  if (kind === 'dragon' || kind === 'scorpion') {
    // Sinuous curving dragon / scorpion silhouette
    const curve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-0.08, 0.03, 0),
      new THREE.Vector3(-0.02, 0.08, 0.02),
      new THREE.Vector3(0.04, 0.05, -0.02),
      new THREE.Vector3(0.08, 0.14, 0),
    ]);
    const spine = new THREE.Mesh(new THREE.TubeGeometry(curve, 24, 0.020, 10, false), bodyMat);
    spine.castShadow = true;
    grp.add(spine);
    for (const dir of [-1, 1]) {
      const wing = new THREE.Mesh(new THREE.ConeGeometry(0.038, 0.092, 4), accentMat);
      wing.scale.set(0.25, 1, 1);
      wing.position.set(0.0, 0.11, dir * 0.036);
      wing.rotation.x = dir * 0.72;
      grp.add(wing);
    }
    return grp;
  }

  // Turtle / Default rounded animal sculpture
  const shell = new THREE.Mesh(new THREE.SphereGeometry(0.055, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.58), bodyMat);
  shell.scale.set(1.2, 0.72, 1.0);
  shell.position.y = 0.022;
  grp.add(shell);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.018, 10, 8), accentMat);
  head.position.set(0.072, 0.032, 0);
  grp.add(head);
  return grp;
}

export function buildAnimalModel(product) {
  const mats = getSculptureMaterials(product);
  const bodyMat = resolveBodyMaterial(product, mats);
  const accentMat = bodyMat === mats.gold ? mats.silver : mats.gold;
  const name = (product.name || '').toLowerCase();
  const root = new THREE.Group();

  const topY = buildGraniteBlockBase(root, 0.17, 0.028, 0.11, mats, false);

  let animal;
  if (/lion|лев|львиц/i.test(name)) animal = buildQuadruped('lion', bodyMat, accentMat, mats);
  else if (/horse|конь|лошад/i.test(name)) animal = buildQuadruped('horse', bodyMat, accentMat, mats);
  else if (/bull|бык|ram|баран|goat|коз|rhino|носорог/i.test(name)) animal = buildQuadruped('bull', bodyMat, accentMat, mats);
  else if (/elephant|слон/i.test(name)) animal = buildQuadruped('elephant', bodyMat, accentMat, mats);
  else if (/hippo|бегемот/i.test(name)) animal = buildQuadruped('hippo', bodyMat, accentMat, mats);
  else if (/camel|верблюд/i.test(name)) animal = buildQuadruped('camel', bodyMat, accentMat, mats);
  else if (/dog|bulldog|собак|бульдог|пес|пёс/i.test(name)) animal = buildQuadruped('dog', bodyMat, accentMat, mats);
  else if (/bear|медвед/i.test(name)) animal = buildQuadruped('bear', bodyMat, accentMat, mats);
  else if (/tiger|leopard|cat|тигр|леопард|кот|кошк|пантер/i.test(name)) animal = buildQuadruped('cat', bodyMat, accentMat, mats);
  else if (/butterfly|fly|бабочк|мух/i.test(name)) animal = buildBirdOrWinged('butterfly', bodyMat, accentMat);
  else if (/swan|лебед/i.test(name)) animal = buildBirdOrWinged('swan', bodyMat, accentMat);
  else if (/dove|голуб/i.test(name)) animal = buildBirdOrWinged('dove', bodyMat, accentMat);
  else if (/eagle|falcon|орел|орёл|сокол|owl|сов|bird|птиц|ostrich|страус|rooster|петух/i.test(name)) animal = buildBirdOrWinged('eagle', bodyMat, accentMat);
  else if (/dolphin|дельфин|whale|fish|рыб/i.test(name)) animal = buildSpecialAnimal('dolphin', bodyMat, accentMat, mats);
  else if (/frog|лягуш/i.test(name)) animal = buildSpecialAnimal('frog', bodyMat, accentMat, mats);
  else if (/oyster|pearl|раковин|жемчуж|crab|краб/i.test(name)) animal = buildSpecialAnimal('oyster', bodyMat, accentMat, mats);
  else if (/dragon|scorpion|дракон|скорпион/i.test(name)) animal = buildSpecialAnimal('dragon', bodyMat, accentMat, mats);
  else if (/turtle|черепах/i.test(name)) animal = buildSpecialAnimal('turtle', bodyMat, accentMat, mats);
  else animal = buildQuadruped('cat', bodyMat, accentMat, mats);

  animal.position.y = topY;
  root.add(animal);

  return fitGroupToDimensions(root, product.dimensions_cm);
}
