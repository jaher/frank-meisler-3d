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

  // Warm Venetian lime-plaster & Jerusalem limestone gallery walls extending full height (upper + lower hemisphere)
  // so metallic sculptures & sphere lower bowls reflect authentic lit gallery walls instead of a black horizon void!
  addPanel(14.5, 6.8, new THREE.Color(1.42, 1.33, 1.18), [0, 0.8, -7.6], [0, 0, 0]);
  addPanel(14.5, 6.8, new THREE.Color(1.18, 1.10, 0.96), [0, 0.8, 7.6], [0, Math.PI, 0]);
  addPanel(14.5, 6.8, new THREE.Color(1.32, 1.23, 1.09), [-7.6, 0.8, 0], [0, Math.PI / 2, 0]);
  addPanel(14.5, 6.8, new THREE.Color(1.32, 1.23, 1.09), [7.6, 0.8, 0], [0, -Math.PI / 2, 0]);

  // Subtle lower-perimeter lit plinth & gallery bounce ring (gives downward-facing silver/gold/bronze hemispheres clean detail!)
  addPanel(13.5, 2.2, new THREE.Color(0.76, 0.71, 0.63), [0, -2.9, -7.4], [0, 0, 0]);
  addPanel(13.5, 2.2, new THREE.Color(0.70, 0.66, 0.58), [0, -2.9, 7.4], [0, Math.PI, 0]);
  addPanel(13.5, 2.2, new THREE.Color(0.74, 0.69, 0.61), [-7.4, -2.9, 0], [0, Math.PI / 2, 0]);
  addPanel(13.5, 2.2, new THREE.Color(0.74, 0.69, 0.61), [7.4, -2.9, 0], [0, -Math.PI / 2, 0]);

  // Warm smoked-oak & travertine mezzanine reflection band along upper perimeter
  addPanel(12.8, 1.1, new THREE.Color(1.85, 1.42, 0.88), [0, 2.8, 7.45], [0, Math.PI, 0]);
  addPanel(12.8, 1.1, new THREE.Color(1.65, 1.28, 0.82), [-7.45, 2.8, 0], [0, Math.PI / 2, 0]);
  addPanel(12.8, 1.1, new THREE.Color(1.65, 1.28, 0.82), [7.45, 2.8, 0], [0, -Math.PI / 2, 0]);

  // Overhead warm museum track-light softbox strips (creates crisp reflections across marble & glass)
  addPanel(10.0, 0.60, new THREE.Color(4.8, 3.8, 2.4), [0, 4.05, -3.2], [Math.PI / 2, 0, 0]);
  addPanel(10.0, 0.60, new THREE.Color(4.8, 3.8, 2.4), [0, 4.05, 3.2], [Math.PI / 2, 0, 0]);
  addPanel(0.60, 10.0, new THREE.Color(4.2, 3.3, 2.1), [-3.6, 4.05, 0], [Math.PI / 2, 0, 0]);
  addPanel(0.60, 10.0, new THREE.Color(4.2, 3.3, 2.1), [3.6, 4.05, 0], [Math.PI / 2, 0, 0]);

  // Individual museum spotlight hot-discs for specular jewelry glints on sculptures & brass rails
  const spotCoords = [
    [-2.4, -2.0], [0, -2.0], [2.4, -2.0],
    [-2.4, 0.4], [0, 0.4], [2.4, 0.4],
    [-2.4, 2.6], [0, 2.6], [2.4, 2.6],
  ];
  for (const [sx, sz] of spotCoords) {
    addPanel(0.45, 0.45, new THREE.Color(7.5, 6.2, 4.1), [sx, 3.98, sz], [Math.PI / 2, 0, 0]);
  }

  // Crisp vertical corner light-blades for noble rim highlights on bronze, silver & gold contours
  addPanel(0.36, 4.2, new THREE.Color(6.2, 5.0, 3.3), [-5.4, 2.0, -5.4], [0, Math.PI / 4, 0]);
  addPanel(0.36, 4.2, new THREE.Color(6.2, 5.0, 3.3), [5.4, 2.0, -5.4], [0, -Math.PI / 4, 0]);
  addPanel(0.30, 4.2, new THREE.Color(5.0, 4.4, 3.7), [5.4, 2.0, 5.4], [0, -3 * Math.PI / 4, 0]);
  addPanel(0.30, 4.2, new THREE.Color(5.0, 4.4, 3.7), [-5.4, 2.0, 5.4], [0, 3 * Math.PI / 4, 0]);

  // Subtle cool-daylight atrium clerestory center fill so sterling silver reads crisp & true
  addPanel(4.2, 4.2, new THREE.Color(1.55, 1.72, 2.05), [0, 4.12, 0], [Math.PI / 2, 0, 0]);

  // Balanced lit granite plinth & warm museum floor bounce in lower hemisphere
  // (keeps jet-black granite pedestals rich while revealing fine cast-metal detail on downward sphere bowls!)
  addPanel(15.5, 15.5, new THREE.Color(0.46, 0.44, 0.41), [0, -4.1, 0], [-Math.PI / 2, 0, 0]);
  addPanel(5.2, 5.2, new THREE.Color(0.72, 0.68, 0.62), [0, -4.02, 0], [-Math.PI / 2, 0, 0]);

  const rt = pmrem.fromScene(envScene, 0.025);
  pmrem.dispose();
  for (const g of envGeos) g.dispose();
  for (const m of envMats) m.dispose();
  return rt.texture;
}
