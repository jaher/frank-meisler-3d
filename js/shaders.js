/**
 * Physically Based Museum Studio PMREM Environment Map for the Frank Meisler 3D Gallery
 *
 * Generates an HDR PMREM radiance cubemap matching the double-height Old Jaffa
 * exhibition hall & cantilevered mezzanine: warm limestone walls, dark Nero Marquina
 * marble floor bounce, smoked-oak mezzanine timber warmth, crisp museum track-light
 * softboxes, and subtle cool skylight fill so cast bronze, sterling silver, 24K gold,
 * granite, marble, and tempered glass render with lifelike reflections.
 *
 * All live gallery room materials are 100% PBR (MeshStandardMaterial / MeshPhysicalMaterial);
 * the offscreen envScene below is disposed immediately after baking the PMREM cubemap.
 */

import * as THREE from 'three';

export function buildGalleryEnvironment(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileCubemapShader();

  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color(0x141316);

  // Warm museum interior enclosure (offscreen HDR light-stage only — never added to live scene)
  const envMats = [];
  const envGeos = [];

  const track = (geo, mat) => {
    envGeos.push(geo);
    envMats.push(mat);
    return new THREE.Mesh(geo, mat);
  };

  const box = track(
    new THREE.BoxGeometry(16, 8.5, 16),
    new THREE.MeshBasicMaterial({ color: 0x302c28, side: THREE.BackSide })
  );
  envScene.add(box);

  const addPanel = (w, h, color, pos, rot = [0, 0, 0]) => {
    const mesh = track(
      new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide })
    );
    mesh.position.set(pos[0], pos[1], pos[2]);
    mesh.rotation.set(rot[0], rot[1], rot[2]);
    envScene.add(mesh);
  };

  // Warm whitewashed Old Jaffa boutique plaster walls (balanced natural luminance so plaster & black granite
  // keep deep tonal contrast while metallic silver, gold & bronze sculptures gleam vividly!)
  addPanel(14.5, 6.8, new THREE.Color(0.84, 0.76, 0.64), [0, 0.8, -7.6], [0, 0, 0]);
  addPanel(14.5, 6.8, new THREE.Color(0.74, 0.67, 0.56), [0, 0.8, 7.6], [0, Math.PI, 0]);
  addPanel(14.5, 6.8, new THREE.Color(0.80, 0.72, 0.60), [-7.6, 0.8, 0], [0, Math.PI / 2, 0]);
  addPanel(14.5, 6.8, new THREE.Color(0.78, 0.70, 0.58), [7.6, 0.8, 0], [0, -Math.PI / 2, 0]);

  // Subtle lower-perimeter lit cream-pedestal & sandstone tile bounce ring
  addPanel(13.5, 2.2, new THREE.Color(0.52, 0.46, 0.38), [0, -2.9, -7.4], [0, 0, 0]);
  addPanel(13.5, 2.2, new THREE.Color(0.48, 0.42, 0.35), [0, -2.9, 7.4], [0, Math.PI, 0]);
  addPanel(13.5, 2.2, new THREE.Color(0.50, 0.44, 0.36), [-7.4, -2.9, 0], [0, Math.PI / 2, 0]);
  addPanel(13.5, 2.2, new THREE.Color(0.50, 0.44, 0.36), [7.4, -2.9, 0], [0, -Math.PI / 2, 0]);

  // Warm honey-sandstone arch & upper vaulted plaster bounce band
  addPanel(12.8, 1.2, new THREE.Color(1.08, 0.88, 0.62), [0, 2.7, 7.45], [0, Math.PI, 0]);
  addPanel(12.8, 1.2, new THREE.Color(1.05, 0.86, 0.62), [-7.45, 2.7, 0], [0, Math.PI / 2, 0]);
  addPanel(12.8, 1.2, new THREE.Color(1.00, 0.82, 0.58), [7.45, 2.7, 0], [0, -Math.PI / 2, 0]);

  // Overhead warm museum track-light softbox strips (crisp reflections across gold, silver, marble & glass)
  addPanel(10.0, 0.48, new THREE.Color(3.2, 2.5, 1.55), [0, 4.05, -3.2], [Math.PI / 2, 0, 0]);
  addPanel(10.0, 0.48, new THREE.Color(3.2, 2.5, 1.55), [0, 4.05, 3.2], [Math.PI / 2, 0, 0]);
  addPanel(0.48, 10.0, new THREE.Color(2.9, 2.25, 1.40), [-3.6, 4.05, 0], [Math.PI / 2, 0, 0]);
  addPanel(0.48, 10.0, new THREE.Color(2.9, 2.25, 1.40), [3.6, 4.05, 0], [Math.PI / 2, 0, 0]);

  // Individual museum spotlight hot-discs for crisp jewelry glints on sculptures & brass rails
  const spotCoords = [
    [-2.4, -2.0], [0, -2.0], [2.4, -2.0],
    [-2.4, 0.4], [0, 0.4], [2.4, 0.4],
    [-2.4, 2.6], [0, 2.6], [2.4, 2.6],
  ];
  for (const [sx, sz] of spotCoords) {
    addPanel(0.38, 0.38, new THREE.Color(6.2, 5.0, 3.2), [sx, 3.98, sz], [Math.PI / 2, 0, 0]);
  }

  // Crisp vertical corner light-blades for noble rim highlights on bronze, silver & gold contours
  addPanel(0.30, 4.2, new THREE.Color(4.8, 3.9, 2.6), [-5.4, 2.0, -5.4], [0, Math.PI / 4, 0]);
  addPanel(0.30, 4.2, new THREE.Color(4.8, 3.9, 2.6), [5.4, 2.0, -5.4], [0, -Math.PI / 4, 0]);
  addPanel(0.26, 4.2, new THREE.Color(3.9, 3.4, 2.8), [5.4, 2.0, 5.4], [0, -3 * Math.PI / 4, 0]);
  addPanel(0.26, 4.2, new THREE.Color(3.9, 3.4, 2.8), [-5.4, 2.0, 5.4], [0, 3 * Math.PI / 4, 0]);

  // Subtle cool-daylight Mediterranean skylight center fill so sterling silver reads crisp & true
  addPanel(3.6, 3.6, new THREE.Color(1.05, 1.18, 1.42), [0, 4.12, 0], [Math.PI / 2, 0, 0]);

  // Balanced warm Old Jaffa tile floor bounce in lower hemisphere
  addPanel(15.5, 15.5, new THREE.Color(0.32, 0.28, 0.23), [0, -4.1, 0], [-Math.PI / 2, 0, 0]);
  addPanel(5.2, 5.2, new THREE.Color(0.46, 0.41, 0.35), [0, -4.02, 0], [-Math.PI / 2, 0, 0]);

  const rt = pmrem.fromScene(envScene, 0.025);
  pmrem.dispose();
  for (const g of envGeos) g.dispose();
  for (const m of envMats) m.dispose();
  return rt.texture;
}
