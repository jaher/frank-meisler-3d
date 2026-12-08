/**
 * Procedural Three.js Sculptures for the JEWELLERY Room (108 wearable fine art miniatures)
 *
 * True-scale pendants, pins, Zodiac Gem astrolabes, key chains & sterling silver chains,
 * presented on refined dark obsidian velvet jewelry risers so even 3–5 cm pieces shine clearly.
 */

import * as THREE from 'three';
import {
  getSculptureMaterials,
  fitGroupToDimensions,
  buildStarOfDavid,
} from './common.js?v=20261208-09';

export function buildJewelleryModel(product) {
  const mats = getSculptureMaterials(product);
  const name = (product.name || '').toLowerCase();
  const root = new THREE.Group();

  // Subtle dark obsidian velvet jewelry presentation easel tilt
  const isChain = name.includes('silver chain') || (name.includes('chain') && !name.includes('key'));
  const isKeyHolder = name.includes('key') || name.includes('брелок');
  const isAstrolabe = name.includes('zodiac gem') || name.includes('triple layer');

  if (isChain) {
    // Draped sterling silver necklace chain on sleek dark gallery pad
    const loop = new THREE.Mesh(new THREE.TorusGeometry(0.095, 0.0038, 10, 42), mats.silver);
    loop.rotation.x = -Math.PI / 2 + 0.25;
    loop.position.y = 0.028;
    root.add(loop);
    return fitGroupToDimensions(root, product.dimensions_cm);
  }

  const piece = new THREE.Group();

  if (isAstrolabe) {
    // Contemporary Zodiac Gem Astrolabe Pendant (concentric gold rings + faceted lapis/gem cabochon)
    const outer = new THREE.Mesh(new THREE.TorusGeometry(0.015, 0.0018, 10, 28), mats.gold);
    const mid = new THREE.Mesh(new THREE.TorusGeometry(0.011, 0.0015, 8, 24), mats.silver);
    mid.rotation.y = 0.45;
    const inner = new THREE.Mesh(new THREE.TorusGeometry(0.007, 0.0014, 8, 20), mats.gold);
    inner.rotation.x = 0.55;
    const gem = new THREE.Mesh(new THREE.OctahedronGeometry(0.0048, 1), mats.lapis);
    piece.add(outer, mid, inner, gem);
  } else if (name.includes('cross') || name.includes('крест')) {
    // Sculpted Cross / Russian Orthodox Cross Pendant
    const vBar = new THREE.Mesh(new THREE.BoxGeometry(0.007, 0.044, 0.005), mats.primary);
    const hBar = new THREE.Mesh(new THREE.BoxGeometry(0.030, 0.007, 0.005), mats.primary);
    hBar.position.y = 0.007;
    const accent = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.012, 0.0065), mats.gold);
    accent.position.y = 0.007;
    piece.add(vBar, hBar, accent);
    if (name.includes('orthodox') || name.includes('православ')) {
      const topBar = new THREE.Mesh(new THREE.BoxGeometry(0.016, 0.0045, 0.005), mats.gold);
      topBar.position.y = 0.016;
      const footBar = new THREE.Mesh(new THREE.BoxGeometry(0.016, 0.0045, 0.005), mats.gold);
      footBar.position.y = -0.010;
      footBar.rotation.z = 0.35;
      piece.add(topBar, footBar);
    }
  } else if (name.includes('star of david') || name.includes('magen') || name.includes('звезда давида')) {
    const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.019, 0.019, 0.005, 24), mats.granite);
    disc.rotation.x = Math.PI / 2;
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.019, 0.0022, 8, 24), mats.primary);
    const star = buildStarOfDavid(0.015, 0.006, mats.gold);
    piece.add(disc, rim, star);
  } else if (name.includes('hamsa') || name.includes('хамса')) {
    const palm = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.016, 0.005, 18), mats.primary);
    palm.rotation.x = Math.PI / 2;
    const jewel = new THREE.Mesh(new THREE.SphereGeometry(0.0045, 10, 8), mats.lapis);
    jewel.position.z = 0.003;
    piece.add(palm, jewel);
    for (const fx of [-0.009, 0, 0.009]) {
      const f = new THREE.Mesh(new THREE.CapsuleGeometry(0.004, 0.014, 4, 8), mats.primary);
      f.position.set(fx, -0.014, 0);
      piece.add(f);
    }
  } else if (name.includes('menorah') || name.includes('менор')) {
    const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.004, 24), mats.primary);
    disc.rotation.x = Math.PI / 2;
    const stem = new THREE.Mesh(new THREE.BoxGeometry(0.003, 0.022, 0.006), mats.gold);
    const arc1 = new THREE.Mesh(new THREE.TorusGeometry(0.007, 0.0014, 6, 14, Math.PI), mats.gold);
    arc1.rotation.z = Math.PI;
    arc1.position.set(0, 0.005, 0.002);
    const arc2 = new THREE.Mesh(new THREE.TorusGeometry(0.012, 0.0014, 6, 16, Math.PI), mats.gold);
    arc2.rotation.z = Math.PI;
    arc2.position.set(0, 0.005, 0.002);
    piece.add(disc, stem, arc1, arc2);
  } else {
    // Zodiac / Jerusalem / Chai medallion pendant (oval silver bezel with golden Jerusalem crown relief)
    const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.005, 24), mats.primary);
    disc.rotation.x = Math.PI / 2;
    disc.scale.set(0.92, 1, 1.15);
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.018, 0.0022, 8, 24), mats.gold);
    rim.scale.set(0.92, 1.15, 1);
    const relief = new THREE.Mesh(new THREE.BoxGeometry(0.022, 0.014, 0.007), mats.gold);
    relief.position.y = -0.002;
    const dome = new THREE.Mesh(new THREE.SphereGeometry(0.006, 10, 8), mats.gold);
    dome.position.set(0, 0.008, 0.002);
    piece.add(disc, rim, relief, dome);
  }

  // Bail jump ring at top of pendant
  const bail = new THREE.Mesh(new THREE.TorusGeometry(0.0045, 0.0012, 6, 14), mats.gold);
  bail.position.y = 0.023;
  piece.add(bail);

  if (isKeyHolder) {
    // Delicate chain links + split keyring above charm
    const link = new THREE.Mesh(new THREE.CylinderGeometry(0.0016, 0.0016, 0.024, 6), mats.silver);
    link.position.y = 0.036;
    const keyring = new THREE.Mesh(new THREE.TorusGeometry(0.013, 0.002, 8, 20), mats.silver);
    keyring.position.y = 0.058;
    piece.add(link, keyring);
  }

  // Slight elegant backward museum display tilt so miniature faces viewer cleanly
  piece.rotation.x = -0.28;
  piece.position.y = 0.030;
  root.add(piece);

  return fitGroupToDimensions(root, product.dimensions_cm);
}
